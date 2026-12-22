# Menu oryginalnego Spacera II a ZenBridge

[English version](SPACER2_MENU.en.md)

Stan: 2026-12-22. Dotychczasowy audyt opierał się na Spacer.NET. To porównanie pochodzi z zasobów samego `Spacer2.exe` (5 menu, 50 okien, 38 tablic tekstów), odczytanych jako dane, bez uruchamiania programu.

## F09: kontroler nieba nie jest brakiem

- W żadnym menu, oknie ani tekście Spacera II nie ma nieba, pogody ani deszczu. To samo przeszukanie znajduje jego pozostałe funkcje, m.in. światła i presety, więc wynik nie bierze się z pustego przeszukania.
- W wykonywalnym pliku nazwy nieba (`zCSkyControler_Outdoor`, `rainWeight`, `masterTime`) pochodzą tylko z silnika.
- Silnik zapisuje kontroler wyłącznie w zapisach gry. To stan chwilowy: czas, siła i pora deszczu, błyskawice. W sześciu światach gry nie występuje ani razu.
- Wygląd nieba (kolory dnia, słońce, księżyc) ustawia sekcja `[SKY_OUTDOOR]` w `Gothic.ini`, a nie edytor świata. Spacer.NET dodaje tylko włączanie deszczu.
- ZenBridge ma więcej: `engine_set_time`, `engine_set_rain`, `engine_rain_hold`. Mgłę w świecie edytuje się przez `zCZoneZFog`.

## Menu główne

| Spacer II | ZenBridge | Stan |
|---|---|---|
| Reset, Open ZEN, Save ZEN, Quick Save/Open tmp | `new_world`, `close_world`, `open_world`, `save_world` | jest |
| Merge ZEN | `copy_from_world`, `import_prefab` | jest |
| Open Mesh, Merge Mesh | `geometry_open`, `geometry_import_3ds`, `geometry_import_obj` | jest |
| Save Mesh | `export_mesh_obj` (OBJ zamiast 3DS) | jest, inny format |
| Compile World, Compile Light | `compile_geometry`, `compile_lighting` | jest |
| Reparse Script, Call Startupscript | `script_load_dir`, `spawn_collect` (zbiera spawn bez wstawiania do świata) | częściowo |
| Reload ParticleFX | `engine_pfx_preview` z nadpisaniami; nowy `PARTICLEFX.DAT` wymaga ponownego startu podglądu | częściowo |
| Information, Analyse World, Analyse Waynet | `world_summary`, `check_spacer_rules`, `diagnose_world`, `waynet_analysis`, `navigation_analysis` | jest |
| Play the game | `engine_world_time(frozen=false)` i sterowanie bohaterem | jest |
| Position, Goto Origin, Toggle Camera-Position | `set_camera`, `move_camera`, `status` | jest |
| Wireframe | `engine_render_mode` | jest |
| Toggle Invisible Vobs | `engine_class_visibility` (według klasy) | częściowo |
| Boundingboxes, Waynet, Cam-Splines | dane i położenie na klatce (`observe`, `project_points`, `measure_object`), bez rysowania nakładki na zrzucie | częściowo |
| **Fogging** | **brak przełącznika mgły w podglądzie** | **brak** |
| Bilinear Filtering, Toggle Sound | brak; nie zmienia świata ani nie pomaga agentowi | brak |
| Presety, konwersja obiektów, kontener VObów | presety świateł, kamery dialogowe, `convert_object`, `select` i polecenia `bulk_*` | jest |
| Let fall down | `place_on_ground` (geometria zamiast fizyki) | jest |
| Macros | skrypt agenta przez stdio albo HTTP | jest inaczej |
| Cutscene-Sequencer, OutputUnits | poza zakresem edycji lokacji | poza zakresem |
| Okna, konsola, układ paneli | klasyczny interfejs, którego nie odtwarzamy ([DECISIONS.md](DECISIONS.md)) | nie dotyczy |

**Wniosek:** porównanie nie wykazało braku w edycji ani w danych świata. Jedyny nowy, wcześniej nieodnotowany brak to przełącznik mgły w podglądzie. Nie wpływa na zapisany świat.
