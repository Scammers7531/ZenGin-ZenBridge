# Etap 2 (partia 1): obrot, hierarchia rodzic-dziecko, przepiecie, kopia poddrzewa, swiatlo, dzwiek.
# NEWWORLD, jedna kopia testowa, jeden przebieg w grze.
#
# Pytania (kazde sprawdzane w silniku po ponownym odczycie zapisu):
#   1. Obrot: czy wektory orientacji VOba w silniku (prawy, gorny, przedni) zgadzaja sie z macierza zapisana
#      offline (rotate_object, zlozenie dwoch obrotow), i w jakiej konwencji (wiersze czy kolumny)?
#   2. Hierarchia: czy add_object z parent_id ustawia rodzica w silniku, a pozycja zostaje pozycja swiata?
#   3. Przepiecie: czy reparent_object nie zmienia pozycji swiata i ustawia rodzica w silniku?
#   4. Kopia poddrzewa: czy duplicate_object kopiuje dziecko z rodzicem i przesuwa cale poddrzewo?
#   5. Swiatlo (VLight, range) i dzwiek (VSound, sound_name, radius): czy wartosci zostaja zapisane i odczytane?
#
# Offline: open NEWWORLD (tylko odczyt), begin_edit, obiekty ZB_S2_*, rename kopii, commit_edit,
#          save_experimental (BIN_SAFE, nowy plik), walidator BIN_SAFE, ponowny odczyt zapisu.
# Silnik:  kopia zapisu w _work, start gry, open, vob_info dla kazdego obiektu, zamkniecie wlasnego procesu.
#
# Wynik: build\stage2\<znacznik>\result.json. Zapis: sandbox\save-test\stage2\.
# Uzycie: scripts\native\Invoke-Stage2Experiment.ps1

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [double]$PosTolerance = 0.01,
    [double]$VecTolerance = 0.01,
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
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$saveDir = Join-Path $root 'sandbox\save-test\stage2'
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
$engineWorld = 'S2_NEWWORLD.ZEN'
$sourcePath = Join-Path $root $Source

if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe. Najpierw uruchom New-NativeTestGame.ps1." }
if (-not (Test-Path -LiteralPath $sourcePath)) { throw "Brak zrodla $sourcePath" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak zbudowanej wtyczki $pluginBuilt" }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\stage2\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir, $backupDir | Out-Null

function Write-Check {
    param([System.Collections.ArrayList]$List, [string]$Name, [bool]$Ok, [string]$Detail)
    $List.Add([pscustomobject]@{ name = $Name; passed = $Ok; detail = $Detail }) | Out-Null
    Write-Host ("CHECK {0}: {1} ({2})" -f $Name, $(if ($Ok) { 'PASS' } else { 'FAIL' }), $Detail)
}

# Odczyt pola bez wyjatku, gdy go nie ma (hashtable lub obiekt z JSON).
function Get-Field {
    param($Obj, [string]$Name)
    if ($null -eq $Obj) { return $null }
    if ($Obj -is [System.Collections.IDictionary]) { if ($Obj.Contains($Name)) { return $Obj[$Name] }; return $null }
    $prop = $Obj.PSObject.Properties[$Name]
    if ($prop) { return $prop.Value }
    return $null
}

# Sciezka z kropkami, np. 'trigger.target', po odpowiedzi JSON wtyczki.
function Get-Path {
    param($Obj, [string]$Path)
    $cur = $Obj
    foreach ($seg in $Path.Split('.')) {
        $cur = Get-Field $cur $seg
        if ($null -eq $cur) { return $null }
    }
    return $cur
}

function Get-Dist3 {
    param([double[]]$A, [double[]]$B)
    return [math]::Max([math]::Abs($A[0] - $B[0]), [math]::Max([math]::Abs($A[1] - $B[1]), [math]::Abs($A[2] - $B[2])))
}

# Wiersze i kolumny macierzy 3x3 zapisanej wierszowo (rotation_json: r[3*i+j] = M[i][j]).
function Get-RowVec { param([double[]]$R, [int]$I) return @($R[3 * $I], $R[3 * $I + 1], $R[3 * $I + 2]) }
function Get-ColVec { param([double[]]$R, [int]$J) return @($R[$J], $R[3 + $J], $R[6 + $J]) }

# ---------- faza offline ----------
function Invoke-OfflinePhase {
    param($Client)
    $o = Invoke-Offline $Client 'open_world' @{ path = $sourcePath }
    $s = $o.session
    $anchor = @((Invoke-Offline $Client 'list_waypoints' @{ session = $s; main_list_only = $true; limit = 1 }).items)[0]
    $P = @([double]$anchor.position[0], ([double]$anchor.position[1] + 300.0), [double]$anchor.position[2])
    Invoke-Offline $Client 'begin_edit' @{ session = $s } | Out-Null

    function Add-Vob($type, $name, $pos, $parentId, $props) {
        $params = @{ session = $s; type = $type; name = $name; position = $pos }
        if ($parentId) { $params.parent_id = $parentId }
        if ($props) { $params.properties = $props }
        $r = Invoke-Offline $Client 'add_object' $params
        return [string]$r.id
    }
    $ids = @{}
    $expect = @{}   # name -> pozycja swiata oczekiwana, rotacja oczekiwana (null = jednostkowa)

    # 1. Obrot
    $ids.ROT_ID = Add-Vob 'zCVob' 'ZB_S2_ROT_ID' @($P[0], $P[1], $P[2]) $null $null
    $expect.ZB_S2_ROT_ID = @{ pos = @($P[0], $P[1], $P[2]); rot = $null }
    $ids.ROT_Y90 = Add-Vob 'zCVob' 'ZB_S2_ROT_Y90' @(($P[0] + 300), $P[1], $P[2]) $null $null
    Invoke-Offline $Client 'rotate_object' @{ session = $s; id = $ids.ROT_Y90; axis = @(0, 1, 0); degrees = 90 } | Out-Null
    $expect.ZB_S2_ROT_Y90 = @{ pos = @(($P[0] + 300), $P[1], $P[2]); axis = @(0, 1, 0); degrees = 90 }
    $ids.ROT_MIX = Add-Vob 'zCVob' 'ZB_S2_ROT_MIX' @(($P[0] + 600), $P[1], $P[2]) $null $null
    Invoke-Offline $Client 'rotate_object' @{ session = $s; id = $ids.ROT_MIX; axis = @(1, 0, 0); degrees = 30 } | Out-Null
    Invoke-Offline $Client 'rotate_object' @{ session = $s; id = $ids.ROT_MIX; axis = @(0, 0, 1); degrees = 20 } | Out-Null
    $expect.ZB_S2_ROT_MIX = @{ pos = @(($P[0] + 600), $P[1], $P[2]); ops = @(@(@(1, 0, 0), 30), @(@(0, 0, 1), 20)) }

    # 2. Hierarchia: rodzic obrocony, dziecko dodane z parent_id z pozycja swiata
    $ids.PARENT = Add-Vob 'zCVob' 'ZB_S2_PARENT' @($P[0], $P[1], ($P[2] + 300)) $null $null
    Invoke-Offline $Client 'rotate_object' @{ session = $s; id = $ids.PARENT; axis = @(0, 1, 0); degrees = 45 } | Out-Null
    $expect.ZB_S2_PARENT = @{ pos = @($P[0], $P[1], ($P[2] + 300)); parent = ''; ops = @(@(@(0, 1, 0), 45)) }
    $ids.CHILD = Add-Vob 'zCVob' 'ZB_S2_CHILD' @(($P[0] + 100), $P[1], ($P[2] + 300)) $ids.PARENT $null
    $expect.ZB_S2_CHILD = @{ pos = @(($P[0] + 100), $P[1], ($P[2] + 300)); parent = 'ZB_S2_PARENT'; rot = $null }

    # 3. Przepiecie: obiekt najpierw bez rodzica, potem do ZB_S2_PARENT; pozycja swiata ma zostac
    $ids.ORPHAN = Add-Vob 'zCVob' 'ZB_S2_ORPHAN' @($P[0], $P[1], ($P[2] + 600)) $null $null
    Invoke-Offline $Client 'reparent_object' @{ session = $s; id = $ids.ORPHAN; new_parent_id = $ids.PARENT } | Out-Null
    $expect.ZB_S2_ORPHAN = @{ pos = @($P[0], $P[1], ($P[2] + 600)); parent = 'ZB_S2_PARENT'; rot = $null }

    # 4. Kopia poddrzewa: korzen z dzieckiem; kopia przesunieta o (0,0,-150); obie nazwy zmieniane po kopiowaniu
    $ids.TREE = Add-Vob 'zCVob' 'ZB_S2_TREE' @(($P[0] + 300), $P[1], ($P[2] + 300)) $null $null
    $ids.TREE_KID = Add-Vob 'zCVob' 'ZB_S2_TREE_KID' @(($P[0] + 300), $P[1], ($P[2] + 400)) $ids.TREE $null
    $dup = Invoke-Offline $Client 'duplicate_object' @{ session = $s; id = $ids.TREE; offset = @(0, 0, -150) }
    $dupRoot = [string]$dup.id
    $kidCopies = @((Invoke-Offline $Client 'find_vobs' @{ session = $s; name_contains = 'ZB_S2_TREE_KID'; limit = 10 }).objects)
    $kidCopy = $kidCopies | Where-Object { [string]$_.id -ne $ids.TREE_KID } | Select-Object -First 1
    if (-not $kidCopy) { throw 'Brak kopii dziecka po duplicate_object' }
    Invoke-Offline $Client 'set_property' @{ session = $s; id = $dupRoot; field = 'name'; value = 'ZB_S2_TREE_COPY' } | Out-Null
    Invoke-Offline $Client 'set_property' @{ session = $s; id = [string]$kidCopy.id; field = 'name'; value = 'ZB_S2_TREE_KID_COPY' } | Out-Null
    $expect.ZB_S2_TREE_COPY = @{ pos = @(($P[0] + 300), $P[1], ($P[2] + 150)); parent = '' }
    $expect.ZB_S2_TREE_KID_COPY = @{ pos = @(($P[0] + 300), $P[1], ($P[2] + 250)); parent = 'ZB_S2_TREE_COPY' }
    $expect.ZB_S2_TREE = @{ pos = @(($P[0] + 300), $P[1], ($P[2] + 300)); parent = '' }
    $expect.ZB_S2_TREE_KID = @{ pos = @(($P[0] + 300), $P[1], ($P[2] + 400)); parent = 'ZB_S2_TREE' }

    # 5. Swiatlo i dzwiek (wlasciwosci klasy przy dodawaniu)
    $ids.LIGHT = Add-Vob 'zCVobLight' 'ZB_S2_LIGHT' @($P[0], $P[1], ($P[2] + 900)) $null @{ range = 777.0 }
    $expect.ZB_S2_LIGHT = @{ pos = @($P[0], $P[1], ($P[2] + 900)); light_range = 777.0 }
    $ids.SOUND = Add-Vob 'zCVobSound' 'ZB_S2_SOUND' @($P[0], $P[1], ($P[2] + 1200)) $null @{ sound_name = 'ZB_S2_TEST.WAV'; radius = 555.0; initially_playing = $false }
    $expect.ZB_S2_SOUND = @{ pos = @($P[0], $P[1], ($P[2] + 1200)); sound_name = 'ZB_S2_TEST.WAV'; sound_radius = 555.0 }

    # 6. Partia 2: mover, wyzwalacz, kamera sekwencyjna, obiekt interaktywny
    $ids.MOVER = Add-Vob 'zCMover' 'ZB_S2_MOVER' @(($P[0] + 600), $P[1], ($P[2] + 900)) $null @{ stay_open_time_sec = 4.5 }
    $expect.ZB_S2_MOVER = @{ pos = @(($P[0] + 600), $P[1], ($P[2] + 900)); fields = @{ 'mover.stay_open_time_sec' = 4.5 } }
    $ids.TRIG = Add-Vob 'zCTrigger' 'ZB_S2_TRIG' @(($P[0] + 600), $P[1], ($P[2] + 1000)) $null @{ target = 'ZB_S2_MOVER'; max_activation_count = 3; retrigger_delay_sec = 2.5; fire_delay_sec = 1.25 }
    $expect.ZB_S2_TRIG = @{ pos = @(($P[0] + 600), $P[1], ($P[2] + 1000)); fields = @{ 'trigger.target' = 'ZB_S2_MOVER'; 'trigger.max_activation_count' = 3; 'trigger.retrigger_delay_sec' = 2.5; 'trigger.fire_delay_sec' = 1.25 } }
    $ids.CAM = Add-Vob 'zCCSCamera' 'ZB_S2_CAM' @(($P[0] + 600), $P[1], ($P[2] + 1100)) $null @{ total_duration = 12.5; auto_focus_vob = 'ZB_S2_ROT_ID' }
    $expect.ZB_S2_CAM = @{ pos = @(($P[0] + 600), $P[1], ($P[2] + 1100)); fields = @{ 'cutscene_camera.total_duration' = 12.5; 'cutscene_camera.auto_focus_vob' = 'ZB_S2_ROT_ID' } }
    $ids.MOB = Add-Vob 'oCMobInter' 'ZB_S2_MOB' @(($P[0] + 600), $P[1], ($P[2] + 1200)) $null @{ condition_function = 'ZB_S2_COND'; on_state_change_function = 'ZB_S2_ONSTATE'; item = 'ZB_S2_ITEM' }
    $expect.ZB_S2_MOB = @{ pos = @(($P[0] + 600), $P[1], ($P[2] + 1200)); fields = @{ 'interactive.condition_function' = 'ZB_S2_COND'; 'interactive.on_state_change_function' = 'ZB_S2_ONSTATE'; 'interactive.item' = 'ZB_S2_ITEM' } }

    # Rotacje oczekiwane (liczone offline) zapisane do porownania
    $rotOut = @{}
    foreach ($nm in @('ZB_S2_ROT_ID','ZB_S2_ROT_Y90','ZB_S2_ROT_MIX','ZB_S2_PARENT','ZB_S2_CHILD','ZB_S2_ORPHAN','ZB_S2_LIGHT','ZB_S2_SOUND','ZB_S2_TREE','ZB_S2_TREE_KID')) {
        $key = $nm -replace '^ZB_S2_',''
        $id = $ids[$key]
        $g = Invoke-Offline $Client 'get_object' @{ session = $s; id = $id }
        $rotOut[$nm] = @{ id = $id; position = @($g.position); rotation = @($g.rotation) }
    }
    $rotOut['ZB_S2_TREE_COPY'] = @{ id = $dupRoot; position = @((Invoke-Offline $Client 'get_object' @{ session = $s; id = $dupRoot }).position) }

    Invoke-Offline $Client 'commit_edit' @{ session = $s } | Out-Null
    $out = Join-Path $saveDir "NEWWORLD_S2_$stamp.ZEN"
    $save = Invoke-Offline $Client 'save_experimental' @{
        session = $s; output = $out; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe'
    }

    # Ponowny odczyt zapisu w nowej sesji
    $r = Invoke-Offline $Client 'open_world' @{ path = $out }
    $back = @{}
    foreach ($item in @((Invoke-Offline $Client 'find_vobs' @{ session = $r.session; name_contains = 'ZB_S2_'; limit = 200 }).objects)) {
        $back[[string]$item.name] = $item
    }
    $reread = @{}
    foreach ($nm in $back.Keys) {
        $g = Invoke-Offline $Client 'get_object' @{ session = $r.session; id = [string]$back[$nm].id }
        $reread[$nm] = @{ position = @($g.position); rotation = @($g.rotation) }
    }
    return [pscustomobject]@{ output = $out; mesh_preserved = [bool]$save.mesh_preserved
                              differences = [int]$save.verification.differences
                              expect = $expect; set = $rotOut; reread = $reread; names = @($back.Keys) }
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
    Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
    Copy-Item -LiteralPath $Offline.output -Destination (Join-Path $gameRoot "_work\Data\Worlds\$engineWorld") -Force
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

        foreach ($nm in $Offline.expect.Keys) {
            $measured[$nm] = Send-EngineCommand $gameProc ("vob_info " + $nm) $RunDir
        }
    }
    finally {
        if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $RunDir 'native.log') -Force }
    }
    return [pscustomobject]@{ checks = $checks; measured = $measured }
}

# Dopasowanie konwencji: czy wektory silnika (prawy, gorny, przedni) to wiersze czy kolumny macierzy zapisanej offline.
function Test-Convention {
    param([hashtable]$Objects, [string]$Kind)
    $fails = @()
    $count = 0
    foreach ($nm in $Objects.Keys) {
        $rec = $Objects[$nm]
        if (-not $rec.rotated) { continue }
        $count++
        $r = [double[]]$rec.rotation
        for ($k = 0; $k -lt 3; $k++) {
            $vec = if ($Kind -eq 'rows') { Get-RowVec $r $k } else { Get-ColVec $r $k }
            $eng = [double[]]$rec.engine_axes[$k]
            if ((Get-Dist3 $vec $eng) -gt $VecTolerance) { $fails += "$nm axis$k" }
        }
    }
    return [pscustomobject]@{ kind = $Kind; rotated_objects = $count; mismatches = @($fails) }
}

# ---------- glowna czesc ----------
$client = New-OfflineClient -Root $root
try {
    $off = Invoke-OfflinePhase -Client $client
}
finally { $client.Close() }

$offChecks = New-Object System.Collections.ArrayList
Write-Check $offChecks 'save_mesh_preserved' ([bool]$off.mesh_preserved) 'zmiana obiektow nie dotyka siatki'
Write-Check $offChecks 'save_verification_clean' ([int]$off.differences -eq 0) ("differences=$($off.differences)")
$validator = Join-Path $root 'scripts\validate\binsafe_validate.py'
$vjson = & (Join-Path $root 'build\tools\python\python.exe') $validator $off.output --json | Out-String
$vres = $vjson | ConvertFrom-Json
Write-Check $offChecks 'binsafe_validator' ([bool]$vres.ok) ("errors=$(@($vres.errors).Count)")
foreach ($nm in $off.expect.Keys) {
    $rb = $off.reread[$nm]
    if (-not $rb) { Write-Check $offChecks ("reread_" + $nm) $false 'brak w zapisie'; continue }
    $e = $off.expect[$nm]
    $d = Get-Dist3 @([double[]]$rb.position) @([double[]]$e.pos)
    Write-Check $offChecks ("reread_pos_" + $nm) ([bool]($d -le 0.001)) ("max_abs_diff=$([math]::Round($d,6))")
}

# Obiekty do porownania w silniku. Kazdy: oczekiwana pozycja swiata, oczekiwana rodzic, rotacja offline.
$objects = @{}
foreach ($nm in $off.expect.Keys) {
    $e = $off.expect[$nm]
    $rb = $off.reread[$nm]
    $rot = if ($rb) { [double[]]$rb.rotation } else { @(1,0,0,0,1,0,0,0,1) }
    $isRot = -not ($rot[0] -eq 1 -and $rot[4] -eq 1 -and $rot[8] -eq 1 -and $rot[1] -eq 0 -and $rot[2] -eq 0 -and $rot[3] -eq 0 -and $rot[5] -eq 0 -and $rot[6] -eq 0 -and $rot[7] -eq 0)
    $fields = @{}
    if ($null -ne (Get-Field $e 'parent')) { $fields['parent'] = [string]$e.parent }
    if ($null -ne (Get-Field $e 'light_range')) { $fields['light.range'] = [double]$e.light_range }
    if ($null -ne (Get-Field $e 'sound_name')) { $fields['sound.name'] = [string]$e.sound_name; $fields['sound.radius'] = [double]$e.sound_radius }
    if ($null -ne (Get-Field $e 'fields')) { foreach ($k in $e.fields.Keys) { $fields[$k] = $e.fields[$k] } }
    $objects[$nm] = @{ pos = $e.pos; fields = $fields; rotation = $rot; rotated = $isRot }
}

$eng = Invoke-EnginePhase -Offline $off -RunDir $outRoot
$engChecks = $eng.checks
$engAxes = @{}
foreach ($nm in $objects.Keys) {
    $m = $eng.measured[$nm]
    $o = $objects[$nm]
    if (-not $m -or -not $m.found) { Write-Check $engChecks ("found_" + $nm) $false 'vob_info nie znalazl obiektu'; continue }
    Write-Check $engChecks ("found_" + $nm) $true ''
    $ep = [double[]]@($m.pos)
    $dpos = Get-Dist3 $ep @([double[]]$o.pos)
    Write-Check $engChecks ("pos_" + $nm) ([bool]($dpos -le $PosTolerance)) ("engine=[{0}] set=[{1}] max_diff={2}" -f ($ep -join ','), ((@($o.pos)) -join ','), [math]::Round($dpos,5))
    $objects[$nm].engine_axes = @(@($m.right), @($m.up), @($m.at))
    foreach ($path in $o.fields.Keys) {
        $expVal = $o.fields[$path]
        $engVal = Get-Path $m $path
        if ($expVal -is [string]) {
            $ok = ([string]$engVal -eq $expVal)
        } else {
            $ok = ($null -ne $engVal) -and ([math]::Abs([double]$engVal - [double]$expVal) -le 0.01)
        }
        Write-Check $engChecks ("field_" + $path + "_" + $nm) $ok ("engine='$engVal' expected='$expVal'")
    }
}

# Konwencja orientacji: wybor z obiektow obroconych (test wymaga, by jedna konwencja pasowala do wszystkich).
$conv = @()
$conv += Test-Convention $objects 'rows'
$conv += Test-Convention $objects 'cols'
$bestConv = $conv | Sort-Object { @($_.mismatches).Count } | Select-Object -First 1
Write-Check $engChecks 'orientation_convention' ([bool](@($bestConv.mismatches).Count -eq 0 -and $bestConv.rotated_objects -ge 2)) ("best=$($bestConv.kind) rotated=$($bestConv.rotated_objects) mismatches=$((@($bestConv.mismatches)) -join ';')")

$all = @($offChecks) + @($engChecks)
$failed = @($all | Where-Object { -not $_.passed })
$result = [pscustomobject]@{
    run = $stamp; save = $off.output; passed = ($failed.Count -eq 0)
    checks = $all; orientation = $conv; measured = $eng.measured; expected = $objects
}
$result | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host ("Wynik: {0}; {1}" -f $(if ($result.passed) { 'WSZYSTKIE PASS' } else { 'BLAD' }), (Join-Path $outRoot 'result.json'))
