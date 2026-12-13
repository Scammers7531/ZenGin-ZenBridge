# Test aktywacji triggera w grze (Gothic II NK, kopia testowa): czy wywolanie OnTrigger triggera
# zmniejsza jego licznik aktywacji (numCanBeActivated) i czy silnik przekazuje sygnal do celu
# (triggerTarget): cel przechodzi ze stanu zamknietego (2) do otwierania (1), a nastepnie otwartego (0).
#
# Odczyt: `trigger_state` (licznik, cel), `mover_state` (stan celu, jesli cel jest moverem).
# Swiat: kopia NEWWORLD skopiowana do _work jako S3_TRIGGER.ZEN; zapis swiata nie jest wykonywany.
# Wynik: build\trigger-test\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$TriggerName = 'EVT_DOOR_PALSECRETCHAMBERTRIGGER',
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
$outRoot = Join-Path $root "build\trigger-test\$stamp"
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

$engineWorld = 'S3_TRIGGER.ZEN'
$workWorld = Join-Path $gameRoot "_work\Data\Worlds\$engineWorld"
Copy-Item -LiteralPath $sourcePath -Destination $workWorld -Force
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force

$res = [ordered]@{ trigger = $TriggerName; world = 'NEWWORLD (kopia)'; samples = @() }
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

    $tBefore = Send-Engine $gameProc "trigger_state $TriggerName"
    $res.trigger_before = $tBefore
    if (-not $tBefore.found) { throw "trigger $TriggerName nie znaleziony w silniku" }
    $targetName = [string]$tBefore.target
    $res.target = $targetName
    $targetBefore = Send-Engine $gameProc "mover_state $targetName"
    $res.target_before = $targetBefore

    $t0 = Get-Date
    $fire = Send-Engine $gameProc "trigger_fire $TriggerName"
    $res.fire = $fire
    $tAfter = Send-Engine $gameProc "trigger_state $TriggerName"
    $res.trigger_after = $tAfter
    while (((Get-Date) - $t0).TotalSeconds -lt $SampleSec) {
        $s = Send-Engine $gameProc "mover_state $targetName"
        $res.samples += [ordered]@{ t = [math]::Round(((Get-Date) - $t0).TotalSeconds, 2); found = $s.found; state = $s.state; act_keyframe_f = $s.act_keyframe_f }
        Start-Sleep -Milliseconds ([int]($SampleStepSec * 1000))
    }
}
finally {
    if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
    if (Test-Path -LiteralPath $workWorld) { Remove-Item -LiteralPath $workWorld -Force }
}

$states = @($res.samples | Where-Object { $_.found } | ForEach-Object { $_.state } | Select-Object -Unique)
$res.verdict = [ordered]@{
    # countCanBeActivated (licznik roboczy, offset 0x164) — nie numCanBeActivated (maksimum, offset 0x14C)
    count_decreased = ([int]$res.trigger_after.count_can_be_activated -lt [int]$res.trigger_before.count_can_be_activated)
    target_is_mover = [bool]$res.target_before.found
    target_states_seen = $states
    target_moved = ($states -contains 1) -or ($states -contains 0 -and [bool]$res.target_before.found -and [int]$res.target_before.state -ne 0)
}
$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
