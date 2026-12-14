# B11: porownanie pol zCVobSound z archiwum silnika (vob_archive) i z komenda sound_state, dla swiata
# S3_P45.ZEN (kopia zrodla NEWWORLD, bez zapisu offline). Wynik: build\points45\sound-archive\...
param([string]$Sound = "OW_CROW")
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\native\NativeHarnessGuards.ps1')
$pluginBuilt = Join-Path $root "build\integration-native-x86\Release\ZenBridgeNative.dll"
$pluginBuilt = Join-Path $root "build\integration-native-x86\Release\ZenBridgeNative.dll"
$gameRoot = Join-Path $root 'sandbox\native-regression\game'
$system = Join-Path $gameRoot 'System'
$exe = Join-Path $system 'Gothic2.exe'
$cmdFile = Join-Path $system 'zenbridge-command.txt'
$cmdTmp = Join-Path $system 'zenbridge-command.tmp'
$respFile = Join-Path $system 'zenbridge-response.json'
$logFile = Join-Path $system 'zenbridge-native.log'
$archFile = Join-Path $system 'zenbridge-vob-archive.txt'
$outRoot = Join-Path $root ("build\points45\sound-archive\" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
function Send-Engine {
    param($GameProc, [string]$Cmd, [int]$TimeoutSec = 180)
    if (Test-Path -LiteralPath $respFile) { Remove-Item -LiteralPath $respFile -Force }
    [IO.File]::WriteAllText($cmdTmp, $Cmd, (New-Object Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $cmdTmp -Destination $cmdFile -Force
    $cmdName = ($Cmd -split ' ')[0]
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-Path -LiteralPath $respFile) {
            $text = [IO.File]::ReadAllText($respFile)
            if ($text.Length -gt 0) { try { $obj = $text | ConvertFrom-Json } catch { $obj = $null }; if ($obj -and $obj.command -eq $cmdName) { return $obj } }
        }
        if ($GameProc.HasExited) { throw "Gra zakonczyla dzialanie podczas: $Cmd" }
        if (@(Get-GameModalDialogs -ProcessId $GameProc.Id).Count -gt 0) { throw "Okno modalne podczas '$Cmd'" }
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd'"
}
Copy-Item -LiteralPath $pluginBuilt -Destination (Join-Path $system 'Autorun\ZenBridgeNative.dll') -Force -ErrorAction SilentlyContinue
$gp = $null
try {
    foreach ($f in @($respFile, $logFile, $archFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds(900)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw }; Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Engine $gp 'open S3_P45.ZEN' 180
    "open: $($op.ok)"
    Send-Engine $gp 'suppress_menu on' | Out-Null
    $st = Send-Engine $gp "sound_state $Sound"
    "sound_state: radius=$($st.radius) volume=$($st.volume)"
    $va = Send-Engine $gp "vob_archive $Sound"
    "vob_archive: $($va | ConvertTo-Json -Compress)"
    if (Test-Path -LiteralPath $archFile) {
        Copy-Item -LiteralPath $archFile -Destination (Join-Path $outRoot 'vob_archive_$Sound.txt') -Force
        "archive lines matching radius/volume:"
        Select-String -LiteralPath $archFile -Pattern 'radius|volume|Radius|Volume' | ForEach-Object { '  ' + $_.Line.Trim() }
    } else { 'no archive file' }
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}
