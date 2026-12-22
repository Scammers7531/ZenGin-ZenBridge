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

[CmdletBinding()]
param(
    [string]$GamePath,
    [string]$UnionFrom,
    [string]$Target,
    [switch]$Recreate,
    [switch]$SkipWorlds,
    [switch]$Check
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path $PSScriptRoot).Path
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
$GamePath = (Resolve-Path -LiteralPath $GamePath).Path
$full = [IO.Path]::GetFullPath($Target)
if ($full.TrimEnd('\').StartsWith($GamePath.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase) -or $full.TrimEnd('\') -ieq $GamePath.TrimEnd('\')) {
    throw 'Kopia gry nie moze lezec wewnatrz oryginalnej instalacji ani byc nia.'
}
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

# 2b. Pliki Union sprawdzamy PRZED kopiowaniem gry: brak pliku nie moze zostawic polowicznej kopii, ktora wymaga potem -Recreate.
$unionFilesRequired = @('Data\Union.vdf', 'System\Union.patch', 'System\shw32.dll', 'System\vdfs32g.dll', 'System\VDFS.CFG', 'System\msvcp100.dll', 'System\msvcr100.dll')
if (-not (Test-Path -LiteralPath (Join-Path $GamePath 'System\Union.patch')) -and (Test-Path -LiteralPath $UnionFrom)) {
    $missingEarly = $unionFilesRequired | Where-Object { -not (Test-Path -LiteralPath (Join-Path $UnionFrom $_)) }
    if ($missingEarly) { throw ("W $UnionFrom brakuje plikow Union: " + ($missingEarly -join ', ') + ". Nic nie skopiowano.") }
}

# 3. Kopia gry bez zapisow, launchera, nagran dialogow i filmow.
if (Test-Path -LiteralPath $Target) {
    if (-not $Recreate) { throw "Kopia juz istnieje: $Target (uzyj -Recreate, aby odtworzyc)." }
    Remove-Item -LiteralPath $Target -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $Target | Out-Null
$drive = (Get-Item -LiteralPath $Target).PSDrive
if ($drive -and $drive.Free -lt 2GB) { throw "Za malo miejsca na dysku $($drive.Name): (wolne $([math]::Round($drive.Free/1GB,2)) GB, potrzeba ok. 2 GB)." }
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
    $problems += 'Brak Union: podglad 3D i kompilacja nie beda dzialac. Uruchom ponownie z -UnionFrom <folder z plikami Union> (instalator Union 1.0m: strona Gothic Modding Community, dzial Union).'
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
if ($Target -ne (Join-Path $root 'game-copy')) { $config['game_dir'] = $Target }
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

if ($problems.Count -eq 0) { Write-Step 'Gotowe. Uruchom: .\zenbridge.cmd (GUI) albo .\zenbridge.cmd stdio (agent AI).' }
else { Write-Step ('Zakonczono z uwagami (' + $problems.Count + ').') }
