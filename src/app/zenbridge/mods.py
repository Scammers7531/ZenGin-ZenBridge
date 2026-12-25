"""Mody Gothica: odczyt listy (System/*.ini, Data/ModVDF/*.mod) i złożenie własnego moda (archiwum .mod i plik .ini).

Gotowy mod powstaje w katalogu exports programu. Niczego nie instalujemy w grze: użytkownik kopiuje pliki sam.
"""
import re
import shutil
from pathlib import Path

from .errors import ZbError

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$")
# Skąd gra bierze plik o danym rozszerzeniu (układ archiwów Gothic II).
PLACES = {".ZEN": "_WORK/DATA/WORLDS", ".TEX": "_WORK/DATA/TEXTURES/_COMPILED", ".FNT": "_WORK/DATA/TEXTURES/_COMPILED",
          ".MRM": "_WORK/DATA/MESHES/_COMPILED", ".MSH": "_WORK/DATA/MESHES/_COMPILED",
          ".MDL": "_WORK/DATA/ANIMS/_COMPILED", ".MDM": "_WORK/DATA/ANIMS/_COMPILED", ".MDH": "_WORK/DATA/ANIMS/_COMPILED", ".MAN": "_WORK/DATA/ANIMS/_COMPILED",
          ".MSB": "_WORK/DATA/ANIMS/_COMPILED", ".MMB": "_WORK/DATA/ANIMS/_COMPILED",
          ".WAV": "_WORK/DATA/SOUND/SFX", ".DAT": "_WORK/DATA/SCRIPTS/_COMPILED"}
SECTIONS = {
    "FILES": [("Game", r"Content\Gothic"), ("FightAI", r"Content\Fight"), ("Menu", r"System\Menu"), ("Camera", r"System\Camera"), ("Music", r"System\Music"),
              ("SoundEffects", r"System\SFX"), ("ParticleEffects", r"System\ParticleFX"), ("VisualEffects", r"System\VisualFX"), ("OutputUnits", "OU")],
    "OPTIONS": [("show_Info", 0), ("show_InfoX", 800), ("show_InfoY", 7200), ("show_Version", 1), ("show_VersionX", 6500), ("show_VersionY", 7200),
                ("show_Focus", 1), ("show_FocusItm", 1), ("show_FocusMob", 1), ("show_FocusNpc", 1), ("show_FocusBar", 1), ("force_Subtitles", 0), ("force_Parameters", "")]}


def parse_ini(text):
    out, section = {}, None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = out.setdefault(line[1:-1].upper(), {})
        elif section is not None and "=" in line and not line.startswith(";"):
            key, value = line.split("=", 1)
            section[key.strip().lower()] = value.strip()
    return out


def installed(game_dir):
    """Mody widoczne dla GothicStartera w podanej instalacji. Tylko odczyt."""
    system, volumes = Path(game_dir) / "System", Path(game_dir) / "Data" / "ModVDF"
    archives = {p.name.lower(): p.stat().st_size for p in volumes.glob("*.mod")} if volumes.is_dir() else {}
    mods, used = [], set()
    for ini in sorted(system.glob("*.ini")) if system.is_dir() else []:
        data = parse_ini(ini.read_bytes().decode("cp1250", errors="replace"))
        if "INFO" not in data or "FILES" not in data:
            continue  # ustawienia gry, nie mod
        names = data["FILES"].get("vdf", "").split()
        used |= {n.lower() for n in names}
        mods.append({"ini": ini.name, "title": data["INFO"].get("title", ""), "version": data["INFO"].get("version", ""), "authors": data["INFO"].get("authors", ""),
                     "world": data.get("SETTINGS", {}).get("world", ""), "player": data.get("SETTINGS", {}).get("player", ""),
                     "archives": [{"name": n, "present": n.lower() in archives, "bytes": archives.get(n.lower())} for n in names]})
    return {"game_dir": str(game_dir), "mods": mods, "archives_without_ini": sorted(n for n in archives if n not in used)}


def ini_text(name, world, title, version, authors, description, player):
    def clean(value):
        value = str(value)
        if any(ord(c) < 32 for c in value) or len(value) > 500:
            raise ZbError("invalid_params", "opisy moda: jeden wiersz, najwyżej 500 znaków")
        return value
    lines = ["[INFO]", f"Title={clean(title)}", f"Version={clean(version)}", f"Authors={clean(authors)}", "Webpage=", f"Description={clean(description)}", "Icon=Gothic2.exe,-163", "",
             "[FILES]", f"VDF={name}.mod", *(f"{k}={v}" for k, v in SECTIONS["FILES"]), "",
             "[SETTINGS]", f"World={world}", f"Player={clean(player)}", "", "[OPTIONS]", *(f"{k}={v}" for k, v in SECTIONS["OPTIONS"]), ""]
    return "\r\n".join(lines)


def stage(folder, world_file, world_path, files):
    """Układa pliki moda w katalogu roboczym tak, jak szuka ich gra. Zwraca listę (plik w archiwum, źródło)."""
    folder = Path(folder)
    placed = []

    def put(source, inside):
        target = folder / inside
        if target.exists():
            raise ZbError("name_conflict", "dwa pliki moda mają to samo miejsce w archiwum", {"file": inside, "source": str(source)})
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        placed.append({"file": inside.replace("\\", "/"), "source": str(source), "bytes": target.stat().st_size})

    put(world_file, f"{PLACES['.ZEN']}/{world_path.upper()}")
    for source in files:
        source = Path(source)
        place = PLACES.get(source.suffix.upper())
        if source.suffix.upper() == ".ZEN" or place is None:
            raise ZbError("unsupported_mod_file", "gra nie czyta tego rodzaju pliku z archiwum moda; dołącz postać skompilowaną", {"file": str(source), "supported": sorted(PLACES)})
        put(source, f"{place}/{source.name.upper()}")
    return placed
