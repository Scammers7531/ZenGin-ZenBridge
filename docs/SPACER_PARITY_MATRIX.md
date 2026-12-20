# Macierz zgodności funkcjonalnej ze Spacerem II

[English version](SPACER_PARITY_MATRIX.en.md)

Stan: 2026-12-19, gałąź robocza po etapach geometrii, kompilacji, deszczu i zapisu transakcyjnego. Audyt 2026-12-19: wszystkie ścieżki z macierzy istnieją w repozytorium; statusy PL i EN zgodne wiersz po wierszu. Kryterium wydania 1.0: równoważność funkcjonalna ze Spacerem II dla Gothic II Noc Kruka, z dostępem programowym dla agentów AI ([decyzja](DECISIONS.md)). Klasycznego GUI nie odtwarzamy.

Lista obszarów powstała z eksportów `Extern_*` pluginu SpacerNET_Union (`5b83682d`). **Hipoteza:** Spacer.NET pokrywa funkcje Spacera II; lista nie była jeszcze porównana z dokumentacją oryginalnego Spacera.

## Statusy

- ✅ dostępne w API, główny przebieg potwierdzony w oryginalnym Gothic II
- 🟢 dostępne w API, testowane automatycznie albo na kopiach prawdziwych światów; bez systematycznego testu tego obszaru w grze
- 🟡 dostępne częściowo
- ⬜ niedostępne w tej becie

Status dotyczy całego obszaru w porównaniu ze Spacerem. ✅ nie oznacza, że sprawdzono każdą klasę obiektu ani każdy świat.

| # | Obszar | Status | Stan |
|---|---|---|---|
| 1 | Otwieranie, zapis, scalanie świata | 🟡 | `open_world`, `save_world` z weryfikacją; cykl edycja–zapis–ponowne otwarcie w grze na trzech światach. Kopiowanie obiektów z innego świata: `copy_from_world`. Brak scalania siatek poziomu |
| 2 | Kompilacja świata (BSP, portale) i światła | ✅ | `compile_geometry` i `compile_lighting` na oryginalnym silniku. W grze: modyfikacja OLDWORLD (38/38 sektorów), NEWWORLD (154/154) i ADDONWORLD (74/74), dom z portalami od zera, świat nieskompilowany (`scripts/app/scenario_geometry.py`) |
| 3 | Tworzenie i usuwanie VObów, klasy | 🟡 | Dodawanie i usuwanie wielu klas offline. Brak klas z modów nieznanych ZenKit; `oCNpc` tylko w postaci minimalnej |
| 4 | Edycja właściwości | 🟡 | `list_properties`, `set_property` dla obsługiwanych klas. Nie każde pole każdej klasy; nie każde sprawdzone w grze |
| 5 | Zaznaczanie | 🟡 | Zbiory zaznaczeń (`select`) i wskazanie obiektu z obrazu (`pick`, `observe`). Filtry węższe niż w Spacerze |
| 6 | Przesuwanie, obrót, undo/redo | ✅ | W grze: przesunięcie i obrót z synchronizacją na żywo, undo/redo, zapis i ponowne otwarcie |
| 7 | Hierarchia | 🟢 | `reparent_object` i operacje na poddrzewach. W grze sprawdzony pojedynczy reparent, bez systematycznego testu głębokich poddrzew |
| 8 | Wyszukiwanie VObów i nazwy | 🟢 | Wyszukiwanie po nazwie, typie, modelu, w promieniu i w prostopadłościanie; referencje, zmiana nazw. Gra niepotrzebna |
| 9 | BBox | 🟢 | Odczyt i edycja przez właściwości, `measure_object` |
| 10 | WayNet i freepointy | ✅ | Punkty, połączenia, analiza, ścieżki; zapis i odczyt w grze. Silnik koryguje wysokość punktu do podłoża |
| 11 | Materiały i wybór poligonów | 🟡 | Odczyt i edycja materiałów, wyszukiwanie poligonów, materiał pod pikselem z `pick`. Zmiana materiałów ścian poziomu przez `geometry_set_material` i kompilację; `P:`, `PN:`, `PI:`, `GHOSTOCCLUDER` zachowane. Brak edytora wszystkich właściwości materiału poziomu Grupy materiałów (G-15) potwierdzone w grze: zapis i ponowne wczytanie (2026-12-19). |
| 12 | Kontrola wizualizacji, VDF | 🟢 | `check_world_assets`, `asset_mount_game`, `asset_list`, `asset_info` |
| 13 | Światła i presety świateł | 🟡 | Właściwości świateł, własne presety ZenBridge. Pliki presetów Spacera nieobsługiwane; bez przeliczania oświetlenia statycznego |
| 14 | Efekty cząsteczkowe | 🟡 | VOby z efektem, odczyt definicji z DAT, stan emisji w grze. Brak edytora definicji PFX GUI: zakładka „Efekty" (podgląd, stan, pola emitera, zatrzymanie) sprawdzona w przeglądarce (2026-12-19); liczby cząsteczek w GUI bez potwierdzenia wizualnego. |
| 15 | Movery | 🟡 | Klatki kluczowe, podążanie klatek za transformacjami, stan i ruch w grze. Nie wszystkie operacje edytora kluczy |
| 16 | Kamery i ścieżki kamer | 🟡 | Pełne sterowanie kamerą podglądu; dane `zCCSCamera` i uruchomienie przerywnika. Brak pełnego edytora splajnów |
| 17 | Podgląd 3D, tryby renderowania, zrzuty | 🟡 | Podgląd w oryginalnym silniku, zrzuty, percepcja, podgląd modelu. Tryby renderowania Spacera (siatka itp.) nie są udostępnione |
| 18 | Triggery | 🟡 | Referencje, wyzwalanie w grze (`engine_trigger_fire`). Brak pełnego zestawu narzędzi kolizji triggerów |
| 19 | Spawn i NPC | 🟡 | Postawienie NPC w działającej grze (`engine_npc_spawn`), skrypty Daedalus do odczytu. List spawnu Spacera brak |
| 20 | UV i poligony siatki | 🟡 | `geometry_set_uv`, `geometry_move_vertices` i kompilacja; analiza UV offline. Brak narzędzi dopasowywania UV na poziomie Spacera |
| 21 | Dźwięk, muzyka, czas, deszcz, trawa | 🟡 | Strefy i źródła dźwięku w danych, stan dźwięku w grze. Sterowania deszczem i trawą brak Deszcz pośredni nie działa: zapis wagi wraca do 0 w kolejnej klatce (2026-12-19); potrzebny hak na aktualizację nieba. |
| 22 | Ustawienia i makra | 🟡 | Rolę makr pełni skrypt agenta oraz operacje złożone jako jedna rewizja. Brak odpowiednika wszystkich opcji Spacera |
| 23 | Porównanie światów, raporty | 🟢 | `compare_with`, zestawy zmian, walidacja. Gra niepotrzebna |
| 24 | Prefaby | ✅ | Eksport i import poddrzew; import prefabu światła potwierdzony w grze po zapisie i ponownym otwarciu |
| 25 | Mody i zasoby | 🟡 | Odczyt archiwów VDF/MOD. Nie ma zarządzania modami ani zapisu światów z klasami modów |

## Podsumowanie

| Status | Liczba obszarów | Obszary |
|---|---|---|
| ✅ | 4 | 2, 6, 10, 24 |
| 🟢 | 5 | 7, 8, 9, 12, 23 |
| 🟡 | 16 | 1, 3, 4, 5, 11, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 25 |
| ⬜ | 0 | — |

Do wersji 1.0 brakuje przede wszystkim zachowania nieznanych klas i pól (3, 25) oraz domknięcia obszarów częściowych.

## Sprostowanie i stan po audycie funkcji (2026-12-17)

**Sprostowanie.** Wiersz „⬜ 0” powyżej dotyczy 25 szerokich obszarów, a nie funkcji. Na poziomie pojedynczych funkcji Spacera jest luka: [audyt](SPACER_PARITY_AUDIT.md) (143 pozycje, tylko po polsku) wykazał ✅ 43, 🟢 41, 🟡 29, ⬜ 18, ➖ 12 (niedotyczące agenta). Macierz nie wspominała też o tym, że świat z klasą nieznaną ZenKit traci jej obiekty razem z poddrzewem przy zapisie.

**Zamknięte po audycie** ([test] = test automatyczny, [gra] = w Gothic II):

| Luka | Stan |
|---|---|
| G-01 domyślne wartości nowych obiektów | [test] i [gra]: światła z samymi wartościami domyślnymi oświetlają pokoje (scenariusz „dom”, 32/32); nowy trigger i mover przeżywają zapis, a mover rusza po wyzwoleniu (`scenario_modder`) |
| G-02 wczytanie klas w silniku | [gra]: 43 z 44 klas tworzonych przez `add_object` wczytuje silnik i widzi je po nazwie (`scenario_modder --only classes`); `oCNpc` poza zakresem (minimalny NPC w ZEN kończy działanie silnika, ROADMAP B6) |
| G-04 reguły raportu błędów Spacera | `check_spacer_rules`, ok. 40 reguł [test]; bez reguł materiałów i sektorów |
| G-05 nowy świat od zera | `new_world` [test] |
| G-06 zapis z nieznanymi klasami | BIN_SAFE: obiekty nieznanych klas zachowane bajt w bajt (patrz G-07) [test]; `allow_class_loss` wymagany tylko przy zmianie struktury, w ASCII/BINARY i bez pliku źródłowego [test] |
| G-07 klasy nieznane ZenKit (zapis) | `preserve_unknown_objects` (BIN_SAFE): obiekty nieznanych klas z potomkami, referencje i liczniki `childsN` [test]; przy dodaniu i usunięciu znanych VOb-ów jednostki zostają na miejscu (dopasowanie po identyfikatorze sesji, `spliced`) [test]: 3 przypadki `G-07*`, prawdziwy NEWWORLD z dodaniem i usunięciem znanego obiektu (0 różnic). Usunięcie rodzica jednostki jest odrzucane bez zgody na stratę. W grze: nazwane obiekty oraz zmiana struktury (dodanie i usunięcie znanego obiektu) sprawdzone w silniku: `scenario_g07_engine.py --structure` 17/17 (po naprawie liczników, zob. CHANGELOG). Rozliczenie liczby obiektów NEWWORLD: backend 23 288, silnik 23 415, różnica 127 w całości wyjaśniona (`scripts/app/reconcile_counts.py`: +136 efekty `oCVisualFX` tworzone przez silnik, −16 `zCVobLevelCompo` poza drzewem VOb-ów, 0 netto PFX przez inną pisownię `zCPFXControler`, +3 światła, +3 VOby, +1 NPC dodane przy wczytaniu). Dwa wczytania tego samego źródła dają tę samą liczbę; różnią się tylko pozycje animowanych obiektów (wędrujące movery, kamera). Wcześniejsza rozbieżność 15 889–15 892 nie została powtórzona. |
| G-08 wyszukiwanie po polach | `find_objects(category, types, where)` [test] |
| G-12 klatki kluczowe movera | `mover_key` [test]; działanie w grze potwierdził tester dla movera skopiowanego z oryginału [gra] |
| G-13 formaty zapisu | `save_world(format)`; brak zapisu bez siatki |
| G-09 kontrola zasobów (część) | `check_world_textures` (tekstury materiałów) [test] i dźwięki/przedmioty w `check_spacer_rules` po `script_load_dir` [test]; brak `world_asset_manifest` |
| G-16 presety świateł silnika | `light_presets_import_engine`/`light_presets_export_engine` [test]; oryginalny plik (11 presetów) odczytany |
| G-17 wygoda | `add_object(at)`, automatyczne nazwy waypointów i łączenie [test]; `bulk_reparent`, `bulk_rename` (wzorzec `{n:0W}`, atomowo) [test]; konwersja klasy (`convert_object`) [test + silnik]: identyfikator, pozycja i poddrzewo zostają, pola, których nowa klasa nie ma, wymagają zgody (`conversion_would_lose_fields`), cofnięcie w sesji edycji; wystawiona w API programu; w silniku `scripts/app/scenario_convert_object.py` 15/15 |
| G-19 zawartość skrzyni | `container_set_items` [test] |
| G-03 pola klas (część) | `behavior`, `mode`, `volume_type`, `targets` [test] |
| G-03 pola podstawowe VOb | `far_clip_scale`, `bias`, `ambient`, `anim_strength`, `sprite_camera_facing_mode`, `anim_mode`, `dynamic_shadows`: zapis, walidacja zakresów i zapis z weryfikacją [test]; `sound_material` nie występuje w ZenKit; pola dekalu (`visual_decal`) nadal otwarte |
| G-03 pola dekalu | `decal_dimension`, `decal_offset`, `decal_two_sided`, `decal_ignore_daylight`, `decal_alpha_weight`, `decal_alpha_func`, `decal_tex_ani_fps` (tylko dla zCDecal) [test: zapis z weryfikacją] |
| G-18 podgląd PFX (część) | `engine_pfx_preview`, `engine_pfx_preview_stop`, `engine_pfx_preview_state`, `engine_pfx_emitter`: efekt presetu z PARTICLEFX.DAT w świecie; 23 pola emitera nadpisywane tylko w podglądzie i przywracane przy zatrzymaniu [gra: `scripts/app/scenario_pfx_preview.py`, 21/21]; zero cząsteczek przy ppsValue 0, przegląd 40 → 0 i 500 → 9 po 12 s [gra]; wizualne potwierdzenie na zrzucie zrobione (2583 czerwone piksele z efektem, 0 bez; `scripts/app/scenario_pfx_preview.py` 22/22, `build/app-pfx-preview-scenario/20261219-061521`; zrzut widoczny w grze); ponowne potwierdzenie 2026-12-20 (`build/app-pfx-preview-scenario/20261220-010535`, 22/22): 6312 pikseli zmienionych względem kadru bazowego, a zrzut obejrzany: świecące cząsteczki w kolorze z nadpisania testowego (`visTexColorRGBAStart` czerwony), kadr bazowy bez nich. Miernik czerwieni zastąpiono zmianą pikseli, bo SNOW nie jest czerwony (przebieg 20261220-122510 zawiódł na mierniku, nie na efekcie). Ciemność sceny nie zależy od pory dnia (diagnostyka `scripts/app/diag_sky_refresh.py`, 2026-12-20, plener w miejscu scenariusza PFX: 12:00 → 3,73/5,12/9,84, północ → 3,76/5,15/9,91; `sky_refresh` nie zmienia wyniku). Kadry wnętrz oświetlone pochodniami też nie zależą od zegara. Świat NEWWORLD w kopii testowej ma zapieczone lightmapy na 10 034 z 461 283 wielokątów i zapisane cechy wierzchołków (711 615) (`geometry_summary`, bez silnika); hipoteza, że plenerowe oświetlenie jest zapisane w pliku i nie zmienia się z zegarem, zgodna z pomiarem, nie potwierdzona w kodzie silnika (otwarte, osobno od efektu), GUI: zakładka „Efekty" (podgląd, stan, pola emitera z nadpisaniami, zatrzymanie z przywróceniem presetu) sprawdzona w przeglądarce na OLDWORLD (SNOW, ppsValue 40 zastosowane); liczby cząsteczek w GUI nie potwierdzono wizualnie; zapis do PARTICLEFX.DAT poza zakresem (kompilator Daedalus) |
| G-08 wyszukiwanie przestrzenne (rozszerzenie) | `find_in_box(intersect)` i `find_overlaps(area_min/area_max)` [test]: dopasowanie po bboxie i filtr obszaru |
| G-03 pola klas (oCItem) | `amount` i `flags` przyjmują tylko 0, bo ZEN ich nie zapisuje; wcześniej zapis świata był odrzucany [test] |
| Zapytania po edycji (bez numeru G) | `raycast` i `evaluate_placement` po podmianie siatki i po edycji obiektów [test] (N13, N16) |
| G-15 grupa materiału | `geometry_set_material` z `properties.group` (nazwa albo 0..6) → kompilacja w silniku (`mesh_compile`, `zCMaterial::matGroup`) → zapis → ponowne wczytanie: grupa WOOD = 3, materiał bez zmiany = 0 [gra: `scripts/app/scenario_material_group.py`, 6/6] |
| G-14 czas doby | `engine_set_time(hour, minute)`: godzina ustawiona i odczytana w silniku [gra] (7:30 i 23:05; `scripts/app/scenario_time_rain.py`) |
| G-14 deszcz (część) | `engine_set_rain(weight, smooth_seconds)`: włączenie i płynne wygaszenie [gra] (zanik po włączeniu potwierdzony; `smooth_seconds` w sekundach rzeczywistych, patrz niżej). Pośrednia intensywność: `engine_rain_hold(weight)` / `engine_rain_hold_off` (wtyczka utrzymuje wagę efektu przy każdym RenderBlit) [gra: `scripts/app/scenario_rain_hold.py`, 14/14, 2026-12-19]: wartości 0, 0,3, 0,7, 1 odczytywane w każdej klatce; niebo szarzeje monotonicznie (błękit minus czerwień w paśmie nieba 27,3 → 19,7 → 8,7 → −2,0). Emisja cząsteczek deszczu jest nieliniowa (przy 0,3 prawie brak kropli). Natychmiastowe wyłączenie (`engine_set_rain` z wagą 0 i 0 s) zamknięte 2026-12-19: wtyczka przesuwa okno zaniku w przeszłość i zeruje wagę oraz `raining` (`scripts/app/scenario_time_rain.py`, 14/14, odczyt 0 i `raining` 0). Jednostka `smooth_seconds` zamknięta 2026-12-20: silnik przyjmuje czas jako ułamek doby gry (wartości większe obcina do 1), więc wtyczka przelicza sekundy rzeczywiste przez dobę gry ok. 6000 s. Pomiar (`scripts/app/scenario_rain_units.py`): tempo masterTime 1/6000 na sekundę; zaniki 5 s i 20 s trwały 5,09 s i 20,08 s; `scripts/app/scenario_time_rain.py`, 15/15. Kształt zaniku nie jest liniowy: silnik trzyma wagę 1 do ok. 70 % okna, potem spada do 0 (zmierzone, nie założone). Bezpośredni zapis `outdoorRainFXWeight` (`scripts/app/scenario_rain_direct.py`) nie działa: nadpisuje go silnik, dlatego potrzebny był hak |
| G-14 tryb rysowania i widoczność klas | `engine_render_mode(mode)` (`SetPolyDrawMode`) i `engine_class_visibility(classes, visible)` (`showVisual` VObów klasy) [gra: `scripts/app/scenario_render_view.py`, 13/13]; tryb wire zmienia 1,44 mln pikseli, ukrycie zCVob 152 tys.; przywracanie w granicach szumu sceny |
| G-14 zasięg widoku | zona `zCZoneVobFarPlaneDefault` / region: pole `vob_far_plane_z` (ustawiane przez `set_property`, zapis i odczyt po przeładowaniu) [gra: `scripts/app/scenario_view_range.py`, 8/8, 2026-12-19]: VOb 1700 cm od kamery znika przy zasięgu 1200 cm (zmiana kadru 0,044 → w granicach szumu), VOb bliski zostaje. Zasięg nie zmienia geometrii BSP (przetestowane na pudle i regionie: zmiana 0,0000) |
| G-20 odczyt 3DS | `geometry_import_3ds`: zapis→odczyt zachowuje pozycje, pole powierzchni i materiały [test]. Plik z Blendera 2.79 (wbudowany eksporter Autodesk 3DS, `scripts/external/blender/`): zakres, pole, materiały, UV i orientacja ścian zgodne z modelem [test]; w grze postać stoi na imporcie jak na bryle natywnej, tekstury z UV widoczne; kompilacja i zapis zweryfikowane przez silnik (`scripts/app/scenario_g20_external_3ds.py`, 17/17, 2026-12-19). Ograniczenie: Blender 2.79 zapisuje wierzchołki obiektu już w świecie i jednocześnie jego macierz; czytnik stosuje macierz zgodnie ze specyfikacją, więc obiekty z przesunięciem/obrotem trzeba przed eksportem zastosować (Apply transforms) [udokumentowane] |

**G-11 spawn NPC — zamknięte w grze:** `engine_npc_spawn` dodaje NPC na listę NPC świata (1 → 2), odrzucony waypoint nie tworzy NPC, a `engine_live_find` znajduje zespawnowanego NPC po nazwie [gra] (11/11 sprawdzeń, `scripts/app/scenario_npc.py`). `engine_find` czyta migawkę z `refresh_preview` i nie widzi NPC zespawnowanych po odświeżeniu. Pełne wczytanie podglądu (`refresh_preview full=true`) odtwarza zapisane spawny w nowym procesie gry: 1 z 1 wstawiony, a NPC znaleziony po odświeżeniu [gra] (13/13 sprawdzeń, `scripts/app/scenario_npc.py`, 2026-12-18). Lista spawnów jest czyszczona przy zmianie świata.

**G-10 światło w regionie (2026-12-18 do 2026-12-19, [gra] `scripts/app/scenario_region_light.py`):** błąd wtyczki naprawiony (polecenie regionalne było obsługiwane jak przeliczenie całego świata, bo prefiks `compile_light` łapał też `compile_light_region`). Mechanizm ustalony z kodu silnika i pomiaru: `zCWorld::GenerateLightmaps` (Addon, 0x0062F3A0) zwalnia mapę każdego wielokąta i zeruje wskaźnik. Po przeliczeniu regionu wszystkie 17 oryginalnych map poza pudłem traciło referencję, a wskaźniki zmieniły się w 43 przypadkach. Wtyczka przywraca oryginalne wskaźniki `zCLightMap` z korektą liczników referencji (AddRef na oryginale, nowa mapa oddawana). Wynik w grze (2026-12-19, 9/10, `build/app-region-light-scenario/20261219-172251`): wierzchołki, mapy i dane map poza pudłem zachowane (5/5 sprawdzeń). **Otwarte, wnętrze pudła:** po przeliczeniu regionu 11 z 15 wielokątów wewnątrz pudła nie ma mapy (silnik nie odtworzył ich w przebiegu regionalnym; 4 dostały nową mapę), więc różnica wobec pełnego przeliczenia wynosi 12,07 przy progu 4,0 (przed regionem 18,1). **Otwarte, wyciek:** nowe mapy bez wielokąta nie są zwalniane, bo liczniki referencji silnika bywają zaniżone (6 z 26 map ma licznik mniejszy niż liczba wielokątów). **Stan 2026-12-20 (przebieg `20261220-003539`, 4,53 przy progu 4,0; [gra]):** kontrola bez przeliczenia (`scripts/app/diag_region_control.py`, `20261220-083051-control`): sama zmiana koloru światła nie zmienia obrazu (0,0). Różnica wnętrza skupia się w górnym prawym rogu pokoju 1 (13–18 jednostek jasności) przy granicy x=1014 i w widoku przez drzwi (teren poza pudłem, zgodnie z wymaganiem). Granica x=1014,5 daje wnętrze 4,52 i pokój 2 0,5; granica x=1015 daje wnętrze 3,7 (zalicza), ale pokój 2 zmienia się o 5,72 (nie zalicza, zmiana obejmuje podłogę i ściany pokoju 2); pudło świateł powiększone o 1500 jednostek daje 4,53 (zasięgi świateł nie są przyczyną). Wniosek: wielokąty przecinające granicę są klasyfikowane jako wewnętrzne w całości (klasyfikacja po bbox), więc ich część poza pudłem jest przeliczana; a region dla wielokątów widocznych z pokoju 2 różni się od pełnego przeliczenia. Wymaga diagnostyki na poziomie wielokątów. **Otwarte.** Pozostaje: G-11 pełne odświeżenie podglądu nie zachowuje NPC zespawnowanych w grze, G-14 zasięg widoku i intensywność deszczu, G-15 potwierdzenie grupy materiału w grze, G-18 GUI podglądu PFX.
