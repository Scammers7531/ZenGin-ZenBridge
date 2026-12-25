"""Kontrola docs/SPACER_PARITY_AUDIT.md: 143 pozycje, zgodne podsumowanie i prawdziwe dowody.

  python scripts/check_spacer_audit.py [--results]
Bez opcji (także w CI): liczba wierszy, znane statusy, tabela 1a zgodna z tabelą 1, istniejące nazwy scenariuszy i testów.
--results: każde cytowane sprawdzenie musi być zaliczone w ostatnim przebiegu w build/ (wymaga lokalnych wyników z gry).
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "app"))
STATUSES = ("✅", "🟢", "🟡", "⬜", "➖")
ROW = re.compile(r"^\| ([A-K]\d\d) \|")


def rows(text):
    return [[c.strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]] for line in text.splitlines() if ROW.match(line)]


def problems_in(text):
    out, table = [], rows(text)
    if len(table) != 143 or len({r[0] for r in table}) != 143:
        out.append(f"wierszy: {len(table)}, oczekiwano 143 różnych")
    for r in table:
        if len(r) != 6 or r[3] not in STATUSES:
            out.append(f"{r[0]}: zła budowa wiersza albo status")
        elif r[3] == "✅" and r[4] in ("", "—"):
            out.append(f"{r[0]}: ✅ bez dowodu")
    for status in STATUSES:
        line = next((x for x in text.splitlines() if re.match(rf"^\| {status} \| \d+ \|", x)), "")
        numbers = [int(c) for c in re.findall(r"\d+", line)]
        actual = [sum(r[3] == status and r[0][0] == g for r in table) for g in "ABCDEFGHIJK"]
        if numbers != [sum(actual), *actual]:
            out.append(f"podsumowanie {status}: {numbers} zamiast {[sum(actual), *actual]}")
    names = {p.stem for folder in ("scripts/app", "tests/app", "tests/offline") for p in (ROOT / folder).glob("*.py")}
    for r in table:
        for token in re.findall(r"`((?:scenario|diag|suite)_\w+)`", r[4]):
            if token not in names:
                out.append(f"{r[0]}: nie ma pliku {token}.py")
    return out


def unproven(text):
    import fnmatch
    import command_coverage
    from zenbridge import api, catalog
    other = {p.stem for p in (ROOT / "scripts" / "app").glob("*.py")} | {n for g in api.ZENBRIDGE.values() for n in g} | set(catalog.ENGINE)
    runs, _ = command_coverage.last_runs()
    passed, failed = set(), set()
    for checks in runs.values():
        for name, (ok, _) in checks.items():
            (passed if ok else failed).add(name)
    out = []
    for r in rows(text):
        for group in re.findall(r"\(((?:`[\w*]+`(?:, )?)+)", r[4]):
            for token in re.findall(r"`([\w*]+)`", group):
                if "_" not in token or token in other:
                    continue  # nazwa pliku, polecenia albo klasy, a nie sprawdzenia
                hits = [n for n in passed | failed if fnmatch.fnmatchcase(n, token)]
                if not hits:
                    out.append(f"{r[0]}: brak sprawdzenia {token} w wynikach")
                elif not set(hits) & passed or set(hits) & (failed - passed):
                    out.append(f"{r[0]}: sprawdzenie {token} nie przeszło")
    return out


def main():
    text = (ROOT / "docs" / "SPACER_PARITY_AUDIT.md").read_text(encoding="utf-8")
    found = problems_in(text) + (unproven(text) if "--results" in sys.argv else [])
    for p in found:
        print("BŁĄD " + p)
    print("audyt 143 pozycji: " + (f"{len(found)} błędów" if found else "zgodny"))
    return 1 if found else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
