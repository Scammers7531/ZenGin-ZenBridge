# Automatyczne kadrowanie obiektu (cam_pose + potwierdzenie pikselowe).
# 1) kandydaci: azymut (8 kierunkow), elewacja (2), odleglosc (2 x promien bounding boxa);
# 2) odrzucenie ujec zablokowanych przez geometrie (promien kolizji od obiektu do kamery);
# 3) dla najlepszych: zrzut z obiektem i z ukrytym obiektem (vob_show), pokrycie pikseli (Measure-FrameCoverage.py);
# 4) wybor ujecia z najwiekszym pokryciem w srodkowej czesci kadru; brak takiego = jednoznaczny blad.
# Wynik: build\auto-frame\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$World = 'S3_FURN.ZEN',
    [string]$Target = 'ZB_FURN_CHEST',
    [string]$SpawnInstance = '',
    [string]$SpawnWaypoint = 'TOT',
    [int]$TopK = 12,
    [switch]$TeleportHero,
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\native\NativeHarnessGuards.ps1')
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
$py = Join-Path $root 'build\tools\python\python.exe'
$conv = Join-Path $PSScriptRoot 'Convert-TgaToPng.py'
$measure = Join-Path $PSScriptRoot 'Measure-FrameCoverage.py'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\auto-frame\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }

function Send-Engine {
    param($GameProc, [string]$Cmd, [int]$TimeoutSec = $CommandTimeoutSec)
    if (Test-Path -LiteralPath $respFile) { Remove-Item -LiteralPath $respFile -Force }
    [IO.File]::WriteAllText($cmdTmp, $Cmd, (New-Object Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $cmdTmp -Destination $cmdFile -Force
    $cmdName = ($Cmd -split ' ')[0]
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-Path -LiteralPath $respFile) {
            try { $text = [IO.File]::ReadAllText($respFile) } catch { Start-Sleep -Milliseconds 200; continue }
            if ($text.Length -gt 0) { try { $obj = $text | ConvertFrom-Json } catch { $obj = $null }; if ($obj -and $obj.command -eq $cmdName) { return $obj } }
        }
        if ($GameProc.HasExited) { throw "Gra zakonczyla dzialanie podczas: $Cmd" }
        [void](Close-GameModalDialogs -ProcessId $GameProc.Id -Context $Cmd)
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd'"
}

function Get-ObjectRoi {
    # Prostokat ekranu (1600x900) z rzutu narozników bounding boxa VOba; $null gdy zaden naroznik nie jest w kadrze.
    param($GameProc, [string]$Name)
    $bb = Send-Engine $GameProc ("vob_bbox $Name")
    if (-not $bb.found) { return $null }
    $xs = @(); $ys = @()
    foreach ($c in @($bb.corners_world)) {
        $pr = Send-Engine $GameProc ('project ' + ((@($c[0], $c[1], $c[2]) | ForEach-Object { F ([double]$_) }) -join ' '))
        if ($pr.screen -and $pr.in_view) { $xs += [double]$pr.screen[0]; $ys += [double]$pr.screen[1] }
    }
    if ($xs.Count -eq 0) { return $null }
    $x0 = [math]::Max(0, [math]::Floor(($xs | Measure-Object -Minimum).Minimum)); $x1 = [math]::Min(1599, [math]::Ceiling(($xs | Measure-Object -Maximum).Maximum))
    $y0 = [math]::Max(0, [math]::Floor(($ys | Measure-Object -Minimum).Minimum)); $y1 = [math]::Min(899, [math]::Ceiling(($ys | Measure-Object -Maximum).Maximum))
    if ($x1 -le $x0 -or $y1 -le $y0) { return $null }
    return @([int]$x0, [int]$y0, [int]$x1, [int]$y1)
}

function Get-OcclusionFraction {
    # Probki: 8 naroznikow bounding boxa + srodek + srodki 6 scian. Dla kazdej project z kamery:
    # zasloniety = w kadrze, ale trafia w inny VOb lub geometrie (occluder niepusty). Zwraca udzial zaslonietych
    # sposrod probek w kadrze i liczbe probek w kadrze (rzut punktow za kamera nie liczy sie).
    param($GameProc, [string]$Name)
    $bb = Send-Engine $GameProc ("vob_bbox $Name")
    if (-not $bb.found) { return [pscustomobject]@{ fraction = 1.0; inview = 0; occluded = 0 } }
    $pts = @()
    $cs = @($bb.corners_world)
    foreach ($c in $cs) { $pts += ,@([double]$c[0], [double]$c[1], [double]$c[2]) }
    $mn = @(0,0,0); $mx = @(0,0,0)
    for ($k = 0; $k -lt 3; $k++) { $vals = @($cs | ForEach-Object { [double]$_[$k] }); $mn[$k] = ($vals | Measure-Object -Minimum).Minimum; $mx[$k] = ($vals | Measure-Object -Maximum).Maximum }
    $pts += ,@((($mn[0] + $mx[0]) / 2), (($mn[1] + $mx[1]) / 2), (($mn[2] + $mx[2]) / 2))
    for ($k = 0; $k -lt 3; $k++) {
        foreach ($v in @($mn[$k], $mx[$k])) {
            $q = @((($mn[0] + $mx[0]) / 2), (($mn[1] + $mx[1]) / 2), (($mn[2] + $mx[2]) / 2)); $q[$k] = $v; $pts += ,$q
        }
    }
    $inview = 0; $occluded = 0
    foreach ($pt in $pts) {
        $pr = Send-Engine $GameProc ("project " + ((@($pt[0], $pt[1], $pt[2]) | ForEach-Object { F $_ }) -join ' ') + " $Name")
        if ($pr.in_view -and $pr.screen) {
            $inview++
            if (-not [string]::IsNullOrEmpty([string]$pr.occluder)) { $occluded++ }
        }
    }
    $frac = if ($inview -gt 0) { [math]::Round($occluded / [double]$inview, 3) } else { 1.0 }
    return [pscustomobject]@{ fraction = $frac; inview = $inview; occluded = $occluded }
}

function Shot-Measure {
    # Render + zrzut do pliku w katalogu wyniku; zwraca sciezke PNG.
    param($GameProc, [string]$Tag)
    [void](Send-Engine $GameProc 'render')
    $name = "af_$Tag.tga"
    [void](Send-Engine $GameProc "shot $name")
    $src = Join-Path $shotDir $name
    $dst = Join-Path $outRoot $name
    if (-not (Test-Path -LiteralPath $src)) { throw "Brak zrzutu $src" }
    Copy-Item -LiteralPath $src -Destination $dst -Force
    return $dst
}

Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
$res = [ordered]@{ world = $World; target = $Target; spawn = $SpawnInstance; candidates = @(); chosen = $null; error = $null }
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    [void](Send-Engine $gp "open $World" 180)
    Send-Engine $gp 'suppress_menu on' | Out-Null
    [void](Send-Engine $gp 'screen_clear')
    Send-Engine $gp 'freeze_world on' | Out-Null
    [void](Send-Engine $gp 'cam_own')

    if ($SpawnInstance) {
        $wi = Send-Engine $gp ('waypoint_info ' + $SpawnWaypoint)
        $wp = @($wi.pos | ForEach-Object { [double]$_ })
        [void](Send-Engine $gp ('hero_teleport ' + ((@($wp[0], ($wp[1] + 110), $wp[2]) | ForEach-Object { F $_ }) -join ' ')))
        Start-Sleep -Milliseconds 2500
        [void](Send-Engine $gp ('npc_spawn ' + $SpawnInstance + ' ' + $SpawnWaypoint))
        $t0 = Get-Date
        do { Start-Sleep -Milliseconds 1000; $vs = Send-Engine $gp ('vob_info ' + $SpawnInstance) } while (-not $vs.found -and ((Get-Date) - $t0).TotalSeconds -lt 30)
        if (-not $vs.found) { throw "NPC $SpawnInstance nie pojawil sie" }
        $Target = $SpawnInstance
    }

    if (-not $SpawnInstance -and $TeleportHero) {
        # Silnik renderuje obszar wokol gracza: bez gracza przy obiekcie kadr moze byc pusty (zob. CHANGELOG A4).
        $pt = Send-Engine $gp ('vob_info ' + $Target)
        $pp = @($pt.pos | ForEach-Object { [double]$_ })
        [void](Send-Engine $gp ('hero_teleport ' + ((@(($pp[0] + 150), ($pp[1] + 110), ($pp[2] + 150)) | ForEach-Object { F $_ }) -join ' ')))
        Start-Sleep -Milliseconds 2500
        $res.hero_teleported = $true
    }
    # Promien bryly obiektu (z odpowiedzi cam_pose; odleglosc dowolna).
    $probe = Send-Engine $gp ("cam_pose $Target 0 10 100")
    if (-not $probe.ok) { throw "cam_pose: $($probe.error)" }
    $radius = [double]$probe.radius
    $res.radius = $radius
    # Odleglosci wzgledem promienia bryly: 1.2, 1.5, 2.2, 3.0 (duze bryly potrzebuja blizszych ujec niz same 1.5R).
    $dists = @([math]::Max(110.0, $radius * 1.2), [math]::Max(120.0, $radius * 1.5), [math]::Max(160.0, $radius * 2.2), [math]::Max(200.0, $radius * 3.0))
    $cands = @()
    foreach ($d in $dists) {
        foreach ($el in @(10.0, 25.0)) {
            for ($az = 0; $az -lt 360; $az += 45) {
                $c = Send-Engine $gp ("cam_pose $Target $az $el " + (F $d))
                $cands += [pscustomobject]@{ az = $az; el = $el; dist = [math]::Round($d, 1); blocked = [bool]$c.blocked; free_dist = [double]$c.free_dist; pref = [math]::Abs($d / $radius - 2.5) + [math]::Abs($el - 15.0) / 15.0 }
            }
        }
    }
    $free = @($cands | Where-Object { -not $_.blocked } | Sort-Object pref)
    $res.candidates_total = $cands.Count
    $res.candidates_unblocked = $free.Count
    if ($free.Count -eq 0) { $res.error = 'no_clear_camera_position'; throw 'brak ujec bez kolizji' }

    $tested = @()
    foreach ($c in @($free | Select-Object -First $TopK)) {
        $tag = "a$([int]$c.az)_e$([int]$c.el)_d$([int]$c.dist)"
        $pose = Send-Engine $gp ("cam_pose $Target $($c.az) $($c.el) " + (F $c.dist))
        $on = Shot-Measure $gp ($tag + '_on')
        [void](Send-Engine $gp "vob_show $Target 0")
        $off = Shot-Measure $gp ($tag + '_off')
        [void](Send-Engine $gp "vob_show $Target 1")
        # Szum tla: drugi zrzut z obiektem widocznym (animacje: ogien, pochodnie, woda). Zmiana liczy sie tylko ponad szum.
        $on2 = Shot-Measure $gp ($tag + '_on2')
        $roi = Get-ObjectRoi $gp $Target
        if ($roi) {
            $roiArgs = @('--roi') + $roi
            $noise = & $py $measure $on $on2 --threshold 6 @roiArgs | ConvertFrom-Json
            $m = & $py $measure $on $off --threshold 6 @roiArgs | ConvertFrom-Json
            $m | Add-Member -NotePropertyName noise_changed -NotePropertyValue ([int]$noise.changed) -Force
            $m | Add-Member -NotePropertyName obj_changed -NotePropertyValue ([math]::Max(0, [int]$m.changed - [int]$noise.changed)) -Force
            $m | Add-Member -NotePropertyName roi_frac -NotePropertyValue ([math]::Round([double]$m.roi_area / 1440000.0, 4)) -Force
            $m.changed = [int]$m.obj_changed
        } else {
            $m = [pscustomobject]@{ changed = 0; obj_changed = 0; noise_changed = 0; roi = $null; roi_area = 0; roi_frac = 0 }
        }
        # Akceptacja: co najmniej 200 zmienionych pikseli (obiekt widoczny), bryla nie zajmuje kadru,
        # srodek ciezkosci w srodkowej czesci kadru (0.15..0.85).
        # Kontrola zasloniecia: promien od kamery do srodka bryly (project) nie moze trafic w inny VOb ani w geometrie.
        $aimPt = @($pose.aim | ForEach-Object { [double]$_ })
        $occ = Send-Engine $gp ("project " + ((@($aimPt[0], $aimPt[1], $aimPt[2]) | ForEach-Object { F $_ }) -join ' ') + " $Target")
        $occluder = [string]$occ.occluder
        $occFree = ([bool]$occ.in_view) -and ([string]$occ.visible -eq 'True' -or [string]$occ.visible -eq 'true') -and ([string]::IsNullOrEmpty($occluder))
        # Akceptacja: prostokat obiektu istnieje, miesci sie w kadrze (nie zajmuje > 60%), zmiana po ukryciu obiektu
        # przewyzsza szum tla o co najmniej 100 px i 5% prostokata, srodek prostokata w srodkowej czesci kadru.
        $clutter = Get-OcclusionFraction $gp $Target
        $ok = [bool]$roi -and $occFree -and ([double]$clutter.fraction -le 0.25) -and ([int]$clutter.inview -ge 6) -and ([double]$m.roi_frac -le 0.6) -and ([int]$m.obj_changed -ge 100) -and ([int]$m.obj_changed -ge [math]::Max(100, 0.05 * [double]$m.roi_area)) -and
              ((($roi[0] + $roi[2]) / 2.0 / 1600.0) -ge 0.15) -and ((($roi[0] + $roi[2]) / 2.0 / 1600.0) -le 0.85) -and ((($roi[1] + $roi[3]) / 2.0 / 900.0) -ge 0.15) -and ((($roi[1] + $roi[3]) / 2.0 / 900.0) -le 0.85)
        $rec = [ordered]@{ az = $c.az; el = $c.el; dist = $c.dist; cam_pos = $pose.cam_pos; blocked = $c.blocked; occluder = $occluder; occlusion = $clutter; coverage = $m; accepted = [bool]$ok; shot_on = (Split-Path $on -Leaf); shot_off = (Split-Path $off -Leaf) }
        $tested += $rec
        $res.candidates += $rec
    }
    # Wybor ujecia: bryla zajmuje ok. 35% szerokosci kadru i jest wysrodkowana (kryterium kadrowania, nie sama liczba pikseli).
    $accepted = @($tested | Where-Object { $_.accepted } | Sort-Object { [math]::Abs(([double]$_.coverage.roi_frac) - 0.2) })
    if ($accepted.Count -eq 0) {
        $res.error = 'no_unoccluded_view'
        throw 'zaden z najlepszych kandydatow nie pokazuje obiektu w kadrze'
    }
    $best = $accepted[0]
    $res.chosen = $best
    [void](Send-Engine $gp ("cam_pose $Target $($best.az) $($best.el) " + (F $best.dist)))
    $final = Shot-Measure $gp 'final'
    & $py $conv $final ([IO.Path]::ChangeExtension($final, '.png')) | Out-Null
}
catch {
    if (-not $res.error) { $res.error = $_.Exception.Message }
}
finally {
    if ($gp -and -not $gp.HasExited) {
        try { [void](Send-Engine $gp ("vob_show $Target 1") 30) } catch { }
        Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue
    }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
    # Zrzuty posrednie (kazde ujecie: 3 TGA po 5,7 MB) sa odtwarzalne: zostaje tylko zrzut koncowy i wynik.
    Get-ChildItem -LiteralPath $outRoot -Filter 'af_*.tga' -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne 'af_final.tga' } | Remove-Item -Force -ErrorAction SilentlyContinue
    Get-ChildItem -LiteralPath $shotDir -Filter 'af_*.tga' -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
}
$res.ok = [bool]$res.chosen
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
