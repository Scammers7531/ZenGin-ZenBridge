"""Notatka o oświetleniu regionalnym (roboczym) obok zapisanego świata."""
import hashlib
import json
from pathlib import Path


def note_file(world):
    return Path(str(world) + ".light.json")


def digest(path):
    result = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            result.update(block)
    return result.hexdigest()


def write(world, regions):
    """Notatka obok zapisu: następna sesja i mod_build wiedzą, że oświetlenie jest robocze. Skrót pliku chroni przed pomyleniem z innym światem."""
    note_file(world).write_text(json.dumps({"sha256": digest(world), "regions": regions}, ensure_ascii=False, indent=1), encoding="utf-8")


def read(world):
    try:
        note = json.loads(note_file(world).read_text(encoding="utf-8"))
        return list(note["regions"]) if note["sha256"] == digest(world) else []
    except (OSError, ValueError, KeyError, TypeError):
        return []
