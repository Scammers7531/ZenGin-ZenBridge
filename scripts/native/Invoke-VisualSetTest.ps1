# Etap 3 (zmiana modelu istniejacego obiektu): dodanie VOba z wizualizacja ITPO_HEALTH_01.3DS, potem zmiana
# wizualizacji przez set_property (visual) na CHESTBIG_NW_RICH_LOCKED.MDS, zapis offline, ponowne otwarcie
# w nowym procesie Gothica i odczyt wizualizacji przez vob_info (pole "visual").
# Wynik: build\visual-change\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$Visual = 'ITPO_HEALTH_01.3DS',
    [string]$NewVisual = 'CHESTBIG_NW_RICH_LOCKED.MDS',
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
$outRoot = Join-Path $root "build\visual-change\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\visual-change\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }
$pos = @(30140.0, 5260.0, -15640.0)
$name = 'ZB_VIS_ADD'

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
$res = [ordered]@{ visual_initial = $Visual; visual_requested = $NewVisual; engine = [ordered]@{}; checks = [ordered]@{} }
$savePath = Join-Path $saveDir 'NEWWORLD_VIS.ZEN'
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    $add = Invoke-Offline $client 'add_object' @{ session = $s; type = 'zCVob'; name = $name; position = $pos; visual = $Visual }
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $oid = [string]$add.id
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    Invoke-Offline $client 'set_property' @{ session = $s; id = $oid; field = 'visual'; value = $NewVisual } | Out-Null
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $savePath; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    $res.save = [ordered]@{ path = $savePath; differences = [int]$save.verification.differences; mesh_preserved = [bool]$save.mesh_preserved }
    $s2 = (Invoke-Offline $client 'open_world' @{ path = $savePath }).session
    $offVis = $null
    foreach ($o in @((Invoke-Offline $client 'find_vobs' @{ session = $s2; name_contains = $name; limit = 20 }).objects)) { if ($o.name -eq $name) { $offVis = $o; break } }
    $res.offline_after_save = [ordered]@{ found = [bool]$offVis; visual = if ($offVis) { [string]$offVis.visual } else { $null } }
} finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }

Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
Copy-Item -LiteralPath $savePath -Destination (Join-Path $gameRoot '_work\Data\Worlds\S3_VIS.ZEN') -Force
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Engine $gp 'open S3_VIS.ZEN' $CommandTimeoutSec
    $res.engine.open_ok = [bool]$op.ok
    Send-Engine $gp 'suppress_menu on' | Out-Null
    $res.engine.vob = Send-Engine $gp "vob_info $name"
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}

$v = $res.engine.vob
$res.checks.visual_engine = [ordered]@{ expected = $NewVisual; engine = [string]$v.visual; show_visual = $v.show_visual; match = ([string]$v.visual -eq $NewVisual) }
$res.checks.visual_offline = [ordered]@{ expected = $NewVisual; offline = $res.offline_after_save.visual; match = ([string]$res.offline_after_save.visual -eq $NewVisual) }
$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
