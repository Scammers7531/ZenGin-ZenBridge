# Raport gotowości ZenBridge 1.0 RC

[English version](RC_REPORT.en.md)

Stan: 2026-12-24, gałąź `claude/project-thread-yuynq2`. To **kandydat**, nie wydanie: nie ma tagu, wydania na GitHubie ani scalenia do `main`. Oznaczenia dowodów: **[gra]** — prawdziwy Gothic II NK na kopii testowej; **[pakiet]** — prawdziwy backend offline bez gry; **[test]** — testy jednostkowe.

## 1. Ocena

**Raport w trakcie aktualizacji (2026-12-24).** Po regresji z sekcji 3 zmienił się kod programu, więc jej wyniki i paczka z sekcji o pakiecie dotyczą starszej wersji. Nie przekazuj ich do audytu; nowa pełna regresja i nowa paczka są w toku.

Po ich zakończeniu kandydat ma być gotowy do niezależnego audytu kodu i do testu praktycznego na kopii GO3. Nie jest gotowy do wydania 1.0: najpierw audyt, test na GO3 i decyzja właściciela. Otwarte ograniczenia są w sekcji 4.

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
| P2 trwałość kompilacji regionalnej | potwierdzona | dom 220/220, siatka 292/292 **[gra]** |
| Skutki poleceń API w silniku | potwierdzone | `scenario_api_engine.py` 52/52 **[gra]** |
| H11, H13, B07: klatka kamery z widoku, kamery dialogowe, wyrównanie do podłoża | działa | `suite_world.py` **[pakiet]**, scenariusz kamer 24/24 **[gra]** |
| Opcjonalne parametry poleceń, których nic nie testowało | sprawdzone, znalezione błędy programu naprawione | `suite_params.py` 81/81 **[pakiet]**, scenariusz kamer **[gra]** |
| Pola obiektów w pamięci gry | 383 z 386 pól w 40 klasach zgodne, 3 wyjątki po stronie silnika (sekcja 4); po drodze naprawione `anim_mode`, `bias`, `ambient` | `scenario_engine_fields.py` 8/8 **[gra]** |
| Polecenia edycji sprawdzane wcześniej tylko bez gry | potwierdzone po zmianie, cofnięciu, ponowieniu oraz po zapisie i otwarciu; po drodze naprawione szukanie podłoża (liście bez kolizji) | `scenario_api_world_edits.py` 83/83 **[gra]** |
| Materiały i UV skompilowanej siatki (`set_material`, `set_polygon_material`, `set_polygon_uv`, `transform_uv`) | zapisują się bez dodatkowej zgody i działają w grze także po zapisie i otwarciu; reszta siatki i kolory wierzchołków bez zmian. Integralność lightmap potwierdzona niezależnym odczytem z pamięci silnika i z zapisu gry; test wykrywa jeden celowo zmieniony bit (pierwsza wersja porównywała tylko liczbę map) | `scenario_mesh_edits.py`: OLDWORLD i NEWWORLD razem 71/71 **[gra]** |
| Modele i archiwa tworzone przez program (`generate_model`, `import_obj_model`, `asset_create_archive`) | gra je czyta; `.MSH` działa w efektach cząsteczkowych, a zwykły obiekt potrzebuje `.MRM` | `scenario_generated_assets.py` 11/11 **[gra]** |
| G-07 nieznane klasy | zachowane w BIN_SAFE i w grze | `scenario_g07_engine.py` 14/14, z `--structure` 17/17 **[gra]** |
| F09 kontroler nieba | nie jest brakiem względem Spacera II | [SPACER2_MENU.md](SPACER2_MENU.md) |
| P1 instalator mógł skasować grę | naprawione, bramka w CI | 49/49 w PowerShell 5.1 i 7, [INSTALLER_SAFETY.md](INSTALLER_SAFETY.md) |
| Licencja | MIT, teksty licencji komponentów w paczce | `LICENSE`, `THIRD_PARTY_NOTICES.md` |
| Otwarcie warsztatu geometrii (NEWWORLD, 460 tys. ścian) | przyspieszone z 87 s do 46 s, z podglądem etapu i czasu. Odczyt OBJ ma szybką ścieżkę dla trójkątów, wynik jest taki sam jak wcześniej. Zostało: eksport siatki 21,5 s, odczyt 24 s | [GUI_AUDIT.md](GUI_AUDIT.md), test `test_geometry_read_obj`, commit `d0e4481` |
| Niezaliczone przywracanie `Gothic.ini` | wyjaśnione i naprawione, zob. „Przywracanie `Gothic.ini`” w sekcji 3 | `scenario_stability.py` 26/26 **[gra]** |
| GUI | audyt wszystkich zakładek, trzy znalezione błędy naprawione | [GUI_AUDIT.md](GUI_AUDIT.md) |

## 3. Regresja na kodzie kandydata

Pełna regresja, 40 testów po kolei, od 2026-12-23 18:35 do 2026-12-24 04:49, na commicie `63d5eb2`. Program, wtyczka i backend offline były te same przez cały przebieg (sumy SHA-256 pobrane na początku i na końcu) i są tymi samymi plikami, które zawiera pakiet. Późniejsze commity zmieniają tylko dokumentację i skrypt jednego testu.

**39 testów przeszło od razu, jeden nie:** `scenario_cameras.py`, 21/22. Test szukał stoku promieniem, który trafiał w liść drzewa bez kolizji. Wcześniej przechodził, bo program popełniał ten sam błąd i stawiał obiekt w koronie drzewa. Po naprawie programu obiekt stanął na gruncie, a test nadal oczekiwał liścia. Test poprawiono i rozszerzono (obiekt pod drzewem ma stać na gruncie wskazanym przez silnik): 24/24, a na programie sprzed naprawy nie przechodzi. Powtórzono tylko ten test.

Poprzednia pełna regresja (38 testów na `0265081`, 2026-12-22/23) przeszła w całości, ale nie wykryła dwóch błędów naprawionych w `63d5eb2`. Zielony wynik nie dowodzi więc braku błędów.

| Test | Wynik |
|---|---|
| `scenario_geometry.py`: OLDWORLD, dom, edycje, materiały, occluder | 98/98 **[gra]** |
| `scenario_geometry.py --only newworld,addonworld` | 34/34 **[gra]** |
| `acceptance-real-worlds.py` (OLDWORLD, NEWWORLD, ADDONWORLD) | 3/3 **[pakiet]** |
| `scenario_region_light.py` | 10/10 **[gra]** |
| `diag_region_memory.py` (30 powtórzeń w jednym procesie) | 163/163 **[gra]** |
| `diag_region_polygons.py`, siatka płytek, z kontrolą negatywną | 292/292 **[gra]** |
| `diag_region_polygons.py`, dom, z kontrolą negatywną | 220/220 **[gra]** |
| `diag_region_boundary.py` (pomiar granicy na OLDWORLD, zob. sekcja 4) | 10/10 **[gra]** |
| `scenario_g07_engine.py` (nieznane klasy), z `--structure` | 14/14, 17/17 **[gra]** |
| `scenario_agent.py` (praca agenta na NEWWORLD, undo/redo, zapis) | 68/68 **[gra]** |
| `scenario_api_engine.py` | 52/52 **[gra]** |
| `scenario_cameras.py`: kamery dialogowe, klatki, obiekt wskazany pikselem, wyrównanie do stoku, obiekt pod drzewem | 24/24 **[gra]** (po poprawieniu testu) |
| `scenario_engine_fields.py`: każde pole każdej klasy w pamięci gry | 8/8 **[gra]** |
| `scenario_api_world_edits.py`: skutki poleceń edycji, undo, redo, zapis i otwarcie | 89/89 **[gra]** |
| `scenario_stability.py` (awarie gry i serwera, `Gothic.ini`) | 26/26 **[gra]** |
| `scenario_modder.py` | 13/13 **[gra]** |
| `scenario_convert_object.py`, `scenario_material_group.py` | 15/15, 6/6 **[gra]** |
| `scenario_compile_progress.py`, `scenario_g20_external_3ds.py` | 18/18, 17/17 **[gra]** |
| `scenario_uncompiled_indoor.py`, `diag_light_sectors.py` | 25/25, 19/19 **[gra]** |
| `scenario_npc_zen.py`, `scenario_npc.py`, `scenario_pfx_dat.py` | 21/21, 13/13, 12/12 **[gra]** |
| `scenario_time_rain.py`, `scenario_rain_hold.py`, `scenario_render_view.py`, `scenario_view_range.py`, `scenario_pfx_preview.py` | 15/15, 14/14, 13/13, 9/9, 22/22 **[gra]** |
| Siedem pakietów API: queries, editing, assets, world, scripts, geometry, params | 113, 243, 84, 109, 78, 100, 81 **[pakiet]** |
| `ctest` (backend offline: 165 przypadków, klasy nieznane, zapis transakcyjny; program: 221 testów) | 2/2 **[test]** |
| Wszystkie testy `tests/app` (PowerShell 5.1), przebieg z 2026-12-24 | 397, 1 pominięty **[test]** |
| Bezpieczeństwo instalatora, PowerShell 7 | 49 testów, 1 pominięty (symlinki wymagają uprawnień); w CI 49/49 w wersjach 5.1 i 7 **[test]** |
| CI: Linux GCC, Linux ASan/UBSan, Windows MSVC, pakiet Windows | zielone dla commitów `63d5eb2` i `115efda` |

Pokrycie: 214 poleceń API, 151 wywołanych w scenariuszach w grze, 63 tylko w pakietach bez gry (`scripts/app/command_coverage.py`): odczyty, eksporty, zasoby, skrypty oraz trzy polecenia siatki z punktu 14 sekcji 4. To liczenie po nazwie polecenia; opcjonalne parametry sprawdza `suite_params.py`.

### Gdzie sprawdzane są wymagane obszary

| Obszar | W grze | Bez gry |
|---|---|---|
| Undo/Redo | `scenario_api_world_edits.py` (23 kroki: cofnięcie do stanu wyjściowego i ponowienie, porównane w silniku), `scenario_api_engine.py` (przesunięcie, model, duplikat, usunięcie zbiorcze, obrót grupy, waypoint: stan silnika po cofnięciu), `scenario_convert_object.py`, `scenario_geometry.py` (dom, usunięta bryła), `scenario_agent.py` | `ctest` (m.in. losowe ciągi edycji cofane do stanu wyjściowego), pakiety `editing`, `world`, `geometry` |
| WayNet | `scenario_api_world_edits.py` (import, łączenie, usuwanie, scalanie, zmiana nazw, naprawa, propozycje punktów na gruncie silnika), `scenario_api_engine.py` (nowy punkt ma w silniku sąsiada, cofnięcie go usuwa), `scenario_npc.py`; w `scenario_geometry.py` liczba waypointów trzech oryginalnych światów po kompilacji i zapisie | `ctest`, pakiety `queries`, `editing`, `params` |
| Portale i sektory | `scenario_geometry.py` (dom, świat nieskompilowany z `P:`, `PN:`, `PI:`, sektory trzech oryginalnych światów), `scenario_uncompiled_indoor.py` | `ctest`, pakiet `geometry` |
| Kolizje | `scenario_geometry.py`: postać zatrzymuje się na ścianie i na nowej bryle, przechodzi po usunięciu bryły i przez materiał bez kolizji | `ctest`, pakiet `params` |
| Nieznane klasy | `scenario_g07_engine.py`, także `--structure` | `ctest` |
| Zapis transakcyjny | każdy scenariusz z zapisem i ponownym otwarciem, `scenario_stability.py` (awarie) | `ctest`, `acceptance-real-worlds.py` |
| Pamięć | `diag_region_memory.py` (30 kompilacji w jednym procesie) | CI: ASan/UBSan |

### Nieudane przebiegi z 2026-12-22

Wszystkie są w katalogach wyników razem z zaliczonymi powtórkami.

| Godzina | Test | Wynik | Przyczyna | Co zrobiono |
|---|---|---|---|---|
| 00:11 | `scenario_npc_zen.py` | 13/17 | błąd programu: `oCNpc` zapisany w postaci, której silnik nie czyta | łatka ZenKit 0017 (`9d75373`), 21/21 |
| 06:22 | `suite_world.py` | 108/109, `engine_file_original_pose_is_relative_to_the_camera` | wykryte w trakcie pisania obsługi kamer dialogowych | poprawione przed commitem `4958239`, 109/109 |
| 08:15 | `diag_region_polygons.py`, dom | 218/219 | błąd testu: kontrola negatywna wybrała region, w którym silnik niczego nie zmienia | poprawiony wybór regionu, 220/220 |
| 20:15 | `suite_params.py` | 69/77 | błędy programu (`half_extents`, `suggest_waypoints levels`) i błędy nowego testu | poprawione (`0265081`), 81/81 |
| 20:45 | `suite_params.py` | 77/80 | błędy nowego testu (limit listy, limit połączeń, osie 3DS) | poprawione, 81/81 |
| 20:51, 20:58 | `scenario_cameras.py` | 19/21, 21/22 | błędy rozszerzonego testu (widok trzymała kamera przerywnika, pusta bryła obiektu) | poprawione, 22/22 |

### Nieudane przebiegi z 2026-12-23 i 24

| Test | Wynik | Przyczyna | Co zrobiono |
|---|---|---|---|
| `scenario_engine_fields.py`, pierwsze przebiegi | najpierw 307 z 377 pól | błąd programu: `anim_mode`, `bias`, `ambient` o jeden bit za nisko; reszta to błędy nowego testu i zachowania silnika | łatka ZenKit 0018, wyjątki sprawdzane i opisane, 8/8 |
| `scenario_api_world_edits.py`, pierwsze przebiegi | 2/3 do 88/89 | błąd programu: podłoże na liściach drzew; reszta to błędy nowego testu (wysokość waypointów, animowany kolor światła, punkt na pniu z kolizją) | naprawione, 89/89 |
| `suite_world.py` | 108/109 | test oczekiwał waypointu na podłożu, a nie podłoże + 50 | oczekiwanie poprawione, 109/109 |
| `scenario_cameras.py` | 21/22, 23/24 | błędy testu opisane na początku tej sekcji; drugi to zbyt duży próg wysokości drzewa | 24/24 |

### Przywracanie `Gothic.ini`

Program robi kopię `Gothic.ini` kopii testowej przed startem gry i przywraca ją po zakończeniu. Sprawdzenie `gothic_ini_restored` nie przeszło w kilku przebiegach:

| Przebieg | Przyczyna | Naprawa |
|---|---|---|
| 2026-12-18, scenariusz G-07 | program: zatrzymywany był tylko główny proces gry, a potomne mogły przepisać plik po przywróceniu | `stop()` kończy wszystkie procesy gry, potem przywraca plik i porównuje go z kopią (`b83bd3e`) |
| 2026-12-19, zabity serwer | program: plik zostawał zmieniony do następnego startu silnika | przywracanie już przy starcie serwera (`7c71338`) |
| 2026-12-21, `20261221-100502-worldregion`, 58/59 | test: poprzedni przebieg zabito poleceniem `taskkill` i została po nim kopia zapasowa. Test policzył sumę bazową ze zmienionego pliku, zanim program go poprawnie przywrócił, więc sumy musiały się różnić | `ini_baseline()` najpierw przywraca pozostałość tym samym krokiem co program i wypisuje ostrzeżenie. Powtórka od czystego stanu 65/65 (`20261221-124500-worldregion`) |

Tego, że plik przywraca sam program, a nie skrypt testu, dowodzi `scenario_stability.py`: w cyklu 2 serwer jest zabijany w trakcie pracy, a przy starcie następnego plik ma sumę sprzed przebiegu. W tej regresji przeszło wszystkie 5 cykli, a w teście z 2026-12-19 wszystkie 20.

Jednej niezgodności, z pierwszego przebiegu scenariusza NPC, nie udało się odtworzyć ani wyjaśnić. Później się nie powtórzyła.

## 4. Otwarte ograniczenia

1. **G-10, granice regionu.** Na granicy może powstać **widoczna krawędź**: w pudle jest światło przeliczone, poza nim oryginalne. W pomiarze na OLDWORLD (dwa celowo niekorzystne pudła) kontrast wzrósł w jednym z 0 do 65 poziomów z 255, w drugim z 56 do 121. Poza pudłem zmieniły się tylko rogi dzielące cechę z wnętrzem (31 i 24 z 469 894). Kompilacja regionu nie jest szybsza od pełnej. To nie jest pełne spełnienie pierwotnego kryterium. Region nadaje się do prób, świat do wydania trzeba przeliczyć w całości. Szczegóły: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
2. **F05.** Reguła ocenia liść BSP w pozycji światła, silnik pierwszy liść obiektu. Na domu testowym silnik zgłosił dwa światła więcej niż reguła.
3. **`script_patch_dat`** zmienia tylko pola przypisane w konstruktorze instancji stałą, której nie używa nic innego. W pozostałych przypadkach odmawia. Nowe efekty wymagają kompilatora Daedalus.
4. **`oCNpc`:** w świecie zapisuje się tylko instancja. Zachowania NPC w dłuższej rozgrywce nie sprawdzano.
5. **Podgląd nie ma przełącznika mgły**, który miał Spacer II. Nie wpływa to na zapisany świat.
6. **Klasy nieznane ZenKit:** obiekty są zachowywane bajt w bajt przy zapisie BIN_SAFE, ale nie da się ich edytować. W ASCII i BINARY, bez pliku źródłowego albo po usunięciu obiektu nadrzędnego zapis jest odrzucany.
7. **Zapis nie jest zgodny z oryginałem bajt w bajt.** Zgodność jest strukturalna i sprawdzana przy każdym zapisie.
8. **Union** nie jest w pakiecie (licencja); instalator bierze go z plików użytkownika. Biblioteki Visual C++ 2015-2022 (x64 i x86) też trzeba mieć w systemie; instalator sprawdza ich obecność, ale ostrzeżenia nie wypróbowano na komputerze bez nich.
9. **Testy w grze nie działają w CI.** CI obejmuje backend offline i testy statyczne na Linuksie (także ASan/UBSan) i Windows.
10. **`-Recreate` odmawia po użyciu podglądu**, bo gra dopisuje pliki w kopii. Podaj wtedy nowy katalog `-Target`.
11. **Wygląd efektów PFX i światła** powinien ocenić człowiek; testy sprawdzają dane i zmianę obrazu, nie estetykę.
12. **Zapis dużego świata po oświetleniu bywa bardzo wolny.** W regresji z 2026-12-23 zapis NEWWORLD trwał 79 minut zamiast kilku, a 2026-12-24 cała kompilacja z zapisem 54 minuty; oba pliki poprawne. Czas pochłania wyszukiwanie w silniku. Szczegóły i zalecany `timeout`: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
13. **Pola, które silnik pomija albo wczytuje częściowo:** `preset_name`, `zCCSCamera.ease_last`, `zCVobLight.range_animation_scale` (tylko pierwsza wartość).
14. **Edycje skompilowanej siatki:** zapis zmienionej siatki w `ascii` i `binary` jest odmawiany; materiałów portali, sektorów i `GHOSTOCCLUDER` nie zmienia się tymi poleceniami, tylko w warsztacie i przez `compile_geometry`. Program tworzy modele `.MSH`, nie `.MRM`, więc nie nadają się wprost na zwykłe obiekty świata.
15. Pozostałe ograniczenia: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## 5. Pakiet

`python scripts/package-portable-app.py --out build/dist-rc --zip` buduje `zenbridge-portable.zip` (12 797 953 B, 116 plików razem z `SHA256SUMS.txt`). Pakiet jest tylko lokalny, nieopublikowany. Zbudowany z commita `115efda`. SHA-256 (także w `zenbridge-portable.zip.sha256`):

`5bc388b1f659e3ae4974f1bc5b668fd58e698101a24ab739da085bfdf3515203`

Ponowna budowa da inną sumę ZIP (daty plików); zawartość porównuje się przez `SHA256SUMS.txt`.

- `check-portable-isolated.py`: 22/22. Ścieżka ze spacją i „ąę”, sumy, brak plików gry i danych prywatnych, stdio, HTTP z tokenem i bez, GUI.
- `check-portable-install.py`: 20/20 **[gra]**. Prawdziwa instalacja z oryginalnej gry (tylko odczyt, sprawdzone sumami), uruchomienie Gothica z kopii instalatora, dodanie obiektu, zrzut, zapis i ponowne otwarcie. `-Recreate` na kopii z tego testu: nietknięta odtworzona (PowerShell 7), po użyciu podglądu odmowa w 5.1 i 7 bez zmiany żadnego pliku.
- **Znalezione przez ten test:** Union odmawia startu gry ze ścieżki z polskimi znakami albo tyldą. Instalator odrzuca teraz takie miejsce przed kopiowaniem i podpowiada `-Target`, a program zwraca `game_path_unsupported`. Pakiet ZenBridge może leżeć w ścieżce z polskimi znakami, kopia gry nie.

## 6. Instrukcja dla niezależnego audytora

1. **Kod i budowa.** `scripts/fetch-zenkit.sh` pobiera ZenKit w ustalonej rewizji, nakłada 18 łatek i sprawdza sumę drzewa. Potem `cmake -S . -B build` i `ctest` (szczegóły: [ENVIRONMENT.md](ENVIRONMENT.md)).
2. **Od czego zacząć przegląd.** Zapis: `src/offline/world_session.cc` (weryfikacja i odcisk świata). Program: `src/app/zenbridge/core.py`, `geometry_ops.py`, `datpatch.py`. Wtyczka: `src/native/plugin/zenbridge_plugin.cc`. Łatki formatu: `patches/zenkit/`.
3. **Testy bez gry.** `build\tools-python\python.exe -I scripts\app\suite_<nazwa>.py` dla `queries`, `editing`, `assets`, `world`, `scripts`, `geometry`, `params`. Zasady i wyrocznie: [API_TESTS.md](API_TESTS.md).
4. **Testy w grze.** Wymagają kopii testowej (`scripts/native/New-NativeTestGame.ps1`). Uruchamiaj po jednym scenariuszu naraz. Każdy zapisuje `result.json` i przywraca wtyczkę oraz `Gothic.ini`.
5. **Szukanie fałszywych zaliczeń.** Najwięcej historii mają diagnostyki G-10: `region_compare.py`, `diag_region_polygons.py` i ich testy `tests/app/test_region_*.py`. Każdy scenariusz powinien mieć kontrolę, która zawodzi po cofnięciu zmiany.
6. **Pakiet.** `scripts/check-portable-isolated.py <zip>` rozpakowuje go do ścieżki z polskimi znakami i sprawdza sumy, brak plików gry, stdio, HTTP i GUI.
7. **Instalator.** Przejrzyj `scripts/portable/ZenBridge-PathGuard.ps1` i `Install-ZenBridge.ps1`, uruchom `build\tools-python\python.exe -I tests\app\test_installer_safety.py` (tylko sztuczne katalogi) i spróbuj znaleźć drogę do skasowania pliku spoza kopii. Zasady: [INSTALLER_SAFETY.md](INSTALLER_SAFETY.md).
8. **Test na GO3** wykonuj wyłącznie na kopii. ZenBridge zapisuje do nowego pliku, ale kopia chroni przed błędem obsługi.
