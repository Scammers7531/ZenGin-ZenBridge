# B1 (dynamiczny obiekt w kadrze): czy wylaczenie swiatla zmienia oswietlenie obiektu dynamicznego (oCItem).
# Poprzednie testy mialy swiatlo w kadrze, ale bez obiektu dynamicznego (statyczna geometria).
#
# Zapisy NEWWORLD (kopia zrodla, tylko do odczytu):
#   base: bez zmian,
#   mod : swiatlo MYLIGHT (vob:233) z on=false.
# Kamera: 400 jedn. przed obiektem ItemId (domyslnie vob:1086 ITPO_HEALTH_01, 275 jedn. od swiatla),
# patrzy na obiekt. Kazdy zapis w osobnym uruchomieniu Gothica; po dwa zrzuty (a, b) na zapis.
# Werdykt: roznica base_a vs mod_a w oknie wokol rzutu obiektu > roznica base_a vs base_b (szum).
#
# Wynik: build\light-item\<znacznik>\result.json i zrzuty TGA.
# Uzycie: scripts\native\Invoke-LightItemTest.ps1

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$LightId = 'vob:233',
    [string]$ItemId = 'vob:1086',
    [double]$CamDistance = 400,
    [int]$StartTimeoutSec = 900,
    # Istniejacy katalog zapisow (base/mod) z poprzedniego przebiegu: bez nowych kopii swiata.
    [string]$SaveRun = '',
    # Liczba zrzutow na zapis (w jednym uruchomieniu Gothica).
    [int]$Shots = 2,
    [int]$CommandTimeoutSec = 180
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
$outRoot = Join-Path $root "build\light-item\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\light-item\$stamp"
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
        [void](Close-GameModalDialogs -ProcessId $GameProc.Id -Context $Cmd)
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd' w ciagu $TimeoutSec s"
}

# ---------- zapisy offline ----------
$client = New-OfflineClient -Root $root
$saves = [ordered]@{}
$itemPos = $null
if ($SaveRun) {
    $runDir = Join-Path $root $SaveRun
    $prevRes = Get-Content -LiteralPath (Join-Path $runDir 'result.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($tag in @('base', 'mod')) { $saves[$tag] = [ordered]@{ path = [string]$prevRes.saves.$tag.path } }
    $itemPos = @($prevRes.item_pos | ForEach-Object { [double]$_ })
} else {
try {
    foreach ($tag in @('base', 'mod')) {
        $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
        $item = Invoke-Offline $client 'get_object' @{ session = $s; id = $ItemId }
        $itemPos = @($item.position | ForEach-Object { [double]$_ })
        Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
        if ($tag -eq 'mod') {
            Invoke-Offline $client 'set_property' @{ session = $s; id = $LightId; field = 'on'; value = $false } | Out-Null
        }
        Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
        $out = Join-Path $saveDir "NEWWORLD_LIGHTITEM_$tag.ZEN"
        $save = Invoke-Offline $client 'save_experimental' @{
            session = $s; output = $out; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe'
        }
        $saves[$tag] = [ordered]@{ path = $out; differences = [int]$save.verification.differences; mesh_preserved = [bool]$save.mesh_preserved }
    }
}
finally {
    if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() }
}
}

# ---------- jedno uruchomienie Gothica na zapis ----------
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
$cam = @(($itemPos[0]), ($itemPos[1] + 100), ($itemPos[2] - $CamDistance))
$res = [ordered]@{ light = $LightId; item = $ItemId; item_pos = $itemPos; cam = $cam; saves = $saves; runs = [ordered]@{} }

foreach ($tag in @('base', 'mod')) {
    $engineWorld = "S3_LITEM_$($tag.ToUpper()).ZEN"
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
        $null = Send-Engine $gameProc 'cam_own'
        $look = Send-Engine $gameProc ('cam_look ' + ((@($cam[0], $cam[1], $cam[2], $itemPos[0], $itemPos[1], $itemPos[2]) | ForEach-Object { F $_ }) -join ' '))
        $run.cam_look_ok = [bool]$look.ok
        Send-Engine $gameProc 'render' | Out-Null
        $pr = Send-Engine $gameProc ('project ' + ((@($itemPos[0], $itemPos[1], $itemPos[2]) | ForEach-Object { F $_ }) -join ' '))
        $run.item_projection = [ordered]@{ screen = $pr.screen; depth = $pr.depth; in_view = $pr.in_view }

        $names = @()
        for ($k = 0; $k -lt $Shots; $k++) {
            $n = 'light_item_{0}_{1:D2}.tga' -f $tag, $k
            $null = Send-Engine $gameProc "render"
            $null = Send-Engine $gameProc "shot $n"
            $names += $n
        }
        foreach ($n in $names) {
            $src = Join-Path $shotDir $n
            if (Test-Path -LiteralPath $src) { Copy-Item -LiteralPath $src -Destination (Join-Path $outRoot $n) -Force }
        }
        $run.shots = $names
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
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
