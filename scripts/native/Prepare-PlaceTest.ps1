# Test A5: dodaje stol w miejscu, ktore model_preview oznaczyl jako ready=true (S3_FRAME), i zapisuje kopie testowa S3_PLACE.ZEN.
# Oryginalne swiaty nie sa dotykane (zapis do nowego pliku w _work kopii testowej). Wynik: build\place-test\<znacznik>\result.json
param(
    [double]$X = 30232.0,
    [double]$Y = 5191.0,
    [double]$Z = -15023.0
)
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$client = New-OfflineClient -Root $root
$worlds = Join-Path $root 'sandbox\native-regression\game\_work\Data\Worlds'
$gameDir = Join-Path $root 'sandbox\native-regression\game'
$srcPath = Join-Path $worlds 'S3_FRAME.ZEN'
$dstPath = Join-Path $worlds 'S3_PLACE.ZEN'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\place-test\$stamp"
$backupDir = Join-Path $outRoot 'backup'
New-Item -ItemType Directory -Force -Path $outRoot, $backupDir | Out-Null
if (-not (Test-Path -LiteralPath $srcPath)) { throw "Brak $srcPath" }
if (Test-Path -LiteralPath $dstPath) { throw "Plik $dstPath juz istnieje (zapis nie nadpisuje); usun go, jesli to wlasna kopia testowa." }

[void](Invoke-Offline $client 'asset_mount_game' @{ game_dir = $gameDir })
$s = (Invoke-Offline $client 'open_world' @{ path = $srcPath }).session
$t = (Invoke-Offline $client 'find_vobs' @{ session = $s; name_contains = 'ZB_FRAME_TABLE'; limit = 5 }).objects | Select-Object -First 1
$o = Invoke-Offline $client 'get_object' @{ session = $s; id = $t.id }
$rot = @($o.rotation)
$pos = @($X, ($Y), $Z)
$pm = Invoke-Offline $client 'model_preview' @{ session = $s; visual = 'NW_CITY_TABLE_PEASANT_01.3DS'; position = $pos; rotation = $rot }
$preview = [ordered]@{ ready = [bool]$pm.ready; colliding_vobs = $pm.placement.colliding_vobs; polygons = $pm.placement.overlapping_polygons; world_bbox_min = @($pm.world_bbox.min); world_bbox_max = @($pm.world_bbox.max) }
if (-not $pm.ready) { throw "Miejsce nie jest gotowe wg model_preview: $($preview | ConvertTo-Json -Compress)" }

Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
$add = Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_PLACE_TEST'; position = $pos; rotation = $rot; visual = 'NW_CITY_TABLE_PEASANT_01.3DS' }
Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
$save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $dstPath; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }

$res = [ordered]@{ source = $srcPath; output = $dstPath; position = $pos; preview = $preview; added = $add; save_differences = [int]$save.verification.differences }
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
