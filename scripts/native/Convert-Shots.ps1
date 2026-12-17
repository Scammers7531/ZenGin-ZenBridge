# Zamienia zrzuty TGA zostawione przez test natywny na PNG (bezstratnie, z weryfikacja piksel po pikselu).
# Wolany na koncu skryptow Invoke-*/Measure-*, gdy analiza TGA jest juz skonczona. Wtyczka zapisuje TGA, bo na nim
# licza narzedzia porownujace obrazy; na dysku zostaja tylko PNG.
#
#   scripts\native\Convert-Shots.ps1 -Path <katalog wyniku testu>
[CmdletBinding()]
param([Parameter(Mandatory = $true)][string[]]$Path)

$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = Join-Path $root 'build\tools\python\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
$tool = Join-Path $root 'scripts\tools\shots_to_png.py'
$shots = Join-Path $root 'sandbox\native-regression\game\System\zenbridge-shots'

$results = @($Path | Where-Object { $_ -and (Test-Path -LiteralPath $_) })
if ($results.Count -gt 0) {
    & $python $tool --delete --rewrite-json @results
    if ($LASTEXITCODE -ne 0) { Write-Warning 'Czesci zrzutow nie udalo sie zweryfikowac; ich pliki TGA zostaly na miejscu.' }
}
if (Test-Path -LiteralPath $shots) {
    # Katalog wtyczki to miejsce przekazania: plik skopiowany juz do wyniku testu jest usuwany, reszta konwertowana.
    foreach ($tga in Get-ChildItem -LiteralPath $shots -File -Filter '*.tga') {
        $copied = $results | Where-Object { Test-Path -LiteralPath (Join-Path $_ ([IO.Path]::ChangeExtension($tga.Name, '.png'))) }
        if ($copied) { Remove-Item -LiteralPath $tga.FullName -Force }
    }
    & $python $tool --delete $shots
}
