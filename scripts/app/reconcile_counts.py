#!/usr/bin/env python3
"""Rozliczenie liczby obiektów: backend offline (plik .ZEN) kontra silnik Gothic II (vob_dump po wczytaniu).

Wejście: lista obiektów z backendu offline (find_vobs, wszystkie strony) i wiersze z vob_dump silnika (cls, name, pos).
Wyjście: różnice po klasach, każda sklasyfikowana jako znana przyczyna albo jako nierozliczona.

Znane przyczyny (zbadane w G-07, plik NEWWORLD):
- oCVisualFX: efekty wizualne tworzone przez silnik w trakcie wczytania, nie ma ich w pliku;
- zCVobLevelCompo: obiekty kompilacji poziomu nie trafiają do drzewa VObów czytanego przez vob_dump;
- zCPFXController (offline) = zCPFXControler (silnik): ta sama liczba, inna pisownia nazwy klasy w silniku;
- zCVobLight, zCVob, oCNpc: obiekty dodane przez silnik przy wczytywaniu (kilka sztuk).
Każda różnica spoza tej listy jest "nierozliczona" i czyni wynik FAIL.

  python scripts/app/reconcile_counts.py --offline objects.json --engine vobdump.json
"""
import argparse
import collections
import json
import sys

# Nazwa klasy w backendzie offline -> nazwa w vob_dump silnika (tam gdzie silnik pisze inaczej).
ENGINE_NAME = {"zCPFXController": "zCPFXControler"}
# Klasy, których różnica ma znaną przyczynę (opis dla raportu).
KNOWN = {
    "oCVisualFX": "efekt wizualny tworzony przez silnik przy wczytaniu",
    "zCVobLevelCompo": "obiekt kompilacji poziomu poza drzewem VObów (vob_dump)",
    "zCVobLight": "światło dodane przez silnik przy wczytaniu",
    "zCVob": "VOb dodany przez silnik przy wczytaniu",
    "oCNpc": "NPC dodany przez silnik przy wczytaniu",
}


def reconcile(offline_objects, engine_rows):
    """Zwraca słownik: łączne liczby, różnice po klasach z przyczyną i listę nierozliczonych różnic."""
    off = collections.Counter()
    for o in offline_objects:
        off[ENGINE_NAME.get(o["type"], o["type"])] += 1
    eng = collections.Counter(r["cls"] for r in engine_rows)
    diffs = {}
    unexplained = {}
    for cls in sorted(set(off) | set(eng)):
        a, b = off.get(cls, 0), eng.get(cls, 0)
        if a == b:
            continue
        entry = {"offline": a, "engine": b, "diff": b - a}
        if cls in KNOWN:
            entry["reason"] = KNOWN[cls]
            diffs[cls] = entry
        else:
            unexplained[cls] = entry
    return {
        "offline_total": sum(off.values()),
        "engine_total": sum(eng.values()),
        "total_diff": sum(eng.values()) - sum(off.values()),
        "explained": diffs,
        "unexplained": unexplained,
        "ok": not unexplained,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--offline", required=True, help="JSON: lista obiektów z find_vobs (wszystkie strony)")
    parser.add_argument("--engine", required=True, help="JSON: vobdump_*.json z engine_load_check (lista wierszy)")
    args = parser.parse_args(argv)
    with open(args.offline, encoding="utf-8") as f:
        offline = json.load(f)
    with open(args.engine, encoding="utf-8") as f:
        engine = json.load(f)
    result = reconcile(offline, engine)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
