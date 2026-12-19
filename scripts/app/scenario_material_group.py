#!/usr/bin/env python3
"""G-15 (grupy materiałów): grupa zapisana w warsztacie trafia do zCMaterial::matGroup przy kompilacji w silniku,
przechodzi przez zapis i ponowne wczytanie, i nie zmienia materiału bez grupy.

Przebieg w prawdziwym Gothic II (kopia testowej, sandbox/native-regression):
  1. OLDWORLD (kopia z sandboksa), pusty warsztat geometrii, dwa pudła:
       G15_WOOD_TEST  - grupa WOOD (3)
       G15_NONE_TEST  - bez zmiany grupy (domyślna, UNDEFINED 0)
  2. compile_geometry (silnik, lighting=none) - mesh_compile stosuje grupy przed kompilacją BSP.
  3. save_world (zapis zweryfikowany przez silnik), potem open_world zapisanego pliku (offline).
  4. list_materials: grupa każdego materiału testowego po ponownym wczytaniu.

  python scripts/app/scenario_material_group.py
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402

ROOT = sa.ROOT
OLDWORLD = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN"
WOOD, NONE = 3, 0


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-material-group-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    world_hash = sa.sha256(OLDWORLD)

    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        zb.call("open_world", path=str(OLDWORLD), discard=True)
        zb.call("geometry_open", empty=True)
        zb.call("geometry_add_box", min=[0, 0, 0], max=[300, 300, 300], material="G15_WOOD_TEST")
        zb.call("geometry_add_box", min=[400, 0, 0], max=[700, 300, 300], material="G15_NONE_TEST")
        # material = nazwa docelowa; ściany wybieramy po obecnym materiale (from_material).
        zb.call("geometry_set_material", material="G15_WOOD_TEST", from_material="G15_WOOD_TEST", properties={"group": "WOOD"})
        run.check("workshop_has_two_boxes", zb.call("geometry_status").get("faces", 0) >= 12)

        report = zb.call("compile_geometry", lighting="none", timeout=1800)
        run.measurements["compile_report"] = {k: report.get(k) for k in list(report)[:12]}
        run.check("engine_compiled_workshop", bool(report), json.dumps(report)[:200])

        saved = zb.call("save_world", name=f"g15-material-group-{os.getpid()}")
        run.check("saved_and_verified_by_engine", saved.get("verified") is True, json.dumps(saved.get("verification"))[:200])
        zb.call("shutdown")
        program.wait(timeout=180)
    except Exception as e:
        run.check("scenario_completed_part1", False, f"{type(e).__name__}: {e}"[:300])
        saved = None
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=60)

    if saved and saved.get("path"):
        env2 = dict(env)
        program2 = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env2,
                                    stdout=subprocess.PIPE, text=True, encoding="utf-8")
        try:
            hello2 = json.loads(program2.stdout.readline())
            zb2 = sa.Client(hello2["url"], hello2["token"])
            zb2.call("open_world", path=saved["path"], discard=True)
            materials = zb2.call("list_materials")
            items = materials.get("items", [])
            by_name = {m["name"].upper(): m for m in items if isinstance(m, dict) and "name" in m}
            wood = next((m for n, m in by_name.items() if "G15_WOOD_TEST" in n), None)
            none = next((m for n, m in by_name.items() if "G15_NONE_TEST" in n), None)
            run.measurements["reloaded_groups"] = {"wood": wood and wood.get("group"), "none": none and none.get("group")}
            run.check("wood_group_survives_save_and_reload", wood is not None and wood.get("group") == WOOD,
                      json.dumps(wood)[:200])
            run.check("material_without_group_keeps_default", none is not None and none.get("group") == NONE,
                      json.dumps(none)[:200])
            zb2.call("shutdown")
            program2.wait(timeout=60)
        except Exception as e:
            run.check("scenario_completed_part2", False, f"{type(e).__name__}: {e}"[:300])
        finally:
            if program2.poll() is None:
                program2.kill()
                program2.wait(timeout=60)

    run.check("source_world_unchanged", sa.sha256(OLDWORLD) == world_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, "
          f"{result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
