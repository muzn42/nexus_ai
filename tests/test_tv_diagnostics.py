"""
Tanı raporu testleri: core/tv_diagnostics.build_report (anahtar sızmaz, ipuçları, eksik bileşenler).

Çalıştırma: .venv\\Scripts\\python.exe -m pytest tests/test_tv_diagnostics.py
"""
import json
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.tv_diagnostics import build_report, redact_settings  # noqa: E402

SECRET = "gsk_ABC123GIZLI"


class FakeBridge:
    def __init__(self, clients=None):
        self._clients = clients or []

    def stats(self):
        return {"sent": 10, "dropped": 2, "errors": 0, "last_error": "", "listening": True, "port": 47820}

    def clients(self):
        return self._clients

    def log_lines(self):
        return ["12:00:00 Köprü dinliyor: TCP 47820"]


class FakeAdb:
    serial = "192.168.1.40:5555"
    log = ["$ adb connect 192.168.1.40:5555\nconnected"]

    def device_info(self):
        return {"model": "TestTV", "android": "12", "sdk": "31"}

    def logcat(self):
        return "I NexusTv: bağlandı"


def _all_text(path):
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n).decode("utf-8") for n in z.namelist()}


def _settings():
    return {"groq_api_key": SECRET, "gemini_api_key": "x", "evren_api_key": "y",
            "some_token": "t", "font_family": "Segoe UI", "tv_bridge_port": 47820}


def test_redact_settings():
    r = redact_settings(_settings())
    assert r["groq_api_key"] == "" and r["some_token"] == "" and r["font_family"] == "Segoe UI"


def test_report_redacts_keys(tmp_path):
    p = build_report(_settings(), FakeBridge(), FakeAdb(), str(tmp_path))
    files = _all_text(p)
    assert os.path.basename(p).startswith("NEXUS_TV_tani_") and p.endswith(".zip")
    assert not any(SECRET in t for t in files.values())
    s = json.loads(files["settings_redacted.json"])
    assert s["font_family"] == "Segoe UI" and s["groq_api_key"] == ""
    assert "tv_device.json" in files and "tv_logcat.txt" in files and "ozet.txt" in files


def test_report_includes_firewall_hint_when_no_clients(tmp_path):
    files = _all_text(build_report(_settings(), FakeBridge([]), None, str(tmp_path)))
    assert "güvenlik duvarı" in files["ozet.txt"].lower()


def test_report_flags_protocol_mismatch(tmp_path):
    cl = [{"addr": "192.168.1.40", "name": "TV", "app_version": "0.1", "protocol_ok": False,
           "latency_ms": 12.0, "screen": "1920x1080", "android": 31, "connected_at": 0}]
    files = _all_text(build_report(_settings(), FakeBridge(cl), None, str(tmp_path)))
    assert "sürüm" in files["ozet.txt"].lower()


def test_report_without_adb_or_bridge(tmp_path):
    files = _all_text(build_report(_settings(), None, None, str(tmp_path)))
    assert "versions.json" in files and "ozet.txt" in files
    assert "KAPALI" in files["ozet.txt"]  # Türkçe I.lower() → "i" olur, büyük harfle bak
