"""Narzędzia edycji i odzyskiwanie sesji z prawdziwym zenbridge-offline, bez gry.

  python tests/app/test_real_tools.py <zenbridge-offline> <świat BIN_SAFE z siatką> <świat z siatką i drzewem BSP>

Światy wejściowe tworzy tests/offline/zen_archive.py (niezależnie od ZenKit), a wyniki są sprawdzane także w zapisanym pliku jego czytnikiem.
Przy każdej grupie jest kontrola, która musi się nie udać: odmowa, brak reakcji albo cofnięcie.
"""
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src" / "app"), str(ROOT / "tests" / "offline")]

import test_damaged_worlds as td  # noqa: E402  (wspólny zapis wyników)
import zen_archive as za  # noqa: E402
from zenbridge import annotate, spatial  # noqa: E402
from zenbridge.api import Dispatcher  # noqa: E402
from zenbridge.config import Config  # noqa: E402
from zenbridge.core import Core  # noqa: E402
from zenbridge.errors import EngineLost  # noqa: E402
from zenbridge.offline_backend import OfflineBackend  # noqa: E402

failures, count = [], 0


def check(name, passed, detail=""):
    global count
    count += 1
    td.results.append({"name": name, "passed": bool(passed), "detail": "" if passed else str(detail)[:600]})
    print(f"{'PASS' if passed else 'FAIL'}  {name}  {detail if not passed else ''}"[:900], flush=True)
    if not passed:
        failures.append(name)


class NoEngine:
    running, pid, starts, crashes = False, None, 0, 0

    def compile_lighting(self, world, quality, output, timeout, box=None, feather=0):
        """Zamiast silnika: ten sam świat jako wynik. Światło liczy gra (scenario_region_seam.py), tu chodzi o stan sesji."""
        self.last = {"box": box, "feather": feather}
        if self.crashes:  # prawdziwa gra przed awarią zdążyła już zabrać plik świata
            self.crashes -= 1
            Path(world).unlink()
            raise EngineLost("c0000005")
        shutil.move(str(world), str(output))
        return {"ok": True}

    def stop(self):
        pass

    def log_tail(self, lines=12):
        return []


class Program:
    def __init__(self, exe, work):
        self.offline = OfflineBackend(Path(exe), timeout=180)
        self.core = Core(Config(root=work, offline_exe=Path(exe), game_dir=work / "game", plugin_dll=work / "none", work_dir=work / "work"), self.offline, NoEngine())
        self.api = Dispatcher(self.core)

    def raw(self, command, /, **params):
        return self.api.handle({"command": command, "params": params})

    def __call__(self, command, /, **params):
        r = self.raw(command, **params)
        if not r["ok"]:
            raise AssertionError(f"{command}: {json.dumps(r['error'], ensure_ascii=False)}")
        return r["result"]

    def refused(self, name, code, command, /, **params):
        r = self.raw(command, **params)
        check(name, not r["ok"] and r["error"]["code"] == code, r)


def near(a, b, tolerance=1e-3):
    return len(a) == len(b) and all(abs(x - y) <= tolerance for x, y in zip(a, b))


def queries(zb):
    ids = {}
    for kind, name, position, props in (("zCVobLight", "L1", [0, 0, 0], {"range": 500}), ("oCItem", "ITEM", [10, 0, 0], {"instance": "ITMI_GOLD"}),
                                        ("oCMobContainer", "CHEST_A", [20, 0, 0], {"contents": "ITMI_GOLD:5,ITPO_HEALTH_01"}), ("oCMobDoor", "DOOR", [30, 0, 0], {}),
                                        ("oCMOB", "BARREL", [40, 0, 0], {}), ("zCTriggerList", "TLIST", [50, 0, 0], {}), ("zCMover", "GATE", [60, 0, 0], {}),
                                        ("oCZoneMusic", "MUSIC", [70, 0, 0], {}), ("zCVobSpot", "FP_X", [80, 0, 0], {}), ("zCVobSound", "SND", [90, 0, 0], {})):
        ids[name] = zb("add_object", type=kind, name=name, position=position, properties=props)["id"]
    ids["PARTICLES"] = zb("add_object", type="zCVob", name="PARTICLES", position=[100, 0, 0], visual="FIRE.PFX")["id"]
    ids["DECAL"] = zb("add_object", type="zCVob", name="DECAL", position=[110, 0, 0], visual="DECAL.TGA")["id"]
    ids["UNDER_GATE"] = zb("add_object", type="zCVob", name="UNDER_GATE", position=[61, 0, 0], visual="PLANK.3DS", parent_id=ids["GATE"])["id"]
    mine = set(ids)

    def names(**q):
        return {o["name"] for o in zb("find_objects", limit=1000, **q)["objects"]} & mine

    expected = {"lights": {"L1"}, "items": {"ITEM"}, "mobs": {"CHEST_A", "DOOR", "BARREL"}, "interactive_mobs": {"CHEST_A", "DOOR"}, "triggers": {"TLIST", "GATE"}, "movers": {"GATE"},
                "zones": {"MUSIC"}, "music_zones": {"MUSIC"}, "freepoints": {"FP_X"}, "sounds": {"SND"}, "particles": {"PARTICLES"}, "decals": {"DECAL"},
                "only_zcvob": {"PARTICLES", "DECAL", "UNDER_GATE"}, "zcvob_and_mobs": {"PARTICLES", "DECAL", "UNDER_GATE", "CHEST_A", "DOOR", "BARREL"},
                "without_movers": mine - {"GATE", "UNDER_GATE"}, "vobs": mine - {"ITEM", "GATE"}, "without_decals_and_particles": mine - {"DECAL", "PARTICLES"}, "all": mine}
    for name, want in expected.items():
        got = names(filter=name)
        check(f"filtr {name}", got == want, (sorted(got), sorted(want)))
    check("klasy pochodne", names(type="oCMobInter", derived=True) == {"CHEST_A", "DOOR"} and names(type="oCMobInter") == set())
    check("wyrażenie regularne", names(name_regex="^(CHEST|DOOR)") == {"CHEST_A", "DOOR"})
    check("przedmiot w skrzyni", names(contains_item="ITMI_GOLD") == {"CHEST_A"} and names(contains_item="ITMI_GO:5") == set())
    check("warunek na polu", names(where=[{"field": "range", "op": ">", "value": 400}]) == {"L1"} and names(where=[{"field": "range", "op": ">", "value": 600}]) == set())
    check("tylko z dziećmi", names(has_children=True) == {"GATE"})
    check("kula", names(sphere={"center": [0, 0, 0], "radius": 25}) == {"L1", "ITEM", "CHEST_A"})
    zb.refused("zły filtr odrzucony", "invalid_params", "find_objects", filter="wszystko")
    zb("set_property", id=ids["TLIST"], field="target", value="CEL_Ł")
    raw = [v[2:] for *_, k, _, v in za.read_fields(Path(zb("save_world", name="CP1250")["path"]).read_bytes()) if k == "triggerTarget"]
    check("tekst w polach klas zapisany w Windows-1250", b"CEL_\xa3" in raw, raw)
    check("wyszukiwanie po polskim tekście w polu", names(where=[{"field": "target", "op": "==", "value": "CEL_Ł"}]) == {"TLIST"} == names(where=[{"field": "target", "op": "contains", "value": "Ł"}]))
    zb("set_property", id=ids["GATE"], field="name", value="CEL_Ł")
    check("łańcuch triggerów trafia w obiekt z polską nazwą", [s["name"] for s in zb("trigger_test", position=[0, -5000, 0])["triggers"]] == [] and zb("check_spacer_rules")["by_rule"].get("BAD_TRIGGER") is None, zb("check_spacer_rules")["by_rule"])
    zb("replace_in_property", targets={"ids": [ids["GATE"]]}, field="name", find="Ł", replacement="Ść")
    check("zamiana polskich liter", zb("get_object", id=ids["GATE"])["name"] == "CEL_Ść")
    zb.refused("znak spoza Windows-1250", "invalid_params", "set_property", id=ids["TLIST"], field="target", value="漢")
    for _ in range(3):
        zb("undo")
    zb.refused("złe wyrażenie odrzucone", "invalid_params", "find_objects", name_regex="([")
    moved = zb("bulk_move", targets={"query": {"filter": "mobs"}}, offset=[0, 1000, 0])
    check("operacja masowa przyjmuje te same filtry", moved["count"] == 3 and near(zb("get_object", id=ids["DOOR"])["position"], [30, 1000, 0]), moved)
    zb("undo")
    check("jedno cofnięcie", near(zb("get_object", id=ids["DOOR"])["position"], [30, 0, 0]))
    return ids


def movers(zb, ids):
    gate = ids["GATE"]
    zb("mover_edit_key", id=gate, op="clear")
    a = zb("mover_edit_key", id=gate, op="insert_after")
    check("pierwszy klucz to bieżące położenie", a["count"] == 1 and near(a["keyframes"][0]["position"], [60, 0, 0]) and near(a["keyframes"][0]["rotation"], [0, 0, 0, 1]), a)
    zb("mover_edit_key", id=gate, op="insert_after", index=0, position=[60, 200, 0])
    b = zb("mover_edit_key", id=gate, op="insert_before", index=1, position=[60, 100, 0])
    check("wstawienie przed kluczem", [k["position"][1] for k in b["keyframes"]] == [0, 100, 200] and b["index"] == 1, b)
    c = zb("mover_edit_key", id=gate, op="overwrite", index=2, position=[60, 300, 0])
    check("nadpisanie klucza", [k["position"][1] for k in c["keyframes"]] == [0, 100, 300], c)
    zb("undo")
    check("cofnięcie klucza", [k["position"][1] for k in zb("get_object", id=gate)["properties"]["keyframes"]] == [0, 100, 200])
    zb("redo")
    zb.refused("klucz spoza zakresu", "invalid_params", "mover_edit_key", id=gate, op="overwrite", index=9)
    before = zb("get_object", id=gate)["properties"]["keyframes"]
    zb("move_object", id=gate, position=[60, 700, 0], keep_keyframes=True)
    zb("rotate_object", id=gate, axis=[0, 1, 0], degrees=30, keep_keyframes=True)
    moved = zb("get_object", id=gate)
    check("keep_keyframes: mover się rusza, a klucze stoją", near(moved["position"], [60, 700, 0]) and moved["properties"]["keyframes"] == before)
    last = zb("mover_edit_key", id=gate, op="insert_after", index=2)
    check("kolejny klucz z nowego położenia", near(last["keyframes"][3]["position"], [60, 700, 0]) and last["count"] == 4 and last["keyframes"][:3] == before, last)
    for _ in range(3):
        zb("undo")
    check("każda zmiana to jeden krok", near(zb("get_object", id=gate)["position"], [60, 0, 0]) and zb("get_object", id=gate)["properties"]["keyframes"] == before)
    zb("move_object", id=gate, position=[60, 10, 0])
    check("bez keep_keyframes klucze idą za moverem", near(zb("get_object", id=gate)["properties"]["keyframes"][0]["position"], [60, 10, 0]))
    zb("undo")
    zb.refused("keep_keyframes tylko dla moverów", "not_a_mover", "move_object", id=ids["L1"], position=[0, 0, 0], keep_keyframes=True)
    zb.refused("to nie mover", "not_a_mover", "mover_edit_key", id=ids["L1"], op="insert_after")
    for axis in ([0, 1, 0], [1, 0, 0], [0.6, 0, 0.8]):  # kwaternion obraca wektory tak samo jak macierz
        x, y, z = axis
        s, k = math.sin(math.radians(35)), math.cos(math.radians(35))
        t = 1 - k
        m = [t * x * x + k, t * x * y - s * z, t * x * z + s * y, t * x * y + s * z, t * y * y + k, t * y * z - s * x, t * x * z - s * y, t * y * z + s * x, t * z * z + k]
        qx, qy, qz, qw = spatial.quaternion(m)
        qx, qy, qz = -qx, -qy, -qz  # klatki movera trzymają obrót odwrotny; potwierdza to scenario_editing_tools.py na oryginalnych moverach
        back = [1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw), 2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw),
                2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]
        check(f"kwaternion osi {axis}", near(m, back, 1e-6), (m, back))


def cameras(zb):
    cam = zb("add_object", type="zCCSCamera", name="SHOT", position=[0, 500, 0])["id"]
    for t, p in ((0, [0, 500, 0]), (1, [100, 500, 0]), (4, [100, 500, 300])):
        zb("camera_add_frame", id=cam, frame={"position": p, "time": t, "motion_type": 1})
    zb("camera_add_frame", id=cam, frame={"position": [0, 0, 0], "time": 0, "motion_type": 1}, target=True)
    path = zb("camera_path", id=cam, samples=5, check_collisions=False)
    check("tor przechodzi przez klatki", near(path["samples"][0]["position"], [0, 500, 0]) and near(path["samples"][1]["position"], [100, 500, 0]) and near(path["samples"][-1]["position"], [100, 500, 300]), path["samples"])
    check("długość toru nie krótsza niż łamana", 400 <= path["length"] <= 520, path["length"])
    even = zb("camera_retime", id=cam, total_time=10, mode="even")
    check("równe odstępy", near(even["position_times"], [0, 5, 10]) and even["total_time"] == 10, even)
    zb("undo")
    props = zb("get_object", id=cam)["properties"]
    check("zmiana czasu to jeden krok cofania", near([f["time"] for f in props["position_frames"]], [0, 1, 4]) and props["total_duration"] != 10, props["total_duration"])
    steady = zb("camera_retime", id=cam, total_time=8, mode="distance")["position_times"]
    check("stała prędkość: dłuższy odcinek trwa dłużej", steady[0] == 0 and abs(steady[2] - 8) < 1e-3 and 1.5 < steady[1] < 2.6, steady)
    edited = zb("camera_set_frame", id=cam, index=1, changes={"position": [50, 600, 0], "tension": 0.5})["frame"]
    check("zmiana klatki", near(edited["position"], [50, 600, 0]) and edited["tension"] == 0.5 and near(edited["original_pose"][12:15], [50, 600, 0]), edited)
    zb.refused("czas klatki nie może się cofać", "invalid_params", "camera_set_frame", id=cam, index=1, changes={"time": 100})
    zb.refused("nieznane pole klatki", "invalid_params", "camera_set_frame", id=cam, index=1, changes={"zoom": 2})
    return cam


def triggers(zb):
    door = zb("add_object", type="zCMover", name="T_GATE", position=[0, 0, 5000])["id"]
    lst = zb("add_object", type="zCTriggerList", name="T_LIST", position=[0, 0, 5100], properties={"targets": [{"name": "T_GATE", "delay": 2.0}, {"name": "T_START", "delay": 1.0}, {"name": "T_GONE", "delay": 0.5}]})["id"]
    start = zb("add_object", type="zCTrigger", name="T_START", position=[1000, 0, 5000], properties={"target": "T_LIST", "fire_delay_sec": 0.5})["id"]
    box = zb("trigger_volume", id=start, center=[1000, 100, 5000], size=[200, 200, 200])["bbox"]
    check("bryła triggera", near(box["min"], [900, 0, 4900]) and near(box["max"], [1100, 200, 5100]), box)

    def hit(position, **k):
        return {t["name"]: t for t in zb("trigger_test", position=position, **k)["triggers"]}
    check("postać w bryle wyzwala", hit([1000, 0, 5000])["T_START"]["reacts"])
    check("postać obok nie", "T_START" not in hit([1300, 0, 5000]))
    zb("set_property", id=start, field="respond_to_npc", value=False)
    npc = hit([1000, 0, 5000], actor="npc")["T_START"]
    check("NPC nie wyzwala i wiadomo dlaczego", not npc["reacts"] and any("respond_to_npc" in r for r in npc["reasons"]), npc)
    chain = zb("trigger_chain", id=start)
    check("kolejność i opóźnienia", [(s["name"], s["time"]) for s in chain["steps"]][:4] == [("T_START", 0), ("T_LIST", 0.5), ("T_START", 1.5), ("T_GATE", 2.5)], chain["steps"])
    check("brakujący cel i pętla", [m["target"] for m in chain["missing_targets"]] == ["T_GONE"] and [x["name"] for x in chain["loops"]] == ["T_START"], chain)
    around = zb("trigger_volume", id=start, around=[door], margin=50)["bbox"]
    own = zb("get_object", id=door)["bbox"]
    check("bryła wokół obiektu", near(around["min"], [v - 50 for v in own["min"]]) and near(around["max"], [v + 50 for v in own["max"]]), (around, own))
    zb.refused("size i around naraz", "invalid_params", "trigger_volume", id=start, size=[1, 1, 1], around=[door])


def merging(zb, tmp, mesh):
    other = tmp / "OTHER.ZEN"
    other.write_bytes(za.write_binsafe(za.world([(za.vob("M_ROOT", (5, 0, 0)), [za.vob("M_CHILD", (6, 0, 0))]), za.spot("FP_M", (7, 0, 0))], mesh)))
    before = zb("world_summary")["vob_count"]
    merged = zb("merge_world", path=str(other), offset=[1000, 0, 0])
    found = zb("find_objects", name_contains="M_")["objects"]
    child = next(o for o in found if o["name"] == "M_CHILD")
    root = next(o for o in found if o["name"] == "M_ROOT")
    check("scalenie: obiekty z hierarchią i przesunięciem", zb("world_summary")["vob_count"] == before + 3 and child["parent_id"] == root["id"] and near(child["position"], [1006, 0, 0]), merged)
    zb("undo")
    check("scalenie cofa jeden krok", zb("world_summary")["vob_count"] == before)
    zb("redo")
    zb("add_waypoint", name="WP_SAME", position=[0, 0, 0])
    zb("add_waypoint", name="WP_TWO", position=[100, 0, 0])
    zb("connect_waypoints", a="WP_SAME", b="WP_TWO")
    saved = zb("save_world", name="MERGE_SOURCE")["path"]
    points = zb("world_summary")["waypoints"]
    zb.refused("powtórzone nazwy waypointów", "name_conflict", "merge_world", path=saved, objects=False)
    net = zb("merge_world", path=saved, objects=False, waypoint_prefix="B_", offset=[0, 50, 0])
    check("WayNet z przedrostkiem", net["waypoints"] == points and near(zb("get_waypoint", name="B_WP_TWO")["position"], [100, 50, 0]) and "B_WP_SAME" in json.dumps(zb("get_waypoint", name="B_WP_TWO")), net)
    names = [v[2:].decode() for *_, k, _, v in za.read_fields(Path(zb("save_world", name="MERGED")["path"]).read_bytes()) if k == "vobName"]
    check("niezależny czytnik widzi scalone obiekty w pliku", {"M_ROOT", "M_CHILD", "FP_M"} <= set(names), names)
    zb("geometry_open", empty=True)
    added = zb("geometry_import_world", path=str(other), offset=[0, 0, 500], yaw=90)
    faces = zb("geometry_faces")["faces"]
    check("siatka drugiego świata w warsztacie", added["added"] == len(faces) >= 1 and faces[0]["material"] == "FLOOR", (added, faces[:1]))
    zs = [p[2] for f in faces for p in f["vertices"]]
    check("siatka obrócona i przesunięta", near([min(zs), max(zs)], [490, 500], 0.01), (min(zs), max(zs)))
    zb.refused("pusty obszar", "empty_mesh", "geometry_import_world", path=str(other), box_min=[9000, 0, 0], box_max=[9001, 1, 1])
    zb("geometry_discard")


def packaging(zb, tmp, exe):
    world = zb("save_world", name="MODWORLD")["path"]
    extra = tmp / "MY-C.TEX"
    extra.write_bytes(b"ZTEX fake")
    mod = zb("mod_build", name="TestMod", world=world, files=[str(extra)], title="Test ąę", authors="Autor")
    ini = Path(mod["ini"]).read_bytes().decode("cp1250")
    check("ini moda", "VDF=TestMod.mod" in ini and "World=MODWORLD\\MODWORLD.ZEN" in ini and "Title=Test ąę" in ini, ini)
    raw = Path(mod["archive"]).read_bytes()
    check("archiwum VDF ma świat bajt w bajt", raw[256:268] == b"PSVDSC_V2.00" and Path(world).read_bytes() in raw and b"ZTEX fake" in raw and b"MODWORLD.ZEN" in raw)
    zb.refused("drugi raz ta sama nazwa", "output_exists", "mod_build", name="TestMod", world=world)
    source = tmp / "x.psd"
    source.write_bytes(b"x")
    zb.refused("źródłowa grafika odrzucona", "unsupported_mod_file", "mod_build", name="Other", world=world, files=[str(source)])
    listing = tmp / "vobcatalog_spacernet.txt"
    listing.write_bytes("\ufeffBeczki;Łóżka;Pusta;\r\nBeczki;BARREL.3DS;True;False;True\r\nŁóżka;BED.ASC;False;True;False\r\nzły wiersz\r\nBeczki;;True;True;True\r\n".encode("utf-8"))
    catalog = zb("vob_catalog", path=str(listing))
    check("katalog Spacera", catalog["groups"] == ["Beczki", "Łóżka", "Pusta"] and [e["visual"] for e in catalog["entries"]] == ["BARREL.3DS", "BED.ASC"] and catalog["skipped_lines"] == [4, 5], catalog)
    placed = zb("add_object", position=[0, 0, 0], **zb("vob_catalog", path=str(listing), group="Beczki")["entries"][0]["add_object"])["id"]
    made = zb("get_object", id=placed)
    check("obiekt z katalogu ma jego ustawienia", (made["visual"], made["cd_dynamic"], made["cd_static"], made["vob_static"]) == ("BARREL.3DS", True, False, True), made)
    back = zb("vob_catalog", path=zb("vob_catalog_export", output="cat/moje.txt", group="Nowa", ids=[placed, placed])["path"])
    check("zapisany katalog czyta się tak samo", back["groups"] == ["Nowa"] and [{k: v for k, v in e.items() if k != "add_object"} for e in back["entries"]] == [{**{k: v for k, v in catalog["entries"][0].items() if k != "add_object"}, "group": "Nowa"}], back)
    zb.refused("nieznana grupa", "unknown_group", "vob_catalog", path=str(listing), group="Nie ma")
    zb.refused("średnik w nazwie grupy", "invalid_params", "vob_catalog_export", output="cat/x.txt", group="a;b", ids=[placed])
    zb("undo")
    game = tmp / "game"
    (game / "System").mkdir(parents=True)
    (game / "Data/ModVDF").mkdir(parents=True)
    (game / "System/TestMod.ini").write_bytes(Path(mod["ini"]).read_bytes())
    (game / "System/Gothic.ini").write_text("[GAME]\nx=1\n")
    (game / "Data/ModVDF/Lost.mod").write_bytes(b"x")
    listed = zb("mod_list", game_dir=str(game))
    check("lista modów", [m["title"] for m in listed["mods"]] == ["Test ąę"] and listed["mods"][0]["archives"][0]["present"] is False and listed["archives_without_ini"] == ["lost.mod"], listed)


def asset_manifest(zb, tmp):
    before = zb("status")["world"]["revision"]
    zb("add_object", type="zCVob", name="A1", position=[0, 0, 0], visual="ZBCHAIR.3DS")
    zb("add_object", type="zCVob", name="A2", position=[5, 0, 0], visual="zbchair.3ds")
    zb("add_object", type="zCVob", name="A3", position=[9, 0, 0], visual="ZBGONE.3DS")
    zb("add_object", type="zCVob", name="A4", position=[9, 0, 9], visual="ZBSMOKE.PFX")
    zb("add_object", type="zCVobSound", name="A5", position=[9, 9, 9], properties={"sound_name": "ZBWIND"})
    zb("set_material", index=0, field="texture", value="ZBWALL.TGA")
    folder = tmp / "assets"
    folder.mkdir()
    (folder / "ZBCHAIR.MRM").write_bytes(b"model")
    zb("asset_mount", path=str(folder))
    result = zb("world_asset_manifest")
    rows = {(e["kind"], e["name"]): e for e in result["assets"]}
    mine = {k: (e["users"], e["found"]) for k, e in rows.items() if k[1].startswith("ZB")}
    check("lista zasobów: użycia, obecne i brakujące", mine == {("model", "ZBCHAIR.3DS"): (2, True), ("model", "ZBGONE.3DS"): (1, False), ("effect", "ZBSMOKE.PFX"): (1, None), ("sound", "ZBWIND"): (1, None), ("texture", "ZBWALL.TGA"): (1, False)}, mine)
    textures = {str(m["texture"]).upper() for m in zb("list_materials")["items"] if m["texture"]}
    check("lista zasobów: tekstury materiałów", textures and textures <= {n for k, n in rows if k == "texture"}, (sorted(rows), sorted(textures)))
    while zb("status")["world"]["revision"] != before and zb("undo"):
        pass
    left = [e["name"] for e in zb("world_asset_manifest")["assets"] if e["name"].startswith("ZB")]
    check("po cofnięciu lista nie ma cofniętych zasobów", left == [], left)


def differences(zb):
    """Raport różnic przy powtórzonych nazwach nazywa to, co naprawdę zrobiono."""
    still = zb("add_object", type="zCMover", name="NOKEYS", position=[0, 0, 0])["id"]
    path = zb("save_world", name="NOKEYS")["path"]
    check("mover bez kluczy po otwarciu ma wartości początkowe silnika", [round(zb.core.offline.call("get_object", session=s, id=o["id"])["properties"]["speed"], 3) for s in [zb.core.offline.call("open_world", path=path)["session"]]
                                                                          for o in zb.core.offline.call("find_vobs", session=s, name_contains="NOKEYS")["objects"]] == [round(zb("get_object", id=still)["properties"]["speed"], 3)] == [0.3])
    zb("undo")
    twins = [zb("add_object", type="zCVob", name="TWIN", position=[x, 0, 0])["id"] for x in (0, 100, 200)]
    base = zb("save_world", name="TWINS")["path"]
    ops = lambda: [(o["op"], o["key"], o.get("field"), o.get("old") if o["op"] != "remove" else o["old"]["position"], o.get("new")) for o in zb("compare_with", path=base)["ops"]]  # noqa: E731
    check("raport różnic: bez zmian pusty", ops() == [], ops())
    zb("delete_object", id=twins[0])
    check("raport różnic: usunięty pierwszy z trzech", ops() == [("remove", "zCVob|TWIN", None, [0, 0, 0], None)], ops())
    zb("move_object", id=twins[1], position=[100, 50, 0])
    check("raport różnic: usunięty pierwszy i przesunięty drugi", {o[:3] for o in ops()} == {("remove", "zCVob|TWIN", None), ("set", "zCVob|TWIN#1", "position"), ("set", "zCVob|TWIN#1", "bbox")} or {o[:3] for o in ops()} == {("remove", "zCVob|TWIN", None), ("set", "zCVob|TWIN#1", "position")}, ops())
    zb("undo")
    zb("undo")
    zb("add_object", type="zCVob", name="TWIN", position=[50, 0, 0])
    check("raport różnic: dodany czwarty", [o[:2] for o in ops()] == [("add", "zCVob|TWIN#3")], ops())
    for _ in range(4):
        zb("undo")


def described(zb):
    from zenbridge import api, catalog
    summary = zb("describe")
    listed = {c["command"] for g in summary["groups"] for c in zb("describe", group=g["group"])["commands"]}
    own = {n for g in api.ZENBRIDGE.values() for n in g} | set(catalog.ENGINE)
    offline = {c["name"] if isinstance(c, dict) else c for c in zb.core.offline.catalog()}
    check("opis zawiera wszystkie polecenia programu, silnika i backendu poza nimi nic", own <= listed and listed - own <= offline and len(listed) == summary["command_count"], (len(listed), summary["command_count"], sorted(listed - own - offline)[:5]))
    zb.refused("opis nieistniejącego polecenia", "unknown_command", "describe", command="nie_ma")


def materials(zb, fixture):
    zb("open_world", path=str(fixture), discard=True)
    wanted = {"texture_scale": [128.0, 64.0], "default_mapping": [2.5, 2.5], "texture_anim_map_mode": 1, "texture_anim_map_dir": [0.5, -0.25], "detail_object_scale": 1.5, "environment_mapping": True,
              "environment_mapping_strength": 0.75, "wave_mode": 2, "wave_speed": 3, "wave_max_amplitude": 12.0, "wave_grid_size": 40.0, "alpha_func": 3}
    for field, value in wanted.items():
        zb("set_material", index=0, field=field, value=value)
    path = zb("save_world", name="MATERIAL")["path"]
    zb("open_world", path=path)
    got = zb("list_materials")["items"][0]
    check("wszystkie pola materiału po zapisie i otwarciu", all(got[k] == v for k, v in wanted.items()), {k: (got.get(k), v) for k, v in wanted.items() if got.get(k) != v})
    for field, value in (("alpha_func", 7), ("wave_mode", 1.5), ("texture_scale", [1]), ("environment_mapping_strength", 2)):
        zb.refused(f"zła wartość {field}", "invalid_params", "set_material", index=0, field=field, value=value)
    # reguły materiałów z raportu błędów Spacera
    def rules():
        return zb("check_spacer_rules")["by_rule"]
    check("zdrowy materiał bez zgłoszeń", not {r for r in rules() if r.startswith("MESH_MAT")}, rules())
    zb("set_material", index=0, field="name", value="WALL.0")
    zb("set_material", index=0, field="texture", value="WALL.TGA.TGA")
    check("zła nazwa materiału i tekstury", rules().get("MESH_MAT_NAME") == 1 and rules().get("MESH_MAT_TEXTURE_BAD_NAME") == 1, rules())
    check("bez zasobów brak tekstury jest wymieniony jako niesprawdzony", any("MESH_MAT_TEXTURE_NOT_FOUND" in n for n in zb("check_spacer_rules")["not_covered"]))
    zb("undo")
    zb("undo")
    loose = zb.core.config.root / "loose"
    loose.mkdir()
    (loose / "OTHER-C.TEX").write_bytes(b"ZTEX")
    zb("asset_mount", path=str(loose))
    zb("set_material", index=0, field="texture", value="GONE.TGA")
    check("brakująca tekstura", rules().get("MESH_MAT_TEXTURE_NOT_FOUND") == 1, rules())
    zb("set_material", index=0, field="texture", value="OTHER.TGA")
    check("istniejąca tekstura", "MESH_MAT_TEXTURE_NOT_FOUND" not in rules(), rules())
    zb("undo")
    zb("undo")
    bad = zb("uv_analysis", spacer={})
    check("raport UV Spacera wykrywa ścianę bez mapowania", bad["bad_polygons"] == 1 and bad["polygons"][0]["reason"] == "area_too_small", bad)
    # czworokąt 10x10 z UV 1x1 (pole trójkąta 0,5) jest poprawny; rozciągnięty 40 razy w U już nie
    zb("set_polygon_uv", polygon=0, uv=[[0, 0], [1, 0], [1, 1], [0, 1]])
    check("poprawne UV", zb("uv_analysis", spacer={})["bad_polygons"] == 0)
    zb("set_polygon_uv", polygon=0, uv=[[0, 0], [4, 0], [4, 0.1], [0, 0.1]])
    check("rozciągnięte UV", zb("uv_analysis", spacer={})["by_reason"] == {"stretched": 1}, zb("uv_analysis", spacer={}))


def workshop_uv(zb):
    zb("new_world", name="UVWORLD", discard=True)
    zb("geometry_open", empty=True)
    wall = zb("geometry_add_faces", faces=[{"material": "W", "vertices": [[0, 0, 0], [0, 200, 0], [100, 200, 0], [100, 0, 0]]}, {"material": "W", "vertices": [[100, 0, 0], [100, 200, 0], [100, 200, -100], [100, 0, -100]]}])["ids"]

    def uv(i):
        return next(f for f in zb("geometry_faces", ids=[wall[i]])["faces"])["uv"]
    zb("geometry_map_uv", mode="box", ids=wall, scale=100)
    zb("geometry_map_uv", mode="continue", ids=[wall[1]], source=wall[0])
    a, b = uv(0), uv(1)
    edge = {(round(u, 4), round(v, 4)) for u, v in a} & {(round(u, 4), round(v, 4)) for u, v in b}
    check("przedłużenie: wspólna krawędź ma te same UV, a ściana idzie dalej", len(edge) == 2 and max(u for u, _ in b) > max(u for u, _ in a) + 0.9, (a, b))
    zb("geometry_map_uv", mode="fit", ids=[wall[0]], repeat=[3, 2])
    us, vs = [t[0] for t in uv(0)], [t[1] for t in uv(0)]
    check("dopasowanie do powtórzeń", near([max(us) - min(us), max(vs) - min(vs)], [3, 2]), uv(0))
    before = uv(0)
    zb("geometry_map_uv", mode="rotate", ids=[wall[0]], degrees=90)
    us = [t[0] for t in uv(0)]
    check("obrót zamienia wymiary", near([max(us) - min(us)], [2]), uv(0))
    zb("geometry_undo")
    check("cofnięcie UV", uv(0) == before)
    out = zb("geometry_export_3ds", output="uv/wall.3ds")
    zb.refused("eksport 3DS nie nadpisuje", "output_exists", "geometry_export_3ds", output="uv/wall.3ds")
    zb.refused("eksport 3DS: złe rozszerzenie", "invalid_path", "geometry_export_3ds", output="uv/wall.obj")

    def shape(faces):
        return sorted((f["material"], tuple(round(v, 2) for v in p), tuple(round(v, 3) for v in t)) for f in faces for p, t in zip(f["vertices"], f["uv"]))
    source = zb("geometry_faces", limit=100)["faces"]
    zb("geometry_open", empty=True)
    zb("geometry_import_3ds", path=out["path"])
    check("3DS po ponownym imporcie: te same punkty, UV i materiały", set(shape(zb("geometry_faces", limit=100)["faces"])) == set(shape(source)) and out["triangles"] == 4, out)
    zb("geometry_discard")
    zb("geometry_open", empty=True)
    wall = zb("geometry_add_faces", faces=[{"material": "W", "vertices": [[0, 0, 0], [0, 200, 0], [100, 200, 0], [100, 0, 0]]}])["ids"]
    zb.refused("zły tryb", "invalid_params", "geometry_map_uv", mode="magic", ids=wall)
    zb.refused("skala zero", "invalid_params", "geometry_map_uv", mode="scale", ids=wall, factor=[0, 1])


def annotations():
    camera = spatial.Camera.from_view([0, 0, 0], [0, 0, 1], 90, 67.5, 320, 240)
    canvas = annotate.Canvas(320, 240, bytes(320 * 240 * 4), camera)
    check("bryła przed kamerą", canvas.box([-50, -50, 200], [50, 50, 300], annotate.RED, "vob:1") == 1)
    check("promień trafia w bryłę i podaje odległość", spatial.ray_box([0, 0, 0], [0, 0, 1], [-5, -5, 200], [5, 5, 300]) == 200)
    check("promień obok, za plecami i z wnętrza nie trafia", all(spatial.ray_box([0, 0, 0], [0, 0, 1], lo, hi) is None for lo, hi in (([10, 0, 200], [20, 5, 300]), ([-5, -5, -300], [5, 5, -200]), ([-5, -5, -5], [5, 5, 5]))))
    check("bryła za kamerą", canvas.box([-50, -50, -300], [50, 50, -200], annotate.RED) == 0)
    check("odcinek przez płaszczyznę kamery nie wywraca rzutu", canvas.line([0, -10, -100], [0, -10, 500], annotate.GREEN) is True)
    png, w, h = canvas.png()
    raw = zlib.decompress(png[png.index(b"IDAT") + 4:png.index(b"IEND") - 8])
    red = sum(raw[1 + y * (1 + w * 3) + x * 3:][:3] == bytes(reversed(annotate.RED)) for y in range(h) for x in range(w))
    check("na obrazie są narysowane krawędzie", (w, h) == struct.unpack(">II", png[16:24]) and red > 300, red)


def light_state(zb, source):
    """Światło regionalne jest robocze aż do pełnego przeliczenia: w sesji, po cofnięciu, w zapisie i po ponownym otwarciu."""
    zb("open_world", path=str(source), discard=True)
    region = {"min": [0, 0, 0], "max": [10, 10, 10]}
    first = zb("compile_lighting", region=region, feather=100)
    engine = zb.core.engine.last
    check("region dostaje pas na zewnątrz", engine["box"] == ((-100.0,) * 3, (110.0,) * 3) and engine["feather"] == 100 and first["region"]["min"] == [0, 0, 0], engine)
    check("wynik regionalny nie jest końcowy", first["lighting"]["final"] is False and len(first["lighting"]["regions"]) == 1, first)
    second = zb("compile_lighting", region={"center": [0, 0, 0], "radius": 5})
    check("kolejny region dochodzi do listy", len(second["lighting"]["regions"]) == 2 and zb.core.engine.last["feather"] == zb.core.FEATHER)
    zb.refused("zapis wydania odrzucony", "light_not_final", "save_world", name="LIGHT_FINAL", final=True)
    check("odmowa niczego nie zapisała", not (zb.core._saves_dir / "LIGHT_FINAL.ZEN").exists())
    draft = zb("save_world", name="LIGHT_DRAFT")
    check("zwykły zapis mówi, że światło jest robocze", draft["lighting"]["final"] is False, draft["lighting"])
    zb.refused("mod z roboczym światłem odrzucony", "light_not_final", "mod_build", name="DraftMod", world=draft["path"])
    zb("undo")
    zb("undo")
    check("cofnięcie przywraca stan końcowy", zb("save_world", name="LIGHT_BACK", final=True)["lighting"]["final"])
    zb("redo")
    zb.refused("ponowienie przywraca stan roboczy", "light_not_final", "save_world", name="LIGHT_REDO", final=True)
    check("otwarty zapis nadal jest roboczy", zb("open_world", path=draft["path"], discard=True)["lighting"]["final"] is False)
    zb("add_object", type="zCVob", name="X", position=[0, 0, 0])
    zb.refused("edycja obiektu nie zmienia stanu światła", "light_not_final", "save_world", name="LIGHT_EDIT", final=True)
    check("pełne przeliczenie kończy", zb("compile_lighting")["lighting"]["final"] and zb.core.engine.last["box"] is None)
    done = zb("save_world", name="LIGHT_DONE", final=True)
    check("zapis wydania po pełnym przeliczeniu", done["lighting"]["final"] and not Path(done["path"] + ".light.json").exists())
    revision = zb("status")["world"]["revision"]
    zb.core.engine.crashes = 1
    check("jedna awaria gry: przeliczenie kończy się w drugiej próbie", zb("compile_lighting")["revision"] == revision + 1)
    zb.core.engine.crashes = 2
    zb.refused("dwie awarie gry: czytelny błąd", "compile_failed", "compile_lighting")
    check("po dwóch awariach świat bez zmian", zb("status")["world"]["revision"] == revision + 1 and zb.core.engine.crashes == 0)
    zb.refused("feather bez regionu", "invalid_params", "compile_lighting", feather=10)


def concurrency(zb, source):
    """Równoczesne polecenia kilku klientów: każde jest całe, dostaje własną rewizję, a historia cofa je po kolei."""
    zb("open_world", path=str(source), discard=True)
    before = zb("world_summary")["vob_count"]
    revisions, errors, reads = [], [], []
    seq = zb("history_log")["last_seq"]

    seen, changed = threading.Semaphore(0), threading.Event()  # pierwszy odczyt przed zmianami, ostatni po którejś z nich: przeplot nie zależy od szczęścia

    def writer(n):
        ready.wait(60)
        for i in range(10):
            answer = zb.raw("add_object", type="zCVob", name=f"T{n}_{i}", position=[n, i, 0])
            (revisions if answer["ok"] else errors).append(answer["result"]["revision"] if answer["ok"] else answer)
            changed.set()
    ready = threading.Event()

    def reader():
        own = []
        for number in range(30):
            if number == 1:
                seen.release()
            if number == 29:
                changed.wait(60)
            answer = zb.raw("find_objects", name_contains="T", limit=1000)
            (own if answer["ok"] else errors).append(answer["result"]["total_matches"] if answer["ok"] else answer)
        reads.append(own)
    threads = [threading.Thread(target=writer, args=(n,)) for n in range(6)] + [threading.Thread(target=reader) for _ in range(2)]
    for t in threads:
        t.start()
    for _ in range(2):
        seen.acquire(timeout=60)
    ready.set()
    for t in threads:
        t.join(120)
    check("równoczesne zmiany: żadna nie zginęła i żadna się nie powtórzyła", not errors and len(set(revisions)) == 60 and zb("world_summary")["vob_count"] == before + 60, (errors[:2], len(set(revisions))))
    check("odczyty każdego klienta w trakcie zmian nie cofają się w czasie", len(reads) == 2 and all(len(r) == 30 and r == sorted(r) for r in reads), reads)
    check("odczyty naprawdę przeplatały się ze zmianami", any(r[0] < r[-1] for r in reads), reads)
    entries = zb("history_log", since=seq, limit=500)["entries"]
    check("dziennik przypisuje każdą zmianę poleceniu, które ją wykonało", [e["command"] for e in entries] == ["add_object"] * 60 and sorted(e["revision"] for e in entries) == sorted(revisions),
          (len(entries), [e for e in entries if e["command"] != "add_object"][:2], len({e["revision"] for e in entries})))
    path = zb("save_world", name="PARALLEL")["path"]
    names = [v[2:].decode() for *_, k, _, v in za.read_fields(Path(path).read_bytes()) if k == "vobName"]
    check("wszystkie są w pliku", sum(n[0] == "T" and "_" in n for n in names) == 60)
    for _ in range(60):
        zb("undo")
    check("cofnięcie wszystkich", zb("world_summary")["vob_count"] == before)
    # polecenia rozłączne w czasie: zapis w chwili edycji daje stan sprzed albo po, nigdy pośredni
    results = []
    saver = threading.Thread(target=lambda: results.append(zb.raw("save_world", name="WHILE_EDITING")))
    saver.start()
    zb("bulk_move", targets={"query": {"filter": "all"}}, offset=[0, 1000, 0])
    saver.join(120)
    heights = [struct.unpack("<3f", v[2:][24:36])[1] for *_, k, _, v in za.read_fields(Path(results[0]["result"]["path"]).read_bytes()) if k == "dataRaw"]
    check("zapis w trakcie edycji masowej jest spójny", results[0]["ok"] and (all(h > 500 for h in heights) or all(h < 500 for h in heights)), heights)


def checkpoints(zb, source):
    """Zapis etapami: każdy plik zostaje takim, jakim był, a historia prowadzi przez zapisy w obie strony."""
    def vobs(path):
        return [(k, v) for *_, k, _, v in za.read_fields(Path(path).read_bytes()) if k in ("vobName", "dataRaw")]
    zb("open_world", path=str(source), discard=True)
    item = zb("add_object", type="zCVob", name="STAGE", position=[1, 2, 3])["id"]
    first = zb("save_world", name="STAGE_1")["path"]
    content = Path(first).read_bytes()
    zb("move_object", id=item, position=[4, 5, 6])
    zb("add_object", type="zCVob", name="LATER", position=[0, 0, 0])
    second = zb("save_world", name="STAGE_2")["path"]
    check("etapy różnią się", vobs(first) != vobs(second) and zb("status")["world"]["unsaved_changes"] is False)
    zb("undo")
    zb("undo")
    check("cofnięcie za zapis wraca do etapu 1", vobs(zb("save_world", name="STAGE_1_AGAIN")["path"]) == vobs(first))
    zb("redo")
    zb("redo")
    check("ponowienie wraca do etapu 2", vobs(zb("save_world", name="STAGE_2_AGAIN")["path"]) == vobs(second))
    zb.refused("etap nie jest nadpisywany bez zgody", "output_exists", "save_world", name="STAGE_1")
    check("plik etapu 1 nietknięty", Path(first).read_bytes() == content)
    zb("open_world", path=first)
    check("powrót do etapu 1 z pliku", zb("find_objects", name_contains="LATER")["total_matches"] == 0 and near(zb("find_objects", name_contains="STAGE")["objects"][0]["position"], [1, 2, 3]))


def recovery(exe, tmp, source):
    work = tmp / "crash"
    work.mkdir()
    script = f"""
import sys, json
sys.path.insert(0, {str(Path(__file__).parent)!r})
import test_real_tools as t
from pathlib import Path
zb = t.Program({str(exe)!r}, Path({str(work)!r}))
zb("open_world", path={str(source)!r})
a = zb("add_object", type="zCVob", name="KEEP_1", position=[1, 2, 3])["id"]
zb("select", name="sel", targets={{"ids": [a]}})
zb("move_object", id=a, position=[7, 8, 9])
zb("add_object", type="zCVob", name="UNDONE", position=[0, 0, 0])
zb("undo")
zb("merge_world", path={str(source)!r}, objects=True, waynet=False)
zb("compile_lighting", region={{"center": [0, 0, 0], "radius": 5}})
print(json.dumps([o["name"] for o in zb("find_objects", limit=1000)["objects"]]), flush=True)
import os; os._exit(7)
"""
    dead = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, encoding="utf-8", timeout=300)
    check("program zabity w trakcie pracy", dead.returncode == 7, dead.stderr[-600:])
    zb = Program(exe, work)
    offer = zb("status")["recoverable"]
    check("status proponuje odzyskanie", offer and offer["changes"] >= 3 and offer["source"] == str(source), offer)
    zb("open_world", path=str(source))  # praca nad innym światem nie kasuje odłożonej sesji
    result = zb("recover_session", discard=True)
    names = [o["name"] for o in zb("find_objects", limit=1000)["objects"]]
    check("odtworzony ten sam świat", sorted(names) == sorted(json.loads(dead.stdout.strip().splitlines()[-1])), (names, dead.stdout[-300:]))
    kept = next(o for o in zb("find_objects", name_contains="KEEP_1")["objects"])
    check("odtworzona pozycja, zaznaczenie i niezapisany stan", near(kept["position"], [7, 8, 9]) and "sel" in json.dumps(zb("list_selections")) and result["unsaved_changes"], (kept, result))
    zb.refused("światło po odzyskaniu nadal jest robocze", "light_not_final", "save_world", name="RECOVERED", final=True)
    zb("undo")
    zb("undo")
    zb("undo")
    check("historia cofania działa po odzyskaniu", near(zb("get_object", id=kept["id"])["position"], [1, 2, 3]))
    check("nie ma już czego odzyskiwać", zb("status")["recoverable"] is None)
    zb.refused("drugie odzyskanie odrzucone", "nothing_to_recover", "recover_session")
    zb("move_object", id=kept["id"], position=[3, 3, 3])
    zb.refused("zamknięcie z niezapisanymi zmianami odrzucone", "unsaved_changes", "close_world")
    zb("close_world", discard=True)
    check("po zamknięciu nie ma otwartego świata", zb("status")["world"] is None, zb("status")["world"])
    zb.core.shutdown()
    again = Program(exe, work)
    check("świadome zamknięcie nie zostawia sesji do odzyskania", again("status")["recoverable"] is None)
    again.core.shutdown()


def main():
    exe, fixture, compiled = (Path(p).resolve() for p in sys.argv[1:4])
    tmp = Path(tempfile.mkdtemp(prefix="zb-tools-"))
    mesh = za.mesh_section(fixture.read_bytes())
    source = tmp / "SOURCE.ZEN"
    source.write_bytes(za.write_binsafe(za.world([(za.vob("LEVEL"), [za.vob("CHEST", (10, 0, 5))]), za.vob("FLAG", (-4, 1, 2))], mesh)))
    original = source.read_bytes()
    zb = Program(exe, tmp)
    zb("open_world", path=str(source))
    ids = queries(zb)
    movers(zb, ids)
    cameras(zb)
    triggers(zb)
    merging(zb, tmp, mesh)
    packaging(zb, tmp, exe)
    zb.refused("lista zasobów bez zamontowanych archiwów", "assets_not_mounted", "world_asset_manifest")
    described(zb)
    differences(zb)
    materials(zb, fixture)
    asset_manifest(zb, tmp)
    workshop_uv(zb)
    annotations()
    light_state(zb, compiled)
    concurrency(zb, source)
    checkpoints(zb, source)
    zb.core.shutdown()
    recovery(exe, tmp, compiled)
    check("plik źródłowy nietknięty", source.read_bytes() == original)
    td.failures.extend(failures)
    td.save_results("app-real-tools")
    print(f"{'FAILED' if failures else 'PASSED'}: {count - len(failures)}/{count}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
