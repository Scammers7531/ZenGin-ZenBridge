# Etap 3 / B6 (NPC): w NEWWORLD dodaje VOb oCNpc (eksperymentalna klasa add_object), zapisuje offline,
# otwiera w nowym procesie Gothica i sprawdza vob_info (klasa, pozycja) oraz czy gra dalej odpowiada.
# Wynik: build\npc\<znacznik>\result.json. Test nie dowodzi zachowania NPC w grze (AI, animacje) — tylko zapis i odczyt.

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
$outRoot = Join-Path $root "build\npc\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\npc\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }

$npcName = 'ZB_NPC_TEST'
$npcPos = @(84700.0, 5451.5, 33300.0)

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

$client = New-OfflineClient -Root $root
$res = [ordered]@{ offline = [ordered]@{}; save = [ordered]@{}; engine = [ordered]@{}; checks = [ordered]@{} }
$savePath = Join-Path $saveDir 'NEWWORLD_NPC.ZEN'
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    $add = Invoke-Offline $client 'add_object' @{ session = $s; type = 'oCNpc'; name = $npcName; position = $npcPos }
    $res.offline.add_ok = [bool]$add.id
    $res.offline.add_id = $add.id
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $savePath; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    $res.save = [ordered]@{ path = $savePath; differences = [int]$save.verification.differences; mesh_preserved = [bool]$save.mesh_preserved }
    $s2 = (Invoke-Offline $client 'open_world' @{ path = $savePath }).session
    $hit = $null
    foreach ($o in @((Invoke-Offline $client 'find_vobs' @{ session = $s2; name_contains = $npcName; limit = 20 }).objects)) { if ($o.name -eq $npcName) { $hit = $o; break } }
    $res.offline.after_save = if ($hit) { [ordered]@{ type = [string]$hit.type; position = @($hit.position | ForEach-Object { [double]$_ }) } } else { $null }
} finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }

Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
Copy-Item -LiteralPath $savePath -Destination (Join-Path $gameRoot '_work\Data\Worlds\S3_NPC.ZEN') -Force
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    try {
        $op = Send-Engine $gp 'open S3_NPC.ZEN' $CommandTimeoutSec
        $res.engine.open_ok = [bool]$op.ok
        Send-Engine $gp 'suppress_menu on' | Out-Null
        $res.engine.npc = Send-Engine $gp "vob_info $npcName"
        $res.engine.alive_after_open = [bool](Send-Engine $gp 'ping' 60).ok
    } catch {
        $res.engine.open_error = $_.Exception.Message
        $res.engine.exited_during_load = [bool]$gp.HasExited
        $res.engine.alive_after_open = $false
    }
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}

$n = $res.engine['npc']
if (-not $n) { $n = [pscustomobject]@{ found = $false; class = ''; pos = $null } }
if (-not $n) { $n = [pscustomobject]@{ found = $false } }
$res.checks.save_no_differences = [ordered]@{ match = ([int]$res.save.differences -eq 0) }
$res.checks.offline_after_save_found = [ordered]@{ match = [bool]$res.offline.after_save }
$res.checks.engine_found = [ordered]@{ match = [bool]$n.found }
$res.checks.engine_class_npc = [ordered]@{ expected = 'oCNpc'; engine = [string]$n.class; match = ([string]$n.class -eq 'oCNpc') }
$res.checks.engine_position = [ordered]@{ expected = $npcPos; engine = @($n.pos | ForEach-Object { [double]$_ }); match = ($n.pos -and [math]::Abs([double]$n.pos[0] - $npcPos[0]) -lt 0.01 -and [math]::Abs([double]$n.pos[2] - $npcPos[2]) -lt 0.01) }
$res.checks.engine_alive = [ordered]@{ match = [bool]$res.engine.alive_after_open }
$allMatch = $true
foreach ($k in @($res.checks.Keys)) { if (-not $res.checks[$k].match) { $allMatch = $false } }
$res.checks.all_match = $allMatch
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
