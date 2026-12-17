"""Presety świateł silnika (LIGHTPRESETS.ZEN, archiwum ASCII obiektów zCVobLightPreset) <-> format zenbridge-light-presets-1."""
import re

from .errors import ZbError

# pole archiwum -> (pole presetu, typ)
FIELDS = {
    "lightType": ("light_type", "int"), "range": ("range", "float"), "color": ("color", "color"), "spotConeAngle": ("cone_angle", "float"),
    "lightStatic": ("is_static", "bool"), "lightQuality": ("quality", "int"), "lensflareFX": ("lensflare_fx", "string"), "turnedOn": ("on", "bool"),
    "rangeAniScale": ("range_animation_scale", "floats"), "rangeAniFPS": ("range_animation_fps", "float"),
    "rangeAniSmooth": ("range_animation_smooth", "bool"), "colorAniList": ("color_animation_list", "colors"),
    "colorAniFPS": ("color_animation_fps", "float"), "colorAniSmooth": ("color_animation_smooth", "bool"), "canMove": ("can_move", "bool"),
}
ARCHIVE_TYPES = {"light_type": "enum", "quality": "enum", "range": "float", "cone_angle": "float", "is_static": "bool", "on": "bool",
                 "range_animation_fps": "float", "color_animation_fps": "float", "range_animation_smooth": "bool", "color_animation_smooth": "bool",
                 "can_move": "bool", "lensflare_fx": "string", "color": "color", "range_animation_scale": "string", "color_animation_list": "string"}
ORDER = ["lightType", "range", "color", "spotConeAngle", "lightStatic", "lightQuality", "lensflareFX", "turnedOn", "rangeAniScale", "rangeAniFPS",
         "rangeAniSmooth", "colorAniList", "colorAniFPS", "colorAniSmooth", "canMove"]
DEFAULTS = {"light_type": 0, "range": 100.0, "color": [255, 255, 255, 255], "cone_angle": 0.0, "is_static": False, "quality": 2, "lensflare_fx": "",
            "on": True, "range_animation_scale": [], "range_animation_fps": 0.0, "range_animation_smooth": True, "color_animation_list": [],
            "color_animation_fps": 0.0, "color_animation_smooth": True, "can_move": False}


def _number(text):
    value = float(text)
    return int(value) if value == int(value) and "." not in text and "e" not in text.lower() else value


def _convert(kind, text):
    text = text.strip() if kind != "string" else text
    if kind == "int":
        return int(float(text))
    if kind == "float":
        return float(text)
    if kind == "bool":
        return text not in ("0", "false", "")
    if kind == "color":
        parts = [int(float(x)) for x in text.split()]
        return (parts + [255] * 4)[:4]
    if kind == "floats":
        return [float(x) for x in text.split()]
    if kind == "colors":
        colors = []
        for token in re.findall(r"\(([^)]*)\)|(\S+)", text):
            inner, single = token
            if inner.strip():
                nums = [int(float(x)) for x in inner.split()]
                colors.append((nums + [nums[-1]] * 3)[:3] + [255])
            elif single:
                n = int(float(single))
                colors.append([n, n, n, 255])
        return colors
    return text


def parse(text):
    """Odczytuje archiwum ASCII; zwraca {nazwa: pola presetu}."""
    if not text.lstrip().startswith("ZenGin Archive"):
        raise ZbError("invalid_file", "to nie jest archiwum ZEN (brak nagłówka 'ZenGin Archive')")
    presets, current = {}, None
    for line in text.splitlines():
        line = line.rstrip("\r")
        stripped = line.strip()
        if stripped.startswith("[%"):
            current = {} if "zCVobLightPreset" in stripped else None
            continue
        if stripped == "[]":
            if current is not None and current.get("name"):
                name = current.pop("name")
                presets[name] = {**DEFAULTS, **current}
            current = None
            continue
        if current is None or "=" not in stripped:
            continue
        key, _, rest = stripped.partition("=")
        kind, _, value = rest.partition(":")
        if key == "presetName":
            current["name"] = value.strip()
        elif key in FIELDS:
            field, target = FIELDS[key]
            try:
                current[field] = _convert(target, value)
            except ValueError as e:
                raise ZbError("invalid_file", f"preset {current.get('name')}: pole {key} ma niepoprawną wartość", {"value": value}) from e
    if not presets:
        raise ZbError("invalid_file", "w archiwum nie ma presetów zCVobLightPreset")
    return presets


def _fmt(kind, value):
    if kind == "bool":
        return "1" if value else "0"
    if kind == "enum":
        return str(int(value))
    if kind == "float":
        return repr(float(value)) if float(value) != int(float(value)) else str(int(float(value)))
    return str(value)


def write(presets):
    """Archiwum ASCII (jak oryginalny plik silnika) z presetów {nazwa: pola}."""
    lines = ["ZenGin Archive", "ver 1", "zCArchiverGeneric", "ASCII", "saveGame 0", "date 1.1.2026 0:0:0", "user zenbridge", "END",
             f"objects {len(presets):<8}", "END", "", f"numVobLightPresets=int:{len(presets)}"]
    for index, (name, data) in enumerate(sorted(presets.items())):
        lines.append(f"[% zCVobLightPreset 0 {index}]")
        lines.append(f"\tpresetName=string:{name}")
        merged = {**DEFAULTS, **data}
        for key in ORDER:
            field, kind = FIELDS[key]
            value = merged[field]
            if field == "color":
                text = " ".join(str(int(c)) for c in value)
            elif field == "range_animation_scale":
                text = " ".join(_fmt("float", v) for v in value) + " "
            elif field == "color_animation_list":
                text = " ".join("(" + " ".join(str(int(c)) for c in rgba[:3]) + ")" for rgba in value) + (" " if value else "")
            else:
                text = _fmt(ARCHIVE_TYPES[field], value)
            lines.append(f"\t{key}={ARCHIVE_TYPES[field]}:{text}")
        lines.append("[]")
    return "\n".join(lines) + "\n"
