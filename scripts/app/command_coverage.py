#!/usr/bin/env python3
"""Dowody działania każdego publicznego polecenia API, w osobnych poziomach (A-06). Wywołanie polecenia nie jest dowodem jego skutku.

  called     polecenie wywołano w pakiecie albo scenariuszu
  effect     skutek albo wynik porównano z niezależnym źródłem
  persisted  skutek jest w zapisanym pliku i po ponownym otwarciu (dotyczy tylko poleceń, które coś zapisują albo zmieniają w świecie)
  undo       cofnięcie przywraca stan (tylko polecenia tworzące rewizję)
  engine     skutek odczytano z działającego Gothica II (tylko polecenia, których skutek widać w silniku)
  negative   jest sprawdzenie, które musi się nie udać: odmowa przy błędnych danych albo kontrola bez skutku

Źródła, zawsze z ostatniego ZALICZONEGO przebiegu w build/:
  - pakiet suite_effects.py: poziomy effect, persisted, undo, negative dla poleceń zmieniających świat, z niezależnego czytnika plików;
  - tests/command_evidence.json: ręcznie przypisane sprawdzenia scenariuszy; wpis bez zaliczonego sprawdzenia o tej nazwie jest błędem;
  - pozostałe pakiety suite_*.py: sprawdzenie zapisuje, które polecenia wywołano od poprzedniego sprawdzenia. To przypisanie automatyczne,
    więc jest liczone tylko dla poleceń odczytu, a w raporcie ma osobny znak (~).

  python scripts/app/command_coverage.py [--json plik] [--markdown plik] [--strict]
--strict: kod 1, gdy operacja krytyczna nie ma kompletu poziomów, polecenie nie ma skutku albo wpis dowodu jest nieaktualny.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "app"))
from zenbridge import api, catalog, config, offline_backend  # noqa: E402

EVIDENCE = ROOT / "tests" / "command_evidence.json"
LEVELS = ("called", "effect", "persisted", "undo", "engine", "negative")
# Polecenia ZenBridge tworzące rewizję świata (poza catalog.MUTATE).
API_MUTATE = {"add_object", "move_object", "rotate_object", "delete_object", "set_property", "copy_from_world", "merge_world", "mover_key", "mover_edit_key", "camera_set_frame", "camera_retime",
              "camera_frame_from_view", "camera_presets_import", "trigger_volume", "container_set_items", "add_waypoint", "set_waypoint", "remove_waypoint", "connect_waypoints", "disconnect_waypoints",
              "compile_geometry", "compile_lighting"}
FILES = {"save_world", "camera_presets_export"}
# Skutek poleceń warsztatu geometrii widać w silniku dopiero po kompilacji; te cztery odpowiadają za to, co trafia do świata.
WORKSHOP_ENGINE = {"geometry_add_box", "geometry_import_3ds", "geometry_import_world", "geometry_set_material", "geometry_map_uv"}
# Bez skutku w silniku z definicji: porządkowanie sesji, analiza, narzędzia pomocnicze.
CRITICAL = (catalog.MUTATE | API_MUTATE | {"save_world", "undo", "redo", "open_world", "refresh_preview", "geometry_import_world"}) - {"set_polygon_material"}


def required(name):
    """Poziomy, które mają sens dla polecenia."""
    levels = {"called", "effect", "negative"}
    if name in catalog.MUTATE | API_MUTATE:
        levels |= {"persisted", "undo", "engine"}
    if name in FILES:
        levels.add("persisted")
    if name in {"save_world", "undo", "redo", "open_world", "refresh_preview"} | WORKSHOP_ENGINE or name.startswith("engine_"):
        levels.add("engine")
    if name in ("compile_geometry", "compile_lighting", "camera_presets_import", "camera_frame_from_view"):
        levels.discard("undo")  # cofnięcie podmiany geometrii i wielu klatek sprawdzają osobno undo oraz mesh-edits
    if name in ("undo", "redo", "open_world", "status", "shutdown", "describe"):
        levels.discard("negative")
    return levels


def commands():
    cfg = config.load()
    backend = offline_backend.OfflineBackend(cfg.offline_exe)
    registry = api.Registry(lambda: backend.catalog())
    return {name: entry["group"] for name, entry in registry.commands().items()}


def last_runs():
    """Ostatni przebieg z wynikiem dla każdego katalogu build/app-* i każdego pakietu. Przebieg części (--only) uzupełnia, a nie zastępuje pełny."""
    runs = {}
    for folder in (ROOT / "build").glob("app-*"):
        passed = {}
        for path in sorted(folder.glob("*/result.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            if not data.get("only"):
                passed = {}
            passed.update({c["name"]: (c["passed"], path.parent.name) for c in data.get("checks", [])})
        runs[folder.name] = passed
    suites = {}
    for path in sorted((ROOT / "build" / "api-suite").glob("*/result.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["checks"]:
            suites[data["suite"]] = data
    return runs, suites


CALL = re.compile(r"(?:call|refused|fails|\bzb)\(\s*(?:zb\s*,\s*)?\"([a-z_0-9]+)\"")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json")
    parser.add_argument("--markdown", help="tabela do dokumentacji")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    names, (runs, suites) = commands(), last_runs()
    curated = {k: v for k, v in json.loads(EVIDENCE.read_text(encoding="utf-8")).items() if k != "_"}
    proof = {n: {} for n in names}
    problems = [f"tests/command_evidence.json: nieznane polecenie {n}" for n in curated if n not in names]

    for path in [*(ROOT / "scripts" / "app").glob("*.py"), *(ROOT / "tests").rglob("*.py")]:
        for name in set(CALL.findall(path.read_text(encoding="utf-8", errors="replace"))) & names.keys():
            proof[name].setdefault("called", []).append(path.name)
    for suite, data in suites.items():
        for name in set(data["commands_called"]) & names.keys():
            proof[name].setdefault("called", []).append(f"pakiet {suite}")
        if suite == "effects":
            continue
        for c in data["checks"]:
            for name in set(c.get("after", ())) & names.keys():
                if c["passed"] and name not in catalog.MUTATE | API_MUTATE:
                    proof[name].setdefault("effect", []).append(f"~{suite}:{c['name']}")
            for name in set(c.get("refused", ())) & names.keys():
                if c["passed"]:
                    proof[name].setdefault("negative", []).append(f"~{suite}:{c['name']}")
    for name, levels in suites.get("effects", {}).get("measurements", {}).get("evidence", {}).items():
        for level, ok in levels.items():
            if ok and name in names:
                proof[name].setdefault(level, []).append("suite_effects")
    for name, levels in curated.items():
        for level, entries in levels.items():
            for folder, pattern in entries:
                hits = [(n, p) for n, p in runs.get(folder, {}).items() if re.fullmatch(pattern.rstrip("$"), n)]
                if not hits:
                    problems.append(f"{name}/{level}: brak sprawdzenia {pattern} w ostatnim przebiegu {folder}")
                elif not all(p[0] for _, p in hits):
                    problems.append(f"{name}/{level}: sprawdzenie {pattern} w {folder} NIE przeszło")
                elif name in names:
                    proof[name].setdefault(level, []).append(f"{folder}:{hits[0][0]}")

    rows, summary = {}, {level: [0, 0] for level in LEVELS}
    for name, group in sorted(names.items(), key=lambda x: (x[1], x[0])):
        need = required(name)
        rows[name] = {"group": group, "critical": name in CRITICAL, "required": sorted(need), "proof": proof[name], "missing": sorted(need - proof[name].keys())}
        for level in need:
            summary[level][1] += 1
            summary[level][0] += level in proof[name]
    print("poziom      potwierdzone / dotyczy")
    for level in LEVELS:
        print(f"{level:11} {summary[level][0]:5} / {summary[level][1]}")
    incomplete = {n: r["missing"] for n, r in rows.items() if r["critical"] and r["missing"]}
    unproven = [n for n, r in rows.items() if "effect" in r["missing"]]
    print(f"operacje krytyczne z kompletem poziomów: {sum(r['critical'] for r in rows.values()) - len(incomplete)} / {sum(r['critical'] for r in rows.values())}")
    for name, missing in incomplete.items():
        print(f"  {name}: brak {', '.join(missing)}")
    print(f"polecenia bez sprawdzonego skutku ({len(unproven)}): {', '.join(unproven)}")
    for p in problems:
        print("BŁĄD DOWODU: " + p)
    if args.json:
        Path(args.json).write_text(json.dumps({"summary": summary, "commands": rows, "problems": problems}, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.markdown:
        mark = lambda r, level: "–" if level not in r["required"] else "✗" if level in r["missing"] else "~" if all(p.startswith("~") for p in r["proof"][level]) else "✓"  # noqa: E731
        lines = ["| Polecenie | " + " | ".join(LEVELS) + " |", "|---|" + "---|" * len(LEVELS)]
        lines += [f"| `{n}`{' **K**' if r['critical'] else ''} | " + " | ".join(mark(r, level) for level in LEVELS) + " |" for n, r in rows.items()]
        Path(args.markdown).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return 1 if args.strict and (incomplete or problems or unproven) else 0


if __name__ == "__main__":
    sys.exit(main())
