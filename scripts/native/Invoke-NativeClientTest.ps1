# Test w grze dla audytu ZB-17 i ZB-18: klient Pythona (examples/agent/zenbridge_client.py, adres `native:`)
# rozmawia z prawdziwa ZenBridgeNative.dll; save_world musi zapisac plik, odmowic zajetej nazwy i sciezki poza katalogiem.
#
# Swiat: kopia OLDWORLD (zrodlo tylko do odczytu) w _work jako S3_ZB17.ZEN. Kopia i zapis z testu sa usuwane po tescie.
# Wynik: build\native-client-test\<znacznik>\result.json
# Uzycie: scripts\native\Invoke-NativeClientTest.ps1

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds\_WORK\DATA\WORLDS\OLDWORLD\OLDWORLD.ZEN',
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180
)
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\native\NativeHarnessGuards.ps1')
$gameRoot = Join-Path $root 'sandbox\native-regression\game'
$system = Join-Path $gameRoot 'System'
$worlds = Join-Path $gameRoot '_work\Data\Worlds'
$exe = Join-Path $system 'Gothic2.exe'
$cmdFile = Join-Path $system 'zenbridge-command.txt'
$cmdTmp = Join-Path $system 'zenbridge-command.tmp'
$respFile = Join-Path $system 'zenbridge-response.json'
$logFile = Join-Path $system 'zenbridge-native.log'
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$python = Join-Path $root 'build\tools\python\python.exe'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\native-client-test\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }

$inputWorld = 'S3_ZB17.ZEN'
$savedWorld = 'S3_ZB17_OUT.ZEN'
foreach ($n in @($inputWorld, $savedWorld)) {
    if (Test-Path -LiteralPath (Join-Path $worlds $n)) { throw "Plik $n juz istnieje w $worlds; sprawdz go przed testem" }
}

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
        [void](Close-GameModalDialogs -ProcessId $GameProc.Id -Context $Cmd)
        Start-Sleep -Milliseconds 200
    }
    throw "Brak odpowiedzi na '$Cmd' w ciagu $TimeoutSec s"
}

Copy-Item -LiteralPath (Join-Path $root $Source) -Destination (Join-Path $worlds $inputWorld)
(Get-Item -LiteralPath (Join-Path $worlds $inputWorld)).IsReadOnly = $false
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
$gp = $null
$clientExit = -1
try {
    foreach ($f in @($respFile, $logFile, $cmdFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) {
        try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw }; Start-Sleep -Seconds 3 }
    }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Engine $gp "open $inputWorld" $CommandTimeoutSec
    if (-not $op.ok) { throw "open nie powiodl sie" }
    Send-Engine $gp 'suppress_menu on' | Out-Null
    $env:PYTHONIOENCODING = 'utf-8'
    & $python (Join-Path $root 'scripts\native\native_client_save_check.py') --system $system --worlds $worlds --name $savedWorld --report (Join-Path $outRoot 'result.json')
    $clientExit = $LASTEXITCODE
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue; [void]$gp.WaitForExit(15000) }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
    # Oba pliki utworzyl ten przebieg (sprawdzono wyzej, ze wczesniej nie istnialy).
    foreach ($n in @($inputWorld, $savedWorld)) {
        $path = Join-Path $worlds $n
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force }
    }
}
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
exit $clientExit
