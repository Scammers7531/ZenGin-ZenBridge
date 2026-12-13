# Test regresyjny zabezpieczen procedury regresji natywnej (bez uruchamiania gry).
# Uruchom: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\native\Test-NativeHarnessGuards.ps1
# Kod wyjscia 0 = wszystkie sprawdzenia przeszly; 1 = co najmniej jedno nie przeszlo.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'NativeHarnessGuards.ps1')

$failures = 0
function Check([string]$name, [bool]$ok) {
    Write-Output ("{0}: {1}" -f $(if ($ok) { 'PASS' } else { 'FAIL' }), $name)
    if (-not $ok) { $script:failures++ }
}

# 1. Przecinek w nazwie swiata (blad z 2026-12-13: jeden przebieg z "A.ZEN,B.ZEN") musi byc odrzucony.
$rejected = $false
try { Test-WorldList -Worlds @('OLDWORLD.ZEN,NEWWORLD.ZEN') | Out-Null } catch { $rejected = $true }
Check 'Test-WorldList odrzuca "A.ZEN,B.ZEN"' $rejected

# 2. Poprawna pojedyncza nazwa jest akceptowana.
$accepted = $false
try { $accepted = [bool](Test-WorldList -Worlds @('NEWWORLD.ZEN')) } catch { $accepted = $false }
Check 'Test-WorldList akceptuje "NEWWORLD.ZEN"' $accepted

# 3. Nazwa bez rozszerzenia .ZEN jest odrzucana.
$rejectedExt = $false
try { Test-WorldList -Worlds @('NEWWORLD') | Out-Null } catch { $rejectedExt = $true }
Check 'Test-WorldList odrzuca nazwe bez .ZEN' $rejectedExt

# 4. Odczyt trybu wideo z Gothic.ini (fragment sekcji [VIDEO] z kopii testowej).
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('zbguard-' + [guid]::NewGuid().ToString('N') + '.ini')
[IO.File]::WriteAllText($tmp, "[VIDEO]`r`nzVidResFullscreenX=1680`r`nzVidResFullscreenY=1050`r`nzVidResFullscreenBPP=32`r`n", [Text.Encoding]::GetEncoding(28591))
$mode = Get-GothicVideoMode -IniPath $tmp
Check 'Get-GothicVideoMode czyta 1680x1050x32' ($mode.Width -eq 1680 -and $mode.Height -eq 1050 -and $mode.Bpp -eq 32)
Check 'Tryb 1680x1050 nie jest oznaczony jako znany dobry' (-not (Test-VideoModeKnownGood -Mode $mode))

# 5. Tryb 1600x900 (udany przebieg z 12.12) jest znany dobry.
$good = [pscustomobject]@{ Width = 1600; Height = 900; Bpp = 32 }
Check 'Tryb 1600x900 jest oznaczony jako znany dobry' (Test-VideoModeKnownGood -Mode $good)
Remove-Item -LiteralPath $tmp -Force

# 6. Brak fałszywego alarmu: proces, ktorego nie ma, nie ma okien dialogowych.
Check 'Get-GameModalDialogs bez procesu zwraca pusta liste' (@(Get-GameModalDialogs -ProcessId 0).Count -eq 0)

Write-Output ("Wynik: {0}" -f $(if ($failures -eq 0) { 'WSZYSTKO PRZESZLO' } else { "BLEDY: $failures" }))
exit $(if ($failures -eq 0) { 0 } else { 1 })
