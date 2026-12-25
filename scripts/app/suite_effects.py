#!/usr/bin/env python3
"""Pakiet „skutki”: każde polecenie zmieniające świat, z czterema osobnymi dowodami (A-06). Bez gry.

Dla każdego polecenia osobno:
  effect      zapisany plik .ZEN, czytany NIEZALEŻNYM czytnikiem (tests/offline/zen_archive.py, bez ZenKit), ma dokładnie oczekiwaną zmianę
              i żadnej innej; oczekiwanie jest zapisane tutaj, nie pochodzi z odpowiedzi polecenia,
  persisted   świat otwarty z tego pliku i zapisany ponownie daje te same dane,
  undo        cofnięcie przywraca dane sprzed polecenia; jest to też kontrola, że porównanie nie zawsze widzi zmianę,
  negative    błędne wywołanie jest odrzucone, a plik po nim jest identyczny z plikiem sprzed niego.

  python scripts/app/suite_effects.py <świat BIN_SAFE z siatką> <zenbridge-offline>   (uruchamia go też ctest)
Wynik: build/api-suite/<znacznik>-effects/result.json; poziomy zbiera command_coverage.py
"""
import json
import math
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests" / "offline"))
import zen_archive as za  # noqa: E402
import apisuite  # noqa: E402


POSITION, BOX, ROTATION = "trafoOSToWSPos", "bbox3DWS", "trafoOSToWSRot"


def decode(kind, value):
    if kind == "string":
        return value[2:].decode("latin-1")
    if kind in ("int", "bool", "enum", "word", "byte") and len(value) == 4:
        return struct.unpack("<i", value)[0]
    if kind == "float":
        return round(struct.unpack("<f", value)[0], 3)
    if kind == "vec3":
        return tuple(round(v, 2) + 0.0 for v in struct.unpack("<3f", value))
    if kind == "rawFloat":
        return tuple(round(v, 2) + 0.0 for v in struct.unpack(f"<{(len(value) - 2) // 4}f", value[2:]))
    if kind == "raw" and len(value) == 38:
        return tuple(round(v, 3) + 0.0 for v in struct.unpack("<9f", value[2:]))
    return value.hex()


def read_world(path):
    """Świat z pliku: obiekty (w kolejności, z rodzicem i polami), waypointy, liczba dróg, bajty siatki."""
    data = Path(path).read_bytes()
    vobs, points, ways, stack, pending = [], {}, 0, [], None
    point = None
    depth = frame = None
    for level, cls, _, key, kind, value in za.read_fields(data):
        v = decode(kind, value)
        if key.startswith("childs") and key[6:].isdigit():
            if stack:
                stack[-1][1] -= 1
            if pending is not None:
                stack.append([pending, v])
            elif key == "childs0":
                stack.append([None, v])
            while stack and stack[-1][1] == 0:
                stack.pop()
            pending = None
        elif key == "pack" and depth is not None and level > depth:  # klatka kamery: osobny obiekt wewnątrz VOba
            frame = 0 if frame is None else frame + 1
        elif key == "pack":
            depth, frame = level, None
            vobs.append({"class": cls.split(":")[0], "parent": stack[-1][0] if stack else None, "fields": {}})
            pending = len(vobs) - 1
        elif key == "waynetVersion":
            pending = None
        elif key == "wpName":
            point = points.setdefault(v, {})
        elif key == "numWays":
            ways = v
        elif point is not None and key in ("position", "direction", "waterDepth", "underWater"):
            point[key] = v
        elif vobs and point is None and not key.startswith("numWaypoints"):
            fields = vobs[-1]["fields"]
            if frame is not None and level > depth:
                key = f"klatka{frame}.{key}"
            if key.endswith("dataRaw") and len(value) == 85:  # postać spakowana: bryła, pozycja, obrót, znaczniki
                raw, prefix = value[2:], key[:-7]
                flags = raw[72] & ~0x10
                fields.update({prefix + BOX: decode("rawFloat", value[:26]), prefix + POSITION: decode("vec3", raw[24:36]), prefix + ROTATION: tuple(round(x, 3) + 0.0 for x in struct.unpack("<9f", raw[36:72])),
                               prefix + "cdDyn": raw[72] >> 4 & 1, prefix + "flags": bytes([flags]).hex() + raw[73:].hex()})
                continue
            fields[key] = [*fields[key], v] if isinstance(fields.get(key), list) else [fields[key], v] if key in fields else v
    objects = {}
    for i, o in enumerate(vobs):
        name = o["fields"].get("vobName") or f"#{i}"
        name = name if name not in objects else f"{name}~{i}"
        o["key"] = name
        objects[name] = o
    flat = {n: {"class": o["class"], "parent": vobs[o["parent"]]["key"] if o["parent"] is not None else None, **o["fields"]} for n, o in objects.items()}
    return {"objects": flat, "points": points, "ways": ways, "mesh": za.mesh_section(data)}


def difference(a, b):
    """{(obiekt, pole): (przed, po)}; pole None = obiekt dodany albo usunięty."""
    out = {}
    for group in ("objects", "points"):
        for name in {**a[group], **b[group]}:
            x, y = a[group].get(name), b[group].get(name)
            if x is None or y is None:
                out[(name, None)] = (x is not None, y is not None)
                continue
            for key in {**x, **y}:
                if x.get(key) != y.get(key):
                    out[(name, key)] = (x.get(key), y.get(key))
    if a["ways"] != b["ways"]:
        out[("ways", None)] = (a["ways"], b["ways"])
    if a["mesh"] != b["mesh"]:
        out[("mesh", None)] = (len(a["mesh"]), len(b["mesh"]))
    return out


def build(s, fixture):
    """Świat, na którym działają wszystkie przypadki. Nazwy są niepowtarzalne, bo po nich rozpoznaje obiekty niezależny czytnik."""
    s.call("open_world", path=str(fixture))
    ids = {}
    for kind, name, position, props, parent in (
            ("zCVob", "ROOT", [0, 0, 0], {}, None), ("zCVob", "KID", [10, 0, 0], {}, "ROOT"), ("zCVob", "KID2", [20, 0, 0], {}, "ROOT"), ("zCVob", "LONE", [100, 50, 100], {}, None),
            ("zCVobLight", "LAMP", [0, 100, 0], {"range": 500}, None), ("oCMobContainer", "CHEST", [50, 0, 0], {"contents": "ITMI_GOLD:5"}, None), ("zCMover", "GATE", [200, 0, 0], {}, None),
            ("zCTrigger", "TRIG", [300, 0, 0], {"target": "GATE"}, None), ("zCCSCamera", "SHOT", [0, 300, 0], {}, None), ("oCItem", "GOLD", [60, 0, 0], {"instance": "ITMI_GOLD"}, None)):
        ids[name] = s.call("add_object", type=kind, name=name, position=position, properties=props, **({"parent_id": ids[parent]} if parent else {}))["id"]
    s.call("mover_key", id=ids["GATE"], op="insert", index=0, position=[200, 0, 0], rotation=[0, 0, 0, 1])
    s.call("mover_key", id=ids["GATE"], op="insert", index=1, position=[200, 100, 0], rotation=[0, 0, 0, 1])
    for t, x in ((0, 0), (2, 100)):
        s.call("camera_add_frame", id=ids["SHOT"], frame={"position": [x, 300, 0], "time": t})
    for name, x in (("WP_A", 0), ("WP_B", 100), ("WP_C", 200), ("OLD_1", 300)):
        s.call("add_waypoint", name=name, position=[x, 0, 0])
    s.call("connect_waypoints", a="WP_A", b="WP_B")
    s.call("light_preset_create", name="PRESET", overrides={"range": 777.0})
    return ids


def main():
    if len(sys.argv) != 3:
        sys.exit("użycie: suite_effects.py <świat BIN_SAFE z siatką> <zenbridge-offline>")
    apisuite.OFFLINE_EXE = Path(sys.argv[2]).resolve()
    s = apisuite.Suite("effects")
    evidence = s.measurements["evidence"] = {}
    mesh = za.mesh_section(Path(sys.argv[1]).read_bytes())
    fixture = s.work / "EFFECTS.ZEN"
    fixture.write_bytes(za.write_binsafe(za.world([za.vob("BASE", (500, 0, 500)), za.vob("MODOBJ", (900, 0, 900), "modCThing:zCVob", 5, [("modInt", "int", 7), ("modText", "string", "abc")])], mesh)))
    other = s.work / "OTHER.ZEN"
    other.write_bytes(za.write_binsafe(za.world([za.vob("GUEST", (7, 0, 0))], mesh)))
    s.core.offline.start()
    session = s.core.offline.call("open_world", path=str(other))["session"]
    guest = s.core.offline.call("find_vobs", session=session)["objects"][0]["id"]
    s.core.offline.call("close_world", session=session)
    ids = build(s, fixture)
    number = [0]

    def saved():
        number[0] += 1
        return Path(s.call("save_world", name=f"E{number[0]}")["path"])

    base_file = saved()
    base = read_world(base_file)
    s.check("czytnik widzi zbudowany świat", {"ROOT", "KID", "LAMP", "GATE", "SHOT", "BASE"} <= base["objects"].keys() and base["points"].keys() == {"WP_A", "WP_B", "WP_C", "OLD_1"} and base["ways"] == 1
            and base["objects"]["KID"]["parent"] == "ROOT" and base["objects"]["LAMP"]["parent"] is None and base["objects"]["LAMP"][POSITION] == (0, 100, 0), {k: v["parent"] for k, v in base["objects"].items()})

    def case(command, params, expected, bad, code=None, tolerant=()):
        """expected(różnica, świat po) -> bool; bad: parametry błędnego wywołania; tolerant: pola, które mogą się zmienić dodatkowo."""
        proof = evidence[command] = {"effect": False, "persisted": False, "undo": False, "negative": False}
        try:
            refused = s.fails(command, **bad)
            untouched = not difference(base, read_world(saved()))
            proof["negative"] = refused is not None and (code is None or refused == code) and untouched
            s.check(f"{command}: błędne wywołanie odrzucone, świat bez zmian", proof["negative"], (refused, untouched))
            s.call(command, **params)
            path = saved()
            after = read_world(path)
            diff = {k: v for k, v in difference(base, after).items() if k[1] not in tolerant or k[1] is None}
            proof["effect"] = bool(diff) and bool(expected(diff, after))
            s.check(f"{command}: w pliku jest dokładnie oczekiwana zmiana", proof["effect"], {str(k): v for k, v in list(diff.items())[:12]})
            reopened = s.call_other(path)
            proof["persisted"] = not difference(after, reopened)
            s.check(f"{command}: trwałe po otwarciu i ponownym zapisie", proof["persisted"], list(difference(after, reopened).items())[:5])
            s.call("undo")
            left = difference(base, read_world(saved()))
            proof["undo"] = not left
            s.check(f"{command}: cofnięcie przywraca stan", proof["undo"], list(left.items())[:5])
        except Exception as e:  # noqa: BLE001
            s.check(f"{command}: bez wyjątku", False, f"{type(e).__name__}: {e}")
        if read_world(saved()) != base:  # następny przypadek musi zacząć od tego samego świata
            s.call("open_world", path=str(base_file), discard=True)
            s.call("light_preset_create", name="PRESET", overrides={"range": 777.0})
            for name in ids:
                ids[name] = s.call("find_objects", name_regex=f"^{name}$")["objects"][0]["id"]

    def call_other(path):
        """Otwiera zapis w osobnej sesji backendu, zapisuje go jeszcze raz i czyta wynik."""
        backend = s.core.offline
        session = backend.call("open_world", path=str(path))["session"]
        out = path.with_name(path.stem + "_AGAIN.ZEN")
        try:
            backend.call("save_experimental", session=session, output=str(out), enabled=True)
        finally:
            backend.call("close_world", session=session)
        result = read_world(out)
        for item in out.parent.glob(out.name + "*"):
            item.unlink()
        return result

    s.call_other = call_other
    keys = lambda d: set(d)  # noqa: E731
    moved = lambda d, name, to: d.get((name, POSITION), (0, 0))[1] == tuple(to)  # noqa: E731
    only = lambda d, *names: {k[0] for k in d} == set(names)  # noqa: E731
    added = lambda d: {k[0] for k, v in d.items() if k[1] is None and v == (False, True)}  # noqa: E731
    removed = lambda d: {k[0] for k, v in d.items() if k[1] is None and v == (True, False)}  # noqa: E731
    I = ids
    ghost = "vob:999999"

    # ------------------------------------------------------------ obiekty
    case("add_object", {"type": "zCVob", "name": "NEW", "position": [1, 2, 3]}, lambda d, w: keys(d) == {("NEW", None)} and w["objects"]["NEW"][POSITION] == (1, 2, 3), {"type": "zCNope", "position": [0, 0, 0]})
    case("move_object", {"id": I["LONE"], "position": [5, 6, 7]}, lambda d, w: only(d, "LONE") and moved(d, "LONE", [5, 6, 7]) and keys(d) <= {("LONE", POSITION), ("LONE", BOX)}, {"id": ghost, "position": [0, 0, 0]})
    turned = tuple(round(v, 3) + 0.0 for v in (math.cos(math.radians(90)), 0, 1, 0, 1, 0, -1, 0, math.cos(math.radians(90))))
    case("rotate_object", {"id": I["LONE"], "axis": [0, 1, 0], "degrees": 90}, lambda d, w: only(d, "LONE") and d[("LONE", ROTATION)][1] in (turned, tuple(turned[3 * c + r] for r in range(3) for c in range(3))), {"id": I["LONE"], "axis": [0, 0, 0], "degrees": 90})
    case("delete_object", {"id": I["LONE"]}, lambda d, w: keys(d) == {("LONE", None)} and removed(d) == {"LONE"}, {"id": ghost})
    case("convert_object", {"id": I["LONE"], "type": "zCVobSpot"}, lambda d, w: w["objects"]["LONE"]["class"] == "zCVobSpot" and only(d, "LONE") and ("LONE", POSITION) not in d, {"id": I["LONE"], "type": "zCNope"})
    case("set_property", {"id": I["LAMP"], "field": "range", "value": 900}, lambda d, w: len(d) == 1 and list(d.values())[0] == (500.0, 900.0), {"id": I["LAMP"], "field": "nope", "value": 1})
    case("bulk_set_property", {"targets": {"ids": [I["CHEST"]]}, "field": "sound_material", "value": 2}, lambda d, w: len(d) == 1 and list(d.values())[0][1] == 2 and list(d)[0][0] == "CHEST", {"targets": {"ids": [I["CHEST"]]}, "field": "sound_material", "value": 6})
    case("copy_from_world", {"path": str(other), "ids": [guest], "offset": [100, 0, 0]}, lambda d, w: keys(d) == {("GUEST", None)} and w["objects"]["GUEST"][POSITION] == (107, 0, 0), {"path": str(other), "ids": ["vob:55"]})
    case("merge_world", {"path": str(other), "offset": [0, 9, 0]}, lambda d, w: keys(d) == {("GUEST", None)} and w["objects"]["GUEST"][POSITION] == (7, 9, 0), {"path": str(other) + ".brak"})
    case("rename_object", {"id": I["GATE"], "new_name": "GATE2", "update_references": True}, lambda d, w: {("GATE", None), ("GATE2", None)} <= keys(d) and "GATE2" in str(w["objects"]["TRIG"]) and only(d, "GATE", "GATE2", "TRIG"), {"id": ghost, "new_name": "X"})
    case("reparent_object", {"id": I["LONE"], "new_parent_id": I["ROOT"]}, lambda d, w: keys(d) == {("LONE", "parent")} and w["objects"]["LONE"]["parent"] == "ROOT", {"id": I["ROOT"], "new_parent_id": I["KID"]})
    case("duplicate_object", {"id": I["LONE"], "offset": [10, 0, 0], "name_mode": "prefix", "name_prefix": "COPY_"}, lambda d, w: keys(d) == {("COPY_LONE", None)} and w["objects"]["COPY_LONE"][POSITION] == (110, 50, 100), {"id": ghost})
    case("group_objects", {"targets": {"ids": [I["LONE"], I["GOLD"]]}, "name": "GROUP"}, lambda d, w: added(d) == {"GROUP"} and w["objects"]["LONE"]["parent"] == w["objects"]["GOLD"]["parent"] == "GROUP" and ("LONE", POSITION) not in d, {"targets": {"ids": [ghost]}, "name": "GROUP"})
    case("place_on_ground", {"id": I["LONE"]}, lambda d, w: only(d, "LONE") and ("LONE", POSITION) in d, {"id": ghost}) if False else None
    thing = s.call("unknown_objects")["objects"][0]["object"]
    case("set_unknown_field", {"object": thing, "field": "modText", "value": "dłuższy tekst"}, lambda d, w: d == {("MODOBJ", "modText"): ("abc", "dłuższy tekst".encode("cp1250").decode("latin-1"))}, {"object": thing, "field": "modInt", "value": "x"})
    case("add_engine_object", {"type": "zCZoneReverb", "name": "ECHO", "position": [1, 2, 3], "half_extents": [10, 10, 10], "fields": {"reverbPreset": 5}},
         lambda d, w: keys(d) == {("ECHO", None)} and w["objects"]["ECHO"][POSITION] == (1, 2, 3) and w["objects"]["ECHO"]["reverbPreset"] == 5, {"type": "zCZoneReverb", "position": [0, 0, 0], "fields": {"reverbPreset": "x"}})
    case("remove_unknown_object", {"object": thing}, lambda d, w: keys(d) == {("MODOBJ", None)} and removed(d) == {"MODOBJ"}, {"object": 99})
    case("container_set_items", {"id": I["CHEST"], "items": [{"instance": "ITPO_X", "count": 3}]}, lambda d, w: len(d) == 1 and "ITPO_X:3" in list(d.values())[0][1], {"id": I["LONE"], "items": [{"instance": "A", "count": 1}]})
    # -------------------------------------------------------- operacje masowe
    pair = {"targets": {"ids": [I["LONE"], I["GOLD"]]}}
    wrong = {"targets": {"ids": [I["LONE"], ghost]}}  # pierwszy cel istnieje: odmowa musi cofnąć całość
    case("bulk_move", {**pair, "offset": [0, 10, 0]}, lambda d, w: only(d, "LONE", "GOLD") and moved(d, "LONE", [100, 60, 100]) and moved(d, "GOLD", [60, 10, 0]), {**wrong, "offset": [0, 10, 0]})
    case("bulk_set_property", {**pair, "field": "cd_dynamic", "value": not base["objects"]["LONE"]["cdDyn"]}, lambda d, w: keys(d) == {("LONE", "cdDyn"), ("GOLD", "cdDyn")}, {**pair, "field": "range", "value": 5})
    case("bulk_rename", {**pair, "pattern": "N_{n:02}"}, lambda d, w: added(d) == {"N_01", "N_02"} and removed(d) == {"LONE", "GOLD"}, {**wrong, "pattern": "N_{n}"})
    case("bulk_reparent", {**pair, "new_parent_id": I["ROOT"]}, lambda d, w: keys(d) == {("LONE", "parent"), ("GOLD", "parent")}, {**pair, "new_parent_id": ghost})
    case("bulk_remove", pair, lambda d, w: removed(d) == {"LONE", "GOLD"} and len(d) == 2, wrong)
    case("bulk_duplicate", {**pair, "offset": [0, 0, 5]}, lambda d, w: len(added(d)) == 2 and len(d) == 2, wrong)
    case("array_objects", {"targets": {"ids": [I["LONE"]]}, "count": 3, "offset": [10, 0, 0]}, lambda d, w: len(added(d)) == 3 and sorted(w["objects"][n][POSITION][0] for n in added(d)) == [110, 120, 130], {"targets": {"ids": [I["LONE"]]}, "count": 0})
    case("rotate_group", {**pair, "pivot": [0, 0, 0], "axis": [0, 1, 0], "degrees": 180}, lambda d, w: only(d, "LONE", "GOLD") and moved(d, "LONE", [-100, 50, -100]), {**pair, "pivot": [0, 0, 0], "axis": [0, 0, 0], "degrees": 10})
    case("replace_in_property", {**pair, "field": "name", "find": "LO", "replacement": "PH"}, lambda d, w: added(d) == {"PHNE"} and removed(d) == {"LONE"}, {**pair, "field": "nope", "find": "a", "replacement": "b"})
    # ------------------------------------------------- movery, kamery, triggery
    case("mover_key", {"id": I["GATE"], "op": "remove", "index": 1}, lambda d, w: only(d, "GATE"), {"id": I["GATE"], "op": "remove", "index": 9})
    case("mover_edit_key", {"id": I["GATE"], "op": "clear"}, lambda d, w: only(d, "GATE"), {"id": I["LONE"], "op": "clear"})
    case("camera_add_frame", {"id": I["SHOT"], "frame": {"position": [200, 300, 0], "time": 5}}, lambda d, w: only(d, "SHOT") and w["objects"]["SHOT"]["numPos"] == 3 and w["objects"]["SHOT"]["klatka2.time"] == 5, {"id": I["LONE"], "frame": {"position": [0, 0, 0], "time": 1}})
    case("camera_remove_frame", {"id": I["SHOT"], "index": 1}, lambda d, w: only(d, "SHOT") and w["objects"]["SHOT"]["numPos"] == 1, {"id": I["SHOT"], "index": 9})
    case("camera_set_frame", {"id": I["SHOT"], "index": 1, "changes": {"roll_angle": 12.5}}, lambda d, w: len(d) == 1 and w["objects"]["SHOT"]["klatka1.angleRollDeg"] == 12.5, {"id": I["SHOT"], "index": 9, "changes": {"roll_angle": 1}})
    case("camera_retime", {"id": I["SHOT"], "total_time": 8}, lambda d, w: only(d, "SHOT") and w["objects"]["SHOT"]["klatka1.time"] == 8, {"id": I["SHOT"], "total_time": 0})
    case("trigger_volume", {"id": I["TRIG"], "center": [300, 0, 0], "size": [20, 40, 60]}, lambda d, w: keys(d) == {("TRIG", BOX), ("TRIG", "cdDyn")} and d[("TRIG", BOX)][1] == (290, -20, -30, 310, 20, 30) and d[("TRIG", "cdDyn")] == (0, 1), {"id": I["TRIG"], "size": [-1, 1, 1]})
    case("light_preset_apply", {"name": "PRESET", "ids": [I["LAMP"]]}, lambda d, w: only(d, "LAMP") and 777.0 in [v[1] for v in d.values()], {"name": "BRAK", "ids": [I["LAMP"]]})
    # ------------------------------------------------------------- WayNet
    case("add_waypoint", {"name": "WP_N", "position": [1, 1, 1]}, lambda d, w: keys(d) == {("WP_N", None)} and w["points"]["WP_N"]["position"] == (1, 1, 1), {"name": "WP_A", "position": [0, 0, 0]})
    case("set_waypoint", {"name": "WP_C", "field": "position", "value": [9, 9, 9]}, lambda d, w: keys(d) == {("WP_C", "position")} and w["points"]["WP_C"]["position"] == (9, 9, 9), {"name": "WP_C", "field": "nope", "value": 1})
    case("remove_waypoint", {"name": "WP_A"}, lambda d, w: keys(d) == {("WP_A", None), ("ways", None)} and w["ways"] == 0, {"name": "WP_NONE"})
    case("connect_waypoints", {"a": "WP_B", "b": "WP_C"}, lambda d, w: d == {("ways", None): (1, 2)}, {"a": "WP_B", "b": "WP_NONE"})
    case("disconnect_waypoints", {"a": "WP_A", "b": "WP_B"}, lambda d, w: d == {("ways", None): (1, 0)}, {"a": "WP_B", "b": "WP_NONE"})
    case("rename_waypoints_prefix", {"from_prefix": "OLD_", "to_prefix": "NEW_"}, lambda d, w: keys(d) == {("OLD_1", None), ("NEW_1", None)}, {"from_prefix": "", "to_prefix": "X"})
    case("merge_waypoints", {"keep": "WP_C", "drop": "WP_B"}, lambda d, w: keys(d) == {("WP_B", None)} and w["ways"] == 1, {"keep": "WP_C", "drop": "WP_NONE"})
    exported = s.call("waynet_export", output="effects-net.json")
    net = json.loads(Path(exported["path"] if "path" in exported else exported["output"]).read_text(encoding="utf-8"))
    for p in net["nodes"]:
        p["name"] = "IMP_" + p["name"]
    for e in net["edges"]:
        for k in ("a", "b"):
            e[k] = "IMP_" + e[k]
    case("waynet_import", {"data": net}, lambda d, w: added(d) == {"IMP_WP_A", "IMP_WP_B", "IMP_WP_C", "IMP_OLD_1"} and w["ways"] == 2, {"data": {"nodes": [{"name": "FRESH", "position": [0, 0, 0]}, {"name": "WP_A", "position": [0, 0, 0]}], "edges": []}})
    # -------------------------------------------- prefabrykaty i proceduralne
    prefab = s.call("export_prefab", id=I["ROOT"], output="effects-root.ZEN", enabled=True)
    prefab = prefab.get("path") or prefab.get("output")
    case("import_prefab", {"path": prefab, "name_prefix": "P_", "offset": [0, 0, 50]}, lambda d, w: added(d) == {"P_ROOT", "P_KID", "P_KID2"} and w["objects"]["P_KID"]["parent"] == "P_ROOT" and w["objects"]["P_KID"][POSITION] == (10, 0, 50), {"path": prefab + ".brak"})
    lo, hi = s.call("geometry_summary")["bounding_box"]["min"], s.call("geometry_summary")["bounding_box"]["max"]
    centre = [(lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2]
    area = {"center": centre, "radius": min(hi[0] - lo[0], hi[2] - lo[2]) / 2}
    on_floor = lambda w, names: all(abs(w["objects"][n][POSITION][1] - lo[1]) < 0.5 and math.dist((w["objects"][n][POSITION][0], w["objects"][n][POSITION][2]), centre) <= area["radius"] + 0.1 for n in names)  # noqa: E731
    case("scatter_objects", {"type": "zCVob", "name_prefix": "SC", "count": 3, "area": area}, lambda d, w: len(added(d)) == 3 == len(d) and on_floor(w, added(d)), {"type": "zCNope", "name_prefix": "SC", "count": 3, "area": area})
    case("populate_region", {"area": area, "layers": [{"name": "TREES", "count": 2, "assets": [{"visual": "TREE.3DS"}]}]}, lambda d, w: len(added(d)) == 2 == len(d) and all("TREE.3DS" in str(w["objects"][n]) for n in added(d)), {"area": area, "layers": []})
    square = {"min": [lo[0], lo[2]], "max": [hi[0], hi[2]]}
    case("suggest_waypoints", {"area": square, "apply": True, "spacing": 10, "cell": 10, "name_prefix": "AUTO", "min_component_cells": 1, "clearance": 0}, lambda d, w: added(d) and all(n.startswith("AUTO") for n in added(d)), {"area": {}, "apply": True})
    s.call("move_object", id=I["LONE"], position=[centre[0], lo[1] + 40, centre[1]])
    base_file2 = saved()
    base.update(read_world(base_file2))
    base_file = base_file2
    case("place_on_ground", {"id": I["LONE"]}, lambda d, w: only(d, "LONE") and abs(w["objects"]["LONE"][BOX][1] - lo[1]) < 0.5 or abs(w["objects"]["LONE"][POSITION][1] - lo[1]) < 0.5, {"id": ghost})
    s.call("undo")
    base.update(read_world(saved()))
    base_file = saved()
    # zestaw zmian z różnicy dwóch plików: obiekt przesunięty i światło zmienione w kopii
    s.call("move_object", id=I["LONE"], position=[1, 2, 3])
    s.call("set_property", id=I["LAMP"], field="range", value=333)
    target = saved()
    s.call("undo")
    s.call("undo")
    a, b = (s.core.offline.call("open_world", path=str(p))["session"] for p in (base_file, target))
    change_file = s.work / "changes.json"
    s.core.offline.call("changeset_create", base_session=a, target_session=b, output=str(change_file))
    for session in (a, b):
        s.core.offline.call("close_world", session=session)
    case("changeset_apply", {"path": str(change_file)}, lambda d, w: only(d, "LONE", "LAMP") and moved(d, "LONE", [1, 2, 3]) and 333.0 in [v[1] for v in d.values()], {"changeset": {"format": "inny"}})
    case("repair_world", {"codes": ["close_waypoints"], "include_unsafe": True, "waypoint_tolerance": 101.0}, lambda d, w: len(w["points"]) == 2 and not any(n in base["objects"] for n, _ in d), {"codes": 5})
    # -------------------------------------------------------------- siatka
    base.update(read_world(saved()))
    floats = lambda *v: struct.pack(f"<{len(v)}f", *v)  # noqa: E731
    fresh = lambda w, raw: raw in w["mesh"] and raw not in base["mesh"]  # noqa: E731
    polygon = s.call("inspect_polygon", polygon=0) if "inspect_polygon" in s.api.registry.commands() else None
    corners = len(polygon["vertices"]) if polygon and "vertices" in polygon else 4
    uv = [[0.25 + i, 0.75 + i] for i in range(corners)]
    case("set_polygon_uv", {"polygon": 0, "uv": uv}, lambda d, w: keys(d) == {("mesh", None)} and fresh(w, floats(0.25, 0.75)), {"polygon": 99999, "uv": uv})
    case("transform_uv", {"polygons": [0], "offset": [0.125, 0.375]}, lambda d, w: keys(d) == {("mesh", None)}, {"polygons": [99999], "offset": [1, 1]})
    case("set_material", {"index": 0, "field": "texture", "value": "ZB_NEW.TGA"}, lambda d, w: keys(d) == {("mesh", None)} and fresh(w, b"ZB_NEW.TGA"), {"index": 999, "field": "texture", "value": "A.TGA"})
    count = len(s.call("list_materials")["items"])
    case("set_polygon_material", {"polygons": [0], "material": count - 1}, lambda d, w: keys(d) == {("mesh", None)}, {"polygons": [0], "material": 999}) if count > 1 else None
    failed = sorted(c for c, p in evidence.items() if not all(p.values()))
    print(f"poleceń zmieniających świat: {len(evidence)}; bez kompletu dowodów: {failed}")
    return s.finish()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
