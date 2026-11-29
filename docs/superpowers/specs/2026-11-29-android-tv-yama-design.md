# NEXUS TV — Android TV / Google TV Yama Katmanı (Tasarım)

Tarih: 2026-11-29 · Durum: Onaylandı (2026-11-29; ayrı uygulama NEXUS TV; buzlu cam geri eklendi, test elde TV olmadan)

## 0. Ayrı uygulama (kullanıcı kararı, 2026-11-29)

Bu iş **NEXUS AI'nin içine değil, ayrı bir program olarak** yapılır: **NEXUS TV**, klasör
`D:\nexus-tv`, kendi git deposu. Kullanıcı mevcut NEXUS AI'yi (`D:\nexus2-anti`) oyun oynarken
kullanmaya devam ediyor; o klasöre hiçbir şey yazılmaz. Gerekli kod (yakalama, OCR, çeviri, DB,
tuş ikonları, arayüz) ve veriler (sözlük DB'leri, GTA 6 bağlam dosyaları) buraya kopyalanmıştır
ve burada değiştirilir. Kimlik: `APP_NAME = "NEXUS TV"`, `%APPDATA%\NEXUS TV`, `NEXUS_TV_HOME`;
ayarlar sıfırdan (anahtarlar boş), varsayılan sözlük `data/gta6_ceviri.db`. Aşağıdaki
`core/...`, `ui/...`, `android/...` yolları NEXUS TV deposuna göredir.

## 1. Amaç ve neden

Uygulama, kullanıcının **Google TV'li televizyonu olan 3–4 arkadaşı** için yapılıyor; arkadaşlar
bitmiş hâlini kendi evlerinde deneyecek, sorun çıkarsa uzaktan bakılacak. Kullanıcının kendisinde
Google TV yok. Amaç: GTA 6'yı (PS5) **televizyonda, orijinal görüntü kalitesinde** oynarken NEXUS'un
Türkçe çevirilerinin **doğrudan oyunun üstünde** görünmesini istiyor. Bugün yama yalnızca PC
ekranında çiziliyor; oyunu TV'de oynamak için ya PC ekranına bakmak ya da kalite kaybını kabul
etmek gerekiyor.

Kurgu (kullanıcının önerisi):

```
PS5 ──HDMI──────────────────────────────► TV (Google TV dahili, orijinal 4K/HDR)
 │                                          ▲
 └─Remote Play (Chiaki-ng)─► PC              │ ev ağı (Wi-Fi/LAN)
      Chiaki penceresi → NEXUS (OCR + çeviri, bugünkü hat aynen)
                         └► TvBridge: kutuları gönderir ──┘
                            TV uygulaması saydam katmanda üstüne çizer
```

## 2. Hedefler / hedef olmayanlar / anti-hedefler

**Hedefler**
- TV'deki PS5 görüntüsünün üstünde, PC'deki `PatchOverlayWindow` ile aynı kutuları (yer,
  Türkçe metin, konuşmacı, renk, satır içi tuş ikonu) çizmek.
- `full_patch`, `hybrid` ve `subtitle_only` modlarının üçünün de TV'de çalışması.
- TV uygulaması PC'yi ağda kendisi bulsun; kumandayla aç/kapat ve hizalama yapılsın.
- **Teknik bilgisi az bir arkadaşın kurabilmesi:** TV'ye kurulum ve izin verme PC'deki NEXUS'tan
  birkaç tıkla yapılsın (komut satırı yok).
- **Uzaktan sorun giderme:** bir şey ters giderse arkadaş tek tuşla bir tanı raporu üretip gönderebilsin.

**Hedef olmayanlar (v1)**
- TV'de OCR ya da çeviri yapmak (TV yalnızca çizer).
- PC'siz, tamamen bağımsız çalışan TV uygulaması (ileride ayrı proje).
- Google Play'de yayınlamak (APK yan yükleme ile kurulur).
- Renkli kelime (highlight) çizimi (AGENTS.md TODO'su; PC'de de henüz yok).

**Anti-hedefler (çalışsa bile başarısızlık sayılır)**
- TV'deki oyun görüntüsünün kalitesine/gecikmesine dokunmak (PS5 → TV hattına hiçbir şey girmez).
- Mevcut PC hattını yavaşlatmak: altyazı hattı TV yüzünden asla beklememeli.
- API anahtarlarının ya da ayar dosyasının TV'ye gitmesi.
- TV katmanının kumanda tuşlarını yutması (oyun dışı TV kullanımını bozması).

## 3. Kısıtlar

- **Android TV HDMI girişini uygulamalara vermez:** görüntü donanım katmanında oynatılır,
  ekran yakalama siyah döner. Bu yüzden okuma işi PC'de, Chiaki görüntüsünden yapılır.
- **Üstte gösterme izni:** `TYPE_APPLICATION_OVERLAY` için `SYSTEM_ALERT_WINDOW` gerekir.
  Google TV bunu ayarlar menüsünde göstermeyebilir; ADB ile verilir:
  `adb shell appops set <paket> SYSTEM_ALERT_WINDOW allow`.
- **Chiaki penceresi PC'de görünür olmalı:** `WindowSource` ekran bölgesi yakalar; küçültülmüş
  ya da üstü kapalı pencere okunamaz (üstteki pencereler `_mask_occluders` ile siyaha boyanır —
  AGENTS.md değişmez kural 6, korunur).
- **Gecikme:** Remote Play görüntüsü TV'nin gerisinden gelir; Türkçe yazı TV'de altyazıdan
  sonra belirir ve altyazı kalktıktan biraz sonra silinir. Süre ölçülmeden rakam verilmez.
- **Ağ:** PS5 ↔ PC doğrudan kablo kurulumunda (`tools/setup_ps5_direct.bat`, 192.168.100.x)
  TV'nin PC'ye ev ağı üzerinden (ikinci arayüz) ulaşabilmesi gerekir.
- **Derleme araçları yok:** Bilgisayarda yalnızca Java 8 var; Android SDK, `adb`, Gradle yok.
  JDK 17 + Android komut satırı araçları + platform-tools kurulumu gerekir (indirme →
  uygulama başlarken kullanıcı onayıyla).
- **Elde test edilecek TV yok.** Arkadaşların TV modelleri ve Android sürümleri bilinmiyor
  (Google TV televizyonun içinde, kutu değil). `minSdk 28` (Android 9) hedeflenir. Geliştirme
  sırasında **Android TV / Google TV emülatörü** (Android SDK) ile test edilir; emülatörde HDMI
  girişi olmadığından "HDMI'nin üstüne çizim" ancak arkadaşların TV'sinde doğrulanır.
- **Doğrulandı (kullanıcı):** Chiaki bağlıyken PS5 TV'ye görüntü vermeye devam ediyor.
- **İnternet/ev ağı iyi:** buzlu cam dokuları gibi ek veri göndermek sorun değil.

## 4. Yaklaşımlar

| Yaklaşım | Artı | Eksi | Karar |
|---|---|---|---|
| Passthrough'lu capture card: PS5 → kart → TV, kart USB → PC | Kalite tam | Kullanıcının kartında iki çıkış/passthrough yok | Reddedildi |
| Her şey TV'de (Chiaki-ng Android fork + TV'de OCR) | PC gerekmez | Görüntü Remote Play kalitesine düşer; tüm hat Kotlin'e yeniden yazılır; TV işlemcisinde OCR yavaş | Reddedildi (ileride ayrı proje olabilir) |
| PC HDMI → TV, NEXUS tam ekran | Kod gerekmez | Görüntü PC'den geçtiği için kalite/gecikme kaybı | Reddedildi |
| **PS5 HDMI → TV + Chiaki → PC'de okuma + TV'de saydam katman** | Kalite tam, ek donanım yok, mevcut hat aynen kalır | PC açık olmalı; yazı biraz geç gelir; ADB ile izin gerekir | **Seçildi (kullanıcının önerisi)** |

## 5. Tasarım

### 5.1 PC tarafı — `core/tv_bridge.py` (yeni)

- `TvBridge` sınıfı, kendi thread'inde çalışan bir TCP sunucusu (varsayılan port `47820`) ve
  saniyede bir UDP yayın beaconu (`47821`, içerik: `{"app":"nexus","v":1,"port":47820,"name":<bilgisayar adı>}`).
- Yalnızca özel ağ adreslerinden (10/8, 172.16/12, 192.168/16, 127/8) gelen bağlantıları kabul eder.
- **Hattı bloklamaz:** `publish_*` çağrıları yalnızca "son durum"u bir değişkene yazar ve
  olay bayrağını kaldırır; gönderim thread'i her zaman en yeni durumu yollar, araya kalanlar
  düşer. Aynı durum ard arda gelirse gönderilmez. Saniyede en fazla ~20 mesaj.
- Bağlantı: `ui/qt/controller.py` içinde `_on_boxes_ready`, `text_ready`, `freeze_changed`
  ve `set_patch_mode` yanına bir satırlık `tv_bridge.publish_*` çağrıları eklenir. PC'deki
  `PatchOverlayWindow` aynen çalışmaya devam eder (ayarla kapatılabilir).
- **Video alanı tespiti:** Chiaki penceresi 16:9 değilse karede siyah bant olur. Köprü,
  kareden siyah bantları (satır/sütun ortalaması eşik altı) birkaç saniyede bir ölçüp kutuları
  bu **içerik dikdörtgenine** göre 0–1 aralığına normalize eder. Bulamazsa tüm kareyi kullanır.
  Ölçüm `core/pipeline.py` dünya döngüsünde (~2 sn'de bir, küçültülmüş karede) yapılır ve
  `pipeline.content_rect` özniteliğine yazılır; `on_boxes` imzası değişmez, controller bu
  özniteliği okuyup köprüye verir. Kutu koordinatları (`smoothed_bbox`) kare pikselidir.
- Birden fazla TV bağlanabilir; her mesaj hepsine gönderilir. İkonlar (`rgb` numpy) PNG'ye
  `cv2.imencode` ile çevrilir (RGB→BGR), SHA1 anahtarıyla bağlantı başına bir kez gönderilir.

**Yeni ayarlar (`core/config_manager.py → DEFAULT_SETTINGS`)**

| Anahtar | Varsayılan | Anlamı |
|---|---|---|
| `tv_bridge_enabled` | `False` | Köprü açık/kapalı |
| `tv_bridge_port` | `47820` | TCP portu (beacon = port+1) |
| `tv_pc_overlay` | `True` | PC'de de yama çizilsin mi |

Ayarlar > (yeni) "TV" sekmesi: aç/kapat, port, bağlı TV sayısı/adı, son ölçülen gecikme.

### 5.2 Mesaj protokolü v1 (TCP, satır başına bir JSON, UTF-8)

PC → TV:
- `{"type":"hello","v":1,"name":"..."}` — bağlanınca.
- `{"type":"icon","key":"<sha1>","png":"<base64>"}` — bir ikon ilk kez kullanılmadan önce
  bir kez; TV önbelleğe alır.
- `{"type":"blur","key":"<sha1>","jpg":"<base64>"}` — kutunun buzlu cam dokusu
  (`style.blurred_rgb`, `core/text_filter.py` üretir), JPEG kalite ~80, bağlantı başına bir kez.
  TV en son kullanılan ~200 dokuyu tutar.
- `{"type":"frame","seq":N,"mode":"full_patch|hybrid|subtitle_only","boxes":[...]}` — **tam
  durum** (boş liste = temizle). Her kutu:
  `{"id","x","y","w","h"` (0–1, içerik dikdörtgenine göre)`,"text","speaker","is_subtitle",
  "line_count","align","bg":[r,g,b],"fg":[r,g,b],"blur":"<key>|null","opacity":0–100,
  "icons":[{"token","key"}]}`.
  `is_proper_noun` olan ve çevirisi boş kutular gönderilmez (PC katmanıyla aynı kural).
- `{"type":"subtitle","text":"...","source":"..."}` — `hybrid`/`subtitle_only` alt HUD metni
  (boş metin = gizle).
- `{"type":"freeze","active":true|false}`
- `{"type":"ping","t":<ms>}` ↔ TV `{"type":"pong","t":<ms>}` — gecikme ölçümü.

TV bilinmeyen alanları/türleri yok sayar (ileri uyumluluk).

### 5.3 TV uygulaması — `android/nexus-tv/` (yeni, Kotlin)

- Paket: `com.nexus.tvyama`, `minSdk 28`, Gradle wrapper ile derlenir, harici kütüphane yok
  (yalnızca AndroidX çekirdek). Leanback başlatıcı ikonu ve banner'ı olur.
- **Ana ekran (Activity):** bağlantı durumu, bulunan PC, elle IP girişi (yedek), izin durumu
  ve izin yoksa ADB komutu, "Başlat/Durdur", "Hizala", saydamlık ve yazı boyutu çarpanı.
- **Ön plan servisi:** tam ekran saydam `TYPE_APPLICATION_OVERLAY` penceresi,
  `FLAG_NOT_FOCUSABLE | FLAG_NOT_TOUCHABLE | FLAG_LAYOUT_IN_SCREEN` — kumanda tuşları TV'ye geçer.
  Uygulamadan çıkınca da çalışır; HDMI girişine geçildiğinde katman üstte kalır.
- **Keşif:** `MulticastLock` ile UDP beacon dinlenir; ilk bulunan PC'ye bağlanılır, adres
  saklanır. Bağlantı koparsa 2 sn'de bir yeniden denenir; kopukken ekran 3 sn sonra temizlenir.
- **Çizim (`PatchView`):** `paintEvent` mantığının taşınması — önce **buzlu cam dokusu**
  (`blur` anahtarı varsa kutuya gerilerek çizilir), üstüne yuvarlak köşeli zemin (`bg`,
  PC'deki `chameleon_opacity` ayarıyla aynı saydamlık), metni kutuya sığana kadar
  küçültüp sarma, altyazıda ortalama, konuşmacı ön eki rengi (sarı metinde camgöbeği, diğerinde
  altın), kontur, `[R2]` etiketlerinin yerine satır içi ikon (yoksa hap/pill). Yazı tipi sistem
  Roboto (Türkçe karakterler tam).
- **Hizalama:** test deseni (köşe işaretleri + örnek altyazı) üzerinde D-pad ile kaydırma ve
  ölçek; `SharedPreferences`'ta saklanır. TV'nin overscan'ini telafi eder.
- **Alt HUD:** `subtitle` mesajları ekranın altında ortalı, yarı saydam bir şeritte.

### 5.4 PC'den TV kurulum sihirbazı (yeni) — `core/tv_setup.py` + `ui/qt/tv_setup_window.py`

Arkadaşlar komut satırı kullanmayacağı için TV'ye kurulum NEXUS'un içinden yapılır
(Ayarlar > TV > "TV'ye Kur"):

1. Sihirbaz, TV'de Geliştirici seçeneklerinin nasıl açılacağını resimli/adımlı anlatır
   (Ayarlar > Sistem > Hakkında > "Android TV OS derlemesi"ne 7 kez bas → Geliştirici seçenekleri
   → "Kablosuz hata ayıklama" ya da "Ağ üzerinden hata ayıklama").
2. `adb` yoksa Google'ın resmî platform-tools paketini **kullanıcının tıklamasıyla** indirir
   (`%LOCALAPPDATA%\NEXUS TV\platform-tools`). Pakete gömülmez.
3. TV'yi bağlar: Android 11+ için eşleştirme kodu ekranı (`adb pair ip:port kod` → `adb connect`),
   eski TV'ler için `adb connect ip:5555`. TV IP'si elle girilir; UDP ile bulunan TV'ler
   (uygulama zaten kuruluysa) listede önerilir.
4. `adb install -r nexus-tv.apk` (APK NEXUS paketinin içinde gelir), ardından
   `adb shell appops set com.nexus.tvyama SYSTEM_ALERT_WINDOW allow`, uygulamayı başlatır.
5. İzin ADB ile verilemezse TV uygulaması `ACTION_MANAGE_OVERLAY_PERMISSION` ekranını açmayı
   dener; o ekran yoksa ekranda sihirbazın adımını tekrar göstermesini söyler.

Her adımın sonucu ekranda Türkçe ve anlaşılır gösterilir ("TV bulunamadı: TV ile bilgisayar
aynı ağda mı?" gibi). Ham `adb` çıktısı tanı raporuna gider.

### 5.5 Uzaktan sorun giderme — tanı raporu

- PC: Ayarlar > TV > "Tanı raporu oluştur" → Masaüstüne `NEXUS_TV_tani_<tarih>.zip`:
  köprü günlüğü (bağlantılar, hatalar, gecikme istatistikleri), **anahtarları silinmiş** ayarlar
  (`*_api_key` alanları boşaltılır), NEXUS ve TV uygulaması sürümleri, ADB bağlıysa TV modeli /
  Android sürümü / `adb logcat -d` içinden yalnızca uygulamanın etiketleri.
- TV: ana ekranda "Durum" bölümü — PC adresi, bağlantı durumu, son mesaj zamanı, izin durumu,
  ekran çözünürlüğü, sürüm. Arkadaş fotoğrafını çekip gönderebilir.
- `hello` mesajı iki tarafın sürümünü taşır; protokol sürümü uyuşmazsa iki tarafta da uyarı çıkar.

### 5.6 Arkadaşın kullanım akışı (`packaging/TV_KURULUM.md`)

1. NEXUS'u kur (mevcut `packaging/KURULUM.md`, kendi API anahtarlarıyla).
2. Bir kerelik: Ayarlar > TV > "TV'ye Kur" sihirbazı.
3. Her oyunda: Chiaki ile PS5'e bağlan, NEXUS'ta kaynak = Chiaki penceresi, Ayarlar > TV > aç;
   TV'de NEXUS TV'yi aç → Başlat → PS5'in HDMI girişine geç.

## 6. Aşamalar

Elde TV olmadığı için doğrulama emülatörde ve arkadaş testinde yapılır.

0. **Araçlar (indirme → kullanıcı onayıyla):** JDK 17, Android SDK komut satırı araçları,
   platform-tools, bir Google TV / Android TV emülatör imajı. Emülatör hızlandırması için Windows
   Hypervisor Platform açık değilse açılması gerekebilir (sistem ayarı → kullanıcı onayıyla).
1. **PC köprüsü:** protokol, buzlu cam ve ikon dokuları, içerik dikdörtgeni, ayarlar, birim
   testleri, sahte istemci (`tools/tv_bridge_client.py`, gelen mesajları yazdırır).
2. **TV uygulaması:** servis, keşif, bağlantı, `PatchView` (buzlu cam + zemin + metin + ikon),
   alt HUD. Emülatörde başka bir uygulamanın üstüne çizerek test (emülatör PC'ye `10.0.2.2`
   ile bağlanır; UDP keşif emülatörde çalışmayabilir, elle IP yolu test edilir).
3. Hizalama ekranı, gecikme ölçümü, PC Ayarlar > TV sekmesi.
4. PC kurulum sihirbazı + tanı raporu (sihirbaz emülatöre karşı uçtan uca denenir).
5. Paketleme: APK derlemesi `packaging/build.ps1`'e, APK NEXUS paketine; `TV_KURULUM.md`;
   AGENTS.md/README güncellemesi. Arkadaşlara verilecek deneme paketi.
6. **Arkadaş testi:** 3–4 kişi dener; gelen tanı raporlarına göre düzeltilir. HDMI girişinin
   üstüne çizim, overscan/hizalama ve gerçek gecikme burada ilk kez doğrulanır.

## 7. Test

- Python: protokol serileştirme (normalize, boş/özel isim kutularının elenmesi, ikon/buzlu cam
  anahtarı tekilliği), içerik dikdörtgeni tespiti (sentetik siyah bantlı kareler), "son durum"
  kuyruğunun hattı bloklamaması (yavaş istemciyle), tanı raporunda anahtar sızmaması.
  `tests/test_tv_bridge.py`, `tests/test_tv_setup.py` (adb çağrıları sahte).
- Android: `PatchView` metin sığdırma/sarma ve protokol ayrıştırma için JVM birim testleri;
  emülatörde elle (ekran görüntüsüyle) çizim kontrolü.
- Uçtan uca: PC + emülatör (kayıtlı bir GTA 6 videosu PotPlayer'da Chiaki yerine kaynak olur);
  son doğrulama arkadaşların TV'sinde.

## 8. Güvenlik

- Köprü yalnızca çevrilmiş metin, konum, ikon PNG'leri ve küçük buzlu cam dokuları gönderir;
  ayar, anahtar ya da tam kare göndermez. Yalnızca özel ağ adresleri kabul edilir. v1'de
  eşleştirme kodu yok.
- Tanı raporu anahtarları boşaltır ve testle doğrulanır.
- Değişmez kurallar 5 ve 7 aynen geçerli.

## 9. Uygulayıcıya bırakılanlar / benim kararlarım (kullanıcı düzeltebilir)

- Port numaraları, beacon aralığı, mesaj hızı sınırı, yeniden bağlanma süreleri, doku önbellek boyu.
- TCP + JSON satırları (WebSocket yerine): Python ve Android'de ek kütüphane gerektirmez.
- Buzlu cam TV'de de çizilir (kullanıcı istedi); doku PC'deki gibi kutu başına bir kez üretilir,
  JPEG olarak gönderilir.
- PC'deki yama varsayılan olarak çizilmeye devam eder (`tv_pc_overlay: True`).
- Eşleştirme/şifreleme yok (yalnızca ev ağı).
- `adb` NEXUS paketine gömülmez, sihirbaz ilk kullanımda Google'dan indirir (lisans nedeniyle).
- TV kurulumu PC'deki sihirbazla yapılır; TV'de ayrı bir "kurulum" uygulaması yoktur.
