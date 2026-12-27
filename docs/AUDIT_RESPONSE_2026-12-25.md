# Odpowiedź na niezależny audyt ZenBridge 1.0 RC

[English version](AUDIT_RESPONSE_2026-12-25.en.md)

Audyt dotyczył commita `1d578bc`. Ten dokument odpowiada osobno na każde znalezisko; opisuje commit `4b93eab`. Kandydat jest opublikowany jako [1.0.0-rc.1](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.1) (Pre-release). Stabilne ZenBridge 1.0 **nie jest wydane**, a kopii GO3 nie zmieniano.

Oznaczenia dowodów: **[gra]** prawdziwy Gothic II NK na kopii testowej, **[pakiet]** prawdziwy backend bez gry, **[test]** testy automatyczne w CI.

| Znalezisko | Ocena audytora słuszna? | Stan |
|---|---|---|
| A-01 równoważność ze Spacerem | tak | uzupełnione: 25 z 25 obszarów z dowodem z gry |
| A-02 zapis mimo błędów parsera | tak, a problem był większy | naprawione |
| A-03 wzrost pamięci | tak | naprawione, z asercją w teście |
| A-04 szew światła regionalnego | tak | szew usunięty; region nadal nie jest szybszy |
| A-05 braki panelu | tak | uzupełnione |
| A-06 wywołanie to nie dowód | tak | dowody liczone osobno na sześciu poziomach |
| A-07 fałszywe błędy kontroli macierzy | tak | naprawione |
| A-08 wyjątek dla plików ZEN w pakiecie | tak | naprawione |

## A-01: równoważność ze Spacerem II

- [Audyt 143 funkcji](SPACER_PARITY_AUDIT.md) zaktualizowano według kodu i samego Spacera: 107 pozycji potwierdzonych w grze, 25 potwierdzonych testem (wynik nie zależy od gry), 11 nie dotyczy pracy agenta. Nie ma już pozycji częściowych ani brakujących.
- [Macierz 25 obszarów](SPACER_PARITY_MATRIX.md): każdy obszar ma dowód z gry.
- Uzupełniono wszystko, co wymienił audyt: scalanie światów i siatek, pola klas i materiałów, movery, tory kamer, triggery, UV, filtry zaznaczania, mgłę, trawę, mody i zasoby.
- Listę klas obiektów wzięto z **samego silnika**, nie z dokumentacji. Wykazała 11 klas, które Spacer umiał tworzyć, a ZenBridge nie (np. teleport i strefę pogłosu). Zostały dodane i sprawdzone w grze.
- Świadomych wyłączeń jest niewiele i są opisane w sekcji 7 audytu funkcji. Wymagań nie usunięto.

Dowody: `scenario_editing_tools.py` 63/63, `scenario_modder.py` 14/14 **[gra]**; zgodność audytu z wynikami sprawdza `check_spacer_audit.py --results`.

## A-02: zapis mimo błędów parsera

Audytor miał rację, a przyczyna była szersza niż opisana: program zapisywał też światy z nieznaną sekcją, z zamienionymi polami i ucięte pliki BINARY.

- Każdy niewyjaśniony błąd odczytu blokuje domyślnie zapis, podgląd, kompilację, kopiowanie i import. Zgodę można wyrazić tylko na **konkretną, pokazaną listę strat**.
- Plik jest przy otwarciu porównywany pole po polu na surowych bajtach, więc nieznane pole znanej klasy jest wykrywane, choć biblioteka odczytu o nim milczy.
- Obiekty klas nieznanych ZenKit są przenoszone bajt w bajt, a drugi, niezależny czytnik sprawdza to przy każdym zapisie.
- Pierwsza wersja poprawki zepsuła zapis światów z nieznanymi klasami. CI to wykryło i zostało to naprawione, zanim cokolwiek trafiło do pakietu.

Dowody: `test_damaged_worlds.py` 215/215 (ASCII, BINARY, BIN_SAFE), `test_unknown_classes.py` 255/255 **[test]**; `scenario_g07_engine.py` 14/14 + 19/19 **[gra]**.

## A-03: wzrost pamięci

Przyczyną były dwa wycieki **samego silnika** przy podmianie świata. Nie był to cache ani fragmentacja: pamięć rosła o ok. 28 MB na parę światów bez końca.

- Wtyczka zwalnia te dane po każdym wczytaniu.
- Test ma próg i kontrolę, która wykrywa celowo przywrócony wyciek.
- Gdyby pamięć mimo to przekroczyła 1200 MB, program sam uruchamia grę ponownie przed następnym wczytaniem. Świat i historia zmian są w osobnym procesie, więc nic nie ginie.

Dowody: `scenario_world_reloads.py`, 30 przeładowań: 10/10, z kontrolą, która wykrywa przywrócony wyciek (ok. +28 MB na wczytanie), 100 przeładowań: 4/4, zmiana pamięci +0,18 MB (OLDWORLD) i −0,19 MB (NEWWORLD) na wczytanie **[gra]**.

## A-04: światło regionalne

- Szew usunięto: na granicy regionu stare i nowe światło są łączone na samych mapach świateł. W niekorzystnym miejscu OLDWORLD ostra granica daje różnicę do 128 poziomów, a z pasem przejściowym wynosi ona 0 na wszystkich 170 krawędziach map.
- Mapy poza pasem się nie zmieniają. W środku regionu żadna z 347 map nie odbiega od pełnego przeliczenia o więcej niż przesunięcie o jeden teksel.
- To drugie nie było prawdą do 2026-12-26: 10 map miało stare albo zastępcze światło, a nasz test to przepuszczał. Błąd i test poprawiono.
- **Nie jest szybsze.** Silnik i tak przelicza cały świat (OLDWORLD, jeden przebieg: region 29–33 s, całość 24–26 s); nie deklarujemy przyspieszenia.
- Wynik jest oznaczony jako roboczy także w pliku obok zapisu. Zapis końcowy (`final=true`) i budowanie moda są odrzucane, dopóki cały świat nie zostanie przeliczony.

Dowód: `scenario_region_seam.py` 29/29 **[gra]**.

## A-05: panel

Nowa zakładka „Narzędzia” ma 65 formularzy w 10 grupach. Zakres zmiany można obejrzeć na obrazie z gry przed jej wykonaniem. Zadanie audytora (import, portal, transformacja, konflikt, cofnięcie) wykonano w przeglądarce bez wpisywania poleceń i JSON. Cztery najnowsze formularze (obiekty silnika) sprawdzono tak samo na programie z pakietu; trzy znalezione błędy panelu naprawiono. Szczegóły i braki: [GUI_AUDIT.md](GUI_AUDIT.md). Nie sprawdzano użyteczności z udziałem osoby, która nie zna programu.

## A-06: dowody działania poleceń

Dowody są liczone osobno: wywołanie, skutek, trwałość po zapisie, cofnięcie, odczyt z silnika, odmowa. Wszystkie 243 polecenia mają sprawdzony skutek, a 61 operacji krytycznych ma komplet wymaganych poziomów. Każde polecenie odrzuca błędne dane bez zmiany świata. Zasady i granice tych liczb: [API_TESTS.md](API_TESTS.md).

Nowe testy znalazły błędy, których wcześniejsze nie wykrywały, m.in. mover, który nigdy nie ruszał, polskie litery w celach triggerów i mylący raport różnic. Lista: [CHANGELOG.md](../CHANGELOG.md).

## A-07 i A-08

- Kontrola macierzy daje ten sam wynik w świeżym klonie i działa w CI.
- Wyjątek dla `.ZEN` usunięto. Zasoby gry są rozpoznawane po treści, nie tylko po nazwie, a gotowy ZIP jest sprawdzany osobno.

## Timeouty, awarie, współbieżność, punkty kontrolne i historia

| Temat | Wynik | Dowód |
|---|---|---|
| Długie operacje | limit czasu rośnie z wielkością świata (NEWWORLD ok. 3 h 50 min); po przekroczeniu jest osobny błąd, bez ponowienia. Postęp i anulowanie działają w trakcie kompilacji | `ctest` **[test]**; `scenario_compile_progress.py` 18/18 **[gra]** |
| Awaria gry | gra zabita w trzech chwilach wczytywania i w połowie liczenia światła: podgląd wraca w nowym procesie. Liczenie światła program sam ponawia raz; po dwóch awariach pod rząd jest czytelny błąd, a świat zostaje bez zmian. Znaleziony i naprawiony błąd: ponowienie zawsze zawodziło | `scenario_concurrency.py` 46/46, `scenario_stability.py` 26/26 **[gra]** |
| Awaria programu | serwer zabity, gdy trzech klientów wprowadzało zmiany: po `recover_session` są wszystkie potwierdzone zmiany i historia cofania | `scenario_concurrency.py` **[gra]** |
| Współbieżne żądania | polecenia wykonują się po kolei; żadna zmiana nie ginie, a silnik pokazuje dokładnie to, o co prosili klienci. Znaleziony i naprawiony błąd: dziennik przypisywał cudzą zmianę odczytowi | `scenario_concurrency.py` **[gra]**, `test_real_tools.py` **[test]** |
| Punkty kontrolne | zapis etapami: cofnięcie i ponowienie przechodzi przez zapisy, a plik wcześniejszego etapu nie jest nadpisywany bez zgody | `test_real_tools.py` **[test]** |
| Historia edycji | przeżywa zapis, awarię backendu i programu; nie przeżywa świadomego zamknięcia świata | `ctest` **[test]**, jw. **[gra]** |

Ograniczenie: w trakcie kompilacji pozostałe polecenia czekają w kolejce; od razu odpowiadają tylko `compile_progress`, `operation_progress` i `compile_cancel`.

## Wymagane testy lokalne

| Nr | Test | Wynik |
|---|---|---|
| 1 | instalator w PowerShell 5.1 i 7 (junction, symlink, hardlink, 8.3, subst, tylko do odczytu, zmieniony manifest, przerwanie) | 49 testów w każdej wersji: 48 zaliczonych, 1 pominięty lokalnie (symlink wymaga uprawnień administratora); CI wykonało komplet 49/49 w obu wersjach (`4ed4fd6`) **[test]** |
| 2 | pakiet: sumy, licencje, brak plików gry, ścieżka ze spacją i polskimi literami | w izolacji 22/22 **[pakiet]**, prawdziwa instalacja i gra 20/20 **[gra]**; SHA-256 w [RC_REPORT.md](RC_REPORT.md) |
| 3 | zapis i otwarcie na kopii GO3 | **niewykonany**: to osobny test odbiorczy |
| 4 | uszkodzone pliki ZEN | zaliczone (A-02) |
| 5 | materiały z kontrolą negatywną, 30 kompilacji światła, integralność map | materiały 49/49, 30 kompilacji światła 163/163, mapy i siatka 71/71 **[gra]** |
| 6 | 30 i 100 przeładowań | zaliczone (A-03) |
| 7 | pełne światło końcowe i granice regionów | zaliczone (A-04), pełne światy: OLDWORLD 99/99, NEWWORLD i ADDONWORLD 34/34 **[gra]** |
| 8 | zadanie odbiorcze agenta | `scenario_acceptance.py` 22/22 **[gra]** |
| 9 | kontrola macierzy w świeżym klonie | zaliczone (CI) |

Pełna regresja na commicie `4b93eab`: 55 z 55 pozycji zaliczone za pierwszym razem ([RC_REPORT.md](RC_REPORT.md)). CI: zielone (Windows, Linux, Linux z ASan/UBSan, pakiet).

## Co zostaje otwarte

- Test odbiorczy na kopii GO3 i decyzja właściciela o stabilnym wydaniu.
- Testy instalatora wykonano na jednym komputerze z Windows 10 i na serwerze CI, nie na świeżym Windows 11.
- Obrazu i dźwięku nie oceniał człowiek; wyglądu fal i odbić materiałów nie oceniano wcale.
- Pozostałe ograniczenia: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
