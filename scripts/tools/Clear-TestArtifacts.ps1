# Porzadkowanie odtwarzalnych artefaktow testow (AGENTS.md pkt 11-12).
# Domyslnie tylko wypisuje kandydatow i rozmiar (bez zmian). Z -Apply przenosi je do
# DO_USUNIECIA na pulpicie (zmiana nazwy na tym samym woluminie, bez zuzycia miejsca)
# i zapisuje manifest w build\cleanup\. Trwale usuwanie robi wlasciciel po sprawdzeniu.
#
# Kandydaci:
#   - kopie robocze S3_*.ZEN w _work - odtwarzalne skryptami (S2_/WPH_ i inne sa wykluczone);
#   - zapisy testowe w sandbox\save-test\<test>\ - odtwarzalne skryptami (wyniki zostaja w build\);
#   - zrzuty ekranu w zenbridge-shots starsze niz -KeepDays (kopie, oryginaly sa w build\<test>\).
# Nie dotyczy: oryginalnych swiatow, game\, kodu zrodlowego, build\ (wyniki), dowodow.

[CmdletBinding()]
param(
    [switch]$Apply,
    [int]$KeepDays = 7,
    # Zapisy bedace dowodami wczesniejszych wynikow (stage2, stage3, waypoint-height) i zachowane
    # katalogi sa wykluczone; usuwanie ich wymaga osobnej, konkretnej decyzji.
    [string[]]$ExcludeSaveTest = @('ADDONWORLD', 'NEWWORLD', 'NK', 'OLDWORLD', 'edit', 'preserve', 'stage2', 'stage3', 'waypoint-height')
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
$work = Join-Path $root 'sandbox\native-regression\game\_work\Data\Worlds'
$saveTest = Join-Path $root 'sandbox\save-test'
$shots = Join-Path $root 'sandbox\native-regression\game\System\zenbridge-shots'
$desktop = [Environment]::GetFolderPath('Desktop')
$trash = Join-Path $desktop 'DO_USUNIECIA'
$manifestDir = Join-Path $root 'build\cleanup'

$items = New-Object System.Collections.Generic.List[object]
if (Test-Path -LiteralPath $work) {
    Get-ChildItem -LiteralPath $work -File -Filter '*.ZEN' |
        Where-Object { $_.Name -match '^S3_' } |
        ForEach-Object { $items.Add([pscustomobject]@{ kind = 'work-copy'; path = $_.FullName; bytes = $_.Length }) }
}
if (Test-Path -LiteralPath $saveTest) {
    Get-ChildItem -LiteralPath $saveTest -Directory |
        Where-Object { $ExcludeSaveTest -notcontains $_.Name } |
        ForEach-Object {
            $size = (Get-ChildItem -LiteralPath $_.FullName -Recurse -File | Measure-Object Length -Sum).Sum
            $items.Add([pscustomobject]@{ kind = 'save-test'; path = $_.FullName; bytes = [long]$size })
        }
}
if (Test-Path -LiteralPath $shots) {
    $cut = (Get-Date).AddDays(-$KeepDays)
    Get-ChildItem -LiteralPath $shots -File |
        Where-Object { $_.Extension -in '.tga', '.png' } |
        Where-Object { $_.LastWriteTime -lt $cut } |
        ForEach-Object { $items.Add([pscustomobject]@{ kind = 'shot'; path = $_.FullName; bytes = $_.Length }) }
}

$total = ($items | Measure-Object bytes -Sum).Sum
Write-Host ("Kandydaci: {0} pozycji, {1:N0} MB" -f $items.Count, ($total / 1MB))
$items | Sort-Object bytes -Descending | ForEach-Object { '{0,8:N0} MB  {1,-10} {2}' -f ($_.bytes / 1MB), $_.kind, $_.path }

if (-not $Apply) { Write-Host 'Tryb podgladu. Dodaj -Apply, aby przeniesc do DO_USUNIECIA.'; return }
if ($items.Count -eq 0) { Write-Host 'Nic do przeniesienia.'; return }

New-Item -ItemType Directory -Force -Path $trash, $manifestDir | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$manifest = Join-Path $manifestDir "apply-$stamp.txt"
$lines = @("# Przeniesiono do $trash o $stamp")
foreach ($it in $items) {
    $dest = Join-Path $trash ("{0}__{1}" -f $stamp, (Split-Path $it.path -Leaf))
    Move-Item -LiteralPath $it.path -Destination $dest
    $lines += "{0}`t{1}`t{2}" -f $it.bytes, $it.path, $dest
}
Set-Content -LiteralPath $manifest -Value $lines -Encoding UTF8
Write-Host "Przeniesiono $($items.Count) pozycji. Manifest: $manifest"
