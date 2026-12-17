# Sekcja 3 (etap 1): weryfikacja w oryginalnym silniku swiata urzadzonego przez Prepare-FurnishTest.ps1.
# Otwiera S3_FURN_TEST.ZEN, sprawdza w `preview` pozycje dodanych VObow (dopasowanie po pozycji, bo w swiecie sa
# stare obiekty o tych samych nazwach), robi zrzut kadru z miejscem i zapisuje wynik.
# Wynik: build\furnish-test\engine-<znacznik>\result.json oraz zrzut PNG.
[CmdletBinding()]
param(
    [string]$World = 'S3_FURN_TEST.ZEN',
    [string]$Anchor = 'ZB_PLACE_TEST',
    [double]$Az = 0,
    [double]$El = 25,
    [double]$Dist = 275,
    [int]$MaxObjects = 40000,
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
$shotDir = Join-Path $system 'zenbridge-shots'
$previewFile = Join-Path $system 'zenbridge-preview.json'
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$py = Join-Path $root 'build\tools\python\python.exe'
$conv = Join-Path $PSScriptRoot 'Convert-TgaToPng.py'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\furnish-test\engine-$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }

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
$res = [ordered]@{ world = $World; checks = [ordered]@{}; objects = @(); error = $null }
$gp = $null
try {
    foreach ($f in @($respFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    [void](Send-Engine $gp "open $World" 240)
    [void](Send-Engine $gp 'suppress_menu on')
    [void](Send-Engine $gp 'screen_clear')
    [void](Send-Engine $gp 'freeze_world on')
    [void](Send-Engine $gp 'cam_own')
    $pt = Send-Engine $gp ('vob_info ' + $Anchor)
    if (-not $pt.found) { throw "Brak kotwicy $Anchor w silniku" }
    $pp = @($pt.pos | ForEach-Object { [double]$_ })
    [void](Send-Engine $gp ('hero_teleport ' + ((@(($pp[0] - 150), ($pp[1] + 110), ($pp[2] - 150)) | ForEach-Object { F $_ }) -join ' ')))
    Start-Sleep -Milliseconds 2500
    $pose = Send-Engine $gp ("cam_pose $Anchor " + (F $Az) + ' ' + (F $El) + ' ' + (F $Dist))
    if (-not $pose.ok) { throw "cam_pose: $($pose.error)" }
    [void](Send-Engine $gp 'render')
    [void](Send-Engine $gp 'shot furnish_engine.tga')
    $src = Join-Path $shotDir 'furnish_engine.tga'
    if (-not (Test-Path -LiteralPath $src)) { throw "Brak zrzutu $src" }
    $tga = Join-Path $outRoot 'furnish_engine.tga'
    Copy-Item -LiteralPath $src -Destination $tga -Force
    Remove-Item -LiteralPath $src -Force
    & $py $conv $tga ([IO.Path]::ChangeExtension($tga, '.png')) | Out-Null
    Remove-Item -LiteralPath $tga -Force

    # Obiekty w silniku: lista z `preview`, dopasowanie po pozycji (tolerancja 0,5).
    [void](Send-Engine $gp ("preview po_furn.tga $MaxObjects") 600)
    Copy-Item -LiteralPath $previewFile -Destination (Join-Path $outRoot 'preview.json') -Force
    $pv = Get-Content -LiteralPath (Join-Path $outRoot 'preview.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $shotPrev = Join-Path $shotDir 'po_furn.tga'
    if (Test-Path -LiteralPath $shotPrev) { Remove-Item -LiteralPath $shotPrev -Force }
    $expected = [ordered]@{
        ZB_FURN_LIGHT = @{ class = 'zCVobLight'; pos = @(30232.0, 5311.4, -15023.0) }
        ZB_FURN_SOUND = @{ class = 'zCVobSound'; pos = @(30292.0, 5221.4, -15023.0) }
        ZB_FURN_WP    = @{ class = 'zCVobStartpoint'; pos = @(30172.0, 5196.4, -14963.0) }
        ZB_FURN_TRIG  = @{ class = 'zCTrigger'; pos = @(30172.0, 5196.4, -15083.0) }
        ZB_FURN_MOVER = @{ class = 'zCMover'; pos = @(30292.0, 5196.4, -15083.0) }
    }
    foreach ($k in $expected.Keys) {
        $e = $expected[$k]
        $hit = @($pv.objects | Where-Object {
            $p = @($_.pos | ForEach-Object { [double]$_ })
            ($p.Count -eq 3) -and ([math]::Abs($p[0] - $e.pos[0]) -le 0.5) -and ([math]::Abs($p[1] - $e.pos[1]) -le 0.5) -and ([math]::Abs($p[2] - $e.pos[2]) -le 0.5)
        })
        $res.objects += [ordered]@{ name = $k; expected_pos = $e.pos; engine_hits = $hit.Count; engine_names = @($hit | ForEach-Object { [string]$_.name }); engine_classes = @($hit | ForEach-Object { [string]$_.class }); class_match = (@($hit | Where-Object { [string]$_.class -eq $e.class }).Count -ge 1) }
    }
    $res.checks.listed = $pv.listed
    $res.checks.all_found_by_position = (@($res.objects | Where-Object { $_.engine_hits -ge 1 }).Count -eq $expected.Count)
    $res.checks.all_class_match = (@($res.objects | Where-Object { $_.class_match }).Count -eq $expected.Count)
    $res.checks.note = 'Dopasowanie po pozycji; w swiecie sa tez stare obiekty o tych samych nazwach (ZB_FURN_LIGHT/CHEST) z wczesniejszych testow.'
    $res.screenshot = Join-Path $outRoot 'furnish_engine.png'
}
catch {
    $res.error = $_.Exception.Message
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force }
    $res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
}
Write-Host "Wynik: $(Join-Path $outRoot 'result.json')"
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
