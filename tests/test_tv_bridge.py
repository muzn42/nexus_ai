"""
TV köprüsü testleri: core/tv_bridge (TCP sunucu, beacon adresleri, bloklamayan gönderim).

Çalıştırma: .venv\\Scripts\\python.exe -m pytest tests/test_tv_bridge.py
"""
import json
import os
import socket
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

import core.tv_bridge as tvb  # noqa: E402
from core.box_tracker import TrackedBox  # noqa: E402
from core.tv_bridge import TvBridge, broadcast_addresses, is_private_addr  # noqa: E402

RECT = (0, 0, 1280, 720)


def _box(text="Merhaba", i=1):
    bb = (100, 600, 400, 40)
    return TrackedBox(id=i, original_text="Hello", bbox=bb, smoothed_bbox=bb, translated_text=text)


class _Client:
    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=3)
        self.buf = b""

    def read_msg(self, timeout=2.0):
        deadline = time.time() + timeout
        while b"\n" not in self.buf:
            self.sock.settimeout(max(0.05, deadline - time.time()))
            chunk = self.sock.recv(65536)
            if not chunk:
                return None
            self.buf += chunk
        line, self.buf = self.buf.split(b"\n", 1)
        return json.loads(line.decode("utf-8"))

    def read_until(self, mtype, timeout=2.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            m = self.read_msg(deadline - time.time())
            if m is None:
                return None
            if m.get("type") == mtype:
                return m
        return None

    def count(self, mtype, duration=1.0):
        n, deadline = 0, time.time() + duration
        while time.time() < deadline:
            try:
                m = self.read_msg(deadline - time.time())
            except socket.timeout:
                break
            if m is None:
                break
            n += m.get("type") == mtype
        return n

    def close(self):
        self.sock.close()


@pytest.fixture
def bridge():
    b = TvBridge(port=0, name="TEST-PC", beacon=False)
    b.start()
    yield b
    b.stop()


def test_is_private_addr():
    for ip in ("192.168.1.5", "10.0.0.2", "172.20.1.1", "127.0.0.1"):
        assert is_private_addr(ip), ip
    for ip in ("8.8.8.8", "172.32.0.1", "169.254.1.1", "bozuk"):
        assert not is_private_addr(ip), ip


def test_broadcast_addresses_cover_all_ifaces(monkeypatch):
    monkeypatch.setattr(tvb, "_iface_list", lambda: [("192.168.100.1", "255.255.255.0"),
                                                     ("192.168.1.20", "255.255.255.0"),
                                                     ("127.0.0.1", "255.0.0.0")])
    out = broadcast_addresses()
    assert "192.168.100.255" in out and "192.168.1.255" in out
    assert "255.255.255.255" in out
    assert not any(a.startswith("127.") for a in out)


def test_client_gets_hello_then_frame(bridge):
    c = _Client(bridge.port)
    hello = c.read_msg()
    assert hello["type"] == "hello" and hello["v"] == 1 and hello["name"] == "TEST-PC"
    bridge.publish_boxes([_box()], "full_patch", RECT, 78)
    frame = c.read_until("frame")
    assert frame is not None and frame["boxes"][0]["text"] == "Merhaba"
    c.close()


def test_late_client_gets_current_state(bridge):
    bridge.publish_boxes([_box("Önceki")], "full_patch", RECT, 78)
    bridge.publish_subtitle("Alt yazı", "db")
    time.sleep(0.1)
    c = _Client(bridge.port)
    assert c.read_until("frame")["boxes"][0]["text"] == "Önceki"
    c.close()


def test_publish_never_blocks(bridge):
    c = _Client(bridge.port)  # hiç okumayan istemci
    t0 = time.perf_counter()
    for i in range(2000):
        bridge.publish_boxes([_box(f"satır {i} " + "x" * 200)], "full_patch", RECT, 78)
    assert time.perf_counter() - t0 < 0.5
    assert bridge.stats()["dropped"] > 0
    c.close()


def test_identical_state_not_resent(bridge):
    c = _Client(bridge.port)
    c.read_msg()  # hello
    time.sleep(0.15)
    for _ in range(5):
        bridge.publish_boxes([_box()], "full_patch", RECT, 78)
        time.sleep(0.08)
    assert c.count("frame", 1.0) == 1
    c.close()


def test_hello_reply_fills_clients(bridge):
    c = _Client(bridge.port)
    c.read_msg()
    c.sock.sendall(b'{"type":"hello","v":1,"name":"TestTV","app_version":"0.1","screen":"1920x1080","android":34}\n')
    deadline = time.time() + 2
    while time.time() < deadline and not (bridge.clients() and bridge.clients()[0]["name"] == "TestTV"):
        time.sleep(0.05)
    cl = bridge.clients()[0]
    assert cl["name"] == "TestTV" and cl["app_version"] == "0.1" and cl["protocol_ok"] is True
    c.close()


def test_protocol_mismatch_flagged(bridge):
    c = _Client(bridge.port)
    c.read_msg()
    c.sock.sendall(b'{"type":"hello","v":2,"name":"YeniTV"}\n')
    deadline = time.time() + 2
    while time.time() < deadline and not (bridge.clients() and bridge.clients()[0]["name"] == "YeniTV"):
        time.sleep(0.05)
    assert bridge.clients()[0]["protocol_ok"] is False
    c.close()


def test_stop_closes_clients():
    b = TvBridge(port=0, beacon=False)
    b.start()
    port = b.port
    c = _Client(port)
    c.read_msg()
    b.stop()
    c.sock.settimeout(2)
    assert c.sock.recv(1024) == b""
    s = socket.socket()
    s.bind(("0.0.0.0", port))  # port serbest
    s.close()
    assert b.stats()["listening"] is False


def test_send_loop_survives_unexpected_error(bridge, monkeypatch):
    c = _Client(bridge.port)
    c.read_msg()
    real = tvb.dumps_line
    calls = {"n": 0}

    def flaky(msg):
        if msg.get("type") == "frame" and calls["n"] == 0:
            calls["n"] += 1
            raise TypeError("beklenmedik")
        return real(msg)
    monkeypatch.setattr(tvb, "dumps_line", flaky)
    bridge.publish_boxes([_box("ilk")], "full_patch", RECT, 78)
    time.sleep(0.3)
    bridge.publish_boxes([_box("ikinci")], "full_patch", RECT, 78)
    # hatadan sonra köprü bekleyen kareyi yeniden dener; sonunda "ikinci" gelmeli
    texts, deadline = [], time.time() + 3.0
    while time.time() < deadline and "ikinci" not in texts:
        f = c.read_until("frame", timeout=deadline - time.time())
        if f is None:
            break
        texts += [b["text"] for b in f["boxes"]]
    assert "ikinci" in texts, texts
    assert bridge.stats()["errors"] >= 1
    c.close()


def test_beacon_port_is_fixed_even_if_tcp_port_changes():
    b = TvBridge(port=50000, beacon=False)
    assert b.beacon_port == 47821
