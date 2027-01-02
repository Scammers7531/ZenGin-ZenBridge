# Raport kandydata 1.0.0-rc.3

[English version](RC3_REPORT.en.md)

Data: 2027-01-02. RC3 usuwa błąd klasy wizualizacji nowych obiektów `.3DS` z RC1 i RC2 oraz fałszywie dobry wynik `engine_load_check`, znaleziony w audycie 2027-01-01 jeszcze przed wydaniem. Oznaczenia: **[gra]** prawdziwy Gothic II NK na kopii testowej, **[pakiet]** prawdziwy program offline bez gry, **[test]** test automatyczny.

**Nie potwierdzamy jeszcze zgodności z GO3.** Oryginalnego świata nie mieliśmy. Test trzeba wykonać na nim samym.

## Co się zmieniło

Pełna lista: [CHANGELOG.md](../CHANGELOG.md). Naprawa światów z RC1 i RC2: [REPAIR_RC_WORLDS.md](REPAIR_RC_WORLDS.md).

- Nowe zwykłe obiekty `.3DS` mają klasę `zCProgMeshProto`. `zCMesh` zostaje tylko przy `zCVobLevelCompo`.
- Program wykrywa i naprawia obiekty zapisane w starszych wersjach, a nowa niezgodność blokuje zapis.
- `engine_load_check` wczytuje w grze dokładnie ten plik, który zapisano, i daje `ok: true` tylko wtedy, gdy ma dowody.

Kontrola integralności nie została osłabiona.

## `engine_load_check`: fałszywie dobry wynik (P2)

**Odtworzenie [gra].** Świat OLDWORLD z trzema nowymi stołami zapisał prawdziwy program z paczki RC2. Kod sprzed poprawki (`c459411`) dał dla tego samego pliku:

| Dziennik silnika | `ok` | `log_lines` | Błędy |
|---|---|---|---|
| działa | `false` | 368 | 3 błędy klasy |
| nie działa | **`true`** | **0** | brak |

**Poprawka.** Wynik `passed` wymaga wszystkich warunków:

- wtyczka wysyła przez silnik jednorazowy znacznik błędu przed wczytaniem i po nim, a dziennik odbiera oba;
- suma SHA-256 wczytanego pliku zgadza się ze sprawdzanym, a plik nie zmienił się w trakcie;
- silnik widzi co najmniej tyle obiektów, ile jest w pliku (pusty plik gra wczytuje bez żadnego błędu);
- nie ma błędów silnika ani okien.

Brak dowodu daje `unverified`, a błąd `failed`. Oba mają `ok: false`.

**Wyniki po poprawce [gra]:**

| Plik lub warunek | Wynik |
|---|---|
| OLDWORLD z RC2 z wadliwymi obiektami | `failed`, błąd klasy |
| ten sam świat po `repair_world` i zapisie | `passed` |
| oryginalne OLDWORLD, NEWWORLD (2 wersje), ADDONWORLD, DRAGONISLAND | `passed`, 0 błędów |
| dziennik wyłączony albo przejęty przez inny zSpy | `unverified` |
| pusty plik | `unverified` |
| plik losowy, ucięty, z samym nagłówkiem | `failed` |
| plik zablokowany, nieistniejący, zmieniony po zapisie; niezapisane zmiany | odmowa przed startem gry |

Sprawdzane pliki ZEN, zapisy gry i `Gothic.ini` zostały bez zmian.

## Klasy wizualizacji

40 różnych modeli `.3DS` wybranych z 202 użytych w OLDWORLD dostało tę samą klasę co obiekty oryginalne, a silnik wczytał zapisany świat bez błędu. Cały scenariusz: 20/20 **[gra]**.

## Testy

| Test | Wynik |
|---|---|
| Regresja w grze, 54 pozycje (`scripts/app/regression.py`) | 53 zaliczone od razu, 1 po poprawce skryptu testowego, zob. niżej |
| Testy programu **[test]** | 460 testów, wszystkie zaliczone (1 pominięty) |
| CI: Linux GCC, Linux ASan/UBSan, Windows MSVC, pakiet Windows | zielone dla commita `6bee06e`; commit wydania musi być zielony przed publikacją |
| OLDWORLD, NEWWORLD, ADDONWORLD: zapis i ponowny odczyt **[pakiet]** | 3/3 |

Regresja trwała od 2027-01-01 17:11 do 2027-01-02 01:24 na commicie `6bee06e`. Backend offline i wtyczka w paczce są te same co w regresji. Po niej zmieniły się tylko skrypty testowe, ich test i dokumentacja. Wyniki sprawdzenia gotowej paczki i jej SHA-256 są w opisie wydania, bo paczka zawiera ten raport.

### Co nie przeszło po drodze

Każde uruchomienie gry w regresji ma teraz włączony dziennik silnika, a błąd, okno i niepotwierdzony dziennik oblewają pozycję. Ta ostrzejsza kontrola ujawniła problemy, które wcześniej uchodziły za sukces.

| Przebieg | Wynik | Przyczyna |
|---|---|---|
| pierwszy (`e8cfdf5`) | 33/53 | 14 pozycji: błąd `BSP leaf destroyed` podczas kompilacji, **błąd programu**, naprawiony; w jednej z nich także model brakujący celowo. 2 pozycje: tylko celowo brakujące modele, dopuszczone wyłącznie w swoich pozycjach. 1: pomiar movera. 3: brak plików testowych lub Blendera |
| drugi (`c459411`) | 48/48 wykonanych | przerwany, bo audyt P2 zmienił kod |
| trzeci (`6bee06e`) | 53/54 | `scenario_concurrency.py`: scenariusz 46/46, ale kontrola dziennika zgłosiła 2 z 7 uruchomień gry. Scenariusz celowo zabija grę i nie zdążyły one potwierdzić dziennika |
| powtórka po poprawce | `scenario_concurrency.py` 46/46, `scenario_stability.py` 26/26 | oba niepotwierdzone uruchomienia są na liście gier zabitych przez scenariusz; pomijany jest tylko brak ostatniego potwierdzenia w grze zabitej przez sam scenariusz; błędy i okna liczą się dalej |

## Znane ograniczenia

[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md). Dodatkowo:

- `passed` mówi, że świat wczytał się bez zgłoszonego błędu. Nie sprawdza rozgrywki, skryptów ani wyglądu.
- `engine_load_check` wymaga kopii gry z wtyczką.
- Gdy scenariusz regresji zabija cały program razem z grą, dziennik tego jednego uruchomienia przepada i nie jest oceniany.
- Zapis światów jest eksperymentalny, więc pracuj na kopiach. Nie testowano na świeżym Windows 11.
