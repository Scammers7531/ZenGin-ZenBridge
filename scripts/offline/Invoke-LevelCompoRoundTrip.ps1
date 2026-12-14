# D5/5: test round-trip geometrii poziomu. OBJ siatki swiata -> MSH (import_obj_model) -> VOb zCVobLevelCompo
# w KOPII swiata (add_object, zapis offline z zachowana siatka) -> plik gotowy do kompilacji w silniku
# (Invoke-CompileWorldTest.ps1). Zrodlo jest otwierane tylko do odczytu. MSH trafia do sandbox\native-regression\
# game\_work\Data\Meshes na czas testu i jest usuwany. Wynik: build\roundtrip-d5\<znacznik>\result.json.
[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds\_WORK\DATA\WORLDS\OLDWORLD\OLDWORLD.ZEN',
    [string]$MeshSource = 'sandbox\worlds\extracted-gothicvdfs\Worlds\_WORK\DATA\WORLDS\OLDWORLD\OLDWORLD.ZEN',
    [string]$GameDir = 'sandbox\native-regression\game',
    [string]$MeshName = 'D5ROUND',
    [double]$Scale = 1.0,
    [string]$Visual = ''
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\roundtrip-d5\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\d5\$stamp"
$backupDir = Join-Path $root 'sandbox\save-test\d5\backups'
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir, $backupDir | Out-Null
$srcPath = Join-Path $root $Source
$meshSrcPath = Join-Path $root $MeshSource
$objPath = Join-Path $outRoot 'OLDWORLD_MESH.obj'
$mshPath = Join-Path $outRoot "$MeshName.MSH"
$worldOut = Join-Path $saveDir 'OLDWORLD_D5.ZEN'
$meshDirGame = Join-Path $root "$GameDir\_work\Data\Meshes"
$meshGameCopy = Join-Path $meshDirGame "$MeshName.MSH"
if (Test-Path -LiteralPath $meshGameCopy) { throw "Plik $meshGameCopy juz istnieje; usun go (wlasna kopia testowa)." }

$client = New-OfflineClient -Root $root
$res = [ordered]@{ source = $Source; steps = [ordered]@{}; error = $null; world = $null; msh = $null }
try {
    $before = (Get-FileHash -LiteralPath $srcPath -Algorithm SHA256).Hash
    [void](Invoke-Offline $client 'asset_mount_game' @{ game_dir = (Join-Path $root $GameDir) })
    $sm = (Invoke-Offline $client 'open_world' @{ path = $meshSrcPath }).session
    $res.steps.export_obj = Invoke-Offline $client 'export_mesh_obj' @{ session = $sm; output = $objPath; uv = $true; normals = $true }
    $imp = Invoke-Offline $client 'import_obj_model' @{ path = $objPath; output = $mshPath; enabled = $true; scale = $Scale; mesh_name = $MeshName }
    $res.steps.import_msh = $imp
    $res.msh = $mshPath

    # Kopia robocza: VOb poziomu z tym MSH w pozycji swiata (0,0,0); zaleznosci sprawdzane przez backend.
    $s = (Invoke-Offline $client 'open_world' @{ path = $srcPath }).session
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    $add = Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVobLevelCompo'; name = $MeshName; position = @(0, 0, 0); visual = $(if ($Visual) { $Visual } else { "$MeshName.MSH" }) }
    $res.steps.add_levelcompo = $add
    $res.steps.commit = Invoke-Offline $client 'commit_edit' @{ session = $s }

    $sv = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $worldOut; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe'; allow_mesh_reserialization = $true }
    $res.steps.save = $sv
    $res.world = $worldOut
    $res.checks = [ordered]@{ source_unchanged = ((Get-FileHash -LiteralPath $srcPath -Algorithm SHA256).Hash -eq $before) }
}
catch { $res.error = $_.Exception.Message }
finally {
    $res | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
}
Write-Host "Wynik: $(Join-Path $outRoot 'result.json')"
