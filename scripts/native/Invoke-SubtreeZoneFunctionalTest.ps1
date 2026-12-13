# Etap 2, punkty 2-3 kolejnosci: kopiowanie poddrzewa (duplicate_object) i zmiana strefy (zCZoneZFog),
# w JEDNYM zapisie (grupowanie przebiegow, zeby nie zapisywac swiata wiele razy).
#
# Kroki (offline, kopia zapisu w nowym pliku):
#   1. zmiana range_center strefy zCZoneZFog (domyslnie 4500 -> 3000),
#   2. duplicate_object swiatla z jednym dzieckiem (poddrzewo) z przesunieciem,
#   3. zapis binsafe i ponowne otwarcie: kopia i strefa odnalezione po POZYCJI (id nie sa stabilne),
#      sprawdzenie children_count kopii i oryginalu, wartosci strefy.
# Silnik: Invoke-ArchiveFunctionalTest.ps1 na tym zapisie (archiwum strefy i kopii swiatla vs offline).
#
# Wynik: build\subtree-zone-test\<znacznik>\result.json
# Uzycie: scripts\native\Invoke-SubtreeZoneFunctionalTest.ps1

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$ZoneId = 'vob:1237',
    [double]$NewRangeCenter = 3000,
    [string]$ParentLightId = 'vob:417',
    [double[]]$Offset = @(0, 0, 300)
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\subtree-zone-test\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\subtree-zone\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
$sourcePath = Join-Path $root $Source
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
$out = Join-Path $saveDir 'NEWWORLD_SUBTREE_ZONE.ZEN'

function Find-ByType($client, $session, [string]$type, [scriptblock]$pred) {
    $offset = 0
    while ($true) {
        $page = @((Invoke-Offline $client 'find_vobs' @{ session = $session; type = $type; limit = 1000; offset = $offset }).objects)
        foreach ($o in $page) { if (& $pred $o) { return $o } }
        if ($page.Count -lt 1000) { return $null }
        $offset += 1000
    }
}
function Near($o, [double[]]$p, [double]$tol = 0.5) {
    $q = @($o.position | ForEach-Object { [double]$_ })
    return ([math]::Abs($q[0] - $p[0]) -le $tol) -and ([math]::Abs($q[1] - $p[1]) -le $tol) -and ([math]::Abs($q[2] - $p[2]) -le $tol)
}

$res = [ordered]@{ zone = $ZoneId; new_range_center = $NewRangeCenter; parent_light = $ParentLightId; offset = $Offset; save = $out }
$client = New-OfflineClient -Root $root
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    $zoneSrc = Invoke-Offline $client 'get_object' @{ session = $s; id = $ZoneId }
    $lightSrc = Invoke-Offline $client 'get_object' @{ session = $s; id = $ParentLightId }
    $res.parent_children_before = $lightSrc.children_count
    $res.parent_pos = @($lightSrc.position | ForEach-Object { [double]$_ })
    $res.zone_pos = @($zoneSrc.position | ForEach-Object { [double]$_ })
    $res.zone_range_center_before = (@((Invoke-Offline $client 'list_properties' @{ session = $s; id = $ZoneId }).properties) | Where-Object { $_.name -eq 'range_center' }).value

    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    Invoke-Offline $client 'set_property' @{ session = $s; id = $ZoneId; field = 'range_center'; value = $NewRangeCenter } | Out-Null
    $dup = Invoke-Offline $client 'duplicate_object' @{ session = $s; id = $ParentLightId; offset = $Offset }
    $res.duplicate_response = $dup
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $save = Invoke-Offline $client 'save_experimental' @{
        session = $s; output = $out; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe'
    }
    $res.save_differences = [int]$save.verification.differences
}
finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }

$client = New-OfflineClient -Root $root
try {
    $s2 = (Invoke-Offline $client 'open_world' @{ path = $out }).session
    $zone2 = Find-ByType $client $s2 'zCZoneZFog' { param($o) Near $o $res.zone_pos }
    $res.zone_id_in_save = $zone2.id
    $res.zone_range_center_after = (@((Invoke-Offline $client 'list_properties' @{ session = $s2; id = $zone2.id }).properties) | Where-Object { $_.name -eq 'range_center' }).value
    $lightOrig = Find-ByType $client $s2 'zCVobLight' { param($o) Near $o $res.parent_pos }
    $res.parent_children_after = $lightOrig.children_count
    $copyPos = @(0, 1, 2 | ForEach-Object { $res.parent_pos[$_] + $Offset[$_] })
    $copy = Find-ByType $client $s2 'zCVobLight' { param($o) Near $o $copyPos }
    if ($copy) {
        $res.copy_found = $true; $res.copy_id_in_save = $copy.id; $res.copy_children = $copy.children_count
        $res.copy_range = (@((Invoke-Offline $client 'list_properties' @{ session = $s2; id = $copy.id }).properties) | Where-Object { $_.name -eq 'range' }).value
    } else { $res.copy_found = $false }
}
finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }

if ($res.copy_found) {
    $rel = $out.Substring($root.Path.Length + 1)
    $archiveScript = Join-Path $root 'scripts\native\Invoke-ArchiveFunctionalTest.ps1'
    $before = @(Get-ChildItem -Directory -Path (Join-Path $root 'build\archive-test') | ForEach-Object { $_.FullName })
    & powershell -NoProfile -ExecutionPolicy Bypass -Command "& '$archiveScript' -Source '$rel' -VobIds '$($res.zone_id_in_save)','$($res.copy_id_in_save)'" | Out-Null
    $newDir = Get-ChildItem -Directory -Path (Join-Path $root 'build\archive-test') | Where-Object { $before -notcontains $_.FullName } | Sort-Object Name | Select-Object -Last 1
    $res.archive_dir = if ($newDir) { $newDir.FullName } else { $null }
    if ($newDir) {
        $zt = [IO.File]::ReadAllText((Join-Path $newDir.FullName ($res.zone_id_in_save.Replace(':', '_') + '.txt')))
        $m = [regex]::Match($zt, '(?im)^\s*\S*range\S*center\S*=\S+.*$')
        $res.engine_zone_archive_range_line = if ($m.Success) { $m.Value.Trim() } else { ($zt -split "`n" | Where-Object { $_ -match 'range|Range' } | Select-Object -First 5) -join ' | ' }
    }
}
$res.verdict = if ($res.copy_found -and [math]::Abs($res.zone_range_center_after - $NewRangeCenter) -lt 0.01 -and $res.parent_children_after -eq $res.parent_children_before -and $res.copy_children -eq $res.parent_children_before) { 'PASS (offline structure; engine via archive, see archive_dir)' } else { 'FAIL' }

$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
Write-Host ("verdict={0} zone_range={1} copy_children={2} parent_children={3}" -f $res.verdict, $res.zone_range_center_after, $res.copy_children, $res.parent_children_after)
