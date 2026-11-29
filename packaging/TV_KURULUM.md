# NEXUS TV — Google TV'de Türkçe Yama Kurulumu

Bu rehber, PS5'i **HDMI ile Google TV'li televizyona** bağlı oynarken Türkçe çevirinin
**doğrudan oyunun üstünde** görünmesi içindir. Görüntü kalitesi değişmez: PS5 → TV kablosuna
hiçbir şey girmez. Çeviriyi bilgisayardaki NEXUS TV yapar, TV'deki küçük uygulama yalnızca çizer.

```
PS5 ──HDMI──────────────► TV (oyun, orijinal kalite)
 └─Remote Play (Chiaki)─► Bilgisayar: NEXUS TV okur + çevirir ──ev ağı──► TV uygulaması üstüne çizer
```

## Gerekenler

- Google TV / Android TV **dahili** televizyon (ayrı TV kutusu değil — kutu HDMI girişinin üstüne çizemez).
- Windows bilgisayar: NEXUS TV (bu paket) ve **Chiaki-ng** (PS5 uzaktan oynatma).
- TV ve bilgisayar **aynı ev ağında** (Wi-Fi veya kablo).

## 1. Bilgisayar (bir kerelik)

1. Paketi bir klasöre çıkarın, `NEXUS TV.exe`yi açın. `KURULUM.md`deki adımlarla API anahtarlarınızı girin.
   GTA 6 sözlüğü pakette gelir ve seçili olarak açılır (sözlükte olan satırlar anında, diğerleri yapay zekayla çevrilir).
2. Chiaki-ng ile PS5'e bağlanın (NEXUS TV'deki Chiaki yardımcısı yol gösterir).
3. NEXUS TV'de kaynak olarak **Chiaki penceresini** seçin. Pencere ekranda **görünür** kalmalı
   (küçültmeyin, üstüne başka pencere gelmesin; ikinci monitör ya da ekranın bir köşesi yeterli).
4. **Ayarlar > TV > "TV'ye yama gönder"** işaretleyin.
   Windows "Güvenlik duvarı" sorarsa **Özel ağlar** için **İzin ver** deyin. Ev ağınızın Windows'ta
   **Özel** profilde olduğundan emin olun (Ayarlar > Ağ ve İnternet > bağlı ağ > Ağ profili türü).

## 2. TV'ye uygulamayı kurmak (bir kerelik, ~5 dakika)

NEXUS TV'de **Ayarlar > TV > "TV'ye Kur…"** sihirbazını açın ve sırayla:

1. **TV'de geliştirici seçenekleri:** TV Ayarlar > Sistem > Hakkında > "Android TV OS derlemesi"ne
   7 kez basın. Sonra Ayarlar > Sistem > Geliştirici seçenekleri > **USB hata ayıklama**yı açın.
   "Kablosuz hata ayıklama" varsa onu da açıp içine girin.
2. Sihirbazda **"adb'yi indir"** (Google'ın küçük aracı, bir kez).
3. TV'nin **IP adresini** yazın (TV Ayarlar > Ağ ve İnternet > bağlı ağ).
   - "Kablosuz hata ayıklama" olan TV: o ekrandaki **bağlantı portunu**, "Eşleştirme koduyla cihaz
     eşleştir"deki **eşleştirme portu ve kodu** yazıp **"Eşleştir ve bağlan"**.
   - Olmayan (eski) TV: **"Bağlan (eski TV)"**. TV'de "hata ayıklamaya izin ver?" sorusu çıkarsa
     **"Her zaman izin ver"** işaretleyip onaylayın.
4. **"Kur ve başlat"**. Uygulama kurulur, ekranın üstünde gösterme izni verilir ve açılır.

## 3. Her oyunda

1. Bilgisayarda Chiaki → PS5'e bağlan, NEXUS TV'de başlat.
2. TV'de **NEXUS TV** uygulamasını açın → **Başlat**. "Bağlı ✓" yazmalı.
3. TV'de PS5'in **HDMI girişine** geçin ve oynayın. Türkçe yazılar oyunun üstünde belirir.

İpuçları:
- TV görüntü ayarlarında PS5 girişi için **"Ekran boyutu: Tam piksel / Just Scan"** seçin;
  yazılar oyundaki yerine tam oturur. Yine kayıyorsa uygulamadaki **Hizala** ekranını kullanın.
- Zemin koyuluğu ve yazı boyutu TV uygulamasındaki **Zemin ±** ve **Yazı ±** düğmeleriyle ayarlanır.
- Remote Play görüntüsü TV'nin biraz gerisinden gelir; Türkçe yazı, altyazı TV'de belirdikten
  kısa süre sonra çıkar. Bu normaldir.

## Sorun olursa

| TV'de gördüğünüz | Ne yapmalı |
| :--- | :--- |
| "Bilgisayar aranıyor…" | Bilgisayarda Ayarlar > TV > "TV'ye yama gönder" açık mı? TV ile bilgisayar aynı ağda mı? Olmazsa TV uygulamasına bilgisayarın IP adresini elle yazın. |
| "Bilgisayar bulundu ama bağlanılamadı" | Windows güvenlik duvarında NEXUS TV'ye **özel ağ** izni verin ve Windows Ayarlar > Ağ ve İnternet'te bağlı ağın profilinin **Özel** olduğundan emin olun (Ortak ise izin işe yaramaz). |
| "Bilgisayara ulaşılamıyor" | Bilgisayarda NEXUS TV açık ve "TV'ye yama gönder" işaretli mi? TV uygulamasına yazdığınız IP doğru mu? |
| "İzin: YOK" | Bilgisayardaki "TV'ye Kur" sihirbazının 4. adımını tekrar çalıştırın. |
| "Sürüm uyuşmuyor" | TV uygulamasını ve NEXUS TV'yi aynı paketten güncelleyin ("Kur ve başlat" tekrar). |
| Yazılar yanlış yerde | TV'de "Tam piksel / Just Scan", sonra gerekirse **Hizala**. |

Hâlâ olmuyorsa: bilgisayarda **Ayarlar > TV > "Tanı raporu oluştur"** → Masaüstüne düşen
`NEXUS_TV_tani_….zip` dosyasını ve TV ekranının bir fotoğrafını gönderin.
API anahtarlarınız rapora **girmez**.
