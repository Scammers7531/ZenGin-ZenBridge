# Test cofania i ponawiania (ZB-10 / etap 3) z weryfikacja w silniku.
#
# Kroki:
#   1. offline: odczyt przesuwanego VOba (mover o unikalnej nazwie) na kopii NEWWORLD (tylko do odczytu zrodla).
#   2. offline: begin_edit, move_object (+200 w osi X), undo (wraca do pozycji wyjsciowej), redo (wraca do +200),
#      commit_edit, save_experimental (BIN_SAFE, NOWY plik).
#   3. offline: ponowne otwarcie zapisu, odczyt pozycji (musi byc +200).
#   4. silnik: kopia zapisu w _work, start gry, open, vob_info -> pozycja musi byc +200 (zgodna z offline).
#   5. Kontrola przeciwna: osobna sesja offline: move + undo + commit + zapis, ponowne otwarcie -> pozycja wyjsciowa.
#
# Wynik: build\undo-test\<znacznik>\result.json
# Uzycie: scripts\native\Invoke-UndoRedoEngineTest.ps1

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$VobName = 'EVT_XARDAS_SECRET_01',
    [double]$Shift = 200.0,
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180
)
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\native\NativeHarnessGuards.ps1')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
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
$outRoot = Join-Path $root "build\undo-test\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\undo\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
$outRedo = Join-Path $saveDir 'NEWWORLD_REDO.ZEN'
$outUndo = Join-Path $saveDir 'NEWWORLD_UNDO.ZEN'
$backupDir = Join-Path $root 'sandbox\save-test\undo\backups'
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }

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
        [void](Close-GameModalDialogs -ProcessId $GameProc.Id -Context $Cmd)
        Start-Sleep -Milliseconds 200
    }
    throw "Brak odpowiedzi na '$Cmd' w ciagu $TimeoutSec s"
}
function Find-Exact($client, $session, [string]$name) {
    $hits = @((Invoke-Offline $client 'find_vobs' @{ session = $session; name_contains = $name; limit = 50 }).objects)
    $exact = @($hits | Where-Object { $_.name -eq $name })
    if ($exact.Count -ne 1) { throw "nazwa '$name' nie jest unikalna offline (dokladnych trafien: $($exact.Count))" }
    return $exact[0]
}
function Max-Abs($a, $b) { $d = 0.0; for ($i = 0; $i -lt 3; $i++) { $x = [math]::Abs([double]$a[$i] - [double]$b[$i]); if ($x -gt $d) { $d = $x } }; return $d }

$res = [ordered]@{ vob = $VobName; shift = $Shift; source = $sourcePath; redo_save = $outRedo; undo_save = $outUndo }
$client = New-OfflineClient -Root $root
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    $v = Find-Exact $client $s $VobName
    $res.id = $v.id
    $res.pos_before = @($v.position | ForEach-Object { [double]$_ })
    $tx = [double]$res.pos_before[0] + $Shift
    $target = @($tx, [double]$res.pos_before[1], [double]$res.pos_before[2])

    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    Invoke-Offline $client 'move_object' @{ session = $s; id = $v.id; position = @($Shift, 0.0, 0.0); relative = $true } | Out-Null
    $afterMove = Invoke-Offline $client 'get_object' @{ session = $s; id = $v.id }
    $res.pos_after_move = @($afterMove.position | ForEach-Object { [double]$_ })
    Invoke-Offline $client 'undo' @{ session = $s } | Out-Null
    $afterUndo = Invoke-Offline $client 'get_object' @{ session = $s; id = $v.id }
    $res.pos_after_undo = @($afterUndo.position | ForEach-Object { [double]$_ })
    Invoke-Offline $client 'redo' @{ session = $s } | Out-Null
    $afterRedo = Invoke-Offline $client 'get_object' @{ session = $s; id = $v.id }
    $res.pos_after_redo = @($afterRedo.position | ForEach-Object { [double]$_ })
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null

    $save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $outRedo; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    $res.redo_save_differences = [int]$save.verification.differences
    $res.redo_save_mesh_preserved = [bool]$save.mesh_preserved
}
finally {
    if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() }
}

# Kontrola przeciwna: move + undo + commit + zapis -> po ponownym otwarciu pozycja wyjsciowa.
$client = New-OfflineClient -Root $root
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    $v = Find-Exact $client $s $VobName
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    Invoke-Offline $client 'move_object' @{ session = $s; id = $v.id; position = @($Shift, 0.0, 0.0); relative = $true } | Out-Null
    Invoke-Offline $client 'undo' @{ session = $s } | Out-Null
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $save2 = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $outUndo; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    $res.undo_save_differences = [int]$save2.verification.differences
}
finally {
    if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() }
}
$client = New-OfflineClient -Root $root
try {
    $s2 = (Invoke-Offline $client 'open_world' @{ path = $outUndo }).session
    $v2 = Find-Exact $client $s2 $VobName
    $res.undo_reopen_pos = @($v2.position | ForEach-Object { [double]$_ })
    $res.undo_reopen_diff_vs_before = Max-Abs $res.undo_reopen_pos $res.pos_before
}
finally {
    if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() }
}

# Ponowne otwarcie zapisu z redo (offline).
$client = New-OfflineClient -Root $root
try {
    $s3 = (Invoke-Offline $client 'open_world' @{ path = $outRedo }).session
    $v3 = Find-Exact $client $s3 $VobName
    $res.redo_reopen_pos = @($v3.position | ForEach-Object { [double]$_ })
    $res.redo_reopen_diff_vs_target = Max-Abs $res.redo_reopen_pos $target
}
finally {
    if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() }
}

# Silnik: kopia zapisu z redo w _work.
$engineWorld = 'S3_UNDO.ZEN'
Copy-Item -LiteralPath $outRedo -Destination (Join-Path $gameRoot "_work\Data\Worlds\$engineWorld") -Force
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) {
        try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw }; Start-Sleep -Seconds 3 }
    }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Engine $gp "open $engineWorld" $CommandTimeoutSec
    $res.open_ok = [bool]$op.ok
    Send-Engine $gp 'suppress_menu on' | Out-Null
    $vi = Send-Engine $gp "vob_info $VobName"
    $res.engine = [ordered]@{ found = [bool]$vi.found; pos = @($vi.pos | ForEach-Object { [double]$_ }) }
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}
$res.engine_diff_vs_target = if ($res.engine.found) { Max-Abs $res.engine.pos $target } else { $null }
$res.pos_after_undo_diff = Max-Abs $res.pos_after_undo $res.pos_before
$res.verdict = if ($res.redo_save_differences -eq 0 -and $res.undo_save_differences -eq 0 -and $res.pos_after_undo_diff -lt 0.01 -and
                   $res.redo_reopen_diff_vs_target -lt 0.01 -and $res.undo_reopen_diff_vs_before -lt 0.01 -and
                   $res.engine.found -and $res.engine_diff_vs_target -lt 0.01) { 'PASS' } else { 'FAIL' }
$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
Write-Host ("verdict={0} engine_diff={1} undo_reopen_diff={2}" -f $res.verdict, $res.engine_diff_vs_target, $res.undo_reopen_diff_vs_before)
