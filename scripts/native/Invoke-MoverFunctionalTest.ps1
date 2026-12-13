# Test dzialania movera w grze (Gothic II NK, kopia testowa): czy wywolanie OnTrigger zmienia stan
# movera w silniku i czy mover przechodzi miedzy klatkami (actKeyframeF rosnie, stan przechodzi
# przez OPENING/CLOSING). Odczyt stanu po poleceniu `mover_state` (wtyczka, tylko odczyt).
#
# Swiat: kopia NEWWORLD (zrodlo tylko do odczytu) skopiowana do _work jako S3_MOVER.ZEN. Zapis swiata
# nie jest wykonywany; test nie zmienia danych. Kopia w _work jest usuwana po tescie.
# Wynik: build\mover-test\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$MoverName = 'EVT_XARDAS_SECRET_01',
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
$outRoot = Join-Path $root "build\mover-test\$stamp"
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

$engineWorld = 'S3_MOVER.ZEN'
$workWorld = Join-Path $gameRoot "_work\Data\Worlds\$engineWorld"
Copy-Item -LiteralPath $sourcePath -Destination $workWorld -Force

Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
$res = [ordered]@{ mover = $MoverName; world = 'NEWWORLD (kopia)'; samples = @() }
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

    $before = Send-Engine $gameProc "mover_state $MoverName"
    $res.before = $before
    if (-not $before.found) { throw "mover $MoverName nie znaleziony w silniku" }

    $t0 = Get-Date
    $trig = Send-Engine $gameProc "mover_trigger $MoverName"
    $res.trigger = $trig
    while (((Get-Date) - $t0).TotalSeconds -lt $SampleSec) {
        $s = Send-Engine $gameProc "mover_state $MoverName"
        $res.samples += [ordered]@{ t = [math]::Round(((Get-Date) - $t0).TotalSeconds, 2); state = $s.state; act_keyframe_f = $s.act_keyframe_f; act_keyframe = $s.act_keyframe; next_keyframe = $s.next_keyframe }
        Start-Sleep -Milliseconds ([int]($SampleStepSec * 1000))
    }
}
finally {
    if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
    if (Test-Path -LiteralPath $workWorld) { Remove-Item -LiteralPath $workWorld -Force }
}

$states = @($res.samples | ForEach-Object { $_.state } | Select-Object -Unique)
$kfValues = @($res.samples | ForEach-Object { $_.act_keyframe_f })
$moved = ($kfValues | Measure-Object -Maximum -Minimum)
$res.verdict = [ordered]@{
    states_seen = $states
    keyframe_f_min = $moved.Minimum
    keyframe_f_max = $moved.Maximum
    state_changed = ($states.Count -gt 1) -or ($res.trigger.state_after -ne $res.trigger.state_before)
    keyframe_moved = ($moved.Maximum - $moved.Minimum) -gt 0.0001
}
$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
