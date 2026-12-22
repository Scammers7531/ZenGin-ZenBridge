<#
.SYNOPSIS
  Sprawdza współdzielony toolchain Windows x86 dla ZenBridge (MSVC, Windows SDK, CMake, Ninja).

.DESCRIPTION
  Skrypt weryfikuje środowisko, a nie kod ZenBridge. Wykrywa narzędzia automatycznie
  (vswhere, PATH, narzędzia dołączone do Build Tools), ładuje środowisko vcvarsall x86,
  generuje tymczasowy program testowy C++20 w ignorowanym katalogu build/, buduje go
  przez CMake + Ninja, uruchamia i sprawdza, czy plik wykonywalny jest x86 (PE machine 0x14C).

  Program testowy nie jest częścią produktu i nie trafia do src/.
  Skrypt nie instaluje ani nie zmienia narzędzi systemowych.

.PARAMETER Clean
  Usuwa wcześniejszy katalog build/toolchain-check przed testem (tylko ten katalog).

.EXAMPLE
  pwsh -File scripts/verify-toolchain.ps1
#>
[CmdletBinding()]
param([switch]$Clean)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$work = Join-Path $root 'build/toolchain-check'
$results = [ordered]@{}

function Write-Check([string]$name, [bool]$ok, [string]$detail) {
    $results[$name] = [ordered]@{ ok = $ok; detail = $detail }
    $mark = if ($ok) { 'OK  ' } else { 'BRAK' }
    Write-Host ("[{0}] {1}: {2}" -f $mark, $name, $detail)
}

# 1. Visual Studio Build Tools z MSVC x86/x64
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
if (-not (Test-Path $vswhere)) { Write-Check 'vswhere' $false 'nie znaleziono Visual Studio Installer'; exit 1 }
$vsPath = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vsPath) { Write-Check 'MSVC' $false 'brak instalacji z komponentem VC.Tools.x86.x64'; exit 1 }
$vsVer = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property catalog_productDisplayVersion
Write-Check 'Visual Studio' $true "$vsVer ($vsPath)"

$vcvars = Join-Path $vsPath 'VC/Auxiliary/Build/vcvarsall.bat'
if (-not (Test-Path $vcvars)) { Write-Check 'vcvarsall' $false $vcvars; exit 1 }

# 2. Środowisko x86 (Hostx64/x86 na 64-bitowym hoście)
$arch = if ([Environment]::Is64BitOperatingSystem) { 'x64_x86' } else { 'x86' }
$envDump = & cmd.exe /d /c "`"$vcvars`" $arch >nul 2>&1 && set"
if ($LASTEXITCODE -ne 0) { Write-Check 'vcvarsall' $false "kod $LASTEXITCODE"; exit 1 }
foreach ($line in $envDump) {
    $i = $line.IndexOf('=')
    if ($i -gt 0) { [Environment]::SetEnvironmentVariable($line.Substring(0, $i), $line.Substring($i + 1), 'Process') }
}
Write-Check 'MSVC toolset' $true "VCToolsVersion=$env:VCToolsVersion, cel=$env:VSCMD_ARG_TGT_ARCH, host=$env:VSCMD_ARG_HOST_ARCH"
Write-Check 'Windows SDK' ([bool]$env:WindowsSDKVersion) ("WindowsSDKVersion=" + ($env:WindowsSDKVersion -replace '\\$', ''))

# 3. CMake i Ninja (PATH po vcvars zawiera także narzędzia dołączone do Build Tools)
$cmake = Get-Command cmake -ErrorAction SilentlyContinue | Select-Object -First 1
$ninja = Get-Command ninja -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $cmake) { Write-Check 'CMake' $false 'nie znaleziono w PATH'; exit 1 }
if (-not $ninja) { Write-Check 'Ninja' $false 'nie znaleziono w PATH'; exit 1 }
Write-Check 'CMake' $true ((& $cmake.Source --version | Select-Object -First 1) + " ($($cmake.Source))")
Write-Check 'Ninja' $true ((& $ninja.Source --version) + " ($($ninja.Source))")

# 4. Tymczasowy projekt testowy w ignorowanym build/
if ($Clean) {
    . (Join-Path $root 'scripts/portable/ZenBridge-PathGuard.ps1')
    Remove-ZbWorkDirectory -Path $work -Within (Join-Path $root 'build')
}
$src = Join-Path $work 'src'
$out = Join-Path $work 'out'
New-Item -ItemType Directory -Force -Path $src | Out-Null
@'
cmake_minimum_required(VERSION 3.24)
project(zenbridge_toolchain_check LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
add_executable(toolchain_check main.cpp)
'@ | Set-Content -Encoding utf8 (Join-Path $src 'CMakeLists.txt')
@'
#include <cstdio>
#include <span>
#include <windows.h>
int main() {
    int data[] = {1, 2, 3};
    std::span<int> s{data};
    std::printf("toolchain-check: cxx=%ld ptr=%zu sum=%d winver=0x%04x\n",
                static_cast<long>(_MSVC_LANG), sizeof(void*), s[0] + s[1] + s[2], _WIN32_WINNT);
    return sizeof(void*) == 4 ? 0 : 2;
}
'@ | Set-Content -Encoding utf8 (Join-Path $src 'main.cpp')

& $cmake.Source -S $src -B $out -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=cl | Out-Host
if ($LASTEXITCODE -ne 0) { Write-Check 'Konfiguracja CMake' $false "kod $LASTEXITCODE"; exit 1 }
Write-Check 'Konfiguracja CMake' $true 'generator Ninja, C++20'
& $cmake.Source --build $out | Out-Host
if ($LASTEXITCODE -ne 0) { Write-Check 'Kompilacja' $false "kod $LASTEXITCODE"; exit 1 }
Write-Check 'Kompilacja' $true 'toolchain_check.exe'

# 5. Uruchomienie i architektura PE
$exe = Join-Path $out 'toolchain_check.exe'
$output = & $exe
$code = $LASTEXITCODE
Write-Check 'Uruchomienie' ($code -eq 0) "kod $code; $output"
$bytes = [IO.File]::ReadAllBytes($exe)
$pe = [BitConverter]::ToInt32($bytes, 0x3C)
$machine = [BitConverter]::ToUInt16($bytes, $pe + 4)
Write-Check 'Architektura PE' ($machine -eq 0x14C) ('0x{0:X}' -f $machine)

$failed = @($results.Values | Where-Object { -not $_.ok }).Count
$report = [ordered]@{ date = (Get-Date).ToString('s'); passed = ($failed -eq 0); checks = $results }
$report | ConvertTo-Json -Depth 4 | Set-Content -Encoding utf8 (Join-Path $work 'result.json')
if ($failed -eq 0) { Write-Host 'WYNIK: toolchain x86 działa (test środowiska, nie funkcji ZenBridge).'; exit 0 }
Write-Host "WYNIK: $failed sprawdzeń nie przeszło."; exit 1
