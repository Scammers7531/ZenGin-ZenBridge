# Etap 3, kontrola renderowania: czy VOb dodany przez vob_in_front (wizualizacja oCMobDoor, jak w regresji)
# jest widoczny na zrzucie (A: kamera gry, jak w Invoke-NativeRegression) i (B: wlasny VOb kamery, cam_own).
# Jedno uruchomienie Gothica, kopia testowa NEWWORLD (oryginal tylko do odczytu, kopiowany do _work).
#
# Faza A: render -> shot A_off, shot A_off2 (szum), vob_in_front -> render -> shot A_on -> vob_remove_added.
# Faza B: cam_own -> render -> shot B_off -> vob_in_front -> render -> shot B_on -> vob_remove_added.
# Werdykt: zmiana pikseli ON-OFF w fazie A (kontrola dodatnia) i w fazie B (wplyw wlasnej kamery).
#
# Wynik: build\stage3-control\<znacznik>\control.json oraz zrzuty PNG/TGA.
# Uzycie: scripts\native\Invoke-Stage3RenderControl.ps1

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [double]$AddDistance = 400,
    # Faza C (opcjonalna): vob_add_named z wizualizacja VOba o tej nazwie (np. ZB_S3_A w zapisie Etapu 3),
    # w pozie fazy B. Sluzy do odroznienia: wizualizacja torcha przy tej sciezce dodawania, a nie kamera.
    [string]$TorchSource = '',
    # Opcjonalna poza kamery dla fazy C: "x y z" (pozycja) i "x y z" (cel). Pusta = poza fazy B.
    [string]$LookFrom = '',
    # Pozy do sprawdzenia torchem (po fazach A-C): kazda "fx fy fz tx ty tz" (kamera, cel).
    # Lista poz oddzielona srednikami (przy powershell -File tablica przechodzi jako jeden ciag).
    [string]$Poses = '',
    [string]$LookAt = '',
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
$vobsFile = Join-Path $system 'zenbridge-vobs.txt'
$shotDir = Join-Path $system 'zenbridge-shots'
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$engineWorld = 'S3_NEWWORLD.ZEN'
$sourcePath = Join-Path $root $Source

if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe. Najpierw uruchom New-NativeTestGame.ps1." }
if (-not (Test-Path -LiteralPath $sourcePath)) { throw "Brak zrodla $sourcePath" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak zbudowanej wtyczki $pluginBuilt" }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\stage3-control\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
$inv = [Globalization.CultureInfo]::InvariantCulture
function F([double]$v) { return $v.ToString('0.######', $inv) }

function Send-Cmd {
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
        if ($modal.Count -gt 0) {
            Save-ScreenPng -Path (Join-Path $outRoot 'modal_dialog.png')
            throw "Okno modalne blokuje gre podczas '$Cmd'."
        }
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd' w ciagu $TimeoutSec s"
}

function Get-Shot {
    param([string]$Name)
    $src = Join-Path $shotDir $Name
    if (Test-Path -LiteralPath $src) { Copy-Item -LiteralPath $src -Destination (Join-Path $outRoot $Name) -Force }
    return (Join-Path $outRoot $Name)
}

Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
Copy-Item -LiteralPath $sourcePath -Destination (Join-Path $gameRoot "_work\Data\Worlds\$engineWorld") -Force

$res = [ordered]@{ phases = [ordered]@{} }
$gameProc = $null
try {
    foreach ($f in @($respFile, $logFile, $vobsFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gameProc = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false
    $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) {
        try { $p = Send-Cmd $gameProc 'ping' 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw }; Start-Sleep -Seconds 3 }
    }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Cmd $gameProc "open $engineWorld" $CommandTimeoutSec
    if (-not $op.ok) { throw "open nieudany" }
    Send-Cmd $gameProc 'suppress_menu on' | Out-Null
    $views = Send-Cmd $gameProc 'screen_views'
    $clr = Send-Cmd $gameProc 'screen_clear'
    $res.screen_views_children = $views.children
    $res.screen_clear_left = $clr.left
    Send-Cmd $gameProc 'freeze_world on' | Out-Null

    # Indeks pierwszego oCMobDoor (jak w regresji: wiersz listy konczacy sie na "\toCMobDoor").
    $list = Send-Cmd $gameProc 'list_vobs' 300
    $doorLine = Get-Content -LiteralPath $vobsFile | Where-Object { $_ -match "`toCMobDoor$" } | Select-Object -First 1
    $doorIndex = if ($doorLine) { [int](($doorLine -split "`t")[0]) } else { 0 }
    $res.door_index = $doorIndex
    if ($doorIndex -lt 1) { throw 'nie znaleziono oCMobDoor' }

    foreach ($phase in @('A', 'B')) {
        $ph = [ordered]@{}
        if ($phase -eq 'B') {
            # Pozycja i kierunek kamery gry z fazy A; cam_own tworzy VOb w punkcie (0,0,0), wiec trzeba go ustawic.
            $gcam = Send-Cmd $gameProc 'cam_info'
            $own = Send-Cmd $gameProc 'cam_own'
            $ph.cam_own = [bool]$own.ok
            $tx = [double]$gcam.pos[0] + 1000 * [double]$gcam.at[0]
            $ty = [double]$gcam.pos[1] + 1000 * [double]$gcam.at[1]
            $tz = [double]$gcam.pos[2] + 1000 * [double]$gcam.at[2]
            $args6 = @([double]$gcam.pos[0], [double]$gcam.pos[1], [double]$gcam.pos[2], $tx, $ty, $tz) | ForEach-Object { F $_ }
            $look = Send-Cmd $gameProc ('cam_look ' + ($args6 -join ' '))
            $ph.cam_look = [bool]$look.ok
            $ph.cam_pos_requested = @([double]$gcam.pos[0], [double]$gcam.pos[1], [double]$gcam.pos[2])
            $after = Send-Cmd $gameProc 'cam_info'
            $ph.cam_pos_actual = $after.pos
        }
        Send-Cmd $gameProc 'render' | Out-Null
        $null = Send-Cmd $gameProc "shot ctrl_${phase}_off.tga"
        $ph.off = Get-Shot "ctrl_${phase}_off.tga"
        $null = Send-Cmd $gameProc "shot ctrl_${phase}_off2.tga"
        $ph.off2 = Get-Shot "ctrl_${phase}_off2.tga"
        $add = Send-Cmd $gameProc ("vob_in_front " + (F $AddDistance) + " " + $doorIndex)
        $ph.add = [ordered]@{ ok = [bool]$add.ok; visual_set = [bool]$add.visual_set; pos = $add.pos; total_before = $add.total_before; total_after = $add.total_after }
        Send-Cmd $gameProc 'render' | Out-Null
        $proj = Send-Cmd $gameProc ("project " + (($add.pos | ForEach-Object { F $_ }) -join ' '))
        $ph.project = [ordered]@{ screen = $proj.screen; depth = $proj.depth; in_view = $proj.in_view }
        $null = Send-Cmd $gameProc "shot ctrl_${phase}_on.tga"
        $ph.on = Get-Shot "ctrl_${phase}_on.tga"
        $rm = Send-Cmd $gameProc 'vob_remove_added'
        $ph.removed = [bool]$rm.ok
        $res.phases[$phase] = $ph
    }
    if ($TorchSource) {
        # Faza C: ta sama poza co B (kamera wlasna nadal aktywna), VOb z wizualizacja zrodla przez vob_add_named.
        $ph = [ordered]@{ source = $TorchSource }
        if ($LookFrom -and $LookAt) {
            $lk = Send-Cmd $gameProc ('cam_look ' + $LookFrom + ' ' + $LookAt)
            $ph.look_from = $LookFrom
            $ph.look_at = $LookAt
            $ph.look_ok = [bool]$lk.ok
            Send-Cmd $gameProc 'render' | Out-Null
        }
        $ci = Send-Cmd $gameProc 'cam_info'
        $ph.cam_pos = @($ci.pos)
        $cx = [double]$ci.pos[0] + $AddDistance * [double]$ci.at[0]
        $cy = [double]$ci.pos[1] + $AddDistance * [double]$ci.at[1]
        $cz = [double]$ci.pos[2] + $AddDistance * [double]$ci.at[2]
        $ph.add = Send-Cmd $gameProc ('vob_add_named ' + ((@($cx, $cy, $cz) | ForEach-Object { F $_ }) -join ' ') + ' ' + $TorchSource + ' ZB_CTRL_TORCH')
        Send-Cmd $gameProc 'render' | Out-Null
        $null = Send-Cmd $gameProc 'shot ctrl_C_on.tga'
        $ph.on = Get-Shot 'ctrl_C_on.tga'
        # Ta sama poza bez obiektu: VOb przesuniety daleko (vob_place), zrzut jako odniesienie.
        $null = Send-Cmd $gameProc ('vob_place ZB_CTRL_TORCH ' + (F $cx) + ' -100000 ' + (F $cz))
        Send-Cmd $gameProc 'render' | Out-Null
        $null = Send-Cmd $gameProc 'shot ctrl_C_off.tga'
        $ph.off = Get-Shot 'ctrl_C_off.tga'
        $res.phases['C'] = $ph
    }
    # Wielokrotne pozy dla vob_add_named (jedno uruchomienie Gothica): kazda pozycja to "fx fy fz tx ty tz".
    $poseList = @($Poses -split ';' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    for ($pi = 0; $pi -lt $poseList.Count; $pi++) {
        $parts = @($poseList[$pi] -split '\s+' | Where-Object { $_ })
        if ($parts.Count -ne 6) { throw "poza ${pi}: oczekiwano 6 liczb, jest $($parts.Count)" }
        $ph = [ordered]@{ pose = $poseList[$pi] }
        $lk = Send-Cmd $gameProc ('cam_look ' + ($parts -join ' '))
        $ph.look_ok = [bool]$lk.ok
        Send-Cmd $gameProc 'render' | Out-Null
        $ci = Send-Cmd $gameProc 'cam_info'
        $ph.cam_pos = @($ci.pos)
        $ph.cam_at = @($ci.at)
        $cx = [double]$ci.pos[0] + $AddDistance * [double]$ci.at[0]
        $cy = [double]$ci.pos[1] + $AddDistance * [double]$ci.at[1]
        $cz = [double]$ci.pos[2] + $AddDistance * [double]$ci.at[2]
        $name = "ZB_POSE_$pi"
        $ph.add = Send-Cmd $gameProc ('vob_add_named ' + ((@($cx, $cy, $cz) | ForEach-Object { F $_ }) -join ' ') + ' ' + $TorchSource + ' ' + $name)
        Send-Cmd $gameProc 'render' | Out-Null
        $null = Send-Cmd $gameProc "shot pose${pi}_on.tga"
        $ph.on = Get-Shot "pose${pi}_on.tga"
        $null = Send-Cmd $gameProc ('vob_place ' + $name + ' ' + (F $cx) + ' -100000 ' + (F $cz))
        Send-Cmd $gameProc 'render' | Out-Null
        $null = Send-Cmd $gameProc "shot pose${pi}_off.tga"
        $ph.off = Get-Shot "pose${pi}_off.tga"
        $res.phases["P$pi"] = $ph
    }
    Send-Cmd $gameProc 'freeze_world off' | Out-Null
}
finally {
    if ($gameProc -and -not $gameProc.HasExited) { Stop-Process -Id $gameProc.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}

$jsonPath = Join-Path $outRoot 'control.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
