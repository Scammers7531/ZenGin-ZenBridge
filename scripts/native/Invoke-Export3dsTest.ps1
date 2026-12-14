# D3/5: eksport statycznej siatki swiata skompilowanego do pliku 3DS przez oryginalny silnik
# (zCWorld::SaveBspTreeMesh3DS, komenda export_bsp_3ds). Zrodlo jest kopiowane do _work; wynik trafia do
# build\export-3ds\<znacznik>\. Kopie robocze sa usuwane.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Source,
    [string]$SourceName = 'D3EXP_SRC.ZEN',
    [string]$MeshName = 'D3EXP_MESH.3DS',
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 900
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
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\export-3ds\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
$srcPath = Join-Path $root $Source
$worldsDir = Join-Path $gameRoot '_work\Data\Worlds'
$srcCopy = Join-Path $worldsDir $SourceName
$meshCopy = Join-Path $worldsDir $MeshName
if (-not (Test-Path -LiteralPath $srcPath)) { throw "Brak $srcPath" }
foreach ($f in @($srcCopy, $meshCopy)) { if (Test-Path -LiteralPath $f) { throw "Plik $f juz istnieje; usun go (wlasna kopia testowa)." } }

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
Copy-Item -LiteralPath $srcPath -Destination $srcCopy -Force
$res = [ordered]@{ source = $Source; steps = [ordered]@{}; error = $null }
$gp = $null
try {
    if (Test-Path -LiteralPath $logFile) { Clear-Content -LiteralPath $logFile -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $respFile) { Remove-Item -LiteralPath $respFile -Force }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $res.steps.open = Send-Engine $gp "open $SourceName" 300
    [void](Send-Engine $gp 'suppress_menu on')
    $res.steps.export = Send-Engine $gp "export_bsp_3ds $MeshName" 600
}
catch { $res.error = $_.Exception.Message }
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
    if (Test-Path -LiteralPath $meshCopy) {
        Copy-Item -LiteralPath $meshCopy -Destination (Join-Path $outRoot $MeshName) -Force
        $res.mesh_file = Join-Path $outRoot $MeshName
        $res.mesh_bytes = (Get-Item -LiteralPath $meshCopy).Length
        Remove-Item -LiteralPath $meshCopy -Force
    }
    if (Test-Path -LiteralPath $srcCopy) { Remove-Item -LiteralPath $srcCopy -Force }
    $res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
}
Write-Host "Wynik: $(Join-Path $outRoot 'result.json')"
