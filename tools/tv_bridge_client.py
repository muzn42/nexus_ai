"""
NEXUS TV — sahte TV istemcisi: köprüye bağlanır, gelen mesajları kısa özetle yazdırır.

Kullanım: python tools/tv_bridge_client.py --host 127.0.0.1 [--port 47820]
"""
import argparse
import json
import socket
import time


def _ozet(m: dict) -> str:
    t = m.get("type")
    if t == "frame":
        kutular = ", ".join(f"[{b['id']}] {b['text'][:40]!r}" for b in m.get("boxes", []))
        return f"frame seq={m.get('seq')} mod={m.get('mode')} kutu={len(m.get('boxes', []))} {kutular}"
    if t in ("icon", "blur"):
        veri = m.get("png") or m.get("jpg") or ""
        return f"{t} anahtar={m.get('key', '')[:10]} boyut={len(veri)} B(base64)"
    if t == "ping":
        return "ping"
    return json.dumps(m, ensure_ascii=False)[:160]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=47820)
    a = ap.parse_args()
    s = socket.create_connection((a.host, a.port), timeout=5)
    s.settimeout(None)
    s.sendall(b'{"type":"hello","v":1,"name":"SahteTV","app_version":"dev","screen":"1920x1080"}\n')
    print(f"Bağlandı: {a.host}:{a.port}")
    buf = b""
    while True:
        chunk = s.recv(65536)
        if not chunk:
            print("Bağlantı kapandı")
            return
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            m = json.loads(line.decode("utf-8"))
            if m.get("type") == "ping":
                s.sendall(json.dumps({"type": "pong", "t": m["t"]}).encode() + b"\n")
            print(time.strftime("%H:%M:%S"), _ozet(m))


if __name__ == "__main__":
    main()
