# Środowisko programistyczne i przenośność

[English version](ENVIRONMENT.en.md)

Stan zweryfikowany 2026-12-11. To opis środowiska, a nie wybór technologii ZenBridge.

## Struktura środowiska

Całe środowisko ZenBridge mieści się w jednym katalogu (poza systemowym toolchainem). Kolumna „Git” mówi, czy katalog trafia do publicznego repozytorium.

| Katalog | Przeznaczenie | Git | Stan |
|---|---|---|---|
| `docs/` | Dokumentacja projektu (PL i EN) | tak | gotowe |
| `scripts/` | Skrypty środowiska i budowania | tak | `verify-toolchain.ps1` |
| `src/` | Kod źródłowy ZenBridge | tak | pusty — implementacja nie rozpoczęta |
| `tests/` | Testy automatyczne | tak | pusty |
| `third_party/` | Zatwierdzone zależności dołączane do projektu | tak | pusty — brak zatwierdzonych zależności |
| `examples/` | Przykłady publiczne (bez danych gry) | tak | pusty |
| `config/` | Lokalna konfiguracja (`config/local.*` ignorowane) | częściowo | brak konfiguracji |
| `tools/` | Narzędzia klienckie ZenBridge (przyszłe) | tak | pusty; ignorowane `tools/local/` zawiera GothicVDFS 2.6 (narzędzie badawcze) |
| `research/` | Ograniczone prototypy badawcze (nie kod produktu) | tak | `zenkit-probe/` |
| `reference/` | Materiały referencyjne, API silnika, instalatory G2MDK | nie | ok. 0,50 GB |
| `game/` | Kopia testowa Gothic II 2.6 (tylko do odczytu) | nie | ok. 3,99 GB |
| `sandbox/` | Światy testowe i wyniki eksperymentów | nie | `worlds/` ok. 0,51 GB (oryginały 236 MB + round-trip 270 MB) |
| `backups/` | Kopie zapasowe przed zapisem | nie | pusty |
| `build/` | Kompilacje robocze (odtwarzalne) | nie | `toolchain-check/`, `research/` (kopia ZenKit i build prototypu, ok. 0,13 GB) |
| `logs/` | Lokalne raporty i wyniki badań | nie | raporty przygotowania |

Oficjalnych wydań ani archiwalnych artefaktów jeszcze nie ma; katalogi na nie zostaną dodane, gdy będą potrzebne (np. `release/`).

## Wymagane narzędzia (współdzielony toolchain)

Narzędzia są zainstalowane systemowo i współdzielone z DevBridge. ZenBridge **nie** trzyma ich lokalnych kopii i niczego w nich nie zmienia.

| Narzędzie | Wersja zweryfikowana | Wykrywanie |
|---|---|---|
| Visual Studio Build Tools 2022 | 17.14.46 (kanał Release) | `vswhere` |
| MSVC | 14.44.35207 (cl 19.44.35230), Hostx64/x86 i x64 | `vcvarsall.bat x64_x86` |
| Windows SDK | 10.0.22621.0 | `vcvarsall` (`WindowsSDKVersion`) |
| CMake | 3.31.9 (`C:\Program Files\CMake`, w PATH) | PATH |
| Ninja | 1.12.1 (dołączony do Build Tools, komponent VC.CMake.Project) | PATH po `vcvarsall` |
| Git | 2.56.1.windows.2 | PATH |
| PowerShell | 7.7.1 | PATH |

Nie znaleziono: Python, Clang, .NET SDK, GitHub CLI, 7-Zip, GothicVDFS. Nie są obecnie wymagane. DevBridge wymaga CMake ≥ 3.24 i używa C++20 z MSVC x86 — to punkt odniesienia, nie decyzja dla ZenBridge.

Użytkownik gotowego wydania ZenBridge nie powinien potrzebować kompilatora ani SDK.

## Procedura konfiguracji

1. Zainstaluj (lub potwierdź) Visual Studio Build Tools 2022 z workloadem „Desktop development with C++” (MSVC x86/x64, Windows SDK, CMake tools), CMake ≥ 3.24, Git i PowerShell 7.
2. Sklonuj repozytorium lub przenieś archiwum środowiska (niżej).
3. Uruchom `pwsh -File scripts/verify-toolchain.ps1`. Skrypt sam wykrywa narzędzia — nie wymaga ścieżek specyficznych dla komputera.
4. Dostarcz własną kopię Gothic II: Noc Kruka 2.6 do `game/` (zob. [środowisko testowe](TEST_ENVIRONMENT.md)). Nie modyfikuj oryginalnej instalacji.
5. Jeśli potrzebne są ścieżki lokalne, zapisz je w `config/local.*` (ignorowane przez Git).

## Procedura kompilacji

ZenBridge nie ma jeszcze kodu do kompilacji. Dostępny jest wyłącznie test środowiska:

```powershell
pwsh -File scripts/verify-toolchain.ps1 -Clean
```

Skrypt ładuje środowisko x86, generuje tymczasowy program C++20 w `build/toolchain-check/`, buduje go przez CMake + Ninja, uruchamia i sprawdza architekturę PE (0x14C = x86). Wynik zapisuje w `build/toolchain-check/result.json`. To test toolchainu, nie funkcji ZenBridge. Procedura budowania produktu zostanie opisana po decyzji architektonicznej.

## Procedura testów

Testy funkcjonalne nie istnieją, bo nie ma implementacji. Obecnie wykonywany jest tylko test toolchainu (wyżej). Zasady przyszłych testów opisuje [TEST_ENVIRONMENT.md](TEST_ENVIRONMENT.md).

## Przenoszenie projektu na inny komputer

1. Na nowym komputerze zainstaluj toolchain z sekcji „Wymagane narzędzia”.
2. Skopiuj cały katalog ZenBridge (np. archiwum ZIP/7z lub `robocopy /E /COPY:DAT`). Zawiera `.git`, dokumentację, materiały referencyjne, kopię testową gry i lokalne raporty.
3. Alternatywnie sklonuj publiczne repozytorium i osobno dostarcz ignorowane katalogi: `game/` (własna kopia gry), `reference/` (ponownie pobierz rewizje z [REFERENCE_SOURCES.lock.json](REFERENCE_SOURCES.lock.json)), `logs/`.
4. Uruchom `scripts/verify-toolchain.ps1`. Katalog `build/` można usunąć i odtworzyć.
5. Sprawdź `git status` i ewentualne `config/local.*`.

Projekt nie zależy od cache, pamięci ani konfiguracji konkretnego agenta AI.

## Kompletna kopia zapasowa

1. Zamknij procesy używające plików projektu.
2. `git status` — zanotuj lub zacommituj zmiany lokalnie (bez push).
3. Skopiuj cały katalog ZenBridge, łącznie z ukrytym `.git`, np.:
   ```powershell
   robocopy <ZenBridge> <cel>\ZenBridge /E /COPY:DAT /DCOPY:DAT /R:2 /W:2
   ```
   lub spakuj go do archiwum. Katalog `build/` można pominąć (odtwarzalny).
4. Zweryfikuj kopię: liczba plików, rozmiar, opcjonalnie SHA-256 (przykład manifestu: `logs/game-pre-g2mdk-hashes.json`), oraz `git -C <kopia> fsck`.
5. Kopii zapasowej nie publikuj — zawiera pliki gry.

Rozmiar 2026-12-11 po porządkowaniu i badaniu ZenKit: ok. 5,13 GB (5 129 693 421 B, 14 500 plików), w tym `game/` 3,99 GB, `sandbox/` 0,51 GB, `reference/` 0,50 GB, `build/` 0,13 GB. `sandbox/worlds/roundtrip/` i `build/` są odtwarzalne.

## Historia przygotowania toolchainu

- 2026-12-10: na komputerze nie było Visual Studio/MSVC ani Windows SDK. Lokalnie w `tools/local/` rozpakowano CMake 4.5.1 i Ninja 1.13.2 (SHA-256 zgodne z oficjalnymi wydaniami: CMake `BFE6EADB…5C430C`, Ninja `07FC8261…8DC65`); test konfiguracji CMake/Ninja bez kompilatora przeszedł.
- Audyt `CMakeCache.txt` DevBridge wykazał, że DevBridge używał wtedy przenośnego toolchainu z `GO3_DEV/tools_external/.../toolchain_x86` (MSVC 14.44.35207 Hostx64/x86, Windows SDK 10.0.26100), który nie był już dostępny.
- 2026-12-11 (wcześniej): przygotowano układ offline Build Tools (MSVC 14.44 + SDK 10.0.26100, 1 469 370 384 B, bootstrapper Authenticode `Valid`). Instalacja z niego nie powiodła się: modalny komunikat instalatora blokował wybór składników, a podwyższonego procesu nie dało się zamknąć bez UAC. UAC nie był pomijany.
- 2026-12-11 (później): Build Tools 2022 17.14.46 z MSVC 14.44.35207, Windows SDK 10.0.22621, CMake 3.31.9, Git 2.56.1 i PowerShell 7.7.1 zostały zainstalowane systemowo w ramach przygotowania DevBridge, z kanału online (nie z układu offline ZenBridge).
- 2026-12-11: `scripts/verify-toolchain.ps1` zbudował i uruchomił program C++20 x86 wyłącznie narzędziami systemowymi. Lokalne kopie CMake/Ninja, ich archiwa, bootstrapper i układ offline (razem 1 681 146 442 B) przeniesiono do `ZenBridge - DO USUNIĘCIA` na pulpicie (z `MANIFEST.txt`), bo powielały narzędzia systemowe.
