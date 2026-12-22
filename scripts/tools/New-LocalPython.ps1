# Przygotowuje lokalnego Pythona 3 dla testow ZenBridge (bez instalacji systemowej).
#
# Rozpakowuje archiwum "python embeddable" do build\tools\python, usuwa plik python3XX._pth
# (w wersji embeddable blokuje on dodanie katalogu skryptu do sys.path, przez co przyklady
# agentow nie widza zb_client.py) i sprawdza, ze interpreter dziala oraz ze przyklad
# examples\agent\01_inspect.py importuje klienta.
#
# Domyslne archiwum: sandbox\tools-python\python-embed.zip (Python 3.12.7, embeddable, amd64).
# Skrypt wypisuje SHA-256 archiwum, aby zapisac pochodzenie w dokumentacji.
# Nie instaluje niczego w systemie. Wynik: build\tools\python\python.exe.
#
# Uzycie:
#   scripts\tools\New-LocalPython.ps1 [-Archive <zip>]
# Potem konfiguracja CMake wskazuje interpreter:
#   cmake -S . -B build\integration-x64 -DPython3_EXECUTABLE=<root>\build\tools\python\python.exe

[CmdletBinding()]
param(
    [string]$Archive
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
if (-not $Archive) { $Archive = Join-Path $root 'sandbox\tools-python\python-embed.zip' }
if (-not (Test-Path -LiteralPath $Archive)) { throw "Brak archiwum Pythona: $Archive" }

$target = Join-Path $root 'build\tools\python'
. (Join-Path $root 'scripts\portable\ZenBridge-PathGuard.ps1')
Remove-ZbWorkDirectory -Path $target -Within (Join-Path $root 'build')
New-Item -ItemType Directory -Force -Path $target | Out-Null
Expand-Archive -LiteralPath $Archive -DestinationPath $target -Force

$pth = Get-ChildItem -LiteralPath $target -Filter 'python*._pth' | Select-Object -First 1
if ($pth) { Rename-Item -LiteralPath $pth.FullName -NewName ($pth.Name + '.disabled') }

$python = Join-Path $target 'python.exe'
$version = & $python -c "import sys; print(sys.version.split()[0])"
$sha = (Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash
Write-Output ("Archiwum: {0} SHA256={1}" -f $Archive, $sha)
Write-Output ("Python: {0} ({1})" -f $version, $python)

$example = Join-Path $root 'examples\agent\01_inspect.py'
& $python $example --help > $null
if ($LASTEXITCODE -ne 0) { throw 'Przyklad agenta nie uruchamia sie z lokalnym Pythonem.' }
Write-Output 'Przyklad examples\agent\01_inspect.py uruchamia sie (import zb_client dziala).'
