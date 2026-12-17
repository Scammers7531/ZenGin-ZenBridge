# D1: czy oryginalny silnik otwiera zapisany swiat (ponownie zserializowana siatka MeshAndBsp) i ile VObow widzi.
# Kopiuje swiat do katalogu roboczego testow natywnych (_work), otwiera go w silniku, sprawdza odpowiedzi
# i log wtyczki pod katem bledow (asercje, overflow/remaining sekcji), robi zrzut kadru.
# Kopia w _work jest usuwana po tescie. Wynik: build\mesh-d1\engine-<znacznik>\result.json
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Source,
    [string]$WorldName = 'D1_OLDWORLD.ZEN',
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 240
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
$shotDir = Join-Path $system 'zenbridge-shots'
$previewFile = Join-Path $system 'zenbridge-preview.json'
$logFile = Join-Path $system 'zenbridge-native.log'
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$py = Join-Path $root 'build\tools\python\python.exe'
$conv = Join-Path $PSScriptRoot 'Convert-TgaToPng.py'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\mesh-d1\engine-$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
$srcPath = Join-Path $root $Source
$dstWorld = Join-Path $gameRoot "_work\Data\Worlds\$WorldName"
if (-not (Test-Path -LiteralPath $srcPath)) { throw "Brak $srcPath" }
if (Test-Path -LiteralPath $dstWorld) { throw "Plik $dstWorld juz istnieje; usun go (wlasna kopia testowa)." }

function Send-Engine {
    param($GameProc, [string]$Cmd, [int]$TimeoutSec = $CommandTimeoutSec)
    if (Test-Path -LiteralPath $respFile) { Remove-Item -LiteralPath $respFile -Force }
    [IO.File]::WriteAllText($cmdTmp, $Cmd, (New-Object Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $cmdTmp -Destination $cmdFile -Force
    $cmdName = ($Cmd -split ' ')[0]
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-Path -LiteralPath $respFile) {
            try { $text = [IO.File]::ReadAllText($respFile) } catch { Start-Sleep -Milliseconds 200; continue }
            if ($text.Length -gt 0) { try { $obj = $text | ConvertFrom-Json } catch { $obj = $null }; if ($obj -and $obj.command -eq $cmdName) { return $obj } }
        }
        if ($GameProc.HasExited) { throw "Gra zakonczyla dzialanie podczas: $Cmd" }
        [void](Close-GameModalDialogs -ProcessId $GameProc.Id -Context $Cmd)
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd'"
}

Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
Copy-Item -LiteralPath $srcPath -Destination $dstWorld -Force
$res = [ordered]@{ source = $Source; world = $WorldName; checks = [ordered]@{}; log_errors = @(); error = $null }
$gp = $null
try {
    if (Test-Path -LiteralPath $logFile) { Clear-Content -LiteralPath $logFile -ErrorAction SilentlyContinue }
    foreach ($f in @($respFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $o = Send-Engine $gp "open $WorldName" 300
    $res.checks.open_ok = [bool]$o.ok
    $res.open_response = $o
    [void](Send-Engine $gp 'suppress_menu on')
    [void](Send-Engine $gp 'screen_clear')
    [void](Send-Engine $gp 'freeze_world on')
    [void](Send-Engine $gp 'render')
    [void](Send-Engine $gp 'shot d1_open.tga')
    $src = Join-Path $shotDir 'd1_open.tga'
    if (Test-Path -LiteralPath $src) {
        $tga = Join-Path $outRoot 'd1_open.tga'
        Copy-Item -LiteralPath $src -Destination $tga -Force
        Remove-Item -LiteralPath $src -Force
        & $py $conv $tga ([IO.Path]::ChangeExtension($tga, '.png')) | Out-Null
        Remove-Item -LiteralPath $tga -Force
        $res.screenshot = Join-Path $outRoot 'd1_open.png'
    }
    [void](Send-Engine $gp 'preview d1_prev.tga 20000' 600)
    if (Test-Path -LiteralPath $previewFile) {
        $pv = Get-Content -LiteralPath $previewFile -Raw -Encoding UTF8 | ConvertFrom-Json
        $res.checks.listed = $pv.listed
        $res.checks.preview_ok = $true
    }
    $shotPrev = Join-Path $shotDir 'd1_prev.tga'
    if (Test-Path -LiteralPath $shotPrev) { Remove-Item -LiteralPath $shotPrev -Force }
}
catch { $res.error = $_.Exception.Message }
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force }
    if (Test-Path -LiteralPath $logFile) {
        $res.log_errors = @(Get-Content -LiteralPath $logFile -Encoding UTF8 | Select-String -Pattern 'overflow|remaining|assert|ASSERT|error|Error|ERROR' | ForEach-Object { $_.Line } | Select-Object -First 20)
        Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force
    }
    if (Test-Path -LiteralPath $dstWorld) { Remove-Item -LiteralPath $dstWorld -Force }
    $res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
}
Write-Host "Wynik: $(Join-Path $outRoot 'result.json')"
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
