# Test RC1 na Grupie Oszustów 3: przyczyny blokady zapisu i naprawy

[English version](RC1_GO3_REPORT.en.md)

Stan: 2026-12-30, naprawy są w 1.0.0-rc.2 ([raport RC2](RC2_REPORT.md)). Zgłoszenie dotyczy publicznego `v1.0.0-rc.1` na świecie Khorinis z modyfikacji GO3. Paczka RC1, jej tag i instalacja GO3 DEV pozostają bez zmian. Oznaczenia: **[gra]** prawdziwy Gothic II NK na kopii testowej, **[pakiet]** prawdziwy program offline bez gry, **[test]** test automatyczny, **[kod gry]** odczytane z `Gothic2.exe`.

**Oryginalnego świata GO3 nie mieliśmy.** Obie różnice odtworzyliśmy na świecie o podobnej wielkości (7971 obiektów, 1408 punktów WayNet) i sprawdziliśmy na innych modach. Zapis samego GO3 trzeba powtórzyć na laptopie: [lista na końcu](#do-powtórzenia-na-oryginalnym-go3).

## Wynik w skrócie

| Zgłoszenie | Co się działo | Czy zmieniłoby grę | Stan |
|---|---|---|---|
| `visualCamAlign` -1 → 255 (7 obiektów) | program ucinał liczbę do 8 bitów | nie: silnik czyta z niej tylko dwa bity, a -1, 3 i 255 mają je takie same | naprawione, plik zachowuje -1 |
| wersja `oCWorld` 36865 → 64513 | program nie zapamiętywał wersji korzenia i wpisywał stałą | nie przy tych dwóch liczbach; tak, gdyby w pliku było 0 | naprawione, wersja zostaje z pliku |
| zamknięcie programu kasowało skompilowaną siatkę | dziennik sesji wskazywał na usunięty plik | utrata niezapisanej pracy | naprawione |
| znalezione przy okazji: bardzo duży świat w BIN_SAFE | program ogłaszał poprawny zapis pliku, którego nie umiał potem otworzyć | tak, plik miał pomieszane nazwy pól | naprawione; GO3 (7875 obiektów) jest daleko poniżej granicy |

Kontrola integralności miała rację: plik po zapisie różniłby się od źródła. **Nie została osłabiona**, nic nie trafiło na listę ignorowanych i nie użyto `allow_class_loss`. Zmienił się zapis, nie kontrola źródła.

## `visualCamAlign`

- **Przyczyna.** ZenKit trzymał wartość w typie 8-bitowym bez znaku. Plik ASCII ze Spacera ma `-1`, program zapisałby `255`.
- **Skąd ujemne liczby [kod gry].** Silnik trzyma to pole na dwóch bitach ze znakiem. Przy zapisie (0x5FEFC2) rozszerza znak, więc ustawienie 2 (FULL) zapisuje jako `-2`, a 3 jako `-1`. Przy odczycie (0x5FF9C7) bierze tylko dwa najniższe bity.
- **Ocena.** Różnica pozorna dla gry, ale prawdziwa w pliku, dlatego program ma zachować liczbę dokładnie.
- **Naprawa.** Łatka ZenKit 0021: pełna liczba ze znakiem dla `visualCamAlign` i `visualAniMode`. To drugie pole silnik przechowuje całe, więc tam ucięcie byłoby prawdziwą stratą.
- **Kontrola po zapisie.** BIN_SAFE i BINARY mają na to pole dwa bity, więc w tych formatach porównywane są dwa bity: -2 i 2 to ten sam zapis, a -1 i 1 nadal są błędem. W ASCII wartość musi być identyczna.

## Wersja `oCWorld`

- **Przyczyna.** Odczyt świata pomijał numer wersji korzenia, a zapis wpisywał stałą `64513` z oryginalnych światów gry. Światy ze Spacera mają `36865` (także Velaya i Archolos). Przy okazji: wersja `0` była traktowana jak „nieznana” i też podmieniana.
- **Ocena [kod gry].** `zCWorld::Unarchive` (0x626F3E) sprawdza tylko, czy wersja jest mniejsza niż 1 i wtedy czyta stary układ danych. 36865 i 64513 działają więc tak samo, a zamiana 0 na inną liczbę mogłaby zepsuć odczyt.
- **Naprawa.** Łatka ZenKit 0022: numer z pliku zostaje przy zapisie, także 0.

## Zamknięcie i odzyskanie sesji

- **Przyczyna.** Zwykłe zamknięcie z niezapisaną pracą zostawiało dziennik dla `recover_session`, ale kasowało pliki siatek, na które dziennik wskazuje. Po ponownym uruchomieniu program odtwarzał 0 z 2 zmian (`recovery_incomplete`).
- **Naprawa.** Pliki zostają razem z dziennikiem. Po zapisie i zamknięciu nie zostaje nic.

## Granica formatu BIN_SAFE

- **Przyczyna.** BIN_SAFE numeruje nazwy pól 16 bitami, a każdy obiekt świata ma w nim własną nazwę (`childsN`). Świat powyżej około 65 tysięcy obiektów nie mieści się w tabeli i numery się powtarzają. Weryfikacja po zapisie tego nie widziała, bo ZenKit nie sprawdza nazw. Wykrył to dopiero zapis Archolos: 69 572 nazwy, 65 536 numerów.
- **Naprawa.** Taki zapis kończy się błędem `format_limit`, bez pliku, ze wskazaniem formatu `ascii`. Podgląd przechodzi na ASCII sam. Każdy zapis ASCII i BIN_SAFE jest teraz sprawdzany także drugim czytnikiem, niezależnym od ZenKit, tym samym co przy otwieraniu.

## Co zweryfikowano

| Sprawdzenie | Wynik |
|---|---|
| Odtworzenie na programie sprzed naprawy **[pakiet]** | te same dwie różnice co w GO3, zapis zablokowany |
| Ten sam świat po naprawie: dodanie obiektu, `undo`, `redo`, zapis ASCII i BIN_SAFE, ponowne otwarcie **[pakiet]** | 0 różnic, wersja 36865 i wszystkie 7 wartości zachowane |
| Podgląd zapisanego świata i wczytanie w silniku **[gra]** | 23/23; gra po wczytaniu źródła i obu zapisów sama zapisała świat: 0 różnic, a wartości -1 i -2 wypisuje także ona |
| Zapis niezmienionych światów OLDWORLD, NEWWORLD i ADDONWORLD w BIN_SAFE i ASCII **[pakiet]** | 0 różnic, wersje wszystkich klas bez zmian |
| Archolos, prawdziwy mod ze Spacera (69 390 obiektów), na programie sprzed naprawy **[pakiet]** | te same dwie różnice: `-2 → 254` na `SWAMP_GATE` i `36865 → 64513`, zapis zablokowany |
| Archolos po naprawie, zapis ASCII i ponowne otwarcie **[pakiet]** | 0 różnic, wersje wszystkich klas i -2 zachowane |
| Pełny zestaw testów offline i programu **[test]** | 180/180 przypadków offline, pozostałe grupy bez błędów |

**Testy, które mają wykryć prawdziwą utratę danych [test].** `tests/offline/test_raw_values.py` buduje pliki niezależnie od ZenKit. Sprawdza sześć wartości i cztery wersje korzenia w obu formatach. Zapis musi nadal odmówić przy nieznanym polu, zmienionej wartości i wartości `visualAniMode`, która nie mieści się w BIN_SAFE. Osobny test pilnuje, że kontrola źródła nadal zgłasza `-1 → 255`, `-1 → 0`, `36865 → 64513` i `36865 → 0`. Na starym programie `test_raw_values.py` kończy się 22 błędami, a `tests/app/test_shutdown_recovery.py` trzema.

Powtórzenie próby w grze: `scripts/app/scenario_raw_values.py`.

## Inne mody: osobne ograniczenia

Te światy nadal nie dają się zapisać, z innych powodów niż GO3. Program odmawia i nie zmienia pliku.

- **Velaya:** różnica w spakowanych danych dwóch strzał (`oCItem`, „PFEIL VON DUMMY-GENERATOR”). Przyczyna niezbadana.
- **Złote Wrota (SAMOA):** jeden obiekt ma uszkodzoną macierz obrotu (`rotation_corrupt`). Zapis w ASCII blokuje też klasa `zCTouchDamage`, której ZenKit nie zna.

## Do powtórzenia na oryginalnym GO3

1. Otworzyć Khorinis: `source_integrity` powinno zwrócić `ok: true`, bez siedmiu obiektów i bez wersji `oCWorld`.
2. Dodać obiekt, `undo`, `redo`, zapisać pod nową nazwą. Oczekiwane: `verified: true`.
3. Otworzyć zapisany plik ponownie i porównać liczby: 7875 obiektów (plus dodany), 1235 punktów, 1407 połączeń, 776 materiałów, 86 sektorów.
4. Obejrzeć zapisany świat w podglądzie, a potem w zwykłej grze GO3.
5. Zamknąć program z niezapisaną zmianą, uruchomić go ponownie i użyć `recover_session`.

Jeśli krok 1 pokaże inne różnice, prosimy o całą odpowiedź `source_integrity`. Nie należy ich akceptować ani używać `allow_class_loss`.
