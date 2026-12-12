# Rozszerzony przebieg PowerShell 7 (odstępstwo od scripts/acceptance-real-worlds.py, bo brak Pythona).
# Działa WYŁĄCZNIE na kopiach światów i odczytuje archiwa VDF / DAT z katalogu gry tylko do odczytu.
# Zbiera pełne statystyki walidacji (bez limitu 20), zasoby VDF, skrypty DAT, cykl zapisu i edycji
# oraz próbę ponownego odczytu wyniku.
param(
    [Parameter(Mandatory)][string]$Exe,
    [Parameter(Mandatory)][string[]]$World,
    [Parameter(Mandatory)][string]$DataDir,       # katalog z VDF (tylko odczyt), np. game\Data
    [Parameter(Mandatory)][string]$ScriptsDat,   # np. game\_work\Data\Scripts\_compiled\GOTHIC.DAT
    [Parameter(Mandatory)][string]$OutDir,
    [int]$TimeoutSec = 900
)

$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$vdfs = @('Textures.vdf','Meshes.vdf','Anims.vdf','Sounds.vdf','Worlds.vdf','Textures_Addon.vdf','Meshes_Addon.vdf','Anims_Addon.vdf','Sounds_Addon.vdf','Worlds_Addon.vdf','Speech_Addon.vdf','SystemPack.vdf') | ForEach-Object { Join-Path $DataDir $_ } | Where-Object { Test-Path $_ }
$datDir = Split-Path $ScriptsDat -Parent
$dats = @('GOTHIC.DAT','PARTICLEFX.DAT','FIGHT.DAT','MENU.DAT','SFX.DAT','MUSIC.DAT','CAMERA.DAT') | ForEach-Object { Join-Path $datDir $_ } | Where-Object { Test-Path $_ }

function New-Cli {
    $psi = [System.Diagnostics.ProcessStartInfo]::new($Exe)
    $psi.RedirectStandardInput = $true; $psi.RedirectStandardOutput = $true; $psi.UseShellExecute = $false
    $psi.StandardOutputEncoding = [System.Text.Encoding]::UTF8
    [System.Diagnostics.Process]::Start($psi)
}
$script:n = 0
function Invoke-Cli($p, [string]$command, [hashtable]$params = @{}) {
    $script:n++
    $p.StandardInput.WriteLine((@{ id = $script:n; command = $command; params = $params } | ConvertTo-Json -Depth 20 -Compress))
    $p.StandardInput.Flush()
    $t = $p.StandardOutput.ReadLineAsync()
    if (-not $t.Wait($TimeoutSec * 1000)) { try { $p.Kill() } catch {}; return @{ ok = $false; error = @{ code = 'cli_timeout' } } }
    if ($null -eq $t.Result) { return @{ ok = $false; error = @{ code = 'cli_died' } } }
    return ($t.Result | ConvertFrom-Json -AsHashtable -Depth 60)
}
function Get-Sha($path) { (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash }
function Err($x) { if ($x.ok) { $null } else { $x.error } }

$report = @()
foreach ($w in $World) {
    $name = [System.IO.Path]::GetFileNameWithoutExtension($w)
    $res = [ordered]@{ world = (Split-Path $w -Leaf); steps = [ordered]@{} }
    $shaIn = Get-Sha $w
    $p = New-Cli
    foreach ($v in $vdfs) { $m = Invoke-Cli $p 'asset_mount' @{ path = $v }; $res.steps["mount_$(Split-Path $v -Leaf)"] = @{ ok = [bool]$m.ok; error = (Err $m) } }
    foreach ($d in $dats) { $sd = Invoke-Cli $p 'script_load' @{ path = $d }; $res.steps["script_load_$(Split-Path $d -Leaf)"] = @{ ok = [bool]$sd.ok; error = (Err $sd) } }

    $o = Invoke-Cli $p 'open_world' @{ path = $w }
    if (-not $o.ok) { $res.steps.open = @{ ok = $false; error = $o.error }; $report += $res; $p.Kill(); continue }
    $sid = $o.result.session

    # 1. Pełna walidacja: wszystkie przypadki, zliczone po komunikacie
    $v = Invoke-Cli $p 'validate_world' @{ session = $sid }
    $issues = @($v.result.issues)
    $byMsg = $issues | Group-Object { $_.severity + ': ' + $_.message } | Sort-Object Count -Descending | ForEach-Object { @{ key = $_.Name; count = $_.Count } }
    $res.steps.validate_full = @{ ok = [bool]$v.ok; errors = @($issues | Where-Object severity -eq 'error').Count; warnings = @($issues | Where-Object severity -ne 'error').Count; by_message = $byMsg }

    # 2. Zasoby świata względem zamontowanych VDF
    $a = Invoke-Cli $p 'check_world_assets' @{ session = $sid; limit = 100000 }
    $res.steps.check_world_assets = @{ ok = [bool]$a.ok; result = $(if ($a.ok) { $a.result } else { $a.error }) }

    # 3. Odwołania skryptów Daedalusa
    $cs = Invoke-Cli $p 'check_world_scripts' @{ session = $sid; limit = 100000 }
    $res.steps.check_world_scripts = @{ ok = [bool]$cs.ok; result = $(if ($cs.ok) { $cs.result } else { $cs.error }) }

    # 4. Zapis bez zmian (oczekiwane: odmowa przy błędach walidacji)
    $tag = $name
    $outUnchanged = Join-Path $OutDir "$($tag)_unchanged.zen"
    if (Test-Path $outUnchanged) { Remove-Item $outUnchanged -Force }
    $s1 = Invoke-Cli $p 'save_experimental' @{ session = $sid; output = $outUnchanged; enabled = $true; backup_dir = (Join-Path $OutDir 'backup') }
    $res.steps.save_unchanged = @{ ok = [bool]$s1.ok; differences = $s1.result.verification.differences; error = (Err $s1) }

    # 5. Kontrolowana edycja kilku obiektów (przesunięcie o 1 jednostkę na 3 VOby z pierwszej strony hierarchii)
    $ids = @($issues | Where-Object { $_.id -match '^vob:' } | ForEach-Object { $_.id } | Select-Object -Unique -First 3)
    $b = Invoke-Cli $p 'begin_edit' @{ session = $sid }
    $moved = @()
    foreach ($id in 1..3 | ForEach-Object { 'vob:' + (2 + $_) }) {
        $g = Invoke-Cli $p 'get_object' @{ session = $sid; id = $id }
        if ($g.ok) { $pos = $g.result.position; $mv = Invoke-Cli $p 'move_object' @{ session = $sid; id = $id; position = @(($pos[0] + 1), $pos[1], $pos[2]) }; $moved += @{ id = $id; ok = [bool]$mv.ok; error = (Err $mv) } }
    }
    $c = Invoke-Cli $p 'commit_edit' @{ session = $sid }
    $res.steps.edit = @{ begin_ok = [bool]$b.ok; moves = $moved; commit_ok = [bool]$c.ok; commit_error = (Err $c) }

    # 6. Ponowny zapis po edycji
    $outEdited = Join-Path $OutDir "$($tag)_edited.zen"
    if (Test-Path $outEdited) { Remove-Item $outEdited -Force }
    $s2 = Invoke-Cli $p 'save_experimental' @{ session = $sid; output = $outEdited; enabled = $true; backup_dir = (Join-Path $OutDir 'backup') }
    $res.steps.save_edited = @{ ok = [bool]$s2.ok; differences = $s2.result.verification.differences; error = (Err $s2); output_bytes = $(if (Test-Path $outEdited) { (Get-Item $outEdited).Length } else { $null }) }

    # 7. Porównanie wejścia z wynikiem, jeśli zapis się powiódł
    if (Test-Path $outEdited) {
        $cmp = Invoke-Cli $p 'compare_worlds' @{ path_a = $w; path_b = $outEdited }
        $res.steps.compare_input_vs_edited = @{ ok = [bool]$cmp.ok; result = $(if ($cmp.ok) { $cmp.result } else { $cmp.error }) }
    }
    Invoke-Cli $p 'close_world' @{ session = $sid } | Out-Null
    try { $p.StandardInput.Close(); $p.WaitForExit(10000) | Out-Null } catch {}
    try { if (-not $p.HasExited) { $p.Kill() } } catch {}

    $res.input_sha_unchanged = ((Get-Sha $w) -eq $shaIn)
    $report += $res
}

$path = Join-Path $OutDir 'extended_report.json'
$report | ConvertTo-Json -Depth 80 | Set-Content -Encoding UTF8 -LiteralPath $path
"Raport: $path"
