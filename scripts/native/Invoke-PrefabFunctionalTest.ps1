# Etap 2, punkt 2 kolejnosci: prefabrykaty (eksport poddrzewa do pliku ZEN i import do swiata).
#
# Kroki:
#   1. offline: export_prefab swiatla z jednym dzieckiem (recenter=true) do NOWEGO pliku ZEN,
#   2. offline: ponowne otwarcie prefabu (children_count korzenia = 1),
#   3. offline: import_prefab do swiata NEWWORLD w pozycji OFFSET (parent + 600 na osi Z), zapis binsafe,
#   4. ponowne otwarcie zapisu: korzen (szukany po pozycji) ma children_count 1 i range jak oryginal,
#   5. silnik: Invoke-ArchiveFunctionalTest.ps1 na zapisie (archiwum korzenia vs offline).
#
# Wynik: build\prefab-test\<znacznik>\result.json
# Uzycie: scripts\native\Invoke-PrefabFunctionalTest.ps1

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$RootId = 'vob:417',
    [double]$ZShift = 600
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\prefab-test\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\prefab\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
$sourcePath = Join-Path $root $Source
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
$prefabPath = Join-Path $saveDir 'PREFAB_LIGHT.ZEN'
$out = Join-Path $saveDir 'NEWWORLD_PREFAB.ZEN'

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

$res = [ordered]@{ root = $RootId; z_shift = $ZShift; prefab = $prefabPath; save = $out }
$client = New-OfflineClient -Root $root
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    $root0 = Invoke-Offline $client 'get_object' @{ session = $s; id = $RootId }
    $res.root_pos_src = @($root0.position | ForEach-Object { [double]$_ })
    $res.root_children_src = $root0.children_count
    $res.root_range_src = (@((Invoke-Offline $client 'list_properties' @{ session = $s; id = $RootId }).properties) | Where-Object { $_.name -eq 'range' }).value
    $exp = Invoke-Offline $client 'export_prefab' @{ session = $s; id = $RootId; output = $prefabPath; enabled = $true }
    $res.export_response = $exp

    $sp = Invoke-Offline $client 'open_world' @{ path = $prefabPath }
    $pr = Invoke-Offline $client 'get_object' @{ session = $sp.session; id = (@((Invoke-Offline $client 'find_vobs' @{ session = $sp.session; type = 'zCVobLight'; limit = 5 }).objects)[0].id) }
    $res.prefab_root_children = $pr.children_count

    $target = @(0, 1, 2 | ForEach-Object { $res.root_pos_src[$_] })
    $target[2] = $target[2] + $ZShift
    $res.import_target = $target

    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    $imp = Invoke-Offline $client 'import_prefab' @{ session = $s; path = $prefabPath; offset = $target }
    $res.import_response = $imp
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
    $imported = Find-ByType $client $s2 'zCVobLight' { param($o) Near $o $target }
    if ($imported) {
        $res.imported_found = $true; $res.imported_id = $imported.id; $res.imported_children = $imported.children_count
        $res.imported_range = (@((Invoke-Offline $client 'list_properties' @{ session = $s2; id = $imported.id }).properties) | Where-Object { $_.name -eq 'range' }).value
    } else { $res.imported_found = $false }
}
finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }

if ($res.imported_found) {
    $rel = $out.Substring($root.Path.Length + 1)
    $archiveScript = Join-Path $root 'scripts\native\Invoke-ArchiveFunctionalTest.ps1'
    $before = @(Get-ChildItem -Directory -Path (Join-Path $root 'build\archive-test') | ForEach-Object { $_.FullName })
    & powershell -NoProfile -ExecutionPolicy Bypass -Command "& '$archiveScript' -Source '$rel' -VobIds '$($res.imported_id)'" | Out-Null
    $newDir = Get-ChildItem -Directory -Path (Join-Path $root 'build\archive-test') | Where-Object { $before -notcontains $_.FullName } | Sort-Object Name | Select-Object -Last 1
    $res.archive_dir = if ($newDir) { $newDir.FullName } else { $null }
}
$res.verdict = if ($res.imported_found -and $res.imported_children -eq $res.root_children_src -and $res.prefab_root_children -eq $res.root_children_src -and [math]::Abs($res.imported_range - $res.root_range_src) -lt 0.01) { 'PASS (offline; engine position/range via archive_dir)' } else { 'FAIL' }

$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
Write-Host ("verdict={0} imported_children={1} src_children={2} prefab_children={3} range={4}" -f $res.verdict, $res.imported_children, $res.root_children_src, $res.prefab_root_children, $res.imported_range)
