#!/usr/bin/env python3
"""G-10: szum pomiaru. Dwa identyczne pełne przeliczenia oświetlenia (ta sama geometria, to samo światło) i
porównanie zrzutów pokoju 1. Różnica między nimi to dolna granica tego, co metryka scenariusza region/full może
wykazać; progu 4,0 nie wolno interpretować jako dokładniejszego niż ta wartość.

Działa na kopii testowej (sandbox/native-regression); źródłowy świat i instalacja Gothica nie są zmieniane.

  python scripts/app/scenario_noise_floor.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402
import scenario_geometry as sg  # noqa: E402
import scenario_region_light as rl  # noqa: E402

ROOT = sa.ROOT
GAME_DLL = rl.GAME_DLL
NEW_DLL = rl.NEW_DLL


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-noise-floor-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(GAME_DLL, backup)
    shutil.copy2(NEW_DLL, GAME_DLL)
    run.check("dll_swapped_in_test_copy", sa.sha256(GAME_DLL) == sa.sha256(NEW_DLL))
    world_hash, ini_hash = sa.sha256(sg.WORLD), sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        rl.build_house(run, zb)
        zb.call("refresh_preview")
        white_id = zb.call("find_objects", name_contains="ZB_LIGHT_ROOM1")["objects"][0]["id"]
        zb.call("set_property", id=white_id, field="color", value=[255, 255, 255, 255])
        first = zb.call("compile_lighting", quality=rl.QUALITY)
        zb.call("refresh_preview")
        run.measurements["full_first"] = first
        shot_a = sg.shot(run, zb, "a_room1_full_first", *rl.ROOM1_SHOT)
        second = zb.call("compile_lighting", quality=rl.QUALITY)
        zb.call("refresh_preview")
        run.measurements["full_second"] = second
        shot_b = sg.shot(run, zb, "b_room1_full_second", *rl.ROOM1_SHOT)
        noise = sg.difference(shot_a, shot_b)
        run.measurements["noise_room1_full_vs_full"] = noise
        run.check("noise_floor_measured", True, f"szum pełne vs pełne: {noise}")
        zb.call("shutdown")
        program.wait(timeout=60)
    except Exception as e:  # zapis wyniku nawet przy błędzie
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=15)
        rl.restore_dll(backup, old_hash)
        run.check("previous_dll_restored", sa.sha256(GAME_DLL) == old_hash)
    run.check("source_world_unchanged", sa.sha256(sg.WORLD) == world_hash)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, "
          f"{result['seconds']} s -> {(out_dir / 'result.json').relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
