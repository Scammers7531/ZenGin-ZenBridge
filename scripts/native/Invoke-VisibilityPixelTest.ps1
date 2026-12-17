# A3 (widocznosc z pikseli): dla kazdego ujecia robi zrzut z obiektem i zrzut bez niego (vob_show 0),
# porownuje piksele w obszarze obiektu. Obiekt widoczny -> obszar sie zmienia. Zasloniety -> nie zmienia sie.
# Wynik: build\visibility-pixel\<znacznik>\result.json. Wymaga S3_FURN.ZEN (Invoke-FurnishTest.ps1).

[CmdletBinding()]
param(
    [string]$World = 'S3_FURN.ZEN',
    [string]$Target = 'ZB_FURN_CHEST',
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180,
    [int]$Half = 70,
    [int]$Threshold = 16
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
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
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\visibility-pixel\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath (Join-Path $gameRoot "_work\Data\Worlds\S3_FURN.ZEN"))) { throw 'Brak S3_FURN.ZEN w _work (uruchom najpierw Invoke-FurnishTest.ps1)' }

$chest = @(84900.0, 5451.5, 33420.0)
$aimPoint = @(84900.0, 5465.0, 33420.0)
$views = @(
    [ordered]@{ tag = 'sw'; cam = @((84900.0 - 250), (5451.5 + 200), (33420.0 - 250)) },
    [ordered]@{ tag = 'ne'; cam = @((84900.0 + 250), (5451.5 + 200), (33420.0 + 250)) }
)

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
        Start-Sleep -Milliseconds 300
    }
    throw "Brak odpowiedzi na '$Cmd'"
}

Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
$res = [ordered]@{ world = $World; target = $Target; threshold = $Threshold; half = $Half; views = [ordered]@{} }
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Engine $gp "open $World" $CommandTimeoutSec
    $res.open_ok = [bool]$op.ok
    Send-Engine $gp 'suppress_menu on' | Out-Null
    $clr = Send-Engine $gp 'screen_clear'
    Send-Engine $gp 'freeze_world on' | Out-Null
    $own = Send-Engine $gp 'cam_own'
    $res.cam_own_ok = [bool]$own.ok
    foreach ($v in $views) {
        $c = $v.cam
        $null = Send-Engine $gp ('cam_look ' + ((@($c[0], $c[1], $c[2], $aimPoint[0], $aimPoint[1], $aimPoint[2]) | ForEach-Object { F $_ }) -join ' '))
        $null = Send-Engine $gp 'render'
        $pr = Send-Engine $gp ('project ' + ((@($chest[0], $chest[1], $chest[2]) | ForEach-Object { F $_ }) -join ' ') + " $Target")
        $nameA = "vis_$($v.tag)_with.tga"; $nameB = "vis_$($v.tag)_without.tga"
        $null = Send-Engine $gp "shot $nameA"
        $hide = Send-Engine $gp "vob_show $Target 0"
        $null = Send-Engine $gp 'render'
        $null = Send-Engine $gp "shot $nameB"
        $show = Send-Engine $gp "vob_show $Target 1"
        foreach ($n in @($nameA, $nameB)) {
            $src = Join-Path $shotDir $n
            if (Test-Path -LiteralPath $src) { Copy-Item -LiteralPath $src -Destination (Join-Path $outRoot $n) -Force }
        }
        $res.views[$v.tag] = [ordered]@{
            project = [ordered]@{ screen = $pr.screen; depth = $pr.depth; visible_by_ray = $pr.visible; occluder = $pr.occluder }
            hide_found = [bool]$hide.found; hide_before = $hide.before; hide_now = $hide.now
            restored = ([bool]$show.found -and ($show.now -eq $true))
            with = (Join-Path $outRoot $nameA); without = (Join-Path $outRoot $nameB)
        }
    }
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}

$py = Join-Path $root 'build\tools\python\python.exe'
$cmp = Join-Path $PSScriptRoot 'Compare-TgaRegion.py'
foreach ($tag in @($res.views.Keys)) {
    $vv = $res.views[$tag]
    # Rzut dziala w przestrzeni 1600x900, zrzut TGA ma 1440x900: skala X 0,9.
    $cx = [int]([math]::Round([double]$vv.project.screen[0] * 1440 / 1600))
    $cy = [int]([math]::Round([double]$vv.project.screen[1]))
    $json = & $py $cmp $vv.with $vv.without $cx $cy $Half $Half --threshold $Threshold
    $vv.pixel = ($json | ConvertFrom-Json)
    $vv.pixel_visible = ([double]$vv.pixel.region_changed_ratio -gt 0.02)
}
$res.visible_by_pixels_sw = $res.views['sw'].pixel_visible
$res.visible_by_pixels_ne = $res.views['ne'].pixel_visible
$res.hide_worked = [bool]($res.views.Values | ForEach-Object { $_.hide_found -and ($_.hide_now -eq $false) } | Where-Object { $_ } | Measure-Object).Count
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
