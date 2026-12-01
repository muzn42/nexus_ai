"""
Ayarlar > TV sekmesi ve TV kurulum sihirbazı penceresi (offscreen Qt).

Çalıştırma: .venv\\Scripts\\python.exe -m pytest tests/test_tv_ui.py
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from core.config_manager import DEFAULT_SETTINGS, SettingsManager  # noqa: E402
from core.tv_setup import Result  # noqa: E402

_app = QApplication.instance() or QApplication([])


@pytest.fixture
def ctl(monkeypatch):
    monkeypatch.setattr(SettingsManager, "save", staticmethod(lambda s: None))
    monkeypatch.setattr(SettingsManager, "load", staticmethod(lambda: {**DEFAULT_SETTINGS, "db_path": ""}))
    from ui.qt.controller import Controller
    c = Controller()
    calls = []
    monkeypatch.setattr(c, "apply_tv_bridge", lambda: calls.append(c.settings["tv_bridge_enabled"]))
    c._apply_calls = calls
    return c


def test_tv_tab_toggles_bridge(ctl):
    from ui.qt.settings_window import SettingsWindow
    w = SettingsWindow(ctl)
    assert w.toggle_tv_bridge.box.isChecked() is False
    w.toggle_tv_bridge.box.setChecked(True)
    assert ctl.settings["tv_bridge_enabled"] is True
    assert ctl._apply_calls == [True]
    w.close()


def test_tv_tab_status_text(ctl):
    from ui.qt.settings_window import SettingsWindow
    w = SettingsWindow(ctl)
    w._refresh_tv_status()
    assert "kapalı" in w.tv_status.text().lower()

    class B:
        port = 47820

        def stats(self):
            return {"listening": True, "port": 47820}

        def clients(self):
            return [{"addr": "192.168.1.40", "name": "Salon TV", "latency_ms": 18.0, "protocol_ok": False}]

    ctl.tv_bridge = B()
    w._refresh_tv_status()
    t = w.tv_status.text()
    assert "Salon TV" in t and "18 ms" in t and "sürüm" in t.lower()
    ctl.tv_bridge = None
    w.close()


class FakeAdb:
    def __init__(self):
        self.calls = []
        self.serial = None
        self.log = []

    def ensure_adb(self):
        return True

    def pair(self, host, port, code):
        self.calls.append(("pair", host, port, code))
        return Result(True, "TV ile eşleştirildi.")

    def connect(self, host, port=5555):
        self.calls.append(("connect", host, port))
        self.serial = f"{host}:{port}"
        return Result(True, "TV'ye bağlanıldı.")

    def install(self, apk):
        self.calls.append(("install", apk))
        return Result(True, "Uygulama TV'ye kuruldu.")

    def grant_overlay(self):
        self.calls.append(("grant",))
        return Result(False, "İzin verilemedi; TV uygulaması izni kendisi isteyecek.")

    def launch(self):
        self.calls.append(("launch",))
        return Result(True, "NEXUS TV uygulaması TV'de açıldı.")


def test_wizard_pair_connect_install_chain():
    from ui.qt.tv_setup_window import TvSetupWindow
    adb = FakeAdb()
    w = TvSetupWindow(adb=adb, apk_path=r"C:\a\nexus-tv.apk", run_sync=True)
    w.ip_edit.setText("192.168.1.40")
    w.pair_port_edit.setText("37011")
    w.pair_code_edit.setText("123456")
    w.conn_port_edit.setText("41234")
    w._on_pair_connect()
    assert ("pair", "192.168.1.40", 37011, "123456") in adb.calls
    assert ("connect", "192.168.1.40", 41234) in adb.calls
    w._on_install()
    assert [c[0] for c in adb.calls[-3:]] == ["install", "grant", "launch"]
    log = w.result_view.toPlainText()
    assert "✓ Uygulama TV'ye kuruldu." in log and "✗ İzin verilemedi" in log
    w.close()


def test_wizard_requires_ip():
    from ui.qt.tv_setup_window import TvSetupWindow
    adb = FakeAdb()
    w = TvSetupWindow(adb=adb, apk_path="x.apk", run_sync=True)
    w._on_connect_legacy()
    assert adb.calls == [] and "IP" in w.result_view.toPlainText()
    w.close()


def test_wizard_without_apk_blocks_install():
    from ui.qt.tv_setup_window import TvSetupWindow
    adb = FakeAdb()
    adb.serial = "1.2.3.4:5555"
    w = TvSetupWindow(adb=adb, apk_path="", run_sync=True)
    w._on_install()
    assert not any(c[0] == "install" for c in adb.calls)
    assert "APK" in w.result_view.toPlainText()
    w.close()


def test_pair_connect_port_not_prefilled_and_required():
    # Android 11+ kablosuz hata ayıklamada bağlantı portu rastgeledir; 5555 hazır gelirse eşleşme sonrası "TV bulunamadı" çıkar
    from ui.qt.tv_setup_window import TvSetupWindow
    adb = FakeAdb()
    w = TvSetupWindow(adb=adb, apk_path="x.apk", run_sync=True)
    assert w.conn_port_edit.text() == ""
    w.ip_edit.setText("192.168.1.40")
    w.pair_port_edit.setText("37011")
    w.pair_code_edit.setText("123456")
    w._on_pair_connect()
    assert adb.calls == [] and "Bağlantı portu" in w.result_view.toPlainText()
    w.close()


def test_legacy_connect_defaults_to_5555():
    from ui.qt.tv_setup_window import TvSetupWindow
    adb = FakeAdb()
    w = TvSetupWindow(adb=adb, apk_path="x.apk", run_sync=True)
    w.ip_edit.setText("192.168.1.40")
    w._on_connect_legacy()
    assert ("connect", "192.168.1.40", 5555) in adb.calls
    w.close()


def test_report_goes_to_real_desktop_and_is_revealed(ctl, monkeypatch, tmp_path):
    # OneDrive yedeklemesinde gerçek Masaüstü %USERPROFILE%\OneDrive\Desktop'tur; ~/Desktop değil
    from PySide6.QtCore import QStandardPaths
    import core.tv_diagnostics as diag
    from ui.qt.settings_window import SettingsWindow
    seen = {}
    monkeypatch.setattr(QStandardPaths, "writableLocation", staticmethod(lambda loc: str(tmp_path / "OneDrive" / "Desktop")))
    monkeypatch.setattr(diag, "build_report", lambda s, b, a, out: seen.setdefault("out", out) and str(tmp_path / "r.zip"))
    w = SettingsWindow(ctl)
    monkeypatch.setattr(w, "_reveal", lambda p: seen.setdefault("revealed", p))
    w._make_tv_report()
    assert seen["out"] == str(tmp_path / "OneDrive" / "Desktop")
    assert seen["revealed"] == str(tmp_path / "r.zip")
    w.close()


def test_onboarding_offers_groq_first_with_key_field(ctl, monkeypatch):
    # İlk açılışta Groq seçilebilmeli ve anahtarı sihirbazda girilebilmeli
    import ui.qt.onboarding as ob
    assert "Groq" in ob.ENGINES[0][0] or "Groq" in ob.ENGINES[0][1]
    assert ob.ENGINES[0][2] == "Akıllı Zincir (GPT-OSS → Gemini)"
    keys = {}
    monkeypatch.setattr(ctl.translator, "set_keys", lambda **k: keys.update(k))
    w = ob.OnboardingWindow(ctl)
    ctl.settings["fallback_engine"] = "Google Translate (Ücretsiz)"
    w.groq_key_edit.setText("  gsk_test_deneme  ")
    w._save_groq_key()
    assert ctl.settings["groq_api_key"] == "gsk_test_deneme"
    assert keys.get("groq_api_key") == "gsk_test_deneme"
    assert ctl.settings["fallback_engine"] == "Akıllı Zincir (GPT-OSS → Gemini)"
    assert ctl.translator.fallback_engine == "Akıllı Zincir (GPT-OSS → Gemini)"
    w.close()
