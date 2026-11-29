"""
NEXUS TV — "TV'ye Kur" sihirbazı penceresi.

Komut satırı bilmeyen kullanıcı için: TV'de geliştirici seçeneklerini açmayı anlatır, adb'yi
(yoksa) indirir, TV'yi eşleştirip bağlar, uygulamayı kurar, izni verir ve başlatır.
Uzun işler arka thread'de çalışır; sonuç satırları ✓ / ✗ ile yazılır.
"""
import threading

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLineEdit, QPlainTextEdit,
                               QPushButton, QScrollArea, QWidget)

from core.theme import S
from ui.qt.components import Card, FramelessWindow, label, vbox

_STEP1 = (
    "TV'nin kumandasıyla:\n"
    "1) Ayarlar > Sistem > Hakkında > \"Android TV OS derlemesi\" satırına 7 kez basın "
    "(\"Artık geliştiricisiniz\" yazar).\n"
    "2) Ayarlar > Sistem > Geliştirici seçenekleri > \"USB hata ayıklama\"yı açın.\n"
    "3) Aynı menüde \"Kablosuz hata ayıklama\" varsa açın ve içine girin: \"IP adresi ve "
    "bağlantı noktası\" ile \"Eşleştirme koduyla cihaz eşleştir\" bilgilerini aşağıya yazın.\n"
    "   Bu menü yoksa (eski TV) yalnızca TV'nin IP adresini yazıp \"Bağlan (eski TV)\"ye basın.\n"
    "TV'nin IP adresi: Ayarlar > Ağ ve İnternet > bağlı ağ > IP adresi."
)


class TvSetupWindow(FramelessWindow):
    _step_done = Signal(str, bool, str)

    def __init__(self, adb=None, apk_path: str = "", run_sync: bool = False, parent=None):
        super().__init__("TV'ye Kur", "NEXUS TV uygulamasını Google TV'ye kurar",
                         width=760, height=760)
        if adb is None:
            from core.tv_setup import AdbTool
            adb = AdbTool()
        self.adb = adb
        self.apk_path = apk_path
        self._sync = run_sync
        self._busy = False
        self._step_done.connect(self._on_step_done)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        col = vbox(page, spacing=S.MD)

        c1 = Card("1. TV'de geliştirici seçeneklerini aç", "Bir kerelik.")
        c1.add(label(_STEP1, "muted", size=9, wrap=True))
        col.addWidget(c1)

        c2 = Card("2. adb aracı", "Bilgisayarın TV ile konuşması için Google'ın küçük aracı (~7 MB).")
        self.adb_status = label("", size=9, wrap=True)
        c2.add(self.adb_status)
        self.btn_download = QPushButton("adb'yi indir (Google)")
        self.btn_download.clicked.connect(self._on_download)
        c2.add(self.btn_download)
        col.addWidget(c2)

        c3 = Card("3. TV'ye bağlan", "TV ile bilgisayar aynı ev ağında olmalı.")
        grid = QGridLayout()
        self.ip_edit = QLineEdit()
        self.ip_edit.setPlaceholderText("örn. 192.168.1.40")
        # Android 11+ kablosuz hata ayıklamada bağlantı portu her seferinde rastgeledir → hazır doldurulmaz
        self.conn_port_edit = QLineEdit()
        self.conn_port_edit.setPlaceholderText("kablosuz hata ayıklama ekranındaki port (eski TV: boş = 5555)")
        self.pair_port_edit = QLineEdit()
        self.pair_port_edit.setPlaceholderText("eşleştirme ekranındaki port")
        self.pair_code_edit = QLineEdit()
        self.pair_code_edit.setPlaceholderText("6 haneli kod")
        for r, (t, w) in enumerate([("TV IP adresi", self.ip_edit),
                                    ("Bağlantı portu", self.conn_port_edit),
                                    ("Eşleştirme portu", self.pair_port_edit),
                                    ("Eşleştirme kodu", self.pair_code_edit)]):
            grid.addWidget(label(t, size=9), r, 0)
            grid.addWidget(w, r, 1)
        c3.add_layout(grid)
        row = QHBoxLayout()
        self.btn_pair = QPushButton("Eşleştir ve bağlan (Android 11+)")
        self.btn_pair.clicked.connect(self._on_pair_connect)
        self.btn_legacy = QPushButton("Bağlan (eski TV)")
        self.btn_legacy.clicked.connect(self._on_connect_legacy)
        row.addWidget(self.btn_pair)
        row.addWidget(self.btn_legacy)
        c3.add_layout(row)
        col.addWidget(c3)

        c4 = Card("4. Kur ve başlat", "Uygulamayı kurar, ekranın üstünde gösterme iznini verir, açar.")
        self.btn_install = QPushButton("Kur ve başlat")
        self.btn_install.setProperty("primary", True)
        self.btn_install.clicked.connect(self._on_install)
        c4.add(self.btn_install)
        col.addWidget(c4)

        c5 = Card("Sonuçlar")
        self.result_view = QPlainTextEdit()
        self.result_view.setReadOnly(True)
        self.result_view.setMinimumHeight(140)
        c5.add(self.result_view)
        col.addWidget(c5)
        col.addStretch(1)

        scroll.setWidget(page)
        self.content_lay.addWidget(scroll, 1)
        self._refresh_adb()

    # ------------------------------------------------------------ yardımcı
    def _say(self, ok, msg: str):
        mark = "•" if ok is None else ("✓" if ok else "✗")
        self.result_view.appendPlainText(f"{mark} {msg}")

    def _refresh_adb(self):
        ok = self.adb.ensure_adb()
        self.adb_status.setText("adb hazır." if ok else "adb bulunamadı — aşağıdaki düğmeyle indirin.")
        self.btn_download.setVisible(not ok)

    def _run(self, key: str, fn):
        """fn() → [(ok, mesaj), ...]; arka planda (testte eşzamanlı) çalışır."""
        if self._busy:
            return
        self._busy = True

        def work():
            try:
                for ok, msg in fn():
                    self._step_done.emit(key, bool(ok), msg)
            except Exception as e:  # beklenmedik hata pencereyi düşürmesin
                self._step_done.emit(key, False, f"Beklenmedik hata: {e}")
            self._step_done.emit("__end__", True, "")

        if self._sync:
            work()
        else:
            threading.Thread(target=work, name="nexus-tv-setup", daemon=True).start()

    def _on_step_done(self, key, ok, msg):
        if key == "__end__":
            self._busy = False
            self._refresh_adb()
            return
        self._say(ok, msg)

    def _ip(self):
        ip = self.ip_edit.text().strip()
        if not ip:
            self._say(False, "Önce TV'nin IP adresini yazın.")
        return ip

    @staticmethod
    def _int(edit, default=None):
        try:
            return int(edit.text().strip())
        except ValueError:
            return default

    # ------------------------------------------------------------ düğmeler
    def _on_download(self):
        self._say(None, "adb indiriliyor (Google platform-tools)…")

        def fn():
            path = self.adb.download_platform_tools()
            return [(bool(path), "adb indirildi." if path else "adb indirilemedi; internet bağlantısını kontrol edin.")]
        self._run("download", fn)

    def _on_pair_connect(self):
        ip = self._ip()
        if not ip:
            return
        pport, code = self._int(self.pair_port_edit), self.pair_code_edit.text().strip()
        cport = self._int(self.conn_port_edit)
        if not pport or not code:
            self._say(False, "Eşleştirme portu ve kodu gerekli (TV'deki 'Eşleştirme koduyla cihaz eşleştir' ekranı).")
            return
        if not cport:
            self._say(False, "Bağlantı portu gerekli: TV'deki 'Kablosuz hata ayıklama' ekranında "
                             "'IP adresi ve bağlantı noktası' satırındaki ':' sonrası sayı.")
            return

        def fn():
            r = self.adb.pair(ip, pport, code)
            out = [(r.ok, r.message_tr)]
            if r.ok:
                c = self.adb.connect(ip, cport)
                out.append((c.ok, c.message_tr))
            return out
        self._run("pair", fn)

    def _on_connect_legacy(self):
        ip = self._ip()
        if not ip:
            return
        port = self._int(self.conn_port_edit, 5555)

        def fn():
            r = self.adb.connect(ip, port)
            return [(r.ok, r.message_tr)]
        self._run("connect", fn)

    def _on_install(self):
        if not self.apk_path:
            self._say(False, "TV uygulamasının APK dosyası bulunamadı (paketteki 'tv' klasörü eksik).")
            return
        if not getattr(self.adb, "serial", None):
            self._say(False, "Önce 3. adımda TV'ye bağlanın.")
            return

        def fn():
            out = []
            r = self.adb.install(self.apk_path)
            out.append((r.ok, r.message_tr))
            if not r.ok:
                return out
            g = self.adb.grant_overlay()
            out.append((g.ok, g.message_tr))
            s = self.adb.launch()
            out.append((s.ok, s.message_tr))
            if s.ok:
                out.append((True, "TV'de 'Başlat'a basın, sonra PS5'in HDMI girişine geçin."))
            return out
        self._run("install", fn)
