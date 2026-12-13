# Test ogolnego odczytu wlasciwosci przez mechanizm archiwizacji silnika (B7): zCArchiverGeneric w trybie
# ASCII_PROPS zapisuje VOb do bufora (komenda `vob_archive_at`, najblizszy VOb do pozycji). Wartosci
# referencyjne (pozycja, zasieg) pochodza z backendu offline dla tych samych obiektow (vob:id).
# Porownanie: pozycja z archiwum (trafoOSToWSPos) i zasieg (range) z archiwum vs offline.
# Odczyt tylko: kopia NEWWORLD w _work jako S3_ARC.ZEN, usuwana po tescie; zadnych zmian swiata.

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string[]]$VobIds = @('vob:233', 'vob:222'),
    [string]$EngineWorld = 'S3_ARC.ZEN',   # nazwa kopii w _work (istniejaca nazwe mozna nadpisac bez przyrostu miejsca)
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\native\NativeHarnessGuards.ps1')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')

$gameRoot = Join-Path $root 'sandbox\native-regression\game'
$system = Join-Path $gameRoot 'System'
$exe = Join-Path $system 'Gothic2.exe'
$cmdFile = Join-Path $system 'zenbridge-command.txt'
$cmdTmp = Join-Path $system 'zenbridge-command.tmp'
$respFile = Join-Path $system 'zenbridge-response.json'
$logFile = Join-Path $system 'zenbridge-native.log'
$archFile = Join-Path $gameRoot 'zenbridge-vob-archive.txt'
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$sourcePath = Join-Path $root $Source
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\archive-test\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null

if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }
if (-not (Test-Path -LiteralPath $sourcePath)) { throw "Brak swiata $sourcePath" }

# 1) Wartosci referencyjne z backendu offline (bez zmian swiata: tylko odczyt).
$ci = [Globalization.CultureInfo]::InvariantCulture
$ref = @{}
$client = New-OfflineClient -Root $root
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    foreach ($id in $VobIds) {
        $o = Invoke-Offline $client 'get_object' @{ session = $s; id = $id }
        $props = @((Invoke-Offline $client 'list_properties' @{ session = $s; id = $id }).properties)
        $rangeProp = @($props | Where-Object { $_.name -eq 'range' })
        $ref[$id] = [ordered]@{
            name = $o.name; type = $o.type
            pos = @($o.position | ForEach-Object { [double]$_ })
            range = if ($rangeProp.Count -gt 0) { [double]$rangeProp[0].value } else { $null }
        }
    }
}
finally { if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() } }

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

$engineWorld = $EngineWorld
$workWorld = Join-Path $gameRoot "_work\Data\Worlds\$engineWorld"
Copy-Item -LiteralPath $sourcePath -Destination $workWorld -Force
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force

$res = [ordered]@{ world = 'NEWWORLD (kopia)'; reference = $ref; archives = @() }
$gameProc = $null
try {
    foreach ($f in @($respFile, $logFile, $archFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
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

    foreach ($id in $VobIds) {
        $p = $ref[$id].pos
        $cmd = 'vob_archive_at ' + [string]::Format($ci, '{0:F3} {1:F3} {2:F3}', $p[0], $p[1], $p[2])
        $r = Send-Engine $gameProc $cmd
        $entry = [ordered]@{ id = $id; found = [bool]$r.found; dist = $r.dist; bytes = $r.bytes; engine_name = $r.name; archive = $null }
        if ($r.found) {
            $dest = Join-Path $outRoot ($id.Replace(':', '_') + '.txt')
            Copy-Item -LiteralPath $archFile -Destination $dest -Force
            $entry.archive = $dest
            $txt = [IO.File]::ReadAllText($dest)
            $rangeM = [regex]::Match($txt, 'range=float:([-0-9.]+)')
            $posM = [regex]::Match($txt, 'trafoOSToWSPos=vec3:([-0-9. ]+)')
            $entry.archive_range = if ($rangeM.Success) { [double]$rangeM.Groups[1].Value } else { $null }
            $entry.archive_pos = if ($posM.Success) { @($posM.Groups[1].Value.Trim() -split '\s+' | ForEach-Object { [double]$_ }) } else { $null }
        }
        $res.archives += $entry
    }
}
finally {
    if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
    if (Test-Path -LiteralPath $workWorld) { Remove-Item -LiteralPath $workWorld -Force }
}

$checks = @()
foreach ($e in $res.archives) {
    $rf = $ref[$e.id]
    $dpos = if ($e.archive_pos) { [math]::Sqrt([math]::Pow($e.archive_pos[0] - $rf.pos[0], 2) + [math]::Pow($e.archive_pos[1] - $rf.pos[1], 2) + [math]::Pow($e.archive_pos[2] - $rf.pos[2], 2)) } else { $null }
    $checks += [ordered]@{
        id = $e.id
        offline_range = $rf.range; archive_range = $e.archive_range; range_match = ($e.archive_range -eq $rf.range)
        offline_pos = $rf.pos; archive_pos = $e.archive_pos; pos_diff = $dpos
        pos_match = ($null -ne $dpos -and $dpos -lt 1.0)
    }
}
$res.verdict = $checks
$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
