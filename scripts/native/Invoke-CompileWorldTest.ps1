# D3: kompilacja swiata przez oryginalne funkcje ZenGin (zCWorld::CompileWorld, GenerateStaticWorldLighting)
# w natywnym silniku, a potem zapis skompilowanego swiata (zWLD_SAVE_EDITOR_COMPILED).
# Kopia zrodla i wynik leza w katalogu roboczym testow natywnych (_work); po tescie kopie robocze sa usuwane,
# wynik jest kopiowany do build\compile-world\<znacznik>\.
# Zrodlo nie jest zmieniane: wczytywana jest kopia.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Source,
    [string]$SourceName = 'D3_SRC.ZEN',
    [string]$CompiledName = 'D3_COMPILED.ZEN',
    [string]$UncompiledName = 'D3_UNCOMPILED.ZEN',
    [ValidateSet('indoor', 'outdoor')][string]$Mode = 'indoor',
    [ValidateSet('lightmaps', 'vertex', 'none')][string]$Light = 'lightmaps',
    [switch]$SkipSave,
    [switch]$Relink,
    [switch]$NoHero,
    [string]$SaveFlags = '0 1',
    [switch]$ViaUncompiled,
    [switch]$LightOnly,
    [ValidateSet('low', 'mid', 'hi')][string]$LightQuality = 'hi',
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
$shotDir = Join-Path $system 'zenbridge-shots'
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$py = Join-Path $root 'build\tools\python\python.exe'
$conv = Join-Path $PSScriptRoot 'Convert-TgaToPng.py'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\compile-world\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
$srcPath = Join-Path $root $Source
$worldsDir = Join-Path $gameRoot '_work\Data\Worlds'
$srcCopy = Join-Path $worldsDir $SourceName
$compiledCopy = Join-Path $worldsDir $CompiledName
$uncompiledCopy = Join-Path $worldsDir $UncompiledName
if (-not (Test-Path -LiteralPath $srcPath)) { throw "Brak $srcPath" }
foreach ($f in @($srcCopy, $compiledCopy, $uncompiledCopy)) { if (Test-Path -LiteralPath $f) { throw "Plik $f juz istnieje; usun go (wlasna kopia testowa)." } }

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
$res = [ordered]@{ source = $Source; mode = $Mode; save_flags = $SaveFlags; steps = [ordered]@{}; error = $null }
$gp = $null
try {
    if (Test-Path -LiteralPath $logFile) { Clear-Content -LiteralPath $logFile -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $respFile) { Remove-Item -LiteralPath $respFile -Force }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $res.steps.open = Send-Engine $gp "open $SourceName" 300
    if ($ViaUncompiled) {
        # Spacer works on an uncompiled world: the editor (uncompiled) save of the source is reopened, then compiled.
        $res.steps.save_uncompiled = Send-Engine $gp "save_world $UncompiledName" 600
        $res.steps.reopen = Send-Engine $gp "open $UncompiledName" 300
    }
    [void](Send-Engine $gp 'suppress_menu on')
    [void](Send-Engine $gp 'screen_clear')
    [void](Send-Engine $gp 'freeze_world on')
    # Swiatlo liczy compile_world w tym samym kroku (jak DoCompileWorld + DoCompileLight w SpacerNET).
    $relinkArg = if ($Relink) { ' relink' } else { '' }
    $heroArg = if ($NoHero) { ' nohero' } else { '' }
    if ($LightOnly) {
        # Lighting only: the existing BSP and mesh are kept (no DisposeStaticWorld / CompileWorld).
        $qualArg = if ($LightQuality -eq 'low') { '' } else { ' ' + $LightQuality }
        $res.steps.light_only = Send-Engine $gp "compile_light $Light$qualArg" 900
    } else {
        $res.steps.compile_world = Send-Engine $gp "compile_world $Mode $Light$relinkArg$heroArg" 900
    }
    if (-not $SkipSave) { $res.steps.save = Send-Engine $gp "save_world_compiled $CompiledName $SaveFlags" 600 }
    [void](Send-Engine $gp 'render')
    [void](Send-Engine $gp 'shot d3_compiled.tga')
    $src = Join-Path $shotDir 'd3_compiled.tga'
    if (Test-Path -LiteralPath $src) {
        $tga = Join-Path $outRoot 'd3_compiled.tga'
        Copy-Item -LiteralPath $src -Destination $tga -Force
        Remove-Item -LiteralPath $src -Force
        & $py $conv $tga ([IO.Path]::ChangeExtension($tga, '.png')) | Out-Null
        Remove-Item -LiteralPath $tga -Force
        $res.screenshot = Join-Path $outRoot 'd3_compiled.png'
    }
}
catch { $res.error = $_.Exception.Message }
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
    if (Test-Path -LiteralPath $compiledCopy) {
        Copy-Item -LiteralPath $compiledCopy -Destination (Join-Path $outRoot $CompiledName) -Force
        $res.compiled_file = Join-Path $outRoot $CompiledName
        Remove-Item -LiteralPath $compiledCopy -Force
    }
    if (Test-Path -LiteralPath $uncompiledCopy) {
        Copy-Item -LiteralPath $uncompiledCopy -Destination (Join-Path $outRoot $UncompiledName) -Force
        Remove-Item -LiteralPath $uncompiledCopy -Force
    }
    if (Test-Path -LiteralPath $srcCopy) { Remove-Item -LiteralPath $srcCopy -Force }
    $res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
}
Write-Host "Wynik: $(Join-Path $outRoot 'result.json')"
# Kod wyjscia musi odzwierciedlac wynik silnika: blad w krokach (error) to niepowodzenie testu, nie sukces.
$failedStep = $res.steps.Keys | Where-Object { $o = $res.steps[$_]; $o -and $o.PSObject.Properties['ok'] -and -not $o.ok } | Select-Object -First 1
if ($res.error) { Write-Host "BLAD: $($res.error)"; exit 1 }
if ($failedStep) { Write-Host "BLAD: krok '$failedStep' zwrocil ok=false"; exit 1 }
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
exit 0
