# A4: automatyczne ustawianie kamery w poblizu wskazanego obiektu (cam_near <nazwa> <odleglosc>).
# Dla kazdej odleglosci: cam_near, rzut obiektu (project), zrzut. Sprawdza: obiekt w kadrze i blisko srodka,
# a rzut (project) zgadza sie z pozycja kamery zwroconej przez cam_near. Wynik: build\cam-near\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$World = 'S3_FURN.ZEN',
    [string]$Name = 'BAU_901_BAUER',
    [string]$SpawnInstance = 'BAU_901_BAUER',
    [string]$SpawnWaypoint = 'TOT',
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
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$py = Join-Path $root 'build\tools\python\python.exe'
$conv = Join-Path $PSScriptRoot 'Convert-TgaToPng.py'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\cam-near\$stamp"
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
$inv = [Globalization.CultureInfo]::InvariantCulture
$Distances = @(300.0, 500.0, 600.0)
function F([double]$v) { return $v.ToString('0.######', $inv) }
$res = [ordered]@{ world = $World; name = $Name; runs = @() }
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    [void](Send-Engine $gp "open $World" 180)
    Send-Engine $gp 'suppress_menu on' | Out-Null
    [void](Send-Engine $gp 'screen_clear')
    Send-Engine $gp 'freeze_world on' | Out-Null
    [void](Send-Engine $gp 'cam_own')
    # Cel: NPC wstawiony przy waypoincie TOT (ta sama sciezka co w dzialajacym tescie NPC: teleport gracza, npc_spawn, zasiegi domyslne).
    if ($SpawnInstance) {
        $wi = Send-Engine $gp ('waypoint_info ' + $SpawnWaypoint)
        $wp = @($wi.pos | ForEach-Object { [double]$_ })
        $tp = Send-Engine $gp ('hero_teleport ' + ((@($wp[0], ($wp[1] + 110), $wp[2]) | ForEach-Object { F $_ }) -join ' '))
        $res.hero_teleport_ok = [bool]$tp.ok
        Start-Sleep -Milliseconds 2500
        $sp = Send-Engine $gp ('npc_spawn ' + $SpawnInstance + ' ' + $SpawnWaypoint)
        $t0 = Get-Date
        do { Start-Sleep -Milliseconds 1000; $vs = Send-Engine $gp ('vob_info ' + $SpawnInstance) } while (-not $vs.found -and ((Get-Date) - $t0).TotalSeconds -lt 30)
        $res.spawn_found = [bool]$vs.found
        $res.spawn_pos = $vs.pos
        $Name = $SpawnInstance
    }
    foreach ($d in $Distances) {
        $run = [ordered]@{ distance = $d }
        $cn = Send-Engine $gp ("cam_near $Name $d")
        $run.cam_near = $cn
        $run.clipped = $cn.clipped
        $run.clip_distance = $cn.clip_distance
        [void](Send-Engine $gp 'render')
        $vi = Send-Engine $gp "vob_info $Name"
        $pr = Send-Engine $gp ("project " + ((@($vi.pos | ForEach-Object { F ([double]$_) })) -join ' ') + " $Name")
        $run.project = $pr
        $shot = "camnear_$([int]$d).tga"
        [void](Send-Engine $gp "shot $shot")
        $src = Join-Path $shotDir $shot
        if (Test-Path -LiteralPath $src) {
            Copy-Item -LiteralPath $src -Destination (Join-Path $outRoot $shot) -Force
            & $py $conv (Join-Path $outRoot $shot) (Join-Path $outRoot ([IO.Path]::ChangeExtension($shot, '.png'))) | Out-Null
        }
        if (-not $pr.screen) { $run.error = 'project_no_screen'; $run.project_raw = $pr; $run.projection_match = $false; $res.runs += $run; continue }
        $sx = [double]$pr.screen[0]; $sy = [double]$pr.screen[1]
        $run.checks = [ordered]@{
            cam_ok = [bool]$cn.ok
            in_view = [bool]$pr.in_view
            near_centre = ([math]::Abs($sx - 800) -lt 150 -and [math]::Abs($sy - 450) -lt 200)
            cam_distance_matches = ([math]::Abs([double]$cn.distance - $d) -lt 0.5)
        }
        $run.projection_match = ($run.checks.Values | Where-Object { -not $_ } | Measure-Object).Count -eq 0
        $res.runs += $run
    }
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}
$res.projection_all_match = -not ($res.runs | Where-Object { -not $_.projection_match })
$res.visual_verified = $false
$res.note = "Only projection arithmetic is checked. Screenshots must be reviewed; a sky-only frame means the object is not visible."
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
& (Join-Path $PSScriptRoot 'Convert-Shots.ps1') -Path $outRoot
