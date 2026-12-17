# Instalacja

## Pakiet przenośny (Windows x64)

Jeden folder zawiera wszystko, czego program potrzebuje (Python, program, silnik offline, wtyczkę do podglądu 3D, dokumentację, instalator). Zasoby gry nie są dołączone.

1. Rozpakuj do dowolnego folderu.
2. Uruchom `Install-ZenBridge.cmd` (albo `Install-ZenBridge.ps1 -GamePath <katalog gry> [-UnionFrom <folder Union>]`). Instalator tworzy kopię gry w `game-copy\`, wypakowuje światy do `worlds\`, zapisuje `config\local.zenbridge.json`.
3. `zenbridge.cmd` (GUI), `zenbridge.cmd stdio` lub `zenbridge.cmd serve` (agent).

Szczegóły, wymagania (w tym Union 1.0m, którego ZenBridge nie dołącza) i rozwiązywanie problemów: [USER_GUIDE.md](USER_GUIDE.md). Pakiet buduje `scripts/package-portable-app.py`.

## Z repozytorium (deweloperzy)

Program uruchamia się ze sklonowanego repozytorium: [README.md, „Jak zacząć”](../README.md#jak-zacząć) i [APP.md](APP.md) (tryby, konfiguracja ścieżek). Backend offline z CI (`offline-portable-windows`) działa po ustawieniu `ZENBRIDGE_OFFLINE_EXE`.

## Dane Gothica

Korzystaj z własnej instalacji Gothic II: Noc Kruka 2.6 i pracuj na kopiach. Nie kopiuj plików gry do repozytorium. Podgląd 3D wymaga kopii gry z Union 1.0m (instalator ją przygotowuje).
