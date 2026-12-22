# ZenBridge - instalacja w folderze przenosnym (PowerShell 5.1 lub 7).
#
# Tworzy KOPIE gry do podgladu 3D (oryginalna instalacja jest tylko czytana i nigdy nie jest zmieniana), wstawia wtyczke
# natywna, wypakowuje oryginalne swiaty z archiwow VDF do worlds\ i zapisuje config\local.zenbridge.json.
# Bez tego kroku dziala edycja offline (WayNet, obiekty, zapis, geometria bez kompilacji), ale nie podglad 3D ani kompilacja.
#
# Uzycie:
#   .\Install-ZenBridge.ps1 [-GamePath "D:\Gry\Gothic II"] [-UnionFrom "D:\Pobrane\Union"] [-Target "C:\ZenBridge-gra"] [-Recreate] [-SkipWorlds] [-Check]
#
# Wymagania: Gothic II Noc Kruka (wersja 2.6 z dodatkiem) oraz Union 1.0m. Union to osobny program, ktorego ZenBridge nie dolacza:
# jesli Twoja gra go nie ma, podaj -UnionFrom z plikami Union (Data\Union.vdf, System\Union.patch, System\shw32.dll,
# System\vdfs32g.dll, System\VDFS.CFG, System\msvcp100.dll, System\msvcr100.dll) albo umiesc je w folderze union\ obok tego skryptu.
# Zasoby gry (Speech, filmy, launcher) nie sa kopiowane; wystarczy ok. 1,2 GB wolnego miejsca.
#
# Bezpieczenstwo: -Recreate odtwarza tylko kopie, ktora utworzyl ten instalator i ktorej od tamtej pory nikt nie zmienil (manifest
# ZENBRIDGE_GAME_COPY.txt w kopii + zapis w config\local.game-copies.json). W kazdym innym przypadku odmawia i niczego nie kasuje;
# wtedy podaj nowy katalog: -Target. Zasady: ZenBridge-PathGuard.ps1.

[CmdletBinding()]
param(
    [string]$GamePath,
    [string]$UnionFrom,
    [string]$Target,
    [switch]$Recreate,
    [switch]$SkipWorlds,
    [switch]$Check
)

# PowerShell 7 przy pierwszym poleceniu skryptu tworzy w profilu uzytkownika ModuleAnalysisCache-*. Instalator nie moze nic dopisywac do
# profilu, takze gdy odmawia: na czas pierwszego polecenia (wtedy PowerShell ustala miejsce tego pliku) wylaczamy go, potem przywracamy zmienna.
$previousCachePath = $env:PSModuleAnalysisCachePath
$env:PSModuleAnalysisCachePath = 'NUL'
try { [void](Get-Command Test-Path) } finally { $env:PSModuleAnalysisCachePath = $previousCachePath }

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path $PSScriptRoot).Path
$guard = Join-Path $root 'ZenBridge-PathGuard.ps1'
if (-not (Test-Path -LiteralPath $guard)) { throw 'Pakiet jest niekompletny (brak ZenBridge-PathGuard.ps1). Rozpakuj go ponownie w calosci.' }
. $guard
if (-not $Target) { $Target = Join-Path $root 'game-copy' }
if (-not $UnionFrom) { $UnionFrom = Join-Path $root 'union' }

function Test-GameDir([string]$path) {
    return ($path -and (Test-Path -LiteralPath (Join-Path $path 'System\Gothic2.exe')) -and (Test-Path -LiteralPath (Join-Path $path 'Data\Worlds_Addon.vdf')))
}

function Find-Game {
    $candidates = @()
    foreach ($key in 'HKLM:\SOFTWARE\WOW6432Node\JoWooD\Gothic II', 'HKLM:\SOFTWARE\JoWooD\Gothic II', 'HKLM:\SOFTWARE\WOW6432Node\GOG.com\Games\1207658681', 'HKLM:\SOFTWARE\GOG.com\Games\1207658681') {
        $item = Get-ItemProperty -Path $key -ErrorAction SilentlyContinue
        if ($item) { foreach ($name in 'INSTDIR', 'InstallPath', 'path', 'PATH') { if ($item.$name) { $candidates += [string]$item.$name } } }
    }
    foreach ($pf in $env:ProgramFiles, ${env:ProgramFiles(x86)}) {
        if ($pf) {
            $candidates += (Join-Path $pf 'Steam\steamapps\common\Gothic II')
            $candidates += (Join-Path $pf 'JoWooD\Gothic II')
        }
    }
    $candidates += 'C:\GOG Games\Gothic II', 'C:\GOG Games\Gothic 2 Gold'
    return ($candidates | Where-Object { Test-GameDir $_ } | Select-Object -First 1)
}

function Write-Step([string]$text) { Write-Output ("[ZenBridge] " + $text) }

$problems = @()

# 1. Pliki programu.
$required = @('bin\zenbridge-offline.exe', 'bin\ZenBridgeNative.dll', 'src\app\zenbridge\__main__.py', 'runtime\python\python.exe')
foreach ($rel in $required) { if (-not (Test-Path -LiteralPath (Join-Path $root $rel))) { $problems += "brak pliku pakietu: $rel" } }
if ($problems.Count -gt 0) { $problems | ForEach-Object { Write-Warning $_ }; throw 'Pakiet jest niekompletny. Rozpakuj go ponownie w calosci.' }

# 1b. Biblioteki Visual C++ 2015-2022: program jest 64-bitowy, wtyczka w grze 32-bitowa. Bez nich nie startuja, a Windows nie mowi dlaczego.
$runtimes = @(@{ Name = 'x64'; Dir = 'System32'; Files = 'msvcp140.dll', 'vcruntime140.dll', 'vcruntime140_1.dll' }, @{ Name = 'x86'; Dir = 'SysWOW64'; Files = 'msvcp140.dll', 'vcruntime140.dll' })
foreach ($rt in $runtimes) {
    $absent = @($rt.Files | Where-Object { -not (Test-Path -LiteralPath (Join-Path (Join-Path $env:SystemRoot $rt.Dir) $_)) })
    if ($absent.Count -gt 0) {
        $problems += "Brak bibliotek Microsoft Visual C++ $($rt.Name) ($($absent -join ', ')). Zainstaluj je od Microsoftu: https://aka.ms/vs/17/release/vc_redist.$($rt.Name).exe"
        Write-Warning $problems[-1]
    }
}

# 2. Gra.
if (-not $GamePath) { $GamePath = Find-Game }
if (-not (Test-GameDir $GamePath)) {
    throw "Nie znaleziono Gothic II Noc Kruka. Podaj katalog gry: .\Install-ZenBridge.ps1 -GamePath 'D:\Gry\Gothic II' (musi zawierac System\Gothic2.exe i Data\Worlds_Addon.vdf)."
}
$GamePath = Resolve-ZbPath $GamePath 'Gra' -AllowNetwork
# Od tego miejsca uzywamy wylacznie rzeczywistej, sprawdzonej sciezki celu.
$Target = Assert-ZbTargetAllowed -Target $Target -GamePath $GamePath -PackageRoot $root -Sources @($UnionFrom)
$full = $Target
# Union odmawia startu gry, gdy sciezka kopii ma znaki spoza ASCII albo tylde; sprawdzamy to przed kopiowaniem 1,2 GB.
$badChars = @($full.ToCharArray() | Where-Object { [int]$_ -gt 126 -or $_ -eq '~' } | Select-Object -Unique)
if ($badChars.Count -gt 0) {
    throw ("Sciezka kopii gry ($full) zawiera znaki, z ktorymi Union nie uruchomi gry: " + ($badChars -join ' ') + ". Sam ZenBridge moze zostac w tym folderze; podaj miejsce na kopie gry z samymi literami lacinskimi, np.: .\Install-ZenBridge.ps1 -Target 'C:\ZenBridge-gra'. Nic nie skopiowano.")
}
Write-Step "Gra: $GamePath (tylko odczyt)"

if ($Check) {
    Write-Step ("Kopia gry: " + $(if (Test-Path -LiteralPath (Join-Path $Target 'System\Gothic2.exe')) { 'jest' } else { 'brak' }))
    Write-Step ("Wtyczka w kopii: " + $(if (Test-Path -LiteralPath (Join-Path $Target 'System\Autorun\ZenBridgeNative.dll')) { 'jest' } else { 'brak' }))
    Write-Step ("Union w kopii: " + $(if (Test-Path -LiteralPath (Join-Path $Target 'System\Union.patch')) { 'jest' } else { 'brak' }))
    Write-Step ("Swiaty: " + $(if (Test-Path -LiteralPath (Join-Path $root 'worlds\NEWWORLD.ZEN')) { 'sa' } else { 'brak' }))
    return
}

# 2b. Pliki Union sprawdzamy PRZED kopiowaniem gry: brak pliku nie moze zostawic polowicznej kopii.
$unionFilesRequired = @('Data\Union.vdf', 'System\Union.patch', 'System\shw32.dll', 'System\vdfs32g.dll', 'System\VDFS.CFG', 'System\msvcp100.dll', 'System\msvcr100.dll')
if (-not (Test-Path -LiteralPath (Join-Path $GamePath 'System\Union.patch')) -and (Test-Path -LiteralPath $UnionFrom)) {
    $missingEarly = $unionFilesRequired | Where-Object { -not (Test-Path -LiteralPath (Join-Path $UnionFrom $_)) }
    if ($missingEarly) { throw ("W $UnionFrom brakuje plikow Union: " + ($missingEarly -join ', ') + ". Nic nie skopiowano.") }
}

# 3. Kopia gry bez zapisow, launchera, nagran dialogow i filmow.
$receiptFile = Join-Path $root 'config\local.game-copies.json'
$saferWay = "Niczego nie usunieto. Bezpieczny sposob: utworz kopie w nowym katalogu, np. .\Install-ZenBridge.ps1 -Target '$Target-2' (stary usun sam, gdy sprawdzisz, ze nie ma w nim nic potrzebnego)."
$exists = [ZenBridge.SafeFsV1]::Exists($Target)
$occupied = $exists -and [ZenBridge.SafeFsV1]::List($Target).Count -gt 0
if ($occupied -and -not $Recreate) { throw "Kopia juz istnieje: $Target. -Recreate odtworzy ja tylko wtedy, gdy utworzyl ja ten instalator i nic sie w niej nie zmienilo. $saferWay" }
$freeNeeded = 2GB
if ($occupied) { $freeNeeded = 1GB }  # odtwarzana kopia zwolni ok. 1,2 GB
$volume = New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($Target))
if ($volume.AvailableFreeSpace -lt $freeNeeded) { throw "Za malo miejsca na dysku $($volume.Name) (wolne $([math]::Round($volume.AvailableFreeSpace/1GB,2)) GB, potrzeba ok. $($freeNeeded/1GB) GB). Nic nie zmieniono." }
if (-not $exists) { [void][IO.Directory]::CreateDirectory($Target) }
$targetLock = Lock-ZbDirectory $Target  # do konca instalacji katalogu ani jego przodkow nie da sie podmienic
$finished = $false
try {
# Ponowna kontrola po utworzeniu i zablokowaniu: to musi byc ten sam katalog, ktory przeszedl walidacje.
if (-not (Test-ZbSame (Assert-ZbTargetAllowed -Target $Target -GamePath $GamePath -PackageRoot $root -Sources @($UnionFrom)) $Target)) { throw "[ZB-SAFE:target_changed] Katalog $Target zmienil sie w trakcie sprawdzania. Nic nie zmieniono." }
if ($occupied) {
    Write-Step "Sprawdzam, czy kopie $Target mozna bezpiecznie odtworzyc (porownanie wszystkich plikow z manifestem)..."
    try { Clear-ZbGameCopy -RealPath $Target -ReceiptFile $receiptFile }
    catch {
        $finished = $true
        if ("$_" -match 'appeared_during_removal') { throw "$_ Instalacja przerwana; podaj nowy katalog: -Target '$Target-2'." }
        throw "$_ $saferWay"
    }
} elseif ([ZenBridge.SafeFsV1]::List($Target).Count -gt 0) { $finished = $true; throw "[ZB-SAFE:target_changed] W $Target pojawily sie pliki w trakcie sprawdzania. Nic nie zmieniono." }
Write-Step "Kopiuje gre do $Target (ok. 1,2 GB, kilka minut)..."
$excludeDirs = @('Saves', (Join-Path $GamePath 'launcher'), (Join-Path $GamePath '_work\Data\video'))
& robocopy.exe $GamePath $Target /E /R:1 /W:1 /NFL /NDL /NJH /NJS /NP /XD @excludeDirs /XF 'Speech*.vdf' | Out-Null
if ($LASTEXITCODE -ge 8) { throw "robocopy zakonczyl sie bledem: $LASTEXITCODE" }

# 4. Union.
$unionFiles = @('Data\Union.vdf', 'System\Union.patch', 'System\shw32.dll', 'System\vdfs32g.dll', 'System\VDFS.CFG', 'System\msvcp100.dll', 'System\msvcr100.dll')
if (Test-Path -LiteralPath (Join-Path $Target 'System\Union.patch')) {
    Write-Step 'Union jest w Twojej grze.'
} elseif (Test-Path -LiteralPath $UnionFrom) {
    $missing = $unionFiles | Where-Object { -not (Test-Path -LiteralPath (Join-Path $UnionFrom $_)) }
    if ($missing) { throw ("W $UnionFrom brakuje plikow Union: " + ($missing -join ', ')) }
    foreach ($file in $unionFiles) {  # tylko pliki Union, nic więcej z folderu źródłowego (może to być cała gra z własnymi światami)
        $destination = Join-Path $Target $file
        New-Item -ItemType Directory -Force -Path (Split-Path $destination) | Out-Null
        Copy-Item -LiteralPath (Join-Path $UnionFrom $file) -Destination $destination -Force
    }
    Write-Step "Union skopiowany z $UnionFrom do kopii (oryginalna gra nietknieta)."
} else {
    $problems += 'Brak Union: podglad 3D i kompilacja nie beda dzialac. Uruchom ponownie z -Recreate -UnionFrom <folder z plikami Union> (instalator Union 1.0m: strona Gothic Modding Community, dzial Union).'
    Write-Warning $problems[-1]
}

# 5. Wtyczka natywna.
$autorun = Join-Path $Target 'System\Autorun'
New-Item -ItemType Directory -Force -Path $autorun | Out-Null
Copy-Item -LiteralPath (Join-Path $root 'bin\ZenBridgeNative.dll') -Destination (Join-Path $autorun 'ZenBridgeNative.dll') -Force

# 6. Gothic.ini kopii: bez filmow startowych, identyfikacja tego komputera (bez okna "Pierwsze uruchomienie!").
$ini = Join-Path $Target 'System\Gothic.ini'
if (Test-Path -LiteralPath $ini) {
    $enc = [Text.Encoding]::GetEncoding(28591)
    $text = [IO.File]::ReadAllText($ini, $enc)
    $text = [regex]::Replace($text, '(?m)^playLogoVideos=.*$', 'playLogoVideos=0')
    $text = [regex]::Replace($text, '(?m)^idComputerName=.*$', ('idComputerName=' + $env:COMPUTERNAME))
    $text = [regex]::Replace($text, '(?m)^idUserName=.*$', ('idUserName=' + $env:USERNAME))
    $text = [regex]::Replace($text, '(?m)^gameAbnormalExit=.*$', 'gameAbnormalExit=0')
    [IO.File]::WriteAllText($ini, $text, $enc)
}

# 7. Konfiguracja.
$configDir = Join-Path $root 'config'
New-Item -ItemType Directory -Force -Path $configDir | Out-Null
$config = [ordered]@{ offline_exe = 'bin/zenbridge-offline.exe'; plugin_dll = 'bin/ZenBridgeNative.dll'; game_dir = 'game-copy'; work_dir = 'work' }
if (-not (Test-ZbSame $Target (Resolve-ZbPath (Join-Path $root 'game-copy') 'Domyslna kopia'))) { $config['game_dir'] = $Target }
[IO.File]::WriteAllText((Join-Path $configDir 'local.zenbridge.json'), ($config | ConvertTo-Json), (New-Object Text.UTF8Encoding($false)))
New-Item -ItemType Directory -Force -Path (Join-Path $root 'work') | Out-Null

# 8. Oryginalne swiaty (Noc Kruka) z archiwow gry do worlds\ oraz do kopii gry, gdzie silnik je otwiera.
if (-not $SkipWorlds) {
    Write-Step 'Wypakowuje oryginalne swiaty z archiwow VDF...'
    $py = Join-Path $root 'runtime\python\python.exe'
    $env:PYTHONPATH = Join-Path $root 'src\app'
    & $py (Join-Path $root 'tools\extract_worlds.py') --game $GamePath --out (Join-Path $root 'worlds') --copy-to (Join-Path $Target '_work\Data\Worlds')
    if ($LASTEXITCODE -ne 0) { $problems += 'Nie udalo sie wypakowac swiatow (patrz komunikat wyzej).'; Write-Warning $problems[-1] }
}

# 9. Manifest kopii: tylko z nim -Recreate bedzie mogl ja kiedys odtworzyc.
Write-Step 'Zapisuje manifest kopii (sumy SHA-256)...'
Write-ZbManifest -RealPath $Target -GamePath $GamePath -ReceiptFile $receiptFile
$finished = $true
} finally {
    $targetLock.Dispose()
    if (-not $finished) { Write-Warning "Instalacja przerwana. W $Target moze byc niedokonczona kopia gry. Instalator jej nie usunie; usun ja sam albo podaj nowy katalog: -Target '$Target-2'." }
}

if ($problems.Count -eq 0) { Write-Step 'Gotowe. Uruchom: .\zenbridge.cmd (GUI) albo .\zenbridge.cmd stdio (agent AI).' }
else { Write-Step ('Zakonczono z uwagami (' + $problems.Count + ').') }
