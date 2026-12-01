# NEXUS TV — Başka Bilgisayara Kurulum

> **Google TV ile kullanım için asıl rehber: `BENI OKU - Kurulum Rehberi.html`** (çift tıklayın,
> tarayıcıda açılır). Bu dosya yalnız bilgisayar tarafının teknik ayrıntılarıdır.

Python veya başka bir şey kurmanız **gerekmez**. Her şey (Python, PaddleOCR, CUDA/cuDNN, OCR modelleri, sözlükler) paketin içindedir.

## 1. Kurulum

1. `NEXUS-TV-<tarih>-win64.zip` dosyasını **yazılabilir** bir klasöre çıkarın, örn. `D:\Oyunlar\NEXUS TV` veya Masaüstü.
   - `C:\Program Files` içine çıkarmayın. Çıkarırsanız da çalışır, ancak ayarlarınız ve önbellek `%APPDATA%\NEXUS TV` klasörüne yazılır.
   - Klasör yolunda Türkçe karakter olabilir. Yine de sorun yaşarsanız `D:\NEXUS TV` gibi basit bir yol deneyin.
2. `NEXUS TV\NEXUS TV.exe` dosyasını çalıştırın.
   - Windows SmartScreen "Windows bilgisayarınızı korudu" uyarısı verirse **Ek bilgi → Yine de çalıştır** seçin. Exe imzasız olduğu için bu uyarı normaldir.
3. İlk açılışta tanıtım ekranı gelir; en üstteki **Groq — Akıllı Zincir (önerilen)** altındaki kutuya Groq anahtarınızı yapıştırıp **Kaydet**'e basın (ücretsiz: https://console.groq.com/keys). Sonradan değiştirmek için: `F11` (Ayarlar) → **Çeviri** → **API anahtarları** → **Groq**.
   - Anahtar paketin içinde **gelmez**. Her kullanıcı kendi anahtarını girer.
   - İsterseniz exe'nin yanına `.env` dosyası koyabilirsiniz: `GROQ_API_KEY=gsk_...`

## 2. Ekran kartı (GPU / CPU)

Tek bir paket hem NVIDIA'lı hem NVIDIA'sız bilgisayarda çalışır:

| Bilgisayar | Ne olur? |
| :--- | :--- |
| NVIDIA RTX / GTX (ör. RTX 4050) | Altyazı OCR'ı GPU'da çalışır (~100 ms). |
| NVIDIA yok / AMD / Intel | OCR otomatik olarak CPU'ya geçer. Daha yavaştır ama çalışır. |

- NVIDIA kullanıyorsanız **ekran kartı sürücüsünü güncelleyin**. En az 528, tercihen 576 veya üstü bir sürüm kullanın (GeForce Experience / NVIDIA App → Sürücüler). Ayrıca CUDA Toolkit kurmanız **gerekmez**.
- Hangi cihazın kullanıldığını `logs\nexus.log` içindeki `[OCR] PaddleOCR hazır (... device=gpu ...)` satırından görebilirsiniz.
- Ayarlar → OCR sekmesinden altyazı ve dünya motorlarını ayrı ayrı `gpu`/`cpu` ve `tiny`/`small`/`medium` olarak değiştirebilirsiniz. Zayıf bir CPU'da dünya motorunu `tiny` yapmak hız kazandırır.

## 3. Kullanım (kısa)

- `F9` başlat/durdur · `F6` mod değiştir (Tam Yama / Hibrit / Sadece Altyazı) · `F7` dondur ve oku
- `F8` kilit · `F10` alanı yeniden seç · `F11` ayarlar · `F12` çıkış
- PS5 + Chiaki-ng: Ana ekranda **Pencere Seç…** ile Chiaki penceresini seçin.

## 4. Dosyalar nerede?

| Klasör | İçerik |
| :--- | :--- |
| `config\settings.json` | Ayarlarınız ve API anahtarınız (sadece sizin bilgisayarınızda) |
| `data\` | GTA 6 sözlüğü (`gta6_ceviri.db`, hazır seçili) ve öğrenme önbelleği. Sözlükte olmayan cümleleri AI (Groq) çevirir. |
| `tv\nexus-tv.apk` | TV uygulaması. Elle kurmayın; Ayarlar → TV → **TV'ye Kur…** sihirbazı kurar. |
| `logs\nexus.log` | Son çalıştırmanın günlüğü (`nexus.log.1` bir öncekinin) |
| `_internal\` | Programın kendisi. **Dokunmayın.** |

Güncelleme yaparken yeni zip'i aynı yere çıkarın ve `_internal` klasörünün üzerine yazın. `config` ve `data` klasörlerinizi korumak isterseniz bu ikisini yeni dosyalarla değiştirmeyin.

## 5. Sorun giderme

- **Program açılmıyor / hemen kapanıyor:** `NEXUS TV (Konsol).exe` dosyasını çalıştırın. Hata mesajı konsolda görünür. Ayrıca `logs\nexus.log` dosyasına bakın.
- **Çeviri gelmiyor:** API anahtarını Ayarlar → Çeviri sekmesinden kontrol edin. İnternet bağlantınızın olduğundan emin olun.
- **GPU kullanılmıyor:** Sürücüyü güncelleyin. Günlükte `CPU'ya dönülüyor` yazıyorsa yanındaki hata mesajına bakın.
- **Argos Translate (Çevrimdışı) motoru:** Bu pakette yoktur (çok büyük). Groq / Gemini / Google motorlarını kullanın.
- **Antivirüs exe'yi siliyor:** PyInstaller ile paketlenmiş imzasız programlarda yanlış alarm görülebilir. Klasörü antivirüs istisnalarına ekleyin.
