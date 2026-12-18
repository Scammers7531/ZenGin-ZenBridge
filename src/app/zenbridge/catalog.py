"""Klasyfikacja poleceń obu backendów w jednolitym API.

Każde polecenie katalogu zenbridge-offline i każde polecenie wtyczki musi być tutaj albo udostępnione, albo wyłączone
z podanym powodem. Pilnują tego testy: nowe polecenie backendu bez wpisu tutaj psuje CI.
"""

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
    "script_list", "script_find", "script_instance", "script_instance_to_daedalus", "check_world_scripts",
    "compare_worlds",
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
    "bulk_duplicate", "duplicate_object", "suggest_waypoints",
}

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


# Polecenie ZenBridge -> (polecenie wtyczki, opis, parametry, czy zmienia stan symulacji w silniku)
ENGINE = {
    "engine_trigger_state": ("trigger_state", "Stan triggera w silniku: cel, liczniki aktywacji.", _name(), False),
    "engine_trigger_fire": ("trigger_fire", "Wyzwala trigger w silniku (jak jego własne OnTrigger). Nie zmienia danych świata.", _name(), True),
    "engine_mover_state": ("mover_state", "Stan movera w silniku: faza ruchu i klatka.", _name(), False),
    "engine_mover_trigger": ("mover_trigger", "Uruchamia ruch movera w silniku. Nie zmienia danych świata.", _name(), True),
    "engine_sound_state": ("sound_state", "Stan obiektu dźwiękowego w silniku po nazwie.", _name(), False),
    "engine_sound_state_at": ("sound_state_at", "Stan obiektu dźwiękowego w silniku najbliższego pozycji (do 5 jednostek).", _xyz(), False),
    "engine_particles_state": ("pfx_state", "Stan emitera cząsteczek w silniku: efekt, liczba cząsteczek.", _name(), False),
    "engine_particles_trigger": ("pfx_trigger", "Uruchamia emiter cząsteczek w silniku.", _name(), True),
    "engine_cutscene_state": ("cscam_state", "Stan odtwarzania kamery fabularnej w silniku.", _name(), False),
    "engine_cutscene_trigger": ("cscam_trigger", "Uruchamia kamerę fabularną w silniku.", _name(), True),
    "engine_mob_state": ("mob_state_at", "Stan obiektu interaktywnego (oCMobInter) najbliższego pozycji (do 150 jednostek).", _xyz(), False),
    "engine_mob_set_state": ("mob_set_state_at", "Ustawia stan obiektu interaktywnego najbliższego pozycji. Nie zmienia danych świata.",
                             {**_xyz(), "state": {"type": "integer", "required": True, "description": "numer stanu"}}, True),
    "engine_hero_position": ("hero_pos", "Pozycja postaci gracza w silniku.", {}, False),
    "engine_hero_teleport": ("hero_teleport", "Teleportuje postać gracza w silniku.", _xyz(), True),
    "engine_hero_walk": ("hero_walk", "Każe postaci gracza przejść do punktu, z kolizjami silnika (sprawdzian, czy da się tam dojść). Postęp: engine_hero_position; zegar świata musi chodzić (engine_world_time frozen=false).", _xyz(), True),
    "engine_npc_spawn": ("npc_spawn", "Wstawia NPC do działającej gry przy punkcie WayNet. Nie trafia do zapisu świata.",
                         {"instance": {"type": "string", "required": True, "description": "instancja C_NPC, np. BAU_901_BAUER"},
                          "waypoint": {"type": "string", "required": True, "description": "nazwa punktu WayNet"}}, True),
    "engine_set_time": ("set_time", "Ustawia godzinę doby w silniku (oCWorldTimer::SetTime). Działa przy zatrzymanym i chodzącym zegarze; wynik odczytywany z silnika.",
                        {"hour": {"type": "integer", "required": True, "description": "godzina 0..23"},
                         "minute": {"type": "integer", "required": True, "description": "minuta 0..59"}}, True),
    "engine_set_rain": ("set_rain", "Włącza albo wyłącza deszcz na niebie zewnętrznym. Wygaszanie jest płynne, gdy smooth_seconds > 0. Silnik nie zachowuje pośredniej intensywności (przy włączonym deszczu waga wynosi 1). Świat wewnętrzny nie ma nieba: zwraca błąd.",
                        {"weight": {"type": "number", "required": True, "description": "0 = deszcz wyłączony, wartość > 0 = włączony (intensywność nie jest respektowana)"},
                         "smooth_seconds": {"type": "number", "required": True, "description": "czas przejścia w sekundach 0..600"}}, True),
    "engine_world_time": ("freeze_world", "Zatrzymuje albo wznawia zegar świata w silniku (podgląd startuje zatrzymany).",
                          {"frozen": {"type": "boolean", "required": True, "description": "true = zegar stoi"}}, True),
}

# Polecenia wtyczki używane przez ZenBridge pod inną nazwą albo celowo niedostępne.
PLUGIN_INTERNAL = {
    "ping": "start i kontrola silnika", "state": "start i kontrola silnika", "open": "refresh_preview",
    "suppress_menu": "refresh_preview", "screen_clear": "refresh_preview", "cam_own": "refresh_preview",
    "cam_look": "set_camera", "cam_info": "observe", "shot": "screenshot i observe", "pick": "pick", "scan": "observe",
    "vob_dump": "refresh_preview (powiązanie identyfikatorów)", "vob_sync": "refresh_preview, object_visibility, preview_model",
    "waypoint_info": "engine_waypoint",
    "mesh_compile": "compile_geometry", "compile_light": "compile_geometry i compile_lighting",
    "compile_light_region": "compile_lighting z region (pudło przekazane silnikowi, zakres niepotwierdzony)",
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
