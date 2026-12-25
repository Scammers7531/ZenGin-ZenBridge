"""Wartości domyślne nowych obiektów zgodne z silnikiem i Spacerem (nie z zerami struktur ZenKit).

ZenKit tworzy nowy obiekt z wartościami zerowymi: światło jest wyłączone i czarne, wyzwalacz niczego nie odbiera, dźwięk ma głośność 0,
strefa muzyki jest wyłączona, mover zablokowany. Spacer zapisuje nowe obiekty z wartościami z klasy silnika; źródło poniższych wartości to
dokumentacja formatu (reference/ZenKit/docs/engine/objects, z pliku pomocy Spacera). Test statyczny; zachowanie w grze: scripts/app/scenario_classes.py.
Wartość podana w `properties` przez agenta zawsze ma pierwszeństwo.
"""

_TRIGGER = {"react_to_on_trigger": True, "react_to_on_touch": True, "react_to_on_damage": True, "respond_to_object": True, "respond_to_pc": True,
            "respond_to_npc": True, "start_enabled": True, "max_activation_count": -1, "send_untrigger": True}

ENGINE_DEFAULTS = {
    # on i can_move ZEN zapisuje tylko dla świateł dynamicznych (ZenKit Light.cc), więc dla statycznego (domyślnego) nie ustawiamy ich:
    # wartość spoza pliku nie przeszłaby weryfikacji zapisu. Dla is_static=false patrz with_defaults.
    "zCVobLight": {"is_static": True, "light_type": 0, "quality": 1, "color": [255, 255, 255, 255]},
    "zCVobSound": {"volume": 100.0, "radius": 1200.0, "initially_playing": True, "random_delay": 5.0, "random_delay_var": 2.0, "obstruction": False},
    "zCVobSoundDaytime": {"volume": 100.0, "radius": 1200.0, "initially_playing": True, "random_delay": 5.0, "random_delay_var": 2.0, "obstruction": False},
    "zCTrigger": dict(_TRIGGER),
    "zCTriggerList": dict(_TRIGGER),
    "oCTriggerScript": dict(_TRIGGER),
    "oCTriggerChangeLevel": dict(_TRIGGER),
    # speed i stay_open_time_sec jak w konstruktorze zCMover silnika (0x00610D20); ZenKit daje 0, a mover z prędkością 0 nigdy nie rusza
    "zCMover": {**_TRIGGER, "locked": False, "speed": 0.3, "stay_open_time_sec": 2.0, "speed_mode": 1, "lerp_mode": 1},
    "oCZoneMusic": {"enabled": True, "loop": True, "volume": 100.0, "priority": 0},
    "oCZoneMusicDefault": {"enabled": True, "loop": True, "volume": 100.0, "priority": 0},
    "zCZoneVobFarPlane": {"vob_far_plane_z": 12000.0},
    "zCZoneVobFarPlaneDefault": {"vob_far_plane_z": 12000.0},
    "zCPFXController": {"initially_running": True, "kill_when_done": True},
}

# Pola bazowe VOba (kolizje, statyczność) według oryginalnych światów: modal z OLDWORLD dla każdej klasy (test statyczny na 40 obiektach klasy).
# ZenKit tworzy nowy obiekt z cd_static=cd_dynamic=true, a światła, dźwięki, strefy i efekty w oryginale nie mają kolizji.
_NO_COLLISION = {"cd_static": False, "cd_dynamic": False, "vob_static": False}
_MOB = {"cd_static": False, "cd_dynamic": True, "vob_static": True, "hp": 10, "state_count": 1}
BASE_DEFAULTS = {
    **{c: dict(_NO_COLLISION) for c in ("zCVobLight", "zCVobSound", "zCVobSoundDaytime", "zCVobSpot", "zCVobStartpoint", "zCPFXController",
                                        "oCZoneMusic", "oCZoneMusicDefault", "zCZoneZFog", "zCZoneZFogDefault", "zCZoneVobFarPlane",
                                        "zCZoneVobFarPlaneDefault", "zCCodeMaster", "zCMessageFilter", "zCTrigger", "zCTriggerList")},
    **{c: {"cd_static": False, "cd_dynamic": True, "vob_static": False} for c in ("oCTriggerScript", "oCTriggerChangeLevel")},
    **{c: dict(_MOB) for c in ("oCMobInter", "oCMobDoor", "oCMobBed", "oCMobFire", "oCMobLadder", "oCMobSwitch", "oCMobWheel")},
    "oCMobContainer": {**_MOB, "cd_static": True},
    "zCMover": {"cd_static": False, "cd_dynamic": True, "vob_static": False},
    "oCItem": {"cd_static": True, "cd_dynamic": True, "vob_static": False},
}


# Znaczenie wartości liczbowych pól wyliczeniowych (z nagłówków ZenKit): pole -> {wartość: nazwa}. Klucz: klasa deklarująca i nazwa pola.
ENUM_LABELS = {
    ("VLight", "light_type"): {0: "POINT (kula)", 1: "SPOT (stożek)", 2: "zarezerwowane", 3: "zarezerwowane"},
    ("VLight", "quality"): {0: "HIGH", 1: "MEDIUM", 2: "LOW (najszybsze)"},
    ("VMover", "behavior"): {0: "TOGGLE (każdy sygnał zmienia stan)", 1: "TRIGGER_CONTROL (trigger otwiera, untrigger zamyka)",
                             2: "OPEN_TIME (otwiera na stay_open_time_sec i zamyka)", 3: "LOOP (w pętli)"},
    ("VMover", "lerp_mode"): {0: "LINEAR", 1: "CURVE"},
    ("VMover", "speed_mode"): {0: "CONSTANT", 1: "SLOW_START_END", 2: "SLOW_START", 3: "SLOW_END", 4: "SEGMENT_SLOW_START_END",
                               5: "SEGMENT_SLOW_START", 6: "SEGMENT_SLOW_END"},
    ("VSound", "mode"): {0: "LOOP (w kółko, dopóki gracz w strefie)", 1: "ONCE (raz przy wejściu)", 2: "RANDOM (losowo w strefie)"},
    ("VSound", "volume_type"): {0: "SPHERICAL", 1: "ELLIPSOIDAL"},
    ("VTriggerList", "mode"): {0: "ALL (wszystkie cele)", 1: "NEXT (kolejny cel)", 2: "RANDOM (losowy cel)"},
    ("VMessageFilter", "on_trigger"): {0: "NONE", 1: "TRIGGER", 2: "UNTRIGGER", 3: "ENABLE", 4: "DISABLE", 5: "TOGGLE"},
    ("VMessageFilter", "on_untrigger"): {0: "NONE", 1: "TRIGGER", 2: "UNTRIGGER", 3: "ENABLE", 4: "DISABLE", 5: "TOGGLE"},
    ("VMoverController", "message"): {0: "FIXED_DIRECT", 1: "FIXED_ORDER", 2: "NEXT", 3: "PREVIOUS"},
    ("VTouchDamage", "collision"): {0: "NONE", 1: "BOX"},
}


def with_defaults(vob_type, properties):
    """(properties z domyślnymi, lista nazw dodanych domyślnych). Wartości agenta mają pierwszeństwo."""
    defaults = {**BASE_DEFAULTS.get(vob_type, {}), **ENGINE_DEFAULTS.get(vob_type, {})}
    merged = dict(properties or {})
    applied = []
    if vob_type == "zCVobLight" and merged.get("is_static") is False:
        defaults = {**(defaults or {}), "is_static": False, "on": True, "can_move": False}  # światło dynamiczne: włączone, nieruchome
    if defaults:
        for key, value in defaults.items():
            if key not in merged:
                merged[key] = value
                applied.append(key)
    return merged, applied


def hints(vob_type, properties):
    """Ostrzeżenia o ustawieniach, przy których obiekt nic nie robi. Nie zmieniają obiektu."""
    p = properties or {}
    notes = []
    if vob_type == "zCVobLight" and not p.get("range"):
        notes.append("zCVobLight: range = 0, światło niczego nie oświetli; ustaw properties.range (np. 500–2000) i kolor")
    if vob_type in ("zCVobSound", "zCVobSoundDaytime") and not p.get("sound_name"):
        notes.append(f"{vob_type}: brak sound_name, nic nie będzie grać; ustaw properties.sound_name (nazwa instancji C_SFX)")
    if vob_type == "zCPFXController" and not p.get("pfx_name"):
        notes.append("zCPFXController: brak pfx_name, efekt się nie pojawi")
    if vob_type.startswith(("zCTrigger", "oCTrigger")) and vob_type not in ("zCTriggerWorldStart", "oCTriggerWorldStart") and not p.get("target"):
        notes.append(f"{vob_type}: brak target, wyzwalacz nikogo nie uruchomi")
    return notes
