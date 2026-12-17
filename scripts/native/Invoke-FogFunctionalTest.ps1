# B10: wplyw strefy zCZoneZFog na obraz. Porownanie dwoch zapisow w tej samej pozie kamery:
#   base: oryginal NEWWORLD (range_center 4500),
#   mod : zapis z ZMIANA range_center na 3000 (istniejacy zapis z testu poddrzewa/strefy).
# Nie zapisuje nowych swiatow (dysk): kopie w _work sa NADPISYWANE istniejacymi nazwami.
# Kamera w srodku strefy, patrzy wzdluz +X; zrzuty N na zapis, w jednym uruchomieniu Gothica na zapis.
#
# Wynik: build\fog-test\<znacznik>\result.json i zrzuty fog_<tag>_<i>.tga.
# Uzycie: scripts\native\Invoke-FogFunctionalTest.ps1

[CmdletBinding()]
param(
    [string]$BaseWorld = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$ModWorld = 'sandbox\save-test\subtree-zone\20261213-231552\NEWWORLD_SUBTREE_ZONE.ZEN',
    [double[]]$Cam = @(26665, 522, -15959),
    [double[]]$Target = @(27665, 522, -15959),
    [int]$Shots = 4,
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180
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
$shotDir = Join-Path $system 'zenbridge-shots'
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$inv = [Globalization.CultureInfo]::InvariantCulture
function F([double]$v) { return $v.ToString('0.######', $inv) }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\fog-test\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force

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
        Start-Sleep -Milliseconds 200
    }
    throw "Brak odpowiedzi na '$Cmd'"
}

$res = [ordered]@{ base = $BaseWorld; mod = $ModWorld; shots = $Shots; cam = $Cam; target = $Target; runs = [ordered]@{} }
foreach ($tag in @('base', 'mod')) {
    $src = if ($tag -eq 'base') { $BaseWorld } else { $ModWorld }
    $save = (Resolve-Path (Join-Path $root $src)).Path
    $engineWorld = "S3_LAV_$($tag.ToUpper()).ZEN"
    Copy-Item -LiteralPath $save -Destination (Join-Path $gameRoot "_work\Data\Worlds\$engineWorld") -Force
    $gp = $null; $run = [ordered]@{ shots = @() }
    try {
        foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
        $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
        $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
        while (-not $ready -and (Get-Date) -lt $deadline) {
            try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw }; Start-Sleep -Seconds 3 }
        }
        if (-not $ready) { throw 'brak ping' }
        $op = Send-Engine $gp "open $engineWorld" $CommandTimeoutSec
        $run.open_ok = [bool]$op.ok
        Send-Engine $gp 'suppress_menu on' | Out-Null
        Send-Engine $gp 'screen_clear' | Out-Null
        Send-Engine $gp 'freeze_world on' | Out-Null
        Send-Engine $gp 'cam_own' | Out-Null
        $look = Send-Engine $gp ('cam_look ' + ((@($Cam[0], $Cam[1], $Cam[2], $Target[0], $Target[1], $Target[2]) | ForEach-Object { F $_ }) -join ' '))
        $run.cam_look_ok = [bool]$look.ok
        for ($i = 1; $i -le $Shots; $i++) {
            Send-Engine $gp 'render' | Out-Null
            $name = "fog_${tag}_$i.tga"
            Send-Engine $gp "shot $name" | Out-Null
            $s2 = Join-Path $shotDir $name
            if (Test-Path -LiteralPath $s2) { Copy-Item -LiteralPath $s2 -Destination (Join-Path $outRoot $name) -Force }
            $run.shots += $name
        }
        Send-Engine $gp 'freeze_world off' | Out-Null
    }
    finally {
        if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot "native_$tag.log") -Force }
    }
    $res.runs[$tag] = $run
}
$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
