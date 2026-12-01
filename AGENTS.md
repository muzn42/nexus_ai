# NEXUS TV — Ajan Notları

NEXUS TV, NEXUS AI'nin (PC sürümü, `D:\nexus2-anti`) **ayrı bir kopyasıdır**: PS5 HDMI ile
Google TV'li televizyona bağlıyken, Chiaki-ng ile PC'ye gelen görüntüden OCR + çeviri yapar ve
Türkçe yamaları ev ağı üzerinden TV'deki saydam katmana (Android uygulaması) gönderir.

> Dil: Kullanıcıyla **Türkçe** konuşulur. Kod yorumları ve log mesajları da Türkçedir.

## Ayrılık kuralı

- Bu proje `D:\nexus2-anti`'ye **asla yazmaz**; oradaki uygulama kullanıcı tarafından oyun
  oynarken kullanılmaya devam eder. Ortak kod buraya kopyalanmıştır ve burada değiştirilir.
- Uygulama kimliği: `APP_NAME = "NEXUS TV"`, kullanıcı klasörü `%APPDATA%\NEXUS TV`,
  ortam değişkeni `NEXUS_TV_HOME`. Python ortamı: `.venv` (sistem paketlerini görür, ek olarak pytest).
- Tasarım: [docs/superpowers/specs/2026-11-29-android-tv-yama-design.md](docs/superpowers/specs/2026-11-29-android-tv-yama-design.md),
  plan: [docs/superpowers/plans/2026-11-29-android-tv-yama.md](docs/superpowers/plans/2026-11-29-android-tv-yama.md).

## Devralınan değişmez kurallar (NEXUS AI AGENTS.md §2'den)

1. `OCREngine` `_INIT_LOCK`/`_predict_lock`, `TranslationEngine` `_cache_lock`/`_context_lock`/`_tls` korunur.
2. `enable_mkldnn` yalnızca CPU'da.
3. Buton ikonu/menü ayrımı (`trim_button_icons_from_boxes`, `merge_nearby_boxes`, `is_translatable_game_text`) davranışı korunur.
4. AutoLearn varsayılan kapalı ve oyuna özel; `is_learnable` filtresi gevşetilmez.
5. Tüm PC overlay/HUD/ayar pencereleri `WDA_EXCLUDEFROMCAPTURE` ile yakalamadan gizlenir.
6. `WindowSource._mask_occluders` üstteki pencereleri siyaha boyar; kaldırılmaz.
7. API anahtarları repoya `""` commit edilir; ekrana, log'a, rapora, TV'ye **asla** gitmez.
8. Oyun DB şeması (`translations(source_text, target_text)`) değişmez.
9. **TV köprüsü çeviri hattını asla bloklamaz** (yalnızca "son durum" yuvası; gönderim ayrı thread).

## Hızlı bakış

| Ne | Nerede |
| :--- | :--- |
| PC uygulaması | `.venv\Scripts\python.exe main.py` |
| Testler | `.venv\Scripts\python.exe -m pytest tests` |
| TV uygulaması | `android/nexus-tv/` (Kotlin, `gradlew.bat assembleDebug`) |
| Android araçları | `D:\android` (JDK 17, SDK, emülatör `nexus_gtv`) |
| Paket + arkadaş rehberi | `packaging\build.ps1` → `packaging\dist\NEXUS-TV-<tarih>-win64.zip` + `NEXUS TV - Kurulum Rehberi.pdf`. Rehber kaynağı `packaging/TV_KURULUM.html` (pakette `BENI OKU - Kurulum Rehberi.html`). Paket varsayılanı: Groq'lu Akıllı Zincir, TV'ye gönderme açık, GTA 6 sözlüğü seçili. |

## Mimari (TV eklentisi)

- `core/tv_protocol.py` — PC→TV mesajları (v1, satır başına UTF-8 JSON), `detect_content_rect` (Chiaki siyah bantları), doku kodlama (ikon PNG, buzlu cam JPEG q80, SHA1 anahtarlı, bağlantı başına bir kez).
- `core/tv_bridge.py` — `TvBridge`: TCP 47820 + UDP beacon 47821, yalnız özel ağ adresleri, "son durum" yuvası (hattı bloklamaz), ping/pong gecikme, `clients()/stats()/log_lines()`.
- `ui/qt/controller.py` — `apply_tv_bridge()`, `_on_boxes_ready` köprüye yollar (`pipeline.content_rect`), mod değişince/duraklatınca TV temizlenir; `text_ready` yalnız hybrid/subtitle_only'de TV'ye gider.
- `core/tv_setup.py` + `ui/qt/tv_setup_window.py` — "TV'ye Kur" sihirbazı (adb indir, pair/connect, install, appops izni, başlat; Türkçe hata eşlemesi).
- `core/tv_diagnostics.py` — tanı zip'i; `*_api_key`/`*_key`/`token` alanları boşaltılır ve tüm dosyalarda değerleri taranır.
- `android/nexus-tv/core` — saf Kotlin (JVM testli): protokol, tuş etiketleri, metin sığdırma (`patch_overlay` ile aynı), `BridgeClient` (2 sn yeniden deneme, kopunca 3 sn'de temizleme, 7 sn sessizlik = koptu).
- `android/nexus-tv/app` — `OverlayService` (TYPE_APPLICATION_OVERLAY, NOT_FOCUSABLE|NOT_TOUCHABLE → kumanda alttaki uygulamaya geçer), `PatchView`, `MainActivity`, `CalibrationActivity`, `Discovery`.

## Durum (2026-11-29)

- PC tarafı + TV uygulaması tamam; Python testleri `pytest tests`, Kotlin `gradlew.bat :core:test`.
- Emülatörde (Google TV, Android 14) doğrulandı: yamalar başka uygulamanın üstünde, buzlu cam + R2 ikonu, D-pad geçişi, PC kapanınca 3 sn'de temizleme, beacon ile otomatik bulma, alt şerit + dondur rozeti, sihirbazın adb adımları.
- **Gerçek TV'de doğrulanmadı** (elde yok; arkadaş testi): HDMI girişinin üstüne çizim, overscan/hizalama, gerçek gecikme, Android 11+ eşleştirme kodu akışı.
- Emülatör: `D:\android\avd\nexus_gtv` (ANDROID_AVD_HOME=D:\android\avd). Emülatöre PC beacon'ı için `adb emu redir add udp:47821:47821`, TV'den PC = `10.0.2.2`.
