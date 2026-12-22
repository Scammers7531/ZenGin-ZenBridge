# Raport gotowości ZenBridge 1.0 RC

[English version](RC_REPORT.en.md)

Stan: 2026-12-22, gałąź `claude/project-thread-yuynq2`. To **kandydat**, nie wydanie: nie ma tagu, wydania na GitHubie ani scalenia do `main`. Oznaczenia dowodów: **[gra]** — prawdziwy Gothic II NK na kopii testowej; **[pakiet]** — prawdziwy backend offline bez gry; **[test]** — testy jednostkowe.

## 1. Ocena

Kandydat jest gotowy do niezależnego audytu kodu i do testu praktycznego na kopii GO3. Nie jest gotowy do wydania 1.0: najpierw audyt, test na GO3 i decyzja właściciela. Otwarte ograniczenia są w sekcji 4.

**Nie używaj wcześniejszych paczek z `-Recreate`:** ich instalator mógł skasować oryginalną grę (błąd P1, naprawiony 2026-12-22, [INSTALLER_SAFETY.md](INSTALLER_SAFETY.md)).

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
| Skutki poleceń API w silniku | potwierdzone | `scenario_api_engine.py` 52/52 **[gra]** |
| H11, H13, B07: klatka kamery z widoku, kamery dialogowe, wyrównanie do podłoża | działa | `suite_world.py` **[pakiet]**, scenariusz kamer 15/15 **[gra]** |
| F09 kontroler nieba | nie jest brakiem względem Spacera II | [SPACER2_MENU.md](SPACER2_MENU.md) |
| P1 instalator mógł skasować grę | naprawione, bramka w CI | 49/49 w PowerShell 5.1 i 7, [INSTALLER_SAFETY.md](INSTALLER_SAFETY.md) |
| Licencja | MIT, teksty licencji komponentów w paczce | `LICENSE`, `THIRD_PARTY_NOTICES.md` |
| GUI | audyt wszystkich zakładek, trzy znalezione błędy naprawione | [GUI_AUDIT.md](GUI_AUDIT.md) |

## 3. Regresja na kodzie kandydata

Wszystkie wiersze to przebiegi z 2026-12-22 na końcowym kodzie programu, wtyczki i backendu offline (commit `4958239`). Późniejsze commity nie zmieniają `src/` ani `patches/`, tylko instalator, skrypty pomocnicze, testy i dokumentację.

| Test | Wynik |
|---|---|
| `scenario_geometry.py`: OLDWORLD, dom, edycje, materiały, occluder | 98/98 **[gra]** |
| `scenario_geometry.py --only newworld,addonworld` | 34/34 **[gra]** |
| `acceptance-real-worlds.py` (OLDWORLD, NEWWORLD, ADDONWORLD) | 3/3 **[pakiet]** |
| `scenario_region_light.py` | 10/10 **[gra]** |
| `diag_region_memory.py` (30 powtórzeń w jednym procesie) | 163/163 **[gra]** |
| `diag_region_polygons.py`, siatka płytek, z kontrolą negatywną | 291/291 **[gra]** |
| `diag_region_polygons.py`, dom, z kontrolą negatywną | 220/220 **[gra]** |
| `scenario_agent.py` (praca agenta na NEWWORLD, undo/redo, zapis) | 68/68 **[gra]** |
| `scenario_api_engine.py` | 52/52 **[gra]** |
| Kamery dialogowe i klatki kamery | 15/15 **[gra]** |
| `scenario_stability.py` (awarie gry i serwera, `Gothic.ini`) | 26/26 **[gra]** |
| `scenario_modder.py` | 13/13 **[gra]** |
| `scenario_convert_object.py`, `scenario_material_group.py` | 15/15, 6/6 **[gra]** |
| `scenario_compile_progress.py`, `scenario_g20_external_3ds.py` | 18/18, 17/17 **[gra]** |
| `scenario_uncompiled_indoor.py`, `diag_light_sectors.py` | 25/25, 19/19 **[gra]** |
| `scenario_npc_zen.py`, `scenario_npc.py`, `scenario_pfx_dat.py` | 21/21, 13/13, 12/12 **[gra]** |
| `scenario_time_rain.py`, `scenario_rain_hold.py`, `scenario_render_view.py`, `scenario_view_range.py`, `scenario_pfx_preview.py` | 15/15, 14/14, 13/13, 9/9, 22/22 **[gra]** |
| Sześć pakietów API: queries, editing, assets, world, scripts, geometry | 113, 243, 84, 109, 78, 100 **[pakiet]** |
| `ctest` (backend offline, klasy nieznane, zapis transakcyjny; program) | 2/2 **[test]** |
| Bezpieczeństwo instalatora, PowerShell 5.1 i 7 | 49/49 w obu **[test]** |
| CI: Linux GCC, Linux ASan/UBSan, Windows MSVC, pakiet Windows | zielone dla commita `4ed4fd6` (ostatnia zmiana w paczce poza dokumentacją) |

Pokrycie: 214 poleceń API, każde ma dowód w grze albo w pakiecie testów (`scripts/app/command_coverage.py`).

Diagnostyka „dom” za pierwszym razem dała 218/219. Kontrola negatywna wybierała region, w którym silnik niczego nie zmienia, więc nie miała czego wykryć. Po poprawieniu wyboru regionu powtórzono całość. `ctest` i testy instalatora powtórzono po ostatniej zmianie instalatora; testów w grze nie, bo kod programu i wtyczki się nie zmienił.

## 4. Otwarte ograniczenia

1. **G-10, granice regionu.** Na granicy może powstać **widoczna krawędź**: w pudle jest światło przeliczone, poza nim oryginalne. W pomiarze na OLDWORLD (dwa celowo niekorzystne pudła) kontrast wzrósł w jednym z 0 do 65 poziomów z 255, w drugim z 56 do 121. Poza pudłem zmieniły się tylko rogi dzielące cechę z wnętrzem (31 i 24 z 469 894). Kompilacja regionu nie jest szybsza od pełnej. To nie jest pełne spełnienie pierwotnego kryterium. Region nadaje się do prób, świat do wydania trzeba przeliczyć w całości. Szczegóły: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
2. **F05.** Reguła ocenia liść BSP w pozycji światła, silnik pierwszy liść obiektu. Na domu testowym silnik zgłosił dwa światła więcej niż reguła.
3. **`script_patch_dat`** zmienia tylko pola przypisane w konstruktorze instancji stałą, której nie używa nic innego. W pozostałych przypadkach odmawia. Nowe efekty wymagają kompilatora Daedalus.
4. **`oCNpc`:** w świecie zapisuje się tylko instancja. Zachowania NPC w dłuższej rozgrywce nie sprawdzano.
5. **Podgląd nie ma przełącznika mgły**, który miał Spacer II. Nie wpływa to na zapisany świat.
6. **Klasy nieznane ZenKit:** zapis takiego świata jest odrzucany, a nie zachowuje danych.
7. **Zapis nie jest zgodny z oryginałem bajt w bajt.** Zgodność jest strukturalna i sprawdzana przy każdym zapisie.
8. **Union** nie jest w pakiecie (licencja); instalator bierze go z plików użytkownika. Biblioteki Visual C++ 2015-2022 (x64 i x86) też trzeba mieć w systemie; instalator sprawdza ich obecność, ale ostrzeżenia nie wypróbowano na komputerze bez nich.
9. **Testy w grze nie działają w CI.** CI obejmuje backend offline i testy statyczne na Linuksie (także ASan/UBSan) i Windows.
10. **`-Recreate` odmawia po użyciu podglądu**, bo gra dopisuje pliki w kopii. Podaj wtedy nowy katalog `-Target`.
11. **Wygląd efektów PFX i światła** powinien ocenić człowiek; testy sprawdzają dane i zmianę obrazu, nie estetykę.
12. Pozostałe ograniczenia: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## 5. Pakiet

`python scripts/package-portable-app.py --out build/dist-rc --zip` buduje `zenbridge-portable.zip` (12 791 649 B, 115 plików, `SHA256SUMS.txt` w środku). Pakiet jest tylko lokalny, nieopublikowany. Zbudowany z commita `d6d87a5` po zielonym CI. SHA-256 (także w `zenbridge-portable.zip.sha256`):

`cf544fc800f562d1022ce92b0266aee8a1f1989faef415829590c8c4bb6b4c39`

Ponowna budowa da inną sumę ZIP (daty plików); zawartość porównuje się przez `SHA256SUMS.txt`.

- `check-portable-isolated.py`: 22/22. Ścieżka ze spacją i „ąę”, sumy, brak plików gry i danych prywatnych, stdio, HTTP z tokenem i bez, GUI.
- `check-portable-install.py`: 20/20 **[gra]**. Prawdziwa instalacja z oryginalnej gry (tylko odczyt, sprawdzone sumami), uruchomienie Gothica z kopii instalatora, dodanie obiektu, zrzut, zapis i ponowne otwarcie. `-Recreate` na kopii z tego testu: nietknięta odtworzona (PowerShell 7), po użyciu podglądu odmowa w 5.1 i 7 bez zmiany żadnego pliku.
- **Znalezione przez ten test:** Union odmawia startu gry ze ścieżki z polskimi znakami albo tyldą. Instalator odrzuca teraz takie miejsce przed kopiowaniem i podpowiada `-Target`, a program zwraca `game_path_unsupported`. Pakiet ZenBridge może leżeć w ścieżce z polskimi znakami, kopia gry nie.

## 6. Instrukcja dla niezależnego audytora

1. **Kod i budowa.** `scripts/fetch-zenkit.sh` pobiera ZenKit w ustalonej rewizji, nakłada 17 łatek i sprawdza sumę drzewa. Potem `cmake -S . -B build` i `ctest` (szczegóły: [ENVIRONMENT.md](ENVIRONMENT.md)).
2. **Od czego zacząć przegląd.** Zapis: `src/offline/world_session.cc` (weryfikacja i odcisk świata). Program: `src/app/zenbridge/core.py`, `geometry_ops.py`, `datpatch.py`. Wtyczka: `src/native/plugin/zenbridge_plugin.cc`. Łatki formatu: `patches/zenkit/`.
3. **Testy bez gry.** `build\tools-python\python.exe -I scripts\app\suite_<nazwa>.py` dla `queries`, `editing`, `assets`, `world`, `scripts`, `geometry`. Zasady i wyrocznie: [API_TESTS.md](API_TESTS.md).
4. **Testy w grze.** Wymagają kopii testowej (`scripts/native/New-NativeTestGame.ps1`). Uruchamiaj po jednym scenariuszu naraz. Każdy zapisuje `result.json` i przywraca wtyczkę oraz `Gothic.ini`.
5. **Szukanie fałszywych zaliczeń.** Najwięcej historii mają diagnostyki G-10: `region_compare.py`, `diag_region_polygons.py` i ich testy `tests/app/test_region_*.py`. Każdy scenariusz powinien mieć kontrolę, która zawodzi po cofnięciu zmiany.
6. **Pakiet.** `scripts/check-portable-isolated.py <zip>` rozpakowuje go do ścieżki z polskimi znakami i sprawdza sumy, brak plików gry, stdio, HTTP i GUI.
7. **Instalator.** Przejrzyj `scripts/portable/ZenBridge-PathGuard.ps1` i `Install-ZenBridge.ps1`, uruchom `build\tools-python\python.exe -I tests\app\test_installer_safety.py` (tylko sztuczne katalogi) i spróbuj znaleźć drogę do skasowania pliku spoza kopii. Zasady: [INSTALLER_SAFETY.md](INSTALLER_SAFETY.md).
8. **Test na GO3** wykonuj wyłącznie na kopii. ZenBridge zapisuje do nowego pliku, ale kopia chroni przed błędem obsługi.
