# Test odtwarzania kamery fabularnej w grze (Gothic II NK, kopia testowa): czy wywolanie OnTrigger
# zCCSCamera uruchamia odtwarzanie (started, csTime rosnie monotonicznie) przy dlugosci totalTime.
# Odczyt: `cscam_state` (wtyczka, tylko odczyt). Wywolanie: `cscam_trigger`.
#
# Swiat: kopia NEWWORLD skopiowana do _work jako S3_CSCAM.ZEN; zapis swiata nie jest wykonywany.
# Wynik: build\cutscene-test\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$CamName = 'TIMEDEMO',
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180,
    [double]$SampleSec = 12,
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
$outRoot = Join-Path $root "build\cutscene-test\$stamp"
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

$engineWorld = 'S3_CSCAM.ZEN'
$workWorld = Join-Path $gameRoot "_work\Data\Worlds\$engineWorld"
Copy-Item -LiteralPath $sourcePath -Destination $workWorld -Force
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force

$res = [ordered]@{ camera = $CamName; world = 'NEWWORLD (kopia)'; samples = @() }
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

    $before = Send-Engine $gameProc "cscam_state $CamName"
    $res.before = $before
    if (-not $before.found) { throw "kamera fabularna $CamName nie znaleziona w silniku" }

    $t0 = Get-Date
    $res.trigger = Send-Engine $gameProc "cscam_trigger $CamName"
    while (((Get-Date) - $t0).TotalSeconds -lt $SampleSec) {
        # Czas kamery i pozycja kamery z jednej odpowiedzi (cscam_state): bez rozdzielonego opoznienia miedzy odczytami.
        $s = Send-Engine $gameProc "cscam_state $CamName"
        $res.samples += [ordered]@{ t = [math]::Round(((Get-Date) - $t0).TotalSeconds, 2); started = $s.started; paused = $s.paused; cs_time = $s.cs_time; act_time_cam = $s.act_time_cam; cam_pos = $s.cam_pos }
        Start-Sleep -Milliseconds ([int]($SampleStepSec * 1000))
    }
}
finally {
    if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
    if (Test-Path -LiteralPath $workWorld) { Remove-Item -LiteralPath $workWorld -Force }
}

$times = @($res.samples | ForEach-Object { [double]$_.cs_time })
$mono = $true
for ($i = 1; $i -lt $times.Count; $i++) { if ($times[$i] -lt $times[$i - 1] - 0.0001) { $mono = $false } }
$res.verdict = [ordered]@{
    started_seen = (@($res.samples | Where-Object { $_.started }).Count -gt 0)
    cs_time_min = ($times | Measure-Object -Minimum).Minimum
    cs_time_max = ($times | Measure-Object -Maximum).Maximum
    cs_time_monotonic = $mono
    cs_time_advanced = (($times | Measure-Object -Maximum).Maximum - ($times | Measure-Object -Minimum).Minimum) -gt 0.5
    total_time = $res.before.total_time
}
$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
