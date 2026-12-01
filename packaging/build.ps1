<#
NEXUS TV — Windows dağıtım paketi derleyici.

Kullanım (depo kökünden veya herhangi bir yerden):
    powershell -ExecutionPolicy Bypass -File packaging\build.ps1
    powershell -ExecutionPolicy Bypass -File packaging\build.ps1 -NoZip     # yalnız klasör
    powershell -ExecutionPolicy Bypass -File packaging\build.ps1 -Clean     # önbelleği sil

Çıktı:
    packaging\dist\NEXUS TV\NEXUS TV.exe            (one-folder uygulama)
    packaging\dist\NEXUS-TV-<tarih>-win64.zip       (arkadaşa gönderilecek dosya)

Gereksinim: global Python 3.13 ortamında requirements.txt + paddlepaddle-gpu 3.4.0 (cu129)
ve ~/.paddlex/official_models altında PP-OCRv6 tiny/small/medium det+rec modelleri.
PyInstaller, global ortamı bozmamak için packaging\.venv (--system-site-packages) içine kurulur.
#>
param(
    [switch]$NoZip,
    [switch]$Clean,
    [switch]$WithDictionaries,
    [string]$Python = "python",
    [switch]$NoApk,
    [string]$JavaHome = "D:\android\jdk-17",
    [string]$AndroidSdk = "D:\android\sdk"
)
$ErrorActionPreference = "Stop"
$Pack = $PSScriptRoot
$Repo = Split-Path $Pack -Parent
$Venv = Join-Path $Pack ".venv"
$VPy = Join-Path $Venv "Scripts\python.exe"
$Work = Join-Path $Pack "build"
$Dist = Join-Path $Pack "dist"
$App = Join-Path $Dist "NEXUS TV"

function Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }

# 1) Derleme ortamı (global site-packages'ı görür, sadece PyInstaller eklenir)
if (-not (Test-Path $VPy)) {
    Step "Derleme venv'i oluşturuluyor ($Venv)"
    & $Python -m venv --system-site-packages $Venv
    if ($LASTEXITCODE) { throw "venv oluşturulamadı" }
}
& $VPy -m PyInstaller --version 2>$null | Out-Null
if ($LASTEXITCODE) {
    Step "PyInstaller kuruluyor"
    & $VPy -m pip install --disable-pip-version-check -q "pyinstaller>=6.11"
    if ($LASTEXITCODE) { throw "PyInstaller kurulamadı" }
}

if ($Clean -and (Test-Path $Work)) { Remove-Item -Recurse -Force $Work }
if (Test-Path $App) { Remove-Item -Recurse -Force $App }

# 2) PyInstaller (one-folder)
Step "PyInstaller derlemesi (birkaç dakika sürer)"
$t0 = Get-Date
Push-Location $Pack
try {
    & $VPy -m PyInstaller --noconfirm --log-level WARN --workpath $Work --distpath $Dist (Join-Path $Pack "nexus.spec")
    if ($LASTEXITCODE) { throw "PyInstaller başarısız (çıkış $LASTEXITCODE)" }
} finally { Pop-Location }

# 3) Yazılabilir kullanıcı verisi exe'nin yanına (paket içine değil)
Step "config / data / assets kopyalanıyor"
# NEXUS TV: GTA 6 sözlüğü her zaman pakette ve varsayılan seçili (arkadaşlar GTA 6 oynuyor)
$cfgArgs = @((Join-Path $Pack "make_default_config.py"), $Repo, (Join-Path $App "config"), "--db", "gta6_ceviri.db")
& $VPy @cfgArgs
if ($LASTEXITCODE) { throw "Temiz config üretilemedi" }

$DataOut = Join-Path $App "data"
New-Item -ItemType Directory -Force $DataOut | Out-Null
# GTA 6 sözlüğü (gta6_ceviri.db) her zaman pakete girer; diğer sözlükler yalnız -WithDictionaries ile.
# translation_cache.db (kişisel önbellek), nvdia_api.txt (sır), argos modeli asla kopyalanmaz.
Copy-Item (Join-Path $Repo "data\gta6_ceviri.db") $DataOut -Force
if ($WithDictionaries) {
    $Dbs = @("nexus_golden.db", "oyun_ceviri.db") +
           (Get-ChildItem (Join-Path $Repo "data") -Filter "rdr2_ceviri*.db" | ForEach-Object Name)
    foreach ($db in $Dbs) {
        $src = Join-Path $Repo "data\$db"
        if (Test-Path $src) { Copy-Item $src $DataOut -Force } else { Write-Warning "DB yok: $db" }
    }
}
Copy-Item (Join-Path $Repo "assets") $App -Recurse -Force
New-Item -ItemType Directory -Force (Join-Path $App "tools") | Out-Null
Copy-Item (Join-Path $Repo "tools\setup_ps5_direct.bat") (Join-Path $App "tools") -Force
Copy-Item (Join-Path $Pack "KURULUM.md") $App -Force
# Arkadaş rehberi: tarayıcıda açılan tek sayfa (en üstte görünsün diye "BENI OKU")
$Guide = Join-Path $Pack "TV_KURULUM.html"
Copy-Item $Guide (Join-Path $App "BENI OKU - Kurulum Rehberi.html") -Force

# 3b) TV uygulaması (APK) → <paket>\tv\nexus-tv.apk (TV'ye Kur sihirbazı buradan kurar)
if (-not $NoApk) {
    Step "TV uygulaması (APK) derleniyor"
    $AndroidDir = Join-Path $Repo "android\nexus-tv"
    if (-not (Test-Path (Join-Path $JavaHome "bin\java.exe"))) { throw "JDK 17 bulunamadı: $JavaHome (-JavaHome ile verin ya da -NoApk)" }
    if (-not (Test-Path $AndroidSdk)) { throw "Android SDK bulunamadı: $AndroidSdk (-AndroidSdk ile verin ya da -NoApk)" }
    $env:JAVA_HOME = $JavaHome
    $env:ANDROID_HOME = $AndroidSdk
    if (-not $env:GRADLE_USER_HOME) { $env:GRADLE_USER_HOME = Join-Path (Split-Path $AndroidSdk -Parent) "gradle-home" }
    # İmza: NEXUS_TV_KEYSTORE (+ _PASS) ortam değişkenleri varsa sürüm imzası, yoksa debug imzası.
    if (-not $env:NEXUS_TV_KEYSTORE) { Write-Warning "NEXUS_TV_KEYSTORE yok: APK debug imzasıyla imzalanacak (deneme için yeterli)." }
    Push-Location $AndroidDir
    try {
        & (Join-Path $AndroidDir "gradlew.bat") --quiet ":core:test" ":app:assembleRelease"
        if ($LASTEXITCODE) { throw "APK derlenemedi (çıkış $LASTEXITCODE)" }
    } finally { Pop-Location }
    $apk = Join-Path $AndroidDir "app\build\outputs\apk\release\app-release.apk"
    New-Item -ItemType Directory -Force (Join-Path $App "tv") | Out-Null
    Copy-Item $apk (Join-Path $App "tv\nexus-tv.apk") -Force
}

# 4) Sızıntı kontrolü: dağıtımda gerçek anahtar / kişisel dosya olmamalı
Step "Güvenlik kontrolü"
$bad = Get-ChildItem $App -Recurse -File -Include ".env", "*.env", "nvdia_api.txt", "translation_cache.db"
if ($bad) { throw "Dağıtımda olmaması gereken dosya: $($bad.FullName -join ', ')" }
if (-not (Test-Path (Join-Path $DataOut "gta6_ceviri.db"))) { throw "GTA 6 sözlüğü pakette yok!" }
$keyHits = Select-String -Path (Join-Path $App "config\*.json") -Pattern '"(groq|gemini|evren)_api_key"\s*:\s*"[^"]+"'
if ($keyHits) { throw "config içinde API anahtarı bulundu!" }

$sizeGB = (Get-ChildItem $App -Recurse -File | Measure-Object Length -Sum).Sum / 1GB
$mins = ((Get-Date) - $t0).TotalMinutes
Write-Host ("Klasör: {0}  ({1:N2} GB, {2:N1} dk)" -f $App, $sizeGB, $mins) -ForegroundColor Green

# 4b) Rehberin PDF'i: zip'in İÇİNE (uygulama klasörüne) ve ayrıca gönderilsin diye zip'in yanına.
# Edge varsa üretilir; yoksa atlanır (HTML rehber pakette zaten var).
$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
          "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
$pdf = Join-Path $App "NEXUS TV - Kurulum Rehberi.pdf"
if ($edge) {
    if (Test-Path $pdf) { Remove-Item $pdf -Force }
    $uri = ([System.Uri](Resolve-Path $Guide).Path).AbsoluteUri
    $p = Start-Process $edge -ArgumentList @("--headless", "--disable-gpu", "--no-pdf-header-footer",
        "--print-to-pdf=`"$pdf`"", $uri) -Wait -PassThru -WindowStyle Hidden
    if (Test-Path $pdf) {
        Copy-Item $pdf (Join-Path $Dist "NEXUS TV - Kurulum Rehberi.pdf") -Force
        Write-Host "Rehber PDF: $pdf (+ dist kopyası)" -ForegroundColor Green
    } else { Write-Host "Rehber PDF üretilemedi (Edge çıkış $($p.ExitCode)); HTML pakette." -ForegroundColor Yellow }
}

# 5) Zip (Inno Setup kurulu değil → taşınabilir zip; çıkarıp exe'yi çalıştırmak yeterli)
if (-not $NoZip) {
    Step "Zip oluşturuluyor"
    $zip = Join-Path $Dist ("NEXUS-TV-{0}-win64.zip" -f (Get-Date -Format "yyyyMMdd"))
    if (Test-Path $zip) { Remove-Item $zip -Force }
    $tar = Join-Path $env:SystemRoot "System32\tar.exe"
    if (Test-Path $tar) {
        # bsdtar: Compress-Archive'den çok daha hızlı, 2 GB üstü dosyaları destekler
        Push-Location $Dist
        try { & $tar -a -c -f $zip "NEXUS TV" } finally { Pop-Location }
        if ($LASTEXITCODE) { throw "zip oluşturulamadı" }
    } else {
        Compress-Archive -Path $App -DestinationPath $zip -CompressionLevel Optimal
    }
    Write-Host ("Zip: {0}  ({1:N2} GB)" -f $zip, ((Get-Item $zip).Length / 1GB)) -ForegroundColor Green
}
