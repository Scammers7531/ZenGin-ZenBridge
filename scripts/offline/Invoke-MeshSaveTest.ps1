# D1/D2: zapis swiata ze zmieniona siatka (ponowna serializacja MeshAndBsp) i porownanie z oryginalem chunk po chunku.
# Siatka jest oznaczana jako zmieniona przez set_material z ta sama nazwa (zadnych danych nie zmieniamy). Zapis przez
# save_experimental z allow_mesh_reserialization=true do NOWEGO pliku (kopia wlasna, usuwana po tescie).
# Oczekiwanie: chunki materialow (0xB020) i pozostale chunki siatki identyczne bajt w bajt z oryginalem.
# Wynik: build\mesh-d1\<znacznik>\result.json (sam zapis testowy jest usuwany).
[CmdletBinding()]
param(
    [string]$Source = 'sandbox\worlds\extracted-gothicvdfs\Worlds\_WORK\DATA\WORLDS\OLDWORLD\OLDWORLD.ZEN',
    [string]$GameDir = 'sandbox\native-regression\game',
    [switch]$KeepOutput
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
. (Join-Path $root 'scripts\offline\OfflineClient.ps1')
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$outRoot = Join-Path $root "build\mesh-d1\$stamp"
$saveDir = Join-Path $root "sandbox\save-test\mesh-d1\$stamp"
$backupDir = Join-Path $root 'sandbox\save-test\mesh-d1\backups'
New-Item -ItemType Directory -Force -Path $outRoot, $saveDir, $backupDir | Out-Null
$srcPath = Join-Path $root $Source
$dst = Join-Path $saveDir 'OLDWORLD_D1.ZEN'
$py = Join-Path $root 'build\tools\python\python.exe'
$cmp = Join-Path $root 'scripts\validate\mesh_chunks_compare.py'
$val = Join-Path $root 'scripts\validate\binsafe_validate.py'

$client = New-OfflineClient -Root $root
$res = [ordered]@{ source = $Source; checks = [ordered]@{}; error = $null }
try {
    [void](Invoke-Offline $client 'asset_mount_game' @{ game_dir = (Join-Path $root $GameDir) })
    $s = (Invoke-Offline $client 'open_world' @{ path = $srcPath }).session
    $mats = @((Invoke-Offline $client 'list_materials' @{ session = $s }).items)

    if ($mats.Count -eq 0) { throw 'list_materials: brak materialow' }
    $m0 = $mats[0]
    $name = [string]$m0.name
    Invoke-Offline $client 'begin_edit' @{ session = $s } | Out-Null
    Invoke-Offline $client 'set_material' @{ session = $s; index = 0; field = 'name'; value = $name } | Out-Null
    Invoke-Offline $client 'commit_edit' @{ session = $s } | Out-Null
    $sv = Invoke-Offline $client 'save_experimental' @{ session = $s; output = $dst; enabled = $true; backup_dir = $backupDir; keep_failed = $true; format = 'binsafe'; allow_mesh_reserialization = $true }
    $res.save = [ordered]@{ differences = [int]$sv.verification.differences; mesh_preserved = [bool]$sv.mesh_preserved; bytes = (Get-Item -LiteralPath $dst).Length }
}
catch { $res.error = $_.Exception.Message }
finally {
    if ($client.Process -and -not $client.Process.HasExited) { try { $client.Process.Kill() } catch { } }
}

if (-not $res.error) {
    $cmpOut = & $py $cmp $srcPath $dst 2>&1
    $res.chunks_text = @($cmpOut)
    $valOut = & $py $val $dst 2>&1
    $res.binsafe_validate_tail = @(@($valOut) | Select-Object -Last 3)
    $diffs = @($cmpOut | Where-Object { $_ -match 'body_equal=False' })
    $res.checks.all_mesh_chunks_identical = ($diffs.Count -eq 0)
    $res.checks.differing_chunks = $diffs.Count
}
$res.checks.save_differences_zero = [bool]($res.Contains('save') -and $res.save.differences -eq 0)
# Sprzatanie: zapis testowy usuwany, wynik zostaje.
if (-not $KeepOutput) { . (Join-Path $root 'scripts\portable\ZenBridge-PathGuard.ps1'); Remove-ZbWorkDirectory -Path $saveDir -Within (Join-Path $root 'sandbox\save-test') } else { $res.kept_output = $dst }
$res | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $outRoot 'result.json') -Encoding UTF8
Write-Host "Wynik: $(Join-Path $outRoot 'result.json')"
