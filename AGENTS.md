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
