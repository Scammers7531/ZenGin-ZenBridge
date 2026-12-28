"""Odporność changeset_apply na niepoprawne dane (audyt 2026-12-28, P2).

  python tests/offline/test_changeset_input.py <zenbridge-offline> [--fuzz N] [--seed S] [--report]

Każdy zestaw idzie czterema drogami: podgląd (dry_run zestawu), podgląd protokołu (dry_run żądania), wykonanie skip i wykonanie abort.
Wymagane: backend żyje; zła struktura daje invalid_changeset ze wskazaniem operacji i pola, tak samo w podglądzie i w wykonaniu;
po odmowie świat, WayNet, historia undo i redo oraz dziennik są takie jak przedtem. --report tylko liczy awarie (pomiar starszej wersji).
"""
import argparse
import copy
import json
import random
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EMPTY = (
    'ZenGin Archive\n'
    'ver 1\n'
    'zCArchiverGeneric\n'
    'ASCII\n'
    'saveGame 0\n'
    'date 1.1.2000 0:00:00\n'
    'user ZenBridge\n'
    'END\n'
    'objects 2        \n'
    'END\n'
    '\n'
    '[% oCWorld:zCWorld 64513 0]\n'
    '\t[VobTree % 0 0]\n'
    '\t\tchilds0=int:0\n'
    '\t[]\n'
    '\t[WayNet % 0 0]\n'
    '\t\t[% zCWayNet 0 1]\n'
    '\t\t\twaynetVersion=int:1\n'
    '\t\t\tnumWaypoints=int:0\n'
    '\t\t\tnumWays=int:0\n'
    '\t\t[]\n'
    '\t[]\n'
    '\t[EndMarker % 0 0]\n'
    '\t[]\n'
    '[]\n'
)
FORMAT = "zenbridge-changeset-1"
failures, checks = [], 0


def check(name, passed, detail=""):
    global checks
    checks += 1
    if not passed:
        failures.append(name)
    if not passed or not name.startswith("·"):
        print(f"{'PASS' if passed else 'FAIL'}  {name}  {'' if passed else str(detail)[:900]}")


class Lost(Exception):
    pass


class Backend:
    def __init__(self, exe):
        self.exe, self.p = exe, None
        self.start()

    def start(self):
        self.p = subprocess.Popen([str(Path(self.exe).resolve())], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")

    def request(self, request):
        try:
            self.p.stdin.write((request if isinstance(request, str) else json.dumps(request)) + "\n")
            self.p.stdin.flush()
            line = self.p.stdout.readline()
        except OSError as e:
            raise Lost(str(e)) from None
        if not line:
            raise Lost(f"proces zakończony, kod {self.p.wait(timeout=20)}")
        reply = json.loads(line)
        if not reply["ok"] and reply["error"]["code"] in ("worker_crashed", "worker_timeout", "session_lost"):
            raise Lost(reply["error"]["code"])
        return reply

    def call(self, command, **params):
        reply = self.request({"command": command, "params": params})
        if not reply["ok"]:
            raise RuntimeError(f"{command}: {reply['error']}")
        return reply["result"]

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=60)


class World:
    """Mały świat z obiektami, WayNetem, krokami undo i czekającym redo."""

    def __init__(self, exe, folder):
        self.zb, self.path = Backend(exe), Path(folder) / "maly.ZEN"
        self.path.write_text(EMPTY, encoding="ascii", newline="\n")
        self.open()

    def open(self):
        zb = self.zb
        self.s = zb.call("open_world", path=str(self.path))["session"]
        zb.call("begin_edit", session=self.s)
        zb.call("add_object", session=self.s, type="zCVob", name="KORZEN", position=[0, 0, 0], visual="A.3DS")
        zb.call("add_object", session=self.s, type="zCVobLight", name="LAMPA", position=[10, 0, 0])
        zb.call("add_object", session=self.s, type="zCTrigger", name="WYZWALACZ", position=[20, 0, 0])
        for name, x in (("WP_A", 0), ("WP_B", 100), ("WP_C", 200)):
            zb.call("add_waypoint", session=self.s, name=name, position=[x, 0, 0], direction=[0, 0, 1])
        zb.call("connect_waypoints", session=self.s, a="WP_A", b="WP_B")
        zb.call("add_object", session=self.s, type="zCVob", name="DO_PONOWIENIA", position=[5, 5, 5])
        zb.call("undo", session=self.s)
        self.base = self.state()

    def restart(self):
        try:
            self.zb.p.kill()
            self.zb.p.wait(timeout=20)
        except OSError:
            pass
        self.zb.start()
        self.open()

    def state(self, journal=True):
        objects = [self.zb.call("get_object", session=self.s, id=o["id"]) for o in self.zb.call("find_vobs", session=self.s, limit=1000)["objects"]]
        net, history = self.zb.call("waynet_export", session=self.s), self.zb.call("undo", session=self.s, steps=0)
        return json.dumps([objects, net, history, self.zb.call("journal", session=self.s)["count"] if journal else None], sort_keys=True)


def operations():
    """Poprawna operacja każdego rodzaju, zgodna ze światem testowym."""
    return {
        "add": {"op": "add", "key": "zCVob|NOWY", "type": "zCVob", "name": "NOWY", "position": [1, 2, 3], "rotation": [1, 0, 0, 0, 1, 0, 0, 0, 1], "visual": "B.3DS", "parent": "zCVob|KORZEN",
                "properties": {"far_clip_scale": 1.5}, "fields": {"cd_static": True, "bbox": {"min": [0, 0, 0], "max": [2, 4, 6]}}},
        "remove": {"op": "remove", "key": "zCVobLight|LAMPA", "old": {"position": [10, 0, 0], "visual": None}},
        "set": {"op": "set", "key": "zCVob|KORZEN", "field": "position", "old": [0, 0, 0], "new": [7, 8, 9]},
        "reparent": {"op": "reparent", "key": "zCVobLight|LAMPA", "old": None, "new": "zCVob|KORZEN"},
        "wp_add": {"op": "wp_add", "name": "WP_NOWY", "position": [1, 2, 3], "direction": [0, 0, 1], "in_main_list": True, "water_depth": 0, "under_water": False},
        "wp_remove": {"op": "wp_remove", "name": "WP_C", "old": None},
        "wp_set": {"op": "wp_set", "name": "WP_C", "field": "position", "old": [200, 0, 0], "new": [210, 0, 0]},
        "edge_add": {"op": "edge_add", "a": "WP_B", "b": "WP_C"},
        "edge_remove": {"op": "edge_remove", "a": "WP_A", "b": "WP_B"},
    }


JUNK = [None, True, 5, -1, 1e300, "", "tekst", [], [1], [1, 2], [1, 2, "3"], [1, None, 3], [1, 2, 3, 4], {}, {"x": 1, "y": 2, "z": 3}, [[1, 2, 3]], [{}], "1, 2, 3"]
# Pola, bez których operacja nie ma sensu; reszta jest opcjonalna i jej brak nie jest błędem.
REQUIRED = {"add": ("key", "type", "name", "position"), "remove": ("key",), "set": ("key", "field", "old", "new"), "reparent": ("key", "new"),
            "wp_add": ("name", "position", "direction"), "wp_remove": ("name",), "wp_set": ("name", "field", "new"), "edge_add": ("a", "b"), "edge_remove": ("a", "b")}


def changeset(ops, **extra):
    return {"format": FORMAT, "ops": ops, **extra}


def run(world, body, only=None):
    """Cztery drogi. Zwraca {droga: kod odpowiedzi albo "ok"}; po odmowie i po podglądzie sprawdza stan."""
    out, details = {}, {}
    for way in ("dry_run", "protocol_dry_run", "skip", "abort"):
        params = {"session": world.s, "changeset": body, "on_conflict": "abort" if way == "abort" else "skip"}
        if only is not None:
            params["only"] = only
        if way == "dry_run":
            params["dry_run"] = True
        request = {"command": "changeset_apply", "params": params}
        if way == "protocol_dry_run":
            request["dry_run"] = True
        try:
            reply = world.zb.request(request)
            out[way] = "ok" if reply["ok"] else reply["error"]["code"]
            details[way] = None if reply["ok"] else reply["error"]
            now = world.state()
            if out[way] == "ok":
                if way in ("skip", "abort") and now != world.base:
                    world.zb.call("undo", session=world.s)
                world.zb.call("rollback_edit", session=world.s)
                world.zb.call("close_world", session=world.s)
                world.open()  # podgląd z definicji czyści redo, a wykonanie je zastępuje; następna droga zaczyna od czystego stanu
            elif now != world.base:
                out[way] += "+ZMIENIONY_STAN"
                world.restart()
        except Lost as e:
            out[way] = f"AWARIA ({e})"
            world.restart()
    return out, details


def refused(world, name, body, only=None, code="invalid_changeset", where=None):
    out, details = run(world, body, only)
    good = set(out.values()) == {code}
    if good and where:
        index, field = where
        for d in details.values():
            first = d["details"]["errors"][0]
            good = good and (first["index"], first["field"]) == (index, field) and first["expected"] and "op" in first
    check("· " + name, good, f"{out} {details.get('skip')}")
    return good


def structure_tests(world):
    ops = operations()
    good = ops["wp_add"]
    before = len(failures)
    for kind, op in ops.items():
        for field in REQUIRED[kind]:
            bad = {k: v for k, v in op.items() if k != field}
            # zła operacja stoi PO poprawnej: odmowa musi zapaść przed pierwszą zmianą świata
            first = dict(good, name="WP_PIERWSZY")
            refused(world, f"{kind} bez {field}", changeset([first, bad]), where=(1, field))
    check("brakujące wymagane pola każdego rodzaju operacji", len(failures) == before)
    before = len(failures)
    for field in ("position", "direction"):
        for value in ([], [1], [1, 2], [1, 2, 3, 4], [1, 2, "3"], [1, None, 3], {"x": 1, "y": 2, "z": 3}, "1 2 3", None, 5, [1, 2, 1e300]):
            refused(world, f"wp_add {field}={value}", changeset([dict(ops["wp_add"], **{field: value})]), where=(0, field))
    for value in ([1, 0, 0], [1] * 8, [1] * 10, ["1"] * 9, "obrót", 5, {}):
        refused(world, f"add rotation={value}", changeset([dict(ops["add"], rotation=value)]), where=(0, "rotation"))
    check("niekompletne i błędne tablice", len(failures) == before)
    before = len(failures)
    for value in (None, 5, "op", [], [ops["add"]], True):
        refused(world, f"operacja nie jest obiektem: {value!r}"[:80], changeset([value]), where=(0, None))
    for value in (None, 5, [], {}):
        refused(world, f"op={value}", changeset([dict(ops["add"], op=value)]), where=(0, "op"))
    refused(world, "operacja bez op", changeset([{k: v for k, v in ops["add"].items() if k != "op"}]), where=(0, "op"))
    for value in (None, 5, "x", {}, True):
        refused(world, f"ops={value}", {"format": FORMAT, "ops": value})
    refused(world, "brak ops", {"format": FORMAT})
    for value in (None, 5, [], "zenbridge-changeset-2"):
        refused(world, f"format={value}", {"format": value, "ops": []})
    refused(world, "brak formatu", {"ops": []})
    check("nieprawidłowa struktura zestawu", len(failures) == before)
    before = len(failures)
    for only in ({"kind": ["add"]}, {"kinds": "add"}, {"kinds": [1]}, {"indices": [-1]}, {"indices": ["0"]}, {"indices": 0}, {"key_prefix": 5}, {"kinds": None}):
        refused(world, f"only={only}", changeset([ops["add"]]), only=only, code="invalid_params")
    check("nieprawidłowy filtr only nie rozszerza zestawu na wszystko", len(failures) == before)
    many = changeset([{"op": "edge_add", "a": "WP_A"} for _ in range(60)])
    reply = world.zb.request({"command": "changeset_apply", "params": {"session": world.s, "changeset": many}})
    d = reply["error"]["details"] if not reply["ok"] else {}
    check("odpowiedź wymienia wiele błędów naraz i podaje ich liczbę", d.get("error_count") == 60 and 1 < len(d.get("errors", [])) <= 20, reply)


def semantics_tests(world):
    """Poprawne operacje, konflikty i wartości opcjonalne działają jak dotąd."""
    ops = operations()
    for kind, op in ops.items():
        out, _ = run(world, changeset([op]))
        expected = {"dry_run": "ok", "protocol_dry_run": "ok", "skip": "ok", "abort": "changeset_conflict" if kind == "wp_remove" else "ok"}
        check(f"poprawna operacja {kind}", out == expected, out)
    slim = {k: ops["add"][k] for k in ("op", "key", "type", "name", "position")}
    for label, op in (("bez pól opcjonalnych", slim), ("z polami opcjonalnymi null", dict(slim, parent=None, visual=None, rotation=None, properties=None, fields=None))):
        r = world.zb.call("changeset_apply", session=world.s, changeset=changeset([op]), on_conflict="abort")
        o = world.zb.call("get_object", session=world.s, id=r["applied"][0]["id"])
        check(f"add {label}", (o["parent_id"], o["visual"], o["position"]) == (None, None, [1.0, 2.0, 3.0]), o)
        world.restart()
    conflicts = {"nieznany rodzaj operacji": {"op": "wymyślona"}, "istniejący klucz": dict(ops["add"], key="zCVob|KORZEN"), "brak rodzica": dict(ops["add"], parent="zCVob|BRAK"), "nieznany typ": dict(ops["add"], type="zCWymyslony"),
                 "inna wartość bazowa": dict(ops["set"], old=[1, 1, 1]), "wartość null": dict(ops["set"], new=None), "brak obiektu": dict(ops["set"], key="zCVob|BRAK"), "inny rodzic": dict(ops["reparent"], old="zCVob|X"),
                 "waypoint istnieje": dict(ops["wp_add"], name="WP_A"), "wp_remove bez stanu bazowego": {"op": "wp_remove", "name": "WP_C"}, "krawędź istnieje": {"op": "edge_add", "a": "WP_A", "b": "WP_B"},
                 "wp_remove z sąsiadami nie-tekstem": {"op": "wp_remove", "name": "WP_C", "old": {"node": {}, "edges": [1, None]}},
                 "nowa wartość złego typu": dict(ops["set"], new=[1, 2]), "nowa wartość waypointu złego typu": dict(ops["wp_set"], new={"x": 1}),
                 "krawędź do nieistniejącego punktu": {"op": "edge_add", "a": "WP_A", "b": "WP_BRAK"}, "nieznana właściwość": dict(ops["add"], properties={"wymyslona": 1})}
    for label, op in conflicts.items():
        r = world.zb.request({"command": "changeset_apply", "params": {"session": world.s, "changeset": changeset([dict(ops["wp_add"], name="WP_OBOK"), op]), "on_conflict": "skip"}})
        check(f"konflikt (skip): {label}", r["ok"] and r["result"]["conflict_count"] >= 1 and any(a["key"] == "WP_OBOK" for a in r["result"]["applied"]), r)
        world.restart()
        r = world.zb.request({"command": "changeset_apply", "params": {"session": world.s, "changeset": changeset([dict(ops["wp_add"], name="WP_OBOK"), op]), "on_conflict": "abort"}})
        check(f"konflikt (abort) cofa wszystko i zachowuje redo: {label}", not r["ok"] and r["error"]["code"] == "changeset_conflict" and world.state() == world.base, r)
        world.restart()


def value_tests(world):
    """Każde pole obiektu i punktu z niepasującą wartością: konflikt albo zmiana, którą da się dokładnie cofnąć. Nigdy błąd całości ani ślad."""
    zb, bad, runs = world.zb, [], 0
    values = [None, True, -1, 1e300, "tekst", [], [[1], 8, 9], [7, 8, [1]], [1, None, 3], {"min": [1, 2, 3], "max": [1, [2], 3]}, {"x": 1}]
    cases = []
    for o in zb.call("find_vobs", session=world.s, limit=100)["objects"]:
        o = zb.call("get_object", session=world.s, id=o["id"])
        fields = {**{k: v for k, v in o.items() if k != "properties"}, **o["properties"]}
        cases += [{"op": "set", "key": f"{o['type']}|{o['name']}", "field": k, "old": v} for k, v in fields.items()]
    node = next(n for n in zb.call("waynet_export", session=world.s)["nodes"] if n["name"] == "WP_C")
    cases += [{"op": "wp_set", "name": "WP_C", "field": k, "old": v} for k, v in node.items()]
    for case in cases:
        for value in values:
            runs += 1
            before = world.state(journal=False)  # dziennik zapisuje także przyjęte wywołanie z samymi konfliktami
            r = zb.request({"command": "changeset_apply", "params": {"session": world.s, "changeset": changeset([dict(case, new=value)])}})
            changed = r["ok"] and r["result"]["applied_count"]
            if changed:
                zb.call("undo", session=world.s)
            after = world.state(journal=False)
            if not r["ok"] or (json.loads(after)[:2] != json.loads(before)[:2] if changed else after != before):
                bad.append((case["op"], case.get("key", "WP_C"), case["field"], value, r.get("error")))
    check(f"złe wartości wszystkich pól: {len(cases)} pól", not bad and runs > 300, (len(bad), bad[:5]))
    world.restart()
    ops = operations()
    r = zb.request({"command": "changeset_apply", "params": {"session": world.s, "changeset": changeset([dict(ops["add"], properties={"far_clip_scale": [1]}, fields={"position": [[1], 2, 3]})])}})
    check("add ze złą wartością właściwości dodaje obiekt i zgłasza property_errors", r["ok"] and r["result"]["applied_count"] == 1 and len(r["result"]["applied"][0]["property_errors"]) == 2, r)
    world.restart()
    failing = changeset([dict(ops["wp_set"]), dict(ops["set"], new=[[1], 8, 9])])
    for label, request in (("podgląd protokołu", {"dry_run": True}), ("abort", {})):
        r = zb.request({"command": "changeset_apply", **request, "params": {"session": world.s, "changeset": failing, "on_conflict": "abort"}})
        check(f"konflikt po udanej operacji zachowuje redo: {label}", not r["ok"] and r["error"]["code"] == "changeset_conflict" and world.state() == world.base, r)
        world.restart()


def history_tests(world):
    zb, s = world.zb, world.s
    bad = changeset([dict(operations()["wp_add"]), {"op": "edge_add", "a": "WP_A"}])
    for _ in range(25):
        zb.request({"command": "changeset_apply", "params": {"session": s, "changeset": bad}})
    check("25 odmów nie zmienia stanu ani historii", world.state() == world.base)
    batch = zb.call("batch", atomic=True, single_undo=True, session=s, commands=[{"command": "changeset_apply", "params": {"session": s, "changeset": bad}}])
    check("odmowa w atomowym wsadzie zachowuje stan i redo", batch["failed_index"] == 0 and batch["rolled_back"] and world.state() == world.base, batch)
    redone = zb.call("redo", session=s)
    names = [o["name"] for o in zb.call("find_vobs", session=s, limit=100)["objects"]]
    check("redo sprzed odmowy nadal działa", redone["redone_steps"] == 1 and "DO_PONOWIENIA" in names, redone)
    zb.call("undo", session=s, steps=100)
    check("undo do początku nadal działa", zb.call("find_vobs", session=s, limit=100)["total_matches"] == 0)
    zb.call("redo", session=s, steps=100)
    everything = json.loads(world.state())[0]
    check("ponowienie wszystkiego odtwarza obiekty", {o["name"] for o in everything} == {"KORZEN", "LAMPA", "WYZWALACZ", "DO_PONOWIENIA"})
    world.restart()


def export_test(world, folder):
    """Świat wyeksportowany po odmowach jest bajt w bajt taki jak bez nich (poza datą w nagłówku)."""
    def export(name):
        path = Path(folder) / name
        world.zb.call("export_preview", session=world.s, output=str(path))
        return b"\n".join(line for line in path.read_bytes().split(b"\n") if not line.startswith(b"date "))
    clean = export("czysty.ZEN")
    for kind, op in operations().items():
        for field in REQUIRED[kind]:
            world.zb.request({"command": "changeset_apply", "params": {"session": world.s, "changeset": changeset([operations()["add"], {k: v for k, v in op.items() if k != field}])}})
    check("eksport świata po odmowach jest identyczny", export("po-odmowach.ZEN") == clean)


def agent_mistakes():
    """Typowe pomyłki agentów AI: wymyślone nazwy pól, liczby jako tekst, inne kształty, fragmenty JSON w tekście."""
    ops = operations()
    a = ops["add"]
    yield "position jako obiekt", [dict(a, position={"x": 1, "y": 2, "z": 3})]
    yield "liczby jako tekst", [dict(a, position=["1", "2", "3"])]
    yield "pos zamiast position", [{**{k: v for k, v in a.items() if k != "position"}, "pos": [1, 2, 3]}]
    yield "id zamiast key", [{"op": "set", "id": "vob:1", "field": "position", "old": [0, 0, 0], "new": [1, 1, 1]}]
    yield "property zamiast field", [{"op": "set", "key": "zCVob|KORZEN", "property": "position", "old": [0, 0, 0], "new": [1, 1, 1]}]
    yield "value zamiast new", [{"op": "set", "key": "zCVob|KORZEN", "field": "position", "value": [1, 1, 1]}]
    yield "from i to zamiast a i b", [{"op": "edge_add", "from": "WP_A", "to": "WP_B"}]
    yield "krawędź jako tablica", [{"op": "edge_add", "edge": ["WP_A", "WP_B"]}]
    yield "operacja zapakowana", [{"add": {k: v for k, v in a.items() if k != "op"}}]
    yield "operacje w tekście JSON", json.dumps([a])
    yield "operacja jako tekst JSON", [json.dumps(a)]
    yield "ops jako obiekt", {"0": a}
    yield "podwójna tablica", [[a]]
    yield "wielkie litery", [dict(a, op="ADD")]
    yield "type zamiast op", [{**{k: v for k, v in a.items() if k != "op"}, "action": "add"}]
    yield "properties jako lista par", [dict(a, properties=[["range", 5]])]
    yield "parent jako obiekt", [dict(a, parent={"key": "zCVob|KORZEN"})]
    yield "rotation w stopniach", [dict(a, rotation=90)]
    yield "rotation jako macierz 3x3", [dict(a, rotation=[[1, 0, 0], [0, 1, 0], [0, 0, 1]])]
    yield "reparent bez new", [{"op": "reparent", "key": "zCVobLight|LAMPA", "parent": "zCVob|KORZEN"}]
    yield "undefined jako null", [dict(a, name=None)]
    yield "wartość w polu właściwości zagnieżdżona", [dict(a, properties={"far_clip_scale": {"value": 1.5}})]
    yield "bbox jako sześć liczb", [dict(a, fields={"bbox": [0, 0, 0, 1, 1, 1]})]
    yield "bbox bez max", [dict(a, fields={"bbox": {"min": [0, 0, 0]}})]
    yield "bbox z krótką tablicą", [dict(a, fields={"bbox": {"min": [0], "max": [1, 1, 1]}})]


def bulk(world, rounds=5, size=1100):
    """Ponad tysiąc operacji add bez parent i visual, jak w planie WorldBuildera. Pierwotna awaria wymagała też siatki dużego świata, więc
    ta próba sprawdza poprawny wynik, a nie odtwarza awarii (pomiar na prawdziwych danych: docs/AUDIT_FIXES_2026-12-28.md)."""
    ops = [{"op": "add", "key": f"zCVob|MASA_{i}", "type": "zCVob", "name": f"MASA_{i}", "position": [i, 0, 0], "properties": {"far_clip_scale": 1.0},
            "fields": {"cd_static": True, "bbox": {"min": [i, 0, 0], "max": [i + 1, 1, 1]}}} for i in range(size)]
    good = 0
    for _ in range(rounds):
        reply = world.zb.request({"command": "changeset_apply", "params": {"session": world.s, "changeset": changeset(ops), "on_conflict": "abort"}})
        good += reply["ok"] and reply["result"]["applied_count"] == size
        world.restart()
    return good, rounds


def mutate(rng, value, depth=0):
    """Losowe uszkodzenie jednego miejsca struktury."""
    if isinstance(value, dict) and value and rng.random() < 0.85:
        key = rng.choice(sorted(value))
        roll = rng.random()
        if roll < 0.3:
            del value[key]
        elif roll < 0.4:
            value[key + rng.choice(["s", "_", "Id"])] = value.pop(key)
        elif isinstance(value[key], (dict, list)) and roll < 0.75:
            value[key] = mutate(rng, value[key], depth + 1)
        else:
            value[key] = copy.deepcopy(rng.choice(JUNK))
        return value
    if isinstance(value, list) and value and rng.random() < 0.85:
        i, roll = rng.randrange(len(value)), rng.random()
        if roll < 0.35:
            del value[i]
        elif roll < 0.45:
            value.append(copy.deepcopy(value[i]))
        elif isinstance(value[i], (dict, list)) and roll < 0.85:
            value[i] = mutate(rng, value[i], depth + 1)
        else:
            value[i] = copy.deepcopy(rng.choice(JUNK))
        return value
    return copy.deepcopy(rng.choice(JUNK))


def judge(out):
    """Dopuszczalny wynik: brak awarii, stan po odmowie bez zmian, a zła struktura rozpoznana na każdej drodze tak samo."""
    codes = set(out.values())
    if any(c.startswith("AWARIA") or c.endswith("STAN") for c in codes):
        return False
    return codes == {"invalid_changeset"} if "invalid_changeset" in codes else codes <= {"ok", "changeset_conflict"}


def fuzz(world, count, seed, report):
    rng, totals, bad, crashes = random.Random(seed), Counter(), [], 0
    pool = list(operations().values())
    cases = [(f"agent: {name}", changeset(ops)) for name, ops in agent_mistakes()]
    for n in range(count):
        ops = [copy.deepcopy(rng.choice(pool)) for _ in range(rng.randint(1, 3))]
        body = {"ops": ops}
        for _ in range(rng.randint(1, 3)):
            body["ops"] = mutate(rng, body["ops"])
        cases.append((f"los {n}", changeset(body["ops"])))
    for name, body in cases:
        out, details = run(world, body)
        for way, c in out.items():
            totals[c.split(" ")[0]] += 1
            crashes += c.startswith("AWARIA")
        if not judge(out):
            bad.append((name, out, json.dumps(body["ops"], ensure_ascii=False)[:300], details.get("skip")))
    print(f"zestawów {len(cases)}, wykonań {sum(totals.values())}, wyniki: {dict(totals)}")
    if report:
        for b in bad[:12]:
            print("   ", b[0], b[1], b[2])
        return crashes, sum(totals.values()), len(bad)
    check(f"odporność: {len(cases)} zestawów czterema drogami", not bad, bad[:4])
    return crashes, sum(totals.values()), len(bad)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("exe")
    ap.add_argument("--fuzz", type=int, default=250)
    ap.add_argument("--seed", type=int, default=20261228)
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="zb-changeset-") as folder:
        world = World(args.exe, folder)
        if args.report:
            crashes, runs, wrong = fuzz(world, args.fuzz, args.seed, True)
            print(f"RAPORT: awarie {crashes} z {runs} wykonań, zestawy z niedopuszczalnym wynikiem: {wrong}")
        else:
            structure_tests(world)
            semantics_tests(world)
            value_tests(world)
            history_tests(world)
            export_test(world, folder)
            result = bulk(world)
            check("tysiąc operacji add bez parent i visual", result[0] == result[1], result)
            fuzz(world, args.fuzz, args.seed, False)
        world.zb.close()
    print(f"{'PASSED' if not failures else 'FAILED'}: {checks - len(failures)}/{checks}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
