# A2 (hierarchia): dwoch rodzicow i pod kazdym dziecko o tej samej nazwie i tej samej pozycji.
# Bez uwzglednienia rodzica dzieci sa niejednoznaczne. Test sprawdza, ze po zapisie i ponownym otwarciu
# kazde dziecko zachowuje identyfikator swojego rodzica. Wynik: build\stable-ids\hier-<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN'
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\stable-ids\hier-$stamp"
$saveDir = Join-Path $root "sandbox\save-test\stable-ids-hier\$stamp"
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
$sourcePath = Join-Path $root $Source
$savePath = Join-Path $saveDir 'NEWWORLD_HIER.ZEN'

$client = New-OfflineClient -Root $root
$res = [ordered]@{ checks = [ordered]@{} }
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    $p1 = [string](Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_H_P1'; position = @(84700.0, 5451.5, 33300.0) }).id
    $p2 = [string](Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_H_P2'; position = @(84700.0, 5451.5, 33320.0) }).id
    $c1 = [string](Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_H_C'; position = @(84705.0, 5451.5, 33310.0); parent_id = $p1 }).id
    $c2 = [string](Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_H_C'; position = @(84705.0, 5451.5, 33310.0); parent_id = $p2 }).id
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $res.before = [ordered]@{ p1 = $p1; p2 = $p2; c1 = $c1; c2 = $c2 }

    $save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $savePath; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    $res.save = [ordered]@{ differences = [int]$save.verification.differences; table_written = (Test-Path -LiteralPath "$savePath.zbids.json") }

    $s2 = (Invoke-Offline $client 'open_world' @{ path = $savePath }).session
    $res.report = (Invoke-Offline $client 'open_world' @{ path = $savePath }).id_table
    $kids = @((Invoke-Offline $client 'find_vobs' @{ session = $s2; name_contains = 'ZB_H_C'; limit = 50 }).objects) | Where-Object { $_.name -eq 'ZB_H_C' }
    $after = [ordered]@{}
    $after.children = @()
    foreach ($k in $kids) {
        $g = Invoke-Offline $client 'get_object' @{ session = $s2; id = [string]$k.id }
        $after.children += [ordered]@{ id = [string]$k.id; parent_id = [string]$g.parent_id }
    }
    $pp1 = @((Invoke-Offline $client 'find_vobs' @{ session = $s2; name_contains = 'ZB_H_P1'; limit = 5 }).objects) | Where-Object { $_.name -eq 'ZB_H_P1' } | Select-Object -First 1
    $pp2 = @((Invoke-Offline $client 'find_vobs' @{ session = $s2; name_contains = 'ZB_H_P2'; limit = 5 }).objects) | Where-Object { $_.name -eq 'ZB_H_P2' } | Select-Object -First 1
    $after.p1 = [string]$pp1.id
    $after.p2 = [string]$pp2.id
    $res.after = $after
} finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }

$childUnderP1 = @($after.children | Where-Object { $_.parent_id -eq $after.p1 })
$childUnderP2 = @($after.children | Where-Object { $_.parent_id -eq $after.p2 })
$res.checks.parents_keep_ids = [ordered]@{ p1 = ($after.p1 -eq $p1); p2 = ($after.p2 -eq $p2); match = (($after.p1 -eq $p1) -and ($after.p2 -eq $p2)) }
$res.checks.child_under_p1_keeps_id = [ordered]@{ expected = $c1; got = @($childUnderP1 | ForEach-Object { $_.id }); match = ((@($childUnderP1).Count -eq 1) -and (@($childUnderP1)[0].id -eq $c1)) }
$res.checks.child_under_p2_keeps_id = [ordered]@{ expected = $c2; got = @($childUnderP2 | ForEach-Object { $_.id }); match = ((@($childUnderP2).Count -eq 1) -and (@($childUnderP2)[0].id -eq $c2)) }
$res.checks.save_differences_zero = [ordered]@{ match = ($res.save.differences -eq 0) }
$res.checks.table_written = [ordered]@{ match = [bool]$res.save.table_written }
$allMatch = $true
foreach ($k in @($res.checks.Keys)) { if (-not $res.checks[$k].match) { $allMatch = $false } }
$res.checks.all_match = $allMatch
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
