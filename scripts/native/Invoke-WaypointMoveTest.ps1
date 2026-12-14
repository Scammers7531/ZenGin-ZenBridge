# Wyjasnienie zmiany wysokosci waypointow: przesuniecie ISTNIEJACEGO waypointu (TOT) przez set_waypoint
# o +50 na osi Y, zapis offline, ponowne otwarcie w nowym procesie Gothica i odczyt waypoint_info.
# Jesli silnik zachowuje wysokosc 5539,5 - zmiana dotyczy tylko dodawania. Jesli wraca do podloza - silnik
# przesuwa waypointy przy wczytaniu (nie przy dodawaniu).
# Wynik: build\waynet\move-<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Name = 'TOT',
    [double]$DeltaY = 50.0,
    [double]$DeltaX = 0.0,
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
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
$sourcePath = Join-Path $root 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN'
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\waynet\move-$stamp"
$saveDir = Join-Path $root "sandbox\save-test\waynet-move\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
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
            if ($text.Length -gt 0) { try { $obj = $text | ConvertFrom-Json } catch { $obj = $null }; if ($obj -and $obj.command -eq $cmdName) { return $obj } }
        }
        if ($GameProc.HasExited) { throw "Gra zakonczyla dzialanie podczas: $Cmd" }
        [void](Close-GameModalDialogs -ProcessId $GameProc.Id -Context $Cmd)
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd'"
}

$client = New-OfflineClient -Root $root
$res = [ordered]@{ name = $Name; delta_x = $DeltaX; delta_y = $DeltaY; engine = [ordered]@{}; checks = [ordered]@{} }
$savePath = Join-Path $saveDir 'NEWWORLD_WMV.ZEN'
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    $wp = Invoke-Offline $client 'list_waypoints' @{ session = $s; limit = 1000 }
    $before = $null
    foreach ($w in @($wp.items)) { if ($w.name -eq $Name) { $before = $w; break } }
    if (-not $before) { throw "Brak waypointu $Name w zrodle" }
    $pos0 = @($before.position | ForEach-Object { [double]$_ })
    $newPos = @(($pos0[0] + $DeltaX), ($pos0[1] + $DeltaY), $pos0[2])
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    Invoke-Offline $client 'set_waypoint' @{ session = $s; name = $Name; field = 'position'; value = $newPos } | Out-Null
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $savePath; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    $res.save = [ordered]@{ path = $savePath; differences = [int]$save.verification.differences; mesh_preserved = [bool]$save.mesh_preserved }
    $s2 = (Invoke-Offline $client 'open_world' @{ path = $savePath }).session
    $wp2 = Invoke-Offline $client 'list_waypoints' @{ session = $s2; limit = 1000 }
    $after = $null
    foreach ($w in @($wp2.items)) { if ($w.name -eq $Name) { $after = $w; break } }
    $res.source_position = $pos0
    $res.requested_position = $newPos
    $res.offline_after_save = if ($after) { @($after.position | ForEach-Object { [double]$_ }) } else { $null }
} finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }

Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
Copy-Item -LiteralPath $savePath -Destination (Join-Path $gameRoot '_work\Data\Worlds\S3_WMV.ZEN') -Force
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Engine $gp 'open S3_WMV.ZEN' $CommandTimeoutSec
    $res.engine.open_ok = [bool]$op.ok
    Send-Engine $gp 'suppress_menu on' | Out-Null
    $res.engine.wp = Send-Engine $gp "waypoint_info $Name"
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}

$enginePos = @($res.engine.wp.pos | ForEach-Object { [double]$_ })
$res.engine_position = $enginePos
$res.checks.engine_keeps_moved_height = [ordered]@{ requested_y = $newPos[1]; engine_y = if ($enginePos.Count -eq 3) { $enginePos[1] } else { $null }; match = ($enginePos.Count -eq 3 -and [math]::Abs($enginePos[1] - $newPos[1]) -lt 0.5) }
$res.checks.all_match = [bool]$res.checks.engine_keeps_moved_height.match
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
