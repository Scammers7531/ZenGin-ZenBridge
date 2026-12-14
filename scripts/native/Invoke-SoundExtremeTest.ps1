# B11: czy silnik czyta radius/volume zapisane w pliku. Zapis offline OW_CROW: radius=100, volume=10 (wartosci skrajne),
# potem odczyt sound_state i vob_archive w silniku. Jeden zapis, jedno uruchomienie Gothica.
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
$archFile = Join-Path $system 'zenbridge-vob-archive.txt'
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\points45\sound-extreme\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\sound-extreme\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
$src = Join-Path $root 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN'
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
$savePath = Join-Path $saveDir 'NEWWORLD_SNDX.ZEN'

$client = New-OfflineClient -Root $root
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $src }).session
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    Invoke-Offline $client 'set_property' @{ session = $s; id = 'vob:38'; field = 'radius'; value = 100.0 } | Out-Null
    Invoke-Offline $client 'set_property' @{ session = $s; id = 'vob:38'; field = 'volume'; value = 10.0 } | Out-Null
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $save = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $savePath; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe' }
    "save differences=$($save.verification.differences) mesh_preserved=$($save.mesh_preserved)"
    $s2 = (Invoke-Offline $client 'open_world' @{ path = $savePath }).session
    $pr = @((Invoke-Offline $client 'list_properties' @{ session = $s2; id = 'vob:38' }).properties) | Where-Object { $_.name -in 'radius','volume' }
    'offline reread: ' + (($pr | ForEach-Object { "$($_.name)=$($_.value)" }) -join ' ')
} finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }

Copy-Item -LiteralPath $pluginBuilt -Destination (Join-Path $system 'Autorun\ZenBridgeNative.dll') -Force
Copy-Item -LiteralPath $savePath -Destination (Join-Path $gameRoot '_work\Data\Worlds\S3_SNDX.ZEN') -Force

function Send-Engine {
    param($GameProc, [string]$Cmd, [int]$TimeoutSec = 180)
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
        if (@(Get-GameModalDialogs -ProcessId $GameProc.Id).Count -gt 0) { throw "Okno modalne podczas '$Cmd'" }
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd'"
}
$gp = $null
try {
    foreach ($f in @($respFile, $logFile, $archFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds(900)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw }; Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Engine $gp 'open S3_SNDX.ZEN' 180
    "engine open: $($op.ok)"
    Send-Engine $gp 'suppress_menu on' | Out-Null
    $st = Send-Engine $gp 'sound_state OW_CROW'
    "engine sound_state: radius=$($st.radius) volume=$($st.volume)"
    Send-Engine $gp 'vob_archive OW_CROW' | Out-Null
    if (Test-Path -LiteralPath $archFile) { Copy-Item -LiteralPath $archFile -Destination (Join-Path $outRoot 'vob_archive_OW_CROW.txt') -Force; Select-String -LiteralPath $archFile -Pattern 'sndRadius|sndVolume' | ForEach-Object { '  ' + $_.Line.Trim() } }
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}
