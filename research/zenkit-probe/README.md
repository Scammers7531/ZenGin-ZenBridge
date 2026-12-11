# zenkit-probe — prototyp badawczy

**To nie jest kod produktu ZenBridge.** Ograniczony prototyp do sprawdzenia, czy ZenKit poprawnie czyta i zapisuje pełne światy Gothic II. Wyniki: [docs/research/2026-12-11-zenkit-worlds.md](../../docs/research/2026-12-11-zenkit-worlds.md).

| Plik | Rola |
|---|---|
| `zkprobe.cc` | Statystyki świata i test round-trip przez ZenKit (odczyt → zapis do nowego pliku → odczyt → porównanie). |
| `bsdump.cc` | Niezależny od ZenKit zrzut struktury archiwum BIN_SAFE (napisany na podstawie opisu formatu); do diffu i weryfikacji. |
| `run-roundtrip.ps1` | Pełny test jednego świata z histogramem różnic i drugim przebiegiem. |
| `zenkit-msvc-strftime.patch` | Łatka kopii badawczej ZenKit: format `strftime` zgodny z MSVC (fragmenty kodu ZenKit, licencja MIT, © GothicKit Contributors). |

## Budowa (Windows, współdzielony toolchain)

```powershell
robocopy reference\ZenKit build\research\zenkit-src /E /XD .git
# nałóż zmiany z zenkit-msvc-strftime.patch na build\research\zenkit-src (nie na reference\)
cmd /c "<vcvarsall.bat> x64 && cmake -S research\zenkit-probe -B build\research\zenkit-probe-x64 -G Ninja -DCMAKE_BUILD_TYPE=Release -DZENKIT_SOURCE_DIR=%CD%\build\research\zenkit-src && cmake --build build\research\zenkit-probe-x64"
```

Ścieżkę `vcvarsall.bat` wykrywa `scripts/verify-toolchain.ps1` (vswhere). Użyta rewizja ZenKit: `b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89` (1.3.0).

## Zasady

- Wejście zawsze z `sandbox/worlds/extracted-gothicvdfs/` (read-only); wyjście do osobnego pliku w `sandbox/worlds/roundtrip/`. `zkprobe` odmawia nadpisania wejścia.
- Wyniki i zrzuty zawierają dane gry — tylko lokalnie (`sandbox/`, `build/`, `logs/` są ignorowane przez Git).
