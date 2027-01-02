"""Klasyfikacja poleceń obu backendów w jednolitym API.

Każde polecenie katalogu zenbridge-offline i każde polecenie wtyczki musi być tutaj albo udostępnione, albo wyłączone
z podanym powodem. Pilnują tego testy: nowe polecenie backendu bez wpisu tutaj psuje CI.
"""

import math

from .errors import ZbError

# ----------------------------------------------------------------- zenbridge-offline

# Zapytania bez skutków ubocznych.
READ = {
    "world_summary", "waynet_summary", "list_freepoints", "freepoint_report", "bsp_summary", "list_materials",
    "geometry_summary", "dependency_graph", "validate_world", "changes", "check_world_assets", "get_polygon",
    "find_polygons", "waynet_analysis", "nearest_waypoints", "waypoint_path", "waypoint_reachable", "find_close_waypoints",
    "light_presets", "raycast", "find_overlaps", "placement_check", "model_preview", "diagnose_world",
    "navigation_analysis", "uv_analysis", "geometry_analysis", "find_near", "find_in_box", "surroundings",
    "find_references", "list_selections", "get_hierarchy", "list_classes", "check_spacer_rules",
    "asset_stats", "asset_list", "asset_info", "asset_mounts", "asset_duplicates", "asset_compare", "asset_dependencies",
    "asset_resolve",
    "script_list", "script_find", "script_instance", "script_collect_spawns", "script_instance_to_daedalus", "check_world_scripts",
    "compare_worlds", "query_objects", "unknown_objects",
}

# Zmieniają stan pomocniczy sesji (zaznaczenia, presety, zamontowane zasoby, wczytane skrypty), ale nie świat.
# Nie tworzą rewizji; są odtwarzane po awarii backendu.
STATE = {
    "select", "delete_selection", "light_preset_create", "light_preset_set", "light_preset_delete", "light_preset_from_vob",
    "light_presets_import", "asset_mount", "asset_mount_game", "script_load", "script_load_dir", "script_unload",
}

# Zmieniają świat: każde wywołanie, które coś zmieniło, jest jedną rewizją i jednym krokiem undo.
MUTATE = {
    "set_material", "camera_add_frame", "camera_remove_frame", "set_polygon_uv", "transform_uv", "set_polygon_material",
    "rename_waypoints_prefix", "merge_waypoints", "light_preset_apply", "waynet_import", "place_on_ground", "import_prefab",
    "repair_world", "array_objects", "scatter_objects", "populate_region", "changeset_apply", "bulk_set_property",
    "bulk_move", "reparent_object", "rename_object", "group_objects", "rotate_group", "replace_in_property", "bulk_remove",
    "set_unknown_field", "add_engine_object", "remove_unknown_object", "bulk_duplicate", "duplicate_object", "suggest_waypoints", "bulk_reparent", "bulk_rename", "convert_object",
}

# Zmieniają skompilowaną siatkę: warsztat geometrii otwarty wcześniej przestaje być aktualny.
MESH_EDITS = {"set_material", "set_polygon_uv", "transform_uv", "set_polygon_material"}

# Zapisują pliki. Wartość: nazwy parametrów ze ścieżką wyjściową; program ogranicza je do katalogu exports/.
EXPORT = {
    "export_mesh_obj": ("output",),
    "asset_export": ("output",),
    "asset_extract": ("directory",),
    "asset_thumbnail": ("output",),
    "asset_create_archive": ("output",),
    "export_prefab": ("output",),
    "export_region_prefab": ("output",),
    "import_obj_model": ("output",),
    "generate_model": ("output", "msh_output"),
    "waynet_export": ("output",),
    "light_presets_export": ("path",),
}

# Obsługiwane przez odpowiednie polecenie ZenBridge albo celowo niedostępne.
OFFLINE_EXCLUDED = {
    "capabilities": "zastąpione przez describe",
    "describe_command": "zastąpione przez describe z parametrem command",
    "backend_info": "zastąpione przez status",
    "batch": "polecenia wysyła się pojedynczo; każde jest atomowe i ma własny krok undo",
    "journal": "dziennik prowadzi ZenBridge na potrzeby odtwarzania po awarii",
    "replay": "odtwarzanie po awarii wykonuje ZenBridge",
    "open_world": "polecenie ZenBridge open_world (praca na kopii roboczej)",
    "close_world": "polecenie ZenBridge close_world",
    "begin_edit": "sesją edycji zarządza ZenBridge",
    "commit_edit": "sesją edycji zarządza ZenBridge",
    "rollback_edit": "sesją edycji zarządza ZenBridge; do wycofywania służy undo",
    "undo": "polecenie ZenBridge undo (śledzi rewizje)",
    "redo": "polecenie ZenBridge redo (śledzi rewizje)",
    "export_preview": "używane przez refresh_preview",
    "source_integrity": "polecenie ZenBridge source_integrity",
    "accept_source_losses": "polecenie ZenBridge accept_source_losses (zgoda jest odtwarzana po awarii backendu)",
    "save_experimental": "polecenie ZenBridge save_world (kopia zapasowa, weryfikacja, katalog saves)",
    "changeset_create": "polecenie ZenBridge compare_with (druga sesja jest otwierana i zamykana automatycznie)",
    "copy_objects": "polecenie ZenBridge copy_from_world (druga sesja jest otwierana i zamykana automatycznie)",
    "replace_world_geometry": "używane przez compile_geometry i compile_lighting; geometrię wolno podmienić tylko na wynik kompilatora silnika",
    # Odpowiedniki o tej samej funkcji pod nazwą ZenBridge:
    "find_vobs": "polecenie ZenBridge find_objects",
    "get_object": "polecenie ZenBridge get_object",
    "list_properties": "polecenie ZenBridge list_properties",
    "add_object": "polecenie ZenBridge add_object",
    "move_object": "polecenie ZenBridge move_object",
    "rotate_object": "polecenie ZenBridge rotate_object",
    "remove_object": "polecenie ZenBridge delete_object",
    "set_property": "polecenie ZenBridge set_property",
    "list_waypoints": "polecenie ZenBridge list_waypoints",
    "add_waypoint": "polecenie ZenBridge add_waypoint",
    "set_waypoint": "polecenie ZenBridge set_waypoint",
    "remove_waypoint": "polecenie ZenBridge remove_waypoint",
    "connect_waypoints": "polecenie ZenBridge connect_waypoints",
    "disconnect_waypoints": "polecenie ZenBridge disconnect_waypoints",
}


def offline_exposed():
    return READ | STATE | MUTATE | set(EXPORT)


# --------------------------------------------------------------- wtyczka silnika

def _name():
    return {"name": {"type": "string", "required": True, "description": "nazwa VOba w silniku (bez spacji)"}}


def _xyz():
    return {"position": {"type": "vec3", "required": True, "description": "pozycja [x,y,z] w świecie"}}


# Rośliny ukrywane przez engine_vegetation: fragmenty nazw z listy AB_NoGrass (SpacerNET_Union), zebrane w rodziny.
VEGETATION = ("GRASS", "WEED", "FARN", "FERN", "BUSH", "UNTERHOLZ", "NW_CAVE_PLANTS", "NATURE_SIDEPLANT", "ADDON_PLANTS")


# Polecenie ZenBridge -> (polecenie wtyczki, opis, parametry, czy zmienia stan symulacji w silniku)
ENGINE = {
    "engine_trigger_state": ("trigger_state", "Stan triggera w silniku: cel, liczniki aktywacji.", _name(), False),
    "engine_trigger_fire": ("trigger_fire", "Wyzwala trigger w silniku (jak jego własne OnTrigger). Nie zmienia danych świata.", _name(), True),
    "engine_mover_state": ("mover_state", "Stan movera w silniku: faza ruchu, klatka i rzeczywiste położenie (position). Sama klatka nie dowodzi ruchu: zablokowany mover też dochodzi do ostatniej.", _name(), False),
    "engine_mover_trigger": ("mover_trigger", "Uruchamia ruch movera w silniku. Nie zmienia danych świata.", _name(), True),
    "engine_sound_state": ("sound_state", "Stan obiektu dźwiękowego w silniku po nazwie.", _name(), False),
    "engine_sound_state_at": ("sound_state_at", "Stan obiektu dźwiękowego w silniku najbliższego pozycji (do 5 jednostek).", _xyz(), False),
    "engine_particles_state": ("pfx_state", "Stan emitera cząsteczek w silniku: efekt, liczba cząsteczek.", _name(), False),
    "engine_particles_trigger": ("pfx_trigger", "Uruchamia emiter cząsteczek w silniku.", _name(), True),
    "engine_pfx_preview": ("pfx_preview", "Podgląd efektu PFX (preset emitera z PARTICLEFX.DAT) w punkcie świata, z opcjonalnymi nadpisaniami parametrów emitera. Nadpisania dotyczą tylko podglądu: engine_pfx_preview_stop albo zmiana świata przywraca wartości z pliku gry. Wymaga uruchomionego podglądu.",
                           {"name": {"type": "string", "required": True, "description": "nazwa instancji PFX z PARTICLEFX.DAT, np. MAGICSUN (bez spacji)"},
                            **_xyz(),
                            "overrides": {"type": "object", "required": False, "description": "pola emitera do nadpisania, np. {\"ppsValue\": 40, \"visSizeStart\": [2, 2]}; nazwy i zakresy: engine_pfx_emitter"}}, True),
    "engine_pfx_preview_stop": ("pfx_preview_stop", "Zatrzymuje podgląd PFX, usuwa jego obiekt i przywraca wartości presetu.", {}, True),
    "engine_pfx_preview_state": ("pfx_preview_state", "Stan podglądu PFX: czy aktywny, liczba żywych cząsteczek, liczba nadpisanych pól.", {}, False),
    "engine_render_mode": ("render_mode", "Tryb rysowania poligonów w silniku: material, material_wire, flat albo wire. Dotyczy tylko podglądu, nie zmienia świata.",
                           {"mode": {"type": "string", "required": True, "description": "material | material_wire | flat | wire"}}, False),
    "engine_fog": ("fog", "Mgła w podglądzie (menu Fogging Spacera II). Nie zmienia świata; mgłę świata ustawiają strefy zCZoneZFog.",
                   {"enabled": {"type": "boolean", "required": True, "description": "false = widok bez mgły"}}, False),
    "engine_vegetation": ("visual_visibility", "Ukrywa trawę, krzewy i paprocie w podglądzie, żeby odsłonić teren (odpowiednik No grass w Spacerze). Nie zmienia świata; pełne wczytanie podglądu przywraca wszystko.",
                          {"visible": {"type": "boolean", "required": True, "description": "false = ukryj, true = przywróć ukryte"},
                           "percent": {"type": "integer", "required": False, "description": "jaką część pasujących obiektów ukryć, 0..100 (domyślnie 100)"},
                           "visuals": {"type": "array", "required": False, "description": "fragmenty nazw wizualizacji zamiast domyślnej listy roślin, np. [\"NW_NATURE_GRASS\"]"}}, False),
    "engine_mover_goto": ("mover_goto", "Stawia movera w podglądzie na wskazanym kluczu, bez ruchu i bez zmiany danych świata.",
                          {**_name(), "key": {"type": "integer", "required": True, "description": "numer klucza od 0"}}, True),
    "engine_class_visibility": ("class_visibility", "Widoczność wizualizacji VObów wybranych klas silnika w podglądzie (np. zCVob). Nie zmienia danych świata.",
                               {"classes": {"type": "string", "required": True, "description": "nazwy klas silnika po przecinku, np. zCVob,zCVobLight"},
                                "visible": {"type": "boolean", "required": True, "description": "true = widoczne"}}, False),
    "engine_pfx_emitter": ("pfx_emitter", "Wartości pól presetu emitera PFX, których faktycznie używa silnik.",
                           {"name": {"type": "string", "required": True, "description": "nazwa instancji PFX z PARTICLEFX.DAT (bez spacji)"}}, False),
    "engine_dialog_cameras": ("dialog_cams", "Kamery dialogowe wczytane przez silnik z DialogCams.zen: nazwa, liczba kluczy, pierwsza pozycja i cel. Edycja pliku: camera_presets_import i camera_presets_export.", {}, False),
    "engine_cutscene_state": ("cscam_state", "Stan odtwarzania kamery fabularnej w silniku.", _name(), False),
    "engine_cutscene_trigger": ("cscam_trigger", "Uruchamia kamerę fabularną w silniku.", _name(), True),
    "engine_mob_state": ("mob_state_at", "Stan obiektu interaktywnego (oCMobInter) najbliższego pozycji (do 150 jednostek).", _xyz(), False),
    "engine_mob_set_state": ("mob_set_state_at", "Ustawia stan obiektu interaktywnego najbliższego pozycji. Nie zmienia danych świata.",
                             {**_xyz(), "state": {"type": "integer", "required": True, "description": "numer stanu"}}, True),
    "engine_hero_position": ("hero_pos", "Pozycja postaci gracza w silniku.", {}, False),
    "engine_hero_teleport": ("hero_teleport", "Teleportuje postać gracza w silniku.", _xyz(), True),
    "engine_hero_walk": ("hero_walk", "Każe postaci gracza przejść do punktu, z kolizjami silnika (sprawdzian, czy da się tam dojść). Postęp: engine_hero_position; zegar świata musi chodzić (engine_world_time frozen=false).",
                         {**_xyz(), "turn_first": {"type": "boolean", "required": False, "description": "true = postać od razu zwraca się do celu; do wnętrz. Domyślnie skręca w biegu łukiem ok. 1,5 m"}}, True),
    "engine_hero_use": ("hero_use", "Każe postaci gracza użyć obiektu interaktywnego najbliższego punktu (do 150 jednostek), tak jak AI_UseMob w skryptach: łóżko, krzesło, skrzynia, dźwignia, piec. Postęp i wynik: engine_hero_state; zegar świata musi chodzić.",
                        {**_xyz(), "state": {"type": "integer", "required": False, "description": "stan docelowy obiektu; domyślnie 1, a -1 = odejść od obiektu. Przy dźwigni postać staje w stanie 0 i czeka: powtórz polecenie, żeby ją przestawiła"}}, True),
    "engine_mob_spots": ("mob_spots", "Miejsca, z których postać może użyć obiektu interaktywnego najbliższego punktu (do 150 jednostek). Gracz musi stać najwyżej 150 od wolnego miejsca i mieć do niego odsłoniętą drogę; usable_from_here mówi, czy silnik uznaje obecne położenie postaci za dobre.", _xyz(), False),
    "engine_hero_press": ("hero_press", "Wciska klawisz gracza przy obiekcie, którego postać właśnie używa; resztę robi kod gry. Z hold klawisz jest trzymany podany czas: up/down prowadzi postać po drabinie, a bez używanego obiektu postać idzie. Bez hold jedno naciśnięcie, left/right: kolejny ruch wytrychem w zamku, action: przełożenie wybranej rzeczy z otwartej skrzyni do ekwipunku. W otwartym menu (rozmowa, mikstury, kucie; pole menu w engine_hero_state) up/down zmienia pozycję, a action ją zatwierdza.",
                          {"key": {"type": "string", "required": True, "description": "klawisz: left, right, up, down albo action"},
                           "hold": {"type": "number", "required": False, "description": "sekundy trzymania, 0..60; polecenie wraca od razu, a zegar świata musi chodzić"}}, True),
    "engine_hero_talent": ("hero_talent", "Ustawia umiejętność postaci gracza w działającej grze, do prób (np. 5 = otwieranie zamków). Nie zmienia świata ani plików.",
                           {"talent": {"type": "integer", "required": True, "description": "numer talentu 1..21"}, "level": {"type": "integer", "required": True, "description": "poziom 0..3"}}, True),
    "engine_hero_take": ("hero_take", "Każe postaci gracza podnieść przedmiot najbliższy punktu (do 150 jednostek), tak jak AI_TakeItem. Wynik: ekwipunek w engine_hero_state.", _xyz(), True),
    "engine_hero_state": ("hero_state", "Postać gracza w silniku: pozycja, życie, używany obiekt z jego stanem i zawartością, liczba poleceń w kolejce, ekwipunek.", {}, False),
    "engine_npc_spawn": ("npc_spawn", "Wstawia NPC do działającej gry przy punkcie WayNet. Nie trafia do zapisu świata.",
                         {"instance": {"type": "string", "required": True, "description": "instancja C_NPC, np. BAU_901_BAUER"},
                          "waypoint": {"type": "string", "required": True, "description": "nazwa punktu WayNet"}}, True),
    "engine_npc_list": ("npc_list", "Do 16 NPC najbliższych graczowi w działającej grze: instancja, pozycja, stan AI, życie. Tylko odczyt.", {}, False),
    "engine_game_save": ("game_save", "Zapisuje grę funkcją silnika do wskazanego slotu w KOPII gry i zwraca opis stanu (świat, gracz, liczby obiektów). Służy do sprawdzenia, czy świat przeżywa zapis i wczytanie.",
                         {"slot": {"type": "integer", "required": True, "description": "slot 1..20; istniejący zapis wymaga overwrite"},
                          "overwrite": {"type": "boolean", "required": False, "description": "true = nadpisz istniejący slot"}}, True),
    "engine_game_load": ("game_load", "Wczytuje grę ze slotu w KOPII gry i zwraca opis stanu do porównania z engine_game_save. Potem podgląd jest nieaktualny: wywołaj refresh_preview.",
                         {"slot": {"type": "integer", "required": True, "description": "slot 1..20 zapisany wcześniej przez engine_game_save"}}, True),
    "engine_set_time": ("set_time", "Ustawia godzinę doby w silniku (oCWorldTimer::SetTime). Działa przy zatrzymanym i chodzącym zegarze; wynik odczytywany z silnika.",
                        {"hour": {"type": "integer", "required": True, "description": "godzina 0..23"},
                         "minute": {"type": "integer", "required": True, "description": "minuta 0..59"}}, True),
    "engine_set_rain": ("set_rain", "Włącza albo wyłącza deszcz na niebie zewnętrznym. Wygaszanie jest płynne, gdy smooth_seconds > 0. Silnik sam przełącza deszcz między 0 a 1; pośrednią intensywność ustawia engine_rain_hold. Świat wewnętrzny nie ma nieba: zwraca błąd.",
                        {"weight": {"type": "number", "required": True, "description": "0 = deszcz wyłączony, wartość > 0 = włączony (pośrednia intensywność: engine_rain_hold)"},
                         "smooth_seconds": {"type": "number", "required": True, "description": "czas przejścia w sekundach rzeczywistych, 0..600 (doba gry trwa ok. 6000 s; 0 = natychmiast)"}}, True),
    "engine_rain_hold": ("rain_hold", "Utrzymuje pośrednią intensywność deszczu (waga 0..1) w każdej klatce, mimo że silnik sam przełącza deszcz między 0 a 1. Wymaga włączonego deszczu (engine_set_rain). Odczyt: weight_now i effect_weight. Trwa do engine_rain_hold_off.",
                         {"weight": {"type": "number", "required": True, "description": "intensywność 0..1 (0 = bez deszczu, 1 = pełny deszcz)"}}, True),
    "engine_rain_hold_off": ("rain_hold", "Wyłącza pośrednią intensywność deszczu; silnik wraca do własnego przełączania.", {}, True),
    "engine_world_time": ("freeze_world", "Zatrzymuje albo wznawia zegar świata w silniku (podgląd startuje zatrzymany).",
                          {"frozen": {"type": "boolean", "required": True, "description": "true = zegar stoi"}}, True),
}

# Pola emitera PFX, które podgląd może nadpisać: nazwa -> (rodzaj, dolna granica, górna granica).
# Rodzaje: float, int, vec2 (2 liczby), vec3 (3 liczby). Ta sama lista jest w pfx_preview::kFields wtyczki;
# test w tests/app porównuje obie listy.
PFX_FIELDS = {
    "ppsValue": ("float", 0.0, 500.0), "ppsIsLooping": ("int", 0.0, 1.0),
    "ppsCreateEmDelay": ("float", 0.0, 60.0), "lspPartAvg": ("float", 0.0, 60.0), "lspPartVar": ("float", 0.0, 60.0),
    "velAvg": ("float", -1000.0, 1000.0), "velVar": ("float", 0.0, 1000.0),
    "shpCircleSphereRadius": ("float", 0.0, 10000.0), "shpLineBoxDim": ("vec3", -10000.0, 10000.0),
    "shpOffsetVec": ("vec3", -10000.0, 10000.0), "flyGravity": ("vec3", -10000.0, 10000.0),
    "dirAngleHead": ("float", -360.0, 360.0), "dirAngleHeadVar": ("float", 0.0, 360.0),
    "dirAngleElev": ("float", -360.0, 360.0), "dirAngleElevVar": ("float", 0.0, 360.0),
    "visSizeStart": ("vec2", 0.0, 10000.0), "visSizeEndScale": ("float", 0.0, 100.0),
    "visAlphaStart": ("float", 0.0, 1.0), "visAlphaEnd": ("float", 0.0, 1.0),
    "visTexColorRGBAStart": ("vec3", 0.0, 255.0), "visTexColorRGBAEnd": ("vec3", 0.0, 255.0),
    "visTexAniFPS": ("float", 0.0, 120.0), "trlWidth": ("float", 0.0, 1000.0),
}


def pfx_override_text(overrides):
    """Tekst nadpisań dla wtyczki: „nazwa=v” albo „nazwa=x:y:z”, pola po przecinku; brak nadpisań to „-”.

    Sprawdza nazwy, liczbę wartości i zakresy tak jak wtyczka (która i tak odrzuci błędne dane).
    """
    if not overrides:
        return "-"
    if not isinstance(overrides, dict):
        raise ZbError("invalid_params", "overrides: obiekt z polami emitera, np. {\"ppsValue\": 40}")
    parts = []
    for name, value in overrides.items():
        if name not in PFX_FIELDS:
            raise ZbError("invalid_params", f"nieznane pole emitera PFX: {name}")
        kind, lo, hi = PFX_FIELDS[name]
        width = {"float": 1, "int": 1, "vec2": 2, "vec3": 3}[kind]
        values = list(value) if isinstance(value, (list, tuple)) else [value]
        if len(values) != width or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
            raise ZbError("invalid_params", f"pole {name}: {width} liczba(y) liczbowa(e) w zakresie {lo}..{hi}")
        if any(not lo <= v <= hi for v in values) or (kind == "int" and values[0] != int(values[0])):
            raise ZbError("invalid_params", f"pole {name}: wartość poza zakresem {lo}..{hi}")
        text = str(int(values[0])) if kind == "int" else ":".join(repr(float(v)) for v in values)
        parts.append(f"{name}={text}")
    return ",".join(parts)


# Polecenia wtyczki używane przez ZenBridge pod inną nazwą albo celowo niedostępne.
PLUGIN_INTERNAL = {
    "ping": "start i kontrola silnika", "state": "start i kontrola silnika", "open": "refresh_preview",
    "class_list": "diagnostyka: lista klas silnika, źródło tabeli src/offline/engine_classes.cc (agentowi służą list_classes i add_engine_object)",
    "class_template": "diagnostyka: domyślny obiekt klasy zarchiwizowany przez silnik, źródło tabeli src/offline/engine_classes.cc",
    "rain_hold": "engine_rain_hold i engine_rain_hold_off (pośrednia intensywność deszczu, G-14)",
    "rain_state": "diagnostyka G-14: odczyt pola deszczu (scripts/app/scenario_rain_direct.py)",
    "light_dump": "diagnostyka G-10: tylko odczyt wierzchołków i map świateł do pliku (scripts/app/diag_region_polygons.py, 2026-12-20)",
    "memstat": "diagnostyka G-10: tylko odczyt pamięci prywatnej procesu obsługującego polecenia (scripts/app/diag_region_memory.py, 2026-12-20)",
    "sky_refresh": "diagnostyka G-18: UpdateWorldDependencies na niebie po zmianie pory dnia (scripts/app/diag_sky_refresh.py); bez wpływu na jasność (2026-12-20)",
    "set_rain_direct": "eksperyment G-14, nieudany: zapis pola bez funkcji silnika (scripts/app/scenario_rain_direct.py)",
    "suppress_menu": "refresh_preview", "screen_clear": "refresh_preview", "cam_own": "refresh_preview",
    "cam_look": "set_camera", "cam_info": "observe", "shot": "screenshot i observe", "pick": "pick", "scan": "observe",
    "vob_dump": "refresh_preview (powiązanie identyfikatorów)", "vob_sync": "refresh_preview, object_visibility, preview_model",
    "waypoint_info": "engine_waypoint",
    "mesh_compile": "compile_geometry", "compile_light": "compile_geometry i compile_lighting",
    "vob_sectors": "diagnostyka F05: tylko odczyt, sektor każdego VOba wg silnika (scripts/app/diag_light_sectors.py, 2026-12-21)",
    "material_dump": "diagnostyka P1: tylko odczyt, żywe materiały, ich użytkownicy i liczby obiektów silnika (scripts/app/scenario_material_state.py, 2026-12-24)",
    "open_keep_materials": "kontrola negatywna testów: wczytuje świat z błędem sprzed poprawki P1, nie do pracy (scripts/app/scenario_material_state.py, 2026-12-24)",
    "mem_report": "diagnostyka A-03: tylko odczyt, skąd bierze się pamięć gry (scripts/app/scenario_world_reloads.py)",
    "mem_sample": "diagnostyka A-03: tylko odczyt, zawartość bloków sterty o podanym rozmiarze",
    "log_probe": "engine_load_check i regression.py: znacznik Fault przez dziennik silnika, dowód, że kanał dziennika działa (2027-01-01)",
    "mem_purge": "diagnostyka A-03: opróżnia pamięci podręczne zasobów silnika",
    "mem_reclaim": "kontrola negatywna testów A-03: wyłącza sprzątanie po silniku przy podmianie świata",
    "sector_dump": "diagnostyka F05: tylko odczyt, sektory i liście drzewa BSP w silniku (scripts/app/diag_light_sectors.py, 2026-12-21)",
    "compile_light_region": "compile_lighting z region (silnik liczy cały świat, poza pudłem wraca poprzedni stan; G-10)",
    "save_world_compiled": "compile_geometry i compile_lighting (zapis pliku pośredniego; do sesji trafia tylko MeshAndBsp)",
}
PLUGIN_EXCLUDED = {
    "render": "klatka jest renderowana przez screenshot",
    "vob_add_named": "zastąpione przez add_object + refresh_preview", "vob_add_visual": "zastąpione przez add_object + refresh_preview",
    "vob_add": "zastąpione przez add_object + refresh_preview", "vob_remove_added": "zastąpione przez delete_object + refresh_preview",
    "vob_rotate": "zastąpione przez rotate_object + refresh_preview", "vob_place": "zastąpione przez move_object + refresh_preview",
    "vob_move": "zastąpione przez move_object + refresh_preview", "vob_show": "zastąpione przez object_visibility",
    "vob_show_idx": "zastąpione przez object_visibility", "active_move": "narzędzie diagnostyczne wtyczki",
    "active_copy_matrix": "narzędzie diagnostyczne wtyczki", "vob_in_front": "narzędzie diagnostyczne wtyczki",
    "save_world": "silnik zapisuje z pominięciem weryfikacji; zapis świata to save_world ZenBridge",
    "save_world_nohero": "silnik zapisuje z pominięciem weryfikacji; zapis świata to save_world ZenBridge",
    "compile_world": "zastąpione przez compile_geometry: kompiluje ze źródłowej geometrii, a nie ze świata już skompilowanego",
    "export_bsp_3ds": "kończy się awarią silnika na światach skompilowanych; siatkę eksportuje export_mesh_obj",
    "camera_farclip": "narzędzie diagnostyczne wtyczki", "camera_matrix": "zastąpione przez observe (parametry kamery)",
    "camera_pos": "zastąpione przez observe", "camera_move": "zastąpione przez move_camera",
    "cam_pose": "zastąpione przez frame_view", "cam_near": "zastąpione przez frame_view",
    "project": "zastąpione przez project_points", "raycast": "zastąpione przez raycast (backend offline) i pick",
    "pick_grid": "zastąpione przez observe", "preview": "zastąpione przez observe",
    "vob_bbox": "zastąpione przez measure_object", "vob_info": "zastąpione przez engine_object i engine_find",
    "list_vobs": "zastąpione przez engine_find i vob_dump",
    "vob_archive": "zastąpione przez get_object; archiwizator silnika wycieka pamięć przy każdym wywołaniu",
    "vob_archive_at": "zastąpione przez get_object; archiwizator silnika wycieka pamięć przy każdym wywołaniu",
    "hero_move": "zastąpione przez engine_hero_teleport",
    "screen_views": "diagnostyka interfejsu gry", "remove_menu_views": "diagnostyka interfejsu gry",
    "drop_menu": "diagnostyka interfejsu gry", "close_menu": "diagnostyka interfejsu gry",
    "spawn_ranges_restore": "narzędzie diagnostyczne wtyczki", "spawn_hook": "narzędzie diagnostyczne wtyczki",
}


def plugin_commands_known():
    return {spec[0] for spec in ENGINE.values()} | set(PLUGIN_INTERNAL) | set(PLUGIN_EXCLUDED)
