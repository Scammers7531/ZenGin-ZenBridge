"""Audyt macierzy zgodności ze Spacerem II (E3): spójność statusów PL/EN i istnienie cytowanych ścieżek.

Uruchomienie: build\\tools\\python\\python.exe -I scripts\\check_spacer_matrix.py
Kod wyjścia 0 oznacza: statusy PL i EN zgodne wiersz po wierszu oraz wszystkie cytowane ścieżki istnieją.
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PL_PATH = ROOT / "docs" / "SPACER_PARITY_MATRIX.md"
EN_PATH = ROOT / "docs" / "SPACER_PARITY_MATRIX.en.md"
SUFFIXES = (".py", ".md", ".cc", ".h", ".ps1", ".cmd", ".json", ".txt", ".cpp", ".hpp", ".exe", ".dll")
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


def main():
    pl = PL_PATH.read_text(encoding="utf-8").splitlines()
    en = EN_PATH.read_text(encoding="utf-8").splitlines()
    rows_pl, rows_en = status_rows(pl), status_rows(en)
    mismatch = [(n, rows_pl.get(n), rows_en.get(n)) for n in sorted(set(rows_pl) | set(rows_en))
                if rows_pl.get(n) != rows_en.get(n)]
    print(f"obszary PL: {len(rows_pl)}, EN: {len(rows_en)}, rozbieżne statusy: {mismatch or 'brak'}")
    paths = cited_paths(pl + en)
    missing = [p for p in paths if not (ROOT / p).exists() and not (ROOT / p.replace("\\", "/")).exists()]
    print(f"cytowane ścieżki: {len(paths)}, brakujące: {missing or 'brak'}")
    return 1 if mismatch or missing else 0


if __name__ == "__main__":
    sys.exit(main())
