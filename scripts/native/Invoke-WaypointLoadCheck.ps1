# Wyjasnienie zmiany wysokosci waypointow: porownanie pozycji istniejacych waypointow z pliku zrodlowego
# (offline) z odczytem waypoint_info w silniku po wczytaniu tej samej kopii swiata (bez nowego zapisu).
param([string[]]$Names = @('TOT'), [int]$StartTimeoutSec = 900)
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
$src = Join-Path $root 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\waynet\load-check-$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
$client = New-OfflineClient -Root $root
$offline = @{}
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $src }).session
    $wp = Invoke-Offline $client 'list_waypoints' @{ session = $s; limit = 1000 }
    foreach ($w in @($wp.items)) { if ($Names -contains $w.name) { $offline[$w.name] = @($w.position | ForEach-Object { [double]$_ }) } }
} finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
Copy-Item -LiteralPath $src -Destination (Join-Path $gameRoot '_work\Data\Worlds\S3_WLC.ZEN') -Force
function Send-Engine {
    param($GameProc, [string]$Cmd, [int]$TimeoutSec = 180)
    if (Test-Path -LiteralPath $respFile) { Remove-Item -LiteralPath $respFile -Force }
    [IO.File]::WriteAllText($cmdTmp, $Cmd, (New-Object Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $cmdTmp -Destination $cmdFile -Force
    $cmdName = ($Cmd -split ' ')[0]
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-Path -LiteralPath $respFile) { $text = [IO.File]::ReadAllText($respFile); if ($text.Length -gt 0) { try { $obj = $text | ConvertFrom-Json } catch { $obj = $null }; if ($obj -and $obj.command -eq $cmdName) { return $obj } } }
        if ($GameProc.HasExited) { throw "Gra zakonczyla dzialanie podczas: $Cmd" }
        [void](Close-GameModalDialogs -ProcessId $GameProc.Id -Context $Cmd)
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd'"
}
$gp = $null
$out = [ordered]@{ offline = $offline; engine = [ordered]@{} }
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    [void](Send-Engine $gp 'open S3_WLC.ZEN' 180)
    Send-Engine $gp 'suppress_menu on' | Out-Null
    foreach ($n in $Names) { $out.engine[$n] = Send-Engine $gp "waypoint_info $n" }
} finally { if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue } }
$out | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
foreach ($n in $Names) { "{0}: offline={1} engine={2}" -f $n, ($offline[$n] -join ' '), ($out.engine[$n].pos -join ' ') }
