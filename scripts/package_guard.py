"""Bramka przed dystrybucją zasobów gry (package-portable.py, package-portable-app.py).

Żaden katalog pakietu nie ma wyjątku, także examples. Plik jest odrzucany po nazwie, po rozszerzeniu i po treści
(świat albo archiwum gry zapisane pod inną nazwą). Świat syntetyczny może wejść do pakietu tylko wtedy, gdy jego ścieżka
i SHA-256 są na jawnej liście SYNTHETIC wraz z opisem pochodzenia; dziś lista jest pusta.
"""
import hashlib
import sys
import zipfile
from pathlib import Path, PurePosixPath

# ścieżka w pakiecie -> (sha256, pochodzenie)
SYNTHETIC = {}

# Katalogi instalacji gry i formaty jej zasobów (źródłowe i skompilowane).
GAME_DIRS = {"game-copy", "_work", "data", "system", "launcher", "saves"}
GAME_SUFFIXES = {".zen", ".vdf", ".mod", ".dat", ".sav", ".tex", ".tga", ".fnt", ".mrm", ".msh", ".mdl", ".mdm", ".mdh", ".mds", ".msb", ".mmb", ".mms",
                 ".man", ".asc", ".3ds", ".sty", ".sgt", ".dls", ".wav", ".mp3", ".ogg", ".bik", ".src", ".opf", ".csl", ".bin"}
# Programy i biblioteki wolno dołączyć tylko z tej listy (Union, gra i jej biblioteki nie są nasze).
BINARIES = {"bin/zenbridge-offline.exe", "bin/zenbridgenative.dll", "zenbridge-offline.exe"}
BINARY_SUFFIXES = {".exe", ".dll", ".asi", ".patch", ".sys", ".ocx"}
ARCHIVE_SUFFIXES = {".zip", ".7z", ".rar", ".cab", ".msi", ".gz", ".xz", ".tar", ".iso"}
PYTHON_DIR = "runtime/python/"
SOURCES = ("source/", "patches/")  # tu .patch może być łatką kodu; tego samego rozszerzenia używają wtyczki Union


def _signature(head):
    """Zasób gry rozpoznany po początku pliku, niezależnie od nazwy."""
    if head.startswith(b"ZenGin Archive"):
        return "archiwum ZenGin (świat albo zasób)"
    if head[256:272].startswith(b"PSVDSC_V2.00"):
        return "archiwum VDF/MOD"
    if head.startswith(b"ZTEX"):
        return "tekstura gry"
    if head[:4] == b"RIFF" and head[8:12] in (b"WAVE", b"DLS "):
        return "dźwięk"
    return None


def _is_text_diff(head):
    return head.startswith((b"From ", b"diff ", b"--- ")) and b"\0" not in head


def problem_with(rel, head, digest):
    """Powód odrzucenia pliku (tekst) albo None. rel: ścieżka z ukośnikami, digest: funkcja zwracająca SHA-256."""
    path = PurePosixPath(rel)
    low, suffix = rel.lower(), path.suffix.lower()
    in_python = low.startswith(PYTHON_DIR)
    if rel in SYNTHETIC:
        return None if digest() == SYNTHETIC[rel][0] else "plik syntetyczny ma inną sumę niż na liście"
    folders = {part.lower() for part in path.parts[:-1]}
    if not in_python and not low.startswith("source/") and folders & GAME_DIRS:
        return "katalog instalacji gry"
    if suffix in GAME_SUFFIXES:
        return "format zasobu gry"
    if suffix in BINARY_SUFFIXES and not in_python and low not in BINARIES and not (suffix == ".patch" and low.startswith(SOURCES) and _is_text_diff(head)):
        return "program albo biblioteka spoza listy"
    if head.startswith(b"MZ") and not in_python and low not in BINARIES:
        return "program Windows pod inną nazwą"
    if suffix in ARCHIVE_SUFFIXES and not (in_python and path.name.lower().startswith("python")):
        return "zagnieżdżone archiwum (nie da się sprawdzić zawartości)"
    if low.endswith("zenbridge-native.log"):
        return "dziennik wtyczki"
    return _signature(head)


def scan_folder(root):
    root = Path(root)
    problems = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_symlink():
            problems.append(f"{rel}: link")
        elif path.is_file():
            with open(path, "rb") as f:
                head = f.read(512)
            why = problem_with(rel, head, lambda p=path: hashlib.sha256(p.read_bytes()).hexdigest())
            if why:
                problems.append(f"{rel}: {why}")
        elif path.is_dir() and path.name.lower() in GAME_DIRS and not any(path.iterdir()):
            problems.append(f"{rel}: katalog instalacji gry")
    return problems


def scan_zip(archive, prefix=""):
    """Kontrola gotowego archiwum: sprawdza to, co naprawdę zostanie rozdane, a nie folder, z którego powstało."""
    problems = []
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            rel = info.filename.replace("\\", "/")
            if prefix and rel.startswith(prefix + "/"):
                rel = rel[len(prefix) + 1:]
            with z.open(info) as f:
                head = f.read(512)
            why = problem_with(rel, head, lambda i=info: hashlib.sha256(z.read(i)).hexdigest())
            if why:
                problems.append(f"{rel}: {why}")
    return problems


def refuse_game_data(problems, where):
    if problems:
        sys.exit(f"{where} zawiera pliki, których nie wolno rozdawać ({len(problems)}): " + "; ".join(problems[:10]))
    print(f"kontrola zasobów gry: brak ({where} nie zawiera Gothica)")
