# A1 (etap 3): polecenie `preview` - jeden zrzut klatki + lista VObow z rzutem ekranowym, pozycja swiata
# i prostokatem bounding boxa (gdy caly box jest przed kamera).
# Weryfikacja w jednej sesji Gothica, dwie pozy:
#   P1 - poza z wejsciowej kamery: wykrywamy, czy pick trafia w geometrie blizej niz obiekt (zaslonenie);
#   P2 - kamera 250 j. od wybranego nazwanego obiektu z wizualizacja (bez przeszkod): pick pod ekranowym
#        srodkiem ma zwrocic ten sam VOb (zgodnosc mapowania ekran <-> obiekt).
# Kopia robocza ma stala nazwe S3_PREVIEW.ZEN (nadpisywana). Wynik: build\preview-test\<znacznik>\.
# Uzycie: scripts\native\Invoke-PreviewFunctionalTest.ps1 [-Probe 12] [-MaxDepth 20000]

[CmdletBinding()]
param(
    [string]$SourceWorld = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [double[]]$Cam = @(26665, 522, -15959),
    [double[]]$Target = @(27665, 522, -15959),
    [int]$MaxObjects = 400,
    [int]$Probe = 12,
    [double]$MaxDepth = 20000,
    [double]$StandOff = 250,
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
$shotDir = Join-Path $system 'zenbridge-shots'
$previewFile = Join-Path $system 'zenbridge-preview.json'
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$inv = [Globalization.CultureInfo]::InvariantCulture
function F([double]$v) { return $v.ToString('0.######', $inv) }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\preview-test\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
$work = Join-Path $gameRoot '_work\Data\Worlds\S3_PREVIEW.ZEN'
Copy-Item -LiteralPath (Resolve-Path (Join-Path $root $SourceWorld)).Path -Destination $work -Force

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
        Start-Sleep -Milliseconds 200
    }
    throw "Brak odpowiedzi na '$Cmd'"
}

# Ustawia kamere, robi preview (zrzut + lista) i pick pod srodkami wybranych obiektow.
function Invoke-Pose {
    param($GameProc, [string]$Label, [double[]]$CamPos, [double[]]$TargetPos, [scriptblock]$Select)
    $look = Send-Engine $GameProc ('cam_look ' + ((@($CamPos[0], $CamPos[1], $CamPos[2], $TargetPos[0], $TargetPos[1], $TargetPos[2]) | ForEach-Object { F $_ }) -join ' '))
    $pv = Send-Engine $GameProc ("preview ${Label}.tga $MaxObjects") 300
    Copy-Item -LiteralPath $previewFile -Destination (Join-Path $outRoot "$Label.preview.json") -Force
    Copy-Item -LiteralPath (Join-Path $shotDir "$Label.tga") -Destination (Join-Path $outRoot "$Label.tga") -Force
    $json = Get-Content -LiteralPath (Join-Path $outRoot "$Label.preview.json") -Raw | ConvertFrom-Json
    $vp = $json.viewport
    $cands = @($json.objects | Where-Object { $_.name -ne '' -and $_.has_visual -and $_.center_front -and $_.bbox -ne $null -and $_.depth -lt $MaxDepth -and $_.center[0] -ge $vp[0] -and $_.center[0] -lt ($vp[0] + $vp[2]) -and $_.center[1] -ge $vp[1] -and $_.center[1] -lt ($vp[1] + $vp[3]) })
    $pick = @($cands | Sort-Object { ($_.bbox[2] - $_.bbox[0]) * ($_.bbox[3] - $_.bbox[1]) } -Descending | Select-Object -First $Probe)
    $rows = @()
    foreach ($o in $pick) {
        $px = [int][math]::Round($o.center[0]); $py = [int][math]::Round($o.center[1])
        $pk = Send-Engine $GameProc "pick $px $py 100000"
        $hit = [string]$pk.vob
        $rayDist = [double]$pk.distance
        $status = if ($hit -eq [string]$o.name) { 'match' } elseif ($rayDist -lt ([double]$o.depth - 1)) { 'occluded' } else { 'other' }
        $rows += [ordered]@{ name = [string]$o.name; class = [string]$o.class; pos = $o.pos; screen = @($px, $py); depth = $o.depth; pick_hit = $hit; pick_distance = $rayDist; status = $status; visible_trace = [string]$o.visible; occluder_trace = [string]$o.occluder; agree = (([string]$o.visible -eq 'true') -eq ($status -eq 'match')) }
    }
    $m = @($rows | Where-Object { $_.status -eq 'match' }).Count
    $oc = @($rows | Where-Object { $_.status -eq 'occluded' }).Count
    return [ordered]@{ label = $Label; cam = $CamPos; target = $TargetPos; listed = $pv.listed; in_view = $pv.in_view; candidates = $cands.Count; probes = $rows; match = $m; occluded = $oc; other = $rows.Count - $m - $oc }
}

$res = [ordered]@{ source = $SourceWorld; poses = @() }
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) {
        try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw }; Start-Sleep -Seconds 3 }
    }
    if (-not $ready) { throw 'brak ping' }
    $op = Send-Engine $gp 'open S3_PREVIEW.ZEN' $CommandTimeoutSec
    $res.open_ok = [bool]$op.ok
    Send-Engine $gp 'suppress_menu on' | Out-Null
    Send-Engine $gp 'screen_clear' | Out-Null
    Send-Engine $gp 'freeze_world on' | Out-Null
    Send-Engine $gp 'cam_own' | Out-Null

    $p1 = Invoke-Pose $gp 'pose1' $Cam $Target
    $res.poses += $p1

    # P2: wybor obiektu z wizualizacja z listy P1 (najblizszy); jesli brak, z listy kandydatow P1 (bez filtru odleglosci).
    $pool = @($p1.probes | Sort-Object depth)
    $pick2 = $null
    $json1 = Get-Content -LiteralPath (Join-Path $outRoot 'pose1.preview.json') -Raw | ConvertFrom-Json
    $vis = @($json1.objects | Where-Object { $_.name -ne '' -and $_.has_visual -and $_.pos -ne $null } | Sort-Object depth)
    if ($vis.Count -gt 0) { $pick2 = $vis[0] }
    if ($pick2) {
        $o = [double[]]$pick2.pos
        $dx = $Cam[0] - $o[0]; $dy = $Cam[1] - $o[1]; $dz = $Cam[2] - $o[2]
        $len = [math]::Sqrt($dx * $dx + $dy * $dy + $dz * $dz)
        $c2 = @(($o[0] + $dx / $len * $StandOff), ($o[1] + $dy / $len * $StandOff), ($o[2] + $dz / $len * $StandOff))
        $p2 = Invoke-Pose $gp 'pose2' $c2 $o
        $p2.focus = [string]$pick2.name
        $res.poses += $p2
    }
    Send-Engine $gp 'freeze_world off' | Out-Null
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
foreach ($p in $res.poses) {
    Write-Host ("{0}: listed {1}, in_view {2}, kandydaci {3}, zgodne {4}, zaslonione {5}, inne {6}" -f $p.label, $p.listed, $p.in_view, $p.candidates, $p.match, $p.occluded, $p.other)
}
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
