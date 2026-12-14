# Etap 2, punkty 4-5 (natywna weryfikacja odczytu): wartosci zapisane offline dla triggera, dzwieku i kontrolera PFX
# sa odczytywane przez silnik po ponownym otwarciu zapisu. Jeden zapis NEWWORLD, jedno uruchomienie Gothica.
#
# Zapisane offline (zmiana wzgledem zrodla):
#   zCTrigger EVT_ADDON_TROLLPORTAL_MASTER_01 (vob:1498): fire_delay_sec = 2.75, retrigger_delay_sec = 4.5
#   zCVobSound OW_CROW (vob:38): radius = 1234.5, volume = 0.37
#   zCPFXController EVT_ADDON_TROLLPORTAL_PFX_CONTROLLER_EDGES_01 (vob:1505): kill_when_done = przeciwna wartosc
# Odczyt w silniku: trigger_state, sound_state, pfx_state (pola stanu). zCMover EVT_XARDAS_SECRET_01 (vob:1197):
# tylko odczyt mover_state (brak pola predkosci w list_properties, werdykt nie jest mozliwy).
#
# Wynik: build\points45\<znacznik>\result.json. Uzycie: scripts\native\Invoke-Points45NativeTest.ps1

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [int]$StartTimeoutSec = 900,
    # Opcjonalnie: istniejacy zapis do odczytu w silniku (bez nowego zapisu offline); werdykty pominiete.
    [string]$WorldFile = '',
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
$outRoot = Join-Path $root "build\points45\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\points45\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }

$expect = [ordered]@{
    trigger = [ordered]@{ name = 'EVT_ADDON_TROLLPORTAL_MASTER_01'; id = 'vob:1498'; fire_delay_sec = 2.75; retrigger_delay_sec = 4.5 }
    sound   = [ordered]@{ name = 'OW_CROW'; id = 'vob:38'; radius = 1234.5; volume = 0.37 }
    pfx     = [ordered]@{ name = 'EVT_ADDON_TROLLPORTAL_PFX_CONTROLLER_EDGES_01'; id = 'vob:1505'; kill_when_done = $null }
}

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
            if ($text.Length -gt 0) {
                try { $obj = $text | ConvertFrom-Json } catch { $obj = $null }
                if ($obj -and $obj.command -eq $cmdName) { return $obj }
            }
        }
        if ($GameProc.HasExited) { throw "Gra zakonczyla dzialanie podczas: $Cmd" }
        if (@(Get-GameModalDialogs -ProcessId $GameProc.Id).Count -gt 0) { throw "Okno modalne blokuje gre podczas '$Cmd'" }
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd'"
}

# ---------- zapis offline ----------
$client = New-OfflineClient -Root $root
$res = [ordered]@{ expect = $expect; offline = [ordered]@{}; engine = [ordered]@{}; checks = [ordered]@{} }
$savePath = Join-Path $saveDir 'NEWWORLD_P45.ZEN'
if ($WorldFile) { $savePath = (Resolve-Path (Join-Path $root $WorldFile)).Path; $res.offline.save = [ordered]@{ path = $savePath; note = 'existing file, no offline write' } } else {
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    $res.offline.before = [ordered]@{
        trigger_fire = (Invoke-Offline $client 'get_object' @{ session = $s; id = $expect.trigger.id }).properties
    }
    $pfxOrig = (Invoke-Offline $client 'list_properties' @{ session = $s; id = $expect.pfx.id }).properties
    $kwd = @($pfxOrig | Where-Object { $_.name -eq 'kill_when_done' })[0]
    $expect.pfx.kill_when_done = -not [bool]$kwd.value
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    Invoke-Offline $client 'set_property' @{ session = $s; id = $expect.trigger.id; field = 'fire_delay_sec'; value = $expect.trigger.fire_delay_sec } | Out-Null
    Invoke-Offline $client 'set_property' @{ session = $s; id = $expect.trigger.id; field = 'retrigger_delay_sec'; value = $expect.trigger.retrigger_delay_sec } | Out-Null
    Invoke-Offline $client 'set_property' @{ session = $s; id = $expect.sound.id; field = 'radius'; value = $expect.sound.radius } | Out-Null
    Invoke-Offline $client 'set_property' @{ session = $s; id = $expect.sound.id; field = 'volume'; value = $expect.sound.volume } | Out-Null
    Invoke-Offline $client 'set_property' @{ session = $s; id = $expect.pfx.id; field = 'kill_when_done'; value = $expect.pfx.kill_when_done } | Out-Null
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $savePath; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    $res.offline.save = [ordered]@{ path = $savePath; differences = [int]$save.verification.differences; mesh_preserved = [bool]$save.mesh_preserved }
}
finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }
}

# ---------- jedno uruchomienie Gothica ----------
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
$engineWorld = 'S3_P45.ZEN'
Copy-Item -LiteralPath $savePath -Destination (Join-Path $gameRoot "_work\Data\Worlds\$engineWorld") -Force
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) {
        try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw }; Start-Sleep -Seconds 3 }
    }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Engine $gp "open $engineWorld" $CommandTimeoutSec
    $res.engine.open_ok = [bool]$op.ok
    Send-Engine $gp 'suppress_menu on' | Out-Null
    $res.engine.trigger = Send-Engine $gp "trigger_state $($expect.trigger.name)"
    $res.engine.sound = Send-Engine $gp "sound_state $($expect.sound.name)"
    $res.engine.pfx = Send-Engine $gp "pfx_state $($expect.pfx.name)"
    $res.engine.mover = Send-Engine $gp 'mover_state EVT_XARDAS_SECRET_01'
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}

# ---------- werdykty ----------
function Same($a, $b) { if ($null -eq $a -or $null -eq $b) { return $false }; return [math]::Abs([double]$a - [double]$b) -lt 0.01 }
$t = $res.engine.trigger; $so = $res.engine.sound; $pf = $res.engine.pfx
if (-not $WorldFile) {
$res.checks.trigger_fire_delay = [ordered]@{ offline = $expect.trigger.fire_delay_sec; engine = $t.fire_delay_sec; match = (Same $expect.trigger.fire_delay_sec $t.fire_delay_sec) }
$res.checks.trigger_retrigger = [ordered]@{ offline = $expect.trigger.retrigger_delay_sec; engine = $t.retrigger_wait_sec; match = (Same $expect.trigger.retrigger_delay_sec $t.retrigger_wait_sec) }
$res.checks.sound_radius = [ordered]@{ offline = $expect.sound.radius; engine = $so.radius; match = (Same $expect.sound.radius $so.radius) }
$res.checks.sound_volume = [ordered]@{ offline = $expect.sound.volume; engine = $so.volume; match = (Same $expect.sound.volume $so.volume) }
$res.checks.pfx_kill_when_done = [ordered]@{ offline = $expect.pfx.kill_when_done; engine = $pf.kill_when_done; match = ([bool]$expect.pfx.kill_when_done -eq [bool]$pf.kill_when_done) }
$res.checks.all_match = -not (@($res.checks.Values | Where-Object { -not $_.match }).Count)
}

$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
