"""Jeden program na katalog danych: drugi proces skasowałby pierwszemu pliki sesji i niezapisany świat (E7).

Blokadę trzyma system operacyjny na otwartym pliku, więc znika sama także po awarii lub zabiciu programu. Plik zostaje na dysku.
"""
import json
import os
from pathlib import Path

from .errors import ZbError

FILE = "program.lock"
_LOCKED_BYTE = 4096  # poza treścią, żeby drugi program mógł przeczytać, kto trzyma katalog


def _lock(handle):
    if os.name == "nt":
        import msvcrt
        handle.seek(_LOCKED_BYTE)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


def acquire(work_dir, mode):
    """Zwraca otwarty plik; blokada trwa, dopóki jest otwarty."""
    path = Path(work_dir) / FILE
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(path, "r+b" if path.exists() else "w+b", buffering=0)  # bufor sięgałby w zablokowany bajt
    except OSError as e:
        raise ZbError("work_dir_unavailable", f"nie można pisać w katalogu danych {work_dir}: {e.strerror or e}", {"work_dir": str(work_dir)})
    try:
        _lock(handle)
    except OSError:
        try:
            handle.seek(0)
            owner = json.loads(handle.read(_LOCKED_BYTE).decode("utf-8"))
        except (OSError, ValueError):
            owner = {}
        handle.close()
        who = f" (proces {owner['pid']}, tryb {owner['mode']})" if {"pid", "mode"} <= set(owner) else ""
        raise ZbError("work_dir_in_use", f"inny program ZenBridge używa już katalogu danych {work_dir}{who}. Zakończ go albo ustaw inny katalog przez ZENBRIDGE_WORK_DIR",
                      {"work_dir": str(work_dir), "owner": owner})
    handle.seek(0)
    handle.truncate()
    handle.write(json.dumps({"pid": os.getpid(), "mode": mode}).encode("utf-8"))
    return handle
