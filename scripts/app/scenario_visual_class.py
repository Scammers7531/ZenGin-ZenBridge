#!/usr/bin/env python3
"""Czy świat z nowymi obiektami 3DS wczytuje się w prawdziwym Gothic II bez błędów silnika? (E37, zgłoszenie z GO3)

Obiekty powstają każdą drogą: add_object, duplicate_object, zmiana wizualizacji, kopia z innego świata i zestaw zmian. Każdy wynik wczytuje gra z włączonym dziennikiem
(engine_load_check). Kontrola odwrotna: --legacy to świat zapisany przez 1.0.0-rc.2, w którym błąd musi zostać wykryty, a po repair_world zniknąć.

  python scripts/app/scenario_visual_class.py [--legacy PLIK]   -> build/app-visual-class/<znacznik>/result.json
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_worldbuilder import ROOT, Program  # noqa: E402

TABLE, CHEST, FIRE = "NW_CITY_TABLE_PEASANT_01.3DS", "NW_HARBOUR_BARREL_01.3DS", "FIRE.PFX"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--legacy", help="świat zapisany przez 1.0.0-rc.2 z obiektami 3DS")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = ROOT / "build" / "app-visual-class" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    checks, program, stamp = [], Program(), int(time.time())
    call = program.call

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {json.dumps(detail, ensure_ascii=False)[:700]}", flush=True)

    def room(name):
        call("new_world", name=f"{name}{stamp}", discard=True)
        call("add_object", type="zCVobStartpoint", name="START", position=[300, 120, 300])
        call("geometry_open", empty=True)
        call("geometry_add_faces", faces=[{"material": "FLOOR", "facing": [0, 1, 0], "vertices": [[0, 0, 0], [2600, 0, 0], [2600, 0, 2600], [0, 0, 2600]]}])
        for x in (0, 2600):
            call("geometry_add_box", min=[x - 40, 0, 0], max=[x + 40, 300, 2600], material="FLOOR")
        call("compile_geometry", lighting="none", timeout=1200)

    def classes():
        return {o["name"]: call("get_object", id=o["id"])["visual_type"] for o in call("find_objects", limit=200)["objects"] if (o.get("visual") or "").upper().endswith(".3DS")}
    try:
        room("vcsrc")
        call("add_object", type="zCVob", name="SOURCE", position=[900, 60, 900], visual=CHEST)
        source = call("save_world", name=f"vcsrc-{stamp}")["path"]
        call("open_world", path=source, discard=True)
        wanted = next(o["id"] for o in call("find_objects", limit=50)["objects"] if o["name"] == "SOURCE")
        room("vcdst")
        made = call("add_object", type="zCVob", name="NEW", position=[600, 60, 1300], visual=TABLE)["id"]
        call("duplicate_object", id=made, offset=[300, 0, 0])
        turned = call("add_object", type="zCVob", name="CHANGED", position=[1200, 60, 1300], visual=FIRE)["id"]
        call("set_property", id=turned, field="visual", value=TABLE)
        foreign = call("copy_from_world", path=source, ids=[wanted], offset=[600, 0, 400])
        types = classes()
        check("every_new_3ds_object_has_the_engine_class", {"NEW", "CHANGED", "SOURCE"} <= set(types) and set(types.values()) == {2}, {"classes": types, "imported": foreign})
        saved = call("save_world", name=f"vcdst-{stamp}")["path"]
        call("open_world", path=saved, discard=True)
        check("classes_survive_saving_and_reopening", set(classes().values()) == {2}, classes())
        loaded = call("engine_load_check")
        check("game_loads_the_world_without_engine_errors", loaded["ok"], loaded)
        if args.legacy:
            call("open_world", path=args.legacy, discard=True)
            bad = call("engine_load_check")
            check("the_old_fault_is_detected", not bad["ok"] and any("zCMesh" in e["message"] for e in bad["engine_errors"] + bad["dialogs"]), bad)
            found = call("diagnose_world", limit=50)
            check("the_old_class_is_diagnosed", any(f["code"] == "visual_class_mismatch" for f in found["findings"]), found["total"])
            call("repair_world", codes=["visual_class_mismatch"])
            check("repair_sets_the_engine_class", set(classes().values()) == {2}, classes())
            fixed = call("engine_load_check")
            check("repaired_world_loads_without_engine_errors", fixed["ok"], fixed)
    except Exception as e:  # noqa: BLE001
        check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        program.close()
    failed = [c for c in checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"passed": not failed, "checks": checks}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(checks) - len(failed)}/{len(checks)} -> {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
