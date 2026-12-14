# Sekcja 3 (etap 1): urzadzanie miejsca w kopii testowej - swiatlo, dzwiek i punkt startowy obok stolu.
# Wejscie: S3_PLACE.ZEN (kopia testowa ze stolem). Wyjscie: S3_FURN_TEST.ZEN w _work (nowy plik; nie nadpisuje).
# Oryginalne swiaty nie sa dotykane. Po zapisie swiat jest otwierany ponownie offline i sprawdzane sa dodane VOby.
# Wynik: build\furnish-test\<znacznik>\result.json
param(
    [double]$Offset = 60.0
)
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$client = New-OfflineClient -Root $root
$worlds = Join-Path $root 'sandbox\native-regression\game\_work\Data\Worlds'
$gameDir = Join-Path $root 'sandbox\native-regression\game'
$srcPath = Join-Path $worlds 'S3_PLACE.ZEN'
$dstPath = Join-Path $worlds 'S3_FURN_TEST.ZEN'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\furnish-test\$stamp"
$backupDir = Join-Path $outRoot 'backup'
New-Item -ItemType Directory -Force -Path $outRoot, $backupDir | Out-Null
if (-not (Test-Path -LiteralPath $srcPath)) { throw "Brak $srcPath (najpierw Prepare-PlaceTest.ps1)" }
if (Test-Path -LiteralPath $dstPath) { throw "Plik $dstPath juz istnieje (zapis nie nadpisuje); usun go, jesli to wlasna kopia testowa." }

[void](Invoke-Offline $client 'asset_mount_game' @{ game_dir = $gameDir })
$s = (Invoke-Offline $client 'open_world' @{ path = $srcPath }).session
$t = (Invoke-Offline $client 'find_vobs' @{ session = $s; name_contains = 'ZB_PLACE_TEST'; limit = 5 }).objects | Select-Object -First 1
if (-not $t) { throw 'Brak ZB_PLACE_TEST w kopii' }
$tp = @($t.position | ForEach-Object { [double]$_ })
$ident = @(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)

$plan = @(
    @{ type = 'zCVobLight'; name = 'ZB_FURN_LIGHT'; position = @($tp[0], ($tp[1] + 120.0), $tp[2]) },
    @{ type = 'zCVobSound'; name = 'ZB_FURN_SOUND'; position = @(($tp[0] + $Offset), ($tp[1] + 30.0), $tp[2]) },
    @{ type = 'zCVobStartpoint'; name = 'ZB_FURN_WP'; position = @(($tp[0] - $Offset), ($tp[1] + 5.0), ($tp[2] + $Offset)) },
    @{ type = 'zCTrigger'; name = 'ZB_FURN_TRIG'; position = @(($tp[0] - $Offset), ($tp[1] + 5.0), ($tp[2] - $Offset)) },
    @{ type = 'zCMover'; name = 'ZB_FURN_MOVER'; position = @(($tp[0] + $Offset), ($tp[1] + 5.0), ($tp[2] - $Offset)) }
)
Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
$added = @()
foreach ($p in $plan) {
    $r = Invoke-Offline $client 'add_object' @{ session = $s; type = $p.type; name = $p.name; position = $p.position; rotation = $ident }
    $added += [ordered]@{ type = $p.type; name = $p.name; id = [string]$r.id }
}
# Powiazanie wyzwalacza z moverem: wlasciwosc target (nazwa celu) ustawiana na nazwe movera.
$trigA = $added | Where-Object { $_.name -eq 'ZB_FURN_TRIG' } | Select-Object -First 1
Invoke-Offline $client 'set_property' @{ session = $s; id = $trigA.id; field = 'target'; value = 'ZB_FURN_MOVER' } | Out-Null
Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
$save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $dstPath; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }

# Ponowne otwarcie zapisanego swiata i sprawdzenie typow i pozycji dodanych VObow.
$s2 = (Invoke-Offline $client 'open_world' @{ path = $dstPath }).session
# Weryfikacja po identyfikatorze zwroconym przez add_object (nie po nazwie: w swiecie sa juz stare obiekty o tych samych nazwach).
$check = @()
foreach ($a in $added) {
    $row = [ordered]@{ name = $a.name; id = $a.id; expected_type = $a.type; found = $false }
    try {
        $g = Invoke-Offline $client 'get_object' @{ session = $s2; id = $a.id }
        $row.found = $true
        $row.type = [string]$g.type
        $row.position = @($g.position | ForEach-Object { [math]::Round([double]$_, 2) })
        $row.type_match = ([string]$g.type -eq $a.type)
        if ($a.name -eq 'ZB_FURN_TRIG') { $row.target = [string]$g.properties.target; $row.target_match = ($row.target -eq 'ZB_FURN_MOVER') }
    } catch { $row.error = $_.Exception.Message }
    $check += $row
}
$allOk = (@($check | Where-Object { $_.found -and $_.type_match }).Count -eq $plan.Count) -and (@($check | Where-Object { $_.name -eq 'ZB_FURN_TRIG' -and $_.target_match }).Count -eq 1)

$res = [ordered]@{ source = $srcPath; output = $dstPath; anchor_table_position = $tp; added = $added; save_differences = [int]$save.verification.differences; reopen_check = $check; all_match = $allOk }
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
