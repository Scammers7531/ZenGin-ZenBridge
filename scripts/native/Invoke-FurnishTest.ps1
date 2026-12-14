# Etap 3, punkt 3 celu (urzadzanie lokacji): w NEWWORLD (Khorinis) dodaje skrzynie z realnym modelem
# CHESTBIG_NW_RICH_LOCKED.MDS i swiatlo (zCVobLight) obok siebie, zapis offline, ponowne otwarcie w nowym
# procesie Gothica i odczyt vob_info (klasa, model, pozycja, swiatlo). Wynik: build\furnish\<znacznik>\result.json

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
$outRoot = Join-Path $root "build\furnish\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\furnish\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }

$chestName = 'ZB_FURN_CHEST'; $chestVisual = 'CHESTBIG_NW_RICH_LOCKED.MDS'; $chestPos = @(84900.0, 5451.5, 33420.0)
$lightName = 'ZB_FURN_LIGHT'; $lightPos = @(84900.0, 5480.0, 33420.0)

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
$res = [ordered]@{ engine = [ordered]@{}; checks = [ordered]@{} }
$savePath = Join-Path $saveDir 'NEWWORLD_FURN.ZEN'
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = $chestName; position = $chestPos; visual = $chestVisual } | Out-Null
    Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVobLight'; name = $lightName; position = $lightPos } | Out-Null
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $savePath; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    $res.save = [ordered]@{ path = $savePath; differences = [int]$save.verification.differences; mesh_preserved = [bool]$save.mesh_preserved }
    $s2 = (Invoke-Offline $client 'open_world' @{ path = $savePath }).session
    $off = [ordered]@{}
    foreach ($n in @($chestName, $lightName)) {
        $hit = $null
        foreach ($o in @((Invoke-Offline $client 'find_vobs' @{ session = $s2; name_contains = $n; limit = 20 }).objects)) { if ($o.name -eq $n) { $hit = $o; break } }
        $off[$n] = if ($hit) { [ordered]@{ type = [string]$hit.type; position = @($hit.position | ForEach-Object { [double]$_ }) } } else { $null }
    }
    $res.offline_after_save = $off
} finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }

Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
Copy-Item -LiteralPath $savePath -Destination (Join-Path $gameRoot '_work\Data\Worlds\S3_FURN.ZEN') -Force
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Engine $gp 'open S3_FURN.ZEN' $CommandTimeoutSec
    $res.engine.open_ok = [bool]$op.ok
    Send-Engine $gp 'suppress_menu on' | Out-Null
    $res.engine.chest = Send-Engine $gp "vob_info $chestName"
    $res.engine.light = Send-Engine $gp "vob_info $lightName"
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}

$c = $res.engine.chest; $l = $res.engine.light
$res.checks.chest_found = [ordered]@{ match = [bool]$c.found }
$res.checks.chest_visual = [ordered]@{ expected = $chestVisual; engine = [string]$c.visual; match = ([string]$c.visual -eq $chestVisual) }
$res.checks.chest_position = [ordered]@{ expected = $chestPos; engine = @($c.pos | ForEach-Object { [double]$_ }); match = ($c.pos -and [math]::Abs([double]$c.pos[0] - $chestPos[0]) -lt 0.01 -and [math]::Abs([double]$c.pos[2] - $chestPos[2]) -lt 0.01) }
$res.checks.light_found = [ordered]@{ match = [bool]$l.found }
$res.checks.light_class = [ordered]@{ expected = 'zCVobLight'; engine = [string]$l.class; match = ([string]$l.class -eq 'zCVobLight') }
$res.checks.light_has_light_data = [ordered]@{ match = [bool]$l.light }
$allMatch = $true
foreach ($k in @($res.checks.Keys)) { if (-not $res.checks[$k].match) { $allMatch = $false } }
$res.checks.all_match = $allMatch
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
