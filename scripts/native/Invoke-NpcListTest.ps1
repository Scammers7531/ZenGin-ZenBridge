# B6 (trwalosc NPC): lista spawnu NPC przechowywana obok swiata (<swiat>.zbnpc.json), nie w ZEN.
# Kazde otwarcie swiata w nowym procesie Gothica: wczytuje liste, teleportuje gracza obok kazdego waypointu,
# wstawia NPC (npc_spawn, zasiegi domyslne) i sprawdza vob_info. Dwa otwarcia = test trwalosci przez ponowne wczytanie.
# Wynik: build\npc-list\<znacznik>\result.json

[CmdletBinding()]
param(
    [string]$World = 'S3_FURN.ZEN',
    [string[]]$Spawns = @('BAU_901_BAUER:TOT'),
    [int]$Opens = 2,
    [double]$HeroHeight = 110.0,
    [int]$StartTimeoutSec = 900,
    [int]$WaitSec = 30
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
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$worldPath = Join-Path $gameRoot "_work\Data\Worlds\$World"
if (-not (Test-Path -LiteralPath $worldPath)) { throw "Brak swiata $worldPath" }
$listPath = [IO.Path]::ChangeExtension($worldPath, '.zbnpc.json')
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\npc-list\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot | Out-Null

# Lista spawnu jest czescia swiata (obok pliku .ZEN), nie czescia pliku ZEN.
$entries = @()
foreach ($sp in $Spawns) { $parts = $sp -split ':'; $entries += [ordered]@{ instance = $parts[0]; waypoint = $parts[1] } }
$doc = [ordered]@{ format = 'zenbridge-npc-spawns'; version = 1; world = $World; spawns = $entries }
[IO.File]::WriteAllText($listPath, ($doc | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding($false)))
$zenHashBefore = (Get-FileHash -LiteralPath $worldPath -Algorithm SHA256).Hash

function Send-Engine {
    param($GameProc, [string]$Cmd, [int]$TimeoutSec = 180)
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
$res = [ordered]@{ world = $World; list = $listPath; zen_sha256_before = $zenHashBefore; opens = @() }
for ($open = 1; $open -le $Opens; $open++) {
    $run = [ordered]@{ open = $open; spawns = @() }
    $gp = $null
    try {
        foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
        $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
        $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
        while (-not $ready -and (Get-Date) -lt $deadline) { try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { Start-Sleep -Seconds 3 } }
        if (-not $ready) { throw 'wtyczka nie odpowiada' }
        [void](Send-Engine $gp "open $World" 180)
        Send-Engine $gp 'suppress_menu on' | Out-Null
        # Wczytanie listy spawnu z pliku obok swiata.
        $list = Get-Content -LiteralPath $listPath -Raw | ConvertFrom-Json
        foreach ($e in @($list.spawns)) {
            $one = [ordered]@{ instance = $e.instance; waypoint = $e.waypoint }
            $wi = Send-Engine $gp ("waypoint_info " + $e.waypoint)
            if (-not $wi.found) { $one.error = 'waypoint_not_found'; $run.spawns += $one; continue }
            $wp = @($wi.pos | ForEach-Object { [double]$_ })
            $tp = Send-Engine $gp ('hero_teleport ' + ((@($wp[0], ($wp[1] + $HeroHeight), $wp[2]) | ForEach-Object { F $_ }) -join ' '))
            Start-Sleep -Milliseconds 2500
            $one.hero_teleport_ok = [bool]$tp.ok
            $sp = Send-Engine $gp ("npc_spawn " + $e.instance + " " + $e.waypoint)
            $one.spawn_ok = [bool]$sp.ok
            $vi = $null; $t0 = Get-Date
            while (((Get-Date) - $t0).TotalSeconds -lt $WaitSec) {
                $vi = Send-Engine $gp ("vob_info " + $e.instance)
                if ($vi.found) { break }
                Start-Sleep -Milliseconds 1000
            }
            $one.found = [bool]$vi.found
            $one.class = [string]$vi.class
            $one.pos = $vi.pos
            $one.wait_seconds = [math]::Round(((Get-Date) - $t0).TotalSeconds, 1)
            # Przesuniecie w plaszczyznie xz od waypointu (NPC od razu po wstawieniu moze sie ruszyc - zapisujemy wartosc).
            $one.offset_xz = if ($vi.found) { [math]::Round([math]::Sqrt([math]::Pow([double]$vi.pos[0] - $wp[0], 2) + [math]::Pow([double]$vi.pos[2] - $wp[2], 2)), 1) } else { $null }
            $one.near_waypoint = ($vi.found -and $one.offset_xz -le 200)
            $run.spawns += $one
        }
        $run.alive = [bool](Send-Engine $gp 'ping' 60).ok
    }
    catch { $run.error = $_.Exception.Message }
    finally {
        if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot ("native-open$open.log")) -Force }
    }
    $res.opens += $run
}
$res.zen_sha256_after = (Get-FileHash -LiteralPath $worldPath -Algorithm SHA256).Hash
$res.zen_unchanged = ($res.zen_sha256_after -eq $zenHashBefore)
$res.all_found = -not ($res.opens | Where-Object { $_.error -or ($_.spawns | Where-Object { -not $_.found }) })
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Zapisano: $(Join-Path $outRoot 'result.json')"
