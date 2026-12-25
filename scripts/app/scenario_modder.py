#!/usr/bin/env python3
"""Regresja po niezależnym teście modderskim: sprawdza w prawdziwym Gothic II to, co tester zgłosił jako błędy.

Części:
  mount      asset_mount_game z domyślnymi opcjami, potem podgląd i kompilacja małej geometrii (wcześniej engine_file_busy)
  mechanism  nowy zCTrigger i zCMover z wartościami domyślnymi, zapis z weryfikacją i ruch movera po wyzwoleniu w silniku
  classes    każda klasa z list_classes: add_object, zapis, wczytanie świata przez silnik, odnalezienie obiektu w silniku

  python scripts/app/scenario_modder.py [--only mount,mechanism,classes]
Światła z wartościami domyślnymi sprawdza scenario_geometry.py --only house (pokoje z portalami świecą; w świecie bez portali pomiar jest nieczuły).
Wynik: build/app-modder-scenario/<znacznik>/result.json. Wymaga Windows i kopii testowej Gothic II (jak scenario_agent.py).
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_agent import ApiError, Client, Run, sha256  # noqa: E402

WORLD = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN"
GAME = ROOT / "sandbox/native-regression/game"
INI = GAME / "System/Gothic.ini"

# Klasy wymagające wartości, bez których obiekt nie ma sensu (albo silnik go odrzuca); reszta idzie z wartościami domyślnymi.
CLASS_EXTRA = {
    "oCItem": {"properties": {"instance": "ITFO_APPLE"}},
    "zCVobSound": {"properties": {"sound_name": "OW_BIRDS"}},
    "zCVobSoundDaytime": {"properties": {"sound_name": "OW_BIRDS", "sound_name2": "OW_BIRDS", "start_time": 6.0, "end_time": 18.0}},
    "zCPFXController": {"properties": {"pfx_name": "FIRE.PFX"}},
    "zCVobLight": {"properties": {"range": 600.0}},
    "oCMobInter": {"visual": "BARBQ_SCAV.MDS"},
    "oCMobContainer": {"visual": "CHESTBIG_OCCHESTMEDIUM.MDS"},
    "oCMobDoor": {"visual": "DOOR_WOODEN.MDS"},
    "oCMobBed": {"visual": "BEDHIGH_2_OC.ASC"},
}
SKIP_CLASSES = {"oCNpc": "osobny scenariusz: scenario_npc_zen.py (po wczytaniu silnik zmienia nazwę NPC na nazwę instancji, więc ogólny test po nazwie nie pasuje)"}


class Site:
    def __init__(self, zb):
        wp = zb.call("list_waypoints", limit=1)["waypoints"][0]
        x, y, z = wp["position"]
        hit = zb.call("raycast", origin=[x, y + 300.0, z], direction=[0, -1, 0])
        self.x, self.z, self.ground = x, z, hit["point"][1]
        self.position = [x, self.ground + 5.0, z]


def part_mount(run, zb, site):
    run.step("asset_mount_game z domyślnymi opcjami i podgląd")
    status = zb.call("status")
    mount = zb.call("asset_mount_game", game_dir=status["game_dir"])
    run.check("mount_ok", not mount["failed"] and mount["entries"] > 1000, f"entries={mount['entries']} skipped={len(mount['skipped'])}")
    run.check("mount_skips_working_folders", any("Worlds" in s for s in mount["skipped"]) and any("Meshes" in s for s in mount["skipped"]))
    zb.call("add_object", type="zCVob", name="ZB_M_BARREL", position=site.position, visual="NW_HARBOUR_BARREL_01.3DS")
    sync = zb.call("refresh_preview", full=True)["sync"]
    run.check("preview_after_mount", sync["mode"] == "full", json.dumps(sync, ensure_ascii=False))
    zb.call("geometry_open")
    compiled = zb.call("compile_geometry", lighting="low", timeout=1800)
    run.check("compile_after_mount", compiled.get("revision") is not None, json.dumps(compiled, ensure_ascii=False)[:200])
    zb.call("delete_object", id=zb.call("find_objects", name_contains="ZB_M_BARREL")["objects"][0]["id"])
    zb.call("refresh_preview")


def part_mechanism(run, zb, site):
    run.step("trigger i mover z wartościami domyślnymi")
    base = site.position
    mover = zb.call("add_object", type="zCMover", name="ZB_MOVER", position=base, visual="NW_HARBOUR_BARREL_01.3DS")
    run.check("mover_defaults_unlocked_and_reacting", "locked" in mover["defaults_applied"] and "start_enabled" in mover["defaults_applied"], str(mover["defaults_applied"]))
    zb.call("mover_key", id=mover["id"], op="add", position=base)
    zb.call("mover_key", id=mover["id"], op="add", position=[base[0], base[1] + 150.0, base[2]])
    zb.call("set_property", id=mover["id"], field="behavior", value=0)
    trigger = zb.call("add_object", type="zCTrigger", name="ZB_TRIGGER", position=[base[0] + 200, base[1], base[2]], properties={"target": "ZB_MOVER"})
    props = {p["name"]: p["value"] for p in zb.call("list_properties", id=trigger["id"])["properties"]}
    run.check("trigger_flags_set_by_defaults", props["start_enabled"] and props["react_to_on_trigger"] and props["respond_to_pc"], str(props)[:200])
    saved = zb.call("save_world", name=f"zb_modder_mechanism_{os.getpid()}")
    run.check("save_with_new_trigger_and_mover_verified", saved.get("verified") is True, json.dumps(saved, ensure_ascii=False)[:200])
    zb.call("refresh_preview", full=True)
    before = zb.call("engine_mover_state", name="ZB_MOVER")
    height = lambda: zb.call("engine_live_find", name="ZB_MOVER")["objects"][0]["position"][1]  # noqa: E731
    low = height()
    zb.call("engine_world_time", frozen=False)
    zb.call("engine_trigger_fire", name="ZB_TRIGGER")
    time.sleep(1.2)
    after = zb.call("engine_mover_state", name="ZB_MOVER")
    run.check("mover_moves_after_trigger_fire", json.dumps(before, sort_keys=True) != json.dumps(after, sort_keys=True), f"before={before} after={after}")
    time.sleep(2)
    run.check("mover_with_default_speed_reaches_the_second_key", abs(height() - low - 150.0) < 2, f"{low} -> {height()}")  # sam stan zmieniał się też przy prędkości 0
    rotated = zb.call("rotate_object", id=mover["id"], axis=[0, 1, 0], degrees=30)
    run.check("rotating_a_mover_warns_about_keyframes", any("keyframes" in w for w in rotated.get("warnings", [])))
    zb.call("undo")


def part_classes(run, zb, site):
    run.step("macierz klas: add_object, zapis, wczytanie w silniku")
    zb.call("new_world", name="zb_modder_classes_" + time.strftime("%H%M%S"), discard=True)
    zb.call("asset_mount_game", game_dir=zb.call("status")["game_dir"])
    classes = [c["name"] for c in zb.call("list_classes")["classes"]]
    matrix = {}
    for index, cls in enumerate(classes):
        if cls in SKIP_CLASSES:
            matrix[cls] = {"result": "skipped", "reason": SKIP_CLASSES[cls]}
            continue
        extra = CLASS_EXTRA.get(cls, {})
        name = f"ZBC_{index:02d}"
        try:
            added = zb.call("add_object", type=cls, name=name, position=[0.0, 0.0, index * 40.0], **extra)
            zb.call("refresh_preview", full=True)
            # przedmiot w silniku nosi nazwę swojej instancji, nie nazwę z ZEN
            found = zb.call("engine_find", name=extra["properties"]["instance"] if cls == "oCItem" else name)
            matrix[cls] = {"result": "loaded" if found["count"] >= 1 else "not_in_engine", "engine_count": found["count"]}
            zb.call("delete_object", id=added["id"])
        except (ApiError, Exception) as e:  # klasa, która kładzie silnik, nie przerywa reszty
            matrix[cls] = {"result": "error", "detail": f"{type(e).__name__}: {e}"[:300]}
            try:
                zb.call("undo")
            except Exception:
                pass
    run.measurements["class_matrix"] = matrix
    loaded = [c for c, v in matrix.items() if v["result"] == "loaded"]
    bad = {c: v for c, v in matrix.items() if v["result"] not in ("loaded", "skipped")}
    run.check("classes_loaded_by_the_engine", not bad, f"{len(loaded)}/{len(classes)} wczytanych; problem: {json.dumps(bad, ensure_ascii=False)[:600]}")


PARTS = [("mount", part_mount), ("mechanism", part_mechanism), ("classes", part_classes)]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", help="lista części po przecinku: " + ",".join(n for n, _ in PARTS))
    args = parser.parse_args()
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    selected = set(args.only.split(",")) if args.only else {n for n, _ in PARTS}
    out_dir = ROOT / "build" / "app-modder-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = Run(out_dir)
    source_hash, ini_hash = sha256(WORLD), sha256(INI)
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = Client(hello["url"], hello["token"])
        zb.timeout = 3600
        for name, part in PARTS:
            if name not in selected:
                continue
            try:
                if name != "classes":
                    zb.call("open_world", path=str(WORLD), discard=True)
                    zb.call("refresh_preview")
                site = Site(zb) if name != "classes" else None
                part(run, zb, site)
            except Exception as e:
                run.check(f"{name}_completed", False, f"{type(e).__name__}: {e}")
        zb.call("shutdown")
        program.wait(timeout=60)
        run.check("program_exited", program.returncode == 0, f"exit={program.returncode}")
    except Exception as e:
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=15)
    run.check("source_world_unchanged", sha256(WORLD) == source_hash)
    run.check("gothic_ini_restored", sha256(INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "only": args.only, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {out_dir.relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
