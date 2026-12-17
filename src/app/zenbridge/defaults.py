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
    "zCVobLight": {"is_static": True, "light_type": 0, "quality": 0, "color": [255, 255, 255, 255]},
    "zCVobSound": {"volume": 100.0, "radius": 1200.0, "initially_playing": True, "random_delay": 5.0, "random_delay_var": 2.0, "obstruction": False},
    "zCVobSoundDaytime": {"volume": 100.0, "radius": 1200.0, "initially_playing": True, "random_delay": 5.0, "random_delay_var": 2.0, "obstruction": False},
    "zCTrigger": dict(_TRIGGER),
    "zCTriggerList": dict(_TRIGGER),
    "oCTriggerScript": dict(_TRIGGER),
    "oCTriggerChangeLevel": dict(_TRIGGER),
    "zCMover": {**_TRIGGER, "locked": False},
    "oCZoneMusic": {"enabled": True, "loop": True, "volume": 100.0, "priority": 0},
    "oCZoneMusicDefault": {"enabled": True, "loop": True, "volume": 100.0, "priority": 0},
    "zCZoneVobFarPlane": {"vob_far_plane_z": 12000.0},
    "zCZoneVobFarPlaneDefault": {"vob_far_plane_z": 12000.0},
    "zCPFXController": {"initially_running": True, "kill_when_done": True},
}


def with_defaults(vob_type, properties):
    """(properties z domyślnymi, lista nazw dodanych domyślnych). Wartości agenta mają pierwszeństwo."""
    defaults = ENGINE_DEFAULTS.get(vob_type)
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
