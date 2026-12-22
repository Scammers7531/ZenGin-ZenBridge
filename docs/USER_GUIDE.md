# ZenBridge: instrukcja użytkownika

[English version](USER_GUIDE.en.md)

ZenBridge to edytor światów Gothic II: Noc Kruka dla agentów AI (zamiennik Spacera II) z graficznym podglądem z oryginalnego silnika. Agent pracuje przez interfejs poleceń ([AGENT_GUIDE.md](AGENT_GUIDE.md)); Ty możesz obserwować jego pracę w przeglądarce.

## Wymagania

- Windows 10/11 (64-bitowy), ok. 2 GB wolnego miejsca na dysku.
- Gothic II: Noc Kruka 2.6 (Twoja kopia gry; ZenBridge nie zawiera żadnych zasobów gry).
- **Union 1.0m** do podglądu 3D i kompilacji. Jeśli Twoja gra go ma, instalator użyje go z niej; jeśli nie, podaj folder z plikami Union (`-UnionFrom`) albo umieść je w `union\`. Union to osobny program społeczności Gothica; ZenBridge go nie dołącza.
- Bez gry i Union działa edycja offline: obiekty, WayNet, zapis, analiza i walidacja światów.

## Instalacja

1. Rozpakuj paczkę do dowolnego folderu (np. `D:\ZenBridge`).
2. Uruchom `Install-ZenBridge.cmd` (albo `powershell -ExecutionPolicy Bypass -File .\Install-ZenBridge.ps1 -GamePath "D:\Gry\Gothic II"`). Instalator:
   - znajduje grę (rejestr, Steam, GOG) albo używa `-GamePath`;
   - tworzy **kopię** gry w `game-copy\` (ok. 1,2 GB; bez zapisów, nagrań dialogów, filmów i launchera) i nigdy nie zmienia oryginału;
   - dodaje Union (jeśli trzeba) i wtyczkę ZenBridge do kopii;
   - wypakowuje oryginalne światy (`OLDWORLD`, `NEWWORLD`, `ADDONWORLD`) do `worlds\` z sumami SHA-256;
   - zapisuje `config\local.zenbridge.json`.
   Jeśli folder ZenBridge ma w ścieżce polskie znaki (np. profil `C:\Users\Paweł`), podaj miejsce na kopię gry z samymi literami łacińskimi: `-Target "C:\ZenBridge-gra"`. Union nie uruchamia gry ze ścieżki z takimi znakami; sam ZenBridge może w niej zostać.
3. `Install-ZenBridge.ps1 -Check` sprawdza stan instalacji.
4. `-Recreate` odtwarza kopię gry, ale **tylko** taką, którą utworzył ten sam ZenBridge i w której od instalacji nic się nie zmieniło. Po pierwszym użyciu podglądu w kopii są już nowe pliki, więc instalator zwykle odmówi i niczego nie skasuje. Utwórz wtedy kopię w nowym katalogu, np. `-Target "C:\ZenBridge-gra-2"`; ZenBridge od razu zacznie jej używać. Starą usuń sam, gdy sprawdzisz, że nie ma w niej Twoich światów ani zapisów. Szczegóły: [INSTALLER_SAFETY.md](INSTALLER_SAFETY.md).

## Uruchamianie

| Polecenie | Efekt |
|---|---|
| `zenbridge.cmd` | GUI w przeglądarce (serwer wyłącznie na `127.0.0.1`, dostęp tokenem z adresu) |
| `zenbridge.cmd serve` | serwer HTTP dla agenta; token w pierwszym wierszu |
| `zenbridge.cmd stdio` | polecenia JSON po jednym w wierszu (dla agentów uruchamiających proces) |

## GUI

Okno pokazuje obraz świata z silnika Gothic II, drzewo obiektów (hierarchia), właściwości zaznaczonego obiektu, zasoby gry (modele i tekstury), WayNet oraz dziennik zmian z rewizjami, także tych wykonanych przez agenta. GUI i agent korzystają z **tego samego** systemu edycji: zmiana wykonana jednym jest widoczna u drugiego, a Cofnij/Ponów dotyczy wspólnej historii. Pasek stanu pokazuje, czy podgląd jest aktualny (`current`) czy nieaktualny (`stale`).

## Pliki i bezpieczeństwo

- `worlds\` oryginalne światy (tylko odczyt, nie zmieniaj).
- `work\saves\` światy zapisane przez ZenBridge (każdy zweryfikowany ponownym odczytem); `work\exports\` pliki pomocnicze; `work\screens\` zrzuty.
- Żeby zagrać w zapisany świat, skopiuj plik `.ZEN` do `game-copy\_work\Data\Worlds\` i uruchom go w kopii gry albo wprowadź do swojego moda zwykłym sposobem. ZenBridge sam niczego nie wstawia do oryginalnej instalacji.
- Nie publikuj plików gry ani światów z `worlds\`: zawierają chronione prawem autorskim zasoby.

## Rozwiązywanie problemów

| Objaw | Co zrobić |
|---|---|
| Instalator: „Nie znaleziono Gothic II” | podaj `-GamePath` z katalogiem zawierającym `System\Gothic2.exe` i `Data\Worlds_Addon.vdf` |
| „Brak Union” | podaj `-UnionFrom` albo umieść pliki Union w `union\`, potem `-Recreate`; jeśli instalator odmówi, podaj nowy katalog `-Target` |
| Komunikat `[ZB-SAFE:…]` | instalator odmówił, bo mógłby skasować lub nadpisać cudze dane; nic nie usunięto. Znaczenie kodów: [INSTALLER_SAFETY.md](INSTALLER_SAFETY.md) |
| Podgląd `engine_down` | `refresh_preview` uruchomi grę ponownie; jeśli się nie udaje, uruchom `Install-ZenBridge.ps1 -Check` |
| Za mało miejsca | instalacja potrzebuje ok. 2 GB; zrzuty i zapisy w `work\` można usunąć |
| Kompilacja dużego świata trwa długo | NEWWORLD ok. godziny na dwurdzeniowym komputerze; to czas obliczeń, nie awaria |

Znane ograniczenia: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md). Porównanie ze Spacerem II: [SPACER_PARITY_MATRIX.md](SPACER_PARITY_MATRIX.md).
