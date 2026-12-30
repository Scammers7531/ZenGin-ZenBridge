# Instalacja

[English version](INSTALLATION.en.md)

## Pakiet przenośny (Windows x64)

Jeden folder zawiera wszystko, czego program potrzebuje (Python, program, silnik offline, wtyczkę do podglądu 3D, dokumentację, instalator). Zasoby gry nie są dołączone. Pliki programu nie są podpisane cyfrowo, więc Windows może ostrzec przed ich uruchomieniem.

1. Pobierz `zenbridge-1.0.0-rc.2-windows-x64.zip` ze strony [wydania v1.0.0-rc.2](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.2). Sumę z PowerShella (`Get-FileHash .\zenbridge-1.0.0-rc.2-windows-x64.zip`) porównaj z plikiem `.sha256` obok paczki.
2. Rozpakuj do dowolnego folderu.
3. Uruchom `Install-ZenBridge.cmd` (albo `Install-ZenBridge.ps1 -GamePath <katalog gry> [-UnionFrom <folder Union>]`). Instalator tworzy kopię gry w `game-copy\`, wypakowuje światy do `worlds\`, zapisuje `config\local.zenbridge.json`.
4. `zenbridge.cmd` (GUI), `zenbridge.cmd stdio` lub `zenbridge.cmd serve` (agent).

Szczegóły, wymagania (w tym Union 1.0m, którego ZenBridge nie dołącza) i rozwiązywanie problemów: [USER_GUIDE.md](USER_GUIDE.md). Pakiet buduje `scripts/package-portable-app.py`.

## Z repozytorium (deweloperzy)

Program uruchamia się ze sklonowanego repozytorium: [README.md, „Jak zacząć”](../README.md#jak-zacząć) i [APP.md](APP.md) (tryby, konfiguracja ścieżek). Backend offline z CI (`offline-portable-windows`) działa po ustawieniu `ZENBRIDGE_OFFLINE_EXE`.

## Dane Gothica

Korzystaj z własnej instalacji Gothic II: Noc Kruka 2.6 i pracuj na kopiach. Nie kopiuj plików gry do repozytorium. Podgląd 3D wymaga kopii gry z Union 1.0m (instalator ją przygotowuje).
