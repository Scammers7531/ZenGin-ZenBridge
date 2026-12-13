# Test dzialania swiatla w grze (Gothic II NK, kopia testowa): czy wlaczenie/wylaczenie swiatla
# (pole `on` zCVobLight) zmienia rzeczywisty obraz renderowany przez silnik.
#
# Dwa zapisy tego samego swiata NEWWORLD (kopia zrodla, tylko do odczytu):
#   base: bez zmian (kontrola zapisu),
#   mod : swiatlo MYLIGHT (vob:233) z on=false.
# Kazdy zapis ladowany w osobnym uruchomieniu Gothica (wtyczka trzyma wskaznik na VOb kamery).
# Pozycja kamery: 400 jedn. przed swiatlem, lekko wyzej, patrzy na swiatlo.
# Werdykt: zmiana pikseli base vs mod w oknie wokol rzutu swiatla > zmiana base vs base2 (szum) i > prog.
#
# Wynik: build\light-test\<znacznik>\result.json, zrzuty TGA.
# Uzycie: scripts\native\Invoke-LightFunctionalTest.ps1

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$LightId = 'vob:233',
    [string]$Field = 'on',
    [string]$FieldValue = 'false',
    [double]$CamDistance = 400,
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180,
    [int]$Window = 220,
    [int]$Threshold = 40,
    [int]$MinChangePx = 2000
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
. (Join-Path $root 'scripts\native\NativeHarnessGuards.ps1')
$inv = [Globalization.CultureInfo]::InvariantCulture
function F([double]$v) { return $v.ToString('0.######', $inv) }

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
$sourcePath = Join-Path $root $Source
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\light-test\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\light\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null

if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }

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
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd' w ciagu $TimeoutSec s"
}

# ---------- zapisy offline ----------
$client = New-OfflineClient -Root $root
$saves = [ordered]@{}
try {
    foreach ($tag in @('base', 'mod')) {
        $o = Invoke-Offline $client 'open_world' @{ path = $sourcePath }
        $s = $o.session
        Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
        if ($tag -eq 'mod') {
            $set = Invoke-Offline $client 'set_property' @{ session = $s; id = $LightId; field = $Field; value = ([bool]::Parse($FieldValue)) }
        }
        Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
        $out = Join-Path $saveDir "NEWWORLD_LIGHT_$tag.ZEN"
        $save = Invoke-Offline $client 'save_experimental' @{
            session = $s; output = $out; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe'
        }
        $saves[$tag] = [ordered]@{ path = $out; differences = [int]$save.verification.differences; mesh_preserved = [bool]$save.mesh_preserved }
    }
}
finally {
    if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() }
}

# ---------- jedno uruchomienie Gothica na zapis ----------
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
$res = [ordered]@{ light = $LightId; field = $Field; value = $FieldValue; saves = $saves; runs = [ordered]@{} }
foreach ($tag in @('base', 'mod')) {
    $engineWorld = "S3_LIGHT_$($tag.ToUpper()).ZEN"
    Copy-Item -LiteralPath $saves[$tag].path -Destination (Join-Path $gameRoot "_work\Data\Worlds\$engineWorld") -Force
    $gameProc = $null
    $run = [ordered]@{}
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
        $run.open_ok = [bool]$op.ok
        Send-Engine $gameProc 'suppress_menu on' | Out-Null
        $null = Send-Engine $gameProc 'screen_views'
        $clr = Send-Engine $gameProc 'screen_clear'
        $run.screen_clear_left = $clr.left
        Send-Engine $gameProc 'freeze_world on' | Out-Null

        # Kamera wlasna ustawiona na 400 jedn. przed swiatlem: pozycja swiatla z listy (vob:233).
        $lx = 30162.423828125; $ly = 5260.8935546875; $lz = -15503.236328125
        $cam = @($lx, ($ly + 100), ($lz - $CamDistance))
        $own = Send-Engine $gameProc 'cam_own'
        $look = Send-Engine $gameProc ('cam_look ' + ((@($cam[0], $cam[1], $cam[2], $lx, $ly, $lz) | ForEach-Object { F $_ }) -join ' '))
        $run.cam_look_ok = [bool]$look.ok
        Send-Engine $gameProc 'render' | Out-Null
        $pr = Send-Engine $gameProc ('project ' + ((@($lx, $ly, $lz) | ForEach-Object { F $_ }) -join ' '))
        $run.light_projection = [ordered]@{ screen = $pr.screen; depth = $pr.depth; in_view = $pr.in_view }

        $null = Send-Engine $gameProc "shot light_${tag}_a.tga"
        $null = Send-Engine $gameProc "shot light_${tag}_b.tga"
        foreach ($n in @("light_${tag}_a.tga", "light_${tag}_b.tga")) {
            $src = Join-Path $shotDir $n
            if (Test-Path -LiteralPath $src) { Copy-Item -LiteralPath $src -Destination (Join-Path $outRoot $n) -Force }
        }
        $run.shot_a = Join-Path $outRoot "light_${tag}_a.tga"
        $run.shot_b = Join-Path $outRoot "light_${tag}_b.tga"
        Send-Engine $gameProc 'freeze_world off' | Out-Null
    }
    finally {
        if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot "native_$tag.log") -Force }
    }
    $res.runs[$tag] = $run
}

$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
