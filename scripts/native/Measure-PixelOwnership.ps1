# A3 (etap 3): przypisanie pikseli obrazu do VObow przez widocznosc (nie tylko raycast).
# Kandydaci z listy `preview` (wszystkie VOby, takze bez nazwy; flaga `visible` i `tree_index`).
# Dla wybranych: zrzut z obiektem, zrzut z ukrytym obiektem (vob_show_idx <tree_index> 0), szum z drugiego
# zrzutu w tej samej pozie. Piksele odslanianego obiektu w jego prostokacie to piksele, w ktorych obiekt jest
# najblizej kamery (wlasciciel pikseli). Zgodnosc: nazwa zwrocona przez silnik = nazwa z preview.
# Wynik: build\pixel-owner\<znacznik>\result.json. Oryginalne swiaty nie sa zapisywane.

[CmdletBinding()]
param(
    [string]$World = 'S3_FRAME.ZEN',
    [string]$Target = 'ZB_FRAME_TABLE',
    [double]$Az = 0,
    [double]$El = 25,
    [double]$Dist = 275,
    [int]$MaxObjects = 40000,
    [int]$TopN = 8,
    [int]$HiddenN = 4,
    [int]$Threshold = 6,
    [int]$PixelVisibleMin = 200,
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
$measure = Join-Path $PSScriptRoot 'Measure-FrameCoverage.py'
$conv = Join-Path $PSScriptRoot 'Convert-TgaToPng.py'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\pixel-owner\$stamp"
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

function Take-Shot {
    param($GameProc, [string]$Tag)
    [void](Send-Engine $GameProc 'render')
    $name = "po_$Tag.tga"
    [void](Send-Engine $GameProc "shot $name")
    $src = Join-Path $shotDir $name
    if (-not (Test-Path -LiteralPath $src)) { throw "Brak zrzutu $src" }
    $dst = Join-Path $outRoot $name
    Copy-Item -LiteralPath $src -Destination $dst -Force
    Remove-Item -LiteralPath $src -Force
    return $dst
}

Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
$res = [ordered]@{ world = $World; target = $Target; camera = [ordered]@{ az = $Az; el = $El; dist = $Dist }; listed = 0; visible_total = 0; name_match_checked = 0; name_match_ok = 0; objects = @(); error = $null }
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
    $pt = Send-Engine $gp ('vob_info ' + $Target)
    if (-not $pt.found) { throw "Brak VOba $Target w silniku" }
    $pp = @($pt.pos | ForEach-Object { [double]$_ })
    [void](Send-Engine $gp ('hero_teleport ' + ((@(($pp[0] - 150), ($pp[1] + 110), ($pp[2] - 150)) | ForEach-Object { F $_ }) -join ' ')))
    Start-Sleep -Milliseconds 2500
    $pose = Send-Engine $gp ("cam_pose $Target " + (F $Az) + ' ' + (F $El) + ' ' + (F $Dist))
    if (-not $pose.ok) { throw "cam_pose: $($pose.error)" }

    $base = Take-Shot $gp 'base'
    $base2 = Take-Shot $gp 'base2'
    [void](Send-Engine $gp ("preview po_preview.tga $MaxObjects") 600)
    Copy-Item -LiteralPath $previewFile -Destination (Join-Path $outRoot 'preview.json') -Force
    $pv = Get-Content -LiteralPath (Join-Path $outRoot 'preview.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $preview = @($pv.objects)
    $res.listed = $preview.Count
    $shotPrev = Join-Path $shotDir 'po_preview.tga'
    if (Test-Path -LiteralPath $shotPrev) { Remove-Item -LiteralPath $shotPrev -Force }

    # Kandydaci: VOby z wizualizacja i pudelkiem w calosci przed kamera; bez gracza.
    $cands = @($preview | Where-Object { $_.has_visual -and $_.center_front -and $_.bbox -ne $null -and $_.name -ne 'PC_HERO' } | ForEach-Object {
        $_ | Add-Member -NotePropertyName area -NotePropertyValue ([math]::Max(0, ($_.bbox[2] - $_.bbox[0]) * ($_.bbox[3] - $_.bbox[1]))) -Force; $_ })
    $res.visible_total = @($cands | Where-Object { $_.visible -eq $true }).Count
    $shown = @($cands | Where-Object { $_.visible -eq $true } | Sort-Object area -Descending | Select-Object -First $TopN)
    $hidden = @($cands | Where-Object { $_.visible -eq $false } | Sort-Object area -Descending | Select-Object -First $HiddenN)
    $chosen = @($shown) + @($hidden)

    foreach ($o in $chosen) {
        $roi = @([math]::Max(0, [int][math]::Floor([double]$o.bbox[0])), [math]::Max(0, [int][math]::Floor([double]$o.bbox[1])), [math]::Min(1599, [int][math]::Ceiling([double]$o.bbox[2])), [math]::Min(899, [int][math]::Ceiling([double]$o.bbox[3])))
        $row = [ordered]@{ name = [string]$o.name; tree_index = [int]$o.tree_index; class = [string]$o.class; visible = [bool]$o.visible; occluder = [string]$o.occluder; roi = $roi; area = [double]$o.area; owned = 0; noise = 0; owned_frac = 0.0; engine_name = ''; name_match = $null }
        if ($roi[2] -le $roi[0] -or $roi[3] -le $roi[1]) { $res.objects += $row; continue }
        $tag = "i" + [string]$o.tree_index
        $hide = Send-Engine $gp ("vob_show_idx " + [string]$o.tree_index + " 0")
        $row.engine_name = [string]$hide.name
        $row.name_match = ([string]$hide.name -eq [string]$o.name)
        $res.name_match_checked++
        if ($row.name_match) { $res.name_match_ok++ }
        $hid = Take-Shot $gp ("hid_" + $tag)
        [void](Send-Engine $gp ("vob_show_idx " + [string]$o.tree_index + " 1"))
        $roiArgs = @('--roi') + $roi
        $mHid = & $py $measure $base $hid --threshold $Threshold @roiArgs | ConvertFrom-Json
        $mNoise = & $py $measure $base $base2 --threshold $Threshold @roiArgs | ConvertFrom-Json
        $row.noise = [int]$mNoise.changed
        $row.owned = [math]::Max(0, [int]$mHid.changed - [int]$mNoise.changed)
        $row.owned_frac = if ($o.area -gt 0) { [math]::Round($row.owned / [double]$o.area, 4) } else { 0.0 }
        # Widocznosc z pikseli: obiekt odslania ponad PixelVisibleMin pikseli (ponad szum).
        $row.pixel_visible = ($row.owned -ge $PixelVisibleMin)
        Remove-Item -LiteralPath $hid -Force
        $res.objects += $row
    }
    $res.agreement = [ordered]@{
        threshold_px = $PixelVisibleMin
        same = @($res.objects | Where-Object { [bool]$_.visible -eq [bool]$_.pixel_visible }).Count
        total = @($res.objects).Count
        raycast_visible_pixel_hidden = @($res.objects | Where-Object { $_.visible -eq $true -and $_.pixel_visible -eq $false } | ForEach-Object { $_.tree_index }) -join ','
        raycast_hidden_pixel_visible = @($res.objects | Where-Object { $_.visible -eq $false -and $_.pixel_visible -eq $true } | ForEach-Object { $_.tree_index }) -join ','
    }
    # Zgodnosc: obiekty uznane za zaslonione (preview visible=false) nie powinny miec pikseli wlasnych;
    # widoczne powinny miec.
    $hiddenRows = @($res.objects | Where-Object { $_.visible -eq $false })
    $shownRows = @($res.objects | Where-Object { $_.visible -eq $true })
    $res.check = [ordered]@{
        hidden_with_pixels = @($hiddenRows | Where-Object { $_.owned -gt 0 }).Count
        hidden_total = $hiddenRows.Count
        shown_without_pixels = @($shownRows | Where-Object { $_.owned -eq 0 }).Count
        shown_total = $shownRows.Count
    }
    & $py $conv $base ([IO.Path]::ChangeExtension($base, '.png')) | Out-Null
    foreach ($f in @($base, $base2)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    Get-ChildItem -LiteralPath $outRoot -Filter 'po_*.tga' | Remove-Item -Force
    $res.result_dir = $outRoot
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
