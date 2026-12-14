# B6 (NPC przez silnik): npc_spawn wstawia instancje C_NPC z GOTHIC.DAT na waypoint (jak Wld_InsertNpc).
# Test: otwiera S3_FURN.ZEN, spawnuje BAU_901_BAUER na TOT, sprawdza odpowiedz, vob_info (klasa, pozycja
# blisko waypointu), zrzut z kamera przy NPC i czy gra dalej odpowiada. Wynik: build\npc-spawn\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$Instance = 'BAU_901_BAUER',
    [string]$Waypoint = 'TOT',
    [string]$World = 'S3_FURN.ZEN',
    [switch]$DefaultRanges,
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
$outRoot = Join-Path $root "build\npc-spawn\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null
if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath (Join-Path $gameRoot "_work\Data\Worlds\$World"))) { throw "Brak swiata $World w _work" }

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
$res = [ordered]@{ instance = $Instance; waypoint = $Waypoint; world = $World; engine = [ordered]@{}; checks = [ordered]@{} }
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Engine $gp "open $World" $CommandTimeoutSec
    $res.engine.open_ok = [bool]$op.ok
    Send-Engine $gp 'suppress_menu on' | Out-Null
    [void](Send-Engine $gp 'screen_clear')
    $res.engine.spawn_hook_before = Send-Engine $gp 'spawn_hook'
    # Domyslnie: zasiegi rozszerzone (tymczasowo, przywracane). -DefaultRanges: eksperyment z domyslnymi zasiegami.
    $tot = @(37896.812, 5489.539, 33678.422)
    if ($DefaultRanges) {
        # Eksperyment: kamera (nie gracz, ktorego vob_place nie przesuwa) przy TOT.
        [void](Send-Engine $gp 'cam_own')
        $c = @(($tot[0] + 300), ($tot[1] + 200), ($tot[2] + 300))
        $res.engine.cam_near = Send-Engine $gp ('cam_look ' + ((@($c[0], $c[1], $c[2], $tot[0], ($tot[1] + 50), $tot[2]) | ForEach-Object { F $_ }) -join ' '))
        Start-Sleep -Milliseconds 1500
    }
    $cmdLine = if ($DefaultRanges) { "npc_spawn $Instance $Waypoint" } else { "npc_spawn $Instance $Waypoint wide" }
    $sp = Send-Engine $gp $cmdLine
    $res.engine.spawn = $sp
    $res.engine.spawn_hook_immediate = Send-Engine $gp 'spawn_hook'
    $name = [string]$sp.name
    if ($sp.ok -and $name) {
        # Silnik wstawia NPC z listy spawnu w petli swiata: czekamy, az VOb pojawi sie w drzewie.
        $vi = $null; $t0 = Get-Date
        while (((Get-Date) - $t0).TotalSeconds -lt 30) {
            $vi = Send-Engine $gp "vob_info $name"
            if ($vi.found) { break }
            Start-Sleep -Milliseconds 1000
        }
        $res.engine.info = $vi
        $res.engine.wait_seconds = [math]::Round(((Get-Date) - $t0).TotalSeconds, 1)
        $res.engine.spawn_hook_after = Send-Engine $gp 'spawn_hook'
        $res.engine.hero = Send-Engine $gp 'vob_info PC_HERO'
        # Ustawienie pozycji po wstawieniu (vob_place) na wspolrzedne waypointu TOT; potem ponowny odczyt.
        $tot = @(37896.812, 5489.539, 33678.422)
        $res.engine.place = Send-Engine $gp ('vob_place ' + $name + ' ' + ((@($tot[0], $tot[1], $tot[2]) | ForEach-Object { F $_ }) -join ' '))
        Start-Sleep -Milliseconds 1500
        $res.engine.info_after_place = Send-Engine $gp "vob_info $name"
        # Kamera przy NPC: pozycja z vob_info po przesunieciu (odpowiedz npc_spawn ma 0,0,0).
        $p0 = @($res.engine['info_after_place'].pos | ForEach-Object { [double]$_ })
        [void](Send-Engine $gp 'cam_own')
        $cam = @(($p0[0] + 250), ($p0[1] + 200), ($p0[2] + 250))
        $aim = @($p0[0], ($p0[1] + 100), $p0[2])
        [void](Send-Engine $gp ('cam_look ' + ((@($cam[0], $cam[1], $cam[2], $aim[0], $aim[1], $aim[2]) | ForEach-Object { F $_ }) -join ' ')))
        [void](Send-Engine $gp 'render')
        [void](Send-Engine $gp 'shot npc_spawn.tga')
        $src = Join-Path $shotDir 'npc_spawn.tga'
        if (Test-Path -LiteralPath $src) { Copy-Item -LiteralPath $src -Destination (Join-Path $outRoot 'npc_spawn.tga') -Force }
    }
    # Przywrocenie zasiegow z przed testu i sprawdzenie, czy NPC zostaje w swiecie bez rozszerzen.
    $res.engine.restore = Send-Engine $gp 'spawn_ranges_restore'
    Start-Sleep -Milliseconds 3000
    $res.engine.info_after_restore = Send-Engine $gp "vob_info $name"
    $res.engine.hook_after_restore = Send-Engine $gp 'spawn_hook'
    $res.engine.alive_after_spawn = [bool](Send-Engine $gp 'ping' 60).ok
}
catch { $res.engine.error = $_.Exception.Message; $res.engine.exited = [bool]($gp -and $gp.HasExited) }
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}

$sp = $res.engine['spawn']
$ok = [bool]($sp -and $sp.ok)
$res.checks.spawn_ok = [ordered]@{ match = $ok }
$res.checks.name_returned = [ordered]@{ match = [bool]($sp -and $sp.name) }
$infoClass = if ($res.engine['info']) { [string]$res.engine['info'].class } else { '' }
$res.checks.engine_class_npc = [ordered]@{ engine = $infoClass; match = ($infoClass -eq 'oCNpc') }
$near = $false
$vp = $res.engine['info_after_place']
if ($vp -and $vp.found) {
    $wp = @($vp.pos | ForEach-Object { [double]$_ })
    $near = ([math]::Abs($wp[0] - 37896.812) + [math]::Abs($wp[2] - 33678.422)) -lt 5
}
$res.checks.near_waypoint = [ordered]@{ match = $near }
$res.checks.alive_after_spawn = [ordered]@{ match = [bool]$res.engine['alive_after_spawn'] }
$all = $true
foreach ($k in @($res.checks.Keys)) { if (-not $res.checks[$k].match) { $all = $false } }
$res.checks.all_match = $all
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
