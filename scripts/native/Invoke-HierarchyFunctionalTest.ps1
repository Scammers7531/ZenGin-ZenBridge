# Test hierarchii VObow (etap 2, punkt 2 kolejnosci): czy zmiana rodzica zrobiona offline trafia do silnika
# bez zmiany pozycji w swiecie.
#
# Kroki:
#   1. offline: odczyt dziecka (mover o unikalnej nazwie) i rodzica (inny mover o unikalnej nazwie),
#   2. offline: reparent_object (dziecko -> rodzic) na kopii w edycji, zapis do NOWEGO pliku (binsafe),
#   3. silnik: kopia zapisu w _work, vob_info dziecka -> pole parent i pos,
#   4. porownanie: parent (silnik) == nazwa rodzica; pos (silnik) == pozycja offline przed i po.
#
# Wynik: build\hierarchy-test\<znacznik>\result.json (zrzut odpowiedzi silnika w native.log)
# Uzycie: scripts\native\Invoke-HierarchyFunctionalTest.ps1

[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN',
    [string]$ChildName = 'EVT_XARDAS_SECRET_01',
    [string]$ParentName = 'EVT_VINOKELLEREI_MOVER',
    [int]$StartTimeoutSec = 900,
    [int]$CommandTimeoutSec = 180
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\native\NativeHarnessGuards.ps1')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$inv = [Globalization.CultureInfo]::InvariantCulture

$gameRoot = Join-Path $root 'sandbox\native-regression\game'
$system = Join-Path $gameRoot 'System'
$exe = Join-Path $system 'Gothic2.exe'
$cmdFile = Join-Path $system 'zenbridge-command.txt'
$cmdTmp = Join-Path $system 'zenbridge-command.tmp'
$respFile = Join-Path $system 'zenbridge-response.json'
$logFile = Join-Path $system 'zenbridge-native.log'
$pluginBuilt = Join-Path $root 'build\integration-native-x86\Release\ZenBridgeNative.dll'
$pluginInstalled = Join-Path $system 'Autorun\ZenBridgeNative.dll'
$sourcePath = Join-Path $root $Source
$backupDir = Join-Path $root 'sandbox\save-test\waypoint-height\backups'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\hierarchy-test\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\hierarchy\$stamp"
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir | Out-Null
$out = Join-Path $saveDir 'NEWWORLD_HIER.ZEN'

if (-not (Test-Path -LiteralPath $exe)) { throw "Brak $exe" }
if (-not (Test-Path -LiteralPath $pluginBuilt)) { throw "Brak wtyczki $pluginBuilt" }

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
            if ($text.Length -gt 0) {
                try { $obj = $text | ConvertFrom-Json } catch { $obj = $null }
                if ($obj -and $obj.command -eq $cmdName) { return $obj }
            }
        }
        if ($GameProc.HasExited) { throw "Gra zakonczyla dzialanie podczas: $Cmd" }
        if (@(Get-GameModalDialogs -ProcessId $GameProc.Id).Count -gt 0) { throw "Okno modalne blokuje gre podczas '$Cmd'" }
        Start-Sleep -Milliseconds 200
    }
    throw "Brak odpowiedzi na '$Cmd' w ciagu $TimeoutSec s"
}

function Find-Exact($client, $session, [string]$name) {
    $hits = @((Invoke-Offline $client 'find_vobs' @{ session = $session; name_contains = $name; limit = 50 }).objects)
    $exact = @($hits | Where-Object { $_.name -eq $name })
    if ($exact.Count -ne 1) { throw "nazwa '$name' nie jest unikalna offline (dokladnych trafien: $($exact.Count))" }
    return $exact[0]
}

$res = [ordered]@{ child = $ChildName; parent = $ParentName; source = $sourcePath; save = $out }
$client = New-OfflineClient -Root $root
try {
    $s = (Invoke-Offline $client 'open_world' @{ path = $sourcePath }).session
    $child = Find-Exact $client $s $ChildName
    $parent = Find-Exact $client $s $ParentName
    $cobj = Invoke-Offline $client 'get_object' @{ session = $s; id = $child.id }
    $res.child_id = $child.id; $res.parent_id = $parent.id
    $res.parent_id_before = $cobj.parent_id
    $res.pos_before = @($cobj.position | ForEach-Object { [double]$_ })

    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    Invoke-Offline $client 'reparent_object' @{ session = $s; id = $child.id; new_parent_id = $parent.id } | Out-Null
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $save = Invoke-Offline $client 'save_experimental' @{
        session = $s; output = $out; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe'
    }
    $res.save_differences = [int]$save.verification.differences
    $res.save_mesh_preserved = [bool]$save.mesh_preserved
}
finally {
    if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() }
}

$client = New-OfflineClient -Root $root
try {
    # Identyfikatory VObow nie sa stabilne miedzy zapisem a ponownym otwarciem: dziecko i rodzica szukamy po nazwie.
    $s2 = (Invoke-Offline $client 'open_world' @{ path = $out }).session
    $c2 = Find-Exact $client $s2 $ChildName
    $p2 = Invoke-Offline $client 'get_object' @{ session = $s2; id = $c2.parent_id }
    $res.parent_name_after_offline = $p2.name
    $res.parent_id_after_offline = $c2.parent_id
    $res.pos_after_offline = @($c2.position | ForEach-Object { [double]$_ })
}
finally {
    if ($client.Process -and -not $client.Process.HasExited) { $client.Process.Kill() }
}

$engineWorld = 'S3_HIER.ZEN'
Copy-Item -LiteralPath $out -Destination (Join-Path $gameRoot "_work\Data\Worlds\$engineWorld") -Force
Copy-Item -LiteralPath $pluginBuilt -Destination $pluginInstalled -Force
$gp = $null
try {
    foreach ($f in @($respFile, $logFile)) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $gp = Start-Process -FilePath $exe -WorkingDirectory $system -PassThru
    $ready = $false; $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    while (-not $ready -and (Get-Date) -lt $deadline) {
        try { $p = Send-Engine $gp 'ping' 20; $ready = [bool]$p.ok } catch { if ($_.Exception.Message -like 'Okno modalne*') { throw }; Start-Sleep -Seconds 3 }
    }
    if (-not $ready) { throw 'wtyczka nie odpowiada' }
    $op = Send-Engine $gp "open $engineWorld" $CommandTimeoutSec
    $res.open_ok = [bool]$op.ok
    Send-Engine $gp 'suppress_menu on' | Out-Null
    $vi = Send-Engine $gp "vob_info $ChildName"
    $res.engine = [ordered]@{ found = [bool]$vi.found; name = $vi.name; parent = $vi.parent; pos = @($vi.pos | ForEach-Object { [double]$_ }) }
}
finally {
    if ($gp -and -not $gp.HasExited) { Stop-Process -Id $gp.Id -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $logFile) { Copy-Item -LiteralPath $logFile -Destination (Join-Path $outRoot 'native.log') -Force }
}

function Max-Abs($a, $b) { $d = 0.0; for ($i = 0; $i -lt 3; $i++) { $x = [math]::Abs($a[$i] - $b[$i]); if ($x -gt $d) { $d = $x } }; return $d }
$res.pos_diff_engine_vs_offline_before = Max-Abs $res.engine.pos $res.pos_before
$res.pos_diff_offline_before_after = Max-Abs $res.pos_after_offline $res.pos_before
$res.verdict = if ($res.engine.found -and $res.engine.parent -eq $ParentName -and $res.pos_diff_engine_vs_offline_before -lt 0.01 -and $res.parent_name_after_offline -eq $ParentName) { 'PASS' } else { 'FAIL' }

$jsonPath = Join-Path $outRoot 'result.json'
$res | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding UTF8
Write-Host "Zapisano: $jsonPath"
Write-Host ("verdict={0} engine_parent='{1}' pos_diff={2:G6}" -f $res.verdict, $res.engine.parent, $res.pos_diff_engine_vs_offline_before)
