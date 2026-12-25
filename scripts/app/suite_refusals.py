#!/usr/bin/env python3
"""Pakiet testów: odmowy KAŻDEGO publicznego polecenia (bez gry). Lista poleceń pochodzi z describe, więc nowe polecenie jest objęte od razu.

Dla każdego polecenia:
  1. nieznany parametr, brak każdego wymaganego i zły typ każdego parametru: invalid_params ze wskazaniem parametru;
  2. poprawne typy, ale nieistniejący obiekt, plik albo brak silnika: nigdy internal_error, zawsze odmowa albo wynik bez zmiany świata;
  3. to samo bez otwartego świata.
Świat (obiekty z polami położenia, WayNet, materiały, rewizja) jest przed i po identyczny. Kontrola: ten sam odcisk zauważa prawdziwą zmianę.

  python scripts/app/suite_refusals.py [<świat> <zenbridge-offline>]
"""
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apisuite as asu  # noqa: E402
from zenbridge.api import _TYPES  # noqa: E402
from zenbridge.errors import ZbError  # noqa: E402

WRONG = ("tekst", 7.5, True, [1], {"a": 1}, None)
VALID = {"string": "zb_nie_ma", "integer": 987654321, "number": 987654321.0, "boolean": False, "array": [], "object": {}}
# Polecenia, których samo wykonanie z poprawnymi typami nie jest odmową, tylko zwykłą pracą na sesji.
SESSION = {"shutdown", "close_world", "undo", "redo", "recover_session", "begin_edit", "new_world"}

# Nie odwołują się do niczego, co musi istnieć: z poprawnymi typami słusznie wykonują pracę.
WORKS = {"add_waypoint", "camera_presets_import", "repair_world"}


class DeadEngine(asu.NoEngine):
    """Gra, która nie działa: każde użycie kończy się tak jak w EngineBackend po awarii."""
    def __getattr__(self, name):
        def refuse(*a, **k):
            raise ZbError("engine_down", "gra nie działa")
        return refuse


def valid(kind):
    value = VALID.get(kind)
    if value is not None and _TYPES[kind](value):
        return value
    return next(v for v in (*VALID.values(), [0.0, 0.0, 0.0], 1, 0.5) if _TYPES[kind](v))


def wrong(kind):
    return next((v for v in WRONG if v is not None and not _TYPES[kind](v)), None)


def fingerprint(s):
    objects = [[o["id"], o["type"], o["name"], o["position"], o["visual"]] for o in s.all_objects()]
    net = s.call("waynet_export")
    materials = s.call("list_materials")
    status = s.call("status")["world"]
    return hashlib.sha256(json.dumps([objects, net, materials, status["revision"], status["unsaved_changes"]], sort_keys=True).encode()).hexdigest()


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) == 3:  # CI: świat i program podane, bo nie ma lokalnych plików testowych
        os.environ["ZB_API_FIXTURE"], asu.OFFLINE_EXE = str(Path(sys.argv[1]).resolve()), Path(sys.argv[2]).resolve()
    s = asu.Suite("refusals")
    s.core.engine = DeadEngine()
    commands = {n: e["params"] for n, e in s.api.registry.commands().items()}

    def answer(command, params):
        r = s.api.handle({"command": command, "params": params}, client="suite")
        return None if r["ok"] else r["error"]

    def bad_requests():
        s.open_fixture()
        before, tried = fingerprint(s), 0
        s._since, s._refused = set(), set()
        for command, spec in sorted(commands.items()):
            base = {n: valid(rule["type"]) for n, rule in spec.items() if rule["required"]}
            problems = []
            e = answer(command, {**base, "zb_nieznany": 1})
            tried += 1
            if not e or e["code"] != "invalid_params" or e["details"].get("unknown") != ["zb_nieznany"]:
                problems.append(("nieznany parametr", e))
            for name, rule in spec.items():
                if rule["required"]:
                    e = answer(command, {k: v for k, v in base.items() if k != name})
                    tried += 1
                    if not e or e["code"] != "invalid_params" or e["details"].get("param") != name:
                        problems.append((f"brak {name}", e))
                value = wrong(rule["type"])
                if value is not None:
                    e = answer(command, {**base, name: value})
                    tried += 1
                    if not e or e["code"] != "invalid_params" or e["details"].get("param") != name:
                        problems.append((f"zły typ {name}={value!r}", e))
            s.commands_called.add(command)
            if not problems:
                s._refused.add(command)
            s.check(f"zle_dane_odrzucone:{command}", not problems, problems[:3])
        s.measurements["bad_requests"] = tried
        s.check("swiat_bez_zmian_po_zlych_danych", fingerprint(s) == before, f"{tried} żądań")

    def nothing_there(title):
        def run():
            crashes, changed = [], []
            for command, spec in sorted(commands.items()):
                if command in SESSION:
                    continue
                opened = s.call("status")["world"]
                e = answer(command, {n: valid(rule["type"]) for n, rule in spec.items() if rule["required"]})
                if e and e["code"] == "internal_error":
                    crashes.append((command, e["message"][:160]))
                now = s.call("status")["world"]
                if (now or {}).get("revision") != (opened or {}).get("revision"):
                    changed.append(command)
            s.check(f"{title}:bez_internal_error", not crashes, crashes)
            s.check(f"{title}:swiat_bez_nowej_rewizji", set(changed) <= WORKS, changed)
        return run

    def control():
        s.open_fixture()
        before = fingerprint(s)
        target = s.all_objects()[0]
        s.call("move_object", id=target["id"], position=[p + 1 for p in target["position"]])
        s.check("kontrola_odcisk_zauwaza_przesuniecie", fingerprint(s) != before)
        s.call("undo")

    s.guard("złe dane w każdym poleceniu", bad_requests)
    s.guard("poprawne typy, nieistniejące obiekty", nothing_there("nieistniejace"))
    s.guard("kontrola", control)
    s.call("close_world", discard=True)
    s.guard("bez otwartego świata", nothing_there("bez_swiata"))
    return s.finish()


if __name__ == "__main__":
    sys.exit(main())
