# Etap 3 (cykl edycji): dodanie VOba, przesuniecie, usuniecie istniejacego VOba i dodanie waypointu,
# zapis offline, potem ponowne otwarcie w oryginalnym silniku (nowy proces Gothica) i sprawdzenie kazdej zmiany.
# Usuwany obiekt: ITPO_HEALTH_01 (vob:1086). Dodawany: ZB_CYC_ADD (zCVob), waypoint: ZB_WP_CYC.
#
# Wynik: build\stage3-cycle\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
. (Join-Path $root 'scripts\native\NativeHarnessGuards.ps1')
$gameRoot = Join-Path $root 'sandbox\native-regression\game'
$system = Join-Path $gameRoot 'System'
$exe = Join-Path $system 'Gothic2.exe'
$cmdFile = Join-Path $system 'zenbridge-command.txt'
$cmdTmp = Join-Path $system 'zenbridge-command.tmp'
$respFile = Join-Path $system 'zenbridge-response.json'
$logFile = Join-Path $system 'zenbridge-native.log'
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$sourcePath = Join-Path $root $Source
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\stage3-cycle\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\stage3-cycle\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }

$addPos = @(30100.0, 5260.0, -15600.0)
$addMovedPos = @(30120.0, 5260.0, -15620.0)
$wpPos = @(30100.0, 5260.0, -15600.0)
$removeId = 'vob:1086'
$removeName = 'ITPO_HEALTH_01'
$removedPos = @(30408.40234375, 5275.044921875, -15381.919921875)   # pozycja vob:1086 w zrodle

function Send-Engine {
    param($GameProc, [string]$Cmd, [int]$TimeoutSec = $CommandTimeoutSec)
    if (Test-Path -LiteralPath $respFile) { Remove-Item -LiteralPath $respFile -Force }
    [IO.File]::WriteAllText($cmdTmp, $Cmd, (New-Object Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $cmdTmp -Destination $cmdFile -Force
    $cmdName = ($Cmd -split ' ')[0]
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-Path -LiteralPath $respFile) {
            $text = [IO.File]::ReadAllText($respFile)
            if ($text.Length -gt 0) { try { $obj = $text | ConvertFrom-Json } catch { $obj = $null }; if ($obj -and $obj.command -eq $cmdName) { return $obj } }
        }
        if ($GameProc.HasExited) { throw "Gra zakonczyla dzialanie podczas: $Cmd" }
        [void](Close-GameModalDialogs -ProcessId $GameProc.Id -Context $Cmd)
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd'"
}

# ---------- edycja i zapis offline ----------
$client = New-OfflineClient -Root $root
$res = [ordered]@{ edits = [ordered]@{}; engine = [ordered]@{}; checks = [ordered]@{} }
$savePath = Join-Path $saveDir 'NEWWORLD_CYCLE.ZEN'
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    $add = Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = 'ZB_CYC_ADD'; position = $addPos }
    $addId = [string]$add.id
    $res.edits.added = [ordered]@{ id = $addId; position = $addPos }
    Invoke-Offline $client 'move_object' @{ session = $s; id = $addId; position = $addMovedPos } | Out-Null
    $res.edits.moved_to = $addMovedPos
    $wp = Invoke-Offline $client 'add_waypoint' @{ session = $s; name = 'ZB_WP_CYC'; position = $wpPos }
    $res.edits.waypoint = [ordered]@{ name = 'ZB_WP_CYC'; result = $wp }
    $rem = Invoke-Offline $client 'remove_object' @{ session = $s; id = $removeId; recursive = $false }
    $res.edits.removed = [ordered]@{ id = $removeId; name = $removeName; result = $rem }
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $savePath; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    $res.save = [ordered]@{ path = $savePath; differences = [int]$save.verification.differences; mesh_preserved = [bool]$save.mesh_preserved }
    # odczyt offline po zapisie
    $s2 = (Invoke-Offline $client 'open_world' @{ path = $savePath }).session
    # ID z sesji edycji nie przezywa zapisu (A2): szukamy po nazwie.
    $found = $null
    foreach ($o in @((Invoke-Offline $client 'find_vobs' @{ session = $s2; name_contains = 'ZB_CYC_ADD'; limit = 50 }).objects)) {
        if ($o.name -eq 'ZB_CYC_ADD') { $found = $o; break }
    }
    # Usuniety obiekt: liczba VObow o tej nazwie przed/po oraz brak obiektu o jego pozycji (ID nie przezywa zapisu, A2).
    $countSrc = 0; $countSave = 0; $atRemovedPos = 0
    $srcSess = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    foreach ($pair in @(@{ sess = $srcSess; key = 'src' }, @{ sess = $s2; key = 'save' })) {
        $off = 0
        while ($true) {
            $page = @((Invoke-Offline $client 'find_vobs' @{ session = $pair.sess; name_contains = $removeName; limit = 1000; offset = $off }).objects)
            foreach ($o in $page) {
                if ($o.name -ne $removeName) { continue }
                if ($pair.key -eq 'src') { $countSrc++ } else {
                    $countSave++
                    $p = @($o.position)
                    if ([math]::Abs([double]$p[0] - $removedPos[0]) -lt 0.01 -and [math]::Abs([double]$p[1] - $removedPos[1]) -lt 0.01 -and [math]::Abs([double]$p[2] - $removedPos[2]) -lt 0.01) { $atRemovedPos++ }
                }
            }
            if ($page.Count -lt 1000) { break }; $off += 1000
        }
    }
    $res.offline_after_save = [ordered]@{
        id_in_edit = $addId
        added_found_after_reopen = [bool]$found
        added_position = if ($found) { @($found.position) } else { $null }
        removed_name_count_src = $countSrc
        removed_name_count_save = $countSave
        object_at_removed_position_save = $atRemovedPos
    }
}
finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }

# ---------- jedno uruchomienie Gothica (ponowne otwarcie) ----------
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
$engineWorld = 'S3_CYCLE.ZEN'
Copy-Item -LiteralPath $savePath -Destination (Join-Path $gameRoot "_work\Data\Worlds\$engineWorld") -Force
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) {
        try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 }
    }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Engine $gp "open $engineWorld" $CommandTimeoutSec
    $res.engine.open_ok = [bool]$op.ok
    Send-Engine $gp 'suppress_menu on' | Out-Null
    $res.engine.added = Send-Engine $gp 'vob_info ZB_CYC_ADD'
    $res.engine.waypoint = Send-Engine $gp 'waypoint_info ZB_WP_CYC'
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}

# ---------- werdykty ----------
$a = $res.engine.added; $w = $res.engine.waypoint
$off = $res.offline_after_save
$res.checks.added_found = [ordered]@{ expected = $true; engine = [bool]$a.found; match = ([bool]$a.found -eq $true) }
$res.checks.added_position = [ordered]@{ expected = $addMovedPos; engine = $a.pos; match = $false }
if ($a.pos) { $bad = @(@(0,1,2) | ForEach-Object { [math]::Abs([double]$a.pos[$_] - $addMovedPos[$_]) -lt 0.01 } | Where-Object { -not $_ })
    $res.checks.added_position.match = ($bad.Count -eq 0) }
$res.checks.removed_offline = [ordered]@{ expected_count_diff = -1; count_diff = ($off.removed_name_count_save - $off.removed_name_count_src); object_at_removed_position = $off.object_at_removed_position_save; match = (($off.removed_name_count_save - $off.removed_name_count_src) -eq -1 -and $off.object_at_removed_position_save -eq 0) }
$res.checks.added_offline = [ordered]@{ expected = $true; found_after_reopen = [bool]$off.added_found_after_reopen; match = [bool]$off.added_found_after_reopen }
$res.checks.waypoint_found = [ordered]@{ expected = $true; engine = [bool]$w.found; pos = $w.pos; match = ([bool]$w.found -eq $true) }
$res.checks.all_match = -not (@($res.checks.Values | Where-Object { -not $_.match }).Count)

$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
