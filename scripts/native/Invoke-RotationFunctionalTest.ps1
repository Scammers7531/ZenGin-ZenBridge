# Test orientacji obiektu (etap 2, punkt 1 kolejnosci): czy obrot wykonany offline trafia do silnika.
#
# Kroki:
#   1. offline: odczyt macierzy obrotu obiektu (get_object) w oryginale (tylko do odczytu),
#   2. offline: rotate_object (os, stopnie) na kopii w edycji, zapis do NOWEGO pliku (binsafe),
#   3. odczyt macierzy z pliku po obrocie (offline, ponowne otwarcie),
#   4. silnik: Invoke-ArchiveFunctionalTest.ps1 na zapisie -> trafoOSToWSRot z archiwum silnika,
#   5. porownanie: silnik vs offline po obrocie (konwencja wierszy i transpozycja), silnik vs przed obrotem.
#
# Wynik: build\rotation-test\<znacznik>\result.json
# Uzycie: scripts\native\Invoke-RotationFunctionalTest.ps1

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$VobId = 'vob:15741',
    [double[]]$Axis = @(0, 1, 0),
    [double]$Degrees = 90
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$inv = [Globalization.CultureInfo]::InvariantCulture
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\rotation-test\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\rotation\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
$sourcePath = Join-Path $root $Source
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
$out = Join-Path $saveDir 'NEWWORLD_ROT.ZEN'

function Get-Rot($obj) {
    if ($null -eq $obj.rotation) { throw "get_object nie zwraca 'rotation'" }
    return @($obj.rotation | ForEach-Object { [double]$_ })
}

$res = [ordered]@{ vob = $VobId; axis = $Axis; degrees = $Degrees; source = $sourcePath; save = $out }
$client = New-OfflineClient -Root $root
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    $before = Invoke-Offline $client 'get_object' @{ session = $s; id = $VobId }
    $res.rot_before = Get-Rot $before
    $res.pos = @($before.position | ForEach-Object { [double]$_ })

    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    $rot = Invoke-Offline $client 'rotate_object' @{ session = $s; id = $VobId; axis = $Axis; degrees = $Degrees }
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $save = Invoke-Offline $client 'save_experimental' @{
        session = $s; output = $out; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe'
    }
    $res.save_differences = [int]$save.verification.differences
    $res.save_mesh_preserved = [bool]$save.mesh_preserved
}
finally {
    if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() }
}

$client = New-OfflineClient -Root $root
try {
    $s2 = (Invoke-Offline $client 'open_world' @{ path = $out }).session
    $after = Invoke-Offline $client 'get_object' @{ session = $s2; id = $VobId }
    $res.rot_after_offline = Get-Rot $after
    $res.pos_after_offline = @($after.position | ForEach-Object { [double]$_ })
}
finally {
    if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() }
}

# Silnik: archiwum obiektu z zapisu po obrocie (ten sam skrypt, co w B7).
$archiveScript = Join-Path $root 'scripts\native\Invoke-ArchiveFunctionalTest.ps1'
$before_archives = @(Get-ChildItem -Directory -Path (Join-Path $root 'build\archive-test') -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
$relOut = $out.Substring($root.Path.Length + 1)   # skrypt archiwum przyjmuje sciezke wzgledna do projektu
& powershell -NoProfile -ExecutionPolicy Bypass -Command "& '$archiveScript' -Source '$relOut' -VobIds '$VobId'" | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Invoke-ArchiveFunctionalTest.ps1 zakonczyl sie kodem $LASTEXITCODE" }
$newDir = Get-ChildItem -Directory -Path (Join-Path $root 'build\archive-test') | Where-Object { $before_archives -notcontains $_.FullName } | Sort-Object Name | Select-Object -Last 1
if (-not $newDir) { throw 'brak nowego katalogu archiwum' }
$txtPath = Join-Path $newDir.FullName (($VobId.Replace(':', '_')) + '.txt')
$txt = [IO.File]::ReadAllText($txtPath)
$m = [regex]::Match($txt, 'trafoOSToWSRot=raw:([0-9a-fA-F]+)')
if (-not $m.Success) { throw 'brak trafoOSToWSRot w archiwum' }
$hex = $m.Groups[1].Value
$bytes = New-Object byte[] ($hex.Length / 2)
for ($i = 0; $i -lt $bytes.Length; $i++) { $bytes[$i] = [Convert]::ToByte($hex.Substring($i * 2, 2), 16) }
$eng = @(0..8 | ForEach-Object { [double][BitConverter]::ToSingle($bytes, $_ * 4) })
$res.rot_engine = $eng
$res.archive_dir = $newDir.FullName

function Max-Diff($a, $b) { $d = 0.0; for ($i = 0; $i -lt 9; $i++) { $x = [math]::Abs($a[$i] - $b[$i]); if ($x -gt $d) { $d = $x } }; return $d }
function Transpose9($a) { return @($a[0], $a[3], $a[6], $a[1], $a[4], $a[7], $a[2], $a[5], $a[8]) }
$res.diff_engine_vs_offline_after_rows = Max-Diff $eng $res.rot_after_offline
$res.diff_engine_vs_offline_after_transposed = Max-Diff $eng (Transpose9 $res.rot_after_offline)
$res.diff_engine_vs_before = Max-Diff $eng $res.rot_before
$res.diff_offline_after_vs_before = Max-Diff $res.rot_after_offline $res.rot_before
$res.verdict = if ([math]::Min($res.diff_engine_vs_offline_after_rows, $res.diff_engine_vs_offline_after_transposed) -lt 1e-3 -and $res.diff_engine_vs_before -gt 1e-3) { 'PASS' } else { 'FAIL' }

$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
Write-Host ("verdict={0} rows={1:G6} transposed={2:G6} vs_before={3:G6}" -f $res.verdict, $res.diff_engine_vs_offline_after_rows, $res.diff_engine_vs_offline_after_transposed, $res.diff_engine_vs_before)
