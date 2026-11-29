"""
NEXUS TV — uzaktan sorun giderme için tanı raporu (zip).

Arkadaş "Tanı raporu oluştur"a basar, Masaüstüne bir zip düşer, onu gönderir.
Değişmez kural: API anahtarları ve token'lar rapora ASLA girmez (alanlar boşaltılır, ayrıca
tüm dosyalarda anahtar değerleri taranıp silinir).
"""
import json
import os
import platform
import time
import zipfile

from core.tv_protocol import PROTOCOL_VERSION

_SECRET_SUFFIXES = ("_api_key", "_key", "token", "_secret", "password")


def _is_secret_key(name: str) -> bool:
    n = str(name).lower()
    return any(n.endswith(s) for s in _SECRET_SUFFIXES)


def redact_settings(settings: dict) -> dict:
    """Anahtar/token alanlarını boşaltılmış bir kopya döner."""
    return {k: ("" if _is_secret_key(k) else v) for k, v in (settings or {}).items()}


def _secret_values(settings: dict) -> list:
    return [str(v) for k, v in (settings or {}).items()
            if _is_secret_key(k) and isinstance(v, str) and len(v) >= 4]


def _summary(bridge, clients: list, adb_info: dict) -> str:
    lines = ["NEXUS TV tanı raporu", time.strftime("Oluşturma: %Y-%m-%d %H:%M"), ""]
    if bridge is None:
        lines.append("- TV köprüsü KAPALI. Ayarlar > TV > 'TV'ye yama gönder' işaretlenmeli.")
    else:
        st = bridge.stats()
        lines.append(f"- Köprü: {'dinliyor' if st.get('listening') else 'DİNLEMİYOR'} "
                     f"(TCP {st.get('port')}), gönderilen {st.get('sent')}, düşen {st.get('dropped')}, "
                     f"hata {st.get('errors')}")
        if st.get("last_error"):
            lines.append(f"- Son hata: {st['last_error']}")
        if not clients:
            lines.append("- Bağlı TV YOK. TV'de 'bilgisayar bulundu ama bağlanılamadı' yazıyorsa "
                         "Windows güvenlik duvarında NEXUS TV'ye 'Özel ağ' izni verin ve Windows ağ "
                         "profilinin 'Özel' olduğundan emin olun; TV ile bilgisayar aynı ev ağında olmalı.")
        for c in clients:
            lat = c.get("latency_ms")
            lines.append(f"- TV: {c.get('name') or '?'} ({c.get('addr')}) uygulama {c.get('app_version') or '?'}, "
                         f"ekran {c.get('screen') or '?'}, gecikme "
                         f"{f'{lat:.0f} ms' if isinstance(lat, (int, float)) else '?'}")
            if c.get("protocol_ok") is False:
                lines.append("  ! Sürüm uyuşmuyor: TV uygulaması ile bilgisayardaki NEXUS TV'yi güncelleyin.")
    if adb_info:
        lines.append(f"- ADB ile görülen TV: {adb_info.get('model')} / Android {adb_info.get('android')} "
                     f"(SDK {adb_info.get('sdk')})")
    return "\n".join(lines) + "\n"


def build_report(settings: dict, bridge, adb, out_dir: str) -> str:
    """Tanı zip'ini `out_dir` içine yazar ve yolunu döner."""
    try:
        from core.config_manager import APP_VERSION
    except Exception:
        APP_VERSION = "?"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, time.strftime("NEXUS_TV_tani_%Y%m%d_%H%M%S.zip"))

    clients = bridge.clients() if bridge is not None else []
    files = {
        "settings_redacted.json": json.dumps(redact_settings(settings), ensure_ascii=False,
                                             indent=2, default=str),
        "versions.json": json.dumps({
            "nexus_tv": APP_VERSION, "protocol": PROTOCOL_VERSION,
            "windows": platform.platform(), "python": platform.python_version(),
            "tv_apps": [c.get("app_version") for c in clients],
        }, ensure_ascii=False, indent=2),
    }
    if bridge is not None:
        files["bridge_log.txt"] = "\n".join(bridge.log_lines()) + "\n"
        files["bridge_stats.json"] = json.dumps({"stats": bridge.stats(), "clients": clients},
                                                ensure_ascii=False, indent=2, default=str)
    adb_info = {}
    if adb is not None and getattr(adb, "serial", None):
        try:
            adb_info = adb.device_info() or {}
            files["tv_device.json"] = json.dumps(adb_info, ensure_ascii=False, indent=2)
            files["tv_logcat.txt"] = adb.logcat() or ""
            files["adb_log.txt"] = "\n\n".join(getattr(adb, "log", []) or [])
        except Exception as e:
            files["tv_device.json"] = json.dumps({"hata": str(e)}, ensure_ascii=False)
    files["ozet.txt"] = _summary(bridge, clients, adb_info)

    secrets = _secret_values(settings)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            for s in secrets:
                text = text.replace(s, "***")
            z.writestr(name, text)
    return path
