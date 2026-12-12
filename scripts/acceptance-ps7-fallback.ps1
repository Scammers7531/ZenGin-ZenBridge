# Odstępstwo od scripts/acceptance-real-worlds.py: ten sam protokół JSON-lines (stdin/stdout)
# uruchamiany w PowerShell 7. Działa wyłącznie na KOPIACH światów w sandbox/ i nie modyfikuje wejść.
param(
    [Parameter(Mandatory)][string]$Exe,
    [Parameter(Mandatory)][string[]]$World,
    [string]$OutDir = "sandbox/acceptance-out",
    [string]$Report = "acceptance_report_ps7.json",
    [int]$TimeoutSec = 600
)

$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$results = @()

function New-Cli {
    $psi = [System.Diagnostics.ProcessStartInfo]::new($Exe)
    $psi.RedirectStandardInput = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.UseShellExecute = $false
    $psi.StandardOutputEncoding = [System.Text.Encoding]::UTF8
    $p = [System.Diagnostics.Process]::Start($psi)
    return $p
}

$script:n = 0
function Invoke-Cli($p, [string]$command, [hashtable]$params = @{}) {
    $script:n++
    $req = @{ id = $script:n; command = $command; params = $params } | ConvertTo-Json -Depth 20 -Compress
    $p.StandardInput.WriteLine($req)
    $p.StandardInput.Flush()
    $task = $p.StandardOutput.ReadLineAsync()
    if (-not $task.Wait($TimeoutSec * 1000)) {
        try { $p.Kill() } catch {}
        return @{ ok = $false; error = @{ code = 'cli_timeout'; message = "brak odpowiedzi w $TimeoutSec s" } }
    }
    $line = $task.Result
    if ($null -eq $line) { return @{ ok = $false; error = @{ code = 'cli_died'; message = 'proces zakonczony' } } }
    try { return ($line | ConvertFrom-Json -AsHashtable -Depth 50) } catch { return @{ ok = $false; error = @{ code = 'cli_bad_output'; message = $line.Substring(0, [Math]::Min(200, $line.Length)) } } }
}

function Get-Sha($path) { (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash }

foreach ($w in $World) {
    $name = [System.IO.Path]::GetFileName($w)
    $r = @{ world = $w; checks = [ordered]@{}; ok = $true }
    $before = Get-Sha $w
    $p = New-Cli
    $o = Invoke-Cli $p 'open_world' @{ path = $w }
    $r.checks.open = @{ ok = [bool]$o.ok; error = $o.error }
    if (-not $o.ok) { $r.ok = $false; $results += $r; try { $p.Kill() } catch {}; continue }
    $sid = $o.result.session
    $s = Invoke-Cli $p 'world_summary' @{ session = $sid }
    $r.summary = $s.result
    $unknown = $s.result.unknown_classes
    $r.checks.unknown_classes = @{ ok = -not $unknown; classes = $unknown }
    $v = Invoke-Cli $p 'validate_world' @{ session = $sid }
    $issues = @($v.result.issues)
    $errs = @($issues | Where-Object { $_.severity -eq 'error' })
    $r.checks.validate = @{ ok = ([bool]$v.ok -and $errs.Count -eq 0); errors = @($errs | Select-Object -First 20); warnings = ($issues.Count - $errs.Count) }
    foreach ($cmd in 'waynet_analysis','freepoint_report','geometry_analysis') {
        $x = Invoke-Cli $p $cmd @{ session = $sid }
        $r.checks[$cmd] = @{ ok = [bool]$x.ok; result = $(if ($x.ok) { $x.result } else { $x.error }) }
    }
    $tag = ([System.BitConverter]::ToString([System.Security.Cryptography.SHA1]::HashData([Text.Encoding]::UTF8.GetBytes($w))) -replace '-','').Substring(0,10)
    $out = Join-Path $OutDir "$($tag)_$name.zb.zen"
    if (Test-Path $out) { Remove-Item $out -Force }
    $sv = Invoke-Cli $p 'save_experimental' @{ session = $sid; output = $out; enabled = $true; backup_dir = (Join-Path $OutDir 'backup'); format = 'binary' }
    $diffs = $sv.result.verification.differences
    $r.checks.save_roundtrip = @{ ok = ([bool]$sv.ok -and $diffs -eq 0); differences = $diffs; error = $sv.error; output_bytes = $(if (Test-Path $out) { (Get-Item $out).Length } else { $null }) }
    Invoke-Cli $p 'close_world' @{ session = $sid } | Out-Null
    try { $p.StandardInput.Close(); $p.WaitForExit(10000) | Out-Null } catch {}
    try { if (-not $p.HasExited) { $p.Kill() } } catch {}
    $r.ok = -not (@($r.checks.Values | Where-Object { $_.ok -eq $false }).Count)
    $r.sha_before = $before
    $r.sha_after = Get-Sha $w
    $r.input_unchanged = ($before -eq $r.sha_after)
    $results += $r
}

$reportPath = Join-Path $OutDir $Report
$results | ConvertTo-Json -Depth 50 | Set-Content -Encoding UTF8 -LiteralPath $reportPath
"Raport: $reportPath"
"Swiaty: $($results.Count), zaliczone: $(@($results | Where-Object { $_.ok }).Count)"
