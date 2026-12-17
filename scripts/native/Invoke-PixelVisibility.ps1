# A3 (wsadowo): widocznosc z pikseli dla listy VObow w jednym ujeciu kamery.
# Zrzut z wszystkimi obiektami, potem dla kazdego obiektu zrzut z tym jednym ukrytym (vob_show 0).
# Obiekt widoczny -> jego obszar na obrazie sie zmienia. Zasloniety -> nie zmienia sie.
# Uzycie: -World S3_FURN.ZEN -Names ZB_FURN_CHEST,NW_GOLEMCHEST -Cam "x y z" -Aim "x y z"
# Wynik: build\pixel-visibility\<znacznik>\result.json

[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$World,
    [Parameter(Mandatory)][string[]]$Names,
    [Parameter(Mandatory)][string]$Cam,
    [Parameter(Mandatory)][string]$Aim,
    [int]$Half = 70,
    [int]$Threshold = 16,
    [double]$MinRatio = 0.02,
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180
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
$py = Join-Path $root 'build\tools\python\python.exe'
$cmpPy = Join-Path $PSScriptRoot 'Compare-TgaRegion.py'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\pixel-visibility\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath (Join-Path $gameRoot "_work\Data\Worlds\$World"))) { throw "Brak swiata $World w _work" }
$Names = @($Names | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
$camV = @($Cam -split '\s+' | ForEach-Object { [double]::Parse($_, $inv) })
$aimV = @($Aim -split '\s+' | ForEach-Object { [double]::Parse($_, $inv) })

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
$res = [ordered]@{ world = $World; cam = $camV; aim = $aimV; half = $Half; threshold = $Threshold; min_ratio = $MinRatio; objects = [ordered]@{} }
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    [void](Send-Engine $gp "open $World" $CommandTimeoutSec)
    Send-Engine $gp 'suppress_menu on' | Out-Null
    [void](Send-Engine $gp 'screen_clear')
    Send-Engine $gp 'freeze_world on' | Out-Null
    [void](Send-Engine $gp 'cam_own')
    [void](Send-Engine $gp ('cam_look ' + ((@($camV[0], $camV[1], $camV[2], $aimV[0], $aimV[1], $aimV[2]) | ForEach-Object { F $_ }) -join ' ')))
    [void](Send-Engine $gp 'render')

    # Polozenia i rzut kazdego obiektu (z ignorowaniem wlasnej powierzchni).
    $pos = @{}
    foreach ($n in $Names) {
        $info = Send-Engine $gp "vob_info $n"
        if (-not $info.found) { $pos[$n] = $null; continue }
        $pr = Send-Engine $gp ('project ' + ((@($info.pos[0], $info.pos[1], $info.pos[2]) | ForEach-Object { F $_ }) -join ' ') + " $n")
        $pos[$n] = [ordered]@{ pos = @($info.pos); screen = $pr.screen; ray_visible = $pr.visible; ray_occluder = $pr.occluder }
    }
    $withName = 'pv_all.tga'
    [void](Send-Engine $gp "shot $withName")
    foreach ($n in $Names) {
        if (-not $pos[$n]) { $res.objects[$n] = [ordered]@{ found = $false }; continue }
        $hide = Send-Engine $gp "vob_show $n 0"
        [void](Send-Engine $gp 'render')
        $shotName = "pv_without_$($n -replace '[^A-Za-z0-9_]','_').tga"
        [void](Send-Engine $gp "shot $shotName")
        [void](Send-Engine $gp "vob_show $n 1")
        $src = Join-Path $shotDir $shotName
        if (Test-Path -LiteralPath $src) { Copy-Item -LiteralPath $src -Destination (Join-Path $outRoot $shotName) -Force }
        $res.objects[$n] = [ordered]@{ found = $true; hide_ok = [bool]$hide.found; screen = $pos[$n].screen; ray_visible = $pos[$n].ray_visible; ray_occluder = $pos[$n].ray_occluder; without = (Join-Path $outRoot $shotName) }
    }
    $srcAll = Join-Path $shotDir $withName
    if (Test-Path -LiteralPath $srcAll) { Copy-Item -LiteralPath $srcAll -Destination (Join-Path $outRoot $withName) -Force }
    $res.with = (Join-Path $outRoot $withName)
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}

foreach ($n in @($res.objects.Keys)) {
    $o = $res.objects[$n]
    if (-not $o.found) { continue }
    # Rzut w przestrzeni 1600x900, zrzut TGA 1440x900: skala X 0,9.
    $cx = [int]([math]::Round([double]$o.screen[0] * 1440 / 1600))
    $cy = [int]([math]::Round([double]$o.screen[1]))
    $json = & $py $cmpPy $res.with $o.without $cx $cy $Half $Half --threshold $Threshold
    $cmp = $json | ConvertFrom-Json
    $o.pixel = $cmp
    $o.visible_by_pixels = ([double]$cmp.region_changed_ratio -ge $MinRatio)
    $o.ray_agrees_with_pixels = ([bool]$o.ray_visible -eq $o.visible_by_pixels)
}
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
