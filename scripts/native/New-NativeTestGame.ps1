# Tworzy izolowana kopie Gothic II Noc Kruka do testow natywnego backendu ZenBridge.
#
# Zrodlo gry (game\) jest tylko do odczytu. Kopia trafia do sandbox\native-regression\game
# (katalog ignorowany przez Git). Kopia zawiera:
#   - nakladke Union (sandbox\union-overlay, sumy w sandbox\union-overlay.sha256),
#   - wtyczke ZenBridgeNative.dll w System\Autorun (build\integration-native-x86),
#   - swiaty testowe w _work\Data\Worlds (OLDWORLD.ZEN, NEWWORLD.ZEN z Worlds_Addon,
#     NEWWORLD_BASE.ZEN z wersji bazowej),
#   - Gothic.ini z playLogoVideos=0 (bez filmow startowych).
# Wynik: plik MANIFEST.txt z sumami SHA-256 wszystkich wstawionych plikow.
#
# Uzycie (PowerShell 5.1 lub 7):
#   scripts\native\New-NativeTestGame.ps1 [-Recreate]

[CmdletBinding()]
param(
    [switch]$Recreate
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
$source = Join-Path $root 'game'
$overlay = Join-Path $root 'sandbox\union-overlay'
$plugin = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$target = Join-Path $root 'sandbox\native-regression\game'
$worldsSrc = Join-Path $root 'sandbox\worlds\extracted-gothicvdfs'

$worlds = @(
    @{ Src = (Join-Path $worldsSrc 'Worlds\_WORK\DATA\WORLDS\OLDWORLD\OLDWORLD.ZEN');        Dst = 'OLDWORLD.ZEN' },
    @{ Src = (Join-Path $worldsSrc 'Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN');  Dst = 'NEWWORLD.ZEN' },
    @{ Src = (Join-Path $worldsSrc 'Worlds\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN');        Dst = 'NEWWORLD_BASE.ZEN' }
)

foreach ($p in @($source, $overlay, $plugin) + @($worlds | ForEach-Object { $_.Src })) {
    if (-not (Test-Path -LiteralPath $p)) { throw "Brak wymaganego pliku lub katalogu: $p" }
}

if (Test-Path -LiteralPath $target) {
    if (-not $Recreate) { throw "Kopia juz istnieje: $target (uzyj -Recreate, aby odtworzyc)." }
    Remove-Item -LiteralPath $target -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $target | Out-Null

# 1. Kopia gry bez zapisow (Saves) - robocopy zwraca kody < 8 przy sukcesie.
& robocopy.exe $source $target /E /XD Saves /R:1 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "robocopy zakonczyl sie bledem: $LASTEXITCODE" }

# 2. Nakladka Union (pliki z sumami).
Copy-Item -Path (Join-Path $overlay '*') -Destination $target -Recurse -Force

# 3. Wtyczka natywna.
$autorun = Join-Path $target 'System\Autorun'
New-Item -ItemType Directory -Force -Path $autorun | Out-Null
Copy-Item -LiteralPath $plugin -Destination (Join-Path $autorun 'ZenBridgeNative.dll') -Force

# 4. Swiaty testowe (tylko odczyt zrodla, kopia w _work).
$worldDir = Join-Path $target '_work\Data\Worlds'
New-Item -ItemType Directory -Force -Path $worldDir | Out-Null
foreach ($w in $worlds) { Copy-Item -LiteralPath $w.Src -Destination (Join-Path $worldDir $w.Dst) -Force }

# 5. Konfiguracja Gothic.ini w kopii testowej: bez filmow startowych, identyfikacja tego komputera
#    (przy innym komputerze/uzytkowniku gra pokazuje okno "Pierwsze uruchomienie!" i blokuje test),
#    bez zapisu bledu wyjscia.
$ini = Join-Path $target 'System\Gothic.ini'
$text = [IO.File]::ReadAllText($ini, [Text.Encoding]::GetEncoding(28591))
$text = [regex]::Replace($text, '(?m)^playLogoVideos=.*$', 'playLogoVideos=0')
$text = [regex]::Replace($text, '(?m)^idComputerName=.*$', ('idComputerName=' + $env:COMPUTERNAME))
$text = [regex]::Replace($text, '(?m)^idUserName=.*$', ('idUserName=' + $env:USERNAME))
$text = [regex]::Replace($text, '(?m)^gameAbnormalExit=.*$', 'gameAbnormalExit=0')
[IO.File]::WriteAllText($ini, $text, [Text.Encoding]::GetEncoding(28591))

# 6. Manifest z sumami.
$manifest = Join-Path $target 'MANIFEST.txt'
$lines = @("# Izolowana kopia do testow natywnych (generowana przez scripts/native/New-NativeTestGame.ps1)",
           "# Zrodlo: game\ (tylko odczyt); nakladka: sandbox\union-overlay; wtyczka: build\integration-native-x86")
$files = @(
    (Join-Path $autorun 'ZenBridgeNative.dll'),
    (Join-Path $target 'System\Union.patch'),
    (Join-Path $target 'System\shw32.dll'),
    (Join-Path $target 'System\vdfs32g.dll'),
    (Join-Path $target 'Data\Union.vdf')
) + @($worlds | ForEach-Object { Join-Path $worldDir $_.Dst })
foreach ($f in $files) {
    $h = (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash
    $lines += ('{0}  {1}' -f $h, $f.Substring($target.Length + 1))
}
Set-Content -LiteralPath $manifest -Value $lines -Encoding ASCII
Write-Output "Kopia gotowa: $target"
Get-Content -LiteralPath $manifest
