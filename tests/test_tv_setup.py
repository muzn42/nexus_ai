"""
TV kurulum sihirbazı çekirdeği: core/tv_setup.AdbTool (adb çağrıları sahte runner ile).

Çalıştırma: .venv\\Scripts\\python.exe -m pytest tests/test_tv_setup.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.tv_setup import PACKAGE, AdbTool  # noqa: E402

ADB = r"C:\x\platform-tools\adb.exe"


class FakeRunner:
    def __init__(self, replies=None):
        self.calls = []
        self.replies = list(replies or [])

    def __call__(self, args, timeout):
        self.calls.append(list(args))
        return self.replies.pop(0) if self.replies else (0, "")


def _tool(runner, serial="192.168.1.40:5555"):
    t = AdbTool(runner=runner, root=r"C:\x\platform-tools")
    t.adb = ADB
    t.serial = serial
    return t


def test_package_name():
    assert PACKAGE == "com.nexus.tvyama"


def test_connect_maps_errors():
    r = FakeRunner([(1, "failed to connect to 192.168.1.40:5555")])
    res = _tool(r, serial=None).connect("192.168.1.40")
    assert res.ok is False and res.message_tr.startswith("TV bulunamadı")
    assert r.calls[0] == [ADB, "connect", "192.168.1.40:5555"]


def test_connect_success_sets_serial():
    r = FakeRunner([(0, "connected to 192.168.1.40:5555")])
    t = _tool(r, serial=None)
    assert t.connect("192.168.1.40").ok and t.serial == "192.168.1.40:5555"


def test_connect_exit0_but_failed_text_is_failure():
    # adb connect başarısızlıkta da 0 dönebilir
    r = FakeRunner([(0, "cannot connect to 192.168.1.40:5555: No connection could be made")])
    assert _tool(r, serial=None).connect("192.168.1.40").ok is False


def test_unauthorized_message():
    r = FakeRunner([(1, "error: device unauthorized.")])
    res = _tool(r).install(r"C:\a\nexus-tv.apk")
    assert not res.ok and "izin ver" in res.message_tr


def test_pair_wrong_code():
    r = FakeRunner([(1, "Failed: Wrong password or connection was dropped.")])
    res = _tool(r, serial=None).pair("192.168.1.40", 37011, "123456")
    assert not res.ok and "Eşleştirme kodu" in res.message_tr
    assert r.calls[0] == [ADB, "pair", "192.168.1.40:37011", "123456"]


def test_install_then_grant_commands():
    r = FakeRunner([(0, "Success"), (0, ""), (0, "")])
    t = _tool(r)
    assert t.install(r"C:\a\nexus-tv.apk").ok
    assert t.grant_overlay().ok
    assert t.launch().ok
    assert r.calls[0] == [ADB, "-s", "192.168.1.40:5555", "install", "-r", r"C:\a\nexus-tv.apk"]
    assert r.calls[1] == [ADB, "-s", "192.168.1.40:5555", "shell", "appops", "set", PACKAGE,
                          "SYSTEM_ALERT_WINDOW", "allow"]
    assert r.calls[2][:4] == [ADB, "-s", "192.168.1.40:5555", "shell"]
    assert PACKAGE in " ".join(r.calls[2])


def test_install_incompatible_message():
    r = FakeRunner([(1, "Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: ...]")])
    res = _tool(r).install("x.apk")
    assert not res.ok and "eski sürümü kaldırıp" in res.message_tr


def test_device_info_parses_props():
    r = FakeRunner([(0, "Bravia 4K VH21\n"), (0, "12\n"), (0, "31\n")])
    info = _tool(r).device_info()
    assert info == {"model": "Bravia 4K VH21", "android": "12", "sdk": "31"}


def test_find_adb_prefers_local_root(tmp_path, monkeypatch):
    local = tmp_path / "platform-tools"
    local.mkdir()
    (local / "adb.exe").write_bytes(b"")
    monkeypatch.setenv("PATH", "")
    t = AdbTool(runner=FakeRunner(), root=str(local))
    assert t.find_adb() == str(local / "adb.exe")


def test_find_adb_none_when_missing(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "")
    assert AdbTool(runner=FakeRunner(), root=str(tmp_path / "yok")).find_adb() is None


def test_no_adb_gives_turkish_error(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "")
    t = AdbTool(runner=FakeRunner(), root=str(tmp_path / "yok"))
    res = t.connect("192.168.1.40")
    assert not res.ok and "adb" in res.message_tr.lower()


def test_first_connect_auth_prompt_message():
    r = FakeRunner([(1, "failed to authenticate to 192.168.1.40:5555")])
    res = _tool(r, serial=None).connect("192.168.1.40")
    assert not res.ok and "izin ver" in res.message_tr


def test_play_protect_block_message():
    r = FakeRunner([(1, "Failure [INSTALL_FAILED_VERIFICATION_FAILURE]")])
    res = _tool(r).install("x.apk")
    assert not res.ok and "Play Protect" in res.message_tr
