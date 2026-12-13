# Eksperyment: wysokosc waypointow WayNet wzgledem podloza (NEWWORLD, kopia testowa).
#
# Pytanie: czy silnik koryguje wysokosc waypointow i wedlug jakich zasad?
#
# Przebieg:
#   offline: wczytanie NEWWORLD (tylko do odczytu), begin_edit.
#            Miejsca: istniejace waypointy glownej listy (kotwice), testowe punkty 25 jednostek w osi X od kotwicy
#            (z dala od innych waypointow). Podloze mierzone raycastem pionowym z gory (pierwsze trafienie
#            o normalnej Y >= 0,5). Testowe waypointy: podloze + {-50, -10, 0, +10, +50, +100}.
#            Dla kotwic: naturalna wysokosc waypointu wzgledem podloza w oryginale.
#            commit_edit, save_experimental (BIN_SAFE, nowy plik, kopia oryginalu).
#            Ponowny odczyt zapisu (nowa sesja offline) -> pozycje po zapisie i odczycie.
#   silnik:  kopia zapisu w sandbox\native-regression\game\_work, start gry, open, waypoint_info dla
#            punktow testowych i kotwic, zamkniecie tylko procesu uruchomionego przez ten skrypt.
#
# Wynik: build\waypoint-height\<znacznik czasu>\ (points.json, result.json, native.log).
# Wzorzec regresyjny: tests\native\waypoint-height-baseline.json (zapis przez -WriteBaseline).
#
# Uzycie: scripts\native\Invoke-WaypointHeightExperiment.ps1 [-WriteBaseline]

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [double[]]$Offsets = @(-50, -10, 0, 10, 50, 100),
    [double]$ReadbackTolerance = 0.001,
    [double]$EngineTolerance = 0.05,
    [int]$Anchors = 6,
    [switch]$WriteBaseline,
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
$saveDir = Join-Path $root 'sandbox\save-test\waypoint-height'
$backupDir = Join-Path $saveDir 'backups'
$baselinePath = Join-Path $root 'tests\native\waypoint-height-baseline.json'
$engineWorld = 'WPH_NEWWORLD.ZEN'
$sourcePath = Join-Path $root $Source

if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe. Najpierw uruchom New-NativeTestGame.ps1." }
if (-not (Test-Path -LiteralPath $sourcePath)) { throw "Brak zrodla $sourcePath" }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\waypoint-height\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir, $backupDir | Out-Null

function Write-Check {
    param([System.Collections.ArrayList]$List, [string]$Name, [bool]$Ok, [string]$Detail)
    $List.Add([pscustomobject]@{ name = $Name; passed = $Ok; detail = $Detail }) | Out-Null
    Write-Host ("CHECK {0}: {1} ({2})" -f $Name, $(if ($Ok) { 'PASS' } else { 'FAIL' }), $Detail)
}

function Get-FloorAt {
    # Podloga pod punktem: pierwsze trafienie promienia pionowego w dol od StartY, o |normalna Y| >= 0,5 i nie bedace
    # koroną drzewa. Znak normalnej zwracanej przez raycast nie jest wiarygodny (trojkaty jaskin maja odwrocona orientacje),
    # dlatego uzywana jest wartosc bezwzgledna. Odrzucone trafienia: szukamy dalej w dol.
    param($Client, [string]$Session, [double]$X, [double]$StartY, [double]$Z)
    $y = $StartY
    for ($k = 0; $k -lt 32; $k++) {
        $r = Invoke-Offline $Client 'raycast' @{ session = $Session; origin = @($X, $y, $Z); direction = @(0, -1, 0) }
        if (-not $r.hit) { return $null }
        # Powierzchnie przezroczyste (ALPHA) i korony drzew pomijane: silnik nie traktuje ich jako kolizji (test w grze).
        $skip = ([string]$r.material) -match 'TREE|ALPHA'
        if ([math]::Abs([double]$r.normal[1]) -ge 0.5 -and -not $skip) { return [double]$r.point[1] }
        $y = [double]$r.point[1] - 0.01
    }
    return $null
}

function Get-XzDistance {
    param([double[]]$A, [double[]]$B)
    return [math]::Sqrt([math]::Pow($A[0] - $B[0], 2) + [math]::Pow($A[2] - $B[2], 2))
}

# ---------- faza offline ----------
function Invoke-OfflinePhase {
    param($Client)
    $o = Invoke-Offline $Client 'open_world' @{ path = $sourcePath }
    $s = $o.session
    $wps = @((Invoke-Offline $Client 'list_waypoints' @{ session = $s; main_list_only = $false; limit = 5000 }).items)
    Write-Host ("waypointy glownej listy: {0}" -f $wps.Count)
    Invoke-Offline $Client 'begin_edit' @{ session = $s } | Out-Null

    # Kotwice: naturalna wysokosc istniejacego waypointu nad podlogiem; testowe punkty 25 jednostek dalej (os X).
    $picked = New-Object System.Collections.ArrayList
    $anchorsOut = New-Object System.Collections.ArrayList
    foreach ($wp in $wps) {
        if ($picked.Count -ge $Anchors) { break }
        $p = @([double]$wp.position[0], [double]$wp.position[1], [double]$wp.position[2])
        $floorAnchor = Get-FloorAt $Client $s $p[0] ($p[1] + 10.0) $p[2]
        if ($null -eq $floorAnchor) { continue }
        $test = @(($p[0] + 25.0), 0.0, $p[2])
        $floorTest = Get-FloorAt $Client $s $test[0] ($p[1] + 10.0) $test[2]
        if ($null -eq $floorTest) { continue }
        # Odlegle od poprzednich kotwic i od wszystkich istniejacych waypointow (brak kolizji nazw i pozycji).
        $far = $true
        foreach ($q in $picked) { if ((Get-XzDistance $q.anchor $p) -lt 300) { $far = $false; break } }
        if ($far) {
            foreach ($w2 in $wps) {
                if ([string]$w2.name -eq [string]$wp.name) { continue }
                if ((Get-XzDistance @([double]$w2.position[0], 0, [double]$w2.position[2]) @($test[0], 0, $test[2])) -lt 40) { $far = $false; break }
            }
        }
        if (-not $far) { continue }
        $picked.Add([pscustomobject]@{ name = [string]$wp.name; anchor = $p; anchor_floor = $floorAnchor
                                       test_xz = $test; floor = $floorTest }) | Out-Null
        $anchorsOut.Add([pscustomobject]@{ name = [string]$wp.name; position = $p; floor = $floorAnchor
                                           natural_offset = [math]::Round($p[1] - $floorAnchor, 4) }) | Out-Null
    }
    if ($picked.Count -lt $Anchors) { throw "Znaleziono tylko $($picked.Count) miejsc (oczekiwano $Anchors)" }

    $points = New-Object System.Collections.ArrayList
    for ($i = 0; $i -lt $Offsets.Count; $i++) {
        $off = [double]$Offsets[$i]
        $spot = $picked[$i]
        $tag = if ($off -lt 0) { 'M' + [math]::Abs($off) } else { 'P' + $off }
        $name = 'ZB_HT_' + $tag
        $pos = @([double]$spot.test_xz[0], ([double]$spot.floor + $off), [double]$spot.test_xz[2])
        Invoke-Offline $Client 'add_waypoint' @{ session = $s; name = $name; position = $pos } | Out-Null
        $points.Add([pscustomobject]@{ name = $name; offset = $off; floor = [double]$spot.floor
                                       set_position = $pos; anchor = [string]$spot.name }) | Out-Null
    }
    Invoke-Offline $Client 'commit_edit' @{ session = $s } | Out-Null

    $out = Join-Path $saveDir "NEWWORLD_WPH_$stamp.ZEN"
    $save = Invoke-Offline $Client 'save_experimental' @{
        session = $s; output = $out; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe'
    }

    # Ponowny odczyt zapisanego pliku w nowej sesji offline.
    $r = Invoke-Offline $Client 'open_world' @{ path = $out }
    $back = @((Invoke-Offline $Client 'list_waypoints' @{ session = $r.session; main_list_only = $false; limit = 5000 }).items)
    $byName = @{}
    foreach ($b in $back) { $byName[[string]$b.name] = $b }
    foreach ($pt in $points) {
        $pt | Add-Member -NotePropertyName readback_position -NotePropertyValue $byName[$pt.name].position -Force
    }
    return [pscustomobject]@{ output = $out; mesh_preserved = [bool]$save.mesh_preserved
                              differences = [int]$save.verification.differences
                              points = @($points); anchors = @($anchorsOut) }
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

function Invoke-EnginePhase {
    param($Offline, [string]$RunDir)
    $engineCopy = Join-Path $gameRoot "_work\Data\Worlds\$engineWorld"
    Copy-Item -LiteralPath $Offline.output -Destination $engineCopy -Force
    $checks = New-Object System.Collections.ArrayList
    $measured = @{}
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

        foreach ($pt in $Offline.points) {
            $r = Send-EngineCommand $gameProc ("waypoint_info " + $pt.name) $RunDir
            $measured[$pt.name] = $r
        }
        foreach ($an in $Offline.anchors) {
            $r = Send-EngineCommand $gameProc ("waypoint_info " + $an.name) $RunDir
            $measured[$an.name] = $r
        }
    }
    finally {
        if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $RunDir 'native.log') -Force }
    }
    return [pscustomobject]@{ checks = $checks; measured = $measured }
}

# ---------- glowna czesc ----------
$client = New-OfflineClient -Root $root
try {
    $off = Invoke-OfflinePhase -Client $client
}
finally { $client.Close() }

$offChecks = New-Object System.Collections.ArrayList
Write-Check $offChecks 'save_mesh_preserved' ([bool]$off.mesh_preserved) 'zmiana WayNet nie dotyka siatki'
Write-Check $offChecks 'save_verification_clean' ([int]$off.differences -eq 0) ("differences=$($off.differences)")
foreach ($pt in $off.points) {
    $d = [math]::Max([math]::Abs($pt.readback_position[0] - $pt.set_position[0]), [math]::Max([math]::Abs($pt.readback_position[1] - $pt.set_position[1]), [math]::Abs($pt.readback_position[2] - $pt.set_position[2])))
    Write-Check $offChecks ("readback_" + $pt.name) ([bool]($d -le $ReadbackTolerance)) ("max_abs_diff=$([math]::Round($d, 6))")
}

$eng = Invoke-EnginePhase -Offline $off -RunDir $outRoot
$engChecks = $eng.checks

# Analiza: korekta silnika = engine_y - set_y; naturalna wysokosc kotwic w oryginale.
$rows = foreach ($pt in $off.points) {
    $m = $eng.measured[$pt.name]
    $engY = if ($m -and $m.found) { [double]$m.pos[1] } else { $null }
    [pscustomobject]@{
        name = $pt.name; offset = $pt.offset; floor = [math]::Round($pt.floor, 4)
        set_y = [math]::Round($pt.set_position[1], 4)
        readback_y = [math]::Round($pt.readback_position[1], 4)
        engine_y = if ($null -ne $engY) { [math]::Round($engY, 4) } else { $null }
        engine_delta = if ($null -ne $engY) { [math]::Round($engY - $pt.set_position[1], 4) } else { $null }
        engine_offset_to_floor = if ($null -ne $engY) { [math]::Round($engY - $pt.floor, 4) } else { $null }
        neighbors = if ($m) { @($m.neighbors) } else { @() }
    }
}
$anchorRows = foreach ($an in $off.anchors) {
    $m = $eng.measured[$an.name]
    $engY = if ($m -and $m.found) { [double]$m.pos[1] } else { $null }
    [pscustomobject]@{ name = $an.name; source_y = [math]::Round($an.position[1], 4); natural_offset = $an.natural_offset
                       engine_delta = if ($null -ne $engY) { [math]::Round($engY - $an.position[1], 4) } else { $null } }
}

foreach ($r in $rows) {
    $dy = $r.set_y - $r.floor
    $predicted = if ($dy -gt 0.001) { $r.floor + 50.0 } else { $r.set_y }
    $r | Add-Member -NotePropertyName predicted_y -NotePropertyValue ([math]::Round($predicted, 4)) -Force
    $found = $null -ne $r.engine_y
    Write-Check $engChecks ("engine_found_" + $r.name) $found ("engine_y=$($r.engine_y)")
    # Reguła wysokosci jest diagnostyczna (nie kryterium): dopasowanie do pomiaru jest wnioskiem z eksperymentu.
    $ruleOk = $found -and ([math]::Abs([double]$r.engine_y - $predicted) -le $EngineTolerance)
    Write-Host ("INFO regula {0}: engine_y={1} predicted={2} zgodnosc={3}" -f $r.name, $r.engine_y, [math]::Round($predicted, 4), $ruleOk)
}
foreach ($a in $anchorRows) {
    Write-Check $engChecks ("engine_anchor_unchanged_" + $a.name) ([bool]($null -ne $a.engine_delta -and [math]::Abs($a.engine_delta) -le $EngineTolerance)) ("delta=$($a.engine_delta)")
}

# Wzorzec regresyjny: poprzednio zapisane przesuniecia silnika (jesli istnieje).
$baselineRows = $null
if (Test-Path -LiteralPath $baselinePath) {
    $baselineRows = Get-Content -LiteralPath $baselinePath -Raw | ConvertFrom-Json
    foreach ($r in $rows) {
        $b = @($baselineRows.points) | Where-Object { $_.name -eq $r.name } | Select-Object -First 1
        if ($b) {
            $same = ($null -ne $r.engine_delta) -and ([math]::Abs([double]$r.engine_delta - [double]$b.engine_delta) -le $EngineTolerance)
            Write-Check $engChecks ("baseline_" + $r.name) $same ("now=$($r.engine_delta) baseline=$($b.engine_delta)")
        }
    }
}

$all = @($offChecks) + @($engChecks)
$passed = -not ($all | Where-Object { -not $_.passed })
$result = [ordered]@{
    world = 'NEWWORLD'; source = $Source; saved = $off.output; passed = $passed
    floor_method = 'raycast pionowy w dol od wysokosci kotwicy +10; pierwsze trafienie o |normalna Y| >= 0.5, z pominieciem materialow TREE i ALPHA'
    rule_tested = 'waypoint powyzej podloza (dy>0) -> podloga+50; na podlodze lub ponizej (dy<=0) -> bez zmian'
    offsets = $Offsets; anchors = $anchorRows; points = $rows; checks = $all
}
$result | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
[ordered]@{ points = $rows; anchors = $anchorRows; offsets = $Offsets } | ConvertTo-Json -Depth 8 |
    Set-Content -LiteralPath (Join-Path $outRoot 'points.json') -Encoding UTF8

if ($WriteBaseline) {
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $baselinePath) | Out-Null
    [ordered]@{
        description = 'Zachowanie silnika Gothic II NK wobec wysokosci waypointow (NEWWORLD). Zapis: Invoke-WaypointHeightExperiment.ps1 -WriteBaseline.'
        points = @($rows | ForEach-Object { [ordered]@{ name = $_.name; offset = $_.offset; floor = $_.floor; set_y = $_.set_y; engine_y = $_.engine_y; engine_delta = $_.engine_delta } })
        anchors = @($anchorRows | ForEach-Object { [ordered]@{ name = $_.name; engine_delta = $_.engine_delta } })
        known_deviation = 'ZB_HT_M10: silnik ustawil wysokosc wzgledem powierzchni -113,05 (nie -65,99 jak raycast); zob. HANDOVER_PL 16.'
    } | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $baselinePath -Encoding UTF8
    Write-Host "Zapisano wzorzec: $baselinePath"
}

Write-Output ("Wynik: {0}; katalog: {1}" -f $(if ($passed) { 'WSZYSTKIE PASS' } else { 'BLAD' }), $outRoot)
