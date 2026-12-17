# Etap 3: podglad swiata dla agentow. Kamera, rzutowanie, wybor po pikselu, raycast, bounding box, widocznosc, zrzut.
# NEWWORLD (kopia testowa), cztery VOby z wizualizacja (istniejaca siatka z tego swiata) w znanych miejscach.
#
# Sprawdzenia (kazde w silniku; wartosci z odpowiedzi wtyczki):
#   camera_pose      : cam_look ustawia kamere w zadanym punkcie (cam_info zwraca ta sama pozycje)
#   project_in_view  : rzut srodka kazdego VOba na ekran daje punkt w viewporcie, glebokosc > 0
#   pick_roundtrip   : wybor po pikselu z rzutu trafia dokladnie ten VOB (zgodnosc rzutu i wyboru silnika)
#   raycast_hit      : promien z kamery do srodka VOba trafia ten VOB, punkt trafienia lezy w jego bounding boxie
#   bbox_contains    : bounding box (osiem naroznikow w swiecie) zawiera srodek VOba i ma niezerowy wymiar
#   grid_visible     : siatka wyboru po viewporcie widzi kazdy VOb, ktory rzut oznacza jako widoczny
#   shot_clean       : zrzut z suppress_menu zapisany w System\zenbridge-shots
#
# Uwaga: to sa testy zgodnosci wyboru, rzutu i bounding boxa z silnikiem, nie dowod poprawnosci pikseli obrazu.
#
# Wynik: build\stage3\<znacznik>\result.json, zrzut obok.
# Uzycie: scripts\native\Invoke-Stage3Experiment.ps1

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [double]$PosTolerance = 0.01,
    [int]$GridCols = 320,
    [int]$GridRows = 180,
    # zTRACERAY: VOB_BBOX=4, STAT_POLY=32, POLY_NORMAL=128 (zWorld.h)
    [int]$RayFlags = 164,
    # Kontrola: bez wlasnego VOba kamery (kamera gry). Sluzy do sprawdzenia, czy wlasny VOb blokuje rysowanie.
    [switch]$GameCamera,
    # Pozycja i cel kamery "x y z tx ty tz" zamiast punktu wzgledem kotwicy. Pusta = kotwica (poza
    # testowa w skale bryly, patrz docs/NATIVE_REGRESSION.md, kontrola renderowania).
    [string]$CameraPose = '',
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
. (Join-Path $PSScriptRoot 'NativeHarnessGuards.ps1')

$inv = [Globalization.CultureInfo]::InvariantCulture
function F([double]$v) { return $v.ToString('0.######', $inv) }

$gameRoot = Join-Path $root 'sandbox\native-regression\game'
$system = Join-Path $gameRoot 'System'
$exe = Join-Path $system 'Gothic2.exe'
$cmdFile = Join-Path $system 'zenbridge-command.txt'
$cmdTmp = Join-Path $system 'zenbridge-command.tmp'
$respFile = Join-Path $system 'zenbridge-response.json'
$logFile = Join-Path $system 'zenbridge-native.log'
$shotDir = Join-Path $system 'zenbridge-shots'
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$saveDir = Join-Path $root 'sandbox\save-test\stage3'
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
$engineWorld = 'S3_NEWWORLD.ZEN'
$sourcePath = Join-Path $root $Source

if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe. Najpierw uruchom New-NativeTestGame.ps1." }
if (-not (Test-Path -LiteralPath $sourcePath)) { throw "Brak zrodla $sourcePath" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak zbudowanej wtyczki $pluginBuilt" }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\stage3\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir, $backupDir | Out-Null

function Write-Check {
    param([System.Collections.ArrayList]$List, [string]$Name, [bool]$Ok, [string]$Detail)
    $List.Add([pscustomobject]@{ name = $Name; passed = $Ok; detail = $Detail }) | Out-Null
    Write-Host ("CHECK {0}: {1} ({2})" -f $Name, $(if ($Ok) { 'PASS' } else { 'FAIL' }), $Detail)
}

# ---------- faza offline: cztery VOby z wizualizacja ----------
function Invoke-OfflinePhase {
    param($Client)
    $o = Invoke-Offline $Client 'open_world' @{ path = $sourcePath }
    $s = $o.session
    $anchor = @((Invoke-Offline $Client 'list_waypoints' @{ session = $s; main_list_only = $true; limit = 1 }).items)[0]
    $P = @([double]$anchor.position[0], ([double]$anchor.position[1] + 300.0), [double]$anchor.position[2])

    # Wizualizacja: pierwsza siatka istniejacego VOba tego swiata (uzywana tylko jako dane testowe, nie zmieniana).
    $found = @((Invoke-Offline $Client 'find_vobs' @{ session = $s; limit = 200 }).objects)
    $visual = ($found | Where-Object { $_.visual } | Select-Object -First 1).visual
    if (-not $visual) { throw 'Brak wizualizacji w swiecie do testu' }

    Invoke-Offline $Client 'begin_edit' @{ session = $s } | Out-Null
    $defs = @(
        @{ name = 'ZB_S3_A'; off = @(-300, 0, 0) },
        @{ name = 'ZB_S3_B'; off = @(0, 0, 0) },
        @{ name = 'ZB_S3_C'; off = @(300, 0, 0) },
        @{ name = 'ZB_S3_D'; off = @(0, 0, 300) }
    )
    $expect = @{}
    foreach ($d in $defs) {
        $pos = @(($P[0] + $d.off[0]), ($P[1] + $d.off[1]), ($P[2] + $d.off[2]))
        Invoke-Offline $Client 'add_object' @{ session = $s; type = 'zCVob'; name = $d.name; position = $pos; visual = $visual } | Out-Null
        $expect[$d.name] = $pos
    }
    Invoke-Offline $Client 'commit_edit' @{ session = $s } | Out-Null
    $out = Join-Path $saveDir "NEWWORLD_S3_$stamp.ZEN"
    $save = Invoke-Offline $Client 'save_experimental' @{
        session = $s; output = $out; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe'
    }
    return [pscustomobject]@{ output = $out; visual = [string]$visual; anchor = $P; expect = $expect
                              mesh_preserved = [bool]$save.mesh_preserved; differences = [int]$save.verification.differences }
}

# ---------- faza silnika ----------
function Send-EngineCommand {
    param($GameProc, [string]$Cmd, [string]$RunDir, [int]$TimeoutSec = $CommandTimeoutSec)
    if (Test-Path -LiteralPath $respFile) { Remove-Item -LiteralPath $respFile -Force }
    [IO.File]::WriteAllText($cmdTmp, $Cmd, (New-Object Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $cmdTmp -Destination $cmdFile -Force
    $cmdName = ($Cmd -split ' ')[0]
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-Path -LiteralPath $respFile) {
            $text = [IO.File]::ReadAllText($respFile)
            if ($text.Length -gt 0) {
                try { $obj = $text | ConvertFrom-Json } catch { $obj = $null }
                if ($obj -and $obj.command -eq $cmdName) { return $obj }
            }
        }
        if ($GameProc.HasExited) { throw "Gra zakonczyla dzialanie podczas: $Cmd" }
        $modal = @(Get-GameModalDialogs -ProcessId $GameProc.Id)
        if ($modal.Count -gt 0) {
            $shot = Join-Path $RunDir 'modal_dialog.png'
            Save-ScreenPng -Path $shot
            throw "Okno modalne blokuje gre podczas '$Cmd'. Zrzut: $shot"
        }
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd' w ciagu $TimeoutSec s"
}

function Get-AabbFromCorners {
    param($Corners)
    $mn = @([double]::MaxValue, [double]::MaxValue, [double]::MaxValue)
    $mx = @([double]::MinValue, [double]::MinValue, [double]::MinValue)
    foreach ($c in $Corners) {
        for ($k = 0; $k -lt 3; $k++) {
            if ($c[$k] -lt $mn[$k]) { $mn[$k] = $c[$k] }
            if ($c[$k] -gt $mx[$k]) { $mx[$k] = $c[$k] }
        }
    }
    return [pscustomobject]@{ min = $mn; max = $mx }
}

function Invoke-EnginePhase {
    param($Offline, [string]$RunDir)
    Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
    Copy-Item -LiteralPath $Offline.output -Destination (Join-Path $gameRoot "_work\Data\Worlds\$engineWorld") -Force
    $checks = New-Object System.Collections.ArrayList
    $m = @{}
    $gameProc = $null
    try {
        if (Test-Path -LiteralPath $respFile) { Remove-Item -LiteralPath $respFile -Force }
        if (Test-Path -LiteralPath $logFile) { Remove-Item -LiteralPath $logFile -Force }
        $gameProc = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
        Write-Host "Gra uruchomiona, PID=$($gameProc.Id)"
        $ready = $false
        $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
        while (-not $ready -and (Get-Date) -lt $deadline) {
            try { $p = Send-EngineCommand $gameProc 'ping' $RunDir 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw }; Start-Sleep -Seconds 3 }
        }
        Write-Check $checks 'plugin_ping' $ready ''
        if (-not $ready) { throw 'wtyczka nie odpowiada' }
        $op = Send-EngineCommand $gameProc "open $engineWorld" $RunDir $CommandTimeoutSec
        Write-Check $checks 'open_world' ([bool]$op.ok) ([string]$op.loaded_world)
        if (-not $op.ok) { throw "open nieudany: $($op | ConvertTo-Json -Compress)" }
        Send-EngineCommand $gameProc 'suppress_menu on' $RunDir | Out-Null
        # Nakladki 2D (menu glowne, napisy HUD) sa widokami ekranu: usuwa je screen_clear, jak w Invoke-NativeRegression.
        $views = Send-EngineCommand $gameProc 'screen_views' $RunDir
        $clr = Send-EngineCommand $gameProc 'screen_clear' $RunDir
        $screenClean = [bool]($clr.ok -and [int]$clr.left -eq 0)
        Write-Check $checks 'screen_overlays_cleared' $screenClean ("children_before=$($views.children) removed=$($clr.removed) left=$($clr.left)")
        # Zamrozenie swiata na czas pomiarow (jak w regresji), zeby kolejne polecenia widzialy ta sama scene.
        $fz = Send-EngineCommand $gameProc 'freeze_world on' $RunDir
        Write-Check $checks 'freeze_world_on' ([bool]($fz.ok -and $fz.on)) ''
        # Wlasny VOb kamery: gra nie nadpisuje jego pozycji miedzy poleceniami (wzor AST-World-Editor).
        if (-not $GameCamera) {
            $own = Send-EngineCommand $gameProc 'cam_own' $RunDir
            Write-Check $checks 'camera_owned_vob' ([bool]($own.ok -and $own.active_is_game)) ("pos=[{0}] active_is_game={1}" -f ($own.pos -join ','), $own.active_is_game)
        }

        # Kamera: 900 jednostek przed srodkiem grupy, lekko z gory.
        $P = $Offline.anchor
        $C = @($P[0], ($P[1] + 250.0), ($P[2] - 900.0))
        $T = @($P[0], $P[1], $P[2])
        if ($CameraPose) {
            $cp = @($CameraPose -split '\s+' | Where-Object { $_ } | ForEach-Object { [double]::Parse($_, $inv) })
            if ($cp.Count -ne 6) { throw "CameraPose: oczekiwano 6 liczb" }
            $C = @($cp[0], $cp[1], $cp[2])
            $T = @($cp[3], $cp[4], $cp[5])
        }
        $lookArgs = (($C + $T) | ForEach-Object { F $_ }) -join ' '
        $look = Send-EngineCommand $gameProc ("cam_look " + $lookArgs) $RunDir
        # Macierze kamery przelicza silnik przy renderze; bez tego rzut i wybor dzialaja na starym widoku.
        Send-EngineCommand $gameProc 'render' $RunDir | Out-Null
        $camInfo = Send-EngineCommand $gameProc 'cam_info' $RunDir
        $dpos = [math]::Max([math]::Abs($camInfo.pos[0] - $C[0]), [math]::Max([math]::Abs($camInfo.pos[1] - $C[1]), [math]::Abs($camInfo.pos[2] - $C[2])))
        Write-Check $checks 'camera_pose' ([bool]($look.ok -and $dpos -le $PosTolerance)) ("cam_info pos=[{0}] set=[{1}] max_diff={2}" -f ($camInfo.pos -join ','), (($C | ForEach-Object { F $_ }) -join ','), [math]::Round($dpos, 5))
        $m.cam = $camInfo
        # Obiekty testowe przenoszone przed kamere (400 w kierunku patrzenia, +100 w gore: ponad ciemna bryla
        # geometrii wizualnej bez kolizji, ktora zaslaniala obiekty), w zasiegu rysowania
        # (regresja natywna widzi obiekt w 400; w 1300-1500 VOby nie byly rysowane).
        # Dotychczasowe pozycje z offline sa za geometria przy porcie (obiekty niewidoczne na zrzucie).
        $fwd = @([double]$camInfo.at[0], [double]$camInfo.at[1], [double]$camInfo.at[2])
        $base = @(($C[0] + 400 * $fwd[0]), ($C[1] + 400 * $fwd[1] + 100), ($C[2] + 400 * $fwd[2]))
        $layout = @{ 'ZB_S3_A' = @(-120, 0, 0); 'ZB_S3_B' = @(0, 0, 0); 'ZB_S3_C' = @(120, 0, 0); 'ZB_S3_D' = @(0, 60, 0) }
        # Nowe VOby z ta sama wizualizacja, dodane w biezacym sektorze kamery (VOby z pliku, przesuniete, nie byly rysowane:
        # zostaja zarejestrowane w sektorze harbour). Nazwy silnikowe ZB_S3_V_* (sufiks jak w ZB_S3_*).
        $en = [ordered]@{}
        foreach ($k in @($Offline.expect.Keys)) { $en[$k] = 'ZB_S3_V_' + $k.Substring(6) }
        $m.en = $en
        foreach ($name in @($Offline.expect.Keys)) {
            $o = $layout[$name]
            $np = @(($base[0] + $o[0]), ($base[1] + $o[1]), ($base[2] + $o[2]))
            $null = Send-EngineCommand $gameProc ("vob_add_named " + (F $np[0]) + " " + (F $np[1]) + " " + (F $np[2]) + " " + $name + " " + $en[$name]) $RunDir
            $Offline.expect[$name] = $np
        }
        # Kalibracja rzutu: punkt dokladnie na osi patrzenia kamery (C + 400*at) musi wypasc w srodku viewportu.
        $calPos = @(($C[0] + 400 * $fwd[0]), ($C[1] + 400 * $fwd[1]), ($C[2] + 400 * $fwd[2]))
        $m.calibration = Send-EngineCommand $gameProc ("project " + (F $calPos[0]) + " " + (F $calPos[1]) + " " + (F $calPos[2])) $RunDir
        # Diagnostyka: pozycje tuz po vob_place, przed renderem i po renderze.
        $m.place_diag = [ordered]@{}
        # Pozycja zapisana przez silnik (odczyt vob_info) jest prawdziwa; zadana zachowana do porownania.
        foreach ($name in @($Offline.expect.Keys)) {
            $ri = Send-EngineCommand $gameProc ("vob_info " + $en[$name]) $RunDir
            $m.place_diag[$name + '_requested'] = @($Offline.expect[$name] | ForEach-Object { [math]::Round($_, 3) })
            $m.place_diag[$name + '_actual'] = $ri.pos
            $Offline.expect[$name] = @([double]$ri.pos[0], [double]$ri.pos[1], [double]$ri.pos[2])
        }
        Send-EngineCommand $gameProc 'render' $RunDir | Out-Null
        foreach ($name in @($Offline.expect.Keys)) { $m.place_diag[$name + '_after_render'] = (Send-EngineCommand $gameProc ("vob_info " + $en[$name]) $RunDir).pos }

        foreach ($name in $Offline.expect.Keys) {
            $pos = $Offline.expect[$name]
            $info = @{}
            $info.vob = Send-EngineCommand $gameProc ("vob_info " + $en[$name]) $RunDir
            $info.bbox = Send-EngineCommand $gameProc ("vob_bbox " + $en[$name]) $RunDir
            $info.project = Send-EngineCommand $gameProc ("project " + (($pos | ForEach-Object { F $_ }) -join ' ')) $RunDir
            $sx = [int][math]::Round($info.project.screen[0])
            $sy = [int][math]::Round($info.project.screen[1])
            $info.pick = Send-EngineCommand $gameProc ("pick $sx $sy 100000") $RunDir
            # Wektor kierunku dlugosci 1.5 * odleglosc: promien siega poza cel (zasieg = dlugosc wektora).
            $dir = @((1.5 * ($pos[0] - $C[0])), (1.5 * ($pos[1] - $C[1])), (1.5 * ($pos[2] - $C[2])))
            $rayArgs = ((($C | ForEach-Object { F $_ }) -join ' ') + ' ' + (($dir | ForEach-Object { F $_ }) -join ' ') + ' ' + $RayFlags)
            $info.ray = Send-EngineCommand $gameProc ("raycast " + $rayArgs) $RunDir
            # Ekranowy prostokat bounding boxa: rzut osmiu naroznikow (tylko przed kamera, depth > 0).
            $sx = @(); $sy = @()
            foreach ($corner in $info.bbox.corners_world) {
                $pc = Send-EngineCommand $gameProc ("project " + (F $corner[0]) + " " + (F $corner[1]) + " " + (F $corner[2])) $RunDir
                if ($pc.depth -gt 0) { $sx += [double]$pc.screen[0]; $sy += [double]$pc.screen[1] }
            }
            if ($sx.Count -gt 0) {
                $info.screen_bbox = [pscustomobject]@{ x0 = [math]::Round(($sx | Measure-Object -Minimum).Minimum, 2); y0 = [math]::Round(($sy | Measure-Object -Minimum).Minimum, 2)
                                                        x1 = [math]::Round(($sx | Measure-Object -Maximum).Maximum, 2); y1 = [math]::Round(($sy | Measure-Object -Maximum).Maximum, 2)
                                                        corners_in_front = $sx.Count }
            } else {
                $info.screen_bbox = $null
            }
            $m[$name] = $info
        }
        $m.grid = Send-EngineCommand $gameProc ("pick_grid $GridCols $GridRows 100000") $RunDir -TimeoutSec ([math]::Max($CommandTimeoutSec, 240))
        # Diagnostyka: piksele na ciemnej bryle na srodku kadru (zasloniecie VObow testowych).
        $m.probe = @()
        foreach ($pxy in @(@(800,600), @(640,700), @(1000,500))) { $m.probe += Send-EngineCommand $gameProc ("pick " + $pxy[0] + " " + $pxy[1] + " 100000") $RunDir }
        $shotName = "s3_$stamp.tga"
        $m.shot = Send-EngineCommand $gameProc ("shot $shotName") $RunDir $CommandTimeoutSec
        # Zrzut bez obiektow testowych: obiekty przesuniete o 100000 w dol (poza scene), potem przywrocone.
        # Roznica obrazow wskazuje, gdzie obiekty naprawde sa na zrzucie (stage3_image_diff.py).
        foreach ($name in $Offline.expect.Keys) {
            $p0 = $Offline.expect[$name]
            $null = Send-EngineCommand $gameProc ("vob_place " + $en[$name] + " " + (F $p0[0]) + " " + (F ($p0[1] - 100000)) + " " + (F $p0[2])) $RunDir
        }
        $offName = "s3off_$stamp.tga"
        $m.shot_off = Send-EngineCommand $gameProc ("shot $offName") $RunDir $CommandTimeoutSec
        if ($m.shot_off -and $m.shot_off.ok) {
            $srcOff = Join-Path $shotDir $offName
            if (Test-Path -LiteralPath $srcOff) { Copy-Item -LiteralPath $srcOff -Destination (Join-Path $RunDir $offName) -Force }
        }
        # Poziom szumu: drugi zrzut bez zmian miedzy poleceniami (roznica off/off2 = zmiany czasowe sceny).
        $off2Name = "s3off2_$stamp.tga"
        $m.shot_off2 = Send-EngineCommand $gameProc ("shot $off2Name") $RunDir $CommandTimeoutSec
        if ($m.shot_off2 -and $m.shot_off2.ok) {
            $srcOff2 = Join-Path $shotDir $off2Name
            if (Test-Path -LiteralPath $srcOff2) { Copy-Item -LiteralPath $srcOff2 -Destination (Join-Path $RunDir $off2Name) -Force }
        }
        # Przywrocenie obiektow dopiero po drugim zrzucie OFF (inaczej OFF2 bylby zrzutem ON).
        foreach ($name in $Offline.expect.Keys) {
            $p0 = $Offline.expect[$name]
            $null = Send-EngineCommand $gameProc ("vob_place " + $en[$name] + " " + (F $p0[0]) + " " + (F $p0[1]) + " " + (F $p0[2])) $RunDir
        }
    }
    finally {
        if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $RunDir 'native.log') -Force }
    }
    if ($m.shot -and $m.shot.ok) {
        $src = Join-Path $shotDir $shotName
        if (Test-Path -LiteralPath $src) { Copy-Item -LiteralPath $src -Destination (Join-Path $RunDir $shotName) -Force }
    }
    return [pscustomobject]@{ checks = $checks; measured = $m }
}

# ---------- glowna czesc ----------
$client = New-OfflineClient -Root $root
try { $off = Invoke-OfflinePhase -Client $client } finally { $client.Close() }

$offChecks = New-Object System.Collections.ArrayList
Write-Check $offChecks 'save_verification_clean' ([int]$off.differences -eq 0) ("differences=$($off.differences) visual=$($off.visual)")
$vjson = & (Join-Path $root 'build\tools\python\python.exe') (Join-Path $root 'scripts\validate\binsafe_validate.py') $off.output --json | Out-String
Write-Check $offChecks 'binsafe_validator' ([bool](($vjson | ConvertFrom-Json).ok)) ''

$eng = Invoke-EnginePhase -Offline $off -RunDir $outRoot
$checks = New-Object System.Collections.ArrayList
foreach ($c in @($eng.checks)) { [void]$checks.Add($c) }
$screenCleanFlag = [bool](@($checks | Where-Object { $_.name -eq 'screen_overlays_cleared' -and $_.passed }).Count -gt 0)
$mm = $eng.measured
$C = $mm.cam
$camPos = @([double]$C.pos[0], [double]$C.pos[1], [double]$C.pos[2])
$boxes = @{}
foreach ($name in $off.expect.Keys) {
    $info = $mm[$name]
    $pos = [double[]]$off.expect[$name]
    $vis = $info.vob
    Write-Check $checks ("found_" + $name) ([bool]$vis.found) ''
    $bb = $info.bbox
    $aabb = Get-AabbFromCorners $bb.corners_world
    $boxes[$name] = $aabb
    $size = @(($aabb.max[0] - $aabb.min[0]), ($aabb.max[1] - $aabb.min[1]), ($aabb.max[2] - $aabb.min[2]))
    $inside = ($pos[0] -ge $aabb.min[0] -and $pos[0] -le $aabb.max[0] -and $pos[1] -ge $aabb.min[1] -and $pos[1] -le $aabb.max[1] -and $pos[2] -ge $aabb.min[2] -and $pos[2] -le $aabb.max[2])
    Write-Check $checks ("bbox_contains_" + $name) ([bool]($inside -and ($size | Where-Object { $_ -gt 1 }).Count -eq 3)) ("size=[{0}]" -f (($size | ForEach-Object { [math]::Round($_, 1) }) -join ','))

    $pr = $info.project
    Write-Check $checks ("project_in_view_" + $name) ([bool]($pr.in_view -and $pr.depth -gt 0)) ("screen=[{0}] depth={1}" -f (($pr.screen | ForEach-Object { [math]::Round($_, 1) }) -join ','), [math]::Round($pr.depth, 1))

    $pk = $info.pick
    Write-Check $checks ("pick_roundtrip_" + $name) ([bool]($pk.hit -and $pk.vob -eq $mm.en[$name])) ("pick vob='$($pk.vob)' pixel=[{0}]" -f ($pk.pixel -join ','))

    $ry = $info.ray
    $hp = [double[]]$ry.point
    $inBox = ($hp[0] -ge $aabb.min[0] - 1 -and $hp[0] -le $aabb.max[0] + 1 -and $hp[1] -ge $aabb.min[1] - 1 -and $hp[1] -le $aabb.max[1] + 1 -and $hp[2] -ge $aabb.min[2] - 1 -and $hp[2] -le $aabb.max[2] + 1)
    Write-Check $checks ("raycast_hit_" + $name) ([bool]($ry.hit -and $ry.vob -eq $mm.en[$name] -and $inBox)) ("vob='$($ry.vob)' point=[{0}] distance={1}" -f (($hp | ForEach-Object { [math]::Round($_, 2) }) -join ','), [math]::Round($ry.distance, 2))
}

$vpc = $mm.cam.vp
$cal = $mm.calibration
$calOk = [bool]([math]::Abs($cal.screen[0] - ($vpc.xmin + $vpc.xdim / 2.0)) -le 0.005 * $vpc.xdim -and [math]::Abs($cal.screen[1] - ($vpc.ymin + $vpc.ydim / 2.0)) -le 0.005 * $vpc.ydim)
Write-Check $checks 'project_centre_calibration' $calOk ("on_axis_point screen=[{0}] viewport_centre=[{1},{2}]" -f (($cal.screen | ForEach-Object { [math]::Round($_, 2) }) -join ','), ($vpc.xdim / 2), ($vpc.ydim / 2))
foreach ($name in $off.expect.Keys) {
    $sbx = $mm[$name].screen_bbox
    $pc = $mm[$name].project.screen
    $okBox = [bool]($sbx -and $pc[0] -ge $sbx.x0 -and $pc[0] -le $sbx.x1 -and $pc[1] -ge $sbx.y0 -and $pc[1] -le $sbx.y1)
    Write-Check $checks ("screen_bbox_contains_centre_" + $name) $okBox ("bbox=[{0},{1},{2},{3}] centre=[{4},{5}] corners_in_front={6}" -f $sbx.x0, $sbx.y0, $sbx.x1, $sbx.y1, $pc[0], $pc[1], $sbx.corners_in_front)
}
$grid = $mm.grid
$gridNames = @($grid.vobs | ForEach-Object { $_.vob })
foreach ($name in $off.expect.Keys) {
    $vis = [bool]$mm[$name].project.in_view
    if ($vis) {
        Write-Check $checks ("grid_visible_" + $name) ([bool]($gridNames -contains $mm.en[$name])) ("grid hits=$(@($grid.vobs | Where-Object { $_.vob -eq $name } | ForEach-Object { $_.hits }) -join ',')")
    }
}
# Mapowanie: rzut silnika (wspolrzedne viewportu) kontra srodek roznicy ON-OFF na zrzucie.
$predObj = [ordered]@{}
foreach ($name in $off.expect.Keys) { $predObj[$name] = @([double]$mm[$name].project.screen[0], [double]$mm[$name].project.screen[1]) }
$predPath = Join-Path $outRoot 'image_pred.json'
[ordered]@{ xdim = [int]$mm.cam.vp.xdim; ydim = [int]$mm.cam.vp.ydim; objects = $predObj } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $predPath -Encoding UTF8
$onTga = Join-Path $outRoot ("s3_$stamp.tga")
$offTga = Join-Path $outRoot ("s3off_$stamp.tga")
$mapOut = Join-Path $outRoot 'image_map.json'
$off2Tga = Join-Path $outRoot ("s3off2_$stamp.tga")
$pyExe = Join-Path $root 'build\tools\python\python.exe'
$pyLog = & $pyExe (Join-Path $PSScriptRoot 'stage3_image_diff.py') --on $onTga --off $offTga --pred $predPath --out $mapOut --noise $off2Tga
Write-Host ("mapowanie: " + ($pyLog -join ' '))
$map = Get-Content -LiteralPath $mapOut -Raw | ConvertFrom-Json
$bestH = $map.hypotheses.($map.best)
Write-Check $checks 'image_projection_mapping' ([bool]($bestH.found -eq 4 -and $bestH.max_centroid_error_px -le 8)) ("best=$($map.best) found=$($bestH.found) max_err_px=$($bestH.max_centroid_error_px) image=$($map.image -join 'x') viewport=$($map.viewport -join 'x') diff_px=$($map.diff_pixels)")

$shotLocal = Join-Path $outRoot ("s3_$stamp.tga")
Write-Check $checks 'shot_clean' ([bool]($mm.shot.ok -and (Test-Path -LiteralPath $shotLocal) -and $screenCleanFlag)) ("file=$($mm.shot.file) overlays_cleared=$screenCleanFlag")

$all = @($offChecks) + @($checks)
$failed = @($all | Where-Object { -not $_.passed })
$result = [pscustomobject]@{ run = $stamp; save = $off.output; visual = $off.visual; passed = ($failed.Count -eq 0)
                             checks = $all; measured = $mm; grid_samples = $grid.samples }
$result | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host ("Wynik: {0}; checks={1}; {2}" -f $(if ($result.passed) { 'WSZYSTKIE PASS' } else { 'BLAD' }), $all.Count, (Join-Path $outRoot 'result.json'))
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
