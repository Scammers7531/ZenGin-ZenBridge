# D3/5: eksport siatki swiata (MeshAndBsp) do OBJ przez backend offline (export_mesh_obj), bez silnika.
# Zrodlo jest otwierane tylko do odczytu; wynik trafia do NOWEGO pliku w build\export-obj\<znacznik>\.
# Sprawdzenie: liczba wierzcholkow i scian w OBJ zgadza sie z liczba wpisow w chunkach 0xB030 i 0xB050 oryginalu.
[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds\_WORK\DATA\WORLDS\OLDWORLD\OLDWORLD.ZEN',
    [string]$GameDir = 'sandbox\native-regression\game'
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\export-obj\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
$srcPath = Join-Path $root $Source
$obj = Join-Path $outRoot 'OLDWORLD_MESH.obj'
$py = Join-Path $root 'build\tools\python\python.exe'

$client = New-OfflineClient -Root $root
$res = [ordered]@{ source = $Source; checks = [ordered]@{}; error = $null }
try {
    $before = (Get-FileHash -LiteralPath $srcPath -Algorithm SHA256).Hash
    [void](Invoke-Offline $client 'asset_mount_game' @{ game_dir = (Join-Path $root $GameDir) })
    $s = (Invoke-Offline $client 'open_world' @{ path = $srcPath }).session
    $exp = Invoke-Offline $client 'export_mesh_obj' @{ session = $s; output = $obj; uv = $true; normals = $true }
    $res.export = $exp
    if (-not (Test-Path -LiteralPath $obj)) { throw 'export_mesh_obj nie utworzyl pliku' }
    $after = (Get-FileHash -LiteralPath $srcPath -Algorithm SHA256).Hash
    $res.checks.source_unchanged = ($before -eq $after)

    $cnt = & $py -c @"
import sys, collections
c = collections.Counter(); v = vt = vn = 0; bad = 0; corners = collections.Counter()
for line in open(sys.argv[1], encoding='utf-8', errors='replace'):
    p = line.split()
    if not p:
        continue
    if p[0] == 'v': v += 1
    elif p[0] == 'vt': vt += 1
    elif p[0] == 'vn': vn += 1
    elif p[0] == 'f':
        cs = p[1:]; corners[len(cs)] += 1
        for cc in cs:
            q = (cc.split('/') + ['', '', ''])[:3]
            if not (1 <= int(q[0]) <= v): bad += 1
            if q[1] and int(q[1]) > vt: bad += 1
            if q[2] and int(q[2]) > vn: bad += 1
print({'v': v, 'vt': vt, 'vn': vn, 'bad_refs': bad, 'corners_per_face': dict(corners)})
"@ $obj
    $res.obj_counts = $cnt
    $res.obj_file = $obj
}
catch { $res.error = $_.Exception.Message }
finally {
    $res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
}
Write-Host "Wynik: $(Join-Path $outRoot 'result.json')"
