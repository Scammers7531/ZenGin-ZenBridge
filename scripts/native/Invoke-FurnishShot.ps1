# Wizualna weryfikacja urzadzonej lokacji (punkt 3 celu): otwiera S3_FURN.ZEN w silniku, ustawia kamere
# kilka metrow od skrzyni ZB_FURN_CHEST i swiatla ZB_FURN_LIGHT, robi zrzuty i sprawdza przez "project",
# czy oba obiekty sa w kadrze. Wynik: build\furnish\shot-<znacznik>\ (result.json, zrzuty .tga, native.log).

[CmdletBinding()]
param(
    [string]$World = 'S3_FURN.ZEN',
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
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\furnish\shot-$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath (Join-Path $gameRoot "_work\Data\Worlds\$World"))) { throw "Brak swiata $World w _work (uruchom najpierw Invoke-FurnishTest.ps1)" }

$chest = @(84900.0, 5451.5, 33420.0)
$light = @(84900.0, 5480.0, 33420.0)
# Dwa ujecia: od poludniowego zachodu i od polnocnego wschodu, z gory, w odleglosci ok. 350 jednostek.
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

$res = [ordered]@{ world = $World; views = [ordered]@{} }
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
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
    $res.screen_clear_left = $clr.left
    Send-Engine $gp 'freeze_world on' | Out-Null
    # Ujecia kieruja sie na srodek miedzy skrzynia a swiatlem, zeby oba obiekty byly w kadrze.
    $target = @(84900.0, 5465.0, 33420.0)
    $own = Send-Engine $gp 'cam_own'
    $res.cam_own_ok = [bool]$own.ok
    foreach ($v in $views) {
        $c = $v.cam
        $look = Send-Engine $gp ('cam_look ' + ((@($c[0], $c[1], $c[2], $target[0], $target[1], $target[2]) | ForEach-Object { F $_ }) -join ' '))
        Send-Engine $gp 'render' | Out-Null
        $pc = Send-Engine $gp ('project ' + ((@($chest[0], $chest[1], $chest[2]) | ForEach-Object { F $_ }) -join ' ') + ' ZB_FURN_CHEST')
        $pl = Send-Engine $gp ('project ' + ((@($light[0], $light[1], $light[2]) | ForEach-Object { F $_ }) -join ' ') + ' ZB_FURN_LIGHT')
        $shotName = "furnish_$($v.tag).tga"
        Send-Engine $gp "shot $shotName" | Out-Null
        $src = Join-Path $shotDir $shotName
        $dst = Join-Path $outRoot $shotName
        if (Test-Path -LiteralPath $src) { Copy-Item -LiteralPath $src -Destination $dst -Force }
        $res.views[$v.tag] = [ordered]@{
            cam_look_ok = [bool]$look.ok
            chest_projection = [ordered]@{ screen = $pc.screen; depth = $pc.depth; in_view = $pc.in_view; visible = $pc.visible; occluder = $pc.occluder; hit = $pc.hit }
            light_projection = [ordered]@{ screen = $pl.screen; depth = $pl.depth; in_view = $pl.in_view; visible = $pl.visible; occluder = $pl.occluder; hit = $pl.hit }
            shot = $dst; shot_exists = (Test-Path -LiteralPath $dst)
        }
    }
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}
$allIn = $true
foreach ($k in $res.views.Keys) {
    $vv = $res.views[$k]
    if (-not ($vv.chest_projection.in_view -and $vv.light_projection.in_view -and $vv.shot_exists)) { $allIn = $false }
}
$res.all_in_view_and_shot = $allIn
# Zgodnosc z obrazem: ujecie SW pokazuje skrzynie (widoczna), ujecie NE pokazuje niebo (zaslonieta).
$swVis = [bool]$res.views['sw'].chest_projection.visible
$neVis = [bool]$res.views['ne'].chest_projection.visible
$res.visibility_matches_screenshots = [ordered]@{ sw_expected_visible = $true; sw_visible = $swVis; ne_expected_visible = $false; ne_visible = $neVis; match = ($swVis -eq $true -and $neVis -eq $false) }
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
