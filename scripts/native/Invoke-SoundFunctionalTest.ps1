# Test dzwiekow otoczenia (zCVobSound) w grze (Gothic II NK, kopia testowa): czy silnik uruchamia dzwiek
# z flaga initially_playing i utrzymuje soundIsRunning przez caly czas probkowania.
# Odczyt: `sound_state` (wtyczka, tylko odczyt). Swiat: kopia NEWWORLD w _work jako S3_SOUND.ZEN, bez zapisu.
# Wynik: build\sound-test\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    # Domyslnie OW_WINDCAVE3 (vob:1359), w zasiegu gracza (dystans 1869 j., promien 2500). OW_CROW (vob:38) lezy poza zasiegiem.
    [string[]]$SoundPos = @('29574.000 6326.000 -14223.000'),
    [switch]$MoveHero,
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180,
    [double]$SampleSec = 8,
    [double]$SampleStepSec = 0.5
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\native\NativeHarnessGuards.ps1')

$gameRoot = Join-Path $root 'sandbox\native-regression\game'
$system = Join-Path $gameRoot 'System'
$exe = Join-Path $system 'Gothic2.exe'
$cmdFile = Join-Path $system 'zenbridge-command.txt'
$cmdTmp = Join-Path $system 'zenbridge-command.tmp'
$respFile = Join-Path $system 'zenbridge-response.json'
$logFile = Join-Path $system 'zenbridge-native.log'
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$sourcePath = Join-Path $root $Source
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\sound-test\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null

if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }
if (-not (Test-Path -LiteralPath $sourcePath)) { throw "Brak swiata $sourcePath" }

function Send-Engine {
    param($GameProc, [string]$Cmd, [int]$TimeoutSec = $CommandTimeoutSec)
    if (Test-Path -LiteralPath $respFile) { Remove-Item -LiteralPath $respFile -Force }
    [IO.File]::WriteAllText($cmdTmp, $Cmd, (New-Object Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $cmdTmp -Destination $cmdFile -Force
    $cmdName = ($Cmd -split ' ')[0]
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-Path -LiteralPath $respFile) {
            $text = [IO.File]::ReadAllText($respFile)
            if ($text.Length -gt 0) {
                try { $obj = $text | ConvertFrom-Json } catch { $obj = $null }
                if ($obj -and $obj.command -eq $cmdName) { return $obj }
            }
        }
        if ($GameProc.HasExited) { throw "Gra zakonczyla dzialanie podczas: $Cmd" }
        $modal = @(Get-GameModalDialogs -ProcessId $GameProc.Id)
        if ($modal.Count -gt 0) { throw "Okno modalne blokuje gre podczas '$Cmd'" }
        Start-Sleep -Milliseconds 200
    }
    throw "Brak odpowiedzi na '$Cmd' w ciagu $TimeoutSec s"
}

$engineWorld = 'S3_SOUND.ZEN'
$workWorld = Join-Path $gameRoot "_work\Data\Worlds\$engineWorld"
Copy-Item -LiteralPath $sourcePath -Destination $workWorld -Force
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force

$res = [ordered]@{ world = 'NEWWORLD (kopia)'; sounds = @() }
$gameProc = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gameProc = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false
    $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) {
        try { $p = Send-Engine $gameProc 'ping' 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw }; Start-Sleep -Seconds 3 }
    }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }

    $op = Send-Engine $gameProc "open $engineWorld" $CommandTimeoutSec
    $res.open_ok = [bool]$op.ok
    Send-Engine $gameProc 'suppress_menu on' | Out-Null
    Send-Engine $gameProc 'screen_views' | Out-Null
    Send-Engine $gameProc 'screen_clear' | Out-Null

    # Dzwiek otoczenia gra zwykle tylko wewnatrz zasiegu gracza: przesuwamy gracza w pozycje zrodla (kopia testowa).
    $res.hero_before = Send-Engine $gameProc 'hero_pos'
    if ($MoveHero) {
        $res.hero_move = Send-Engine $gameProc ("hero_move " + $SoundPos[0])
        Start-Sleep -Milliseconds 1500
    }

    foreach ($name in $SoundPos) {
        $entry = [ordered]@{ position = $name; before = $null; samples = @() }
        $entry.before = Send-Engine $gameProc "sound_state_at $name"
        if (-not $entry.before.found) { $entry.error = 'nie znaleziono w silniku'; $res.sounds += $entry; continue }
        $t0 = Get-Date
        while (((Get-Date) - $t0).TotalSeconds -lt $SampleSec) {
            $s = Send-Engine $gameProc "sound_state_at $name"
            $entry.samples += [ordered]@{ t = [math]::Round(((Get-Date) - $t0).TotalSeconds, 2); is_running = $s.is_running }
            Start-Sleep -Milliseconds ([int]($SampleStepSec * 1000))
        }
        $res.sounds += $entry
    }
}
finally {
    if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
    if (Test-Path -LiteralPath $workWorld) { Remove-Item -LiteralPath $workWorld -Force }
}

foreach ($e in $res.sounds) {
    if ($e.error) { continue }
    $running = @($e.samples | Where-Object { $_.is_running -eq 1 }).Count
    $e.verdict = [ordered]@{
        start_on = $e.before.start_on
        is_running_before = $e.before.is_running
        samples = @($e.samples).Count
        samples_running = $running
        running_throughout = ($running -eq @($e.samples).Count -and $running -gt 0)
    }
}
$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
