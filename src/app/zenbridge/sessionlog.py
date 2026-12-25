"""Dziennik sesji na dysku: pozwala odtworzyć niezapisany świat po awarii albo zabiciu programu.

Lista poleceń jest ta sama, z której Core odtwarza backend; każdy wpis trafia od razu do pliku. Pierwszy wiersz opisuje świat,
kolejne to polecenia, a "saved" oznacza zapis bieżącej rewizji. Uszkodzony ostatni wiersz (przerwany zapis) jest pomijany.
"""
import json
import os
import shutil
from pathlib import Path

FILE = "journal.jsonl"


class SessionLog(list):
    def __init__(self, folder=None, header=None):
        super().__init__()
        self.path = Path(folder) / FILE if folder else None
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._write({"zenbridge": 1, **header}, "w")

    def _write(self, record, mode="a"):
        try:
            with open(self.path, mode, encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
        except (OSError, TypeError, ValueError):
            self.path = None  # brak dziennika nie może przerwać edycji; status pokazuje journal=false

    def append(self, entry, revision=True, light=None):
        """revision=False: polecenie stanu pomocniczego (zaznaczenie, zasoby), które nie tworzy kroku undo. light: regiony światła po podmianie geometrii."""
        super().append(entry)
        if self.path:
            self._write({"command": entry[0], "params": entry[1], "revision": revision, **({"light": light} if light else {})})

    def mark_saved(self):
        if self.path:
            self._write({"saved": True})

    def close(self):
        """Świat zamknięty świadomie: nie ma czego odtwarzać."""
        if self.path:
            try:
                self.path.unlink(missing_ok=True)
            except OSError:
                pass
            self.path = None


def read(folder):
    """(nagłówek, wpisy, czy są niezapisane zmiany) albo None."""
    path = Path(folder) / FILE
    if not path.is_file() or not (Path(folder) / "base.ZEN").is_file():
        return None
    records = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            records.append(json.loads(line))
        except ValueError:
            break
    if not records or records[0].get("zenbridge") != 1:
        return None
    entries = [r for r in records[1:] if "command" in r]
    unsaved, position = [], 0
    for r in records[1:]:
        if "saved" in r:
            position = len(unsaved)
        else:
            unsaved.append(r)
    return records[0], entries, len(unsaved) > position


def set_aside(folder, target):
    """Odkłada pliki przerwanej sesji, żeby nowa ich nie nadpisała. Trzymamy tylko ostatnią."""
    folder, target = Path(folder), Path(target)
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    for item in [*folder.glob("base.ZEN*"), *folder.glob("geometry-*.ZEN"), *folder.glob("dialogcams-*.ZEN"), folder / FILE]:
        if item.is_file():
            os.replace(item, target / item.name)
