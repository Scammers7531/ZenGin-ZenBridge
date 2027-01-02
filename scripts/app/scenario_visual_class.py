#!/usr/bin/env python3
"""Czy świat z nowymi obiektami wczytuje się w prawdziwym Gothic II bez błędów silnika? (zgłoszenie z GO3, 1.0.0-rc.3)

Każde wczytanie to engine_load_check: gra z włączonym dziennikiem. Punkt odniesienia: oryginalne światy nie zgłaszają żadnego błędu.
  paths     nowy obiekt 3DS, kopia, zmiana wizualizacji, kopia z innego świata, zmiana klasy obiektu; zapis i ponowne otwarcie
  classes   każda klasa z list_classes, z modelem 3DS i bez, oraz każde rozszerzenie wizualizacji, które zna silnik
  models    40 różnych modeli 3DS ze zwykłych VObów oryginalnego OLDWORLD: nowy obiekt ma tę samą klasę co oryginał
  legacy    świat, jaki zapisywały 1.0.0-rc.1 i rc.2 (zCMesh przy zwykłych obiektach): błąd musi zostać wykryty, a po repair_world zniknąć
  original  niezmieniony OLDWORLD i jego zapis z ZenBridge

  python scripts/app/scenario_visual_class.py [--only paths,classes,models,legacy,original]
Wynik: build/app-visual-class/<znacznik>/result.json. Wymaga Windows i kopii testowej Gothic II (jak scenario_agent.py).
"""
import argparse
import json
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_agent import ApiError, Client, Run, sha256  # noqa: E402
from scenario_modder import CLASS_EXTRA, INI, WORLD  # noqa: E402

TABLE, BARREL = "NW_CITY_TABLE_PEASANT_01.3DS", "NW_HARBOUR_BARREL_01.3DS"
MESH, PROTO = 1, 2  # visual_type: zCMesh, zCProgMeshProto
# rozszerzenie -> (model z oryginalnych światów, visual_type zmierzony w 10 światach G2 i Nocy Kruka)
EXTENSIONS = {"3DS": (TABLE, 2), "ASC": ("CHAIR_NW_NORMAL_01.ASC", 5), "MDS": ("CHESTBIG_NW_NORMAL_OPEN.MDS", 5), "MMS": ("WATERPLANT_1.MMS", 6), "PFX": ("FIRE.PFX", 3), "TGA": ("OWDISPIDERWEBHANG.TGA", 0)}
STAMP = time.strftime("%H%M%S")


def room(zb, name):
    """Mały skompilowany świat ze startem gracza."""
    zb.call("new_world", name=f"{name}_{STAMP}", discard=True)
    zb.call("add_object", type="zCVobStartpoint", name="START", position=[300, 120, 300])
    zb.call("geometry_open", empty=True)
    zb.call("geometry_add_faces", faces=[{"material": "FLOOR", "facing": [0, 1, 0], "vertices": [[0, 0, 0], [9000, 0, 0], [9000, 0, 4000], [0, 0, 4000]]}])
    for x in (0, 9000):
        zb.call("geometry_add_box", min=[x - 40, 0, 0], max=[x + 40, 300, 4000], material="FLOOR")
    zb.call("compile_geometry", lighting="none", timeout=1200)


def visuals(zb):
    """{nazwa#id: (klasa VOba, visual_type)} obiektów z modelem 3DS. Kopie mają tę samą nazwę, więc sama nazwa ukryłaby jedną z nich."""
    found = zb.call("find_objects", limit=500)["objects"]
    return {f"{o['name']}#{o['id']}": (o["type"].split(":")[0], zb.call("get_object", id=o["id"])["visual_type"]) for o in found if (o.get("visual") or "").upper().endswith(".3DS")}


def older(path, out):
    """Kopia BIN_SAFE z zCMesh w miejsce zCProgMeshProto, bajt w bajt taka, jaką zapisywał 1.0.0-rc.2. Zwraca liczbę zmian."""
    data = path.read_bytes()
    head = data.index(b"END\n") + 4
    pattern = re.compile(rb"\x01(..)\[visual zCProgMeshProto (\d+) (\d+)\]", re.S)

    def swap(m):
        text = b"[visual zCMesh %s %s]" % (m.group(2), m.group(3))
        return b"\x01" + struct.pack("<H", len(text)) + text
    version, objects, table = struct.unpack_from("<III", data, head)
    body, count = pattern.subn(swap, data[head + 12:table])
    out.write_bytes(data[:head] + struct.pack("<III", version, objects, head + 12 + len(body)) + body + data[table:])
    return count


def verdict(result):
    return json.dumps({k: result.get(k) for k in ("ok", "status", "loaded", "reason", "unverified", "engine_errors", "dialogs", "log_channel", "seconds")}, ensure_ascii=False)[:1500]


def part_paths(run, zb):
    run.step("nowe obiekty 3DS każdą drogą")
    room(zb, "vc_source")
    zb.call("add_object", type="zCVob", name="SOURCE", position=[900, 60, 900], visual=BARREL)
    source = zb.call("save_world", name=f"vc_source_{STAMP}")["path"]
    zb.call("open_world", path=source, discard=True)
    wanted = next(o["id"] for o in zb.call("find_objects", limit=50)["objects"] if o["name"] == "SOURCE")
    room(zb, "vc_paths")
    made = zb.call("add_object", type="zCVob", name="NEW", position=[600, 60, 1300], visual=TABLE)["id"]
    zb.call("duplicate_object", id=made, offset=[300, 0, 0])
    changed = zb.call("add_object", type="zCVob", name="CHANGED", position=[1200, 60, 1300], visual="FIRE.PFX")["id"]
    zb.call("set_property", id=changed, field="visual", value=TABLE)
    zb.call("copy_from_world", path=source, ids=[wanted], offset=[600, 0, 400])
    converted = zb.call("add_object", type="zCVobLevelCompo", name="CONVERTED", position=[1500, 60, 1300], visual=TABLE)["id"]
    zb.call("convert_object", id=converted, type="zCVob")
    found = visuals(zb)
    run.check("every_path_gives_the_engine_class", sorted(k.split("#")[0] for k in found) == ["CHANGED", "CONVERTED", "NEW", "NEW", "SOURCE"] and {v for _, v in found.values()} == {PROTO}, json.dumps(found))
    path = zb.call("save_world", name=f"vc_paths_{STAMP}")["path"]
    opened = zb.call("open_world", path=path, discard=True)
    run.check("classes_survive_saving_and_reopening", {v for _, v in visuals(zb).values()} == {PROTO} and "visual_class_mismatches" not in opened, json.dumps(visuals(zb)))
    result = zb.call("engine_load_check")
    run.check("new_objects_load_without_engine_errors", result["ok"], verdict(result))


def part_classes(run, zb):
    run.step("każda klasa i każde rozszerzenie")
    room(zb, "vc_classes")
    names = [c["name"] for c in zb.call("list_classes")["classes"]]
    made, refused = [], {}
    for index, cls in enumerate(names):
        extra = CLASS_EXTRA.get(cls, {})
        for row, visual in enumerate((None, TABLE)):
            if visual and extra.get("visual"):
                continue  # ta klasa ma już swój model
            params = {**extra, **({"visual": visual} if visual else {})}
            try:
                zb.call("add_object", type=cls, name=f"VC_{index:02d}_{row}", position=[300 + 200 * (index % 40), 100, 600 + 300 * (index // 40) + 150 * row], **params)
                made.append((cls, bool(visual)))
            except ApiError as e:
                refused[cls] = e.code
    for column, (extension, (visual, _)) in enumerate(EXTENSIONS.items()):
        zb.call("add_object", type="zCVob", name=f"EXT_{extension}", position=[500 + 300 * column, 80, 2500], visual=visual)
    run.check("only_the_npc_needs_more_data", set(refused) == {"oCNpc"}, json.dumps(refused))
    found = visuals(zb)
    run.check("mesh_class_belongs_only_to_level_compo", all((v == MESH) == (cls == "zCVobLevelCompo") for cls, v in found.values()) and MESH in {v for _, v in found.values()}, json.dumps(found)[:600])
    types = {o["name"]: zb.call("get_object", id=o["id"])["visual_type"] for o in zb.call("find_objects", limit=500)["objects"] if o["name"].startswith("EXT_")}
    run.check("every_extension_has_the_measured_class", types == {f"EXT_{e}": t for e, (_, t) in EXTENSIONS.items()}, json.dumps(types))
    zb.call("save_world", name=f"vc_classes_{STAMP}")
    result = zb.call("engine_load_check")
    run.measurements["classes"] = {"created": len(made), "classes": len({c for c, _ in made})}
    run.check("every_class_and_extension_loads_without_engine_errors", result["ok"], f"{len(made)} obiektów; {verdict(result)}")


def part_models(run, zb):
    run.step("modele 3DS z oryginalnego świata")
    zb.call("open_world", path=str(WORLD), discard=True)
    ids, offset = {}, 0
    while True:
        page = zb.call("find_objects", type="zCVob", visual_contains=".3DS", limit=1000, offset=offset)
        for o in page["objects"]:
            if o["type"].split(":")[0] == "zCVob" and o["visual"].upper().endswith(".3DS"):
                ids.setdefault(o["visual"].upper(), o["id"])
        offset += len(page["objects"])
        if not page.get("has_more") or not page["objects"]:
            break
    names = sorted(ids)
    chosen = names[::max(1, len(names) // 40)][:40]  # równomiernie po całej liście, zawsze te same
    original = {n: zb.call("get_object", id=ids[n])["visual_type"] for n in chosen}
    room(zb, "vc_models")
    for i, name in enumerate(chosen):
        zb.call("add_object", type="zCVob", name=f"M_{i:02d}", position=[400 + 800 * (i % 10), 100, 500 + 900 * (i // 10)], visual=name)
    path = zb.call("save_world", name=f"vc_models_{STAMP}")["path"]
    zb.call("open_world", path=path, discard=True)
    made = {o["visual"].upper(): zb.call("get_object", id=o["id"])["visual_type"] for o in zb.call("find_objects", limit=500)["objects"] if o["name"].startswith("M_")}
    run.measurements["models"] = {"distinct_in_world": len(names), "tested": chosen}
    run.check("new_objects_have_the_class_of_the_originals", len(chosen) == 40 and made == original and set(made.values()) == {PROTO}, f"{len(made)} z {len(names)} modeli")
    result = zb.call("engine_load_check")
    run.check("representative_models_load_without_engine_errors", result["ok"] and result["file"]["path"] == path, verdict(result))


def part_legacy(run, zb, out_dir):
    run.step("świat zapisany przez 1.0.0-rc.2")
    room(zb, "vc_legacy")
    for n in range(3):
        zb.call("add_object", type="zCVob", name=f"OLD_{n}", position=[600 + 200 * n, 60, 1300], visual=TABLE)
    path = Path(zb.call("save_world", name=f"vc_legacy_{STAMP}")["path"])
    old = out_dir / "legacy.ZEN"
    run.check("legacy_world_prepared", older(path, old) == 3)
    opened = zb.call("open_world", path=str(old), discard=True)
    run.check("opening_announces_the_defect", (opened.get("visual_class_mismatches") or {}).get("count") == 3, json.dumps(opened, ensure_ascii=False)[:400])
    result = zb.call("engine_load_check")
    run.check("engine_reports_the_defect", not result["ok"] and any("zCMesh" in e["message"] and "zCProgMeshProto" in e["message"] for e in result["engine_errors"]), verdict(result))
    zb.call("repair_world", codes=["visual_class_mismatch"])
    run.check("repair_gives_the_engine_class", {v for _, v in visuals(zb).values()} == {PROTO})
    zb.call("undo")
    run.check("repair_is_one_undoable_revision", {v for _, v in visuals(zb).values()} == {MESH})
    zb.call("redo")
    fixed = zb.call("save_world", name=f"vc_fixed_{STAMP}")
    run.check("saved_repair_has_no_mismatch", fixed["verified"] and "visual_class_mismatches" not in fixed, json.dumps(fixed, ensure_ascii=False)[:300])
    result = zb.call("engine_load_check", path=fixed["path"])
    run.check("repaired_world_loads_without_engine_errors", result["ok"], verdict(result))


def part_original(run, zb):
    run.step("oryginalny świat i jego zapis")
    result = zb.call("engine_load_check", path=str(WORLD))
    run.check("original_world_has_no_engine_errors", result["ok"], verdict(result))
    zb.call("open_world", path=str(WORLD), discard=True)
    made = zb.call("add_object", type="zCVob", name="ZB_NEW", position=[0, 500, 0], visual=TABLE)["id"]
    zb.call("duplicate_object", id=made, offset=[200, 0, 0])
    saved = zb.call("save_world", name=f"vc_oldworld_{STAMP}")["path"]
    result = zb.call("engine_load_check", path=saved)
    run.check("edited_original_world_loads_without_engine_errors", result["ok"], verdict(result))


PARTS = ("paths", "classes", "models", "legacy", "original")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", default=",".join(PARTS))
    args = parser.parse_args()
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-visual-class" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run, source, ini = Run(out_dir), sha256(WORLD), sha256(INI)
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    env.pop("ZENBRIDGE_ENGINE_LOG", None)  # ten scenariusz sam czyta dziennik i celowo wczytuje wadliwy świat
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = Client(hello["url"], hello["token"])
        zb.timeout = 3600
        for name in PARTS:
            if name not in args.only.split(","):
                continue
            try:
                globals()[f"part_{name}"](*((run, zb, out_dir) if name == "legacy" else (run, zb)))
            except Exception as e:  # noqa: BLE001
                run.check(f"{name}_completed", False, f"{type(e).__name__}: {e}"[:600])
        zb.call("shutdown")
        program.wait(timeout=60)
    except Exception as e:  # noqa: BLE001
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=15)
    run.check("source_world_unchanged", sha256(WORLD) == source)
    run.check("gothic_ini_restored", sha256(INI) == ini)
    failed = [c for c in run.checks if not c["passed"]]
    (out_dir / "result.json").write_text(json.dumps({"passed": not failed, "measurements": run.measurements, "checks": run.checks}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń -> {out_dir.relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
