# Audyt zgodności funkcjonalnej ZenBridge ze Spacerem II

Data audytu: 2026-12-17. Odczyt drzewa roboczego (HEAD `89926ae`). Tryb: tylko odczyt; nie uruchamiano gry ani Spacera, niczego nie kompilowano, w repozytorium nic nie zmieniono.
> **Uwaga o aktualności:** tabele opisują stan z chwili audytu (commit `89926ae`). Po audycie zamknięto m.in. G-01 (domyślne wartości), G-05 (`new_world`), G-06 (jawna zgoda na utratę klas), G-08 (`find_objects`: `category`, `types`, `where`), G-19 (`container_set_items`), G-12 (`mover_key`), część G-03 (`behavior`, `mode`, `volume_type`, `targets`), część G-13 (`save_world(format)`), część G-17 (`add_object(at)`, automatyczne nazwy waypointów) i G-04 (`check_spacer_rules`, ok. 40 reguł). Wiersze A05 (`save_world uncompiled`), A13 (`compile_geometry mode=indoor`), F05 (`STATIC_LIGHT_NO_PORTAL`, zgodna z silnikiem dla wszystkich 2750 świateł statycznych NEWWORLD) i I04 (zakładka Spawn, `spawnlist_spacernet.txt`) zamknięto 2026-12-21 z dowodami w grze (zob. [API_TESTS.md](API_TESTS.md)); H16: podgląd PFX w silniku i zapis do nowego `.DAT` (`script_patch_dat`, potwierdzone w grze) są zrobione, edytor GUI ma pole „Zapisz do .DAT". H11 (`camera_frame_from_view`), H13 (kamery dialogowe: `camera_presets_import`/`export`; wymienione tam `Extern_SendNewKeyPreset` i `Extern_ResetKeysDefault` dotyczą klawiatury), B07 (`place_on_ground align_to_normal`), B11 (`add_object at`), D05 (`add_waypoint` z automatyczną nazwą i łączeniem) i C06 (`container_set_items`, reguły `CONTAINTER_ITEM` i `CONTAINER_BAD_SYMBOLS`) są zrobione; F09 nie występuje w plikach światów (kontroler nieba jest tylko w zapisach gry). Aktualny stan: [SPACER_PARITY_MATRIX.md](SPACER_PARITY_MATRIX.md). Dokument jest tylko po polsku.


## 0. Metoda, źródła i zastrzeżenia

**Źródło listy funkcji.** W repozytorium nie ma instrukcji ani kodu oryginalnego `Spacer2.exe` (jest tylko plik `game/System/Spacer2.exe`, nieuruchamiany). Rzeczywista lista funkcji edytora pochodzi z:

- `reference/SpacerNET_Union` (backend C++): 183 różne identyfikatory `Extern_*` w `Export.cpp`/`Externals.h`, `KeysManager.cpp` (67 akcji klawiszowych), `Macros.cpp`, `ErrorReport*.cpp` (55 reguł kontroli ZEN), `MultiSelectionRules.hpp` (24 filtry grupowe), `World.cpp` (zapis/kompilacja), `Spacer_Loop.cpp`.
- `reference/SpacerNET_Interface` (frontend C#): okna `MainForm`, `ObjectsWin` (zakładki: All classes, Items, Particles, Triggers, WP/FP, Search, Camera, Light, Spawn), `PropertiesWin`, `ObjTree`, `SoundWin`, `GrassWin`, `MaterialFilterForm`, `UVReporterForm`, `SearchErrorsForm`, `MacrosForm`, `VobCatalog`, `PFXEditorWin`, `SettingsMain`, `CompileWorldWin`, `CompileLightWin`.
- `reference/ZenKit/docs/engine/objects/*.md` (listy pól archiwum G2 każdej klasy; w nagłówkach powołują się na plik pomocy Spacera `spacerhilfedatei.sph`) oraz `reference/ZenKit/include/zenkit/vobs/*.hh`.
- `reference/apis/gothic-api/ZenGin/Gothic_II_Addon` (klasy silnika) i `sandbox/worlds/extracted-gothicvdfs` (klasy rzeczywiście występujące w trzech światach NK; policzone `grep -a` po plikach BIN_SAFE).

**Zastrzeżenie zasadnicze (hipoteza).** Dostępny kod to **Spacer.NET** (edytor społeczności, wg własnego README „prawie ta sama funkcjonalność co oryginalny Spacer plus dodatki"), a nie oryginalny Spacer II Piranha Bytes. Nie da się z repozytorium rozstrzygnąć, które pozycje poniżej są dodatkami Spacer.NET, a które są w oryginale. Lista jest więc nadzbiorem Spacera II (hipoteza). Pozycje wyłącznie GUI oznaczono ➖.

**Skład ZenBridge, jak ustalono z kodu (`catalog.py`, `api.py`, policzone).** 176 poleceń (zgodnie z `docs/APP.md`): 98 udostępnionych z backendu offline (47 odczytu, 12 stanu pomocniczego, 28 zmieniających świat, 11 eksportów; z ~130 poleceń `src/offline/command_api.cc`), 61 poleceń programu (session 9, objects 10, waynet_basic 7, preview 6, perception 8, geometry 18, engine_state 3) i 17 poleceń symulacji w silniku (`catalog.ENGINE`, wtyczka `src/native/plugin/zenbridge_plugin.cc`).

### Legenda statusów

- ✅ potwierdzone w grze (jest dowód w repozytorium: scenariusz, wynik lub wpis CHANGELOG)
- 🟢 testy automatyczne (offline/atrapy/syntetyczne światy), bez systematycznego dowodu w grze
- 🟡 częściowo (jest część funkcji; luka opisana)
- ⬜ brak
- ➖ nie dotyczy agenta (czysto GUI, dźwięk, ustawienia okien)

### Skróty w kolumnie „Dowód"

- **S-A** = `scripts/app/scenario.py` (Gothic II, kopia Khorinis, 54/54; CHANGELOG 2026-12-16 „integracja")
- **S-AG** = `scripts/app/scenario_agent.py` (68/68; `build/app-agent-scenario/20261217-020307/result.json`, sprawdzone: 68 kontroli, 0 niepowodzeń)
- **S-G** = `scripts/app/scenario_geometry.py` (części oldworld, house, uncompiled, edits, materials, occluder: 76/76; newworld i addonworld: 34/34; CHANGELOG 2026-12-16 i 2026-12-17)
- **N:Nazwa** = `scripts/native/Invoke-Nazwa.ps1` — test w grze na poziomie wtyczki (nie przez API programu)
- **T-OFF "..."** = `tests/offline/offline_tests.cc`, `TEST_CASE` o tej nazwie (świat syntetyczny; nie dowód w grze)
- **T-APP** = `tests/app/test_zenbridge_app.py` / `test_real_offline.py` (atrapy backendów lub syntetyczny świat)
- **CL data** = wpis w `CHANGELOG.md`; **KL** = `docs/KNOWN_LIMITATIONS.md`; **PS** = `docs/PROJECT_STATUS.md`

---

## 1. Lista funkcji Spacera i stan w ZenBridge (143 pozycje)

Kolumny: ID | funkcja Spacera (źródło) | polecenie ZenBridge | status | dowód | luka.

### A. Świat i pliki

| ID | Funkcja Spacera (źródło) | Polecenie ZenBridge | St. | Dowód | Luka |
|---|---|---|---|---|---|
| A01 | Otwarcie ZEN (`Extern_LoadWorld`) | `open_world` | ✅ | S-A (reopened_*, engine_loads_the_saved_world); CL 2026-12-16 (5 cykli edycja–zapis–otwarcie po 19/19: NEWWORLD×3, OLDWORLD, ADDONWORLD) | brak wyboru wariantu; świat z klasą nieznaną ZenKit otwiera się, ale potem nie da się go zapisać ani obejrzeć w silniku (zob. G-02) |
| A02 | Otwarcie ZEN nieskompilowanego (tylko VOby, `LOAD_ZEN_UC`) | `open_world` | ✅ | S-G part_uncompiled (`uncompiled_opens_without_mesh`, `uncompiled_gothic_opens_saved_world`); łatka ZenKit 0012 | — |
| A03 | Zapis ZEN binarny skompilowany (`SAVE_ZEN_BIN`) | `save_world` (BIN_SAFE, kopia zapasowa, weryfikacja odczytem) | ✅ | S-A (`save_verified`, `engine_loads_the_saved_world`); T-APP `test_save_*`; CL 2026-12-16 | zapis „eksperymentalny" (KL); tylko nowa nazwa w `saves/`; format zawsze BIN_SAFE; zapis odmawia przy nieznanych klasach/polach (A01) |
| A04 | Zapis ZEN ASCII (`SAVE_ZEN`) | tylko backend offline `save_experimental(format=ascii)` — wyłączony z API | 🟡 | T-OFF "ASCII ZEN variant round-trips (with ZenKit patch 0004)"; CL 2026-12-16 (ZB-13: OLDWORLD 0 różnic) | `save_world` nie ma parametru formatu (twardo `binsafe`, `core.py:save_world`) |
| A05 | Zapis „same VOby" bez siatki (`SAVE_ZEN_UC`) | brak | ⬜ | — (świat skompilowany nie traci MeshAndBsp w żadnym poleceniu) | brak zapisu nieskompilowanego ze świata skompilowanego (wygodne do pracy z oryginalnym Spacerem) |
| A06 | Nowy/pusty świat (`Extern_ResetWorld`) | brak (obejście: ręcznie zapisany pusty ZEN, tak robi S-G `UNCOMPILED_WORLD`) | ⬜ | S-G part_uncompiled (stub ASCII zapisany skryptem) | brak `new_world` — agent musi znać format ZEN |
| A07 | Otwarcie/scalenie siatki 3DS (`Extern_LoadMesh`, `Extern_MergeMesh`) | `geometry_open(empty)` + `geometry_import_obj` + `compile_geometry` | 🟡 | S-G (house, uncompiled, edits); T-APP `test_obj_round_trip` | tylko OBJ (ZenBridge zapisuje 3DS dla silnika, ale go nie czyta, `geometry.py`); ściany muszą być płaskie i wypukłe; kompilacja wymaga otwartego świata; poziomy LOD pominięte (KL) |
| A08 | Scalenie ZEN (`Extern_MergeZen`) | `copy_from_world`, `import_prefab` | 🟢 | T-OFF "references, safe rename, reparent, grouping, group rotation, replace and cross-world copy"; T-APP | wymaga listy `ids`; WayNet z innego świata tylko przez `waynet_export`/`waynet_import` (JSON) |
| A09 | Zapis siatki (`Extern_SaveMesh`) | `export_mesh_obj`, `geometry_export_obj` | 🟢 | T-OFF "stage 9: export_mesh_obj writes a new OBJ file…", "export: the OBJ references an MTL file…" | OBJ zamiast 3DS; eksport 3DS silnika wyłączony (`export_bsp_3ds` kończy się awarią, `catalog.py`) |
| A10 | Zapis drzewa VOb / prefabu (`Extern_SaveVobTree`) | `export_prefab`, `export_region_prefab` | ✅ | S-AG `prefab_round_trip` (dane); N:PrefabFunctionalTest + PS B9 (korzeń i zasięg w silniku); macierz #24 (prefab światła po zapisie w grze) | wymaga `enabled=true` (eksperymentalne) |
| A11 | Wstawienie drzewa VOb (`Extern_OpenVobTree`, globalnie/przy kamerze) | `import_prefab` (offset, rodzic, prefiks nazw) | ✅ | jw. | brak opcji „przy kamerze" (offset ręczny) |
| A12 | Kompilacja świata outdoor (`Extern_CompileWorld`) | `compile_geometry` | ✅ | S-G: OLDWORLD 38/38 sektorów, NEWWORLD 154/154, ADDONWORLD 74/74, dom od zera; CL 2026-12-16/17 | NEWWORLD ok. 40–50 min na komputerze deweloperskim (KL); degeneraty poligonów odrzucane |
| A13 | Kompilacja świata indoor (okno `CompileWorldWin`) | `compile_geometry(mode=indoor)` | 🟡 | tylko schemat parametru; brak wystąpienia `indoor` w `scenario_geometry.py` ani `tests/app` | brak dowodu działania |
| A14 | Kompilacja światła: vertex/low/mid/high (`Extern_ComplileLight`) | `compile_lighting`, `compile_geometry(lighting)` | ✅ | S-G house (zmiana koloru światła po przeliczeniu); N:CompileWorldTest (hi, CL 2026-12-14 D3) | oświetlenie przeliczone ≠ oryginał piksel w piksel (ADDONWORLD jaśniejszy, KL) |
| A15 | Kompilacja światła w promieniu wokół kamery (`CompileLightWin`: region, `DoCompileLight(type, radius)` → `GenerateStaticWorldLighting(mode, bbox)`, `World.cpp`) | brak | ⬜ | — | zawsze cały świat (NEWWORLD ok. godziny) |
| A16 | Informacje o świecie (`Extern_GetPolysCount`, `IsWorldCompiled`, `IsWorldLoaded`, licznik VOb/WP) | `status`, `world_summary`, `geometry_summary`, `bsp_summary`, `waynet_summary` | 🟢 | T-OFF "open synthetic world: counts, hierarchy and waynet"; T-APP | — |
| A17 | Autozapis, ostatnie pliki, pytanie przy wyjściu (SettingsMain) | — (kopia robocza + dziennik poleceń, odtwarzanie po awarii) | ➖ | T-APP `test_replay_*`, S-A (zabicie backendu) | — |

### B. Zaznaczanie, transformacje, hierarchia, wyszukiwanie

| ID | Funkcja Spacera | Polecenie ZenBridge | St. | Dowód | Luka |
|---|---|---|---|---|---|
| B01 | Wskazanie VOb myszą (`Extern_SelectVob/SelectVobSync`) | `pick`, `observe` | ✅ | S-AG `pick_inside_bbox_returns_the_same_id`, `observe_lists_the_object_with_its_id` | na Khorinis 59/23 288 obiektów bez jednoznacznego odpowiednika w silniku (`id: null`, KL) |
| B02 | Tryb zaznaczania poligonów (`Extern_SelectMat`, `OnExitPolySelectMod`, przycisk „Polygon select") | `pick` (geometria: punkt, normalna, materiał), `get_polygon`, `find_polygons` | 🟢 | T-OFF "polygon material search and reassignment with undo"; pick geometrii: CL 2026-12-13 „etap 3" (poziom wtyczki) | nieustalone, czy `pick` na geometrii jest w teście API (S-AG sprawdza obiekt); brak zaznaczania prostokątem |
| B03 | Przesuwanie VOb (`VOB_TRANS_*`, myszą) | `move_object`, `bulk_move` | ✅ | S-A `move_object`, `engine_position_matches`; S-AG `live_position_matches_data` | — |
| B04 | Obrót VOb (`VOB_ROT_*`, reset osi, do góry nogami) | `rotate_object`, `set_property rotation`, `add_object yaw/rotation` | ✅ | S-A `engine_rotation_matches`; CL 2026-12-13 (różnica 0 względem `trafoOSToWSRot`) | brak gotowych „reset osi"/„do góry nogami" (agent podaje macierz) |
| B05 | Zaznaczenie grupowe: 24 filtry, przez ściany, przesuw/obrót grupy (`Extern_ChangeMultiSelection`, `MoveSelectedVobs`, `RotateSelectedVobs`, `UndoSelectionMove`) | `select`, `bulk_move`, `rotate_group`, `bulk_set_property`, `find_in_box` | 🟡 | T-OFF "selections and bulk operations are atomic", "references, … group rotation …"; S-AG `selection`, `bulk_move_is_one_undo_step` | filtry kategorii Spacera (Mobs, Lights, Sounds, Triggers, Zones, Invisible, Decals, Particles, OnlyZCVob …) nie istnieją; `select.query` zna tylko name/type/visual |
| B06 | Opuszczenie na podłoże (`VOB_FLOOR`, `SetOnFloor`) | `place_on_ground` | 🟢 | T-OFF "raycast, overlaps, placement and place_on_ground" | tylko Y; bez wariantu „ignoruj bbox" |
| B07 | Wyrównanie do normalnej podłoża (`VOB_ALIGN_TO_GROUND`) | `scatter_objects`/`populate_region` (`align_to_normal`), `evaluate_placement` (nachylenie) | 🟡 | T-OFF "stage 9: scatter_objects places on the surface…" | brak dla pojedynczego obiektu |
| B08 | Kopiuj/wytnij/wklej (`VOB_COPY/CUT/INSERT`) | `duplicate_object`, `bulk_duplicate`, `copy_from_world`, `import_prefab` | 🟢 | T-OFF "add, remove with children guard, duplicate subtree", "duplicate_object naming modes and reference remapping…" | — |
| B09 | Usunięcie VOb (`Extern_RemoveVob`, `VOB_DELETE`) | `delete_object`, `bulk_remove` | ✅ | S-A `engine_no_longer_has_deleted_object` | — |
| B10 | Cofnij/ponów, przywróć pozycję (`ActionRestore`, `VOB_RESTORE_POS`, `MULTI_UNDO`) | `undo`, `redo` | ✅ | S-A (`undo_*`, `redo_restores_all`); N:UndoRedoEngineTest; CL 2026-12-16 | historia zerowana przy `save_world`; jedno cofnięcie = rewizja, nie operacja na pojedynczym obiekcie |
| B11 | Wstawienie przy kamerze (`VOB_NEAR_CAM`, F2) | `add_object` + pozycja z `observe`/`pick` | 🟡 | S-AG (5 beczek postawionych wg `evaluate_placement`) | brak parametru `at_camera`/`at_pixel` |
| B12 | Zmiana rodzica, rodzic globalny, zerowy rodzic (`Extern_ChangeVobParent`, `MakeGlobalParent`, `RemoveAsParent`, `VOB_SET_ZERO_PARENT`) | `reparent_object`, `group_objects`, `add_object(parent_id)` | ✅ | CL 2026-12-14 „zmiana rodzica po zapisie i ponownym otwarciu"; PS B9 (pojedyncze dziecko w silniku); T-OFF "references, safe rename, reparent, grouping…" | brak `bulk_reparent`; głębokie poddrzewa nietestowane w grze (PS) |
| B13 | Drzewo hierarchii VOb (`ObjTree`, sortowanie) | `list_children`, `get_hierarchy` | 🟢 | T-OFF "open synthetic world: counts, hierarchy and waynet"; T-APP | — |
| B14 | Wyszukiwanie VOb po klasie/polach/regex/promieniu/dzieciach (`Extern_SearchVobs`, `AddSearchEntry`) | `find_objects`, `find_near`, `find_in_box`, `surroundings` | 🟡 | T-OFF "find_vobs filters by name, type and visual", "spatial queries: near, box, surroundings" | brak szukania po wartości pola klasy (np. `target`, `range`, `contents`), regex, „klasy pochodne", „ma dzieci", „oCItem w kontenerze" |
| B15 | Konwersja klasy VOb (`Extern_GetConvertSubClasses`, `AddConvertVob`) | brak | ⬜ | — | tylko ręcznie: `add_object` + kopiowanie pól |
| B16 | Zmiana nazw: pusta/jedna/z numeracją (`RenameForm`, `Extern_SetRenameOptions`) | `rename_object` (z aktualizacją odwołań), `bulk_set_property name`, `replace_in_property` | 🟢 | T-OFF "references, safe rename…", ZB-04 | brak numeracji seryjnej |
| B17 | Kontrola nazw: unikalność, spacje, znaki (`Extern_CheckUniqueNameExist`, `VobNameExist`; reguły NOT_UNIQ_NAME, NAME_SPACE, BAD_NAME_SYMBOLS) | `validate_world` (puste nazwy), `diagnose_world` (`duplicate_vob`) | 🟡 | T-OFF "stage 9: diagnose_world proposes fixes…" | wykrywa tylko identyczne duplikaty (typ+nazwa+wizualizacja+pozycja), nie unikalność nazw |
| B18 | Źródła wyzwalacza / powiązania (`Extern_CollectTriggerSources`) | `find_references`, `dependency_graph` | 🟢 | T-OFF "stage 10: dependency_graph links triggers, movers and code masters by name…" | — |
| B19 | BBox: odczyt/zapis/narzędzie (`Extern_GetBBox/SetBBox`, `TOOL_BBOX_*`) | `set_property bbox`, `get_object`, `measure_object` | 🟢 | T-OFF "bbox editing: validation, undo and verified save", ZB-05 | nowy VOb ma bbox zerowy (ZenKit); dla stref/wyzwalaczy agent musi go ustawić jawnie |
| B20 | Porównanie przed/po zastosowaniu (`Extern_CompareVobsPrepare/After`) | `compare_with`, `compare_worlds`, `changes`, `changeset_*` | 🟢 | T-OFF "compare_worlds reports differences…", "stage 11: changeset A->B round-trips…" | — |
| B21 | Ulubione/katalog VOb (`VobCatalog`, szybki dostęp, `vobcatalog_spacernet.txt`) | prefaby + `asset_list` | 🟡 | zob. A10, K06 | brak importu pliku katalogu; w dużej mierze GUI |
| B22 | Filtr pickowania i podświetlenie typów (`Extern_SetVobPickFilter`, `VobTypeHighlight`) | — | ➖ | — | `pick` nie ma filtra klas (drobna luka) |

### C. Właściwości VOb

| ID | Funkcja Spacera | Polecenie ZenBridge | St. | Dowód | Luka |
|---|---|---|---|---|---|
| C01 | Lista pól klasy (`Extern_GetClassFields`, okno Properties z archiwum ASCII_PROPS silnika) | `list_properties` | 🟢 | T-OFF "class properties: list, set, validate, undo" | rejestr ręczny (`class_properties.cc`), nie odzwierciedla archiwum silnika; pokrycie: sekcja 2 |
| C02 | Wspólne pola `zCVob` | `set_property` (name, preset_name, visual, show_visual, cd_static, cd_dynamic, vob_static, position, rotation, bbox) | 🟡 | T-OFF "set_property, move, rotate and commit…"; S-A | 10 z 17 pól; brak: `visualCamAlign`, `visualAniMode`, `visualAniModeStrength`, `vobFarClipZScale`, `dynShadow`, `zbias`, `isAmbient` |
| C03 | Pola specyficzne klasy | `set_property`, `add_object(properties)` | 🟡 | T-OFF "type-specific properties of created classes survive save and reload", "specialised VOb properties can be set and survive a verified save", "extended class properties…" | tabela w sekcji 2: brak m.in. `zCTriggerList` (cele), `zCMover.moverBehavior`, `zCVobSound.sndMode/sndVolType`, `oCMOB.soundMaterial`, pola `oCNpc` |
| C04 | Zastosuj/przywróć wartość (`Extern_ApplyProps`, „Old value") | `set_property` + `undo` | 🟢 | T-OFF "class properties: list, set, validate, undo" | — |
| C05 | Widżety wartości: wybór koloru, pliku, kontenera, bbox (`PropertiesWin`) | kolor jako `[r,g,b,a]`, nazwa pliku jako tekst | ➖ | — | — |
| C06 | Edycja zawartości kontenera (zakładka Container, oCItem+liczba) | `set_property contents` (tekst `INSTANCJA:ILOŚĆ,...`) | 🟡 | T-OFF "type-specific properties…" (pole `contents`) | brak pomocnika i sprawdzenia, czy instancje istnieją (reguły CONTAINTER_ITEM, SPACES_CONTAINER, CONTAINER_BAD_SYMBOLS) |
| C07 | Właściwości dekala (zCDecal: wymiar, offset, dwustronność, alphaFunc, texAniFPS, alphaWeight, ignoreDayLight) | `add_object visual=*.TGA` tworzy dekal z wartościami domyślnymi | ⬜ | `world_session.cc:1695` (tworzenie); brak pól w rejestrze | brak edycji jakiegokolwiek pola dekala (ZenKit `VisualDecal` je ma) |
| C08 | Przypisanie wizualizacji, podgląd modelu (`ObjectsWin`: All classes, `RenderItem`) | `set_property visual`, `add_object visual`, `asset_list`, `preview_model` | ✅ | CL 2026-12-14 „model wizualny przy tworzeniu VOba" (zapis → silnik zgłasza ten sam model); S-AG `preview_model_renders` | rozszerzenie wizualizacji determinuje klasę wizualizacji (T-OFF "visual classes follow the extension…") |
| C09 | Tworzenie przedmiotu z listy skryptowej (`Extern_CreateItem`, zakładka Items) | `script_find(C_ITEM)`, `script_instance`, `add_object oCItem(instance)` | 🟢 | T-OFF "stage 8: Daedalus symbol catalog from a .DAT file…", "script_instance runs an instance constructor…" | w grze sprawdzono tylko wczytanie oCItem z oryginalnych światów, nie wczytanie dodanego |

### D. WayNet i freepointy

| ID | Funkcja Spacera | Polecenie ZenBridge | St. | Dowód | Luka |
|---|---|---|---|---|---|
| D01 | Tworzenie waypointa (`Extern_CreateWaypoint`) | `add_waypoint` | ✅ | S-A `waypoint_added_and_connected`, `engine_has_new_waypoint`; N:Stage3CycleTest | silnik koryguje wysokość do podłoża+50 (KL) |
| D02 | Łączenie/rozłączanie (`Extern_ConnectWP/DisconnectWP`) | `connect_waypoints`, `disconnect_waypoints` | ✅ | S-A; N:WayNetTest; CL 2026-12-14 „połączenie WayNetu" | — |
| D03 | Usunięcie waypointa | `remove_waypoint` | 🟢 | T-OFF "waynet editing: add, connect, rename, remove, rollback and save round trip" | brak osobnego dowodu usunięcia w grze |
| D04 | Przesunięcie/edycja pól waypointa (`name`, `position`, `direction`, `water_depth`, `under_water`, `in_main_list`) | `set_waypoint` | ✅ | N:WaypointMoveTest; CL 2026-12-14 „wysokość waypointów" | — |
| D05 | Automatyczne nazwy WP/FP, „połącz od razu" (`GetNextWayPointName`, `GetNextFreePointName`) | brak (`rename_waypoints_prefix`, `nearest_waypoints` + `connect_waypoints`) | 🟡 | T-OFF "waynet helpers: prefix rename, merge, close points" | brak `auto_name`/`connect_to_nearest` |
| D06 | Tworzenie freepointa (`Extern_CreateFreePoint`, „floor the freepoint") | `add_object zCVobSpot` + `place_on_ground` | 🟢 | T-OFF "freepoints are zCVobSpot objects and the report states the verdict" | brak testu wczytania dodanego freepointu w grze |
| D07 | Lista/raport freepointów | `list_freepoints`, `freepoint_report` | 🟢 | j.w. | — |
| D08 | Analiza WayNet (`Extern_AnalyseWaynet`) | `waynet_analysis`, `validate_world`, `diagnose_world` | 🟢 | T-OFF "waynet analysis, nearest, path, reachability, export and import", "validation reports waynet problems" | — |
| D09 | (ponad Spacera) ścieżki, osiągalność, sugestie | `waypoint_path`, `waypoint_reachable`, `navigation_analysis`, `suggest_waypoints`, `merge_waypoints` | 🟢 | T-OFF stage 10 `navigation_analysis…suggest_waypoints` | — |
| D10 | Eksport/import WayNet | `waynet_export`, `waynet_import` | 🟢 | T-OFF "waynet analysis, … export and import" | format własny `zenbridge-waynet-1` |
| D11 | Reguły WayNet raportu błędów: brak WP `TOT`, WP z dziećmi, WP nie w liście WayNet | `diagnose_world` (`isolated_waypoint`, `close_waypoints`, `waynet_self_edge`) | 🟡 | T-OFF "stage 11: a pre-existing WayNet self-edge is a warning…" | brak reguł `WP_NO_TOT`, `WP_HAS_CHILDREN`, `WP_NOT_IN_WAYNET` |

### E. Geometria, materiały, portale

| ID | Funkcja Spacera | Polecenie ZenBridge | St. | Dowód | Luka |
|---|---|---|---|---|---|
| E01 | Lista i edycja materiałów świata (`MatManager`, `Extern_FillMat*`) | `list_materials`, `set_material` | 🟡 | T-OFF "material editing validates input, supports undo and is covered by the fingerprint" | edytowalne: name, texture, detail_object, color, smooth_angle, texture_anim_fps, 5 flag; brak m.in. grupy materiału, skali tekstury, alphaFunc, mapowania; edycja siatki skompilowanej blokowana w zapisie (KL) — droga: `geometry_set_material` |
| E02 | Właściwości materiału przy kompilacji | `geometry_set_material(properties)` | ✅ | S-G part_materials (13/13: bez kolizji przepuszcza postać, `dont_collapse`, kąt wygładzania, FPS; przeżywają rekompilację i zapis) | 7 z 11 pól (bez `detail_object`, `name`, `color`; koloru nie da się nadać, KL) |
| E03 | Grupa materiału (dźwięk kroków/uderzeń; `matGroup`) | brak (grupa tylko odczytywana: `list_materials.group`) | ⬜ | `world_session.cc:1306`, `1909–1929` | brak ustawienia grupy materiału |
| E04 | Nowy materiał (`Extern_Filter_CreateNewMaterial`) | `geometry_set_material(material=NOWY, texture=…)` | ✅ | S-G (nowe materiały w domu i świecie nieskompilowanym); T-APP `test_special_materials_have_no_texture` | nazwy 255 znaków (poprawka CL 2026-12-17) |
| E05 | Filtry i grupy materiałów (`MaterialFilterForm`, `.pml`, `matlib.ini`) | — | ➖ | — | porządkowanie GUI; brak importu `.pml` |
| E06 | Przypisanie materiału wybranym poligonom | `geometry_set_material`, `set_polygon_material` (offline), `find_polygons` | ✅ | S-G part_edits/materials (rekompilacja po zmianie materiału); T-OFF "polygon material assignment survives a verified save" | `set_polygon_material` na siatce skompilowanej sprawdzone w grze (`scenario_mesh_edits.py`); materiały portali i sektorów tylko przez warsztat |
| E07 | Edycja UV (`MatManager_UV`, `Extern_SetUV_Settings`) | `geometry_set_uv`, `set_polygon_uv`, `transform_uv` | ✅ | S-G part_edits (UV); T-OFF "UV editing: set, transform, undo and verified save" | brak narzędzi dopasowania UV na poziomie Spacera |
| E08 | Wyszukiwanie błędnych UV (`Extern_UV_FindErrors`, `UVReporterForm`: kąt, min/max pole) | `uv_analysis`, `geometry_analysis` | 🟡 | T-OFF "uv analysis flags non-finite, extreme and identical UVs" | inne kryteria niż Spacera (kąt zniekształcenia, pole UV) |
| E09 | Przesuwanie/obrót/skala poligonów i wierzchołków | `geometry_transform`, `geometry_move_vertices` | ✅ | S-G part_edits | (ponad Spacera) |
| E10 | Dodanie geometrii (w Spacerze: import 3DS) | `geometry_add_box`, `geometry_add_faces`, `geometry_import_obj` | ✅ | S-G house (dom od zera: 2 sektory, portale, światła, przejście postaci) | — |
| E11 | Usunięcie poligonów | `geometry_remove` | ✅ | S-G part_edits | — |
| E12 | Portale `P:`, `PN:`, `PI:` i sektory | `geometry_add_portal`, `compile_geometry`, `bsp_summary` | ✅ | S-G house, uncompiled (sektory ROOM1–4); KL (semantyka PN/PI ustalona po wyniku kompilatora) | brak wzorca PN/PI w oryginalnych światach |
| E13 | `GHOSTOCCLUDER` | materiał `GHOSTOCCLUDER` w warsztacie | ✅ | S-G part_occluder (7/7) | ile wycinają same portale — niemierzone (KL) |
| E14 | Raycast/info o poligonie | `raycast`, `get_polygon`, `pick` | 🟢 | T-OFF "raycast grid index agrees with the exhaustive scan"; S-AG `pick_*` | — |
| E15 | Raport błędów siatki (reguły MESH_MAT_*, MAT_NOT_UNIQ_MAT) | `geometry_validate` (tylko warsztat), `geometry_analysis`, `check_world_assets` (tylko wizualizacje VOb) | 🟡 | T-APP `test_validation_names_what_would_break_the_compile` | `check_world_assets` nie sprawdza tekstur materiałów świata ani plików `-C.TEX`; brak reguł nazw/kolizji materiałów |
| E16 | Informacje o BSP/sektorach/lightmapach (`Extern_GetPolysCount`, „portals info") | `bsp_summary`, `geometry_summary`, `get_polygon` (flagi, lightmapa) | 🟢 | S-G (sektory); T-OFF "geometry analysis computes areas and flags broken polygons" | — |

### F. Światła, kompilacja, czas i pogoda

| ID | Funkcja Spacera | Polecenie ZenBridge | St. | Dowód | Luka |
|---|---|---|---|---|---|
| F01 | Utworzenie światła statycznego/dynamicznego (`Extern_Light_CreateVob`) | `add_object zCVobLight` + `set_property` | ✅ | S-G house (czerwone, niebieskie, zewnętrzne; kompilacja i zrzut); CL 2026-12-14 C3 (`zCVobLight` wczytany przez silnik) | domyślne wartości ZenKit ≠ silnik (`light_type`=SPOT, `range`=0, `on`=false; w S-G ustawiane jawnie) — zob. G-01 |
| F02 | Pola światła: zasięg, kolor, typ, jakość, stożek, animacje zasięgu/koloru, `canMove`, lensflare | `set_property` (16/16 pól) | 🟢 | T-OFF "class properties: list, set, validate, undo", "specialised VOb properties…"; S-G (range, colour, type, is_static) | w grze sprawdzone kolor/zasięg/typ/statyczność; animacje nie |
| F03 | Presety świateł: tworzenie, zmiana, usuwanie, zapis, zastosowanie na VObach, aktualizacja z VOb (`Extern_Light_*`, 12 funkcji) | `light_preset_create/set/delete/from_vob/apply`, `light_presets`, `light_presets_import/export` | 🟢 | T-OFF "light presets: library, apply to users, undo, export/import and verified save"; macierz #13 | biblioteka własna ZenBridge (JSON `zenbridge-light-presets-1`), nie plik silnika `LIGHTPRESETS.ZEN` (zob. sekcja 4) |
| F04 | Przełączenie światła (`turnedOn`) | `set_property on` | 🟡 | CL 2026-12-13/14 (B1): flaga dociera do silnika (archiwum), efektu na obrazie nie wykryto (próg ok. 1 poziom jasności) | brak potwierdzenia wizualnego |
| F05 | Ostrzeżenia o światłach (LIGHT_CLOSE_TOGETHER, LIGHT_DYNCOLL, STATIC_LIGHT_NO_PORTAL) | `diagnose_world` (tylko `light_zero_range`) | ⬜ | `world_session.cc:diagnose` | brak trzech reguł Spacera |
| F06 | Czas doby: presety, ustawienie godziny (`Extern_SetTime`, menu Day time) | brak (tylko `engine_world_time`: zatrzymanie/wznowienie zegara) | ⬜ | `catalog.py` ENGINE `engine_world_time`; `zenbridge_plugin.cc` (`freeze_world`) | brak `set_time`; agent nie obejrzy sceny o innej porze (strefy mgły, sky) |
| F07 | Zatrzymanie czasu (`Extern_FreezeTime`) | `engine_world_time(frozen)` | ✅ | N:FurnishShot (CL 2026-12-14: `freeze_world on` przed zrzutem), S-G (`engine_world_time`); APP.md: podgląd startuje z zatrzymanym zegarem | — |
| F08 | Deszcz (`Extern_ChangeRain`, menu Rain) | brak | ⬜ | `grep rain` we wtyczce: brak | brak |
| F09 | Kontroler nieba świata (`zCSkyControler_Outdoor`) | brak (ZenKit czyta `sky_controller`, nie edytowany) | ⬜ | — | niska wartość |
| F10 | Lens flare (zCVobLensFlare, `lensflareFX`) | `set_property fx / lensflare_fx` | 🟢 | T-OFF "class properties…" | lista efektów (`Lensflare.zen`) niedostępna |
| F11 | Tryb dynamiczny „Instant compile" po edycji światła (`checkBoxLightVobInstantCompile`) | `compile_lighting` jawnie | 🟡 | S-G | brak kompilacji regionalnej (A15) |

### G. Strefy, dźwięk, muzyka

| ID | Funkcja Spacera | Polecenie ZenBridge | St. | Dowód | Luka |
|---|---|---|---|---|---|
| G01 | `zCVobSound` — tworzenie i pola | `add_object zCVobSound`, `set_property` (9 z 11 pól) | 🟡 | CL 2026-12-14 C3 (klasa wczytana przez silnik); CL 2026-12-13 B5 (dźwięk gra w zasięgu gracza: `OW_WINDCAVE3`); T-OFF "type-specific properties…" | brak `sndMode` (pętla/jednorazowy/losowy), `sndVolType`; B11 otwarte: silnik nie czyta `sndRadius`/`sndVolume` z pliku dla `OW_CROW` (2500/100 zamiast 3000/80) |
| G02 | `zCVobSoundDaytime` | `set_property start_time/end_time/sound_name2` | 🟢 | T-OFF "specialised VOb properties…" | brak kontroli czasu (reguły SOUNDNAMEDAYTIME_*) |
| G03 | Lista dźwięków z `SFX.DAT`, szukanie regex (`SoundWin`); reguły SOUNDNAME_NOINST | `script_load_dir`, `script_find(C_SFX)`, `script_instance` | 🟡 | T-OFF "stage 8: Daedalus symbol catalog…" | `check_world_scripts` nie sprawdza `sound_name`, `sound_name2`, `sfx_*` movera |
| G04 | Odtwarzanie dźwięku/muzyki, głośność, wyciszenie (`Extern_PlaySound`, `PlayMusic`, `StopAllSounds`) | — | ➖ | — | audio nie dotyczy agenta; `engine_sound_state` daje stan |
| G05 | Strefy muzyczne `oCZoneMusic` + `Default` | `set_property enabled/priority/ellipsoid/reverb/volume/loop` (6/6) | 🟢 | T-OFF "extended class properties…"; PS B10 (wartości zgodne w silniku) | efekt (muzyka) niesprawdzony |
| G06 | Strefy mgły `zCZoneZFog` + `Default` | `set_property range_center/inner_range_percentage/color/fade_out_sky/override_color` (5/5) | 🟢 | T-OFF "extended class properties…"; PS B10 (`fogRangeCenter` w silniku; zmiana jasności kadru 4,7 poziomu — kierunek niewyjaśniony) | semantyka `range_center` nieustalona |
| G07 | Strefy dalekiej płaszczyzny `zCZoneVobFarPlane` + `Default` | `set_property vob_far_plane_z/inner_range_percentage` (2/2) | 🟢 | PS B10 | efekt na obraz nieoceniany |
| G08 | Reguły stref: dokładnie po jednej `*Default` (FOG/VOB/MUSIC_ZONES), `zCVobStartpoint` 0–1; strefa pogłosu `zCZoneReverb` | brak reguł; `zCZoneReverb` nieznana ZenKit | ⬜ | `ErrorReport*.cpp`; ZenKit `Archive.cc` (mapa klas) | zob. K03 i sekcja 3 |

### H. Triggery, movery, kamery, efekty cząsteczkowe

| ID | Funkcja Spacera | Polecenie ZenBridge | St. | Dowód | Luka |
|---|---|---|---|---|---|
| H01 | `zCTrigger`/`zCTriggerBase`: cele i zachowanie | `set_property target, start_enabled, send_untrigger, react_to_*, respond_to_*, vob_target, max_activation_count, retrigger_delay_sec, damage_threshold, fire_delay_sec` (14/14) | ✅ | N:TriggerFunctionalTest + CL 2026-12-13 (B2: licznik 1→0, blokada ponownej aktywacji, sygnał do celu); CL 2026-12-14 „Points45" (fire_delay_sec 2,75 i retrigger 4,5 zgodne w silniku) | domyślne wartości nowo utworzonego `zCTrigger` to zera ZenKit (reaguje na nic) — zob. G-01 |
| H02 | `zCTriggerList`: tryb listy i cele z opóźnieniami | brak (dziedziczone tylko `target`) | ⬜ | `class_properties.cc` — brak `VTriggerList::targets`/`mode` | brak edycji celów listy; ZenKit `VTriggerList` ma `mode`, `targets[name, delay]` |
| H03 | `oCTriggerScript`, `oCTriggerChangeLevel`, `zCTriggerWorldStart`, `zCTriggerUntouch`, `oCCSTrigger` | `set_property function / level_name, start_vob / target, fire_once / target` | 🟢 | T-OFF "specialised VOb properties can be set…" | brak weryfikacji w grze |
| H04 | `zCMover` — pola | `set_property` (touch_blocker_damage, stay_open_time_sec, locked, auto_link, auto_rotate, speed, speed_mode, lerp_mode, 8× sfx, keyframes) | 🟡 | T-OFF "mover keyframes: validation and verified save round trip"; PS (ZenKit pomija `speed/lerp/speedType` przy braku klatek) | brak `moverBehavior` (toggle/otwarcie na czas/pętla); domyślnie `locked=true` (ZenKit) vs `FALSE` (silnik) |
| H05 | Klucze movera: dodaj/wstaw przed-po-nadpisz/usuń/skocz/ustaw VOb na kluczu (zakładka Triggers: `Extern_InsertPosKeyAtIndex`, `SetMoverToKey`, `RemoveAllMoverKeys*`) | `set_property keyframes` (cała tablica pozycja+kwaternion) | 🟡 | T-OFF "mover keyframes follow rotate, set_property, duplicate, group rotate, prefab and copy"; CL 2026-12-16 (klatki podążają za przesunięciem) | brak poleceń na pojedynczym kluczu i „zapisz bieżącą pozę VOb jako klucz" |
| H06 | Uruchomienie i odczyt ruchu movera | `engine_mover_trigger`, `engine_mover_state` | ✅ | S-AG `mover_state`, `mover_trigger`; N:MoverFunctionalTest (CL 2026-12-13 B3: 2→1→0, klatka 0→1) | — |
| H07 | Wyzwolenie triggera w grze (`Extern_SendTrigger`) | `engine_trigger_fire`, `engine_trigger_state` | ✅ | N:TriggerFunctionalTest (CL 2026-12-13); T-APP `test_engine_command_*` (atrapa) | przez API tylko test na atrapie; w grze na poziomie wtyczki |
| H08 | Filtr wiadomości, mistrz kodu, kontroler movera, obrażenia od dotyku, trzęsienie ziemi | `set_property` (`on_trigger`, `slaves`, `message`, `key`, `damage`, `radius`, `amplitude`, …) | 🟢 | T-OFF "extended class properties: filters, code masters, earthquake, fog, NPC, with verified save" | — |
| H09 | Obiekty interaktywne: stan, użycie (`oCMobInter` i pochodne) | `engine_mob_state`, `engine_mob_set_state` | ✅ | N:MobFunctionalTest (koło `MOBNAME_WHEEL`, NEWWORLD; CL 2026-12-13) | nie potwierdzono użycia przez NPC (B6); skrypt `on_state_change` nie wymuszony |
| H10 | Kamera fabularna `zCCSCamera`: tworzenie, klucze pozycji/celu | `add_object zCCSCamera`, `set_property position_frames/target_frames`, `camera_add_frame/remove_frame` | 🟢 | T-OFF "cutscene cameras: properties, key frames, undo and verified save" | — |
| H11 | Wstawienie klucza kamery z bieżącego widoku (`Extern_InsertNewCamera/SplineKey/TargetKey`) | brak (`camera_add_frame` z jawną pozycją; macierz obrotu liczy agent) | 🟡 | j.w. | brak `camera_add_frame(from_view=true)` |
| H12 | Odtwarzanie kamery (`Extern_CameraRun/Stop/GotoKey`) | `engine_cutscene_trigger`, `engine_cutscene_state` | ✅ | N:CutsceneFunctionalTest (CL 2026-12-13 B4: `TIMEDEMO` 0–30 s, błąd średni 0,04) | — |
| H13 | Presety kamery (`Extern_SendNewKeyPreset`, `ResetKeysDefault`, `DialogCams.zen`) | brak | ⬜ | — | niska wartość |
| H14 | Kontroler PFX jako VOb (`zCPFXController`) i wizualizacja `.PFX` | `add_object zCPFXController`, `set_property pfx_name/kill_when_done/initially_running`, `engine_particles_trigger/state` | ✅ | N:PfxFunctionalTest (CL 2026-12-13: 35→545 cząsteczek w 6 s; CL 2026-12-14: `kill_when_done` zgodne w silniku) | — |
| H15 | Lista i odczyt definicji PFX (`Extern_GetAllPfx`, `GetInstanceProps`) | `script_find(C_PARTICLEFX)`, `script_instance`, `script_instance_to_daedalus` | 🟢 | T-OFF "stage 8: script_instance runs an instance constructor…"; docs/research/2026-12-12-daedalus-i-nieznane-klasy.md | — |
| H16 | Edytor PFX: edycja pól, podgląd na żywo, „apply on mesh", zapis do pliku, nowy efekt (`PFXEditorWin`, `Extern_UpdatePFXField`, `CreatePFX`) | `script_instance_to_daedalus` (tylko tekst `.d` z nadpisaniami) | 🟡 | j.w. | brak podglądu zmienionych parametrów w silniku, zapisu `.d` i kompilacji `PARTICLEFX.DAT` |

### I. NPC, spawn, przedmioty, obiekty interaktywne

| ID | Funkcja Spacera | Polecenie ZenBridge | St. | Dowód | Luka |
|---|---|---|---|---|---|
| I01 | Tworzenie obiektów `oCMOB`/`oCMobInter`/`Container`/`Door`/`Fire`/`Bed`/`Ladder`/`Switch`/`Wheel` | `add_object` + `properties` | 🟢 | T-OFF "every creatable VOb class survives save and reload", "type-specific properties of created classes survive save and reload" | żadna z tych klas nie ma testu wczytania dodanego obiektu w grze (w grze sprawdzono tylko zCVob, zCVobLight, zCVobSound, zCVobStartpoint, zCTrigger, zCMover: CL 2026-12-14 C3) |
| I02 | Zamek: `locked`, klucz, `pickLockStr` (reguły MOBCONT_*) | `set_property locked/key/pick_string` | 🟢 | j.w. | brak reguł spójności (zamknięte bez klucza itp.) |
| I03 | Lokalizator przedmiotów (`ItemsLocator`, „Only bad oCItem", „w kontenerze") | `find_objects(type=oCItem)`, `check_world_scripts` | 🟡 | T-OFF "stage 8: Daedalus symbol catalog…" | brak szukania przedmiotów w kontenerach i bez wizualizacji (reguła ITEM_NO_VISUAL) |
| I04 | Zakładka Spawn: oznaczenie miejsc spawnu NPC wg funkcji skryptowych (`Extern_Spawn_Collect`, `AddInList`, `SetRadius`, `spawnlist_spacernet.txt`) | brak (`script_instance` uruchamia konstruktory, funkcje zewnętrzne są puste) | ⬜ | docs/research/2026-12-12-daedalus-i-nieznane-klasy.md („Spawn pozostaje zablokowany") | brak odczytu `Wld_InsertNpc` ze skryptów startowych |
| I05 | NPC w uruchomionej grze | `engine_npc_spawn` (instancja + waypoint) | ✅ | N:NpcSpawnTest (CL 2026-12-14: 2/2, `BAU_901_BAUER` na `TOT`), N:NpcListTest (trwałość przez plik `.zbnpc.json`, tylko w skrypcie testowym) | nie trafia do zapisu świata; model/pozycja zależą od skryptu; brak polecenia API zapisującego listę |
| I06 | VOb `oCNpc` w ZEN (klasa w „All classes") | `add_object oCNpc` (25 pól) | ⬜ | CL 2026-12-14 B6: minimalny `oCNpc` kończy działanie silnika przy wczytaniu; T-OFF "oCNpc: minimal synthetic NPC survives save and reload (experiment)" | oryginalne światy NK nie zawierają `oCNpc` (zliczone 0); użyteczne tylko offline |
| I07 | Sterowanie bohaterem (tryb gry „Play"; `Extern_PlayHero`) | `engine_hero_position`, `engine_hero_teleport`, `engine_hero_walk` | ✅ | S-G (przejście postaci przez drzwi domu); N:NpcSpawnTest (teleport) | — |
| I08 | Rozsiewacz obiektów (`GrassPlacer`, okno Objects sower: odstęp, losowy obrót, normalna, offset) | `scatter_objects`, `populate_region`, `array_objects` | 🟢 | T-OFF "stage 9: scatter_objects places on the surface…", "stage 10: populate_region builds layered…" | brak testu w grze |
| I09 | Usuwanie trawy w widoku (`Extern_ToggleNoGrass`) | — | ➖ | — | efekt wizualny edytora |
| I10 | Podgląd modelu przedmiotu/obiektu (`RenderItem`, `KillPreviewItem`) | `preview_model`, `asset_thumbnail` | ✅ | S-AG `preview_model_renders`, `preview_model_reports_size` | — |

### J. Widok, render, kamera

| ID | Funkcja Spacera | Polecenie ZenBridge | St. | Dowód | Luka |
|---|---|---|---|---|---|
| J01 | Ruch kamery swobodnej (`CAMERA_TRANS_*`, obrót) | `set_camera`, `move_camera`, `focus_object` | ✅ | S-A `camera_moves_without_gui`; T-APP `test_move_camera_*` | — |
| J02 | Skok do współrzędnych (`Extern_SetCameraPos`, `GetCurrentCameraPos`, okno Camera) | `set_camera`, `observe` (parametry kamery) | ✅ | S-AG `observe_has_camera_and_resolution` | — |
| J03 | Kadrowanie na obiekt (`VOB_NEAR_CAM`, `CAMERA_SYNC_VOB_MOD`) | `frame_view`, `focus_object` | ✅ | S-AG `frame_view_shows_the_object`, `frame_view_centres_the_area` | — |
| J04 | (ponad Spacera) zrzut klatki, lista widocznych obiektów, widoczność z pikseli | `screenshot`, `observe`, `object_visibility`, `project_points` | ✅ | S-AG (mapowanie piksel↔punkt: mediana 0,00 px w 3 rozdzielczościach) | — |
| J05 | Tryby renderowania NORMAL/MATERIAL_WIRE/FLAT/WIRE (`Extern_SetRenderMode`) | brak | ⬜ | `grep SetPolyDrawMode` we wtyczce: brak | brak; siatka w trybie WIRE ułatwiałaby agentowi ocenę geometrii |
| J06 | Przełączniki widoku: VOby, WayNet, VOby pomocnicze, bbox, VOby niewidoczne (`TOGGLE_*`, `Extern_ToggleVisualVobInfo`) | brak (`object_visibility` wewnętrznie ukrywa obiekt) | ⬜ | — | brak `set_view(hide_classes…)`; niska/średnia wartość |
| J07 | Zasięg widoku świata/VOb (`rangeWorld`, `rangeVobs`) | brak | ⬜ | `camera_farclip` wtyczki wyłączone jako narzędzie diagnostyczne | niska wartość |
| J08 | Rozdzielczość okna | `set_resolution` | ✅ | S-AG (1600×900, 1280×720, 1024×768) | restart gry |
| J09 | Nakładki: FPS, tris, współrzędne, odległość do VOb, liczniki (`SettingsMain`) | `status`, `observe` | ➖ | — | — |
| J10 | Wizualizacja WayNet/freepointów w widoku | w klatce gry (WayNet pokazywany przez silnik) | 🟡 | `engine_waypoint`, `engine_find` | brak wyróżnienia WP/FP w zrzucie na żądanie |

### K. Narzędzia pomocnicze

| ID | Funkcja Spacera | Polecenie ZenBridge | St. | Dowód | Luka |
|---|---|---|---|---|---|
| K01 | Prefaby (VobTree) — eksport/import | `export_prefab`, `export_region_prefab`, `import_prefab` | ✅ | zob. A10/A11 | — |
| K02 | Makra (`MacrosForm`, `Macros.cpp`: reset, kompilacja, wczytaj/zapisz mesh/ZEN, pliki `macros_spacernet.txt`, `Macros.zmf`) | skrypt agenta po HTTP/stdio; `batch`/`replay` offline wyłączone | ➖ | APP.md („rolę makr pełni skrypt agenta") | nie importuje plików makr |
| K03 | Raport błędów ZEN: 55 reguł (`Extern_ReportCreateAll`, `SearchErrorsForm`, auto-naprawa) | `validate_world`, `diagnose_world`, `repair_world`, `check_world_scripts`, `dependency_graph`, `waynet_analysis`, `check_world_assets` | 🟡 | T-OFF "stage 9: diagnose_world proposes fixes and repair_world applies them atomically", "stage 10: dependency_graph…" | pokryte w pełni 6 z 55 reguł (BAD_TRIGGER, TRIGGER_SCRIPT_FUNC, BAD_COND_FUNC, BAD_ON_STATE_FUNC, EMPTY_NAME, WP_NO_CONNECTIONS), częściowo 2 (NOT_UNIQ_NAME, istnienie wizualizacji); reszta ⬜ — lista w G-04 |
| K04 | Lista plików używanych w lokacji (`Extern_SaveVobVisualsUnique`, `SaveVobsVisualToFile`, `CreateFileList`) | `check_world_assets`, `asset_dependencies`, `asset_resolve` | 🟡 | T-OFF "asset catalog mounts a VDF, resolves visuals and checks a world", "stage 11: asset_mount_game…" | brak jednego raportu wszystkich zasobów (wizualizacje + tekstury + dźwięki + PFX) do spakowania moda |
| K05 | Sprawdzenie, czy wizualizacja jest w VDF (`Extern_VisualIsInVDF`, `Extern_CheckBadVisuals`) | `asset_resolve`, `asset_info`, `asset_mounts`, `check_world_assets` | 🟢 | j.w. | — |
| K06 | Wyszukiwarka zasobów z podglądem (modele, PFX, dźwięki, przedmioty; regex; „tylko 3DS"; VDF/_WORK) | `asset_list` (fragment nazwy + rozszerzenie), `asset_stats`, `asset_duplicates`, `asset_compare` | 🟢 | T-OFF "asset catalog: priorities, duplicates, archive comparison, safe extraction, dependencies, thumbnails, archive creation" | brak regex |
| K07 | Zapis wizualizacji jako MSH do Blendera („Save visual as MSH") | `asset_export` (MRM→OBJ, TEX→TGA), `asset_extract` | 🟢 | T-OFF "texture and mesh export, and corrupted assets are reported, not fatal" | MDL/MDM/MMB: tylko surowe bajty |
| K08 | Tworzenie archiwum VDF z pracy | `asset_create_archive` (eksperymentalne) | 🟢 | T-OFF "asset catalog: … archive creation" | wczytanie takiego VDF przez grę niesprawdzone |
| K09 | Katalog instancji Daedalus: przedmioty, NPC, PFX, SFX, kamery, muzyka | `script_load`, `script_load_dir`, `script_find`, `script_instance`, `check_world_scripts` | 🟢 | T-OFF "stage 8: Daedalus symbol catalog…", "stage 11: several .DAT files are loaded together…" | brak parsera źródeł `.d`; brak `SFX/MUSIC` w kontroli świata (K03) |
| K10 | Ustawienia Spacera: prędkości, wygląd, język, motyw, czcionki (`spacer_net.ini`, `SettingsMain`) | `config/local.zenbridge.json`, zmienne środowiskowe | ➖ | docs/APP.md | — |
| K11 | Skróty klawiszowe (67 akcji `KeysManager`) | — (polecenia API zastępują) | ➖ | — | — |
| K12 | Dziennik/zSpy (`InfoWin`) | błędy API, `compile_failed` z końcówką dziennika silnika | ➖ | APP.md „Awarie" | — |
| K13 | Lokalizacje, lista ukrywania, obiekty wiatru (`SpacerNet_Locations.txt`, `HideList.txt`, `WindObjects.txt`) | — | ➖ | — | pliki pomocnicze GUI |

---

## 1a. Podsumowanie statusów (liczby wyliczone z tabeli `grep`/`awk` po wierszach `A01`–`K13`)

| Status | Razem | A | B | C | D | E | F | G | H | I | J | K |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ✅ | 43 | 7 | 6 | 1 | 3 | 9 | 2 | 0 | 6 | 3 | 5 | 1 |
| 🟢 | 41 | 3 | 8 | 3 | 6 | 2 | 3 | 4 | 4 | 3 | 0 | 5 |
| 🟡 | 29 | 3 | 6 | 3 | 2 | 3 | 2 | 2 | 4 | 1 | 1 | 2 |
| ⬜ | 18 | 3 | 1 | 1 | 0 | 1 | 4 | 1 | 2 | 2 | 3 | 0 |
| ➖ | 12 | 1 | 1 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 1 | 5 |
| razem | 143 | 17 | 22 | 9 | 11 | 16 | 11 | 8 | 16 | 10 | 10 | 13 |

Bez pozycji ➖ (które nie dotyczą agenta) zostaje 131 pozycji: ✅ 33%, 🟢 31%, 🟡 22%, ⬜ 14%. Uwaga metodyczna: ✅ jest przyznane tylko tam, gdzie w repozytorium jest scenariusz w grze, wynik lub wpis CHANGELOG; w wielu wierszach ✅ dotyczy testu na poziomie wtyczki (N:...), a nie wywołania przez API programu — oznaczono to w kolumnie „Dowód". Nie ma też dowodu, że ✅ obejmuje każdą klasę obiektu czy każdy świat.

---

## 2. Klasy VOb Gothica 2 NK: pola w Spacerze a pola w ZenBridge

**Pola „w Spacerze"** = pola archiwum klasy w G2 (Spacer buduje okno Properties z archiwum `ASCII_PROPS` silnika: `Export.cpp:Extern_GetClassFields`, `Search.cpp:33`); listy wzięte z `reference/ZenKit/docs/engine/objects/*.md` (sekcja „Gothic 2") i potwierdzone z `include/zenkit/vobs/*.hh`. **Pola w ZenBridge** = `src/offline/class_properties.cc` (rejestr, ok. 180 wpisów) + pola wspólne `set_property` (`world_session.cc:2240`). „Wyst." = klasa występuje w trzech oryginalnych światach NK (`grep -a`; liczby orientacyjne, nazwy klas powtarzają się w nagłówkach obiektów).

Wszystkie 44 klasy VOb tworzy `add_object` (`vob_types.cc`, makro `ZB_VOB_TYPES`). W grze potwierdzono wczytanie dodanego obiektu tylko dla: `zCVob` (z wizualizacją), `zCVobLight`, `zCVobSound`, `zCVobStartpoint`, `zCTrigger`, `zCMover` (CL 2026-12-14 C3 etap 1/1b/1c, S-G) oraz `zCVobLight` w S-G; `oCNpc` minimalny — awaria silnika (CL 2026-12-14 B6). Dla pozostałych klas jest tylko test zapisu i odczytu w ZenKit (T-OFF "every creatable VOb class survives save and reload").

| Klasa | Wyst. w NK | Pola w Spacerze (G2) | Pola obsługiwane w ZenBridge | Brakujące w ZenBridge |
|---|---|---|---|---|
| `zCVob` (wspólne) | tak (NEWWORLD 13 479) | 17: presetName, bbox3DWS, trafoOSToWSRot, trafoOSToWSPOS, vobName, visual, showVisual, visualCamAlign, visualAniMode, visualAniModeStrength, vobFarClipZScale, cdStatic, cdDyn, staticVob, dynShadow, zbias, isAmbient | 10: name, preset_name, visual, show_visual, cd_static, cd_dynamic, vob_static, position, rotation, bbox | visualCamAlign, visualAniMode, visualAniModeStrength, vobFarClipZScale, dynShadow, zbias, isAmbient |
| `zCDecal` (wizualizacja `.TGA`) | tak (NEWWORLD 1405) | 8: name, decalDim, decalOffset, decal2Sided, decalAlphaFunc, decalTexAniFPS, decalAlphaWeight, ignoreDayLight | 1 (nazwa przez `visual`) | wszystkie 7 pozostałych |
| `zCVobLight` | tak (3401 / 881 / 367) | 16: lightPresetInUse, lightType, range, color, spotConeAngle, lightStatic, lightQuality, lensflareFX, turnedOn, rangeAniScale/FPS/Smooth, colorAniList/FPS/Smooth, canMove | 16 | — |
| `zCVobSound` | tak (499) | 11: sndVolume, sndMode, sndRandDelay, sndRandDelayVar, sndStartOn, sndAmbient3D, sndObstruction, sndConeAngle, sndVolType, sndRadius, sndName | 9 | **sndMode, sndVolType** |
| `zCVobSoundDaytime` | tak (41 / 8 / 35) | +3: sndStartTime, sndEndTime, sndName2 | 3 | — |
| `zCVobSpot` / `zCVobStartpoint` / `zCVobStair` / `zCVobLevelCompo` / `zCVobScreenFX` | spot/startpoint/levelcompo tak; stair, screenFX nie | brak własnych pól | — | — |
| `zCVobAnimate` | tak (142 w OLDWORLD) | startOn | 1 | — |
| `zCVobLensFlare` | tak (9) | lensflareFX | 1 (`fx`) | — |
| `zCPFXController` (`zCPFXControler`) | tak (16/24/69) | pfxName, killVobWhenDone, pfxStartOn | 3 | — |
| `zCEarthquake` | tak (1) | radius, timeSec, amplitudeCM | 3 | — |
| `oCTouchDamage` (zCTouchDamage) | tak (3 / 48) | 12: damage, Barrier, Blunt, Edge, Fire, Fly, Magic, Point, Fall, damageRepeatDelaySec, damageVolDownScale, damageCollType | 12 | — |
| `zCMessageFilter` | tak (6/20) | triggerTarget, onTrigger, onUntrigger | 3 | — |
| `zCCodeMaster` | tak (6/1) | triggerTarget, orderRelevant, firstFalseIsFailure, triggerTargetFailure, untriggerCancels, slaveVobName[] | 6 | — |
| `zCMoverController` (`zCMoverControler`) | nie (0 w 3 światach) | triggerTarget, message, key | 3 | — |
| `zCTrigger` (+ `zCTriggerBase`) | tak (13 / 33 / 1) | 14: triggerTarget + 13 (reactTo×3, respondTo×3+vobName, startEnabled, numCanBeActivated, retriggerWaitSec, damageThreshold, fireDelaySec, sendUntrigger) | 14 | — (defaults: G-01) |
| `zCTriggerList` | tak (19 / 25) | 7: listProcess, triggerTarget0–2, fireDelay0–2 | 1 (`target` z bazy) | **listProcess, wszystkie cele i opóźnienia** |
| `oCTriggerScript` | tak (19 / 26 / 1) | scriptFunc | 1 | — |
| `oCTriggerChangeLevel` | tak (4 / 1 / 2) | levelName, startVobName | 2 | — |
| `zCTriggerWorldStart` | tak (6) | triggerTarget, fireOnlyFirstTime | 2 | — |
| `zCTriggerUntouch` | tak (1) | triggerTarget | 1 | — |
| `oCCSTrigger` | nie | brak własnych | — | — |
| `zCMover` | tak (56 / 85 / 9) | 18: moverBehavior, touchBlockerDamage, stayOpenTimeSec, moverLocked, autoLinkEnabled, autoRotate, moveSpeed, posLerpType, speedType, 8× sfx, klucze | 17 (+ `keyframes`) | **moverBehavior** |
| `zCCSCamera` | tak (2 / 1) | 16: camTrjFOR, targetTrjFOR, loopMode, splLerpMode, ignoreFORVobRot×2, adaptToSurroundings, easeToFirstKey, easeFromLastKey, totalTime, autoCam×4, numPos, numTargets | 16 + `position_frames`, `target_frames` | — |
| `zCCamTrj_KeyFrame` | tak (23 / 2) | 13: time, angleRollDeg, camFOVScale, motionType×4, tension, bias, continuity, timeScale, timeIsFixed, originalPose | 13, tylko przez klatki kamery | brak bezpośredniej edycji obiektu klatki |
| `oCItem` | tak (2331 / 1751 / 940) | itemInstance | 1 (`instance`; + `amount`, `flags` z ZenKit) | — |
| `oCMOB` | tak (112 / 6 / 6) | 11: focusName, hitpoints, damage, moveable, takeable, focusOverride, soundMaterial, visualDestroyed, owner, ownerGuild, isDestroyed | 10 (`mob_name`, hp, damage, movable, takable, focus_override, visual_destroyed, owner, owner_guild, destroyed) | **soundMaterial** |
| `oCMobInter` | tak (463 / 150 / 75) | 6: stateNum, triggerTarget, useWithItem, conditionFunc, onStateFunc, rewind | 6 (`state_count`, `mob_target`, `item`, …) | — |
| `oCMobContainer` | tak (159 / 70 / 65) | + `contains`, zamek (locked, keyInstance, pickLockStr) | 4 (`contents`, `locked`, `key`, `pick_string`) | — |
| `oCMobDoor` | tak (190 / 24 / 34) | zamek (3 pola) | 3 | — |
| `oCMobFire` | tak (43 / 91) | fireSlot, fireVobtreeName | 2 | — |
| `oCMobBed` / `Ladder` / `Switch` / `Wheel` | tak (7/10; 2; 21/13/6; 1) | brak własnych | — | — |
| `oCZoneMusic` + `Default` | tak (36 / 18 / 5) | 6: enabled, priority, ellipsoid, reverbLevel, volumeLevel, loop | 6 | — |
| `zCZoneZFog` + `Default` | tak (6 / 1) | 5: fogRangeCenter, innerRangePerc, fogColor, fadeOutSky, overrideColor | 5 | — |
| `zCZoneVobFarPlane` + `Default` | tak (1–2) | 2: vobFarPlaneZ, innerRangePerc | 2 | — |
| `oCNpc` | nie (0 w 3 światach) | nieustalone (lista pól `oCNpc` w Spacerze nie ma w repozytorium; ZenKit `VNpc` ok. 60 pól) | 25 | atrybuty, odporności, `aivar[100]`, talenty, wiadomości, ekwipunek, sloty, stan AI/rutyny, `carry_vob`, `enemy` (ZenKit je czyta, rejestr ich nie wystawia) |
| Klasy silnika nieznane ZenKit: `zCZoneReverb`, `oCMobItemSlot`, `zCTriggerTeleport`, `oCObjectGenerator`, `oCDummyVobGenerator`, `zCTouchAnimate`, `zCTouchAnimateSound`, `zCVobChar`, `zCMusicControler` | nie (0 w 3 światach NK) | Spacer (silnik) je zna (`gothic-api/ZenGin/Gothic_II_Addon`) | 0 | cała klasa — wczytanie pomija je z poddrzewem (sekcja 3) |

**Wniosek do tabeli (liczby z kodu):** z 32 klas z własnymi polami (wiersze tabeli) ZenBridge pokrywa w pełni 25 (oraz klasy bez własnych pól). Niepełne: `zCVob` (10/17), `zCVobSound` (9/11), `zCMover` (17/18), `oCMOB` (10/11), `zCTriggerList` (0/7 własnych), `zCDecal` (1/8), `oCNpc` (25 z nieustalonej liczby). Nie zliczono pól „stanowych" (`s_*` w ZenKit, występują tylko w zapisach gry). Uwaga: mapowanie `moverBehavior` i inne pola wg `reference/ZenKit/docs/engine/objects` (dokumentacja G2), a rejestr ZenBridge wg `class_properties.cc`; nazwy pól w ZenBridge są własne (snake_case), np. `fogRangeCenter` = `range_center`.

**Domyślne wartości nowych obiektów (test statyczny, hipoteza co do skutku).** `create_vob` = `std::make_shared<zenkit::...>()` (`vob_types.cc`), czyli wartości domyślne struktur ZenKit, nie silnika/Spacera. Przykłady (nagłówki ZenKit vs. dokumentacja klas): `zCVobLight` `light_type` SPOT (silnik POINT), `range` 0, `on` false (silnik TRUE), `is_static` false (silnik TRUE), `quality` MEDIUM (silnik HIGH); `zCVobSound` `volume` 0, `radius` 0, `mode` ONCE, `initially_playing` false (silnik 100, 1200, LOOPING, TRUE); `zCTrigger` pola bool bez inicjalizatora w nagłówku ZenKit (przy `make_shared` wartość zerowa: `start_enabled`, `respond_to_pc`, `react_to_on_trigger` = false; silnik TRUE — hipoteza co do zera, wynika z inicjalizacji wartością); `zCMover.locked` true (silnik FALSE); `oCZoneMusic.enabled` false (silnik TRUE); `zCVob.cd_static`/`cd_dynamic` true (silnik FALSE; Spacer zgłasza `LIGHT_DYNCOLL` i `PFX_CANT_HAVE_DYNCOLL` jako błędy krytyczne), `far_clip_scale` 2.0 (silnik 1.0), `show_visual` false. Żaden test nie sprawdza domyślnych wartości; scenariusze S-G ustawiają pola światła jawnie.

---

## 3. Nieznane klasy VOb i nieznane pola przy zapisie (ustalenia z kodu)

### 3.1 Co robi ZenKit (`reference/ZenKit/src/Archive.cc`, `src/world/VobTree.cc`, `src/World.cc`) — test statyczny

1. `ReadArchive::read_object` szuka **pełnego łańcucha klasy** (np. `oCMobInter:oCMOB:zCVob`) w statycznej mapie `OBJECTS` (około 90 wpisów, w tym 44 klasy VOb). Klasa spoza mapy: `default:` loguje `ERROR "Unknown object type: <klasa>"`, nie tworzy obiektu, następnie `read_object_end()` zawodzi → `WARNING "Object not fully loaded: <klasa>"` i `skip_object(true)` pomija **cały zagnieżdżony blok obiektu**.
2. `parse_vob_tree` dla pustego wyniku wywołuje własne `skip` na wszystkich dzieciach: **znika cały podrzewo** nieznanego VOb (nie tylko on sam). Odwołania `§` do pominiętego obiektu stają się „Unresolved reference" (docs/research/2026-12-12-daedalus-i-nieznane-klasy.md).
3. Klasa **znana, ale z dodatkowymi polami na końcu** (np. mod rozszerzający archiwum): ZenKit czyta znane pola, `read_object_end()` zawodzi → ostrzeżenie „Object not fully loaded", reszta bloku pomijana: dodatkowe pola **giną** przy zapisie. Klasa o **innej kolejności/liczbie pól w środku**: odczyt pozycyjny rozjeżdża się bez diagnozy (nie wykryte przez ZenKit; KL: „Nieznane pole wewnątrz obiektu, którego ZenKit nie zgłasza, nie jest wykrywane").
4. Przy zapisie ZenKit zapisuje tylko to, co wczytał; nie ma „surowego" zachowania nieznanych bloków. Łatki ZenKit 0001–0018 (`patches/zenkit`) nie dodają takiego mechanizmu (żadna nie dotyczy nieznanych klas).

### 3.2 Co robi ZenBridge — kod i testy

- Backend odczytuje komunikaty ZenKit (`world_session.cc:409–440`): zbiera `unknown_classes_` (z „Unknown object type") i `partial_classes_` (z „Object not fully loaded"); `open_world` pokazuje je w `world_summary` (`unknown_classes`, `partial_classes`) i `reader_errors`.
- Zapis (`save_experimental`) i eksport podglądu (`export_preview`) **odmawiają** (`unknown_classes_would_be_lost`; przy samych częściowych: `fields_would_be_lost`), dopóki `allow_class_loss=true`. Test: T-OFF "objects of unknown classes are reported and block save unless explicitly allowed", "ZB-12: a prefab with an unknown class is refused unless class loss is allowed"; CL 2026-12-16 (ZB-11: test na kopii prawdziwego świata z nieznaną klasą — zapis odmówiony, plik nie powstaje).
- **Luka na poziomie API (ustalone grepem):** `allow_class_loss` nie występuje w `src/app/` ani w `scripts/app/`; `save_world` (`core.py`) wywołuje `save_experimental` bez niego, a `save_experimental` jest w `catalog.OFFLINE_EXCLUDED`. Skutek: **agent nie ma żadnej drogi zapisu ani podglądu w silniku świata zawierającego klasy nieznane ZenKit** (ani nie może zdecydować o świadomej utracie). Polecenie `refresh_preview` używa `export_preview`, który ma ten sam warunek.
- Klasy silnika bez wpisu w ZenKit (lista w sekcji 2) nie występują w trzech oryginalnych światach NK (policzone), więc oryginalne światy otwierają się i zapisują. Dotyczy to więc świata **z moda** albo **utworzonego w Spacerze** z takimi klasami (np. `zCZoneReverb`, `oCMobItemSlot`, `zCTriggerTeleport`, `oCObjectGenerator`): ich zawartość zostałaby pominięta.
- Proponowany projekt zachowania nieznanych obiektów (nie wdrożony; docs/research/2026-12-12-daedalus-i-nieznane-klasy.md): łatka ZenKit zapamiętuje przedział bajtów, klasę, wersję i miejsce w rodzicu każdego pominiętego obiektu; zapis wstawia surowe bajty z przenumerowaniem indeksów. Ryzyka: odwołania krzyżowe, wersje archiwów. Weryfikacja możliwa tylko na prawdziwym świecie moda (w repozytorium go nie ma — nieustalone, czy istnieje taki świat testowy).
- Status: macierz #3 i #25 prawidłowo mówi „brak klas z modów", ale nie podaje, że na poziomie API nie ma nawet opcji świadomego zapisu z utratą.

### 3.3 Klasy z modów a Spacer

Silnik (a więc Spacer.NET przez Union) ładuje klasy zarejestrowane w ZenGin; klasa dodana wyłącznie przez wtyczkę moda, której plugin nie jest wczytany w Spacerze, byłaby pominięta także tam (hipoteza; nie testowano). Różnica: Spacer zna wszystkie klasy silnika G2A (tabela w sekcji 2), ZenKit tylko wybrane 44.

---

## 4. Formaty i zasoby, które Spacer ładuje, a ZenBridge nie (lub tylko częściowo)

| Format/zasób | Używa go w Spacerze | W ZenBridge | St. | Uwagi |
|---|---|---|---|---|
| `.ZEN` świat BIN_SAFE/BINARY/ASCII skompilowany | wczytanie/zapis | odczyt wszystkich; zapis BIN_SAFE (API), ASCII i BINARY tylko offline | 🟡 | zob. A03/A04 |
| `.ZEN` świat nieskompilowany (VOby bez siatki) | wczytanie/zapis `SAVE_ZEN_UC` | odczyt + zapis tak (gdy brak MeshAndBsp); „odkompilowanie" świata skompilowanego brak | 🟡 | A05 |
| `.ZEN` prefab (VobTree) | `OpenVobTree`/`SaveVobTree` | `import_prefab`, `export_prefab` | ✅ | — |
| `.3DS` siatka poziomu | `LoadMesh`/`MergeMesh` | brak odczytu; tylko OBJ; zapis 3DS wewnętrzny | 🟡 | A07 |
| `.MSH` | „Save visual as MSH", silnik | `import_obj_model` → MSH (eksperyment), `export` OBJ | 🟡 | MSH działa w grze jako kształt efektu cząsteczkowego (`scenario_generated_assets.py`); zwykły obiekt potrzebuje MRM (KL) |
| `.MRM`/`.MDL`/`.MDM`/`.MDH`/`.MMB` (wizualizacje) | wybór modelu, podgląd | `asset_info`, `asset_export` (MRM→OBJ), `preview_model` (silnik) | 🟡 | modele animowane i morf: tylko informacja/bajty |
| `.ASC`/`.MDS` (źródła modeli) | — (narzędzia modelarskie) | brak | ⬜ | poza zakresem lokacji |
| `.TGA`/`.TEX` | tekstury, dekale | `asset_info`, `asset_thumbnail`, `asset_export` TEX→TGA | 🟢 | — |
| `.PFX` (nazwa efektu) → instancje `C_PARTICLEFX` w `PARTICLEFX.DAT` | edytor PFX | odczyt pól (`script_instance`), tekst `.d` | 🟡 | brak zapisu i kompilacji |
| `.DAT` skryptów (GOTHIC, PARTICLEFX, SFX, MUSIC, CAMERA, FIGHT, MENU, SVM, TEXT) | listy przedmiotów, dźwięków, PFX, spawn | `script_load(_dir)` | 🟢 | T-OFF stage 8/11 |
| `.D` źródła skryptów | — | brak (tylko generowanie fragmentu instancji) | ⬜ | — |
| VDF/MOD | montowanie zasobów, „Search only in VDF" | `asset_mount(_game)`, `asset_*`; `asset_create_archive` (eksperyment) | 🟢 | VDF tworzony przez ZenBridge nie sprawdzony w grze |
| `_work\Data\Presets\LIGHTPRESETS.ZEN` | silnikowa biblioteka presetów światła (`zCVobLight::lightPresetList`, `SaveLightPresets`) | brak importu; własny JSON | ⬜ | plik jest w kopii gry (`game/_work/Data/Presets`); QUEUE_PL: „format LightPresets silnika nieznany" |
| `Presets\Lensflare.zen` | lista efektów lens flare | brak | ⬜ | pole `lensflare_fx` przyjmuje dowolny tekst |
| `Presets\DialogCams.zen` | presety kamer dialogowych | brak | ⬜ | niska wartość |
| `*.opf` presety obiektów (`zCObjPresetLib`) | w Spacer.NET `presetsLib.Load()` zakomentowane (`Spacer_Init.cpp:180`) | — | ➖ | — |
| `spacer_net.ini`, `Gothic.ini`, `keys` | ustawienia edytora | `config/local.zenbridge.json` | ➖ | — |
| `matlib.ini`, `*.pml` (filtry materiałów) | grupowanie materiałów | brak | ⬜ | porządkowanie GUI |
| `../_work/tools/vobcatalog_spacernet.txt` | katalog VOb (ulubione) | brak | ⬜ | zastępują prefaby |
| `../_work/tools/spawnlist_spacernet.txt` | zakładka Spawn | brak (`.zbnpc.json` tylko w skrypcie testowym) | ⬜ | — |
| `../_work/tools/macros_spacernet.txt`, `Macros.zmf` | makra | brak | ➖ | skrypt agenta |
| `system/SpacerNet_Locations.txt`, `HideList.txt`, `WindObjects.txt` | lokacje kamery, ukryte klasy, wiatr | brak | ➖ | — |
| `system/_SpacerNetErrors.txt` | raport błędów (tekst) | JSON z poleceń | ➖ | — |
| zapis gry `.SAV` | — (Spacer nie edytuje) | ZenKit czyta; brak w API | ➖ | — |

---

## 5. Luki istotne dla moddera (posortowane wg znaczenia dla agenta budującego lokację)

Kolejność: najpierw wysoka wartość i mały koszt. Koszty: mały = godziny/jeden dzień pracy; średni = kilka dni; duży = tydzień lub więcej albo wymaga zmian w ZenKit. „Silnik" = wymaga wtyczki natywnej (Gothic II + Union); „offline" = wystarcza backend `zenbridge-offline`/program.

| # | Luka (powiązane pozycje) | Wartość | Koszt | Warstwa | Propozycja (polecenie, parametry) |
|---|---|---|---|---|---|
| G-01 | **Domyślne wartości nowych obiektów ≠ silnik/Spacer** (sekcja 2: trigger bez reakcji, światło SPOT o zasięgu 0, dźwięk cichy, mover zablokowany, kolizja dynamiczna włączona, strefa muzyki wyłączona). Pozycje F01, G01, H01, H04, G05 | wysoka | mały | offline | `add_object` z `defaults: "engine"` (domyślnie true): po `create_vob` zastosować tablicę domyślnych wartości G2 z `ZenKit/docs/engine/objects` (lightType POINT, lightStatic TRUE, turnedOn TRUE, lightQuality HIGH, sndVolume 100, sndRadius 1200, sndMode LOOPING, sndStartOn TRUE, wszystkie `respond*`/`reactTo*` TRUE, moverLocked FALSE, cdStatic/cdDyn FALSE, vobFarClipZScale 1.0 itd.); dodatkowo `describe_class(type)` zwracające domyślne wartości i opis pól. Wartości z dokumentacji ZenKit; zweryfikować w grze testem „utwórz każdą klasę i wczytaj" (G-02). |
| G-02 | **Brak testu wczytania w grze dla 38 z 44 klas tworzonych przez `add_object`** (I01; tylko 6 klas ma dowód) | wysoka | mały | silnik (test) | skrypt `scripts/app/scenario_classes.py`: dla każdej klasy `add_object` z domyślnymi i typowymi właściwościami → `save_world` → `open_world`/`refresh_preview` → `engine_find` ma obiekt tej klasy; wynik jako macierz klasa → ✅/awaria (tak jak wykryto awarię `oCNpc`) |
| G-03 | **Brakujące pola w rejestrze** (C02, C03, C07, H02, H04, G01): `zCTriggerList.mode/targets`, `zCMover.behavior`, `zCVobSound.mode/volume_type`, `oCMOB.sound_material`, `zCVob`: `sprite_camera_facing_mode`, `anim_mode`, `anim_strength`, `far_clip_scale`, `dynamic_shadows`, `bias`, `ambient`, pola dekala (`visual_decal.*`), pola `oCNpc` | wysoka | mały–średni | offline | `class_properties.cc` + `set_property`: nowe pola `mode`, `volume_type`, `behavior` (enum), `list_process`, `targets` (tablica `{name, delay}`), `sound_material`, `visual_cam_align`, `visual_ani_mode`, `visual_ani_mode_strength`, `far_clip_scale`, `dynamic_shadows`, `z_bias`, `ambient`, `decal` (`{dimension, offset, two_sided, alpha_func, tex_ani_fps, alpha_weight, ignore_daylight}`). ZenKit już ma wszystkie pola. Testy: round-trip zapisu |
| G-04 | **Reguły kontroli ZEN ze Spacera** (K03, B17, D11, F05, G08, I02): 55 reguł `ErrorReport`, ZenBridge pokrywa w pełni 6 i częściowo 2 | wysoka | średni | offline (+ załadowane skrypty dla niektórych) | `check_spacer_rules(severity?, categories?, auto_fix?)`: brakujące reguły to m.in.: `STARTPOINT` (0 lub 1 `zCVobStartpoint`), `FOG/VOB/MUSIC_ZONES` (po jednym `*Default`), `WP_NO_TOT`, `WP_HAS_CHILDREN`, `PFX_CANT_BE_PARENT`, `PFX_CANT_HAVE_DYNCOLL`, `LIGHT_DYNCOLL`, `ITEM_CANT_BE_PARENT`, `ITEM_NO_VISUAL`, `ZCVOB_EMPTY_VISUAL`, `MOB_NO_COLL`, `EMPTY_NAME_MOB_FOCUS`, `NAME_SPACE`, `BAD_NAME_SYMBOLS`, `VISUAL_SPACE`, `NOT_UNIQ_NAME`, `MOBCONT_*` (zamek), `SPACES_CONTAINER`, `CONTAINTER_ITEM`, `KEY_INSTANCE`, `BAD_USE_WITHITEM`, `SOUNDNAME*`, `SOUNDNAMEDAYTIME_*`, `CHANGELEVEL_SPACE`, `BAD_ZFARVOB`, `DECAL_BAD_BLEND`, `LIGHT_CLOSE_TOGETHER`, `STATIC_LIGHT_NO_PORTAL`, `BBOX_AREA_WRONG_SIZE`, `TGA_DYNCOLL`, `MESH_MAT_*` |
| G-05 | **Nowy świat od zera** (A06) — dziś trzeba samemu napisać plik ZEN (S-G ma stub) | wysoka | mały | offline | `new_world(name, game="g2nk", template?: "empty"\|"flat")`: zapisuje pusty świat ASCII (jak `UNCOMPILED_WORLD` w S-G) w `saves/` i otwiera go; dalej `geometry_open(empty)` + `compile_geometry` |
| G-06 | **Zapis świata z nieznanymi klasami niemożliwy przez API** (A01, A03; sekcja 3) | wysoka (mody) | mały (opcja) / duży (zachowanie bajtów) | offline + ZenKit | (a) mały: `open_world(on_unknown="refuse"\|"drop")` i `save_world(allow_class_loss=true)` + `refresh_preview` z tą opcją; zwracać w `open_world` listę `unknown_classes`/`partial_classes`. (b) duży: łatka ZenKit zachowująca surowe bloki nieznanych obiektów (docs/research/2026-12-12-…), z weryfikacją na prawdziwym świecie moda |
| G-07 | **Klasy silnika nieznane ZenKit** (sekcja 2): `zCZoneReverb`, `oCMobItemSlot`, `zCTriggerTeleport`, `oCObjectGenerator`, … | średnia | średni–duży | offline + ZenKit | rozszerzyć ZenKit o brakujące klasy (pola z `gothic-api` i `spacerhilfedatei.sph`) albo klasa „ogólna" z mapą pól (z archiwum ASCII) i zapisem round-trip; priorytet: `zCZoneReverb`, `oCMobItemSlot`, `zCTriggerTeleport` |
| G-08 | **Wyszukiwanie po wartości pola** (B14) | wysoka | mały | offline | `find_objects(where=[{field, op: "=="\|"!="\|"contains"\|"regex"\|">"\|"<", value}], types=[…], has_children?, derived?)`; to samo w `select.query` i `bulk_*`; filtry kategorii Spacera jako `category`: `mobs`, `lights`, `sounds`, `triggers`, `zones`, `particles`, `decals`, `invisible`, `waypoints`, `freepoints` |
| G-09 | **Kontrola zasobów: tekstury materiałów świata, dźwięki, instancje w polach** (E15, G03, C06, K04) | wysoka | średni | offline | rozszerzyć `check_world_assets` o tekstury z `list_materials` (`TEX` + `-C.TEX`), a `check_world_scripts` o: `sound_name`, `sound_name2`, `sfx_*` (C_SFX z `SFX.DAT`), `contents` (C_ITEM), `key` i `item` (C_ITEM), `owner` (C_NPC), `lensflare_fx`, `fx`; dodać `world_asset_manifest` (K04): wszystkie pliki potrzebne do spakowania moda, z podziałem na obecne w grze i własne |
| G-10 | **Kompilacja światła w regionie** (A15) — NEWWORLD liczy się ok. godziny | wysoka (duże światy) | średni | silnik | `compile_lighting(region={center:[x,y,z], radius}, quality)`; w Spacerze `DoCompileLight(type, radius)` → `GenerateStaticWorldLighting(mode, bbox)`; wtyczka (`compile_light`) przekazuje dziś pełny świat |
| G-11 | **Spawn NPC: skąd się biorą NPC w świecie** (I04–I06). Oryginalne światy nie mają `oCNpc` w ZEN; NPC wstawia skrypt (`Wld_InsertNpc`) | wysoka | średni | offline | (1) `script_collect_spawns(function, packs?)` — uruchomienie funkcji startowej w VM ZenKit z zarejestrowanymi zewnętrznymi `Wld_InsertNpc/InsertItem/InsertObject` zapisującymi wywołania (dziś zewnętrzne są puste); wynik: lista {instancja, waypoint}. (2) `spawn_plan_to_daedalus(plan)` — generuje fragment `Startup_<świat>.d` z `Wld_InsertNpc(...)`. (3) `engine_npc_spawn_list(path)` — trwała lista (z `.zbnpc.json`) zamiast skryptu testowego |
| G-12 | **Edycja kluczy movera i kamery** (H05, H11) | średnia–wysoka | mały | offline | `mover_key(id, op: "add"\|"insert"\|"remove"\|"set"\|"from_object", index, position?, rotation?)`, `camera_add_frame(from_view=true)` (po `set_camera`/`observe` z kamery); testy w grze: `engine_mover_state` po edycji |
| G-13 | **Zapis w innych formatach** (A04, A05) | średnia | mały | offline | `save_world(name, format="binsafe"\|"ascii"\|"binary", uncompiled=false)`; dla `uncompiled=true` pominąć `MeshAndBsp` (ZenKit patch 0012 zapisuje świat bez siatki) |
| G-14 | **Czas doby, deszcz, tryb renderowania, widoczność klas, zasięg widoku** (F06, F08, J05–J07) | średnia | średni | silnik | `engine_set_time(hour, minute)` (`oCWorldTimer::SetTime`), `engine_set_rain(weight, smooth_seconds)` (kontroler nieba), `engine_render_mode(mode: "normal"\|"material_wire"\|"flat"\|"wire")` (`zrenderer->SetPolyDrawMode`), `engine_view(hide: ["waynet","helpers","bbox"], far_clip?)`; test w grze (zrzut przed/po) |
| G-15 | **Grupa materiału (dźwięk kroków) i pozostałe pola materiału** (E01, E03) | średnia | średni | silnik + offline | `geometry_set_material(properties.group=…)` oraz `set_material field group`: przekazać do kompilatora (plik właściwości materiałów w `mesh_compile`) i nadać `zCMaterial::matGroup` po kompilacji; dodać `tex_scale`, `alpha_func`, `default_mapping` |
| G-16 | **Presety świateł silnika** (`LIGHTPRESETS.ZEN`; F03) | średnia | średni | offline | `light_presets_import(path="…/LIGHTPRESETS.ZEN")` (format archiwum ZEN `zCVobLightPreset`: odczyt przez `ReadArchive` jako obiekty bez klasy w ZenKit — wymaga prostego parsera) i `light_presets_export_engine(path)` do zapisu |
| G-17 | **Wygoda tworzenia obiektów** (B11, B07, D05, B15, B16): wstawienie przy kamerze/pikselu, wyrównanie do normalnej, automatyczne nazwy WP/FP i połączenie z najbliższym, `bulk_reparent`, konwersja klasy, numeracja nazw | średnia | mały | offline | `add_object(at: {camera_distance} \| {pixel:[x,y]})`; `place_on_ground(align_to_normal=true)`; `add_waypoint(auto_name_prefix, connect_nearest=k)`; `reparent_objects(targets, new_parent_id)`; `convert_object(id, new_type)`; `bulk_rename(targets, pattern: "ZB_{n:03}", start)` |
| G-18 | **Edytor PFX (podgląd zmian parametrów)** (H16) | niska–średnia | duży | silnik | `engine_pfx_preview(instance, overrides, position)` + `script_write_instance(path, text)`; kompilacja `PARTICLEFX.DAT` poza zakresem (zewnętrzny kompilator Daedalus) |
| G-19 | **Pomocnik kontenera** (C06) | niska | mały | offline | `container_set_items(id, items=[{instance, count}])` z walidacją instancji (po `script_load`) |
| G-20 | **Odczyt 3DS** (A07) | niska | średni | offline | `geometry_import_3ds` (rozbudowa `geometry.py`, który już zapisuje 3DS) |
| G-21 | **Potwierdzenia w grze brakujące dla istniejących funkcji** (F04, G01, G05–G07, B12, I08): efekt wyłączenia światła na obrazie, promień/głośność dźwięku (B11), efekt stref mgły/dalekiej płaszczyzny/muzyki, głębokie poddrzewa, rozsiewacz, tryb `indoor` | średnia | mały–średni | silnik (testy) | rozszerzyć scenariusze w `scripts/app/`; nie wymaga nowych poleceń |

**Stan drzewa roboczego w chwili audytu (nie z mojej ręki):** `git status` pokazuje niezatwierdzone zmiany `src/app/zenbridge/api.py`, `core.py` i nowy plik `src/app/zenbridge/defaults.py` — częściowa implementacja G-01 (`add_object(defaults=true)`, tablica `ENGINE_DEFAULTS` dla światła, dźwięku, wyzwalaczy, movera, strefy muzyki, dalekiej płaszczyzny, PFX, plus `hints`). Nie ma w niej: `zCVob.cd_static/cd_dynamic/far_clip_scale`, `zCVobSound.mode` (brak pola, G-03), `zCZoneZFog` (strefa mgły), `zCMover.behavior`; w docstringu powołano się na `scripts/app/scenario_classes.py`, którego jeszcze nie ma (G-02). Audyt ocenia stan zatwierdzony (`HEAD`), więc G-01 pozostaje otwarte do czasu zatwierdzenia i testu w grze.

**Przypis do G-01:** wartości domyślne silnika podano wg `reference/ZenKit/docs/engine/objects/*.md` (pochodzących z pliku pomocy Spacera) i zostały odczytane z tych plików; skutki dla zachowania w grze są hipotezą do weryfikacji w G-02.

---

## 6. Sprostowania i uwagi do `docs/SPACER_PARITY_MATRIX.md`

1. Macierz ma 25 obszarów; ten audyt rozbija je na 143 pozycje. Rozkład statusów obszarów (✅ 4, 🟢 5, 🟡 16, ⬜ 0) jest ostrożny, ale **⬜ 0 nie jest prawdą na poziomie funkcji**: brak m.in. kompilacji regionalnej światła, trybów renderowania, czasu doby i deszczu, edycji pól dekala/listy triggerów, konwersji klasy, spawnu ze skryptów, presetów silnika, wyszukiwania po polach (patrz lista ⬜ w sekcji 7).
2. #3 i #25: poza „brakiem klas z modów" należy dodać, że API nie pozwala nawet na zapis z utratą (G-06) — oraz że klasy silnika nieznane ZenKit (tabela sekcji 2) dotyczą także światów tworzonych w Spacerze.
3. #4: „nie każde pole każdej klasy" — liczby: zCVob 10/17, zCVobSound 9/11, zCTriggerList 0/7, zCDecal 1/8.
4. #18, #14, #15: sformułowania „brak pełnego zestawu narzędzi kolizji" i „brak edytora definicji" dotyczą w znacznej części GUI (➖); realne luki to `zCTriggerList`, `moverBehavior`, klucze movera na pojedynczym kluczu.
5. #24 (prefaby ✅) opiera się na teście w grze prefabu światła i korzenia/zasięgu; nie wszystkie klasy w prefabie sprawdzono w grze.
6. Macierz oparta na „25 obszarach z `Extern_*`" — w źródle jest 183 różnych `Extern_*` (zob. Dodatek B); wiele (okna GUI, ustawienia, dźwięk) nie dotyczy agenta.

---

## 7. Lista pozycji ⬜ i 🟡 (skrót, wyliczona z tabeli)

⬜ brak (18): A05, A06, A15, B15, C07, E03, F05, F06, F08, F09, G08, H02, H13, I04, I06, J05, J06, J07.

🟡 częściowo (29): A04, A07, A13, B05, B07, B11, B14, B17, B21, C02, C03, C06, D05, D11, E01, E08, E15, F04, F11, G01, G03, H04, H05, H11, H16, I03, J10, K03, K04.

---

## 8. Co nieustalone (i dlaczego)

- Które funkcje Spacer.NET są dodatkami względem oryginalnego Spacera II: w repozytorium brak instrukcji oryginału (poza odnośnikiem w dokumentacji ZenKit do `spacerhilfedatei.sph` na wiki worldofgothic.de); `Spacer2.exe` nieuruchamiany.
- Pełna lista pól `oCNpc` w Spacerze: brak pliku `oCNpc.md` w `reference/ZenKit/docs/engine/objects`.
- Czy gra wczytuje 38 klas tworzonych przez `add_object`, dla których nie ma testu wczytania (poza zCVob, zCVobLight, zCVobSound, zCVobStartpoint, zCTrigger, zCMover): brak dowodu; wyniki `build/` nie zawierają takiego przebiegu.
- Czy `pick` w API zwraca materiał geometrii w teście w grze (B02): dowód tylko na poziomie wtyczki (CL 2026-12-13, etap 3) i w opisie APP.md.
- Działanie `compile_geometry(mode=indoor)` w grze (A13).
- Zachowanie świata moda z klasami spoza ZenKit przy zapisie: odrzucenie jest potwierdzone testem na świecie z nieznaną klasą (CL 2026-12-16, ZB-11), ale nie ma w repozytorium prawdziwego świata moda do oceny, czy dane pominięte przez ZenKit dałoby się odtworzyć bajtowo.
- Skutek domyślnych wartości ZenKit dla nowych obiektów w grze (sekcja 2): wniosek ze statycznej analizy nagłówków i dokumentacji, nie z testu w grze.
- Czy wtyczka natywna może wywołać `GenerateStaticWorldLighting` z `bbox` (G-10): Spacer.NET to robi (`World.cpp`), w `zenbridge_plugin.cc` brak parametru regionu; wykonalność w Gothic II potwierdza kod Spacer.NET, nie test ZenBridge.

---

## Dodatek A. Pokrycie klawiszy i makr Spacera

`KeysManager.cpp` definiuje 67 akcji. Mapowanie: ruch kamery (`CAMERA_TRANS_*`) → `move_camera`; `VOB_TRANS_*`/`VOB_ROT_*` → `move_object`/`rotate_object`; `VOB_COPY/CUT/INSERT` → `duplicate_object`/`import_prefab`; `VOB_DELETE` → `delete_object`; `VOB_FLOOR*`/`VOB_ALIGN_TO_GROUND` → `place_on_ground` (🟡); `VOB_RESTORE_POS`, `MULTI_UNDO` → `undo`; `VOB_SET_ZERO_PARENT`, `MULTI_PARENT_CUT` → `reparent_object`; `WP_CREATEFAST`, `WP_TOGGLE` → `add_waypoint`; `LIGHT_RAD_*` → `set_property range`; `TOGGLE_*` (VOby, WayNet, helpery, bbox, niewidoczne, muzyka, screeninfo), `WIN_HIDEALL`, `GAME_MODE`, `OPEN_CONTAINER`, `VOBLIST_COLLECT`, `FASTKEY_OPEN_*`, `TOOL_BBOX_*`, `ROT_MOD_CHANGE`, `CHANGE_VOB_COMPLEX_MOVE`, `FAST_FILTER_IGNOREPFX` → ➖ GUI.

Makra Spacera (`Macros.cpp`): reset, kompilacja światła (vertex/low/mid/high), kompilacja świata (outdoor/indoor, z/bez LOD), load/merge mesh, save mesh, load/merge ZEN, save ZEN (BIN, UC, ASCII) — wszystkie wykonalne poleceniami API poza `reset` (A06), `save UC` (A05) i kompilacją regionalną.

## Dodatek B. 183 eksporty `Extern_*` SpacerNET_Union wg rodzin

Pokrycie wg rodzin (nazwy dosłownie z `Export.cpp`). „Równoważnik" = odpowiednie polecenie ZenBridge.

- **Świat/pliki:** `LoadWorld`, `SaveWorld` → `open_world`/`save_world` (✅/🟡); `LoadMesh`, `MergeMesh` → 🟡 (OBJ); `MergeZen` → `copy_from_world` (🟢); `SaveMesh` → `export_mesh_obj` (🟢); `SaveVobTree`, `OpenVobTree` → prefaby (✅); `ResetWorld` ⬜; `CompileWorld` ✅; `ComplileLight` 🟡 (bez regionu); `IsWorldCompiled`, `IsWorldLoaded`, `GetPolysCount`, `GetOption_CanCompileWorldAgain` → `status`/`geometry_summary` (🟢/➖); `Exit` ➖.
- **VOb i wybór:** `SelectVob`, `SelectVobSync` → `pick` ✅; `RemoveVob` → `delete_object` ✅; `ChangeVobParent`, `MakeGlobalParent`, `CleanGlobalParent`, `RemoveAsParent`, `CanBeGlobalParent` → `reparent_object` ✅/🟢; `GetBBox`, `SetBBox`, `CanEditBboxCurrentVob` → 🟢; `ApplyProps`, `GetClassFields`, `RestorePosition` → `set_property`/`undo` 🟢; `VobNameExist`, `CheckUniqueNameExist` 🟡; `SearchVobs`, `PrepareSearchEntry`, `AddSearchEntry`, `SearchVobList`, `SetSearchVobName` 🟡; `GetConvertSubClasses`, `AddConvertVob` ⬜; `SetRenameOptions` 🟢; `CompareVobsPrepare`, `CompareVobsAfter`, `AddVobsDynCollListCompare` 🟢/➖; `Camera_CreateVobFromPreset`, `CreateVobSpacerCameraStartPos`, `CreateNewVobVisual` 🟡/➖; `SetVobPickFilter`, `SetVobListType`, `SetVisualVobContainer(Active)`, `ToggleVisualVobInfo` ➖.
- **Zaznaczanie grupowe (dokumentowane w `docs/GROUP_SELECTION_API.md`):** `ChangeMultiSelection`, `ClearMultiSelection`, `GetMultiSelectionCount/Vobs`, `SetMultiSelectionFilter/ThroughWalls/TransformMode`, `MoveSelectedVobs`, `RotateSelectedVobs`, `ReparentSelectedVobs`, `CanUndoSelectionMove`, `UndoSelectionMove` → 🟡 (zob. B05).
- **WayNet/FP:** `CreateWaypoint`, `ConnectWP`, `DisconnectWP` ✅; `CreateFreePoint` 🟢; `AnalyseWaynet` 🟢.
- **Światła:** `Light_CreateVob`, `Light_AddPreset`, `Light_DeletePreset`, `Light_QueryPresetData`, `Light_UpdatePresetName`, `Light_UpdatePresetFromLightVob`, `Light_UsePresetOnLightVob`, `Light_ApplyPresetOnLightVobs`, `Light_ApplyPresetChanges`, `Light_ApplyChanges`, `Light_SavePresets`, `Light_DynamicCompile` → własna biblioteka presetów (🟢; plik silnika ⬜).
- **Materiały/UV:** `FillMatListByFilterName`, `FillMat_*`, `FilterMat_SaveFilters`, `Filter_CreateNewMaterial`, `MatFilter_*`, `SetFilterMatActive`, `SelectMat`, `OnExitPolySelectMod`, `SetUV_Settings`, `UV_FindErrors`, `UV_SetPolyRadius` → 🟡 (materiały i UV edytowalne; filtry/grupy ➖).
- **Kamera fabularna i klucze movera:** `CameraRun`, `CameraStop`, `CameraGotoKey`, `CameraGetMaxKey`, `CameraUpdateSpacerTime`, `GetCurrentKey`, `GetMaxKey`, `InsertNewCamera`, `InsertNewSplineKey`, `InsertNewTargetKey`, `InsertPosKeyAtIndex`, `InsertTargetKeyAtIndex`, `RemoveSplineKeyByIndex`, `RemoveTargetKeyByIndex`, `SelectSplineKeyByIndex`, `SelectTargetKeyByIndex`, `OnAddKey`, `OnKeyRemove`, `ResetKeysDefault`, `SendNewKeyPreset`, `SetToKeyPos`, `SetMoverToKey`, `RemoveAllMoverKeysWithSavePosition`, `RemoveAllMoverKeysWithSetZero` → 🟡 (tablica klatek; brak operacji na pojedynczym kluczu).
- **Triggery:** `SendTrigger` ✅ (`engine_trigger_fire`); `CollectTriggerSources` 🟢; `SetCollTrigger` ➖.
- **PFX/przedmioty/spawn:** `GetAllPfx`, `GetInstanceProps` 🟢; `UpdatePFXField`, `CreatePFX`, `CreateNewPFX_Clean`, `PFX_NameExists`, `PfxEditorApplyOnMesh`, `PfxEditorStopEffect`, `KillPFX`, `PlacePfxNearCam`, `RenderPFX`, `SetPFXMotionType` 🟡/➖; `CreateItem`, `RenderItem`, `KillPreviewItem`, `SetLocatorItemType` 🟢/🟡; `Spawn_AddInList`, `Spawn_ClearFuncList`, `Spawn_ClearList`, `Spawn_Collect`, `Spawn_SetRadius` ⬜.
- **Raporty i zasoby:** `ReportCreateAll`, `CallFindSuchVisualsDebug(+Add)`, `CheckBadVisuals`, `SaveVobVisualsUnique`, `SaveVobsVisualToFile`, `VisualIsInVDF`, `Union_FileExists` 🟡/🟢.
- **Widok i czas:** `SetRenderMode` ⬜; `FreezeTime` ✅; `SetTime` ⬜; `ChangeRain` ⬜; `ToggleNoGrass`, `ToggleMusic`, `PlayMusic`, `PlaySound`, `StopAllSounds`, `PlayHero`, `BlockMouse`, `ClearMouseClick`, `SetCameraPos`/`GetCurrentCameraPos` (kamera ✅), `PrintGreen`, `PrintRed` ➖.
- **Makra, ustawienia, język:** `AddMacrosCmd`, `ClearMacrosCmd`, `RunMacrosCmd`, `GetIniKey`, `GetSetting(Str/Float)`, `SetSetting(Str/Float)`, `ClearLangStrings`, `IsGameModActive`, `IsGothic_1` → ➖.

Przypisanie nie jest wyczerpujące co do każdej z 183 nazw; nazwy bez wzmianki to funkcje pomocnicze GUI (➖).

---

## Wyniki liczbowe

- Pozycje: 143 (A 17, B 22, C 9, D 11, E 16, F 11, G 8, H 16, I 10, J 10, K 13).
- Rozkład statusów: ✅ 43, 🟢 41, 🟡 29, ⬜ 18, ➖ 12.
- Klasy VOb: 44 tworzone przez `add_object`; dodane do świata i wczytane przez grę potwierdzono dla 6; pełne pokrycie pól dla 25 z 32 klas z własnymi polami.
- Klasy silnika nieznane ZenKit (Spacer je zna): co najmniej 9 (tabela w sekcji 2), żadna nie występuje w oryginalnych światach NK.
- Reguły kontroli ZEN Spacera: 55; pokryte w pełni 6, częściowo 2.
- Eksporty `Extern_*`: 183 różne nazwy w źródłach (Dodatek B).
