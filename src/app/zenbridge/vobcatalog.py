"""Katalog obiektów Spacera (vobcatalog_spacernet.txt): pierwszy wiersz to grupy, kolejne "grupa;model;cdDyn;cdStat;isStatic"."""
from pathlib import Path

from .errors import ZbError

FIELDS = ("cd_dynamic", "cd_static", "vob_static")


def read(path):
    """(grupy, wpisy, numery pominiętych wierszy). Wiersz o innej liczbie pól Spacer też pomija."""
    try:
        lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        raise ZbError("invalid_catalog", "nie można odczytać katalogu obiektów (UTF-8)", {"path": str(path), "error": str(e)})
    groups = [g.strip() for g in (lines[0] if lines else "").split(";") if g.strip()]
    entries, skipped = [], []
    for number, line in enumerate(lines[1:], 2):
        parts = line.strip().split(";")
        flags = [p.strip().lower() for p in parts[2:]]
        if len(parts) != 5 or not set(flags) <= {"true", "false"} or not parts[1].strip():
            if line.strip():
                skipped.append(number)
            continue
        entries.append({"group": parts[0], "visual": parts[1], **{f: v == "true" for f, v in zip(FIELDS, flags)}})
    return groups, entries, skipped


def text(entries):
    """Treść pliku w układzie, który zapisuje Spacer.NET: wpisy jednej grupy obok siebie."""
    groups = list(dict.fromkeys(e["group"] for e in entries))
    rows = [";".join([e["group"], e["visual"], *(str(bool(e[f])) for f in FIELDS)]) for g in groups for e in entries if e["group"] == g]
    return "\r\n".join(["".join(g + ";" for g in groups), *rows]) + "\r\n"
