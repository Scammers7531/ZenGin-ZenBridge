# Pelny cykl edycji swiata: backend offline (edycja + zapis BIN_SAFE) -> oryginalny silnik Gothic II NK
# (odczyt wlasciwosci przez wtyczke ZenBridgeNative) -> porownanie z oczekiwaniami.
#
# Dla kazdego swiata:
#   offline: wczytanie oryginalu (tylko do odczytu), begin_edit,
#            przesuniecie istniejacego VOb, zmiana nazwy i pozycji, dodanie VOb z istniejaca wizualizacja,
#            zmiana wlasciwosci (show_visual) dodanego VOb, dodanie i usuniecie obiektu testowego,
#            dodanie dwoch waypointow i krawedzi, dodanie i usuniecie waypointu testowego,
#            commit_edit, save_experimental (BIN_SAFE, nowy plik, kopia zapasowa oryginalu).
#   silnik:  kopia zapisu w sandbox\native-regression\game\_work, start gry, open, vob_info / waypoint_info,
#            list_vobs (liczba VObów), zamkniecie tylko procesu uruchomionego przez ten skrypt.
#
# Wynik: build\edit-cycle\<znacznik czasu>\<swiat>\ (expected.json, offline.json, native.log, result.json).
# Uzycie: scripts\native\Invoke-EditCycle.ps1 [-Worlds OLDWORLD,NEWWORLD,ADDONWORLD]

[CmdletBinding()]
param(
    [string[]]$Worlds = @('OLDWORLD', 'NEWWORLD', 'ADDONWORLD'),
    [double]$Tolerance = 1.0,
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
. (Join-Path $PSScriptRoot 'NativeHarnessGuards.ps1')

$gameRoot = Join-Path $root 'sandbox\native-regression\game'
$system = Join-Path $gameRoot 'System'
$exe = Join-Path $system 'Gothic2.exe'
$cmdFile = Join-Path $system 'zenbridge-command.txt'
$cmdTmp = Join-Path $system 'zenbridge-command.tmp'
$respFile = Join-Path $system 'zenbridge-response.json'
$logFile = Join-Path $system 'zenbridge-native.log'
$editDir = Join-Path $root 'sandbox\save-test\edit'
$backupDir = Join-Path $editDir 'backups'

$worldSource = @{
    OLDWORLD   = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\OLDWORLD\OLDWORLD.ZEN'
    NEWWORLD   = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN'
    ADDONWORLD = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\ADDON\ADDONWORLD.ZEN'
}

if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe. Najpierw uruchom New-NativeTestGame.ps1." }
Test-WorldList -Worlds @($Worlds | ForEach-Object { "$_.ZEN" }) | Out-Null
foreach ($k in $Worlds) { if (-not $worldSource.ContainsKey($k)) { throw "Nieznany swiat: $k" } }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\edit-cycle\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $editDir, $backupDir | Out-Null

function Write-Check {
    param([System.Collections.ArrayList]$List, [string]$Name, [bool]$Ok, [string]$Detail)
    $List.Add([pscustomobject]@{ name = $Name; passed = $Ok; detail = $Detail }) | Out-Null
    Write-Host ("CHECK {0}: {1} ({2})" -f $Name, $(if ($Ok) { 'PASS' } else { 'FAIL' }), $Detail)
}

function Test-Near {
    param($A, $B, [double]$Tol)
    for ($i = 0; $i -lt 3; $i++) { if ([math]::Abs([double]$A[$i] - [double]$B[$i]) -gt $Tol) { return $false } }
    return $true
}

# ---------- faza offline: edycja i zapis ----------
function Invoke-OfflineEditPhase {
    param($Client, [string]$Source, [string]$Output, [string]$Key)
    $ops = [ordered]@{}
    $o = Invoke-Offline $Client 'open_world' @{ path = $Source }
    $s = $o.session
    $before = (Invoke-Offline $Client 'world_summary' @{ session = $s }).vob_count
    Invoke-Offline $Client 'begin_edit' @{ session = $s } | Out-Null

    # Cel: obiekt najwyzszego poziomu, bez dzieci, z wizualizacja siatki (.3DS), typ zCVob.
    # Stronicowanie: szukamy pierwszego zwyklego obiektu (bez dzieci, z siatka .3DS), najpierw poziom glowny.
    $t = $null
    $fallback = $null
    for ($off = 0; $off -lt 200000 -and -not $t; $off += 1000) {
        $page = Invoke-Offline $Client 'find_vobs' @{ session = $s; type = 'zCVob'; limit = 1000; offset = $off }
        foreach ($o in $page.objects) {
            if ($o.children_count -ne 0 -or -not $o.visual -or ([string]$o.visual) -notmatch '\.3DS$') { continue }
            if ($null -eq $o.parent_id) { $t = $o; break }
            if ($null -eq $fallback) { $fallback = $o }
        }
        if (-not $page.has_more) { break }
    }
    if (-not $t) { $t = $fallback }
    if (-not $t) { throw "Brak odpowiedniego VOb-celu w $Key" }
    # Istniejacy nazwany waypoint (kontrola pozycji silnika wzgledem oryginalu).
    $wpList = Invoke-Offline $Client 'list_waypoints' @{ session = $s; main_list_only = $true }
    $namedWp = $wpList.items | Where-Object { $_.name } | Select-Object -First 1
    $p0 = @([double]$t.position[0], [double]$t.position[1], [double]$t.position[2])
    $ops.target = [ordered]@{ id = $t.id; visual = $t.visual; position = $p0 }

    # 1. Zmiana nazwy i przesuniecie istniejacego VOb.
    Invoke-Offline $Client 'set_property' @{ session = $s; id = $t.id; field = 'name'; value = 'ZB_MOVED_01' } | Out-Null
    Invoke-Offline $Client 'move_object' @{ session = $s; id = $t.id; position = @(200.0, 0.0, 0.0); relative = $true } | Out-Null
    $mv = Invoke-Offline $Client 'get_object' @{ session = $s; id = $t.id }
    $ops.moved = [ordered]@{ name = 'ZB_MOVED_01'; position = @($mv.position) ; visual = $t.visual }

    # 2. Dodanie nowego VOb z istniejacym modelem (wizualizacja z celu), 300 jednostek przed nim.
    $addPos = @($p0[0], $p0[1], ($p0[2] + 300.0))
    $add = Invoke-Offline $Client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_ADDED_01'; position = $addPos; visual = $t.visual }
    $addedId = $add.id
    # 3. Zmiana wlasciwosci dodanego VOb: ukrycie wizualizacji.
    Invoke-Offline $Client 'set_property' @{ session = $s; id = $addedId; field = 'show_visual'; value = $false } | Out-Null
    $ops.added = [ordered]@{ name = 'ZB_ADDED_01'; position = $addPos; visual = $t.visual; show_visual = $false }

    # 4. Obiekt testowy: dodany i usuniety w tej samej sesji (w zapisie nie moze istniec).
    $tmp = Invoke-Offline $Client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_TEMP_DEL'; position = @($p0[0], $p0[1], ($p0[2] + 600.0)) }
    Invoke-Offline $Client 'remove_object' @{ session = $s; id = $tmp.id } | Out-Null
    $ops.removed_name = 'ZB_TEMP_DEL'

    # 5. WayNet: dwa nowe punkty polaczone krawedzia; punkt testowy dodany i usuniety.
    # Wysokosc punktow WayNet: podloze + 50 na PLASKIM podlozu (normal_y >= 0,99). Wzorzec
    # tests/native/waypoint-height-baseline.json: silnik nie zmienia waypointu na podlozu + 50 (ZB_HT_P50, delta 0).
    # Nachylone powierzchnie pomijamy: silnik ich nie traktuje jak podloza (NEWWORLD: pomiar 5659,112 przy normal 0,957).
    # Kandydaci przesuniecia Z sa wybierani w kolejnosci, a wybrany zapisywany w ops (wynik nie jest dopasowany do silnika).
    $floorAt = {
        param([double]$X, [double]$StartY, [double]$Z)
        $y = $StartY
        for ($k = 0; $k -lt 32; $k++) {
            $r = Invoke-Offline $Client 'raycast' @{ session = $s; origin = @($X, $y, $Z); direction = @(0, -1, 0) }
            if (-not $r.hit) { return $null }
            $skip = ([string]$r.material) -match 'TREE|ALPHA'
            if ([math]::Abs([double]$r.normal[1]) -ge 0.99 -and -not $skip) { return [double]$r.point[1] }
            $y = [double]$r.point[1] - 0.01
        }
        return $null
    }
    $zA = $null; $zB = $null; $wpYA = $null; $wpYB = $null
    foreach ($dz in @(200.0, 260.0, 140.0, 320.0, 380.0, 440.0, 500.0, 560.0)) {
        $fA = & $floorAt $p0[0] ($p0[1] + 10.0) ($p0[2] + $dz)
        $fB = & $floorAt $p0[0] ($p0[1] + 10.0) ($p0[2] + $dz + 60.0)
        if ($null -ne $fA -and $null -ne $fB) {
            $zA = $p0[2] + $dz; $zB = $p0[2] + $dz + 60.0
            $wpYA = $fA + 50.0; $wpYB = $fB + 50.0
            break
        }
    }
    if ($null -eq $zA) { throw 'Nie znaleziono plaskiego podloza pod punktami WayNet testu (przeszukano przesuniecia Z 140..560).' }
    $ops.waypoint_floor = [ordered]@{ a_floor = $fA; b_floor = $fB; a_z = $zA; b_z = $zB }
    Invoke-Offline $Client 'add_waypoint' @{ session = $s; name = 'ZB_WP_A'; position = @($p0[0], $wpYA, $zA) } | Out-Null
    Invoke-Offline $Client 'add_waypoint' @{ session = $s; name = 'ZB_WP_B'; position = @($p0[0], $wpYB, $zB) } | Out-Null
    Invoke-Offline $Client 'connect_waypoints' @{ session = $s; a = 'ZB_WP_A'; b = 'ZB_WP_B' } | Out-Null
    Invoke-Offline $Client 'add_waypoint' @{ session = $s; name = 'ZB_WP_DEL'; position = @($p0[0], $p0[1], ($p0[2] + 700.0)) } | Out-Null
    Invoke-Offline $Client 'remove_waypoint' @{ session = $s; name = 'ZB_WP_DEL'; remove_edges = $true } | Out-Null
    $ops.waypoints = [ordered]@{ a = 'ZB_WP_A'; b = 'ZB_WP_B'; a_position = @($p0[0], $wpYA, $zA); removed = 'ZB_WP_DEL' }
    $ops.existing_wp = if ($namedWp) { [ordered]@{ name = [string]$namedWp.name; position = @($namedWp.position) } } else { $null }

    Invoke-Offline $Client 'commit_edit' @{ session = $s } | Out-Null
    $after = (Invoke-Offline $Client 'world_summary' @{ session = $s }).vob_count
    $ops.vob_count = [ordered]@{ before = $before; after = $after }

    $save = Invoke-Offline $Client 'save_experimental' @{
        session = $s; output = $Output; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe'
    }
    $ops.save = [ordered]@{
        output = $Output; mesh_preserved = [bool]$save.mesh_preserved; differences = [int]$save.verification.differences
    }
    return $ops
}

# ---------- faza silnika ----------
function Start-GameForEdit {
    param([string]$Key)
    if (Test-Path -LiteralPath $respFile) { Remove-Item -LiteralPath $respFile -Force }
    if (Test-Path -LiteralPath $logFile) { Remove-Item -LiteralPath $logFile -Force }
    $mode = Get-GothicVideoMode -IniPath (Join-Path $system 'Gothic.ini')
    Write-Host ("tryb wideo Gothic.ini: {0}x{1}x{2}" -f $mode.Width, $mode.Height, $mode.Bpp)
    return Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
}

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
            $shot = Join-Path $RunDir ('modal_dialog_{0}.png' -f (Get-Date -Format 'HHmmss'))
            Save-ScreenPng -Path $shot
            [void](Close-GameModalDialogs -ProcessId $GameProc.Id -Context $Cmd)
        }
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd' w ciagu $TimeoutSec s"
}

function Invoke-EngineEditPhase {
    param([string]$Key, $Ops, [string]$SavedFile, [string]$RunDir)
    $checks = New-Object System.Collections.ArrayList
    $engineWorld = "EC_$Key.ZEN"
    Copy-Item -LiteralPath $SavedFile -Destination (Join-Path $gameRoot "_work\Data\Worlds\$engineWorld") -Force
    $gameProc = $null
    try {
        $gameProc = Start-GameForEdit -Key $Key
        Write-Host "Gra uruchomiona, PID=$($gameProc.Id)"
        $ready = $false
        $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
        while (-not $ready -and (Get-Date) -lt $deadline) {
            try { $p = Send-EngineCommand $gameProc 'ping' $RunDir 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw } ; Start-Sleep -Seconds 3 }
        }
        Write-Check $checks 'plugin_ping' $ready ''
        if (-not $ready) { throw 'wtyczka nie odpowiada' }

        $op = Send-EngineCommand $gameProc "open $engineWorld" $RunDir $CommandTimeoutSec
        Write-Check $checks 'open_world' ([bool]$op.ok) ([string]$op.loaded_world)
        if (-not $op.ok) { throw "open nieudany: $($op | ConvertTo-Json -Compress)" }
        Send-EngineCommand $gameProc 'suppress_menu on' $RunDir | Out-Null

        $vm = Send-EngineCommand $gameProc 'vob_info ZB_MOVED_01' $RunDir
        $exp = $Ops.moved.position
        $got = if ($vm.found) { $vm.pos } else { @(0, 0, 0) }
        Write-Check $checks 'moved_vob_found' ([bool]$vm.found) ("name=ZB_MOVED_01 class=$($vm.class)")
        Write-Check $checks 'moved_vob_position' ([bool]($vm.found -and (Test-Near $got $exp $Tolerance))) ("engine=[$($got -join ',')] expected=[$($exp -join ',')]")
        Write-Check $checks 'moved_vob_visual' ([bool]($vm.found -and ([string]$vm.visual).ToUpper() -eq ([string]$Ops.moved.visual).ToUpper())) ("engine=$($vm.visual) expected=$($Ops.moved.visual)")

        $va = Send-EngineCommand $gameProc 'vob_info ZB_ADDED_01' $RunDir
        $expA = $Ops.added.position
        $gotA = if ($va.found) { $va.pos } else { @(0, 0, 0) }
        Write-Check $checks 'added_vob_found' ([bool]$va.found) ("class=$($va.class)")
        Write-Check $checks 'added_vob_position' ([bool]($va.found -and (Test-Near $gotA $expA $Tolerance))) ("engine=[$($gotA -join ',')] expected=[$($expA -join ',')]")
        Write-Check $checks 'added_vob_visual' ([bool]($va.found -and ([string]$va.visual).ToUpper() -eq ([string]$Ops.added.visual).ToUpper())) ("engine=$($va.visual)")
        Write-Check $checks 'added_vob_show_visual_changed' ([bool]($va.found -and (-not [bool]$va.show_visual))) ("engine show_visual=$($va.show_visual) expected=false")

        $vt = Send-EngineCommand $gameProc 'vob_info ZB_TEMP_DEL' $RunDir
        Write-Check $checks 'removed_vob_absent' ([bool](-not $vt.found)) ("found=$($vt.found)")

        $wa = Send-EngineCommand $gameProc 'waypoint_info ZB_WP_A' $RunDir
        $expW = $Ops.waypoints.a_position
        $gotW = if ($wa.found) { $wa.pos } else { @(0, 0, 0) }
        Write-Check $checks 'waypoint_found' ([bool]$wa.found) ("edges=$($wa.edge_count)")
        # Osobno: wspolrzedne XZ (zapis i odczyt silnika) oraz wysokosc. Wysokosc jest na plaskim podlozu na poziomie
        # podloze + 50, gdzie wzorzec (ZB_HT_P50) zaklada brak korekty. Odchylenie = regresja wzgledem wzorca.
        Write-Check $checks 'waypoint_xz_engine' ([bool]($wa.found -and [math]::Abs($gotW[0] - $expW[0]) -le $Tolerance -and [math]::Abs($gotW[2] - $expW[2]) -le $Tolerance)) ("engine=[$($gotW -join ',')] expected_xz=[$($expW[0]),$($expW[2])]")
        $hDelta = if ($wa.found) { [double]$gotW[1] - [double]$expW[1] } else { $null }
        Write-Check $checks 'waypoint_height_engine' ([bool]($wa.found -and [math]::Abs($hDelta) -le $Tolerance)) ("engine_y=$($gotW[1]) expected_y=$($expW[1]) delta=$hDelta baseline_P50_delta=0")
        Write-Check $checks 'waypoint_edge_to_partner' ([bool]($wa.found -and (@($wa.neighbors) -contains $Ops.waypoints.b))) ("neighbors=$(@($wa.neighbors) -join ',')")

        $wd = Send-EngineCommand $gameProc 'waypoint_info ZB_WP_DEL' $RunDir
        Write-Check $checks 'removed_waypoint_absent' ([bool](-not $wd.found)) ("found=$($wd.found)")

        if ($Ops.existing_wp) {
            $we = Send-EngineCommand $gameProc ("waypoint_info " + $Ops.existing_wp.name) $RunDir
            $expE = @($Ops.existing_wp.position)
            $gotE = if ($we.found) { $we.pos } else { @(0, 0, 0) }
            Write-Check $checks 'existing_waypoint_position' ([bool]($we.found -and (Test-Near $gotE $expE $Tolerance))) ("name=$($Ops.existing_wp.name) engine=[$($gotE -join ',')] source=[$($expE -join ',')]")
        }

        # Liczba VObow: backend (world_summary) i silnik (list_vobs) licza inaczej (silnik liczy wezly drzewa globalnego),
        # wiec wartosc bezwzgledna nie jest kryterium. Zapisywana jest jako informacja.
        $lv = Send-EngineCommand $gameProc 'list_vobs' $RunDir 300
        Write-Host ("INFO vob_count: engine_total={0} offline_after={1}" -f $lv.total, $Ops.vob_count.after)
    }
    finally {
        if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $RunDir 'native.log') -Force }
    }
    return $checks
}

# ---------- glowna petla ----------
$summary = @()
foreach ($key in $Worlds) {
    $runDir = Join-Path $outRoot $key
    New-Item -ItemType Directory -Force -Path $runDir | Out-Null
    $result = [ordered]@{ world = $key; passed = $false; checks = @(); error = $null }
    $offChecks = New-Object System.Collections.ArrayList
    $nativeChecks = New-Object System.Collections.ArrayList
    try {
        $outFile = Join-Path $editDir "${key}_EDIT_$stamp.ZEN"
        $client = New-OfflineClient -Root $root
        try {
            $ops = Invoke-OfflineEditPhase -Client $client -Source (Join-Path $root $worldSource[$key]) -Output $outFile -Key $key
        }
        finally { $client.Close() }
        $ops | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $runDir 'expected.json') -Encoding UTF8

        Write-Check $offChecks 'save_mesh_preserved' ([bool]$ops.save.mesh_preserved) 'siatka nieedytowana -> oryginalny blok MeshAndBsp'
        Write-Check $offChecks 'save_verification_clean' ([int]$ops.save.differences -eq 0) ("differences=$($ops.save.differences)")
        Write-Check $offChecks 'offline_vob_count' ([int]$ops.vob_count.after -eq ([int]$ops.vob_count.before + 1)) ("before=$($ops.vob_count.before) after=$($ops.vob_count.after) (oczekiwane +1: ZB_ADDED_01)")

        if (-not (Test-Path -LiteralPath $outFile)) { throw "Brak pliku zapisu $outFile" }
        $nativeChecks = Invoke-EngineEditPhase -Key $key -Ops $ops -SavedFile $outFile -RunDir $runDir
        $all = @($offChecks) + @($nativeChecks)
        $result.passed = -not ($all | Where-Object { -not $_.passed })
        $result.checks = $all
    }
    catch {
        $result.error = $_.Exception.Message
        Write-Host ("BLAD {0}: {1}" -f $key, $_.Exception.Message)
        $result.checks = @($offChecks) + @($nativeChecks)
    }
    $result | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $runDir 'result.json') -Encoding UTF8
    $summary += [pscustomobject]@{ world = $key; passed = [bool]$result.passed; error = $result.error }
}
$summary | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $outRoot 'summary.json') -Encoding UTF8
Write-Output ("Wynik: {0}; katalog: {1}" -f $(if (-not ($summary | Where-Object { -not $_.passed })) { 'WSZYSTKIE PASS' } else { 'BLAD' }), $outRoot)
