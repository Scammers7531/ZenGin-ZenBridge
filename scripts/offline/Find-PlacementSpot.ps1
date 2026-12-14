# Sekcja 3 (etap 2): wybor miejsca na obiekt na podstawie danych przestrzennych (bez recznie zadanych pozycji).
# Siatka pozycji wokol kotwicy; dla kazdej: grunt pod podstawa (model_preview, 9 probek) i sprawdzenie gotowosci
# (model_preview: ready = brak kolizji z VObami, brak nakladania wielokatow, brak brakujacych tekstur).
# Wybor: sposrod gotowych miejsc najblizszy punktowi docelowemu (Target = kotwica + Offset).
# Wynik: build\placement\<znacznik>\result.json (lista gotowych miejsc i wybor). Nie zapisuje swiata.
[CmdletBinding()]
param(
    [string]$World = 'S3_FRAME.ZEN',
    [string]$Anchor = 'ZB_FRAME_TABLE',
    [string]$Visual = 'NW_CITY_TABLE_PEASANT_01.3DS',
    [double]$Radius = 600,
    [double]$Step = 200,
    [double]$OffsetX = 0,
    [double]$OffsetZ = 0,
    [double]$Lift = 45.0
)
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\placement\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
$gameDir = Join-Path $root 'sandbox\native-regression\game'
$path = Join-Path $gameDir "_work\Data\Worlds\$World"
if (-not (Test-Path -LiteralPath $path)) { throw "Brak $path (uruchom Prepare-FrameWorld.ps1)" }

$client = New-OfflineClient -Root $root
$res = [ordered]@{ world = $World; anchor = $Anchor; visual = $Visual; candidates = 0; ready = @(); chosen = $null; error = $null }
try {
    [void](Invoke-Offline $client 'asset_mount_game' @{ game_dir = $gameDir })
    $s = (Invoke-Offline $client 'open_world' @{ path = $path }).session
    $t = (Invoke-Offline $client 'find_vobs' @{ session = $s; name_contains = $Anchor; limit = 5 }).objects | Where-Object { $_.name -eq $Anchor } | Select-Object -First 1
    if (-not $t) { throw "Brak kotwicy $Anchor" }
    $o = Invoke-Offline $client 'get_object' @{ session = $s; id = [string]$t.id }
    $rot = @($o.rotation)
    $cx = [double]$t.position[0]; $cz = [double]$t.position[2]
    $tx = $cx + $OffsetX; $tz = $cz + $OffsetZ

    $ready = @()
    $n = 0
    for ($dx = -$Radius; $dx -le $Radius + 0.1; $dx += $Step) {
        for ($dz = -$Radius; $dz -le $Radius + 0.1; $dz += $Step) {
            $n++
            $x = $cx + $dx; $z = $cz + $dz
            # Najwyzszy grunt pod podstawa: 9 probek (zapas na obrot).
            $gmax = $null
            foreach ($sx in @(-110, 0, 110)) { foreach ($sz in @(-65, 0, 65)) {
                $pr = Invoke-Offline $client 'model_preview' @{ session = $s; visual = $Visual; position = @(($x + $sx), 5300.0, ($z + $sz)); rotation = $rot }
                if (-not $pr.placement.ground.hit) { continue }
                $gy = 5300.0 - [double]$pr.placement.ground.distance
                if ($null -eq $gmax -or $gy -gt $gmax) { $gmax = $gy }
            } }
            if ($null -eq $gmax) { continue }
            $pm = Invoke-Offline $client 'model_preview' @{ session = $s; visual = $Visual; position = @($x, ($gmax + $Lift), $z); rotation = $rot }
            if ($pm.ready) {
                $d = [math]::Sqrt(($x - $tx) * ($x - $tx) + ($z - $tz) * ($z - $tz))
                $ready += [pscustomobject]@{ x = [math]::Round($x, 1); y = [math]::Round($gmax + $Lift, 1); z = [math]::Round($z, 1); dist_to_target = [math]::Round($d, 1) }
            }
        }
    }
    $res.candidates = $n
    $res.ready = @($ready | Sort-Object dist_to_target)
    if ($ready.Count -gt 0) { $res.chosen = ($ready | Sort-Object dist_to_target | Select-Object -First 1) }
}
catch { $res.error = $_.Exception.Message }
finally {
    if ($client.Process -and -not $client.Process.HasExited) { try { $client.Process.Kill() } catch { } }
    $res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
}
Write-Host "Wynik: $(Join-Path $outRoot 'result.json')"
