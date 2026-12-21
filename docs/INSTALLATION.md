# Instalacja

[English version](INSTALLATION.en.md)

ZenBridge jest w publicznej becie. Nie ma instalatora ani wydania; program uruchamia się ze sklonowanego repozytorium.

- **Instrukcja krok po kroku** (edycja bez gry oraz podgląd 3D w Gothic II): [README.md, „Jak zacząć”](../README.md#jak-zacząć).
- **Program, jego tryby i konfiguracja ścieżek:** [APP.md](APP.md).

## Pakiet przenośny backendu offline (Windows x64)

Workflow `offline-portable-windows` buduje archiwum `zenbridge-offline-windows-x64.zip`: `zenbridge-offline.exe`, dokumentacja, przykłady, `source/` (źródła, ZenKit z łatkami, nlohmann/json), `REVISION.txt`, `SHA256SUMS`. Program ZenBridge z repozytorium użyje tego pliku po ustawieniu zmiennej `ZENBRIDGE_OFFLINE_EXE`. Pakiet nie zawiera plików Gothica.

## Dane Gothica

Korzystaj z własnej instalacji Gothic II: Noc Kruka 2.6 i pracuj na kopiach. Nie kopiuj plików gry do repozytorium. Podgląd 3D wymaga osobnej kopii gry z Union 1.0m.
