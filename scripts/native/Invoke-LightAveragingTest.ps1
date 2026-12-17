# B1, powtorzenie z usrednianiem: efekt wlaczenia swiatla vs szum miedzy klatkami.
# Uzywa ISTNIEJACYCH zapisow base/mod z przebiegu light-test (bez nowych zapisow swiata, oszczedza dysk),
# ta sama poza kamery z result.json (pose.cam / pose.point). Robi N zrzutow na zapis, w jednym uruchomieniu
# Gothica na zapis.
#
# Wynik: build\light-avg\<znacznik>\result.json i zrzuty light_avg_<tag>_<i>.tga.
# Uzycie: scripts\native\Invoke-LightAveragingTest.ps1 -LightSaveRun build\light-test\20261213-224031

[CmdletBinding()]
param(
    [string]$LightSaveRun = 'build\light-test\20261213-224031',
    [int]$Shots = 8,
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

$runDir = Join-Path $root $LightSaveRun
$prev = Get-Content -LiteralPath (Join-Path $runDir 'result.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$cam = @($prev.pose.cam | ForEach-Object { [double]$_ })
$tgt = @($prev.pose.point | ForEach-Object { [double]$_ })
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\light-avg\$stamp"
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

$res = [ordered]@{ source_run = $LightSaveRun; shots = $Shots; cam = $cam; target = $tgt; runs = [ordered]@{} }
foreach ($tag in @('base', 'mod')) {
    $save = (Resolve-Path (Join-Path $root "sandbox\save-test\light\$(Split-Path $runDir -Leaf)\NEWWORLD_LIGHT_$tag.ZEN")).Path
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
        $look = Send-Engine $gp ('cam_look ' + ((@($cam[0], $cam[1], $cam[2], $tgt[0], $tgt[1], $tgt[2]) | ForEach-Object { F $_ }) -join ' '))
        $run.cam_look_ok = [bool]$look.ok
        for ($i = 1; $i -le $Shots; $i++) {
            Send-Engine $gp 'render' | Out-Null
            $name = "light_avg_${tag}_$i.tga"
            Send-Engine $gp "shot $name" | Out-Null
            $src = Join-Path $shotDir $name
            if (Test-Path -LiteralPath $src) { Copy-Item -LiteralPath $src -Destination (Join-Path $outRoot $name) -Force }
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
