#!/usr/bin/env python3
"""Pokrycie testami każdego publicznego polecenia API (describe): scenariusze w grze, testy statyczne, brak.

Źródło poleceń: ten sam rejestr co `describe` (api.Registry z katalogiem zenbridge-offline --catalog). Źródło pokrycia: wywołania po
nazwie w tekstach scenariuszy w grze (scripts/app/scenario*.py, diag_*.py), w testach (tests/app, tests/offline) i w przykładach.
W scenariuszach w grze liczą się tylko wywołania call("name"), w testach statycznych nazwa jako cały token. Samo wywołanie nie znaczy,
że efekt jest sprawdzony (to wymaga przeglądu scenariusza). Trzecie źródło: pakiety testów API z wyrocznią (scripts/app/suite_*.py; bez gry), liczone tylko dla pakietów zaliczonych w ostatnim
przebiegu. Wynik: tabela grup i lista poleceń bez pokrycia w grze ani w pakiecie.

  python scripts/app/command_coverage.py [--json plik] [--missing]
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "app"))
from zenbridge import api, config, offline_backend  # noqa: E402


def commands():
    cfg = config.load()
    backend = offline_backend.OfflineBackend(cfg.offline_exe)
    registry = api.Registry(lambda: backend.catalog())
    return {name: entry["group"] for name, entry in registry.commands().items()}


CALL = re.compile(r"(?:call|refused|fails)\(\s*(?:zb\s*,\s*)?\"([a-z_0-9]+)\"")


def scan(paths, calls_only=False):
    """Nazwa wystąpiła w pliku jako token; z calls_only liczą się tylko wywołania call("nazwa" (nazwa w komentarzu, na liście albo w
    zmiennej nie dowodzi wywołania). Scenariusze w grze są liczone zawsze z calls_only."""
    found = {}
    for path in paths:
        text = path.read_text(encoding="utf-8", errors="replace")
        if calls_only:
            tokens = set(CALL.findall(text))
        else:
            tokens = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text))
        for token in tokens:
            found.setdefault(token, set()).add(path.name)
    return found


def suite_results():
    """Polecenia faktycznie wywołane w ostatnim przebiegu każdego pakietu (build/api-suite/*/result.json): {polecenie: {pakiet: zaliczony}}."""
    latest = {}
    for path in sorted((ROOT / "build" / "api-suite").glob("*/result.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["checks"]:  # przebieg bez ani jednego sprawdzenia (np. sonda) niczego nie dowodzi
            latest[data["suite"]] = data
    called = {}
    for suite, data in latest.items():
        for name in data["commands_called"]:
            called.setdefault(name, {})[suite] = bool(data["passed"])
    return called, {k: (v["passed"], len(v["checks"])) for k, v in latest.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", help="zapisz wynik do pliku")
    parser.add_argument("--missing", action="store_true", help="wypisz polecenia bez pokrycia w grze ani w pakiecie")
    args = parser.parse_args()
    names = commands()
    game = [p for p in (ROOT / "scripts" / "app").glob("*.py") if p.name.startswith(("scenario", "diag_"))]
    game += list((ROOT / "scripts" / "native").glob("*.py")) if (ROOT / "scripts" / "native").is_dir() else []
    static = list((ROOT / "tests").rglob("*.py")) + list((ROOT / "tests").rglob("*.cc")) + list((ROOT / "examples").rglob("*.py"))
    in_game, in_static = scan(game, calls_only=True), scan(static)
    in_suite, suites = suite_results()
    rows, summary = {}, {}
    for name, group in sorted(names.items()):
        g, s = sorted(in_game.get(name, ())), sorted(in_static.get(name, ()))
        sp = sorted(k for k, ok in in_suite.get(name, {}).items() if ok)
        rows[name] = {"group": group, "game": g, "suite": sp, "static": s}
        stat = summary.setdefault(group, {"commands": 0, "game": 0, "suite_only": 0, "static_only": 0, "none": 0})
        stat["commands"] += 1
        if g:
            stat["game"] += 1
        elif sp:
            stat["suite_only"] += 1
        elif s:
            stat["static_only"] += 1
        else:
            stat["none"] += 1
    total = {k: sum(v[k] for v in summary.values()) for k in ("commands", "game", "suite_only", "static_only", "none")}
    print(f"{'grupa':14} {'razem':>6} {'gra':>5} {'pakiet':>7} {'tylko stat.':>12} {'brak':>5}")
    for group, v in sorted(summary.items()):
        print(f"{group:14} {v['commands']:6} {v['game']:5} {v['suite_only']:7} {v['static_only']:12} {v['none']:5}")
    print(f"{'RAZEM':14} {total['commands']:6} {total['game']:5} {total['suite_only']:7} {total['static_only']:12} {total['none']:5}")
    print("pakiety (ostatni przebieg): " + ", ".join(f"{k} {'OK' if ok else 'BŁĄD'} ({n})" for k, (ok, n) in sorted(suites.items())))
    if args.missing:
        for group in sorted(summary):
            miss = [n for n, r in rows.items() if r["group"] == group and not r["game"] and not r["suite"]]
            if miss:
                print(f"\n[{group}] bez pokrycia w grze ({len(miss)}):")
                print("  " + ", ".join(f"{n}{'*' if not rows[n]['static'] else ''}" for n in miss))
        print("\n* = brak odniesienia także w testach statycznych")
    if args.json:
        Path(args.json).write_text(json.dumps({"summary": summary, "total": total, "suites": suites, "commands": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
