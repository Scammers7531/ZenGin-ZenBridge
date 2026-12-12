# Instalacja

Nie ma wydania ZenBridge ani instalatora. Dostępny jest **backend offline** w postaci programu `zenbridge-offline` (bez GUI) i przenośnego pakietu Windows.

## Pakiet przenośny (Windows x64)

Workflow `offline-portable-windows` buduje archiwum `zenbridge-offline-windows-x64.zip`: program, dokumentacja, przykłady, skrypty, `source/` (źródła, ZenKit z łatkami, nlohmann/json), `REVISION.txt`, `SHA256SUMS`. Rozpakuj do jednego katalogu (można go przenosić i archiwizować), sprawdź sumy kontrolne i uruchom `zenbridge-offline.exe`. Pakiet nie zawiera plików Gothica. Odtworzenie kompilacji bez sieci: `BUILD_FROM_SOURCE.md` (`build-from-source.ps1` / `.sh`).

## Ze źródeł

Wymagania: CMake ≥ 3.20, kompilator C++20 (GCC 13 / MSVC 2022), Git, Python 3. Polecenia: [HANDOVER_PL.md](HANDOVER_PL.md) §4. Windows: `git config core.autocrlf false` przed klonowaniem (łatki ZenKit wymagają LF).

## Dane Gothica

Korzystaj z własnej instalacji Gothic II: Noc Kruka 2.6 i pracuj na kopiach światów; ZenBridge nie nadpisuje oryginałów. Nie kopiuj plików gry do repozytorium. Backend natywny wymaga dodatkowo Union runtime (osobna dokumentacja agenta lokalnego).
