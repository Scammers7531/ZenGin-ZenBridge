"""Audyt macierzy zgodności ze Spacerem II (E3): spójność statusów PL/EN i istnienie cytowanych ścieżek.

Uruchomienie: build\\tools\\python\\python.exe -I scripts\\check_spacer_matrix.py
Kod wyjścia 0 oznacza: statusy PL i EN zgodne wiersz po wierszu oraz każdy cytowany plik repozytorium istnieje.
Wynik jest taki sam w świeżym klonie i w katalogu roboczym:
  * sama nazwa pliku (np. `scenario_npc_zen.py`) jest szukana w katalogach repozytorium i musi być jednoznaczna,
  * ścieżki build/ i sandbox/ to historyczne wyniki spoza repozytorium: są wypisywane, ale nie wpływają na wynik,
  * pliki użytkownika i gry (USER_FILES) nie są plikami repozytorium.
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PL_PATH = ROOT / "docs" / "SPACER_PARITY_MATRIX.md"
EN_PATH = ROOT / "docs" / "SPACER_PARITY_MATRIX.en.md"
SUFFIXES = (".py", ".md", ".cc", ".h", ".ps1", ".cmd", ".json", ".txt", ".cpp", ".hpp", ".exe", ".dll")
SOURCE_DIRS = ("scripts", "src", "tests", "docs", "examples", "patches", "config", "third_party", "include", "cmake")
ARTEFACT_DIRS = ("build/", "sandbox/")
USER_FILES = {"spawnlist_spacernet.txt"}
TOKEN = re.compile(r"`([^`\s]+)`")
ROW = re.compile(r"^\| (\d+) \| .*? \| (\S+) \| ")


def status_rows(lines):
    """Numer obszaru -> status (symbol) z tabeli obszarów."""
    found = {}
    for line in lines:
        match = ROW.match(line)
        if match:
            found[int(match.group(1))] = match.group(2)
    return found


def cited_paths(lines):
    """Ścieżki w backtickach: zawierają ukośnik albo znaną końcówkę pliku; wzorce i sygnatury są pomijane."""
    paths = set()
    for text in lines:
        for token in TOKEN.findall(text):
            item = token.split("::")[0].strip()
            if not ("/" in item or item.endswith(SUFFIXES)):
                continue
            if item.startswith(("http", "--", "-", "[")) or any(ch in item for ch in "*<>("):
                continue
            paths.add(item)
    return sorted(paths)


def index_by_name(root):
    """Nazwa pliku -> ścieżki w katalogach źródłowych repozytorium."""
    found = {}
    for folder in SOURCE_DIRS:
        for base, dirs, files in os.walk(root / folder):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for name in files:
                found.setdefault(name, []).append((Path(base) / name).relative_to(root).as_posix())
    return found


def classify(paths, root):
    """Podział cytowanych ścieżek: (problemy, historyczne wyniki). Problem to brak pliku albo niejednoznaczna nazwa."""
    names = index_by_name(root)
    problems, artefacts = [], []
    for item in paths:
        path = item.replace("\\", "/")
        if path.startswith(ARTEFACT_DIRS):
            artefacts.append(item)
        elif path in USER_FILES or (root / path).exists():
            continue
        elif "/" in path:
            problems.append(f"{item}: brak pliku")
        elif len(names.get(path, [])) != 1:
            problems.append(f"{item}: " + ("brak pliku" if path not in names else "niejednoznaczna nazwa: " + ", ".join(names[path])))
    return problems, artefacts


def main():
    pl = PL_PATH.read_text(encoding="utf-8").splitlines()
    en = EN_PATH.read_text(encoding="utf-8").splitlines()
    rows_pl, rows_en = status_rows(pl), status_rows(en)
    mismatch = [(n, rows_pl.get(n), rows_en.get(n)) for n in sorted(set(rows_pl) | set(rows_en))
                if rows_pl.get(n) != rows_en.get(n)]
    print(f"obszary PL: {len(rows_pl)}, EN: {len(rows_en)}, rozbieżne statusy: {mismatch or 'brak'}")
    paths = cited_paths(pl + en)
    problems, artefacts = classify(paths, ROOT)
    print(f"cytowane ścieżki: {len(paths)}, problemy: {problems or 'brak'}")
    if artefacts:
        print(f"historyczne wyniki spoza repozytorium (nie wpływają na wynik): {', '.join(artefacts)}")
    return 1 if mismatch or problems or not rows_pl else 0


if __name__ == "__main__":
    sys.exit(main())
