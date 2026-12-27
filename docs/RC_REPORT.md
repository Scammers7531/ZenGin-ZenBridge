# Raport gotowości ZenBridge 1.0 RC

[English version](RC_REPORT.en.md)

Stan: 2026-12-27. To **kandydat**, opublikowany jako [1.0.0-rc.1](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.1) (Pre-release), a nie stabilne wydanie 1.0. Oznaczenia dowodów: **[gra]** — prawdziwy Gothic II NK na kopii testowej; **[pakiet]** — prawdziwy backend offline bez gry; **[test]** — testy jednostkowe.

## 1. Ocena

Niezależny audyt kandydata `1d578bc` (2026-12-25) wykazał 8 znalezisk. Wszystkie sprawdzono w kodzie i zamknięto: [odpowiedź na audyt](AUDIT_RESPONSE_2026-12-25.md). Test odbiorczy na kopii GO3 jeszcze się nie odbył i nie blokował publikacji kandydata. Stabilne 1.0 wymaga tego testu i decyzji właściciela. Otwarte ograniczenia są w sekcji 4.

**Nie używaj wcześniejszych paczek z `-Recreate`:** ich instalator mógł skasować oryginalną grę (błąd P1, naprawiony 2026-12-22, [INSTALLER_SAFETY.md](INSTALLER_SAFETY.md)).

## 2. Co zostało domknięte w etapie RC

Po audycie doszły: scalanie światów i siatek, mody, tory kamer, edycja kluczy moverów, 11 klas obiektów silnika, bezpieczny zapis światów z błędami, stała pamięć podglądu, światło regionalne bez szwu i zakładka „Narzędzia” ([CHANGELOG.md](../CHANGELOG.md)). Tabela opisuje stan sprzed audytu, z wynikami z ostatniej regresji.

| Pozycja | Wynik | Dowód |
|---|---|---|
| A05 zapis bez siatki (`save_world uncompiled`) | działa | `scenario_uncompiled_indoor.py` 25/25 **[gra]** |
| A13 kompilacja `mode=indoor` | działa; sektory indoor nie mają nazw | jw. |
| F05 `STATIC_LIGHT_NO_PORTAL` | zgodna z silnikiem dla 2750/2750 świateł statycznych NEWWORLD; na małych światach różnica opisana w sekcji 4 | `diag_light_sectors.py` 19/19 **[gra]** |
| I04 zakładka Spawn, `spawnlist_spacernet.txt` | działa; na `STARTUP_NEWWORLD` zbiera spawn ze skryptów gry | `suite_scripts.py` **[pakiet]**, GUI |
| I06 `oCNpc` w ZEN | działa; wcześniejsza „blokada silnika” była błędem postaci zapisu | `scenario_npc_zen.py` 21/21 **[gra]** |
| H16 zapis PFX (`script_patch_dat`) | działa bez kompilatora Daedalus, z ograniczeniami z sekcji 4 | `scenario_pfx_dat.py` 16/16 **[gra]** |
| G-14 czas, deszcz, renderowanie, zasięg | powtórzone | 15/15, 16/16, 13/13, 9/9 **[gra]** |
| G-18 podgląd PFX | powtórzone | 22/22 **[gra]** |
| P1 kompilacja po cichu cofała zmiany materiałów | naprawione. Wszystkie 12 pól materiału przechodzi kolejne kompilacje, podmiany świata, zapis, otwarcie i restart; odwołania siatek, modeli, dekali i efektów są poprawne, liczby obiektów nie rosną po kompilacjach, a nazwy w zapisie się nie zmieniają. Kontrola negatywna odtwarza pierwotny błąd i test go wykrywa | `scenario_material_state.py` 49/49 **[gra]** |
| Materiały bez tekstury | kompilacja nie dopisuje im nieistniejącej tekstury, a `texture=""` naprawdę ją usuwa | jw. |
| Wycieki wtyczki (lightmapy regionu, kamera, bohater) | naprawione | `diag_region_polygons.py`, `scenario_material_state.py` **[gra]** |
| P2 trwałość kompilacji regionalnej | potwierdzona | dom 226/226, siatka 300/300 **[gra]** |
| Skutki poleceń API w silniku | potwierdzone | `scenario_api_engine.py` 52/52 **[gra]** |
| H11, H13, B07: klatka kamery z widoku, kamery dialogowe, wyrównanie do podłoża | działa | `suite_world.py` **[pakiet]**, scenariusz kamer 27/27 **[gra]** |
| Opcjonalne parametry poleceń, których nic nie testowało | sprawdzone, znalezione błędy programu naprawione | `suite_params.py` 81/81 **[pakiet]**, scenariusz kamer **[gra]** |
| Pola obiektów w pamięci gry | 383 z 386 pól w 40 klasach zgodne, 3 wyjątki po stronie silnika (sekcja 4); po drodze naprawione `anim_mode`, `bias`, `ambient` | `scenario_engine_fields.py` 8/8 **[gra]** |
| Polecenia edycji sprawdzane wcześniej tylko bez gry | potwierdzone po zmianie, cofnięciu, ponowieniu oraz po zapisie i otwarciu; po drodze naprawione szukanie podłoża (liście bez kolizji) | `scenario_api_world_edits.py` 83/83 **[gra]** |
| Materiały i UV skompilowanej siatki (`set_material`, `set_polygon_material`, `set_polygon_uv`, `transform_uv`) | zapisują się bez dodatkowej zgody i działają w grze także po zapisie i otwarciu; reszta siatki i kolory wierzchołków bez zmian. Integralność lightmap potwierdzona niezależnym odczytem z pamięci silnika i z zapisu gry; test wykrywa jeden celowo zmieniony bit (pierwsza wersja porównywała tylko liczbę map) | `scenario_mesh_edits.py`: OLDWORLD i NEWWORLD razem 71/71 **[gra]** |
| Modele i archiwa tworzone przez program (`generate_model`, `import_obj_model`, `asset_create_archive`) | gra je czyta; `.MSH` działa w efektach cząsteczkowych, a zwykły obiekt potrzebuje `.MRM` | `scenario_generated_assets.py` 11/11 **[gra]** |
| G-07 nieznane klasy | zachowane w BIN_SAFE i w grze | `scenario_g07_engine.py` 14/14, z `--structure` 19/19 **[gra]** |
| F09 kontroler nieba | nie jest brakiem względem Spacera II | [SPACER2_MENU.md](SPACER2_MENU.md) |
| P1 instalator mógł skasować grę | naprawione, bramka w CI | 49/49 w PowerShell 5.1 i 7, [INSTALLER_SAFETY.md](INSTALLER_SAFETY.md) |
| Licencja | MIT, teksty licencji komponentów w paczce | `LICENSE`, `THIRD_PARTY_NOTICES.md` |
| Otwarcie warsztatu geometrii (NEWWORLD, 460 tys. ścian) | przyspieszone z 87 s do 46 s, z podglądem etapu i czasu. Odczyt OBJ ma szybką ścieżkę dla trójkątów, wynik jest taki sam jak wcześniej. Zostało: eksport siatki 21,5 s, odczyt 24 s | [GUI_AUDIT.md](GUI_AUDIT.md), test `test_geometry_read_obj`, commit `d0e4481` |
| Niezaliczone przywracanie `Gothic.ini` | wyjaśnione i naprawione, zob. „Przywracanie `Gothic.ini`” w sekcji 3 | `scenario_stability.py` 26/26 **[gra]** |
| GUI | audyt wszystkich zakładek, trzy znalezione błędy naprawione | [GUI_AUDIT.md](GUI_AUDIT.md) |

## 3. Regresja na kodzie kandydata

Pełna regresja, 55 pozycji po kolei, od 2026-12-26 19:15 do 2026-12-27 2:59, na commicie `4b93eab`. **Wszystkie przeszły za pierwszym razem.** Program, wtyczka (`3b876a7d…`), backend offline (`6e07b77b…`), źródła i oryginalne światy były na końcu takie same jak na początku (SHA-256). Późniejsze commity zmieniają tylko dokumentację.

To trzecia pełna regresja po audycie. Dwie poprzednie też były zielone (54 z 54), a mimo to po każdej znaleziono i naprawiono błędy, więc powtórzono całość:

- po `07ef9ab`: test światła regionalnego był zbyt łagodny i przepuszczał 10 z 347 map ze złym światłem;
- po `5ec0b5e`: nowy test kilku klientów naraz wykrył, że dziennik przypisywał cudzą zmianę odczytowi, a ponowienie liczenia światła po awarii gry zawsze zawodziło.

Zielony wynik nie dowodzi braku błędów. Po zielonej regresji `1d578bc` audyt i nowe testy wykryły m.in. zapis światów uciętych, dwa wycieki silnika i mover, który nigdy nie ruszał.

| Test | Wynik |
|---|---|
| `scenario_geometry.py`: OLDWORLD, dom, edycje, materiały, occluder | 99/99 **[gra]** |
| `scenario_geometry.py --only newworld,addonworld` | 34/34 **[gra]** |
| `scenario_material_state.py`: materiały po kompilacjach i podmianach świata, z kontrolą negatywną | 49/49 **[gra]** |
| `scenario_mesh_edits.py`: materiały i UV skompilowanej siatki, lightmapy, OLDWORLD i NEWWORLD | 71/71 **[gra]** |
| `scenario_generated_assets.py` | 11/11 **[gra]** |
| `scenario.py`: podstawowy przebieg edycji, podglądu i zapisu | 54/54 **[gra]** |
| `acceptance-real-worlds.py` (OLDWORLD, NEWWORLD, ADDONWORLD) | 3/3 **[pakiet]** |
| `scenario_region_light.py`, `diag_region_world.py` (OLDWORLD) | 10/10, 65/65 **[gra]** |
| `diag_region_memory.py` (30 powtórzeń w jednym procesie) | 163/163 **[gra]** |
| `diag_region_polygons.py`, siatka płytek, z kontrolą negatywną | 300/300 **[gra]** |
| `diag_region_polygons.py`, dom, z kontrolą negatywną | 226/226 **[gra]** |
| `diag_region_boundary.py` (pomiar granicy na OLDWORLD, zob. sekcja 4) | 10/10 **[gra]** |
| `scenario_g07_engine.py` (nieznane klasy), z `--structure` | 14/14, 19/19 **[gra]** |
| `scenario_agent.py` (praca agenta na NEWWORLD, undo/redo, zapis) | 68/68 **[gra]** |
| `scenario_api_engine.py` | 52/52 **[gra]** |
| `scenario_cameras.py`: kamery dialogowe, klatki, obiekt wskazany pikselem, wyrównanie do stoku, obiekt pod drzewem | 27/27 **[gra]** |
| `scenario_editing_tools.py`: funkcje Spacera i 11 klas silnika | 63/63 **[gra]** |
| `scenario_acceptance.py`: zadanie odbiorcze agenta | 22/22 **[gra]** |
| `scenario_region_seam.py`: granica światła regionalnego | 29/29 **[gra]** |
| `scenario_world_reloads.py`: 30 i 100 podmian dużych światów | 10/10, 4/4 **[gra]** |
| `scenario_engine_fields.py`: każde pole każdej klasy w pamięci gry | 8/8 **[gra]** |
| `scenario_api_world_edits.py`: skutki poleceń edycji, undo, redo, zapis i otwarcie | 83/83 **[gra]** (wcześniej 89: sześć sprawdzeń pilnowało zniesionej odmowy, edycje te sprawdza teraz `scenario_mesh_edits.py`) |
| `scenario_stability.py` (awarie gry i serwera, `Gothic.ini`) | 26/26 **[gra]** |
| `scenario_concurrency.py` (kilku klientów naraz, zabita gra i serwer, odzyskanie sesji) | 46/46 **[gra]** |
| `scenario_modder.py` | 14/14 **[gra]** |
| `scenario_convert_object.py`, `scenario_material_group.py` | 15/15, 6/6 **[gra]** |
| `scenario_compile_progress.py`, `scenario_g20_external_3ds.py` | 18/18, 17/17 **[gra]** |
| `scenario_uncompiled_indoor.py`, `diag_light_sectors.py` | 25/25, 19/19 **[gra]** |
| `scenario_npc_zen.py`, `scenario_npc.py`, `scenario_pfx_dat.py` | 21/21, 13/13, 16/16 **[gra]** |
| `scenario_time_rain.py`, `scenario_rain_hold.py`, `scenario_render_view.py`, `scenario_view_range.py`, `scenario_pfx_preview.py` | 15/15, 16/16, 13/13, 9/9, 22/22 **[gra]** |
| Osiem pakietów API: queries, editing, assets, world, scripts, geometry, params, refusals | 113, 243, 84, 109, 78, 100, 81, 249 **[pakiet]** |
| `ctest` (backend offline: 173 przypadki, klasy nieznane, uszkodzone światy, skutki i odmowy poleceń; program: 240 testów) | 2/2 **[test]** |
| Wszystkie testy `tests/app` (PowerShell 5.1) | 428, 1 pominięty (symlink wymaga uprawnień) **[test]** |
| Bezpieczeństwo instalatora, PowerShell 7 | 49 testów, 1 pominięty (symlinki wymagają uprawnień); w CI 49/49 w wersjach 5.1 i 7 **[test]** |
| CI: Linux GCC, Linux ASan/UBSan, Windows MSVC, pakiet Windows | zielone dla commita `4b93eab` |

Dowody dla 243 poleceń (`scripts/app/command_coverage.py --strict`): wywołanie i skutek 243 z 243, trwałość po zapisie 58 z 58, cofnięcie 52 z 52, odczyt z silnika 102 ze 102, odmowa złych danych 237 z 237. Mianownik to liczba poleceń, których dany poziom dotyczy. Zasady: [API_TESTS.md](API_TESTS.md). Audyt 143 funkcji Spacera jest zgodny z wynikami testów (`check_spacer_audit.py --results`).

### Gdzie sprawdzane są wymagane obszary

| Obszar | W grze | Bez gry |
|---|---|---|
| Undo/Redo | `scenario_api_world_edits.py` (23 kroki: cofnięcie do stanu wyjściowego i ponowienie, porównane w silniku), `scenario_api_engine.py` (przesunięcie, model, duplikat, usunięcie zbiorcze, obrót grupy, waypoint: stan silnika po cofnięciu), `scenario_convert_object.py`, `scenario_geometry.py` (dom, usunięta bryła), `scenario_agent.py` | `ctest` (m.in. losowe ciągi edycji cofane do stanu wyjściowego), pakiety `editing`, `world`, `geometry` |
| WayNet | `scenario_api_world_edits.py` (import, łączenie, usuwanie, scalanie, zmiana nazw, naprawa, propozycje punktów na gruncie silnika), `scenario_api_engine.py` (nowy punkt ma w silniku sąsiada, cofnięcie go usuwa), `scenario_npc.py`; w `scenario_geometry.py` liczba waypointów trzech oryginalnych światów po kompilacji i zapisie | `ctest`, pakiety `queries`, `editing`, `params` |
| Portale i sektory | `scenario_geometry.py` (dom, świat nieskompilowany z `P:`, `PN:`, `PI:`, sektory trzech oryginalnych światów), `scenario_uncompiled_indoor.py` | `ctest`, pakiet `geometry` |
| Kolizje | `scenario_geometry.py`: postać zatrzymuje się na ścianie i na nowej bryle, przechodzi po usunięciu bryły i przez materiał bez kolizji | `ctest`, pakiet `params` |
| Nieznane klasy | `scenario_g07_engine.py`, także `--structure` | `ctest` |
| Zapis transakcyjny | każdy scenariusz z zapisem i ponownym otwarciem, `scenario_stability.py` (awarie) | `ctest`, `acceptance-real-worlds.py` |
| Pamięć | `diag_region_memory.py` (30 kompilacji w jednym procesie), `scenario_material_state.py` (liczby obiektów wszystkich klas silnika po kompilacjach i podmianach świata) | CI: ASan/UBSan |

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
| `scenario_cameras.py` | 21/22, 23/24 | błąd testu: za stok brał liść drzewa bez kolizji; drugi to zbyt duży próg wysokości drzewa | 24/24 |
| `scenario.py` | 50/54 | błąd środowiska testów: pliki podglądu tylko do odczytu, więc każde wczytanie restartowało grę | naprawione narzędzie, 54/54; testy powtórzone od nowa |
| `scenario_geometry.py` | 97/98 | **P1, błąd programu:** kompilacja przywracała stare właściwości materiału | naprawione (`8f9ac73`), 99/99 |
| `diag_region_polygons.py`, dom i siatka | 212/220, 280/292 | błąd wtyczki: 1–3 lightmapy na kompilację zostawały w pamięci. Starszy, słabszy warunek testu to przepuszczał | naprawione (`8f9ac73`), 226/226 i 300/300 |
| `scenario_material_state.py`, pierwsze przebiegi | 1/3 do 48/49 | błędy programu: materiały bez tekstury, wycieki kamery i bohatera; reszta to błędy nowego testu | naprawione, 49/49 |
| `scenario_mesh_edits.py`, `scenario_generated_assets.py`, pierwsze przebiegi | 2/3 do 43/49, 4/10 do 7/11 | błędy nowych testów i ich założeń (kolor liczony przez silnik, `.MSH` nie nadaje się na zwykły obiekt) | poprawione, 71/71 i 11/11 |
| CI dla `8f9ac73` | czerwone | dwa nowe polecenia diagnostyczne wtyczki bez klasyfikacji w katalogu | `1d578bc`, zielone |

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

1. **G-10, światło regionalne.** Na granicy regionu nie ma już szwu, ale wynik jest roboczy: światło poza regionem pochodzi sprzed zmian, więc świat do wydania trzeba przeliczyć w całości (program tego pilnuje). Kompilacja regionu **nie jest szybsza** od pełnej. Szczegóły: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
2. **F05.** Reguła ocenia liść BSP w pozycji światła, silnik pierwszy liść obiektu. Na domu testowym silnik zgłosił dwa światła więcej niż reguła.
3. **`script_patch_dat`** zmienia tylko pola przypisane w konstruktorze instancji stałą, której nie używa nic innego. W pozostałych przypadkach odmawia. Nowe efekty wymagają kompilatora Daedalus.
4. **`oCNpc`:** w świecie zapisuje się tylko instancja. Zachowania NPC w dłuższej rozgrywce nie sprawdzano.
5. **Mgła i rośliny w podglądzie:** `engine_fog` i `engine_vegetation` zmieniają tylko podgląd, nie zapisany świat.
6. **Klasy nieznane ZenKit:** obiekty są przenoszone bajt w bajt i można zmieniać ich pola, ale tylko przy zapisie BIN_SAFE. W ASCII i BINARY zapis jest odrzucany.
7. **Zapis nie jest zgodny z oryginałem bajt w bajt.** Zgodność jest strukturalna i sprawdzana przy każdym zapisie.
8. **Union** nie jest w pakiecie (licencja); instalator bierze go z plików użytkownika. Biblioteki Visual C++ 2015-2022 (x64 i x86) też trzeba mieć w systemie; instalator sprawdza ich obecność, ale ostrzeżenia nie wypróbowano na komputerze bez nich.
9. **Testy w grze nie działają w CI.** CI obejmuje backend offline i testy statyczne na Linuksie (także ASan/UBSan) i Windows.
10. **`-Recreate` odmawia po użyciu podglądu**, bo gra dopisuje pliki w kopii. Podaj wtedy nowy katalog `-Target`.
11. **Wygląd efektów PFX i światła** powinien ocenić człowiek; testy sprawdzają dane i zmianę obrazu, nie estetykę.
12. **Zapis dużego świata po oświetleniu bywa bardzo wolny.** W regresji z 2026-12-23 zapis NEWWORLD trwał 79 minut zamiast kilku, a 2026-12-24 cała kompilacja z zapisem 54 minuty; oba pliki poprawne. Czas pochłania wyszukiwanie w silniku. Szczegóły i zalecany `timeout`: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
13. **Pola, które silnik pomija albo wczytuje częściowo:** `preset_name`, `zCCSCamera.ease_last`, `zCVobLight.range_animation_scale` (tylko pierwsza wartość).
14. **Edycje skompilowanej siatki:** zapis zmienionej siatki w `ascii` i `binary` jest odmawiany; materiałów portali, sektorów i `GHOSTOCCLUDER` nie zmienia się tymi poleceniami, tylko w warsztacie i przez `compile_geometry`. Program tworzy modele `.MSH`, nie `.MRM`, więc nie nadają się wprost na zwykłe obiekty świata.
15. **Pamięć podglądu** jest stała przy podmianie światów (100 podmian). Wycieki silnika zwalnia wtyczka; powyżej 1200 MB program sam uruchamia grę ponownie.
16. **Kolor materiału** działa tylko bez tekstury; z teksturą silnik liczy go z obrazu.
17. **Materiał o nazwie używanej też przez siatkę efektu** (np. `NW_MONASTERY_WALL_82`): zwykła gra wczytuje siatki efektów wcześniej i może użyć ich wersji. Wynika to z kodu silnika, nie sprawdzono tego w zwykłej grze.
18. Pozostałe ograniczenia: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## 5. Pakiet

`python scripts/package-portable-app.py --out build/dist-rc --zip` buduje `zenbridge-portable.zip` (13 026 985 B, 124 pliki razem z `SHA256SUMS.txt`). Zbudowany 2026-12-27 z commita `4b93eab`, tego samego, który przeszedł pełną regresję. Wcześniejszy pakiet `32539e38…` jest nieaktualny. SHA-256 (także w `zenbridge-portable.zip.sha256`):

`28f135fbeb04672d4748e94030f7b477539f2bc1f6a58771828d9006fbffd145`

Ponowna budowa da inną sumę ZIP (daty plików); zawartość porównuje się przez `SHA256SUMS.txt`.

**Paczka opublikowana** (`zenbridge-1.0.0-rc.1-windows-x64.zip`) powstała z commita oznaczonego tagiem `v1.0.0-rc.1`. Od pakietu powyżej różni się tylko numerem wersji i dokumentacją; silnik offline i wtyczka to te same pliki. Obie kontrole poniżej powtórzono na niej, a jej suma SHA-256 jest na [stronie wydania](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.1).

- `check-portable-isolated.py`: 22/22. Ścieżka ze spacją i „ąę”, sumy, brak plików gry i danych prywatnych, stdio, HTTP z tokenem i bez, GUI.
- `check-portable-install.py`: 20/20 **[gra]**. Prawdziwa instalacja z oryginalnej gry (tylko odczyt, sprawdzone sumami), uruchomienie Gothica z kopii instalatora, dodanie obiektu, zrzut, zapis i ponowne otwarcie. `-Recreate` na kopii z tego testu: nietknięta odtworzona (PowerShell 7), po użyciu podglądu odmowa w 5.1 i 7 bez zmiany żadnego pliku.
- **Znalezione przez ten test:** Union odmawia startu gry ze ścieżki z polskimi znakami albo tyldą. Instalator odrzuca teraz takie miejsce przed kopiowaniem i podpowiada `-Target`, a program zwraca `game_path_unsupported`. Pakiet ZenBridge może leżeć w ścieżce z polskimi znakami, kopia gry nie.

## 6. Instrukcja dla niezależnego audytora

1. **Kod i budowa.** `scripts/fetch-zenkit.sh` pobiera ZenKit w ustalonej rewizji, nakłada 20 łatek i sprawdza sumę drzewa. Potem `cmake -S . -B build` i `ctest` (szczegóły: [ENVIRONMENT.md](ENVIRONMENT.md)).
2. **Od czego zacząć przegląd.** Zapis: `src/offline/world_session.cc` (weryfikacja i odcisk świata). Program: `src/app/zenbridge/core.py`, `geometry_ops.py`, `datpatch.py`. Wtyczka: `src/native/plugin/zenbridge_plugin.cc`. Łatki formatu: `patches/zenkit/`.
3. **Testy bez gry.** `build\tools-python\python.exe -I scripts\app\suite_<nazwa>.py` dla `queries`, `editing`, `assets`, `world`, `scripts`, `geometry`, `params`, `refusals`. Zasady i wyrocznie: [API_TESTS.md](API_TESTS.md).
4. **Testy w grze.** Wymagają kopii testowej (`scripts/native/New-NativeTestGame.ps1`). Uruchamiaj po jednym scenariuszu naraz. Każdy zapisuje `result.json` i przywraca wtyczkę oraz `Gothic.ini`.
5. **Szukanie fałszywych zaliczeń.** Najwięcej historii mają diagnostyki G-10: `region_compare.py`, `diag_region_polygons.py` i ich testy `tests/app/test_region_*.py`. Każdy scenariusz powinien mieć kontrolę, która zawodzi po cofnięciu zmiany.
6. **Pakiet.** `scripts/check-portable-isolated.py <zip>` rozpakowuje go do ścieżki z polskimi znakami i sprawdza sumy, brak plików gry, stdio, HTTP i GUI.
7. **Instalator.** Przejrzyj `scripts/portable/ZenBridge-PathGuard.ps1` i `Install-ZenBridge.ps1`, uruchom `build\tools-python\python.exe -I tests\app\test_installer_safety.py` (tylko sztuczne katalogi) i spróbuj znaleźć drogę do skasowania pliku spoza kopii. Zasady: [INSTALLER_SAFETY.md](INSTALLER_SAFETY.md).
8. **Test na GO3** wykonuj wyłącznie na kopii. ZenBridge zapisuje do nowego pliku, ale kopia chroni przed błędem obsługi.
