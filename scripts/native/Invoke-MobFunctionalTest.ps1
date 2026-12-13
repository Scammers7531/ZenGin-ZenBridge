# Test obiektu interaktywnego (oCMobWheel, 16 stanow) w grze (Gothic II NK, kopia testowa):
# czy ustawienie stanu przez silnik (SetTempState + SetStateToTempState) zmienia pola runtime obiektu
# i czy powiazany mover (mob_target) reaguje w czasie probkowania.
# Odczyt: `mob_state_at`, `mover_state`. Zmiana: `mob_set_state_at` (tylko kopia testowa).
# Swiat: kopia NEWWORLD w _work jako S3_MOB.ZEN, bez zapisu swiata.
# Wynik: build\mob-test\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$Pos = '29163.56 3129.70 28784.27',
    [string]$MoverName = 'EVT_VINOKELLEREI_MOVER',
    [int]$TargetState = 1,
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180,
    [double]$SampleSec = 6,
    [double]$SampleStepSec = 0.5,
    # Wariant bez skryptu zmiany stanu: w kopii zapisu (offline) on_state_change_function = '' dla MobId.
    # Odroznia ruch movera wywolany przez skrypt od ruchu wynikajacego z samej zmiany stanu.
    [switch]$NoOnStateScript,
    [string]$MobId = 'vob:15685'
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
$outRoot = Join-Path $root "build\mob-test\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null

if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }
if (-not (Test-Path -LiteralPath $sourcePath)) { throw "Brak swiata $sourcePath" }

if ($NoOnStateScript) {
    . (Join-Path $root 'scripts\offline\OfflineClient.ps1')
    $saveDir = Join-Path $root "sandbox\save-test\mob-noscript\$stamp"
    New-Item -ItemType Directory -Force -Path $saveDir | Out-Null
    $client = New-OfflineClient -Root $root
    try {
        $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
        Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
        Invoke-Offline $client 'set_property' @{ session = $s; id = $MobId; field = 'on_state_change_function'; value = '' } | Out-Null
        Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
        $out = Join-Path $saveDir 'NEWWORLD_MOB_NOSCRIPT.ZEN'
        $save = Invoke-Offline $client 'save_experimental' @{
            session = $s; output = $out; enabled = $true; backup_dir = (Join-Path $root 'sandbox\save-test\waypoint-height\backups'); keep_failed = $true; format = 'binsafe'
        }
        "noscript save: differences=$($save.verification.differences) path=$out"
        $sourcePath = $out
    }
    finally {
        if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() }
    }
}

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

$engineWorld = 'S3_MOB.ZEN'
$workWorld = Join-Path $gameRoot "_work\Data\Worlds\$engineWorld"
Copy-Item -LiteralPath $sourcePath -Destination $workWorld -Force
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force

$res = [ordered]@{ position = $Pos; mover = $MoverName; target_state = $TargetState; no_onstate_script = [bool]$NoOnStateScript; mob_id = $MobId; samples = @() }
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

    $res.mob_before = Send-Engine $gameProc "mob_state_at $Pos"
    $res.mover_before = Send-Engine $gameProc "mover_state $MoverName"
    if (-not $res.mob_before.found) { throw 'nie znaleziono obiektu interaktywnego przy podanej pozycji' }

    $res.set = Send-Engine $gameProc "mob_set_state_at $Pos $TargetState"
    $t0 = Get-Date
    while (((Get-Date) - $t0).TotalSeconds -lt $SampleSec) {
        $m = Send-Engine $gameProc "mob_state_at $Pos"
        $v = Send-Engine $gameProc "mover_state $MoverName"
        $res.samples += [ordered]@{ t = [math]::Round(((Get-Date) - $t0).TotalSeconds, 2); state = $m.state; state_num = $m.state_num; state_target = $m.state_target; in_use = $m.in_use; mover_state = $v.state; mover_act_keyframe = $v.act_keyframe }
        Start-Sleep -Milliseconds ([int]($SampleStepSec * 1000))
    }
}
finally {
    if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
    if (Test-Path -LiteralPath $workWorld) { Remove-Item -LiteralPath $workWorld -Force }
}

# state = biezacy stan obiektu; state_num = liczba stanow (state_count), nie biezacy stan.
$states = @($res.samples | ForEach-Object { [int]$_.state })
$movers = @($res.samples | ForEach-Object { [int]$_.mover_state })
$res.verdict = [ordered]@{
    state_before = $res.mob_before.state
    state_count = $res.mob_before.state_num
    state_after_set = $res.set.state
    state_reached_target = ($res.set.state -eq $TargetState)
    state_seen = ($states | Select-Object -Unique) -join ','
    state_held_throughout = (@($states | Select-Object -Unique).Count -eq 1 -and $states[0] -eq $TargetState)
    mover_before = $res.mover_before.state
    mover_states_seen = ($movers | Select-Object -Unique) -join ','
    mover_moved = (@($movers | Select-Object -Unique).Count -gt 1)
}
$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
