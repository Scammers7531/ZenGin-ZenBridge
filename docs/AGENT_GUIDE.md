# Instrukcja dla agentów AI: tworzenie lokacji w ZenBridge

[English version](AGENT_GUIDE.en.md)

ZenBridge zastępuje Spacera II agentowi AI: edycja świata Gothic II Noc Kruka (obiekty, WayNet, światła, strefy, dźwięk, wyzwalacze, movery, geometria poziomu z kompilacją BSP, portali i oświetlenia) przez jeden interfejs poleceń JSON, z podglądem z oryginalnego silnika. Nie klikasz niczego: wszystko jest poleceniem. Ten dokument to instrukcja pracy; pełny opis programu: [APP.md](APP.md), granice: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## 1. Start

```powershell
.\zenbridge.cmd stdio
```

Czyta jedno polecenie JSON na wiersz i odpowiada jednym wierszem. Żądanie: `{"command": "open_world", "params": {"path": "worlds/NEWWORLD.ZEN"}}`. Odpowiedź: `{"ok": true, "result": {...}}` albo `{"ok": false, "error": {"code": "...", "message": "...", "details": {...}}}`. Alternatywa: `.\zenbridge.cmd serve` (HTTP na `127.0.0.1`, token w pierwszym wierszu) i ten sam JSON w `POST /api`. Gotowy klient w Pythonie: `examples/agent/zenbridge_app_client.py` (klasa `ZenBridge`, `call("polecenie", parametr=...)`). Pozostałe przykłady w `examples/agent/` dotyczą bezpośrednio silnika offline (inny protokół), nie tego interfejsu.

Przed pierwszym użyciem uruchom `Install-ZenBridge.cmd` (zob. [USER_GUIDE.md](USER_GUIDE.md)). Oryginalne światy są w `worlds/` (`NEWWORLD.ZEN` to Khorinis z dodatku Noc Kruka).

## 2. Zasady, których nie wolno łamać

- Pracujesz na **kopii**: `open_world` kopiuje plik do sesji, a wynik zapisujesz poleceniem `save_world` (nowy plik w `work/saves/`, zweryfikowany ponownym odczytem). Oryginałów w `worlds/` i instalacji gry nie zmieniasz.
- Nie uruchamiaj Gothica ani edytorów ręcznie i nie edytuj plików gry poza ZenBridge. Podgląd obsługuje `refresh_preview`.
- Każda zmiana jest rewizją; `undo`/`redo` ją cofa. Zapis nie czyści historii `undo`, więc możesz zapisywać etapami.
- Nie zgaduj: gdy polecenie zwróci błąd, przeczytaj `message` i `details`; nie powtarzaj go bez zmiany parametrów.

## 3. Odkrywanie poleceń

Liczbę poleceń podaje `command_count` w `describe` (258 w tej wersji). `describe` bez parametrów zwraca grupy, `{"group": "perception"}` polecenia grupy, `{"command": "evaluate_placement"}` schemat jednego polecenia. Zaczynaj od grup `perception`, `queries`, `editing`, `geometry`.

## 4. Pętla pracy

1. **Rozpoznaj**: `open_world`, `refresh_preview` (pierwszy podgląd ok. 45 s), `observe` (klatka PNG + obiekty w kadrze z identyfikatorami, pozycjami i prostokątami w pikselach), `frame_view` (kamera na obiekt albo obszar), `find_near`, `find_in_box`, `raycast`, `surroundings`.
2. **Zaplanuj** z danych: `navigation_analysis`, `evaluate_placement`, `placement_check`.
3. **Zmień**: pojedyncze polecenia albo operacje złożone (jedna rewizja, jeden `undo`). Najpierw `dry_run`, gdzie polecenie go ma.
4. **Zweryfikuj**: `refresh_preview`, `observe`/`screenshot`, `object_visibility` (czy obiekt jest naprawdę widoczny), `pick` (co jest pod pikselem), `waypoint_path`, `engine_hero_walk` (czy postać przejdzie), `validate_world`.
5. **Zapisz**: `save_world` z nazwą. Wynik zawiera `verified` i szczegóły weryfikacji.

Obraz i dane są spójne: piksel `(0, 0)` to lewy górny róg klatki; `pick` i `project_points` przeliczają piksele na świat i z powrotem; identyfikatory (`vob:<n>`) są stabilne w sesji i, dzięki tabeli `<świat>.zbids.json`, między zapisami.

## 5. Receptury

**Obiekty.** `asset_mount_game` (raz na sesję) i `asset_list` (`contains`, `extension`) wskazują modele i tekstury z archiwów gry. `preview_model` pokazuje model bez dodawania. `evaluate_placement` zwraca pozycję po postawieniu na podłożu i problemy (nachylenie, zawieszenie, kolizje, brak miejsca nad głową). Potem `add_object` (`type`, `name`, `visual`, `position`, `rotation`), `list_properties`/`set_property` dla pól klasy, `rotate_object`, `move_object`, `reparent_object`. Rozmieszczanie masowe: `scatter_objects`, `array_objects`, `populate_region` (zawsze najpierw `dry_run`). Prefaby: `export_region_prefab`, `import_prefab`.

**WayNet i freepointy.** `add_waypoint`, `connect_waypoints`, `waypoint_path`, `suggest_waypoints` (`apply=true` dodaje jednym krokiem), `navigation_analysis` (pokrycie, przeszkody). Silnik koryguje wysokość punktu do podłoża. Nazwy punktów muszą być unikalne; freepointy mają nazwy zaczynające się od `FP_`.

**Światła.** Dodaj `zCVobLight` (zasięg, kolor, `is_static`). Światła statyczne wpływają na lightmapy dopiero po `compile_lighting` (jakość `low`, `mid`, `hi`); dynamiczne działają od razu. `light_preset_create`/`light_preset_apply` przenoszą zestawy ustawień.

**Strefy, dźwięk, muzyka.** Klasy `zCZone*`/`oCZone*` (mgła, muzyka), `zCVobSound`, `zCVobSoundDaytime`; wartości przez `set_property`. Stan dźwięku w grze: `engine_sound_state`.

**Wyzwalacze, movery, obiekty interaktywne.** `zCTrigger`/`zCMover`/`oCMobInter` i pochodne; powiązania przez pola `target` i `vob_target`. Mapę powiązań daje `dependency_graph`; zachowanie w grze: `engine_trigger_fire`, `engine_mover_state`. Po zmianie sprawdź łańcuch w grze, nie tylko w danych.

**Geometria poziomu.** Siatka skompilowanego świata jest pocięta przez BSP, więc edytujesz **warsztat**: `geometry_open` (z bieżącego świata albo `{"empty": true}`), `geometry_add_box`, `geometry_add_faces`, `geometry_add_portal`, `geometry_set_material`, `geometry_set_uv`, `geometry_transform`, `geometry_move_vertices`, `geometry_import_obj`, `geometry_remove`, `geometry_validate`, potem `compile_geometry` (siatka, BSP, portale, sektory i oświetlenie jako jedna rewizja). Portal to para ścian `P:A_B` i `P:B_A` w otworze między sektorami (`geometry_add_portal` tworzy obie); zewnętrze to pusta nazwa. Czasy kompilacji: dom kilka sekund, OLDWORLD ok. 3 minut, NEWWORLD ok. godziny (ustaw odpowiedni `timeout`). Sprawdź wynik w grze: `refresh_preview`, `raycast`, `engine_hero_walk`.

**Spójność ze skryptami.** `script_load_dir`, `check_world_scripts`, `check_world_assets` wykrywają odwołania do nieistniejących instancji, modeli i tekstur. Uruchom je przed zapisem.

### Nowy świat z ziarna: WorldBuilder (1.5, w budowie)

Cała wyspa z terenem, rzeką, osadą, portem, lasem, umeblowanymi domami, kryptą, jaskinią, ruiną, WayNetem i światłem. Kolejność poleceń:

1. `new_world {"name": "WYSPA"}`: plan wymaga pustego świata.
2. `wb_types`: pola specyfikacji i zakresy. Jedyny typ to `island`; `seed` jest obowiązkowe, a `radius`, `peak`, `houses` i `features` opcjonalne.
3. `wb_plan {"spec": {"type": "island", "seed": 52}}`: ok. 2 minuty, postęp z drugiego połączenia: `operation_progress`. Gdy `problems` nie jest puste, zmień ziarno albo parametry; `wb_apply` takiego planu nie przyjmie. Zapamiętaj `plan` i `goals`.
4. `wb_plan_view {"plan": "..."}`: mapa PNG z rzeźbą, rzeką, drogami i budowlami, do ok. 40 s przy `size` 1000. Obejrzyj ją, zanim zaczniesz budowę.
5. `wb_apply {"plan": "...", "lighting": "mid"}`: budowa w silniku, ok. minuty. Całość cofa jedno `undo`.
6. `wb_check`: `ok` musi być `true`. Uruchom **przed** własnymi zmianami, bo porównuje liczbę obiektów z planem. `diagnose_findings` większe od zera przy `ok: true` to ostrzeżenia: ich rodzaje są w `diagnose_codes`, a treść zwraca `diagnose_world`. **Od razu potem `save_world`**: do tej chwili świat istnieje tylko w sesji. Po przerwaniu programu wywołaj `recover_session`, zanim otworzysz lub utworzysz inny świat. Plany nie przeżywają zamknięcia programu: po `open_world` powtórz `wb_plan` ze specyfikacją z pola `worldbuilder.spec`, a dostaniesz ten sam `plan` do `wb_check` i `wb_playtest`.
7. `refresh_preview`, potem `wb_playtest`: postać idzie do każdego celu, ok. 8–10 minut. Nieudana trasa podaje waypoint i miejsce zatrzymania; `goals` powtarza tylko wybrane trasy.
8. `engine_set_time {"hour": 12, "minute": 0}`, `set_camera`, `screenshot`: obejrzyj osadę, brzeg i wnętrza. Poprawny wynik kontroli nie znaczy, że świat dobrze wygląda.
9. Własne zmiany zwykłymi poleceniami (obiekty, NPC, geometria), potem `save_world` i `mod_build`.

Budynek z innego świata: `wb_fragment`, potem `wb_transplant`. Okno lub drzwi w istniejącym murze: `geometry_open`, `wb_openings`, `wb_cut_opening`, `compile_geometry`. Czego WorldBuilder jeszcze nie potrafi: [roadmapa](worldbuilder/ROADMAP.md).

### Mapa: zadanie → polecenie

| Zadanie | Polecenia |
|---|---|
| Nowy, pusty świat | `new_world`, potem `geometry_open {"empty": true}`, `geometry_add_box`, `compile_geometry` |
| Jakie klasy mogę utworzyć i jakie mają pola | `list_classes` (bez parametrów: lista; `{"name": "zCMover"}`: pola i wartości początkowe), `list_properties` dla istniejącego obiektu |
| Znaleźć obiekty | `find_objects` (`category`: lights, sounds, mobs, triggers, movers, zones, particles, items, markers, cameras; `types`; `where` na polach), `find_near`, `find_in_box`, `get_hierarchy` |
| Dodać i ustawić obiekt | `add_object` (nowe obiekty dostają domyślne wartości silnika; `defaults=false` je wyłącza), `set_property`, `move_object`, `rotate_object`, `place_on_ground` |
| Wiele obiektów naraz | `bulk_set_property`, `bulk_move`, `array_objects`, `scatter_objects`, `populate_region`, `group_objects`, `reparent_object`, `rename_object` |
| Strefa, muzyka, dźwięk, mgła | `add_object` z klasą `oCZoneMusic`, `zCZoneZFog`, `zCZoneVobFarPlane`, `zCVobSound`; stan w grze: `engine_sound_state` |
| Drzwi, skrzynia, łóżko, ognisko | `add_object` z klasą `oCMobDoor`, `oCMobContainer`, `oCMobBed`, `oCMobFire`, `oCMobInter`; `dependency_graph`, `engine_mob_state` |
| Sekretne przejście | `zCTrigger` + `zCMover` (pola `target`, `vob_target`, `keyframes`), test: `engine_trigger_fire`, `engine_mover_state` |
| WayNet i freepointy | `add_waypoint`, `connect_waypoints`, `suggest_waypoints`, `waynet_analysis`, `waypoint_path`, `freepoint_report` |
| Światło | `add_object` z `zCVobLight`, `light_preset_apply`, `compile_lighting` |
| Geometria | `geometry_*`, `compile_geometry`; materiały: `set_material`, `set_polygon_material`, `set_polygon_uv` |
| Zasoby gry | `asset_mount_game`, `asset_list`, `asset_info`, `preview_model`, `asset_thumbnail`, `asset_extract` |
| Zobaczyć świat | `refresh_preview`, `set_camera`, `frame_view`, `observe`, `screenshot`, `pick`, `object_visibility` |
| Sprawdzić, czy się uda | `validate_world`, `diagnose_world`, `check_world_assets`, `check_world_scripts`, `placement_check`, `raycast`, `engine_hero_walk` |
| Śledzić albo przerwać długą kompilację | z drugiego połączenia HTTP: `compile_progress`, `compile_cancel` (przez stdio nie da się w trakcie) |
| Sprawdzić, czy tekstury materiałów świata istnieją | `asset_mount_game`, potem `check_world_textures` |
| Sprawdzić świat jak raport błędów Spacera | `script_load_dir`, potem `check_spacer_rules` (`severity`, `rules`); `container_set_items`, `mover_key` do poprawek |
| Szukać jak filtrami Spacera | `find_objects` (`filter`, `name_regex`, `types` z klasami pochodnymi, `where`), `pick` z `filter` także dla obiektów niewidocznych |
| Scalić światy | `merge_world` (najpierw `dry_run`; przy konflikcie nazw `prefix`), `geometry_import_world` dla siatki |
| Mover krok po kroku | `mover_edit_key`, `move_object` z `keep_keyframes=true`, w grze `engine_mover_goto` |
| Trigger na dotyk | `trigger_volume`, `trigger_test` (dlaczego nie zadziała), `trigger_chain` (kolejność zdarzeń) |
| Kamera fabularna | `camera_frame_from_view`, `camera_set_frame`, `camera_retime`, `camera_path` (tor i kolizje) |
| Teksturować ściany | `geometry_map_uv` |
| Zobaczyć dane na zrzucie | `annotate_view`; `engine_fog` i `engine_vegetation` odsłaniają teren |
| Złożyć mod | `compile_lighting` całego świata, `save_world final=true`, `mod_build` |
| Cofnąć, porównać, zapisać | `undo`, `redo`, `history_log`, `compare_with`, `save_world` (`format`: binsafe, binary, ascii; `allow_class_loss`) |

## 6. Czas i zasoby

Pierwszy podgląd ok. 45 s, pełne wczytanie ok. 22 s (`sync.mode: full`), zmiana na żywo 0,1–0,4 s (`sync.mode: live`). Po zmianie WayNetu, właściwości albo operacji złożonej podgląd wczytuje się w całości. Jeden świat naraz. Sesja trzyma ok. 200–350 MB; zapisuj i zamykaj (`shutdown`) po pracy.

Dodatkowe uwagi z testów:
- Stare obiekty w nowej geometrii: `compile_geometry` ani `geometry_validate` nie ostrzegają, że w obrębie nowego budynku stoją obiekty oryginalnego świata (np. drzewo rosnące przez podłogę). Po kompilacji sprawdź `find_in_box` dla pudełka budynku i usuń lub przesuń to, co tam stoi; `find_overlaps` porównuje tylko pary obiektów, nie obiekt z geometrią.
- Oświetlenie: sprawdzaj obrazem (`observe` przed i po), a nie samą liczbą `lightmaps`, która potrafi się różnić między uruchomieniami. Pokój bez portali (tryb `outdoor`) nie jest dobrym miejscem na taki pomiar; pokoje z portalami i światłami o wartościach domyślnych świecą (scenariusz `scenario_geometry --only house`).
- `asset_mount_game` (wymaga otwartego świata; ścieżka względna liczy się od katalogu programu, a kopię gry podaje `status.game_dir`) nie montuje `_work/Data/Worlds` ani `Meshes`: to katalogi robocze, które ZenBridge nadpisuje przy podglądzie i kompilacji. Zamontowany plik byłby zablokowany i `refresh_preview` kończyłby się błędem `engine_file_busy`.
- Domyślny limit czasu `compile_geometry` i `compile_lighting` rośnie z wielkością świata, więc zwykle nie trzeba go podawać. Własny `timeout` jest w sekundach; po przekroczeniu jest błąd `compile_timeout`, a świat się nie zmienia.
- Po każdej kompilacji w `work/session` zostaje plik pośredni `geometry-*.ZEN` (do ok. 75 MB dla NEWWORLD); znikają przy zamknięciu albo otwarciu innego świata.
- Łóżka w oryginalnych światach mają klasę `oCMobDoor` albo `oCMobInter` z wizualizacją `BEDHIGH_*`; klasa `oCMobBed` istnieje, ale oryginał jej tam nie używa. Przy tworzeniu łóżek sprawdź w oryginale, jak zrobiono podobne.
- `raycast` zwraca `normal` zwróconą ku promieniowi (teren z góry: w górę); surowa normalna wielokąta jest w `polygon_normal`.
- Po restarcie programu proces weryfikujący potrafił się przez kilka sekund nie uruchomić (`verifier_unavailable`); `open_world` ponawia więc próbę raz po 3 s, a jeśli błąd wróci, ponów po 5 s.

## 7. Błędy i odzyskiwanie

`status` mówi o stanie podglądu (`current`, `stale`, `failed`, `engine_down`). `backend_recovered` oznacza, że backend padł i sesja została odtworzona: zmiany sprzed awarii są zachowane, ale polecenie, które ją wywołało, trzeba powtórzyć świadomie. `compile_failed` zostawia świat bez zmian. `unsaved_changes` przy `open_world`: zapisz albo użyj `discard=true`. `engine_down`: `refresh_preview` uruchomi grę ponownie.

- `format_limit`: świat ma za dużo obiektów na BIN_SAFE (ponad ok. 65 tysięcy). Zapisz go z `format: "ascii"`.
- `fields_would_be_lost`, `reader_errors_unresolved` przy zapisie, podglądzie albo kompilacji: plik ma dane, których program nie umie zachować. Listę podaje `source_integrity`. Napraw plik albo świadomie zgódź się na te straty przez `accept_source_losses`; `allow_class_loss` tego nie obejdzie.
- `light_not_final`: świat ma światło przeliczone tylko w regionie. Uruchom `compile_lighting` bez `region`.
- `status.recoverable` po starcie programu: poprzednia sesja została przerwana z niezapisanymi zmianami. `recover_session` odtwarza ją razem z historią `undo`. Zrób to przed `open_world`.

## 8. Czego ZenBridge nie robi

Zob. [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) i [SPACER_PARITY_MATRIX.md](SPACER_PARITY_MATRIX.md): m.in. koloru materiału poziomu nie da się ustawić (silnik liczy go z tekstury), oświetlenie po rekompilacji nie odtwarza oryginalnych lightmap piksel w piksel, obiekty klas nieznanych ZenKit są zachowywane tylko w formacie `binsafe`; ich pola zmienia `set_unknown_field`. Klasy, które zna silnik, a nie zna `add_object` (np. teleport `zCTriggerTeleport`), tworzy `add_engine_object`. Gdy zadanie wymaga funkcji spoza listy, napisz o tym w raporcie zamiast obchodzić ograniczenie.

## 9. Raport końcowy

Po pracy podaj: co zmieniono (`compare_with` względem oryginału), jakie sprawdzenia wykonano w silniku i z jakim wynikiem, czego nie udało się zweryfikować, oraz ścieżkę zapisanego świata.
