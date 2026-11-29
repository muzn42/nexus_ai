"""
NEXUS TV — PC → TV köprüsü.

TCP sunucusu (varsayılan 47820) bağlanan TV'lere yama durumunu (core/tv_protocol mesajları)
gönderir; UDP beacon (port+1) ile TV'ler PC'yi ağda bulur.

Değişmez kural: `publish_*` çağrıları çeviri hattını ASLA bloklamaz — yalnızca "son durum"
yuvasını günceller; kodlama ve gönderim ayrı thread'de yapılır, araya kalan durumlar düşer.
"""
import collections
import ipaddress
import json
import socket
import threading
import time

from core.tv_protocol import PROTOCOL_VERSION, build_messages, dumps_line

DEFAULT_PORT = 47820
BEACON_PORT = 47821       # TV bu sabit portu dinler; TCP portu beacon içeriğinde gider
_PRIVATE_NETS = [ipaddress.ip_network(n) for n in
                 ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8")]
_MIN_FRAME_GAP = 0.05      # saniyede en fazla ~20 kare mesajı
_PING_EVERY = 1.0          # TV 4.5 sn sessizlikte bağlantıyı kopmuş sayar
_SEND_TIMEOUT = 2.0
_BEACON_EVERY = 1.0
_KINDS = ("frame", "subtitle", "freeze")


def is_private_addr(ip: str) -> bool:
    """Yalnızca ev/yerel ağ adresleri (10/8, 172.16/12, 192.168/16, 127/8)."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.version == 4 and any(a in n for n in _PRIVATE_NETS)


def _iface_list() -> list:
    """[(ipv4, netmask), ...] — tüm ağ arayüzleri."""
    out = []
    try:
        import psutil
        for addrs in psutil.net_if_addrs().values():
            for a in addrs:
                if a.family == socket.AF_INET and a.address and a.netmask:
                    out.append((a.address, a.netmask))
    except Exception:
        try:
            for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
                out.append((ip, "255.255.255.0"))
        except OSError:
            pass
    return out


def broadcast_addresses() -> list:
    """Her özel IPv4 arayüzünün yayın adresi + 255.255.255.255 (geri döngü hariç)."""
    out = []
    for ip, mask in _iface_list():
        try:
            if ip.startswith("127.") or not is_private_addr(ip):
                continue
            net = ipaddress.ip_network(f"{ip}/{mask}", strict=False)
            b = str(net.broadcast_address)
            if b not in out:
                out.append(b)
        except ValueError:
            continue
    out.append("255.255.255.255")
    return out


class _Conn:
    def __init__(self, sock: socket.socket, addr: str):
        self.sock = sock
        self.addr = addr
        self.keys = set()
        self.ver = {k: 0 for k in _KINDS}
        self.lock = threading.Lock()
        self.alive = True
        self.connected_at = time.time()
        self.name = ""
        self.app_version = ""
        self.screen = ""
        self.android = None
        self.protocol_ok = None
        self.latency_ms = None


class TvBridge:
    """TV'lere yama durumunu yayınlayan, hattı bloklamayan sunucu."""

    def __init__(self, port: int = DEFAULT_PORT, name: str = None, beacon: bool = True,
                 app_version: str = ""):
        self._req_port = int(port)
        self.port = int(port)
        self.name = name or socket.gethostname()
        self.app_version = app_version
        self.beacon_port = BEACON_PORT
        self._beacon_on = beacon
        self._srv = None
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._lock = threading.Lock()
        self._conns = []
        self._threads = []
        self._log = collections.deque(maxlen=500)
        self._stats = {"sent": 0, "dropped": 0, "errors": 0, "last_error": ""}

        # "son durum" yuvaları
        self._ver = {k: 0 for k in _KINDS}
        self._pending = {k: False for k in _KINDS}
        self._frame_args = None
        self._frame_sig = None
        self._subtitle = None
        self._freeze = None
        self._seq = 0
        self._last_frame_ts = 0.0

    # ------------------------------------------------------------ yaşam döngüsü
    def start(self) -> None:
        if self._srv is not None:
            return
        self._stop.clear()
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.bind(("0.0.0.0", self._req_port))
        srv.listen(8)
        srv.settimeout(0.5)
        self._srv = srv
        self.port = srv.getsockname()[1]
        self._logf(f"Köprü dinliyor: TCP {self.port}")
        targets = [self._accept_loop, self._send_loop]
        if self._beacon_on:
            targets.append(self._beacon_loop)
        for fn in targets:
            th = threading.Thread(target=fn, name=f"nexus-tv-{fn.__name__}", daemon=True)
            th.start()
            self._threads.append(th)

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        srv, self._srv = self._srv, None
        if srv is not None:
            try:
                srv.close()
            except OSError:
                pass
        with self._lock:
            conns, self._conns = list(self._conns), []
        for c in conns:
            self._close_conn(c, "köprü durduruldu")
        for th in self._threads:
            th.join(timeout=2)
        self._threads = []
        self._logf("Köprü durdu")

    # ------------------------------------------------------------ yayın (hattı bloklamaz)
    def publish_boxes(self, boxes: list, mode: str, content_rect: tuple, opacity: int) -> None:
        sig = (mode, int(opacity), tuple(content_rect), tuple(
            (b.id, b.translated_text, getattr(b, "speaker", ""), bool(b.is_subtitle),
             bool(getattr(b, "is_proper_noun", False)), len(getattr(b, "icons", None) or []),
             tuple(int(round(v)) for v in b.smoothed_bbox))
            for b in (boxes or [])))
        with self._lock:
            if sig == self._frame_sig:
                return
            self._frame_sig = sig
            self._frame_args = (list(boxes or []), mode, tuple(content_rect), int(opacity))
            self._bump("frame")

    def publish_subtitle(self, text: str, source: str) -> None:
        msg = {"type": "subtitle", "text": text or "", "source": source or ""}
        with self._lock:
            if msg == self._subtitle:
                return
            self._subtitle = msg
            self._bump("subtitle")

    def publish_freeze(self, active: bool) -> None:
        msg = {"type": "freeze", "active": bool(active)}
        with self._lock:
            if msg == self._freeze:
                return
            self._freeze = msg
            self._bump("freeze")

    def _bump(self, kind: str):
        # self._lock altında çağrılır
        if self._pending[kind]:
            self._stats["dropped"] += 1
        self._pending[kind] = True
        self._ver[kind] += 1
        self._wake.set()

    # ------------------------------------------------------------ durum
    def clients(self) -> list:
        with self._lock:
            conns = list(self._conns)
        return [{"addr": c.addr, "name": c.name, "app_version": c.app_version,
                 "screen": c.screen, "android": c.android, "protocol_ok": c.protocol_ok,
                 "connected_at": c.connected_at, "latency_ms": c.latency_ms} for c in conns]

    def stats(self) -> dict:
        d = dict(self._stats)
        d["listening"] = self._srv is not None
        d["port"] = self.port
        return d

    def log_lines(self) -> list:
        return list(self._log)

    def _logf(self, msg: str):
        self._log.append(f"{time.strftime('%H:%M:%S')} {msg}")

    def _error(self, msg: str):
        self._stats["errors"] += 1
        self._stats["last_error"] = msg
        self._logf("HATA: " + msg)

    # ------------------------------------------------------------ thread'ler
    def _accept_loop(self):
        while not self._stop.is_set():
            srv = self._srv
            if srv is None:
                break
            try:
                sock, (ip, _port) = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            if not is_private_addr(ip):
                self._logf(f"Reddedildi (özel ağ değil): {ip}")
                sock.close()
                continue
            sock.settimeout(_SEND_TIMEOUT)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            conn = _Conn(sock, ip)
            hello = {"type": "hello", "v": PROTOCOL_VERSION, "name": self.name,
                     "app_version": self.app_version}
            if not self._send(conn, [hello]):
                continue
            with self._lock:
                self._conns.append(conn)
            self._logf(f"TV bağlandı: {ip}")
            threading.Thread(target=self._read_loop, args=(conn,), daemon=True,
                             name="nexus-tv-reader").start()
            self._wake.set()

    def _read_loop(self, conn: _Conn):
        buf = b""
        while conn.alive and not self._stop.is_set():
            try:
                chunk = conn.sock.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                break
            if not chunk:
                break
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                self._handle_incoming(conn, line)
        self._drop(conn, "TV bağlantıyı kapattı")

    def _handle_incoming(self, conn: _Conn, line: bytes):
        try:
            msg = json.loads(line.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return
        t = msg.get("type")
        if t == "hello":
            conn.name = str(msg.get("name", ""))[:64]
            conn.app_version = str(msg.get("app_version", ""))[:32]
            conn.screen = str(msg.get("screen", ""))[:16]
            conn.android = msg.get("android")
            conn.protocol_ok = msg.get("v") == PROTOCOL_VERSION
            self._logf(f"TV tanıtıldı: {conn.name} ({conn.addr}) sürüm={conn.app_version} "
                       f"protokol={'uyumlu' if conn.protocol_ok else 'UYUMSUZ'}")
        elif t == "pong":
            try:
                conn.latency_ms = max(0.0, time.time() * 1000.0 - float(msg.get("t")))
            except (TypeError, ValueError):
                pass

    def _send_loop(self):
        state = {"last_ping": 0.0}
        while not self._stop.is_set():
            self._wake.wait(0.25)
            self._wake.clear()
            if self._stop.is_set():
                break
            try:
                self._send_once(state)
            except Exception as e:  # tek bir beklenmedik hata gönderimi kalıcı olarak durdurmasın
                self._error(f"gönderim hatası: {e!r}")
                time.sleep(0.05)

    def _send_once(self, state: dict):
        now = time.time()
        wait = _MIN_FRAME_GAP - (now - self._last_frame_ts)
        if wait > 0 and self._pending["frame"]:
            time.sleep(wait)
        with self._lock:
            snap_ver = dict(self._ver)
            new_frame = self._pending["frame"]
            frame_args = self._frame_args
            subtitle = self._subtitle
            freeze = self._freeze
            for k in _KINDS:
                self._pending[k] = False
            if new_frame:
                self._seq += 1
            seq = self._seq
            conns = list(self._conns)
        sent_frame = False
        for conn in conns:
            msgs = []
            if freeze is not None and conn.ver["freeze"] < snap_ver["freeze"]:
                msgs.append(freeze)
            if frame_args is not None and conn.ver["frame"] < snap_ver["frame"]:
                boxes, mode, rect, opacity = frame_args
                try:
                    msgs.extend(build_messages(boxes, mode, rect, seq, opacity, conn.keys))
                except Exception as e:  # kodlama hatası köprüyü düşürmesin
                    self._error(f"kare kodlanamadı: {e}")
                sent_frame = True
            if subtitle is not None and conn.ver["subtitle"] < snap_ver["subtitle"]:
                msgs.append(subtitle)
            if msgs and self._send(conn, msgs):
                conn.ver = dict(snap_ver)
        if sent_frame:
            self._last_frame_ts = time.time()
        if now - state["last_ping"] >= _PING_EVERY:
            state["last_ping"] = now
            for conn in conns:
                self._send(conn, [{"type": "ping", "t": int(time.time() * 1000)}])

    def _beacon_loop(self):
        payload = json.dumps({"app": "nexus", "v": PROTOCOL_VERSION, "port": self.port,
                              "name": self.name}, ensure_ascii=False).encode("utf-8")
        try:
            us = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            us.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except OSError as e:
            self._error(f"beacon soketi açılamadı: {e}")
            return
        targets, refreshed = [], 0.0
        while not self._stop.wait(_BEACON_EVERY):
            if time.time() - refreshed > 10:
                targets, refreshed = broadcast_addresses(), time.time()
            for addr in targets:
                try:
                    us.sendto(payload, (addr, self.beacon_port))
                except OSError:
                    pass
        us.close()

    # ------------------------------------------------------------ yardımcı
    def _send(self, conn: _Conn, msgs: list) -> bool:
        data = b"".join(dumps_line(m) for m in msgs)
        try:
            with conn.lock:
                conn.sock.sendall(data)
            self._stats["sent"] += len(msgs)
            return True
        except OSError as e:
            self._drop(conn, f"gönderilemedi: {e}")
            return False

    def _drop(self, conn: _Conn, why: str):
        with self._lock:
            if conn in self._conns:
                self._conns.remove(conn)
            else:
                if not conn.alive:
                    return
        self._close_conn(conn, why)

    def _close_conn(self, conn: _Conn, why: str):
        if not conn.alive:
            return
        conn.alive = False
        try:
            conn.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            conn.sock.close()
        except OSError:
            pass
        self._logf(f"TV ayrıldı: {conn.addr} ({why})")
