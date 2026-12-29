"""Pochodzenie świata obok zapisu (<świat>.zbwb.json): specyfikacja i wersja generatora, bo skompilowany ZEN ich nie zawiera."""
import json
from pathlib import Path

from .. import lightnote

FORMAT = "zenbridge-wb-origin-1"
KEYS = ("spec", "generator_version", "plan_sha256", "changed_after_apply")


def file(world):
    return Path(str(world) + ".zbwb.json")


def write(world, origin, changed):
    """changed: czy po zastosowaniu planu coś zmieniono. Raz zmieniony świat zostaje zmieniony także po ponownym otwarciu i zapisie."""
    note = {"format": FORMAT, "sha256": lightnote.digest(world), **origin, "changed_after_apply": bool(changed or origin.get("changed_after_apply"))}
    file(world).write_text(json.dumps(note, ensure_ascii=False, indent=1), encoding="utf-8")


def read(world):
    """Pochodzenie albo None, gdy pliku nie ma, jest uszkodzony lub opisuje inną wersję świata."""
    try:
        note = json.loads(file(world).read_text(encoding="utf-8"))
        if note["format"] == FORMAT and isinstance(note["spec"], dict) and note["sha256"] == lightnote.digest(world):
            return {k: note[k] for k in KEYS}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None
