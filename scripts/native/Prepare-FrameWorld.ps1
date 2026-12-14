# Przygotowanie kopii testowej swiata do kadrowania: S3_FRAME.ZEN (kopia S3_FURN.ZEN z test-copy _work).
# Nadaje nazwy dwom obiektom, zeby mozna je wskazac w cam_pose / Invoke-AutoFrame:
#   ZB_FRAME_TABLE - stol wewnatrz budynku (obiekt w pomieszczeniu),
#   ZB_FRAME_TREE  - drzewo na otwartej przestrzeni (najdalej od budynku).
# Oryginalne swiaty i instalacje Gothica nie sa dotykane. Wynik: build\frame-world\<znacznik>\result.json

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$client = New-OfflineClient -Root $root
$worlds = Join-Path $root 'sandbox\native-regression\game\_work\Data\Worlds'
$srcPath = Join-Path $worlds 'S3_FURN.ZEN'
$dstPath = Join-Path $worlds 'S3_FRAME.ZEN'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\frame-world\$stamp"
$backupDir = Join-Path $outRoot 'backup'
New-Item -ItemType Directory -Force -Path $outRoot, $backupDir | Out-Null
if (-not (Test-Path -LiteralPath $srcPath)) { throw "Brak $srcPath" }

$s = (Invoke-Offline $client 'open_world' @{ path = $srcPath }).session
$r = Invoke-Offline $client 'find_vobs' @{ session = $s; name_contains = ''; limit = 5000 }
$objs = @($r.objects)

# Stol wewnatrz budynku: DT_TABLE_V3 blisko (29832, 5194, -14823) - wybor najblizszego obiektu tego typu.
$tableAnchor = @(29832.0, 5194.0, -14823.0)
$table = $objs | Where-Object { $_.visual -eq 'NW_CITY_TABLE_PEASANT_01.3DS' } |
    Sort-Object { [math]::Pow($_.position[0] - $tableAnchor[0], 2) + [math]::Pow($_.position[2] - $tableAnchor[2], 2) } | Select-Object -First 1
if (-not $table) { throw 'Brak stolu NW_CITY_TABLE_PEASANT_01.3DS' }

# Drzewo na otwartej przestrzeni: najblizsze drzewo w odleglosci > 1500 jednostek od budynku, na tym samym poziomie terenu (+-600).
$housePt = @(29900.0, 5200.0, -14900.0)
$tree = $objs | Where-Object { $_.visual -like 'NW_NATURE_*' -and ([math]::Sqrt([math]::Pow($_.position[0] - $housePt[0], 2) + [math]::Pow($_.position[2] - $housePt[2], 2)) -gt 1500) -and ([math]::Abs($_.position[1] - $housePt[1]) -lt 600) } |
    Sort-Object { [math]::Pow($_.position[0] - $housePt[0], 2) + [math]::Pow($_.position[2] - $housePt[2], 2) } | Select-Object -First 1
if (-not $tree) { throw 'Brak roslinnosci NW_NATURE_*' }

$res = [ordered]@{ source = $srcPath; output = $dstPath; table = [ordered]@{ id = $table.id; pos = $table.position; visual = $table.visual }; tree = [ordered]@{ id = $tree.id; pos = $tree.position; visual = $tree.visual } }

Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
Invoke-Offline $client 'rename_object' @{ session = $s; id = $table.id; new_name = 'ZB_FRAME_TABLE'; update_references = $false } | Out-Null
Invoke-Offline $client 'rename_object' @{ session = $s; id = $tree.id; new_name = 'ZB_FRAME_TREE'; update_references = $false } | Out-Null
Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
$save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $dstPath; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
$res.save_differences = [int]$save.verification.differences

$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
