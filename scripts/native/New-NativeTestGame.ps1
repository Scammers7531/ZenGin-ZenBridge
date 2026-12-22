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
# Kopia jest domyslnie minimalna (ok. 1,2 GB zamiast ok. 3,8 GB): bez zasobow, ktorych testy ZenBridge nie uzywaja:
#   Launcher - mody z launchera (launcher\, ok. 0,8 GB),
#   Speech   - nagrania dialogow (Data\Speech*.vdf, ok. 1,6 GB),
#   Video    - filmy (_work\Data\video, ok. 0,3 GB).
# Kazdy z nich mozna wlaczyc przy tworzeniu (-With) albo dociagnac do istniejacej kopii z game\ (-Restore).
#
# Uzycie (PowerShell 5.1 lub 7):
#   scripts\native\New-NativeTestGame.ps1 [-Recreate] [-With Speech,Video,Launcher]
#   scripts\native\New-NativeTestGame.ps1 -Restore Speech,Video

[CmdletBinding()]
param(
    [switch]$Recreate,
    [ValidateSet('Launcher', 'Speech', 'Video')]
    [string[]]$With = @(),
    [ValidateSet('Launcher', 'Speech', 'Video')]
    [string[]]$Restore = @(),
    # Katalog kopii; domyslnie jedyna kopia testowa projektu.
    [string]$Target
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\portable\ZenBridge-PathGuard.ps1')
$source = Join-Path $root 'game'
$overlay = Join-Path $root 'sandbox\union-overlay'
$plugin = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$target = if ($Target) { $Target } else { Join-Path $root 'sandbox\native-regression\game' }

# Kopia testowa moze lezec tylko w sandbox\ (po rozwiazaniu linkow) i nie moze byc linkiem.
$sandboxReal = Resolve-ZbPath (Join-Path $root 'sandbox') 'sandbox'
$target = Resolve-ZbPath $target 'Kopia testowa'
if (-not (Test-ZbInside $target $sandboxReal) -or (Get-ZbRelation $target (Resolve-ZbPath $source 'Gra' -AllowNetwork))) { Stop-Zb 'outside' "Kopia testowa musi lezec wewnatrz sandbox\ i poza game\: $target" }

# Zasoby pomijane w minimalnej kopii: katalog (Dir) albo wzorzec plikow (Files) wzgledem korzenia gry.
$optional = @{
    Launcher = @{ Dir = 'launcher' }
    Speech   = @{ Dir = 'Data'; Files = 'Speech*.vdf' }
    Video    = @{ Dir = '_work\Data\video' }
}

if ($Restore.Count -gt 0) {
    if (-not (Test-Path -LiteralPath $target)) { throw "Brak kopii testowej: $target (najpierw uruchom skrypt bez -Restore)." }
    foreach ($name in $Restore) {
        $part = $optional[$name]
        $from = Join-Path $source $part.Dir
        $to = Join-Path $target $part.Dir
        if ($part.Files) {
            & robocopy.exe $from $to $part.Files /R:1 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
        } else {
            & robocopy.exe $from $to /E /R:1 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
        }
        if ($LASTEXITCODE -ge 8) { throw "robocopy zakonczyl sie bledem ($name): $LASTEXITCODE" }
        Write-Output "Przywrocono: $name"
    }
    return
}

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
    # Niczego nie kasujemy: w kopii moga byc swiaty i dowody. Stara odsuwamy obok; usuniecie to osobna decyzja (AGENTS.md, DO_USUNIECIA).
    $aside = $target.TrimEnd('\') + '.old-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
    [IO.Directory]::Move($target, $aside)
    Write-Output "Poprzednia kopia odsunieta: $aside"
}
New-Item -ItemType Directory -Force -Path $target | Out-Null

# 1. Kopia gry bez zapisow (Saves) i bez niewlaczonych zasobow opcjonalnych - robocopy zwraca kody < 8 przy sukcesie.
$excludeDirs = @('Saves')
$excludeFiles = @()
foreach ($name in $optional.Keys) {
    if ($With -contains $name) { continue }
    $part = $optional[$name]
    if ($part.Files) { $excludeFiles += $part.Files } else { $excludeDirs += (Join-Path $source $part.Dir) }
}
$copyArgs = @($source, $target, '/E', '/R:1', '/W:1', '/NFL', '/NDL', '/NJH', '/NJS', '/NP', '/XD') + $excludeDirs
if ($excludeFiles.Count -gt 0) { $copyArgs += @('/XF') + $excludeFiles }
& robocopy.exe @copyArgs | Out-Null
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
