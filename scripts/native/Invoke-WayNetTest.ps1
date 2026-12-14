# Etap 3 (WayNet): dodanie dwoch waypointow, polaczenie ich (connect_waypoints), zapis offline,
# ponowne otwarcie w nowym procesie Gothica i odczyt waypoint_info (edge_count, neighbors) po obu stronach.
# Wynik: build\waynet\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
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
$sourcePath = Join-Path $root $Source
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\waynet\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\waynet\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }
$posA = @(30200.0, 5260.0, -15700.0)
$posB = @(30260.0, 5260.0, -15700.0)
$nameA = 'ZB_WP_A'; $nameB = 'ZB_WP_B'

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
$res = [ordered]@{ engine = [ordered]@{}; checks = [ordered]@{} }
$savePath = Join-Path $saveDir 'NEWWORLD_WN.ZEN'
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    Invoke-Offline $client 'add_waypoint' @{ session = $s; name = $nameA; position = $posA } | Out-Null
    Invoke-Offline $client 'add_waypoint' @{ session = $s; name = $nameB; position = $posB } | Out-Null
    Invoke-Offline $client 'connect_waypoints' @{ session = $s; a = $nameA; b = $nameB } | Out-Null
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $savePath; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    $res.save = [ordered]@{ path = $savePath; differences = [int]$save.verification.differences; mesh_preserved = [bool]$save.mesh_preserved }
    $s2 = (Invoke-Offline $client 'open_world' @{ path = $savePath }).session
    $wp = Invoke-Offline $client 'list_waypoints' @{ session = $s2; limit = 1000 }
    $offA = $null; $offB = $null
    foreach ($w in @($wp.items)) { if ($w.name -eq $nameA) { $offA = $w }; if ($w.name -eq $nameB) { $offB = $w } }
    $res.offline_after_save = [ordered]@{ A_edges = if ($offA) { $offA.edges } else { $null }; B_edges = if ($offB) { $offB.edges } else { $null } }
} finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }

Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
Copy-Item -LiteralPath $savePath -Destination (Join-Path $gameRoot '_work\Data\Worlds\S3_WN.ZEN') -Force
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Engine $gp 'open S3_WN.ZEN' $CommandTimeoutSec
    $res.engine.open_ok = [bool]$op.ok
    Send-Engine $gp 'suppress_menu on' | Out-Null
    $res.engine.A = Send-Engine $gp "waypoint_info $nameA"
    $res.engine.B = Send-Engine $gp "waypoint_info $nameB"
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}

$A = $res.engine.A; $B = $res.engine.B
$res.checks.A_found = [ordered]@{ match = [bool]$A.found }
$res.checks.B_found = [ordered]@{ match = [bool]$B.found }
$res.checks.A_linked_to_B = [ordered]@{ expected = $nameB; neighbors = $A.neighbors; match = (@($A.neighbors) -contains $nameB) }
$res.checks.B_linked_to_A = [ordered]@{ expected = $nameA; neighbors = $B.neighbors; match = (@($B.neighbors) -contains $nameA) }
$res.checks.all_match = -not (@($res.checks.Values | Where-Object { -not $_.match }).Count)
$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
