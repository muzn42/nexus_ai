"""
NEXUS TV — PC'den TV kurulum sihirbazının çekirdeği (adb sarmalayıcı).

Arkadaşlar komut satırı kullanmadan TV'ye uygulamayı kurabilsin diye: adb'yi (yoksa Google'ın
resmî platform-tools paketini kullanıcının tıklamasıyla) indirir, TV'yi eşleştirir/bağlar,
APK'yı kurar, üstte gösterme iznini verir, uygulamayı başlatır. Her sonuç Türkçe açıklanır.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass

PACKAGE = "com.nexus.tvyama"
MAIN_ACTIVITY = f"{PACKAGE}/.ui.MainActivity"
PLATFORM_TOOLS_URL = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"
DEFAULT_ROOT = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                            "NEXUS TV", "platform-tools")
LOG_TAG = "NexusTv"

# adb çıktısı → kullanıcıya gösterilecek Türkçe açıklama (ilk eşleşen)
_ERRORS = [
    (("failed to connect", "cannot connect", "no route to host", "connection refused",
      "timed out", "unable to connect"),
     "TV bulunamadı: TV ile bilgisayar aynı ağda mı, IP adresi doğru mu? TV'de hata ayıklama açık mı?"),
    (("unauthorized", "failed to authenticate"),
     "TV'de çıkan 'hata ayıklamaya izin ver' sorusunu onaylayın (gerekirse 'Her zaman izin ver')."),
    (("wrong password", "failed to pair", "pairing failed", "failed:"),
     "Eşleştirme kodu yanlış ya da süresi doldu. TV'de yeni kod alıp tekrar deneyin."),
    (("install_failed_update_incompatible", "install_failed_version_downgrade"),
     "TV'deki eski sürümü kaldırıp tekrar deneyin (TV Ayarlar > Uygulamalar > NEXUS TV > Kaldır)."),
    (("no devices", "device offline", "device not found", "not found"),
     "TV bağlı değil. Önce 'Bağlan' adımını yapın."),
    (("install_failed_verification_failure", "install_failed_user_restricted"),
     "TV kurulumu engelledi (Play Protect). TV'de çıkan uyarıda 'Yine de yükle'yi seçin ya da "
     "TV Ayarlar > Uygulamalar > Güvenlik'te bilinmeyen uygulamalara izin verip tekrar deneyin."),
    (("install_failed_insufficient_storage",),
     "TV'de yeterli boş alan yok."),
]


@dataclass
class Result:
    ok: bool
    message_tr: str
    raw: str = ""


def _run(args: list, timeout: float) -> tuple:
    """Varsayılan çalıştırıcı: (çıkış kodu, stdout+stderr). Konsol penceresi açmaz."""
    flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, creationflags=flags)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    except OSError as e:
        return 127, str(e)


def _explain(raw: str, fallback: str) -> str:
    low = (raw or "").lower()
    for keys, msg in _ERRORS:
        if any(k in low for k in keys):
            return msg
    return fallback


class AdbTool:
    """TV'ye adb ile kurulum adımları. Testlerde `runner` sahtelenir."""

    def __init__(self, runner=_run, root: str = DEFAULT_ROOT):
        self.runner = runner
        self.root = root
        self.adb = None
        self.serial = None
        self.log = []

    # ------------------------------------------------------------ adb bulma / indirme
    def find_adb(self):
        local = os.path.join(self.root, "adb.exe" if sys.platform == "win32" else "adb")
        if os.path.isfile(local):
            return local
        return shutil.which("adb")

    def ensure_adb(self) -> bool:
        if not self.adb:
            self.adb = self.find_adb()
        return bool(self.adb)

    def download_platform_tools(self, progress=None) -> str:
        """Google'ın resmî platform-tools paketini indirip `root`'a açar; adb yolunu döner."""
        parent = os.path.dirname(self.root)
        os.makedirs(parent, exist_ok=True)
        work = tempfile.mkdtemp(prefix="nexus_pt_")
        zpath = os.path.join(work, "platform-tools.zip")
        with urllib.request.urlopen(PLATFORM_TOOLS_URL, timeout=60) as resp, open(zpath, "wb") as f:
            total = int(resp.headers.get("Content-Length") or 0)
            done = 0
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if progress and total:
                    progress(int(done * 100 / total))
        out = os.path.join(work, "out")
        with zipfile.ZipFile(zpath) as z:
            z.extractall(out)
        src = os.path.join(out, "platform-tools")
        if os.path.isdir(self.root):
            shutil.rmtree(self.root, ignore_errors=True)
        shutil.move(src, self.root)
        shutil.rmtree(work, ignore_errors=True)
        self.adb = self.find_adb()
        return self.adb or ""

    # ------------------------------------------------------------ çalıştırma
    def _call(self, args: list, timeout: float = 30.0, device: bool = True) -> tuple:
        cmd = [self.adb]
        if device and self.serial:
            cmd += ["-s", self.serial]
        cmd += args
        code, out = self.runner(cmd, timeout)
        self.log.append(f"$ adb {' '.join(args)}\n{(out or '').strip()}\n(çıkış {code})")
        return code, out or ""

    def _no_adb(self) -> Result:
        return Result(False, "adb bulunamadı. Önce 'adb'yi indir' adımını yapın.", "")

    # ------------------------------------------------------------ adımlar
    def pair(self, host: str, port: int, code: str) -> Result:
        if not self.ensure_adb():
            return self._no_adb()
        rc, out = self._call(["pair", f"{host}:{int(port)}", str(code).strip()], 30, device=False)
        if rc == 0 and "successfully paired" in out.lower():
            return Result(True, "TV ile eşleştirildi.", out)
        return Result(False, _explain(out, "Eşleştirme başarısız."), out)

    def connect(self, host: str, port: int = 5555) -> Result:
        if not self.ensure_adb():
            return self._no_adb()
        target = f"{host}:{int(port)}"
        rc, out = self._call(["connect", target], 20, device=False)
        low = out.lower()
        if rc == 0 and ("connected to" in low) and "cannot" not in low and "failed" not in low:
            self.serial = target
            return Result(True, f"TV'ye bağlanıldı ({target}).", out)
        return Result(False, _explain(out, "TV'ye bağlanılamadı."), out)

    def install(self, apk_path: str) -> Result:
        if not self.ensure_adb():
            return self._no_adb()
        rc, out = self._call(["install", "-r", apk_path], 180)
        if rc == 0 and "success" in out.lower():
            return Result(True, "Uygulama TV'ye kuruldu.", out)
        return Result(False, _explain(out, "Kurulum başarısız."), out)

    def grant_overlay(self) -> Result:
        if not self.ensure_adb():
            return self._no_adb()
        rc, out = self._call(["shell", "appops", "set", PACKAGE, "SYSTEM_ALERT_WINDOW", "allow"])
        if rc == 0 and "error" not in out.lower() and "exception" not in out.lower():
            return Result(True, "Ekranın üstünde gösterme izni verildi.", out)
        return Result(False, _explain(out, "İzin verilemedi; TV uygulaması izni kendisi isteyecek."), out)

    def launch(self) -> Result:
        if not self.ensure_adb():
            return self._no_adb()
        rc, out = self._call(["shell", "am", "start", "-n", MAIN_ACTIVITY])
        if rc == 0 and "error" not in out.lower():
            return Result(True, "NEXUS TV uygulaması TV'de açıldı.", out)
        return Result(False, _explain(out, "Uygulama başlatılamadı."), out)

    def _prop(self, name: str) -> str:
        rc, out = self._call(["shell", "getprop", name], 10)
        return out.strip() if rc == 0 else ""

    def device_info(self) -> dict:
        if not self.ensure_adb():
            return {}
        return {"model": self._prop("ro.product.model"),
                "android": self._prop("ro.build.version.release"),
                "sdk": self._prop("ro.build.version.sdk")}

    def logcat(self, tag_filter: str = LOG_TAG) -> str:
        if not self.ensure_adb():
            return ""
        rc, out = self._call(["logcat", "-d", "-s", f"{tag_filter}:V"], 20)
        return out if rc == 0 else ""


def find_apk(base_dir: str) -> str:
    """Pakette `<exe>/tv/nexus-tv.apk`, geliştirmede Gradle çıktısı."""
    candidates = [
        os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "tv", "nexus-tv.apk"),
        os.path.join(base_dir, "tv", "nexus-tv.apk"),
        os.path.join(base_dir, "android", "nexus-tv", "app", "build", "outputs", "apk",
                     "release", "app-release.apk"),
        os.path.join(base_dir, "android", "nexus-tv", "app", "build", "outputs", "apk",
                     "debug", "app-debug.apk"),
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return ""
