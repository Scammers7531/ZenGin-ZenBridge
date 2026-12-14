# A2: trwale identyfikatory VObow w tabeli pomocniczej <swiat>.zbids.json (tylko backend offline).
# Scenariusz: dodanie obiektow (w tym duplikaty nazw o roznych pozycjach i dwa obiekty o tej samej nazwie
# w tym samym miejscu), zmiana nazwy i pozycji, zapis, ponowne otwarcie. Sprawdza, ze identyfikatory
# przetrwaly, a przy niejednoznacznym dopasowaniu nie sa przypisywane blednemu obiektowi.
# Wynik: build\stable-ids\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN'
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\stable-ids\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\stable-ids\$stamp"
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
$sourcePath = Join-Path $root $Source
$savePath = Join-Path $saveDir 'NEWWORLD_IDS.ZEN'
$tablePath = "$savePath.zbids.json"

$client = New-OfflineClient -Root $root
$res = [ordered]@{ checks = [ordered]@{} }
function Get-ByName($client, $session, [string]$contains) {
    $r = Invoke-Offline $client 'find_vobs' @{ session = $session; name_contains = $contains; limit = 200 }
    return @($r.objects | Where-Object { $_.name -like "$contains*" } | ForEach-Object { [ordered]@{ id = [string]$_.id; name = [string]$_.name; position = @($_.position | ForEach-Object { [double]$_ }) } })
}
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    $res.source_table_report = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).id_table

    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_ID_A'; position = @(84800.0, 5451.5, 33300.0) } | Out-Null
    Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_ID_B'; position = @(84810.0, 5451.5, 33300.0) } | Out-Null
    Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_ID_DUP'; position = @(84820.0, 5451.5, 33300.0) } | Out-Null
    Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_ID_DUP'; position = @(84830.0, 5451.5, 33300.0) } | Out-Null
    Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_ID_AMB'; position = @(84840.0, 5451.5, 33300.0) } | Out-Null
    Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_ID_AMB'; position = @(84840.0, 5451.5, 33300.0) } | Out-Null
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null

    # Zmiana nazwy (A -> A_RENAMED) i przesuniecie B: identyfikatory maja pozostac te same.
    $before = @{}
    foreach ($n in 'ZB_ID_A','ZB_ID_B','ZB_ID_DUP','ZB_ID_AMB') { $before[$n] = Get-ByName $client $s $n }
    $idA = @($before['ZB_ID_A'] | Where-Object { $_.name -eq 'ZB_ID_A' })[0].id
    $idB = @($before['ZB_ID_B'] | Where-Object { $_.name -eq 'ZB_ID_B' })[0].id
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    Invoke-Offline $client 'rename_object' @{ session = $s; id = $idA; new_name = 'ZB_ID_A_RENAMED'; update_references = $false } | Out-Null
    Invoke-Offline $client 'move_object' @{ session = $s; id = $idB; position = @(84812.0, 5451.5, 33300.0); relative = $false; with_children = $false } | Out-Null
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null

    $pre = [ordered]@{}
    foreach ($n in 'ZB_ID_A_RENAMED','ZB_ID_B','ZB_ID_DUP','ZB_ID_AMB') { $pre[$n] = Get-ByName $client $s $n }
    $res.before_save = $pre

    $save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $savePath; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    $res.save = [ordered]@{ differences = [int]$save.verification.differences; table_written = (Test-Path -LiteralPath $tablePath) }

    $s2 = (Invoke-Offline $client 'open_world' @{ path = $savePath }).session
    $rep = (Invoke-Offline $client 'open_world' @{ path = $savePath }).id_table
    $res.report = $rep
    $post = [ordered]@{}
    foreach ($n in 'ZB_ID_A_RENAMED','ZB_ID_B','ZB_ID_DUP','ZB_ID_AMB') { $post[$n] = Get-ByName $client $s2 $n }
    $res.after_reopen = $post
} finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }

# Sprawdzenia
$ok = { param($a, $b) $a -eq $b }
$res.checks.renamed_keeps_id = [ordered]@{ before = $idA; after = @($res.after_reopen['ZB_ID_A_RENAMED'])[0].id; match = ((@($res.after_reopen['ZB_ID_A_RENAMED'])[0].id) -eq $idA) }
$res.checks.moved_keeps_id = [ordered]@{ before = $idB; after = @($res.after_reopen['ZB_ID_B'])[0].id; match = ((@($res.after_reopen['ZB_ID_B'])[0].id) -eq $idB) }
$dupBefore = @($res.before_save['ZB_ID_DUP'] | ForEach-Object { $_.id } | Sort-Object)
$dupAfter = @($res.after_reopen['ZB_ID_DUP'] | ForEach-Object { $_.id } | Sort-Object)
$res.checks.duplicates_unique_position_keep_ids = [ordered]@{ before = $dupBefore; after = $dupAfter; match = (($dupBefore -join ',') -eq ($dupAfter -join ',')) }
$ambBefore = @($res.before_save['ZB_ID_AMB'] | ForEach-Object { $_.id } | Sort-Object)
$ambAfter = @($res.after_reopen['ZB_ID_AMB'] | ForEach-Object { $_.id } | Sort-Object)
$ambLeaked = @($ambAfter | Where-Object { $ambBefore -contains $_ })
$res.checks.ambiguous_not_given_old_ids = [ordered]@{ before = $ambBefore; after = $ambAfter; leaked_ids = $ambLeaked; match = ($ambLeaked.Count -eq 0) }
$allAfter = @($res.after_reopen.Values | ForEach-Object { $_ } | ForEach-Object { $_.id })
$res.checks.ids_unique_after_reopen = [ordered]@{ count = $allAfter.Count; distinct = (@($allAfter | Sort-Object -Unique)).Count; match = ($allAfter.Count -eq (@($allAfter | Sort-Object -Unique)).Count) }
$testAmb = @($res.report.ambiguous | Where-Object { $_.name -eq "ZB_ID_AMB" }).Count
$res.checks.report_ambiguous_test_objects = [ordered]@{ ambiguous_test_objects = $testAmb; world_ambiguous_total = @($res.report.ambiguous).Count; match = ($testAmb -eq 2) }
$res.checks.table_written = [ordered]@{ match = [bool]$res.save.table_written }
$res.checks.save_differences_zero = [ordered]@{ match = ($res.save.differences -eq 0) }
$allMatch = $true
foreach ($k in @($res.checks.Keys)) { if (-not $res.checks[$k].match) { $allMatch = $false } }
$res.checks.all_match = $allMatch
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
