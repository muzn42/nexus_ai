# Android TV / Google TV Yama Katmanı — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** PS5 HDMI ile TV'ye bağlıyken, Chiaki görüntüsünden PC'de üretilen Türkçe yamaları ev ağı üzerinden Google TV'deki saydam bir katmana çizmek; arkadaşların PC'den tek sihirbazla kurabileceği ve sorun olursa tanı raporu gönderebileceği şekilde paketlemek.

**Architecture:** PC'de `core/tv_protocol.py` (saf fonksiyonlar: normalize, doku kodlama, mesaj üretimi, içerik dikdörtgeni) + `core/tv_bridge.py` (TCP sunucu + UDP beacon, "son durum" gönderimi) mevcut `controller` sinyallerine bağlanır. TV'de `android/nexus-tv/` Kotlin uygulaması (ön plan servisi + `TYPE_APPLICATION_OVERLAY` içindeki `PatchView`). PC'de `core/tv_setup.py` ADB sihirbazı ve `core/tv_diagnostics.py` tanı raporu.

**Tech Stack:** Python 3.13, PySide6, OpenCV, numpy (mevcut); Kotlin 2.x, Android Gradle Plugin 8.x, AndroidX core, `org.json` (Android'de yerleşik; JVM testi için `org.json:json`), JUnit4.

**Spec:** [docs/superpowers/specs/2026-11-29-android-tv-yama-design.md](../specs/2026-11-29-android-tv-yama-design.md)

## Global Constraints

- Tüm iş **ayrı NEXUS TV deposunda** (`D:\nexus-tv`); `D:\nexus2-anti`'ye hiçbir şey yazılmaz. Testler: `.venv\Scripts\python.exe -m pytest tests`.

- Kullanıcıyla, kod yorumlarında ve log mesajlarında Türkçe (AGENTS.md).
- Protokol: TCP, satır başına bir UTF-8 JSON, `PROTOCOL_VERSION = 1`; TCP portu `47820`, UDP beacon `47821` (= port+1), beacon saniyede bir.
- Yalnızca özel ağ adresleri kabul edilir: 10/8, 172.16/12, 192.168/16, 127/8.
- Gönderim saniyede en fazla ~20 mesaj; aynı durum ard arda gönderilmez; `publish_*` hattı asla bloklamaz.
- Kutular 0–1 aralığına **içerik dikdörtgenine** göre normalize edilir; `is_proper_noun` ve çevirisi boş kutular gönderilmez.
- Buzlu cam dokusu JPEG kalite ~80, ikon PNG; ikisi de SHA1 anahtarıyla bağlantı başına bir kez; TV ~200 dokuyu tutar (LRU).
- Yeni ayarlar: `tv_bridge_enabled: False`, `tv_bridge_port: 47820`, `tv_pc_overlay: True`.
- TV paketi `com.nexus.tvyama`, `minSdk 28`; katman bayrakları `FLAG_NOT_FOCUSABLE | FLAG_NOT_TOUCHABLE | FLAG_LAYOUT_IN_SCREEN`.
- TV: bağlantı koparsa 2 sn'de bir yeniden dene; kopukken 3 sn sonra ekranı temizle.
- API anahtarları köprüden, rapordan, logdan asla geçmez (değişmez kural 7). `WDA_EXCLUDEFROMCAPTURE` ve `_mask_occluders` davranışı değişmez (kural 5, 6).
- İndirme (JDK, SDK, platform-tools, emülatör imajı) ve sistem ayarı değişikliği (Windows Hypervisor Platform, güvenlik duvarı) **kullanıcının açık onayıyla**.
- Commit adımları yalnızca kullanıcı commit'e onay verdiyse yapılır.

## Review Focus

1. **PC kapanır / ağ kopar oyunun ortasında:** TV eski Türkçe yazıyı ekranda bırakmamalı, 3 sn içinde temizlemeli → Task 5'te `BridgeClientTest.staleStateClearsAfter3s`.
2. **Birden fazla ağ arayüzü (PS5 doğrudan kablo 192.168.100.x + ev ağı):** beacon tüm arayüzlerin yayın adreslerine gitmeli → Task 2'de `test_broadcast_addresses_cover_all_ifaces`.
3. **Mod `subtitle_only`'ye geçince, duraklatınca veya durdurunca:** TV'deki kutular hemen silinmeli (boş `frame`) → Task 3'te `test_mode_change_sends_empty_frame`.
4. **Chiaki penceresi yeniden boyutlanır / siyah bant değişir:** kutular TV'de kaymamalı, içerik dikdörtgeni güncellenmeli → Task 1'de `test_content_rect_follows_letterbox_change`.
5. **Windows güvenlik duvarı TCP 47820'yi engeller:** TV "PC bulundu ama bağlanamadı" diyebilmeli, PC sekmesi ve tanı raporu güvenlik duvarı ipucu vermeli → Task 5'te `BridgeClientTest.discoveredButRefusedState`, Task 8'de `test_report_includes_firewall_hint_when_no_clients`.

---

### Task 0: Android derleme araçları (indirme — kullanıcı onayı gerekli)

**Files:** yok (makine kurulumu). Konum kararı: `D:\android\jdk-17`, `D:\android\sdk`.

- [ ] **Step 1:** Kullanıcıya indirilecekleri ve boyutlarını söyle, onay al: Temurin JDK 17 (~190 MB), Android commandline-tools (~150 MB), `platform-tools`, `platforms;android-35`, `build-tools;35.0.0`, `emulator`, `system-images;android-34;google-tv;x86_64` (~1.5 GB).
- [ ] **Step 2:** Kur; `sdkmanager --licenses` lisans kabulü **kullanıcıya gösterilip onaylatılır**.
- [ ] **Step 3:** `avdmanager create avd -n nexus_gtv -k "system-images;android-34;google-tv;x86_64" -d tv_1080p`.
- [ ] **Step 4:** Doğrula: `java -version` → `17`; `emulator -avd nexus_gtv -no-snapshot` açılıyor; `adb devices` → `emulator-5554 device`. Hızlandırma hatası verirse Windows Hypervisor Platform açılması için kullanıcıya sor.

### Task 1: Protokol ve saf yardımcılar — `core/tv_protocol.py`

**Files:**
- Create: `core/tv_protocol.py`
- Test: `tests/test_tv_protocol.py` (mevcut test stili: `sys.path` ekleme, `python tests/...` ile de çalışır)

**Interfaces — Produces:**
- `PROTOCOL_VERSION: int = 1`
- `detect_content_rect(frame_bgr: np.ndarray, thresh: int = 16) -> tuple[int, int, int, int]` — siyah bantları atıp `(x, y, w, h)`; bant yoksa veya kare boş/çok karanlıksa tüm kare.
- `normalize_bbox(bbox: tuple, content_rect: tuple) -> tuple[float, float, float, float]` — 0–1'e kırpılmış.
- `encode_icon(rgb: np.ndarray) -> tuple[str, str]` — `(sha1_hex, base64_png)`.
- `encode_blur(rgb: np.ndarray) -> tuple[str, str]` — 1/4'e küçültüp (min 8×4) JPEG q=80, `(sha1_hex, base64_jpg)`.
- `build_messages(boxes: list, mode: str, content_rect: tuple, seq: int, opacity: int, sent_keys: set) -> list[dict]` — önce gerekli `icon`/`blur` mesajları (yalnızca `sent_keys`'te olmayanlar; fonksiyon `sent_keys`'i günceller), en sonda `frame`. Kutu alanları spec §5.2'deki gibi: `id,x,y,w,h,text,speaker,is_subtitle,line_count,align,bg,fg,blur,opacity,icons`.
- `dumps_line(msg: dict) -> bytes` — `json.dumps(..., ensure_ascii=False).encode("utf-8") + b"\n"`.

- [ ] **Step 1: Failing testler yaz**
  - `test_normalize_inside_content_rect`: `normalize_bbox((160, 90, 320, 90), (0, 0, 1280, 720)) == (0.125, 0.125, 0.25, 0.125)`; içerik `(0, 60, 1280, 600)` iken `(0, 60, 1280, 600)` kutusu → `(0.0, 0.0, 1.0, 1.0)`; taşan kutu 0–1'e kırpılır.
  - `test_content_rect_detects_letterbox`: 1280×720 kare, üst/alt 60 px siyah, ortası gri(120) → `(0, 60, 1280, 600)` (±2 px).
  - `test_content_rect_follows_letterbox_change` *(Review Focus 4)*: önce yan bantlı (pillarbox, sol/sağ 160 px) sonra bantsız kare → `(160, 0, 960, 720)` sonra `(0, 0, 1280, 720)`.
  - `test_content_rect_dark_scene_falls_back_to_full`: tamamen siyah kare → tüm kare.
  - `test_build_messages_skips_proper_nouns_and_empty`: `TrackedBox` üç tane (biri `is_proper_noun=True`, biri `translated_text=""`) → `frame["boxes"]` uzunluğu 1.
  - `test_assets_sent_once`: aynı `blurred_rgb`'li kutu iki ayrı `build_messages` çağrısında → ilk çağrıda 1 `blur` mesajı, ikincide 0; `frame.boxes[0].blur` iki çağrıda aynı anahtar.
  - `test_icons_reference_keys`: `icons=[{"token":"R2","rgb":<10×10×3>}]` → bir `icon` mesajı, kutuda `{"token":"R2","key":<aynı sha1>}`.
  - `test_turkish_utf8_roundtrip`: `dumps_line` metni `"Şoförü çağır, İğne"` → `json.loads(line.decode("utf-8"))` aynı metin, satır `b"\n"` ile biter ve içinde başka `\n` yok.
- [ ] **Step 2:** `python -m pytest tests/test_tv_protocol.py -v` → FAIL (`ModuleNotFoundError: core.tv_protocol`).
- [ ] **Step 3:** Fonksiyonları yaz. `detect_content_rect`: griye çevir, 1/4 küçült, satır/sütun ortalaması `> thresh` olan ilk/son indeks; bulunan alan karenin %30'undan küçükse tüm kare. Kutu `bg`/`fg`/`align`/`blurred_rgb` `box.style`'dan; `align` altyazıda `"center"`.
- [ ] **Step 4:** Testler PASS.
- [ ] **Step 5: Commit** — `feat(tv): TV protokolü ve içerik dikdörtgeni`.

### Task 2: Köprü sunucusu — `core/tv_bridge.py` + sahte istemci

**Files:**
- Create: `core/tv_bridge.py`, `tools/tv_bridge_client.py`, `tools/tv_bridge_demo.py`
- Test: `tests/test_tv_bridge.py`

**Interfaces:**
- Consumes: Task 1 `build_messages`, `dumps_line`, `PROTOCOL_VERSION`.
- Produces:
  - `is_private_addr(ip: str) -> bool`
  - `broadcast_addresses() -> list[str]` — her IPv4 arayüzünün yönlendirilmiş yayın adresi (+ `255.255.255.255`); arayüz listesi `socket.getaddrinfo`/`psutil` yerine **`ipconfig` gerektirmeyen** `socket` + `ctypes GetAdaptersAddresses` ile ya da (varsa) `psutil.net_if_addrs()`; içeride `_iface_list()` olarak ayrılır ki test sahtelesin.
  - `class TvBridge(port: int = 47820, name: str | None = None)`:
    `start() -> None`, `stop() -> None`,
    `publish_boxes(boxes: list, mode: str, content_rect: tuple, opacity: int) -> None`,
    `publish_subtitle(text: str, source: str) -> None`,
    `publish_freeze(active: bool) -> None`,
    `clients() -> list[dict]` (`{"addr","name","connected_at","latency_ms"}`),
    `stats() -> dict` (`sent`, `dropped`, `errors`, `last_error`, `listening: bool`),
    `log_lines() -> list[str]` (son 500 satır, tanı raporu için).
  - Mesaj sırası: bağlantıda `hello {"type","v","name","app_version"}`; TV'nin `hello` cevabındaki `name/app_version/screen` `clients()`'a yazılır. 2 sn'de bir `ping`, `pong` ile `latency_ms`.
- `tools/tv_bridge_client.py --host 127.0.0.1` — bağlanır, mesaj türü ve kısa özet yazar.
- `tools/tv_bridge_demo.py` — köprüyü başlatır ve 3 sn'de bir sabit örnek kutular yayınlar (altyazı + `[R2]` ikonlu bir buton + buzlu cam), emülatör testi için.

- [ ] **Step 1: Failing testler**
  - `test_is_private_addr`: `192.168.1.5`, `10.0.0.2`, `172.20.1.1`, `127.0.0.1` → True; `8.8.8.8`, `172.32.0.1` → False.
  - `test_broadcast_addresses_cover_all_ifaces` *(Review Focus 2)*: `_iface_list` sahte `[("192.168.100.1","255.255.255.0"),("192.168.1.20","255.255.255.0")]` → sonuç `192.168.100.255` ve `192.168.1.255` içerir.
  - `test_client_gets_hello_then_frame`: port 0 (rastgele) ile başlat, socket ile bağlan, ilk satır `type=="hello" and v==1`; `publish_boxes([kutu], "full_patch", (0,0,1280,720), 78)` sonrası 1 sn içinde `type=="frame"` gelir.
  - `test_publish_never_blocks`: bağlanıp **hiç okumayan** istemci varken 2000 kez `publish_boxes` toplamı < 0.5 sn; `stats()["dropped"] > 0`.
  - `test_identical_state_not_resent`: aynı kutularla 5 kez publish → istemci 1 `frame` alır.
  - `test_stop_closes_clients`: `stop()` sonrası istemci soketi EOF alır, port serbest.
- [ ] **Step 2:** FAIL doğrula.
- [ ] **Step 3:** Uygula: bir kabul thread'i, bir gönderim thread'i (`threading.Event` + kilit altında tek "son durum" yuvası; her istemci için gönderilmiş anahtar kümesi), bir beacon thread'i. Soketler `settimeout`; yazma zaman aşımında istemci düşürülür ve loglanır. Özel olmayan adres bağlanırsa hemen kapatılır.
- [ ] **Step 4:** PASS; elle: `python tools/tv_bridge_demo.py` + `python tools/tv_bridge_client.py --host 127.0.0.1` mesajları görür.
- [ ] **Step 5: Commit** — `feat(tv): TV köprüsü (TCP + UDP beacon)`.

### Task 3: PC hattına bağlama

**Files:**
- Modify: `core/config_manager.py` (`DEFAULT_SETTINGS` — 3 anahtar), `core/pipeline.py` (`_world_loop` içinde içerik dikdörtgeni), `ui/qt/controller.py` (`__init__`, `set_setting`, `_on_boxes_ready`, `set_patch_mode`, `toggle_freeze_scan`, `pause`/`stop`, `shutdown`, `text_ready` bağlantısı)
- Test: `tests/test_tv_integration.py`

**Interfaces:**
- Consumes: Task 1 `detect_content_rect`, Task 2 `TvBridge`.
- Produces: `TranslationPipeline.content_rect: tuple | None` (≈2 sn'de bir `_latest_frame` üzerinden güncellenir, kendi `_last_content_rect_ts`'iyle); `Controller.tv_bridge: TvBridge | None`; `Controller.apply_tv_bridge() -> None` (ayara göre başlat/durdur, port değişince yeniden başlat).
- Kurallar: `tv_pc_overlay=False` iken `_on_boxes_ready` PC katmanını çizmez ama köprüye yollar. `content_rect` yoksa `(0, 0, frame_w, frame_h)`. `opacity = settings["chameleon_opacity"]`. `hybrid`/`subtitle_only` alt metni `text_ready` → `publish_subtitle`.

- [ ] **Step 1: Failing testler** (offscreen Qt, gerçek `TvBridge` yerine kayıt tutan sahte nesne `controller.tv_bridge = FakeBridge()`):
  - `test_defaults_present`: üç anahtar ve varsayılanları.
  - `test_boxes_forwarded_with_content_rect`: `pipeline.content_rect=(0,60,1280,600)` iken `_on_boxes_ready([kutu],(0,0),(1280,720))` → `FakeBridge.boxes[-1]` içerik dikdörtgeni `(0,60,1280,600)`.
  - `test_pc_overlay_off_still_forwards`: `tv_pc_overlay=False` → `patch_overlay` oluşturulmaz/çizmez, köprü çağrılır.
  - `test_mode_change_sends_empty_frame` *(Review Focus 3)*: `set_patch_mode("subtitle_only")` ve `pause()` sonrası son publish `boxes == []`.
  - `test_bridge_disabled_by_default`: varsayılan ayarlarla `controller.tv_bridge is None`.
- [ ] **Step 2:** FAIL doğrula.
- [ ] **Step 3:** Uygula (hook başına birkaç satır; pipeline'da `detect_content_rect` çağrısı try/except içinde, hata hattı durdurmaz).
- [ ] **Step 4:** Yeni testler + mevcutlar PASS: `python -m pytest tests -v`.
- [ ] **Step 5: Commit** — `feat(tv): köprüyü yama hattına bağla`.

### Task 4: Android proje iskeleti + saf Kotlin mantığı

**Files (Create, `android/nexus-tv/`):** `settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, Gradle wrapper (`gradlew`, `gradlew.bat`, `gradle/wrapper/*`), `app/build.gradle.kts`, `app/src/main/AndroidManifest.xml`, `app/src/main/res/` (Leanback banner 320×180, ikon, `strings.xml` Türkçe), `app/src/main/java/com/nexus/tvyama/proto/Protocol.kt`, `.../draw/TextFit.kt`, `.../draw/Atoms.kt`, testler `app/src/test/java/com/nexus/tvyama/{ProtocolTest,TextFitTest,AtomsTest}.kt`. `.gitignore`'a `android/nexus-tv/build/`, `.gradle/`, `local.properties`, `*.jks`.

**Interfaces — Produces:**
- `sealed class Msg` → `Hello(v:Int,name:String,appVersion:String)`, `Icon(key,bytes:ByteArray)`, `Blur(key,bytes)`, `Frame(seq:Long,mode:String,boxes:List<Box>)`, `Subtitle(text,source)`, `Freeze(active:Boolean)`, `Ping(t:Long)`; `data class Box(id:Int,x:Float,y:Float,w:Float,h:Float,text:String,speaker:String,isSubtitle:Boolean,lineCount:Int,align:String,bg:Int,fg:Int,blurKey:String?,opacity:Int,icons:List<IconRef>)`.
- `fun parseMessage(line: String): Msg?` — bilinmeyen tür/alan → `null`/yok sayılır.
- `fun splitAtoms(text: String, knownTokens: Set<String>): List<Atom>` — `[R2]` vb. → `Atom.Icon(token)`; Python `_split_atoms`/`_is_button_tag` ile aynı kural (bilinen tuş adları listesi `core/button_icons.py`'den kopyalanır).
- `fun fitText(text: String, maxW: Float, maxH: Float, lineCount: Int, minPx: Float, startPx: Float, measure: (String, Float) -> Float, lineHeight: (Float) -> Float): Fit(px: Float, lines: List<String>)` — Python `_fit_font_and_wrap` mantığı.
- Manifest: `SYSTEM_ALERT_WINDOW`, `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_SPECIAL_USE`, `INTERNET`, `ACCESS_WIFI_STATE`, `CHANGE_WIFI_MULTICAST_STATE`, `uses-feature android.software.leanback required=false`, `touchscreen required=false`, `LEANBACK_LAUNCHER` kategorisi.

- [ ] **Step 1: Failing JVM testleri**
  - `ProtocolTest.parsesFrameWithTurkish`: Task 1'in ürettiği örnek satır (testte sabit string, `"Şoförü çağır"`) → `Frame`, 1 kutu, `x==0.125f`.
  - `ProtocolTest.unknownTypeIsNull` / `unknownFieldsIgnored`.
  - `AtomsTest.splitsButtonTags`: `"[R2] ile ateş et"` → `[Icon("R2"), Text(" ile ateş et")]`; `"[abc] metin"` bilinmeyen → tek `Text`.
  - `TextFitTest.longTextShrinksAndWraps`: sabit genişlikli sahte ölçüm (`len*px*0.5`), 200×40 kutu, 120 karakter → `px >= minPx`, satır sayısı × satır yüksekliği ≤ 40 ya da `px == minPx`.
  - `TextFitTest.shortTextKeepsStartSize`.
- [ ] **Step 2:** `cd android/nexus-tv; ./gradlew.bat testDebugUnitTest` → FAIL (derleme hatası/eksik sınıf).
- [ ] **Step 3:** Uygula. `compileSdk 35`, `targetSdk 35`, `minSdk 28`, Java 17 hedefi, `testImplementation("junit:junit:4.13.2")`, `testImplementation("org.json:json:20240303")`.
- [ ] **Step 4:** PASS + `./gradlew.bat assembleDebug` → `app/build/outputs/apk/debug/app-debug.apk`.
- [ ] **Step 5: Commit** — `feat(tv-app): Android TV iskeleti, protokol ve metin sığdırma`.

### Task 5: TV uygulaması — bağlantı, servis, çizim, ekranlar

**Files (Create, `app/src/main/java/com/nexus/tvyama/`):** `net/BridgeClient.kt`, `net/Discovery.kt`, `net/AssetCache.kt`, `overlay/OverlayService.kt`, `overlay/PatchView.kt`, `ui/MainActivity.kt`, `ui/CalibrationActivity.kt`, `prefs/Prefs.kt`, layout XML'leri. Test: `app/src/test/.../BridgeClientTest.kt`, `AssetCacheTest.kt`.

**Interfaces:**
- Consumes: Task 4 `parseMessage`, `Msg`, `Box`, `splitAtoms`, `fitText`.
- Produces:
  - `enum class LinkState { SEARCHING, CONNECTING, CONNECTED, REFUSED, LOST }`.
  - `class BridgeClient(clock: () -> Long, connector: (host:String, port:Int) -> Socket, listener: Listener)` — `connect(host, port)`, `close()`, `tick(nowMs)` (zaman aşımı ve 3 sn temizleme burada; testte saat sahte); `Listener.onState(LinkState)`, `onFrame(Frame)`, `onSubtitle`, `onFreeze`, `onAsset(key, bytes, isIcon)`. TV `hello` cevabı yollar: `{"type":"hello","v":1,"name":Build.MODEL,"app_version":..., "screen":"WxH","android":SDK_INT}`; `ping`'e `pong`.
  - `class AssetCache(max: Int = 200)` — LRU, `put/get`, `Bitmap` çözme çağıran tarafta.
  - `class Discovery(onFound: (host:String, port:Int, name:String) -> Unit)` — `MulticastLock` + UDP `47821`.
  - `PatchView.setState(frame: Frame?, subtitle: String?, freeze: Boolean)`; çizim sırası kutu başına: buzlu cam (`blurKey` varsa `drawBitmap` kutuya gerilerek, yuvarlak köşe klip) → `bg` (`opacity`%) → ince kenar → konuşmacı ön eki (sarı metinde `#00E5FF`, diğerinde `#FFD84D`) + metin + kontur + satır içi ikon (yoksa hap). Kalibrasyon (`offsetX, offsetY, scaleX, scaleY` Prefs) çizimden önce uygulanır. Alt HUD şeridi ve "DONDURULDU" rozeti Python'daki gibi.
  - `MainActivity`: durum (PC adı/adresi, `LinkState` Türkçe metni, son mesaj zamanı, izin, çözünürlük, sürüm), elle IP, Başlat/Durdur, Hizala, saydamlık ve yazı boyutu çarpanı. `REFUSED` metni: "Bilgisayar bulundu ama bağlanılamadı — bilgisayarın güvenlik duvarında NEXUS'a izin verin." İzin yoksa önce `ACTION_MANAGE_OVERLAY_PERMISSION` intent'i; `ActivityNotFoundException` → "Bilgisayardaki NEXUS > Ayarlar > TV > TV'ye Kur adımını çalıştırın."

- [ ] **Step 1: Failing JVM testleri**
  - `BridgeClientTest.staleStateClearsAfter3s` *(Review Focus 1)*: sahte soket kare gönderip kapanır; `tick(+2900)` → kare duruyor; `tick(+3100)` → `onFrame` boş kutularla çağrılmış, durum `LOST`; 2 sn sonra yeniden `connector` çağrılır.
  - `BridgeClientTest.discoveredButRefusedState` *(Review Focus 5)*: `connector` `ConnectException` atar → durum `REFUSED`.
  - `BridgeClientTest.repliesPongAndHello`.
  - `BridgeClientTest.protocolMismatchWarns`: PC `hello.v == 2` → `Listener.onState` `CONNECTED` ama `versionMismatch == true`; `MainActivity` "Bilgisayardaki NEXUS ile sürüm uyuşmuyor, ikisini de güncelleyin." gösterir. (PC tarafı: `clients()` öğesinde `protocol_ok: bool`, TV sekmesinde uyarı — Task 2/6.)
  - `AssetCacheTest.evictsLeastRecentlyUsed`: max 2, üç `put`, ilk erişilmemiş olan düşer.
- [ ] **Step 2:** FAIL doğrula (`./gradlew.bat testDebugUnitTest`).
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** JVM testleri PASS. **Emülatörde elle:** `adb install -r app-debug.apk`; `adb shell appops set com.nexus.tvyama SYSTEM_ALERT_WINDOW allow`; PC'de `python tools/tv_bridge_demo.py`; uygulamada elle IP `10.0.2.2` → Başlat; ana ekrana/başka uygulamaya geç; `adb exec-out screencap -p > %TEMP%\tv.png` görüntüsünde altyazı (buzlu cam + Türkçe), `[R2]` ikonu ve buton görünür; kumanda (D-pad) TV menüsünde gezinmeye devam eder; demo kapatılınca 3 sn'de yazılar silinir.
- [ ] **Step 5: Commit** — `feat(tv-app): katman servisi, bağlantı ve çizim`.

### Task 6: PC Ayarlar > TV sekmesi

**Files:** Modify `ui/qt/settings_window.py` (`_build_tv_tab`, `addTab(..., "TV")` "Hakkında"dan önce); Test: `tests/test_tv_integration.py`'ye ekle.

**Interfaces:** Consumes `Controller.apply_tv_bridge()`, `TvBridge.clients()/stats()`. Sekme: "TV'ye yama gönder" onay kutusu (`tv_bridge_enabled`), port kutusu, "PC'de de yama çiz" (`tv_pc_overlay`), bağlı TV listesi (ad, adres, gecikme ms — 1 sn'lik `QTimer`), dinlemiyorsa kırmızı uyarı, "TV'ye Kur…" (Task 7 penceresi), "Tanı raporu oluştur" (Task 8).

- [ ] **Step 1:** Failing test `test_tv_tab_toggles_bridge`: offscreen `SettingsWindow`, onay kutusunu işaretle → `set_setting("tv_bridge_enabled", True)` ve `apply_tv_bridge` çağrıldı (sahte controller).
- [ ] **Step 2:** FAIL → **Step 3:** uygula → **Step 4:** PASS + `python main.py` ile sekme görünür, demo istemciyle bağlı TV listede görünür.
- [ ] **Step 5: Commit** — `feat(tv): Ayarlar > TV sekmesi`.

### Task 7: PC'den TV kurulum sihirbazı

**Files:** Create `core/tv_setup.py`, `ui/qt/tv_setup_window.py`; Test `tests/test_tv_setup.py`.

**Interfaces — Produces:**
- `class AdbTool(runner: Callable[[list[str], float], tuple[int, str]] = _run, root: str = "%LOCALAPPDATA%\\NEXUS TV\\platform-tools")`:
  `find_adb() -> str | None` (önce `root`, sonra PATH),
  `download_platform_tools(progress: Callable[[int], None]) -> str` (resmî `https://dl.google.com/android/repository/platform-tools-latest-windows.zip`; zip kendi boş klasörüne açılır),
  `pair(host: str, port: int, code: str) -> Result`, `connect(host: str, port: int = 5555) -> Result`,
  `install(apk_path: str) -> Result`, `grant_overlay() -> Result`, `launch() -> Result`,
  `device_info() -> dict` (`model`, `android`, `sdk`), `logcat(tag_filter: str = "NexusTv") -> str`.
- `@dataclass Result(ok: bool, message_tr: str, raw: str)` — `message_tr` kullanıcıya gösterilen Türkçe açıklama; çıktı eşlemesi: `"failed to connect"`/`"cannot connect"` → "TV bulunamadı: TV ile bilgisayar aynı ağda mı, IP doğru mu?"; `"unauthorized"` → "TV'de çıkan 'hata ayıklamaya izin ver' sorusunu onaylayın."; `"Failed to pair"`/`"Wrong password"` → "Eşleştirme kodu yanlış ya da süresi doldu."; `INSTALL_FAILED_UPDATE_INCOMPATIBLE` → "TV'deki eski sürümü kaldırıp tekrar deneyin."
- APK yolu: paketlenmişte `<exe klasörü>/tv/nexus-tv.apk`, geliştirmede `android/nexus-tv/app/build/outputs/apk/release|debug/`.
- Sihirbaz sayfaları: 1) Geliştirici seçeneklerini açma anlatımı, 2) adb yoksa indirme (tıklamayla, ilerleme çubuğu), 3) IP + (Android 11+) eşleştirme portu/kodu veya klasik bağlan, 4) Kur → izin → başlat, her adımda ✓/✗ ve `message_tr`. Uzun işlemler `QThread`'de.

- [ ] **Step 1: Failing testler** (sahte `runner`):
  - `test_connect_maps_errors`: `runner` `"failed to connect to 192.168.1.40:5555"` döner → `ok False`, `message_tr` "TV bulunamadı" ile başlar.
  - `test_unauthorized_message`.
  - `test_install_then_grant_commands`: `install` → çağrı `[adb, "-s", "192.168.1.40:5555", "install", "-r", apk]`; `grant_overlay` → `["shell","appops","set","com.nexus.tvyama","SYSTEM_ALERT_WINDOW","allow"]`.
  - `test_find_adb_prefers_local_root`.
- [ ] **Step 2:** FAIL → **Step 3:** uygula → **Step 4:** PASS + **emülatöre karşı uçtan uca:** `adb connect 127.0.0.1:5555` (emülatör `adb tcpip` ile) üzerinden sihirbaz kurulum + izin + başlatmayı tamamlar.
- [ ] **Step 5: Commit** — `feat(tv): PC'den TV kurulum sihirbazı`.

### Task 8: Tanı raporu

**Files:** Create `core/tv_diagnostics.py`; Test `tests/test_tv_diagnostics.py`.

**Interfaces:** `build_report(settings: dict, bridge: TvBridge | None, adb: AdbTool | None, out_dir: str) -> str` — `NEXUS_TV_tani_<YYYYMMDD_HHMM>.zip` yolunu döner. İçerik: `settings_redacted.json` (adı `_api_key` / `_key` / `token` ile biten tüm alanlar `""`), `bridge_log.txt` (`log_lines()`), `bridge_stats.json` (`stats()`, `clients()`), `versions.json` (NEXUS, protokol, bağlı TV'lerin `app_version`), varsa `tv_device.json` + `tv_logcat.txt`, `ozet.txt` (Türkçe kısa özet + ipuçları).

- [ ] **Step 1: Failing testler**
  - `test_report_redacts_keys`: `{"groq_api_key":"gsk_ABC123", "gemini_api_key":"x", "font_family":"Segoe UI"}` → zip içindeki **hiçbir dosyada** `gsk_ABC123` geçmez; `font_family` korunur.
  - `test_report_includes_firewall_hint_when_no_clients` *(Review Focus 5)*: köprü dinliyor ama `clients()==[]` → `ozet.txt` "güvenlik duvarı" içerir.
  - `test_report_without_adb_or_bridge`: ikisi `None` → zip yine oluşur.
- [ ] **Step 2:** FAIL → **Step 3:** uygula, Masaüstü varsayılan `out_dir` (sekmeden çağrılırken) → **Step 4:** PASS.
- [ ] **Step 5: Commit** — `feat(tv): tanı raporu`.

### Task 9: Paketleme ve belgeler

**Files:** Modify `packaging/build.ps1`, `packaging/nexus.spec`, `.gitignore`, `AGENTS.md` (§0 tablo, §1 mimari, §2'ye "TV köprüsü hattı bloklamaz" kuralı, §3 durum), `README.md` (dosya haritası); Create `packaging/TV_KURULUM.md`.

- [ ] **Step 1:** `build.ps1`: `android/nexus-tv` için `gradlew.bat assembleRelease`; imza: `packaging/tv-release.jks` varsa onunla (şifre ortam değişkeninden, ekrana basılmaz), yoksa debug imzalı `assembleDebug` ve uyarı. Çıktı `packaging/dist/NEXUS TV/tv/nexus-tv.apk`.
- [ ] **Step 2:** `nexus.spec`'e gerek yoksa dokunma (APK build sonrası kopyalanır); `tv_setup` APK yolunu Task 7'deki gibi bulur.
- [ ] **Step 3:** `TV_KURULUM.md` (spec §5.6): resimsiz ama adım adım, Türkçe; Windows güvenlik duvarı izni; "Sorun olursa: Ayarlar > TV > Tanı raporu oluştur, zip'i gönder".
- [ ] **Step 4:** Doğrula: `packaging/build.ps1` tamamlanır, `dist` içinde `tv/nexus-tv.apk` var; temiz bir emülatöre paketlenmiş exe'deki sihirbazla kurulum çalışır; `python -m pytest tests -v` hepsi PASS.
- [ ] **Step 5: Commit** — `feat(tv): paketleme ve kurulum rehberi`.

### Task 10: Arkadaş deneme paketi ve geri bildirim döngüsü

- [ ] **Step 1:** Kullanıcıya teslim: paket klasörü + `TV_KURULUM.md`; arkadaşlardan istenecekler: TV modeli, ilk denemede ekran fotoğrafı, sorun varsa tanı raporu zip'i.
- [ ] **Step 2:** Gelen raporlara göre düzeltmeler ayrı küçük görevler olarak bu plana eklenir (HDMI üstünde görünürlük, overscan/hizalama, gerçek gecikme ilk kez burada doğrulanır).
