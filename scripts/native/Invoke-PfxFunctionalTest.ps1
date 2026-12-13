# Test efektow czasteczkowych (zCPFXControler) w grze (Gothic II NK, kopia testowa): czy wywolanie OnTrigger
# kontrolera tworzy instancje systemu czasteczek i czy liczba czasteczek rosnie, a potem oscyluje.
# Odczyt: `pfx_state` (wtyczka, tylko odczyt). Wywolanie: `pfx_trigger`.
# Swiat: kopia NEWWORLD w _work jako S3_PFX.ZEN, bez zapisu swiata.
# Wynik: build\pfx-test\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$CtrlName = 'EVT_ADDON_TROLLPORTAL_PFX_CONTROLLER_EDGES_01',
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180,
    [double]$SampleSec = 6,
    [double]$SampleStepSec = 0.5
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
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
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\pfx-test\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null

if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }
if (-not (Test-Path -LiteralPath $sourcePath)) { throw "Brak swiata $sourcePath" }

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
        $modal = @(Get-GameModalDialogs -ProcessId $GameProc.Id)
        if ($modal.Count -gt 0) { throw "Okno modalne blokuje gre podczas '$Cmd'" }
        Start-Sleep -Milliseconds 200
    }
    throw "Brak odpowiedzi na '$Cmd' w ciagu $TimeoutSec s"
}

$engineWorld = 'S3_PFX.ZEN'
$workWorld = Join-Path $gameRoot "_work\Data\Worlds\$engineWorld"
Copy-Item -LiteralPath $sourcePath -Destination $workWorld -Force
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force

$res = [ordered]@{ controller = $CtrlName; world = 'NEWWORLD (kopia)'; samples = @() }
$gameProc = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gameProc = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false
    $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) {
        try { $p = Send-Engine $gameProc 'ping' 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw }; Start-Sleep -Seconds 3 }
    }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }

    $op = Send-Engine $gameProc "open $engineWorld" $CommandTimeoutSec
    $res.open_ok = [bool]$op.ok
    Send-Engine $gameProc 'suppress_menu on' | Out-Null
    Send-Engine $gameProc 'screen_views' | Out-Null
    Send-Engine $gameProc 'screen_clear' | Out-Null

    $res.before = Send-Engine $gameProc "pfx_state $CtrlName"
    if (-not $res.before.found) { throw "kontroler $CtrlName nie znaleziony w silniku" }

    $res.trigger = Send-Engine $gameProc "pfx_trigger $CtrlName"
    $t0 = Get-Date
    while (((Get-Date) - $t0).TotalSeconds -lt $SampleSec) {
        $s = Send-Engine $gameProc "pfx_state $CtrlName"
        $res.samples += [ordered]@{ t = [math]::Round(((Get-Date) - $t0).TotalSeconds, 2); instance = $s.instance; particles = $s.particles }
        Start-Sleep -Milliseconds ([int]($SampleStepSec * 1000))
    }
}
finally {
    if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
    if (Test-Path -LiteralPath $workWorld) { Remove-Item -LiteralPath $workWorld -Force }
}

$parts = @($res.samples | ForEach-Object { [int]$_.particles })
$res.verdict = [ordered]@{
    instance_before = $res.before.instance
    instance_seen_after_trigger = (@($res.samples | Where-Object { $_.instance -eq 1 }).Count -gt 0)
    particles_max = if ($parts.Count) { ($parts | Measure-Object -Maximum).Maximum } else { 0 }
    particles_seen_positive = (@($parts | Where-Object { $_ -gt 0 }).Count -gt 0)
    pfx_name = $res.before.pfx_name
    start_on_before = $res.before.start_on
}
$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
