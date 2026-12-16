# Macierz zgodności funkcjonalnej ze Spacerem II

Stan: 2026-12-16 (uwagi w wierszach 6, 15 i 24 po weryfikacji w silniku; statusy 2, 17, 21 z 2026-12-15; pełna lista funkcji nadal niekompletna). Dokument roboczy służący do oceny gotowości do wydania 1.0 ([decyzja o kryterium wydania](DECISIONS.md)).

## Jak czytać macierz

[English version](SPACER_PARITY_MATRIX.en.md)

**Kryterium 1.0:** pełna równoważność funkcjonalna ze Spacerem II dla Gothic II Noc Kruka, z dostępem programowym dla agentów AI. Nie odtwarzamy GUI, tylko możliwości edytorskie.

**Źródło listy funkcji (test statyczny):** nie dysponujemy kodem ani dokumentacją oryginalnego Spacer2.exe. Listę funkcji zbudowano z eksportów `Extern_*` pluginu SpacerNET_Union (`5b83682d`, 183 unikalne nazwy znalezione w kodzie), który według własnego README oferuje „prawie tę samą funkcjonalność co oryginalny edytor" plus dodatki. **Hipoteza:** Spacer.NET pokrywa funkcje Spacera II. Pozycje dostępne w Spacerze II, a nieobecne w Spacer.NET, trzeba dopisać po przeglądzie dokumentacji G2MDK/Spacera II lub po teście lokalnym.

**Statusy ZenBridge** (tylko dane syntetyczne, nic nie potwierdzono na prawdziwych światach):
- **O** — zrealizowane w backendzie offline (testy jednostkowe),
- **C** — częściowo w backendzie offline,
- **N** — wymaga backendu natywnego (silnik ZenGin), niezaczęte,
- **—** — niezaczęte, możliwe offline,
- **B** — zablokowane do czasu testów na prawdziwych danych Gothica.

Kolumna „Spacer.NET" podaje przykładowe eksporty `Extern_*` jako dowód istnienia funkcji.

| # | Obszar | Spacer.NET (`Extern_*`, przykłady) | ZenBridge | Uwagi |
|---|---|---|---|---|
| 1 | Otwieranie/zapis świata, scalanie, zapis poddrzewa VOb | `LoadWorld`, `SaveWorld`, `MergeZen`, `MergeMesh`, `LoadMesh`, `SaveMesh`, `SaveVobTree`, `OpenVobTree`, `ResetWorld` | C | odczyt i zapis eksperymentalny przez ZenKit; scalanie przez `copy_objects_from` i prefaby; zapis skompilowanego świata wymaga silnika (N) |
| 2 | Kompilacja świata (BSP) i światła | `CompileWorld`, `ComplileLight`, `Light_DynamicCompile`, `IsWorldCompiled` | C | BSP i światło liczy silnik (`compile_world`, `compile_light`). W silniku potwierdzone dla OLDWORLD (zapis `hi`, rozmiar MeshAndBsp zgodny z oryginałem). Geometria własna: BSP z liczników (170 391 węzłów), zapis BIN_SAFE poprawny, otwiera się bez awarii; obraz ciemny, niezweryfikowany (2026-12-15) |
| 3 | Tworzenie/usuwanie VObów, klasy | `CreateItem`, `CreateNewVobVisual`, `RemoveVob`, `AddConvertVob`, `GetConvertSubClasses` | C | 44 klasy tworzone offline; klasy modów i `oCNpc` pełny — B |
| 4 | Edycja właściwości (ogólna, per klasa) | `GetClassFields`, `GetInstanceProps`, `ApplyProps` | C | rejestr właściwości dla ok. 30 klas (w tym filtry, mastery kodu, trzęsienie ziemi, mgła, NPC: pola skalarne, przesłonięcia, listy); pełne właściwości dla każdej klasy przez ASCII_PROPS silnika — N |
| 5 | Zaznaczanie (pojedyncze, wielokrotne, filtry, przez ściany) | `SelectVob`, `ChangeMultiSelection`, `SetMultiSelectionFilter`, `SetVobPickFilter` | C | zaznaczanie danych (`select`); wybór kursorem/promieniem z widoku — N |
| 6 | Transformacje: przesuwanie, obrót, undo ruchu | `MoveSelectedVobs`, `RotateSelectedVobs`, `UndoSelectionMove`, `RestorePosition` | O | undo/redo ogólne. W silniku (2026-12-16): przesunięcie + undo + redo + zapis + ponowne otwarcie dla `zCVob` i `zCMover` (`scripts/native/Invoke-UndoRedoEngineTest.ps1`); obroty sprawdzone tylko offline |
| 7 | Hierarchia: rodzic, globalny rodzic | `ChangeVobParent`, `ReparentSelectedVobs`, `MakeGlobalParent`, `RemoveAsParent`, `CleanGlobalParent` | O | `reparent_object`, `group_objects` |
| 8 | Wyszukiwanie VObów, nazwy, unikalność | `SearchVobs`, `SearchVobList`, `VobNameExist`, `CheckUniqueNameExist`, `SetRenameOptions` | O | `find_vobs`, `rename_object`, `find_references` |
| 9 | BBox | `GetBBox`, `SetBBox`, `CanEditBboxCurrentVob` | O | `set_property` pole `bbox` (z undo); bbox w odcisku świata |
| 10 | WayNet i freepointy | `CreateWaypoint`, `ConnectWP`, `DisconnectWP`, `CreateFreePoint`, `AnalyseWaynet` | O | analiza, ścieżki, scalanie, zmiana nazw |
| 11 | Materiały i filtry materiałów, wybór poligonów | `SelectMat`, `FillMat_*`, `MatFilter_*`, `Filter_CreateNewMaterial`, `OnExitPolySelectMod` | C | edycja materiału po indeksie, `find_polygons` (materiał, tekstura), `set_polygon_material`; wybór poligonów z widoku — N |
| 12 | Wizualizacje: kontrola brakujących, VDF | `CheckBadVisuals`, `VisualIsInVDF`, `SaveVobVisualsUnique`, `CallFindSuchVisualsDebug` | O | `check_world_assets`, katalog VDF |
| 13 | Światła i presety świateł | `Light_CreateVob`, `Light_AddPreset`, `Light_ApplyPresetOnLightVobs`, `Light_SavePresets` | O | biblioteka presetów ZenBridge: `light_presets`, `light_preset_create/set/delete/from_vob/apply`, eksport/import JSON; pełne właściwości świateł. Plik presetów silnika (`LoadLightPresets`) — format niezbadany, B |
| 14 | Efekty cząsteczkowe (PFX) | `CreatePFX`, `GetAllPfx`, `UpdatePFXField`, `PfxEditorApplyOnMesh` | C | VOb z efektem (klasa wizualizacji dobierana po rozszerzeniu: PFX/MDS/MMB/TGA/MRM, test statyczny + zapis zweryfikowany); definicje PFX z `.DAT`: `script_instance` (odczyt pól przez VM ZenKit; test syntetyczny), `check_world_scripts`; edycja definicji PFX (tekst skryptów) — N |
| 15 | Ruchomi (mover): klucze, spline kamery | `InsertNewSplineKey`, `SetMoverToKey`, `RemoveAllMoverKeys*`, `OnAddKey` | C | `keyframes`, `speed_mode`, `lerp_mode` movera. Klatki podążają za przesunięciem, obrotem, duplikacją i prefabem; przesunięcie potwierdzone w silniku (2026-12-16), obrót testem offline; spline kamery — N |
| 16 | Kamera (kamery Spacera, ścieżki) | `CameraRun`, `InsertNewCamera`, `SetCameraPos`, `GetCurrentCameraPos` | C | kamery fabularne zCCSCamera: właściwości, klatki pozycji i celu (`position_frames`, `target_frames`, `camera_add_frame`, `camera_remove_frame`), zapis zweryfikowany syntetycznie; kamera podglądu (`camera_get/set`) — N |
| 17 | Podgląd 3D, tryby renderowania, zrzuty | `SetRenderMode`, `RenderSelectedVob`, `RenderItem`, `RenderPFX` | C | wtyczka: `render`, `preview`, `cam_pose`, zrzuty TGA w silniku. Brak jednolitego interfejsu z backendem offline i wyboru obiektu z widoku (`pick_object` zarezerwowany) |
| 18 | Triggery: źródła, wysyłanie, kolizje | `CollectTriggerSources`, `SendTrigger`, `SetCollTrigger` | C | analiza referencji tekstowych (`find_references`); wysyłanie w silniku — N |
| 19 | Spawn/NPC: listy, promień | `Spawn_Collect`, `Spawn_AddInList`, `Spawn_SetRadius` | B | skrypty Daedalus; katalog symboli i VM są dostępne (`script_load`, `script_find`, `script_instance`), ale listy `Spawn_*` wymagają funkcji zewnętrznych silnika i prawdziwego GOTHIC.DAT — zadanie dla agenta lokalnego, patrz [badanie](research/2026-12-12-daedalus-i-nieznane-klasy.md) |
| 20 | UV i poligony siatki | `UV_FindErrors`, `UV_SetPolyRadius`, `GetPolysCount` | O | `geometry_analysis`, `uv_analysis`, `get_polygon`, `set_polygon_uv`, `transform_uv` (undo, UV w odcisku) |
| 21 | Dźwięk, muzyka, czas, deszcz, trawa | `PlaySound`, `PlayMusic`, `SetTime`, `ChangeRain`, `ToggleNoGrass` | C | dźwięk otoczenia w zasięgu i PFX potwierdzone w grze (ROADMAP B5); czas, deszcz i trawa nie są zaimplementowane |
| 22 | Ustawienia, makra, opcje | `GetSetting*`, `AddMacrosCmd`, `RunMacrosCmd`, `GetIniKey` | C | `batch`, `journal`, `replay` zastępują makra |
| 23 | Porównanie światów/VObów, raporty | `CompareVobsPrepare`, `CompareVobsAfter`, `ReportCreateAll` | O | `compare_worlds`, odciski, `changes` |
| 24 | Prefaby i presety VObów | `Camera_CreateVobFromPreset`, `SendNewKeyPreset` | O | `export/import_prefab` (eksperymentalne). W silniku (2026-12-16): import prefabu światła, pozycja i zasięg zgodne po zapisie i otwarciu (`scripts/native/Invoke-PrefabFunctionalTest.ps1`) |
| 25 | Mody/zasoby: Union, VDF | `Union_FileExists`, `IsGameModActive` | C | VDF/MOD offline; kontekst modu w silniku — N |

## Stan zbiorczy (do aktualizacji po każdym etapie)

- Obszary w pełni offline (O): 6, 7, 8, 9, 10, 12, 13, 20, 23, 24 — **10 z 25**.
- Częściowo (C): 1, 2, 3, 4, 5, 11, 14, 15, 16, 17, 18, 21, 22, 25 — **14 z 25**.
- Wymagają silnika (N): **0 z 25** (obszary 2, 17, 21 przeszły do C po potwierdzeniu w silniku; obszar 16 częściowo offline).
- Niezaczęte (—): 19 — **1 z 25**.
- Status „O" nie oznacza zgodności z Gothic II: potwierdzone tylko na danych syntetycznych.

## Uzupełnienia etapów 9–11 (2026-12-12; testy syntetyczne)

- Obszar 1: `changeset_create`/`changeset_apply` (przenoszenie wybranych zmian bez zapisu ZEN), `export_region_prefab`; zapis nadal eksperymentalny i niepotwierdzony na prawdziwych światach.
- Obszar 3/4: `populate_region`, `scatter_objects`, `array_objects`; `generate_model` i `import_obj_model` (modele proste; ładowanie w grze — B).
- Obszar 10: `navigation_analysis`, `suggest_waypoints`, samokrawędź WayNetu jako ostrzeżenie.
- Obszar 12/25: `asset_mount_game` (archiwa gry i dodatku), `check_visuals` rozróżnia PFX.
- Obszar 14/19: wiele plików DAT naraz (`script_load` z listą, `script_load_dir`).
- Obszar 23: `compare_worlds`, `changeset_create`, `dependency_graph`.
- **Liczby zbiorcze bez zmian (10 O / 11 C / 3 N / 1 B):** nowe możliwości nie zmieniły klasyfikacji żadnego z 25 obszarów; luki wobec Spacera II (poza listą z `Extern_*`) nieznane do czasu przeglądu jego dokumentacji i testu lokalnego.

## Plan uzupełniania

1. Przegląd dokumentacji Spacera II/G2MDK i kodu Spacer.NET, żeby uzupełnić luki między listą `Extern_*` a Spacerem II (hipoteza w nagłówku).
2. Obszary możliwe offline: presety świateł (13), UV (20), spawn (19).
3. Obszary natywne (2, 16, 17, 21, część 4 i 18): backend natywny — zadanie agenta lokalnego, kontrakt: [NATIVE_BACKEND_CONTRACT.md](NATIVE_BACKEND_CONTRACT.md).
4. Po każdym etapie aktualizować tę macierz i `docs/QUEUE_PL.md`.
