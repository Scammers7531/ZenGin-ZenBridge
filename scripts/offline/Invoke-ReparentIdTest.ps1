# A2 (zmiana rodzica): dziecko przeniesione z jednego rodzica do drugiego zachowuje swoj identyfikator
# po zapisie i ponownym otwarciu. Sprawdza tez, ze drugi rodzic nie dostaje identyfikatora dziecka.
# Kopie zapisow sa wlasnymi plikami testowymi w sandbox\save-test; po tescie sa usuwane.
# Wynik: build\stable-ids\reparent-<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN'
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\stable-ids\reparent-$stamp"
$saveDir = Join-Path $root "sandbox\save-test\stable-ids-reparent\$stamp"
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
$sourcePath = Join-Path $root $Source
$save1 = Join-Path $saveDir 'NEWWORLD_RP1.ZEN'
$save2 = Join-Path $saveDir 'NEWWORLD_RP2.ZEN'

$client = New-OfflineClient -Root $root
$res = [ordered]@{ checks = [ordered]@{} }
function Find-One($client, $session, [string]$name) {
    $hits = @((Invoke-Offline $client 'find_vobs' @{ session = $session; name_contains = $name; limit = 50 }).objects) | Where-Object { $_.name -eq $name }
    return @($hits)
}
try {
    # 1) Dwaj rodzice i dziecko pod P1; zapis 1; ponowne otwarcie.
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    $p1 = [string](Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_R_P1'; position = @(84800.0, 5451.5, 33300.0) }).id
    $p2 = [string](Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_R_P2'; position = @(84800.0, 5451.5, 33330.0) }).id
    $c = [string](Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_R_C'; position = @(84805.0, 5451.5, 33310.0); parent_id = $p1 }).id
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $res.before = [ordered]@{ p1 = $p1; p2 = $p2; child = $c }
    $sv1 = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $save1; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    $res.save1_differences = [int]$sv1.verification.differences

    # 2) Ponowne otwarcie zapisu 1, przeniesienie dziecka pod P2, zapis 2, ponowne otwarcie.
    $s2 = (Invoke-Offline $client 'open_world' @{ path = $save1 }).session
    $ids1 = @(Find-One $client $s2 'ZB_R_C')
    $res.reopen1_child_ids = @($ids1 | ForEach-Object { [string]$_.id })
    $cId1 = [string]$ids1[0].id
    $p2b = [string](Find-One $client $s2 'ZB_R_P2' | Select-Object -First 1).id
    $p1b = [string](Find-One $client $s2 'ZB_R_P1' | Select-Object -First 1).id
    Invoke-Offline $client 'begin_edit' @{ session = $s2 } | Out-Null
    Invoke-Offline $client 'reparent_object' @{ session = $s2; id = $cId1; new_parent_id = $p2b } | Out-Null
    Invoke-Offline $client 'commit_edit' @{ session = $s2 } | Out-Null
    $sv2 = Invoke-Offline $client 'save_experimental' @{ session = $s2; output = $save2; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    $res.save2_differences = [int]$sv2.verification.differences

    $s3 = (Invoke-Offline $client 'open_world' @{ path = $save2 }).session
    $ids2 = @(Find-One $client $s3 'ZB_R_C')
    $res.reopen2_child = @($ids2 | ForEach-Object { [ordered]@{ id = [string]$_.id } })
    $cId2 = [string]$ids2[0].id
    $g = Invoke-Offline $client 'get_object' @{ session = $s3; id = $cId2 }
    $p2c = [string](Find-One $client $s3 'ZB_R_P2' | Select-Object -First 1).id
    $p1c = [string](Find-One $client $s3 'ZB_R_P1' | Select-Object -First 1).id
    $res.reopen2_parent_id = [string]$g.parent_id
    $res.reopen2_p1 = $p1c
    $res.reopen2_p2 = $p2c
    $res.after = [ordered]@{ child_id = $cId2; p1 = $p1c; p2 = $p2c }
}
finally {
    if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() }
}

$res.checks.child_keeps_id_after_reparent = [ordered]@{ expected = $c; got = $res.after.child_id; match = ($res.after.child_id -eq $c) }
$res.checks.child_parent_is_p2 = [ordered]@{ expected = $p2; got = $res.reopen2_parent_id; match = ($res.reopen2_parent_id -eq $p2) }
$res.checks.p1_keeps_id = [ordered]@{ expected = $p1; got = $res.after.p1; match = ($res.after.p1 -eq $p1) }
$res.checks.p2_keeps_id = [ordered]@{ expected = $p2; got = $res.after.p2; match = ($res.after.p2 -eq $p2) }
$res.checks.save1_differences_zero = [ordered]@{ got = $res.save1_differences; match = ($res.save1_differences -eq 0) }
$res.checks.save2_differences_zero = [ordered]@{ got = $res.save2_differences; match = ($res.save2_differences -eq 0) }
$allMatch = $true
foreach ($k in @($res.checks.Keys)) { if (-not $res.checks[$k].match) { $allMatch = $false } }
$res.checks.all_match = $allMatch

# Sprzatanie: kopie testowe tego uruchomienia (wynik zostaje).
. (Join-Path $root 'scripts\portable\ZenBridge-PathGuard.ps1')
Remove-ZbWorkDirectory -Path $saveDir -Within (Join-Path $root 'sandbox\save-test')
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
