# Raport gotowości ZenBridge 1.0 RC

[English version](RC_REPORT.en.md)

Stan: 2026-12-22, gałąź `claude/project-thread-yuynq2`. To **kandydat**, nie wydanie: nie ma tagu, wydania na GitHubie ani scalenia do `main`. Oznaczenia dowodów: **[gra]** — prawdziwy Gothic II NK na kopii testowej; **[pakiet]** — prawdziwy backend offline bez gry; **[test]** — testy jednostkowe.

## 1. Ocena

Kandydat jest gotowy do niezależnego audytu kodu i do testu praktycznego na kopii GO3. Nie jest gotowy do wydania 1.0: otwarte punkty są w sekcji 4, a dwa z nich wymagają decyzji właściciela.

## 2. Co zostało domknięte w etapie RC

| Pozycja | Wynik | Dowód |
|---|---|---|
| A05 zapis bez siatki (`save_world uncompiled`) | działa | `scenario_uncompiled_indoor.py` 25/25 **[gra]** |
| A13 kompilacja `mode=indoor` | działa; sektory indoor nie mają nazw | jw. |
| F05 `STATIC_LIGHT_NO_PORTAL` | zgodna z silnikiem dla 2750/2750 świateł statycznych NEWWORLD; na małych światach różnica opisana w sekcji 4 | `diag_light_sectors.py` 19/19 **[gra]** |
| I04 zakładka Spawn, `spawnlist_spacernet.txt` | działa; na `STARTUP_NEWWORLD` zbiera spawn ze skryptów gry | `suite_scripts.py` **[pakiet]**, GUI |
| I06 `oCNpc` w ZEN | działa; wcześniejsza „blokada silnika” była błędem postaci zapisu | `scenario_npc_zen.py` 21/21 **[gra]** |
| H16 zapis PFX (`script_patch_dat`) | działa bez kompilatora Daedalus, z ograniczeniami z sekcji 4 | `scenario_pfx_dat.py` 12/12 **[gra]** |
| G-14 czas, deszcz, renderowanie, zasięg | powtórzone | 15/15, 14/14, 13/13, 9/9 **[gra]** |
| G-18 podgląd PFX | powtórzone | 22/22 **[gra]** |
| P2 trwałość kompilacji regionalnej | potwierdzona | 216/216 i 291/291 **[gra]** |
| Skutki poleceń API w silniku | potwierdzone | `scenario_api_engine.py` 40/40 i 15/15 **[gra]** |
| GUI | audyt wszystkich zakładek, trzy znalezione błędy naprawione | [GUI_AUDIT.md](GUI_AUDIT.md) |

Wyniki w tej tabeli, poza wierszem `oCNpc`, pochodzą sprzed łatki ZenKit 0017 i poprawek GUI. Obszary, których te zmiany mogły dotknąć, sprawdza regresja w sekcji 3.

## 3. Regresja na kodzie kandydata

Każdy wiersz to przebieg z 2026-12-21/22. Wtyczka i backend offline nie zmieniły się po tych przebiegach. Po regresji geometrii zmieniono tylko program w Pythonie (kontrola ścieżki kopii gry), instalator i testy; te zmiany sprawdzają testy jednostkowe i test instalacji z sekcji 5.

| Test | Wynik |
|---|---|
| `scenario_geometry.py`: OLDWORLD, dom, edycje, materiały, occluder | 98/98 **[gra]** |
| `scenario_geometry.py --only newworld,addonworld` (kompilacja, zapis, kolizja, sektory, WayNet) | 34/34 **[gra]** |
| `scenario_region_light.py` (oświetlenie regionu) | 10/10 **[gra]** |
| `scenario_agent.py` (praca agenta na NEWWORLD, undo/redo, zapis) | 68/68 **[gra]** |
| `scenario_stability.py --cycles 5` (awarie gry i serwera, `Gothic.ini`) | 26/26 **[gra]** |
| `scenario_modder.py` (praca modera, wczytanie klas) | 13/13 **[gra]** |
| `scenario_convert_object.py`, `scenario_material_group.py` | 15/15, 6/6 **[gra]** |
| Sześć pakietów API | 113, 243, 84, 94, 78, 100: wszystkie zaliczone **[pakiet]** |
| `acceptance-real-worlds.py` (OLDWORLD, NEWWORLD, ADDONWORLD: odczyt, zapis, weryfikacja) | 3/3 **[pakiet]** |
| `ctest` (backend offline, klasy nieznane, zapis transakcyjny; program) | 2/2 **[test]** |
| CI: Linux GCC, Linux ASan/UBSan, Windows MSVC, pakiet Windows | zielone dla commita `9d75373` (ostatnia zmiana w C++) |

**Nie powtórzono na końcowym kodzie:** długiego testu pamięci G-10 (163/163 w poprzednim etapie, kod kompilacji regionu bez zmian) i pełnych diagnostyk G-10 na domu i siatce płytek (216/216 i 291/291 z 2026-12-21, zmieniły się od tego czasu tylko polecenia diagnostyczne wtyczki).

## 4. Otwarte ograniczenia

1. **G-10, granice regionu.** Róg na granicy regionu, który dzieli cechę z rogiem wewnątrz, może zachować stary kolor albo przejąć kolor wnętrza. Kompilacja regionu nie jest szybsza od pełnej. To nie jest pełne spełnienie pierwotnego kryterium, tylko udokumentowana granica.
2. **F05.** Reguła ocenia liść BSP w pozycji światła, silnik pierwszy liść obiektu. Na domu testowym silnik zgłosił dwa światła więcej niż reguła.
3. **`script_patch_dat`** zmienia tylko pola przypisane w konstruktorze instancji stałą, której nie używa nic innego. W pozostałych przypadkach odmawia. Nowe efekty wymagają kompilatora Daedalus.
4. **`oCNpc`:** w świecie zapisuje się tylko instancja. Zachowania NPC w dłuższej rozgrywce nie sprawdzano.
5. **F09 (kontroler nieba) i H13 (presety kamer dialogowych)** nie są zrobione. Czekają na decyzję właściciela, czy należą do 1.0.
6. **Klasy nieznane ZenKit:** zapis takiego świata jest odrzucany, a nie zachowuje danych.
7. **Zapis nie jest zgodny z oryginałem bajt w bajt.** Zgodność jest strukturalna i sprawdzana przy każdym zapisie.
8. **Union** nie jest w pakiecie (licencja); instalator bierze go z plików użytkownika. Licencja samego ZenBridge nie jest wybrana.
9. **Testy w grze nie działają w CI.** CI obejmuje backend offline i testy statyczne na Linuksie (także ASan/UBSan) i Windows.
10. Pozostałe ograniczenia: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## 5. Pakiet

`python scripts/package-portable-app.py --out build/dist-rc --zip` buduje `zenbridge-portable.zip` (ok. 12 MB, 99 plików, `SHA256SUMS.txt` w środku). Pakiet jest tylko lokalny, nieopublikowany.

- `check-portable-isolated.py`: 19/19. Ścieżka ze spacją i „ąę”, sumy, brak plików gry i danych prywatnych, stdio, HTTP z tokenem i bez, GUI.
- `check-portable-install.py`: 16/16 **[gra]**. Prawdziwa instalacja z oryginalnej gry (tylko odczyt, sprawdzone sumami), uruchomienie Gothica z kopii instalatora, dodanie obiektu, zrzut, zapis i ponowne otwarcie.
- **Znalezione przez ten test:** Union odmawia startu gry ze ścieżki z polskimi znakami albo tyldą. Instalator odrzuca teraz takie miejsce przed kopiowaniem i podpowiada `-Target`, a program zwraca `game_path_unsupported`. Pakiet ZenBridge może leżeć w ścieżce z polskimi znakami, kopia gry nie.

## 6. Instrukcja dla niezależnego audytora

1. **Kod i budowa.** `scripts/fetch-zenkit.sh` pobiera ZenKit w ustalonej rewizji, nakłada 17 łatek i sprawdza sumę drzewa. Potem `cmake -S . -B build` i `ctest` (szczegóły: [ENVIRONMENT.md](ENVIRONMENT.md)).
2. **Od czego zacząć przegląd.** Zapis: `src/offline/world_session.cc` (weryfikacja i odcisk świata). Program: `src/app/zenbridge/core.py`, `geometry_ops.py`, `datpatch.py`. Wtyczka: `src/native/plugin/zenbridge_plugin.cc`. Łatki formatu: `patches/zenkit/`.
3. **Testy bez gry.** `build\tools-python\python.exe -I scripts\app\suite_<nazwa>.py` dla `queries`, `editing`, `assets`, `world`, `scripts`, `geometry`. Zasady i wyrocznie: [API_TESTS.md](API_TESTS.md).
4. **Testy w grze.** Wymagają kopii testowej (`scripts/native/New-NativeTestGame.ps1`). Uruchamiaj po jednym scenariuszu naraz. Każdy zapisuje `result.json` i przywraca wtyczkę oraz `Gothic.ini`.
5. **Szukanie fałszywych zaliczeń.** Najwięcej historii mają diagnostyki G-10: `region_compare.py`, `diag_region_polygons.py` i ich testy `tests/app/test_region_*.py`. Każdy scenariusz powinien mieć kontrolę, która zawodzi po cofnięciu zmiany.
6. **Pakiet.** `scripts/check-portable-isolated.py <zip>` rozpakowuje go do ścieżki z polskimi znakami i sprawdza sumy, brak plików gry, stdio, HTTP i GUI.
7. **Test na GO3** wykonuj wyłącznie na kopii. ZenBridge zapisuje do nowego pliku, ale kopia chroni przed błędem obsługi.
