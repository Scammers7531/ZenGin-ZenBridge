# Polecenia backendu offline (generowane)

Plik generowany przez `scripts/gen-offline-commands-doc.py` z `zenbridge-offline --catalog`. Wersja API: 0.1.0, protokół: 1. Nie edytuj ręcznie.

Oznaczenia: **E** = wymaga sesji edycji (`begin_edit`), **X** = eksperymentalne. Parametr z `*` jest wymagany.

## `capabilities`

Wykaz poleceń z parametrami i flagami.


## `batch`

Wykonuje listę poleceń. atomic=true (z session) cofa wszystko po pierwszym błędzie; dry_run=true tylko raportuje zmiany.

- `commands`* (any): Tablica żądań {command, params}
- `stop_on_error` (boolean): Zatrzymaj po błędzie (domyślnie true)
- `atomic` (boolean): Wszystko albo nic (wymaga session i aktywnej sesji edycji)
- `session` (string): Sesja dla atomic/dry_run
- `single_undo` (boolean): Cały wsad atomowy to jeden krok undo (domyślnie: jeden krok na polecenie)
- `dry_run` (boolean): Wykonaj i cofnij, zwracając planowane zmiany

## `journal`

Dziennik wykonanych poleceń zmieniających stan (do odtworzenia przez replay).

- `session` (string): Filtr sesji

## `replay`

Odtwarza zapisane żądania (np. z dziennika) w podanej sesji, w aktywnej sesji edycji.

- `session`* (string): Sesja docelowa
- `requests`* (any): Tablica żądań
- `atomic` (boolean): Wszystko albo nic (domyślnie true)

## `describe_command`

Szczegóły polecenia z automatycznie zbudowanym przykładem żądania.

- `name`* (string): Nazwa polecenia

## `list_classes`

Klasy VOb możliwe do utworzenia przez add_object. Bez name: lista klas z liczbą właściwości; z name: właściwości klasy (nazwa, rodzaj, wartość początkowa).

- `name` (string): Nazwa klasy, np. zCMover; bez niej zwracana jest lista wszystkich

## `backend_info`

Opis backendu i kontraktu: wersja kontraktu, funkcje dostępne i zarezerwowane dla backendu natywnego.


## `open_world`

Otwiera świat ZEN w trybie tylko do odczytu i zwraca identyfikator sesji.

- `path`* (string): Ścieżka do pliku .ZEN
- `isolated_check` (boolean): Najpierw odczytaj plik w procesie potomnym z limitem czasu (domyślnie true, gdy dostępny weryfikator)

## `close_world`

Zamyka sesję świata.

- `session`* (string): Identyfikator sesji

## `source_integrity`

Czy plik źródłowy świata odczytano bez strat: błędy parsera, klasy odczytane częściowo i niezależne porównanie surowych pól. Przy stratach podaje ich listę i skrót accept_loss.

- `session`* (string): Identyfikator sesji

## `unknown_objects`

Obiekty klas, których ZenKit nie zna (np. zCZoneReverb, zCTriggerTeleport): klasa, nazwa, pozycja i wszystkie pola z typami, prosto z pliku BIN_SAFE.

- `session`* (string): Identyfikator sesji

## `add_engine_object` [E]

Dodaje obiekt klasy, którą zna silnik i Spacer, a nie zna add_object: zCZoneReverb, zCZoneReverbDefault, zCZoneMusic, zCTriggerTeleport, zCTouchDamage, zCTouchAnimate, zCTouchAnimateSound, zCMusicControler, oCMobItemSlot, oCDummyVobGenerator, zCVobWaypoint. Pola i wartości początkowe pochodzą z silnika. Taki obiekt widać w unknown_objects.

- `session`* (string): Identyfikator sesji
- `type`* (string): Klasa z listy w opisie
- `name` (string): Nazwa obiektu
- `position`* (vec3 [x,y,z]): Pozycja
- `rotation` (mat9 [9 liczb, macierz 3x3 wierszami]): Macierz obrotu 3x3 wierszami
- `visual` (string): Model, np. dla oCMobItemSlot
- `half_extents` (vec3 [x,y,z]): Połowy rozmiarów bryły (zasięg strefy albo triggera); bez nich bryła z modelu, a bez modelu punkt
- `parent_id` (string): Obiekt nadrzędny; musi być już w otwartym pliku
- `fields` (object): Pola archiwum silnika, np. {"reverbPreset": 5}; nazwy i typy pokazuje unknown_objects

## `remove_unknown_object` [E]

Usuwa obiekt nieznanej klasy razem z jego dziećmi. Odmawia, gdy odwołuje się do niego inny obiekt.

- `session`* (string): Identyfikator sesji
- `object`* (integer): Numer obiektu z unknown_objects

## `set_unknown_field` [E]

Zmienia pole obiektu nieznanej klasy. Typ pola jest brany z pliku i sprawdzany; dane surowe (raw) nie mogą zmienić długości. Pole position przesuwa obiekt razem z bryłą.

- `session`* (string): Identyfikator sesji
- `object`* (integer): Numer obiektu z unknown_objects
- `field`* (string): Nazwa pola albo position
- `value`* (any): Nowa wartość
- `occurrence` (integer): Które wystąpienie pola o tej nazwie (domyślnie 0)

## `accept_source_losses`

Świadoma zgoda na utratę dokładnie tych danych, które wymienia source_integrity. Bez niej zapis, podgląd, kompilacja i kopiowanie są odrzucane.

- `session`* (string): Identyfikator sesji
- `accept_loss`* (string): Skrót accept_loss z source_integrity albo z błędu odmowy

## `world_summary`

Liczności i stan sesji.

- `session`* (string): Identyfikator sesji

## `find_vobs`

Wyszukuje VOby po fragmencie nazwy, typie i wizualizacji.

- `session`* (string): Identyfikator sesji
- `name_contains` (string): Fragment nazwy (bez wielkości liter)
- `type` (string): Dokładna nazwa typu VOb, np. zCVob
- `visual_contains` (string): Fragment nazwy wizualizacji
- `limit` (integer): Maksymalna liczba zwracanych obiektów (domyślnie 100, maks. 1000)
- `offset` (integer): Liczba pominiętych wyników (stronicowanie)

## `query_objects`

Wyszukuje obiekty tymi samymi warunkami, które przyjmują operacje masowe w targets.query, więc wynik można obejrzeć przed zmianą. query: name_contains, name_regex, type, types, derived (z klasami pochodnymi), filter (24 filtry Spacera), visual_contains, visual_regex, has_children, contains_item (przedmiot w skrzyni), where [{field, op, value}], box, sphere, top_level_only, expect_count.

- `session`* (string): Identyfikator sesji
- `query`* (object): Warunki; filter: all, without_movers, without_waypoints, items, vobs, points, freepoints, mobs, dynamic_collision, interactive_mobs, lights, sounds, without_particles, invisible, without_decals, without_decals_and_particles, decals, particles, triggers, zones, music_zones, only_zcvob, zcvob_and_mobs, movers
- `limit` (integer): Maksymalna liczba zwracanych obiektów (domyślnie 100, maks. 1000)
- `offset` (integer): Liczba pominiętych wyników

## `get_hierarchy`

Hierarchia VObów (drzewo) od korzeni lub wskazanego obiektu.

- `session`* (string): Identyfikator sesji
- `root_id` (string): Identyfikator węzła początkowego
- `max_depth` (integer): Maksymalna głębokość; -1 = bez ograniczenia (domyślnie 3)

## `get_object`

Szczegóły obiektu: pozycja, obrót, flagi i wizualizacja.

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator obiektu, np. vob:12

## `waynet_summary`

Liczności WayNet: punkty, freepointy, krawędzie.

- `session`* (string): Identyfikator sesji

## `list_waypoints`

Lista punktów WayNet (opcjonalnie tylko freepointy).

- `session`* (string): Identyfikator sesji
- `main_list_only` (boolean): Tylko punkty z listy głównej pliku (flaga free_point w ZenKit)
- `limit` (integer): Maksymalna liczba zwracanych punktów (domyślnie 200)
- `offset` (integer): Liczba pominiętych wyników

## `list_freepoints`

Freepointy: VOby zCVobSpot (zwykle FP_*).

- `session`* (string): Identyfikator sesji
- `limit` (integer): Maksymalna liczba wyników (domyślnie 200)

## `freepoint_report`

Zlicza FP_* w zCVobSpot i w WayNecie, aby potwierdzić interpretację freepointów na danych.

- `session`* (string): Identyfikator sesji

## `list_properties`

Właściwości klasy obiektu (nazwa, typ, wartość) edytowalne przez set_property.

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator obiektu

## `bsp_summary`

Drzewo BSP swiata: wezly, liscie i sektory (nazwa, wezly, portale). Z locate: dla podanych punktow liść BSP i sektory (diagnostyka reguły STATIC_LIGHT_NO_PORTAL).

- `session`* (string): Identyfikator sesji
- `locate` (any): Lista punktów [[x, y, z], ...]: w odpowiedzi pole locate z liściem i sektorami każdego punktu

## `list_materials`

Materiały świata (z siatki geometrii).

- `session`* (string): Identyfikator sesji

## `geometry_summary`

Liczności geometrii i ograniczający prostopadłościan.

- `session`* (string): Identyfikator sesji

## `export_mesh_obj`

Eksportuje siatkę świata do NOWEGO pliku Wavefront OBJ (nie zmienia świata; nie nadpisuje plików).

- `session`* (string): Identyfikator sesji
- `output`* (string): Ścieżka nowego pliku .obj
- `uv` (boolean): Dołącz UV (domyślnie true)
- `normals` (boolean): Dołącz normalne (domyślnie true)
- `source` (boolean): Postać źródłowa do ponownej kompilacji: bez wielokątów LOD, nazwy materiałów bez prefiksu sektora S:<nazwa>_ (domyślnie false)

## `replace_world_geometry` [E]

Podmienia skompilowaną geometrię świata (MeshAndBsp: siatka, BSP, lightmapy) na geometrię z innego pliku ZEN, bajt w bajt. VOby i WayNet bez zmian; jeden krok undo.

- `session`* (string): Identyfikator sesji
- `source`* (string): Plik .ZEN ze skompilowaną geometrią (zapis oryginalnego silnika)

## `dependency_graph`

Graf zależności: wyzwalacze, movery, mastery kodu i filtry wiadomości łączone nazwami (target*, slaves), cykle, cele bez obiektu, odwołania do skryptów (tylko odczyt).

- `session`* (string): Identyfikator sesji
- `id` (string): Obiekt początkowy (domyślnie cały świat)
- `direction` (string): both | down | up (domyślnie both)
- `max_depth` (integer): Głębokość od obiektu (domyślnie 10)
- `limit` (integer): Maks. liczba krawędzi (domyślnie 2000)

## `validate_world`

Sprawdza niezmienniki: identyfikatory, pozycje, macierze obrotu, nazwy.

- `session`* (string): Identyfikator sesji

## `begin_edit`

Rozpoczyna sesję edycji (wymagana przez polecenia zmieniające).

- `session`* (string): Identyfikator sesji

## `commit_edit` [E]

Zatwierdza sesję edycji i zwraca raport zmian.

- `session`* (string): Identyfikator sesji

## `rollback_edit` [E]

Wycofuje sesję edycji: cofa operacje tej sesji; wcześniej zatwierdzone zmiany zostają.

- `session`* (string): Identyfikator sesji

## `undo` [E]

Cofa ostatnie kroki (jedno wywołanie zbiorcze = jeden krok) w bieżącej sesji edycji.

- `session`* (string): Identyfikator sesji
- `steps` (integer): Liczba kroków (domyślnie 1)

## `redo` [E]

Ponawia cofnięte kroki w bieżącej sesji edycji.

- `session`* (string): Identyfikator sesji
- `steps` (integer): Liczba kroków (domyślnie 1)

## `changes`

Raport zmian bieżącej sesji edycji.

- `session`* (string): Identyfikator sesji

## `set_property` [E]

Ustawia pole obiektu: wspólne (name, preset_name, visual, show_visual, cd_static, cd_dynamic, vob_static, position, rotation) lub właściwość klasy (list_properties).

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator obiektu
- `field`* (string): Nazwa pola
- `value`* (any): Nowa wartość

## `move_object` [E]

Przesuwa obiekt do pozycji lub o wektor.

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator obiektu
- `position`* (vec3 [x,y,z]): Pozycja lub przesunięcie
- `relative` (boolean): true = przesunięcie względne
- `with_children` (boolean): true = przesuń też potomków (pozycje są w przestrzeni świata)

## `asset_mount`

Montuje archiwum VDF/MOD lub katalog z zasobami do katalogu zasobów (kolejne nadpisują wcześniejsze).

- `path`* (string): Plik VDF/MOD lub katalog
- `priority` (integer): Priorytet (wyższy wygrywa; domyślnie 0, remis: późniejsze montowanie)

## `asset_mount_game`

Montuje zasoby instalacji Gothica: archiwa Data/*.vdf, potem Data/*.mod (wszystkie, także dodatku Noc Kruka: *_Addon.vdf) i luźne pliki z _work/Data, w kolejności rosnącego priorytetu (tylko odczyt).

- `game_dir`* (string): Katalog gry (zawierający Data) albo sam katalog Data
- `order` (string): Kolejność archiwów: mtime (domyślnie, jak silnik — hipoteza) | name
- `include_loose` (boolean): Montuj też podkatalogi _work/Data poza Worlds i Meshes, które ZenBridge nadpisuje (domyślnie true)

## `asset_stats`

Statystyki katalogu zasobów (liczba wpisów, rozszerzenia).


## `asset_list`

Wyszukuje zasoby po fragmencie nazwy i/lub rozszerzeniu.

- `contains` (string): Fragment nazwy
- `extension` (string): Rozszerzenie, np. TEX
- `limit` (integer): Limit (domyślnie 100)
- `offset` (integer): Liczba pominiętych wyników

## `asset_info`

Informacje o zasobie; dla TEX/MRM/MDL także dane odczytane przez ZenKit.

- `name`* (string): Nazwa zasobu

## `asset_export` [X]

Eksportuje zasób do NOWEGO pliku: TEX -> TGA, MRM -> OBJ, inne: surowe bajty.

- `name`* (string): Nazwa zasobu
- `output`* (string): Nowa ścieżka pliku
- `mip_level` (integer): Poziom mipmapy tekstury (0 = największy)

## `asset_mounts`

Zamontowane archiwa z priorytetami.


## `asset_duplicates`

Nazwy dostarczane przez wiele archiwów: zwycięzca, nadpisane, różnice rozmiarów.

- `limit` (integer): Limit (domyślnie 100)

## `asset_compare`

Porównuje dwa zamontowane archiwa (indeksy z asset_mounts).

- `a`* (integer): Indeks archiwum A
- `b`* (integer): Indeks archiwum B
- `limit` (integer): Limit próbek (domyślnie 50)

## `asset_extract` [X]

Wypakowuje zasoby do katalogu (płaskie nazwy, bez nadpisywania, limit plików).

- `directory`* (string): Katalog docelowy
- `contains` (string): Fragment nazwy
- `extension` (string): Rozszerzenie
- `max_files` (integer): Limit plików (domyślnie 100)

## `asset_dependencies`

Tekstury używane przez MRM/MDM/MDL i ich dostępność w katalogu.

- `name`* (string): Nazwa zasobu

## `asset_thumbnail` [X]

Miniatura tekstury (TGA) do NOWEGO pliku.

- `name`* (string): Nazwa tekstury
- `output`* (string): Nowy plik .tga
- `max_size` (integer): Maks. bok (domyślnie 64)

## `asset_create_archive` [X]

EKSPERYMENTALNIE tworzy NOWE archiwum VDF z zawartości katalogu.

- `source_dir`* (string): Katalog z plikami
- `output`* (string): Nowy plik .vdf
- `gothic1` (boolean): Sygnatura Gothic 1 (domyślnie Gothic 2)

## `asset_resolve`

Zamienia nazwę wizualizacji VOb (np. .3DS) na nazwę zasobu w katalogu (heurystyka).

- `visual`* (string): Nazwa wizualizacji

## `check_world_assets`

Sprawdza, czy wizualizacje VOb świata istnieją w zamontowanym katalogu zasobów.

- `session`* (string): Identyfikator sesji
- `limit` (integer): Limit list (domyślnie 100)

## `set_material` [E]

Edytuje materiał siatki świata (indeks z list_materials). Pola: name, texture, color, smooth_angle, group, flagi, mapowanie i animacja tekstury (texture_scale, texture_anim_fps, texture_anim_map_mode 0..1, texture_anim_map_dir), alpha_func 0..6, odbicia (environment_mapping, _strength), fale (wave_mode 0..7, wave_speed 0..3, wave_max_amplitude, wave_grid_size), detail_object i jego skala.

- `session`* (string): Identyfikator sesji
- `index`* (integer): Indeks materiału
- `field`* (string): Pole
- `value`* (any): Wartość

## `camera_add_frame` [E]

Dodaje klatkę kluczową do kamery fabularnej (zCCSCamera): pozycji (target=false) lub celu (target=true).

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator kamery
- `frame`* (object): Klatka: position [x,y,z], time, roll_angle, fov_scale, motion_type..., tension, bias, continuity, time_scale
- `target` (boolean): true = klatki celu (domyślnie false)
- `index` (integer): Pozycja wstawienia (domyślnie na końcu)

## `camera_remove_frame` [E]

Usuwa klatkę kluczową kamery fabularnej.

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator kamery
- `index`* (integer): Indeks klatki
- `target` (boolean): true = klatki celu

## `get_polygon`

Szczegóły wielokąta siatki: wierzchołki, UV, normalne, materiał (tylko odczyt).

- `session`* (string): Identyfikator sesji
- `polygon`* (integer): Indeks wielokąta

## `set_polygon_uv` [E]

Ustawia UV wielokąta (tablica [u,v] na wierzchołek); tworzy nowe cechy, nie zmienia innych wielokątów.

- `session`* (string): Identyfikator sesji
- `polygon`* (integer): Indeks wielokąta
- `uv`* (any): Tablica [u,v]

## `transform_uv` [E]

Przesunięcie, skala i obrót UV wielu wielokątów wokół pivot (jedna operacja undo).

- `session`* (string): Identyfikator sesji
- `polygons`* (any): Tablica indeksów wielokątów
- `offset` (any): [du,dv] (domyślnie [0,0])
- `scale` (any): [su,sv] (domyślnie [1,1])
- `rotate_degrees` (number): Obrót (domyślnie 0)
- `pivot` (any): [u,v] (domyślnie [0,0])

## `find_polygons`

Wielokąty siatki wg indeksu materiału i/lub fragmentu nazwy tekstury (tylko odczyt, stronicowanie).

- `session`* (string): Identyfikator sesji
- `material` (integer): Indeks materiału
- `texture_contains` (string): Fragment nazwy tekstury
- `limit` (integer): Limit (domyślnie 100)
- `offset` (integer): Przesunięcie

## `set_polygon_material` [E]

Przypisuje wskazanym wielokątom inny materiał (jeden krok undo).

- `session`* (string): Identyfikator sesji
- `polygons`* (any): Tablica indeksów wielokątów
- `material`* (integer): Indeks materiału

## `waynet_analysis`

Analiza grafu WayNet: duplikaty nazw, błędne krawędzie, punkty izolowane, składowe spójne.

- `session`* (string): Identyfikator sesji
- `limit` (integer): Limit list (domyślnie 50)

## `nearest_waypoints`

k najbliższych waypointów do pozycji.

- `session`* (string): Identyfikator sesji
- `position`* (vec3 [x,y,z]): Pozycja
- `k` (integer): Liczba (domyślnie 5)
- `max_distance` (number): Maks. odległość

## `waypoint_path`

Najkrótsza ścieżka po krawędziach WayNet między dwoma waypointami (Dijkstra).

- `session`* (string): Identyfikator sesji
- `from`* (string): Nazwa początkowa
- `to`* (string): Nazwa docelowa

## `waypoint_reachable`

Waypointy osiągalne z podanego punktu.

- `session`* (string): Identyfikator sesji
- `from`* (string): Nazwa początkowa
- `limit` (integer): Limit nazw (domyślnie 100)

## `waynet_export`

Dane WayNet (węzły, krawędzie, długości) dla wizualizacji; opcjonalnie do NOWEGO pliku JSON.

- `session`* (string): Identyfikator sesji
- `output` (string): Nowy plik .json

## `rename_waypoints_prefix` [E]

Zmienia prefiks nazw waypointów (atomowo, z kontrolą kolizji).

- `session`* (string): Identyfikator sesji
- `from_prefix`* (string): Obecny prefiks
- `to_prefix`* (string): Nowy prefiks

## `merge_waypoints` [E]

Scala waypoint drop w keep: przenosi krawędzie i usuwa drop (atomowo).

- `session`* (string): Identyfikator sesji
- `keep`* (string): Punkt zachowany
- `drop`* (string): Punkt usuwany

## `find_close_waypoints`

Pary waypointów położone bliżej niż tolerance (kandydaci na duplikaty; tylko odczyt).

- `session`* (string): Identyfikator sesji
- `tolerance` (number): Odległość (domyślnie 1.0)
- `limit` (number): Maks. liczba par (domyślnie 100)

## `light_presets`

Biblioteka presetów świateł ZenBridge (z liczbą świateł używających presetu i nazwami użytymi bez presetu).

- `session`* (string): Identyfikator sesji

## `light_preset_create`

Tworzy preset światła z istniejącego światła (from_id) lub z wartości domyślnych i overrides.

- `session`* (string): Identyfikator sesji
- `name`* (string): Nazwa presetu
- `from_id` (string): Światło wzorcowe
- `overrides` (object): Pola presetu (range, color [r,g,b,a], light_type, quality, is_static, ...)

## `light_preset_set`

Zmienia pole presetu światła (nie zmienia istniejących świateł; użyj light_preset_apply).

- `session`* (string): Identyfikator sesji
- `name`* (string): Nazwa presetu
- `field`* (string): Pole
- `value`* (any): Wartość

## `light_preset_delete`

Usuwa preset z biblioteki (światła zachowują swoje wartości i nazwę presetu).

- `session`* (string): Identyfikator sesji
- `name`* (string): Nazwa presetu

## `light_preset_from_vob`

Odświeża preset z parametrów wskazanego światła.

- `session`* (string): Identyfikator sesji
- `name`* (string): Nazwa presetu
- `from_id`* (string): Światło wzorcowe

## `light_preset_apply` [E]

Stosuje preset do wskazanych świateł (ids) albo, bez ids, do wszystkich świateł, których właściwość klasy preset ma nazwę tego presetu (to nie to samo co pole obiektu preset_name); zapisuje tę nazwę w świetle; z undo.

- `session`* (string): Identyfikator sesji
- `name`* (string): Nazwa presetu
- `ids` (any): Identyfikatory świateł (puste = wszystkie używające presetu)

## `light_presets_export`

Eksportuje bibliotekę presetów (JSON zenbridge-light-presets-1); z path zapisuje do NOWEGO pliku.

- `session`* (string): Identyfikator sesji
- `path` (string): Nowy plik JSON

## `light_presets_import`

Importuje presety (data lub plik path, format zenbridge-light-presets-1); atomowo.

- `session`* (string): Identyfikator sesji
- `data` (object): Dane eksportu
- `path` (string): Plik JSON
- `overwrite` (boolean): Nadpisz istniejące (domyślnie false)

## `waynet_import` [E]

Dodaje węzły i krawędzie z danych zenbridge-waynet-1 (obiekt data lub plik path).

- `session`* (string): Identyfikator sesji
- `data` (object): Dane waynet_export
- `path` (string): Plik JSON z waynet_export
- `skip_existing` (boolean): Pomijaj istniejące nazwy (domyślnie false = błąd)

## `raycast`

Promień względem siatki świata: najbliższe trafienie (odległość, punkt, normal zwrócona ku promieniowi, polygon_normal z danych świata, front_face, materiał).

- `session`* (string): Identyfikator sesji
- `origin`* (vec3 [x,y,z]): Początek promienia
- `direction`* (vec3 [x,y,z]): Kierunek
- `max_distance` (number): Maks. odległość (domyślnie 100000)

## `find_overlaps`

Pary VObów o nakładających się bboxach (bez par przodek-potomek).

- `session`* (string): Identyfikator sesji
- `type` (string): Ogranicz do klasy
- `margin` (number): Margines
- `area_min` (vec3 [x,y,z]): Początek obszaru: pary, w których przynajmniej jeden VOb przecina obszar (opcjonalnie)
- `area_max` (vec3 [x,y,z]): Koniec obszaru (wymagany razem z area_min)
- `limit` (integer): Limit par (domyślnie 100)

## `placement_check`

Czy w prostopadłościanie jest miejsce: podłoże, kolidujące VOby i wielokąty. free: brak wielokątów i VObów z włączoną kolizją (obiekt poziomu, dźwięki, światła i strefy nie blokują).

- `session`* (string): Identyfikator sesji
- `center`* (vec3 [x,y,z]): Środek
- `half_extents`* (vec3 [x,y,z]): Połowy rozmiarów

## `model_preview`

Podgląd modelu PRZED umieszczeniem (tylko odczyt, nic nie zapisuje): bbox zasobu MRM po obrocie i przesunięciu, brakujące tekstury, kolizje z VObami i wielokątami oraz podłoże w sesji. ready=true tylko gdy nic nie koliduje i wszystkie tekstury są dostępne.

- `session`* (string): Identyfikator sesji
- `visual`* (string): Nazwa wizualizacji, np. NW_CITY_TABLE_PEASANT_01.3DS
- `position`* (vec3 [x,y,z]): Pozycja obiektu
- `rotation` (mat9 [9 liczb, macierz 3x3 wierszami]): Macierz obrotu 3x3 jak w get_object (domyślnie jednostkowa)

## `place_on_ground` [E]

Opuszcza obiekt na geometrię pod nim, opcjonalnie wyrównując go do nachylenia podłoża.

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator obiektu
- `offset_y` (number): Wysokość nad podłożem
- `with_children` (boolean): Przesuń też potomków
- `align_to_normal` (boolean): Obróć obiekt tak, by jego oś góry była normalną podłoża; kierunek patrzenia zostaje (domyślnie false; nie łączyć z with_children)

## `export_prefab` [X]

EKSPERYMENTALNY eksport poddrzewa VOb do nowego pliku ZEN (prefab); wymaga enabled=true.

- `session`* (string): Identyfikator sesji
- `id`* (string): Korzeń poddrzewa
- `output`* (string): Nowy plik .ZEN
- `enabled`* (boolean): Musi być true
- `recenter` (boolean): Przesuń korzeń do początku układu (domyślnie true)

## `export_region_prefab` [X]

EKSPERYMENTALNY eksport fragmentu świata (cele: ids | selection | query z box/sphere) do jednego nowego pliku ZEN (prefab); wymaga enabled=true.

- `session`* (string): Identyfikator sesji
- `targets`* (object): Cele (ids | selection | query)
- `output`* (string): Nowy plik .ZEN
- `enabled`* (boolean): Musi być true
- `recenter` (boolean): Przesuń do początku układu (środek XZ, najniższe Y; domyślnie true)

## `import_prefab` [E]

Importuje prefab (plik ZEN) do świata; opcjonalnie pod wskazanym rodzicem i z przesunięciem.

- `session`* (string): Identyfikator sesji
- `path`* (string): Plik prefabu
- `parent_id` (string): Rodzic (domyślnie korzeń)
- `offset` (vec3 [x,y,z]): Przesunięcie prefabu
- `name_prefix` (string): Prefiks dodawany do nazw importowanych obiektów
- `name_conflict` (string): Kolizja nazw z istniejącymi obiektami: keep (domyślnie) | rename | error; odwołania wewnątrz prefabu są przepisywane

## `rotate_object` [E]

Obraca obiekt wokół osi świata o kąt w stopniach.

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator obiektu
- `axis`* (vec3 [x,y,z]): Oś obrotu (zostanie znormalizowana)
- `degrees`* (number): Kąt w stopniach

## `add_object` [E]

Dodaje obiekt VOb dowolnej obsługiwanej klasy (oCNpc wymaga npc_instance), z opcjonalnymi właściwościami klasy.

- `session`* (string): Identyfikator sesji
- `type`* (string): Nazwa typu VOb
- `name`* (string): Nazwa obiektu
- `position`* (vec3 [x,y,z]): Pozycja
- `rotation` (mat9 [9 liczb, macierz 3x3 wierszami]): Macierz obrotu 3x3 wierszami
- `visual` (string): Nazwa pliku mesh (np. wizualizacja)
- `parent_id` (string): Rodzic w hierarchii
- `properties` (object): Właściwości klasy, np. {"range": 500} (patrz list_properties)

## `diagnose_world`

Diagnostyka świata z propozycjami napraw (pole fix = polecenie do wykonania; safe=true oznacza naprawę bez utraty informacji).

- `session`* (string): Identyfikator sesji
- `check_ground` (boolean): Sprawdź podłoże pod każdym obiektem (wolniejsze)
- `waypoint_tolerance` (number): Odległość uznawana za bliskie waypointy (domyślnie 1.0)
- `limit` (integer): Limit zgłoszeń (domyślnie 200)

## `repair_world` [E]

Stosuje naprawy z diagnose_world atomowo (w sesji edycji). Domyślnie tylko naprawy bezpieczne; codes zawęża do wybranych kodów.

- `session`* (string): Identyfikator sesji
- `codes` (any): Lista kodów zgłoszeń do naprawy (domyślnie wszystkie z naprawą)
- `include_unsafe` (boolean): Zastosuj także naprawy niebezpieczne (safe=false)
- `dry_run` (boolean): Tylko plan zmian
- `waypoint_tolerance` (number): Tolerancja bliskich waypointów (domyślnie 1.0)

## `array_objects` [E]

Powiela obiekty count razy: liniowo (offset) albo promieniście (pivot, axis, degrees); cele także z filtrem przestrzennym query.box/sphere. Atomowe.

- `session`* (string): Identyfikator sesji
- `targets`* (object): Cele (ids | selection | query z box/sphere/top_level_only)
- `count`* (integer): Liczba kopii (1..1000)
- `offset` (vec3 [x,y,z]): Przesunięcie na kopię (tryb liniowy)
- `pivot` (vec3 [x,y,z]): Punkt obrotu (tryb promienisty)
- `axis` (vec3 [x,y,z]): Oś obrotu (domyślnie [0,1,0])
- `degrees` (number): Kąt na kopię (tryb promienisty)

## `scatter_objects` [E]

Rozmieszcza obiekty na powierzchni siatki w obszarze: nachylenie, odstęp, kolizje, wyrównanie do normalnej; deterministyczne (seed). dry_run tylko planuje.

- `session`* (string): Identyfikator sesji
- `type`* (string): Nazwa typu VOb
- `name_prefix`* (string): Prefiks nazw (dodawany _N)
- `count`* (integer): Liczba obiektów (1..20000)
- `area`* (object): {center:[x,z], radius} albo {min:[x,z], max:[x,z]}
- `seed` (integer): Ziarno losowania (domyślnie 1)
- `min_spacing` (number): Minimalny odstęp w XZ
- `max_slope_deg` (number): Maksymalne nachylenie terenu w stopniach (domyślnie 35)
- `offset_y` (number): Wysokość nad powierzchnią
- `half_extents` (vec3 [x,y,z]): Połowy bboxa kandydata do testu kolizji z VObami z włączoną kolizją i z przedmiotami (domyślnie bez testu)
- `align_to_normal` (boolean): Oś góry = normalna powierzchni (domyślnie false)
- `random_yaw` (boolean): Losowy obrót wokół osi góry (domyślnie true)
- `visual` (string): Wizualizacja
- `parent_id` (string): Rodzic
- `properties` (object): Właściwości klasy
- `dry_run` (boolean): Tylko plan, bez zmian

## `navigation_analysis`

Analiza dostępności terenu w prostokącie XZ: spójne obszary, nachylenie, wysokość przejścia, przeszkody VOb, pokrycie WayNetem, krawędzie bez przejścia. Ograniczenia analizy offline w polu limitations (tylko odczyt).

- `session`* (string): Identyfikator sesji
- `area`* (object): {min:[x,z], max:[x,z]}
- `cell` (number): Rozmiar próbki (domyślnie 100, min 10)
- `max_slope_deg` (number): Maks. nachylenie (domyślnie 45)
- `max_step` (number): Maks. różnica wysokości między próbkami (domyślnie 50)
- `clearance` (number): Min. wolna wysokość nad podłożem (domyślnie 180)
- `levels` (integer): Liczba poziomów podłoża w kolumnie 1..4 (domyślnie 1)
- `limit` (integer): Maks. liczba pozycji list (domyślnie 100)

## `suggest_waypoints`

Proponuje waypointy i krawędzie WayNetu w obszarze na podstawie dostępności terenu; apply=true dodaje je (sesja edycji). Domyślnie tylko propozycja.

- `session`* (string): Identyfikator sesji
- `area`* (object): {min:[x,z], max:[x,z]}
- `name_prefix` (string): Prefiks nazw (domyślnie WP_AUTO)
- `spacing` (number): Odstęp punktów (domyślnie 400)
- `link_distance` (number): Maks. długość krawędzi (domyślnie 1.6 * spacing)
- `max_links` (integer): Maks. krawędzi z nowego punktu (domyślnie 4)
- `cell` (number): Rozmiar próbki (domyślnie 100)
- `max_slope_deg` (number): Maks. nachylenie (domyślnie 45)
- `max_step` (number): Maks. stopień (domyślnie 50)
- `clearance` (number): Min. wolna wysokość (domyślnie 180)
- `levels` (integer): Poziomy podłoża 1..4 (domyślnie 1)
- `min_component_cells` (integer): Pomijaj spójne obszary mniejsze niż tyle próbek (domyślnie 6)
- `max_points` (integer): Maks. liczba punktów (domyślnie 500)
- `apply` (boolean): Dodaj propozycję do świata (domyślnie false)

## `populate_region` [E]

Proceduralne zaludnianie obszaru według reguł: warstwy (las, krzaki, obozowisko) z zestawami zasobów i wagami, odstępami, nachyleniem, unikaniem innych warstw, pierścieniem wokół środka. Deterministyczne (seed); dry_run planuje; jedno cofnięcie.

- `session`* (string): Identyfikator sesji
- `area`* (object): {center:[x,z], radius, min_radius?} albo {min:[x,z], max:[x,z]}
- `layers`* (any): Warstwy kolejno: {name, count, assets:[{visual, weight?, properties?}], type?, min_spacing?, max_slope_deg?, half_extents?, offset_y?, align_to_normal?, random_yaw?, face_center?, min_radius?, avoid?:[{layer, distance}], parent_id?, properties?}
- `seed` (integer): Ziarno (domyślnie 1)
- `dry_run` (boolean): Tylko plan, bez zmian

## `import_obj_model` [X]

EKSPERYMENTALNY import samodzielnego modelu OBJ do NOWEGO pliku MSH (nie dotyka świata); weryfikacja odczytem ZenKit. Sprawdzone w grze: gra czyta MSH w efektach cząsteczkowych (shpMesh_S), a zwykły obiekt świata potrzebuje MRM (sam MSH daje pusty obiekt). Wymaga enabled=true.

- `path`* (string): Plik OBJ
- `output`* (string): Nowy plik .MSH
- `enabled`* (boolean): Musi być true
- `scale` (number): Mnożnik współrzędnych (np. 100: metry -> jednostki Gothica; domyślnie 1)
- `z_up` (boolean): OBJ z osią Z do góry (Blender)
- `flip_v` (boolean): Odwróć V (domyślnie true)
- `flip_winding` (boolean): Odwróć kolejność wierzchołków
- `center_xz` (boolean): Wyśrodkuj XZ i opuść najniższy punkt na Y=0
- `default_texture` (string): Tekstura domyślna (puste = NAZWA_MATERIAŁU.TGA)
- `textures` (object): {nazwa materiału OBJ: PLIK.TGA}
- `mesh_name` (string): Nazwa siatki w pliku

## `changeset_create`

Zestaw zmian A->B (format zenbridge-changeset-1): dodania, usunięcia, zmiany pól/właściwości, rodzica i WayNetu między dwiema sesjami; opcjonalnie zapis do NOWEGO pliku JSON (output). Tylko odczyt światów.

- `base_session`* (string): Sesja bazowa (A)
- `target_session`* (string): Sesja docelowa (B)
- `include_waynet` (boolean): Uwzględnij WayNet (domyślnie true)
- `tolerance` (number): Tolerancja liczb przy porównaniu (domyślnie 0.001)
- `output` (string): Nowy plik .json (bez nadpisywania)
- `preview_limit` (integer): Ile operacji zwrócić w odpowiedzi, gdy output podano (domyślnie 50)

## `changeset_apply` [E]

Stosuje zestaw zmian (changeset: obiekt albo plik path) w sesji edycji: atomowo, jedno cofnięcie, wykrywanie konfliktów (skip | abort), wybór podzbioru (only), dry_run.

- `session`* (string): Sesja docelowa (z aktywną sesją edycji)
- `changeset` (object): Zestaw zmian
- `path` (string): Plik JSON z zestawem zmian
- `dry_run` (boolean): Tylko raport (zmiany są cofane)
- `on_conflict` (string): skip (domyślnie) | abort
- `only` (object): {indices?:[...], kinds?:[add|remove|set|reparent|wp_add|wp_remove|wp_set|edge_add|edge_remove], key_prefix?}

## `generate_model` [X]

EKSPERYMENTALNE generowanie prostych modeli (box/floor/platform, wall z otworem, stairs, ramp, cylinder) do NOWEGO pliku OBJ i opcjonalnie MSH; jednostki jak w spec (cm). OBJ nadaje się do warsztatu geometrii; MSH: gra czyta MSH w efektach cząsteczkowych (shpMesh_S), a zwykły obiekt świata potrzebuje MRM. Wymaga enabled=true.

- `spec`* (object): {shape, wymiary..., material?, uv_scale?, texture?}
- `output`* (string): Nowy plik .obj
- `enabled`* (boolean): Musi być true
- `msh_output` (string): Nowy plik .msh (import wygenerowanego OBJ)

## `find_near`

VOby w promieniu od punktu, posortowane od najbliższego (z polem distance).

- `session`* (string): Identyfikator sesji
- `center`* (vec3 [x,y,z]): Środek
- `radius`* (number): Promień
- `type` (string): Typ VOb
- `limit` (integer): Maks. wyników (domyślnie 100)

## `find_in_box`

VOby w prostopadłościanie osiowym [min, max] (domyślnie środek obiektu; intersect=true: bbox przecina prostopadłościan).

- `session`* (string): Identyfikator sesji
- `min`* (vec3 [x,y,z]): Narożnik min
- `max`* (vec3 [x,y,z]): Narożnik max
- `intersect` (boolean): Dopasuj bbox przecinający prostopadłościan zamiast pozycji (domyślnie false)
- `type` (string): Typ VOb
- `limit` (integer): Maks. wyników (domyślnie 100)

## `surroundings`

Otoczenie obiektu: liczności po typach, najbliższe obiekty, waypoint i freepoint.

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator obiektu
- `radius` (number): Promień (domyślnie 500)

## `uv_analysis`

Analiza UV siatki: wartości NaN/skrajne, wielokąty o jednakowych UV, błędne indeksy cech (tylko odczyt).

- `session`* (string): Identyfikator sesji
- `extreme_limit` (number): Próg skrajnej wartości UV (domyślnie 1000)
- `limit` (integer): Maks. liczba przykładów (domyślnie 50)
- `spacer` (object): Raport błędnych UV z kryteriami Spacera: {min_area 0.001, max_area 5, max_stretch 15, max_angle_deg 35, ignore_no_collision false}; {} = wartości domyślne

## `geometry_analysis`

Analiza siatki świata: pole powierzchni, materiały, portale, wielokąty zdegenerowane i błędne.

- `session`* (string): Identyfikator sesji

## `select`

Zapisuje nazwane zaznaczenie. targets: {ids:[...]} | {selection:"nazwa"} | {query:{warunki jak w query_objects}}.

- `session`* (string): Identyfikator sesji
- `name`* (string): Nazwa zaznaczenia
- `targets`* (object): Cele

## `list_selections`

Lista zaznaczeń sesji.

- `session`* (string): Identyfikator sesji

## `delete_selection`

Usuwa zaznaczenie.

- `session`* (string): Identyfikator sesji
- `name`* (string): Nazwa

## `bulk_set_property` [E]

Ustawia to samo pole na wielu obiektach (atomowo: błąd cofa całość).

- `session`* (string): Identyfikator sesji
- `targets`* (object): Cele (ids | selection | query)
- `field`* (string): Pole
- `value`* (any): Wartość

## `bulk_move` [E]

Przesuwa wiele obiektów o wektor (atomowo).

- `session`* (string): Identyfikator sesji
- `targets`* (object): Cele
- `offset`* (vec3 [x,y,z]): Przesunięcie

## `reparent_object` [E]

Zmienia rodzica obiektu (bez zmiany pozycji w przestrzeni świata); bez new_parent_id = korzeń świata.

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator obiektu
- `new_parent_id` (string): Nowy rodzic

## `bulk_reparent` [E]

Zmienia rodzica wielu obiektów (atomowo: błąd cofa całość); bez new_parent_id = korzeń świata.

- `session`* (string): Identyfikator sesji
- `targets`* (object): Cele (ids | selection | query)
- `new_parent_id` (string): Nowy rodzic

## `bulk_rename` [E]

Nadaje nazwy wielu obiektom według wzorca z {n} albo {n:0W}, numeracja od start, w kolejności celów (atomowo, bez zmiany odwołań).

- `session`* (string): Identyfikator sesji
- `targets`* (object): Cele (ids | selection | query)
- `pattern`* (string): Wzorzec, np. ZB_{n:03}
- `start` (integer): Pierwszy numer (domyślnie 1)

## `find_references`

Obiekty odwołujące się do nazwy obiektu przez tekstowe właściwości klas (np. target).

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator obiektu

## `rename_object` [E]

Zmienia nazwę obiektu; update_references=true aktualizuje odwołania (atomowo).

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator obiektu
- `new_name`* (string): Nowa nazwa
- `update_references` (boolean): Aktualizuj odwołania (domyślnie true)

## `group_objects` [E]

Grupuje obiekty pod nowym zCVob w ich środku ciężkości (atomowo).

- `session`* (string): Identyfikator sesji
- `targets`* (object): Cele
- `name`* (string): Nazwa grupy

## `rotate_group` [E]

Obraca obiekty wraz z potomkami wokół punktu i osi świata (atomowo).

- `session`* (string): Identyfikator sesji
- `targets`* (object): Cele
- `pivot`* (vec3 [x,y,z]): Punkt obrotu
- `axis`* (vec3 [x,y,z]): Oś obrotu
- `degrees`* (number): Kąt w stopniach

## `replace_in_property` [E]

Znajdź i zamień tekst w polu (name lub tekstowa właściwość klasy); dry_run tylko raportuje zmiany.

- `session`* (string): Identyfikator sesji
- `targets`* (object): Cele
- `field`* (string): Pole
- `find`* (string): Szukany tekst
- `replacement`* (string): Zamiennik
- `dry_run` (boolean): Tylko podgląd zmian (domyślnie false)

## `copy_objects` [E]

Kopiuje obiekty z poddrzewami z innej sesji (source_session) do sesji docelowej.

- `session`* (string): Sesja docelowa
- `source_session`* (string): Sesja źródłowa
- `ids`* (any): Tablica id w źródle
- `parent_id` (string): Rodzic w celu
- `offset` (vec3 [x,y,z]): Przesunięcie kopii

## `bulk_remove` [E]

Usuwa wiele obiektów (atomowo).

- `session`* (string): Identyfikator sesji
- `targets`* (object): Cele
- `recursive` (boolean): Usuń poddrzewa

## `bulk_duplicate` [E]

Duplikuje wiele obiektów z przesunięciem (atomowo).

- `session`* (string): Identyfikator sesji
- `targets`* (object): Cele
- `offset` (vec3 [x,y,z]): Przesunięcie kopii

## `add_waypoint` [E]

Dodaje waypoint WayNet (nazwa musi być unikalna).

- `session`* (string): Identyfikator sesji
- `name`* (string): Unikalna nazwa, np. WP_TEST_01
- `position`* (vec3 [x,y,z]): Pozycja
- `direction` (vec3 [x,y,z]): Kierunek (domyślnie [1,0,0])
- `in_main_list` (boolean): Zapisz w liście głównej pliku (domyślnie true)

## `remove_waypoint` [E]

Usuwa waypoint; z remove_edges=true także jego krawędzie.

- `session`* (string): Identyfikator sesji
- `name`* (string): Nazwa waypointu
- `remove_edges` (boolean): Usuń także krawędzie punktu

## `set_waypoint` [E]

Zmienia pole waypointu (name, position, direction, water_depth, under_water, in_main_list).

- `session`* (string): Identyfikator sesji
- `name`* (string): Nazwa waypointu
- `field`* (string): Pole
- `value`* (any): Nowa wartość

## `connect_waypoints` [E]

Dodaje krawędź WayNet między dwoma waypointami.

- `session`* (string): Identyfikator sesji
- `a`* (string): Nazwa pierwszego punktu
- `b`* (string): Nazwa drugiego punktu

## `disconnect_waypoints` [E]

Usuwa krawędź WayNet między dwoma waypointami.

- `session`* (string): Identyfikator sesji
- `a`* (string): Nazwa pierwszego punktu
- `b`* (string): Nazwa drugiego punktu

## `convert_object` [E]

Zmienia klasę VOba (identyfikator, pozycja i poddrzewo zostają). Pola, których nowa klasa nie ma, wymagają allow_loss=true.

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator obiektu
- `type`* (string): Nowa nazwa typu VOb
- `allow_loss` (boolean): Zgoda na odrzucenie pól, których nowa klasa nie ma (domyślnie false)

## `remove_object` [E]

Usuwa obiekt (i jego poddrzewo, gdy recursive=true).

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator obiektu
- `recursive` (boolean): Usuń także obiekty podrzędne

## `duplicate_object` [E]

Duplikuje obiekt wraz z poddrzewem w tym samym rodzicu, z przesunięciem. Domyślnie nazwy kopii są takie jak źródła (dotychczasowe zachowanie).

- `session`* (string): Identyfikator sesji
- `id`* (string): Identyfikator obiektu
- `offset` (vec3 [x,y,z]): Przesunięcie kopii (domyślnie [0,0,0])
- `name_mode` (string): keep (domyślnie: nazwy bez zmian) | unique (nazwa_1, nazwa_2...) | prefix (name_prefix + nazwa) | map (name_map; niemapowane -> unique)
- `name_prefix` (string): Prefiks nazw dla name_mode=prefix
- `name_map` (object): Mapa stara nazwa -> nowa dla name_mode=map
- `remap_references` (boolean): Czy odwołania tekstowe między wezlami kopii (np. target) wskazują nowe nazwy (domyślnie false)

## `export_preview`

Szybki eksport bieżącego stanu świata (także w trakcie sesji edycji) do NOWEGO pliku dla podglądu w silniku. Bez weryfikacji i bez tabeli ID; to nie jest zapis świata.

- `session`* (string): Identyfikator sesji
- `output`* (string): Nowa ścieżka pliku .ZEN podglądu

## `save_experimental` [X]

EKSPERYMENTALNY zapis do NOWEGO pliku (przez plik tymczasowy, weryfikacja w osobnym procesie). Domyślnie wyłączony; wymaga enabled=true.

- `session`* (string): Identyfikator sesji
- `output`* (string): Nowa ścieżka pliku .ZEN
- `enabled`* (boolean): Musi być true, aby zapis został wykonany
- `backup_dir` (string): Katalog kopii zapasowej pliku źródłowego (kopia obowiązkowa; domyślnie zenbridge_backups obok pliku wynikowego)
- `format` (string): binsafe (domyślnie; BIN_SAFE jak oryginalne światy; wartości zastane zachowane), binary (format BINARY ZenKit; bez nagłówka BIN_SAFE) albo ascii (eksperymentalne; liczby zaokrąglone do 6 miejsc)
- `allow_class_loss` (boolean): Zezwól na zapis bez obiektów nieznanych klas, których nie da się zachować bajt w bajt (zmieniona struktura świata, format inny niż BIN_SAFE); obiekty nieznanych klas z pliku BIN_SAFE są zachowywane bez tej zgody. Domyślnie false
- `keep_failed` (boolean): Przy niezgodnym odczycie zachowaj plik jako <output>.verification_failed do diagnozy (domyślnie false; błąd zawiera differences_by_field i listę różnic z typem/nazwą obiektu)
- `during_edit` (boolean): Zapisz bieżący stan trwającej sesji edycji bez jej zatwierdzania; historia undo i redo zostaje. Domyślnie false (otwarta sesja edycji blokuje zapis)
- `uncompiled` (boolean): Zapisz sam świat VObów bez siatki i BSP (jak SAVE_ZEN_UC w Spacerze; plik wczytywany dalej przez geometry_open i compile_geometry). Domyślnie false
- `allow_mesh_reserialization` (boolean): Zgoda na zapis siatki/BSP w postaci niesprawdzonej w grze (zmieniona siatka w ASCII lub BINARY, świat bez skompilowanej sekcji silnika). Świat bez siatki, z niezmienioną siatką albo ze zmienionymi materiałami i UV w BIN_SAFE zapisuje się bez zgody; domyślnie false

## `script_load`

Wczytuje symbole skryptów Daedalus z jednego lub wielu plików .DAT (path albo paths; GOTHIC.DAT, PARTICLEFX.DAT, ...); pliki są dodawane do już wczytanych (ta sama ścieżka zastępuje). Tylko odczyt.

- `path` (string): Ścieżka do pliku .DAT
- `paths` (any): Tablica ścieżek .DAT (wszystkie albo żaden)

## `script_load_dir`

Wczytuje wszystkie znane pliki skryptów .DAT z katalogu (GOTHIC, PARTICLEFX, VISUALFX, FIGHT, MENU, SFX, MUSIC, CAMERA, SVM, TEXT — te, które istnieją).

- `dir`* (string): Katalog z plikami .DAT (np. _work/data/scripts/_compiled)

## `script_list`

Lista wczytanych plików skryptów (.DAT).


## `script_unload`

Zwalnia wczytane skrypty: wskazany plik (path) albo wszystkie.

- `path` (string): Plik .DAT do zwolnienia (domyślnie wszystkie)

## `script_find`

Wyszukuje symbole skryptów we wszystkich wczytanych plikach .DAT: instancje klasy (np. C_NPC, C_ITEM, C_PARTICLEFX), funkcje itd. (wymaga script_load).

- `class_name` (string): Klasa instancji, np. C_ITEM
- `type` (string): Typ symbolu: INSTANCE, FUNCTION, CLASS, ...
- `name_contains` (string): Fragment nazwy (bez wielkości liter)
- `limit` (integer): Limit (domyślnie 100, maks. 5000)
- `offset` (integer): Pominięte wyniki

## `script_instance`

Wartości pól instancji skryptu (przedmiot, NPC, efekt PFX itd.) z konstruktora w maszynie wirtualnej ZenKit; w procesie potomnym. Szuka w wczytanych .DAT (opcjonalnie dat = nazwa pliku).

- `name`* (string): Nazwa instancji, np. ITMW_1H_SWORD_01 albo FIREPFX
- `dat` (string): Nazwa lub ścieżka pliku .DAT, gdy instancja występuje w kilku

## `script_collect_spawns`

Zakładka Spawn (I04): uruchamia wskazane funkcje skryptu (np. STARTUP_NEWWORLD, INIT_*) w VM i zbiera wywołania Wld_InsertNpc/Wld_InsertItem zamiast je wykonywać, jak hak SpacerNET. Wynik: punkty (waypointy i freepointy) z listą NPC i przedmiotów. Tylko odczyt; w procesie potomnym.

- `functions`* (any): Nazwy funkcji do uruchomienia (np. ["STARTUP_NEWWORLD"])
- `session` (string): Sesja świata: punkty dostają pozycje (waypoint albo VOb o tej nazwie)
- `dat` (string): Nazwa lub ścieżka pliku .DAT (domyślnie pierwszy zawierający wszystkie funkcje)

## `script_instance_to_daedalus`

Generuje tekst instancji Daedalus (.d) z pól instancji odczytanych z VM, z opcjonalnymi nadpisaniami (overrides) — do edycji PFX/przedmiotów/NPC poza grą.

- `name`* (string): Nazwa instancji źródłowej
- `new_name` (string): Nazwa generowanej instancji (domyślnie ta sama)
- `overrides` (object): Pola do zmiany: {NAZWAPOLA: wartość}; typ musi zgadzać się z odczytanym

## `check_world_scripts`

Sprawdza referencje świata do skryptów: instancje przedmiotów/NPC, funkcje wyzwalaczy i obiektów, efekty PFX (wymaga script_load).

- `session`* (string): Identyfikator sesji
- `limit` (integer): Limit zgłoszeń (domyślnie 200)

## `check_spacer_rules`

Kontrola świata jak raport błędów Spacera II (wszystkie działające reguły Spacera: nazwy, strefy domyślne, skrzynie i klucze, dźwięki, wyzwalacze, światła, WayNet, materiały siatki). Reguły zależne od skryptów działają po script_load_dir, brakujące tekstury po asset_mount_game; not_covered mówi, co pominięto.

- `session`* (string): Identyfikator sesji
- `limit` (integer): Limit zwracanych zgłoszeń (domyślnie 300); liczby by_rule dotyczą wszystkich
- `severity` (string): Tylko ta waga: critical | warning | info
- `rules` (any): Tylko te reguły: tablica nazw, np. ["BAD_TRIGGER","SOUNDNAME"]
- `item_visuals` (boolean): Sprawdź też ITEM_NO_VISUAL: uruchamia konstruktor każdej użytej instancji przedmiotu (wolniejsze; domyślnie false)

## `compare_worlds`

Porównuje dwa światy (tylko odczyt): typy, nazwy, pozycje, WayNet, geometria.

- `path_a`* (string): Pierwszy plik .ZEN
- `path_b`* (string): Drugi plik .ZEN
