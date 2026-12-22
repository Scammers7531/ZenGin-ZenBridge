"""Bezpieczne przygotowanie katalogu wyjsciowego paczki (package-portable.py, package-portable-app.py).

Poprzednia paczke usuwamy tylko wtedy, gdy na pewno jest paczka: ma plik sum, a kazdy jej plik jest na liscie i ma zgodny SHA-256.
Wszystko inne (cudzy katalog, link, dodany albo zmieniony plik) konczy sie odmowa bez zadnej zmiany na dysku.
"""
import hashlib
import os
import re
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _is_link(path):
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)  # 0x400: reparse point (junction)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def prepare(out, name, sums_name):
    """Zwraca pusty katalog out/name. sums_name: plik sum poprzedniej paczki, wiersze "<sha256>  <sciezka>"."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name) or name.endswith("."):
        sys.exit(f"--name musi być zwykłą nazwą katalogu: {name!r}")
    stage = Path(out).resolve() / name
    if not os.path.lexists(stage):
        stage.mkdir(parents=True)
        return stage
    refuse = f"{stage} już istnieje i nie jest niezmienioną paczką ZenBridge; niczego nie usunięto. Podaj inne --out albo --name. Powód: "
    if _is_link(stage) or not stage.is_dir():
        sys.exit(refuse + "to link albo plik")
    if stage.resolve() == ROOT or stage.resolve() in ROOT.parents:
        sys.exit(refuse + "katalog zawiera repozytorium")
    if not any(stage.iterdir()):
        return stage
    sums = stage / sums_name
    if not sums.is_file() or _is_link(sums):
        sys.exit(refuse + f"brak {sums_name}")
    listed = {}
    for line in sums.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match:
            sys.exit(refuse + f"nieznany wiersz w {sums_name}")
        listed[match.group(2).lower()] = match.group(1)
    files, dirs = [], []
    for base, names, filenames in os.walk(stage):
        for item in names:
            if _is_link(Path(base) / item):
                sys.exit(refuse + f"link {item}")
            dirs.append(Path(base) / item)
        for item in filenames:
            path = Path(base) / item
            if path != sums and (_is_link(path) or listed.get(path.relative_to(stage).as_posix().lower()) != _sha256(path)):
                sys.exit(refuse + f"nieznany albo zmieniony plik {path.relative_to(stage)}")
            files.append(path)
    for path in files:  # tylko sprawdzone pliki, potem tylko puste katalogi
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
        path.unlink()
    for path in sorted(dirs, key=lambda p: len(p.parts), reverse=True):
        path.rmdir()
    return stage
