"""Kontrola do G-10: czy zmiana koloru światła pokoju 1 (bez kompilacji regionu) sama zmienia obraz pokoju 2.

Ten sam dom testowy i te same ujęcia co scenario_region_light.py, ale bez compile_lighting. Porównanie
s0 (kolor czerwony) z s1 (kolor biały, bez przeliczenia) pokazuje, jaka część różnicy pokoju 2 pochodzi z samej zmiany
światła, a nie z przeliczenia regionu. Wynik: build/app-region-light-scenario/<znacznik>-control/result.json.

Uruchomienie: build\\tools\\python\\python.exe -I scripts\\app\\diag_region_control.py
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
        sys.exit("kontrola wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-region-light-scenario" / (time.strftime("%Y%m%d-%H%M%S") + "-control")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(GAME_DLL, backup)
    shutil.copy2(NEW_DLL, GAME_DLL)
    world_hash, ini_hash = sa.sha256(sg.WORLD), sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb = None
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        rl.build_house(run, zb)
        zb.call("refresh_preview")
        white_id = zb.call("find_objects", name_contains="ZB_LIGHT_ROOM1")["objects"][0]["id"]
        s0_r1 = sg.shot(run, zb, "s0_room1_colored", *rl.ROOM1_SHOT)
        s0_r2 = sg.shot(run, zb, "s0_room2_colored", *rl.ROOM2_SHOT)
        zb.call("set_property", id=white_id, field="color", value=[255, 255, 255, 255])
        zb.call("refresh_preview")
        s1_r1 = sg.shot(run, zb, "s1_room1_white_nocompile", *rl.ROOM1_SHOT)
        s1_r2 = sg.shot(run, zb, "s1_room2_white_nocompile", *rl.ROOM2_SHOT)
        d_r1 = sg.difference(s0_r1, s1_r1)
        d_r2 = sg.difference(s0_r2, s1_r2)
        run.measurements["colour_only_change"] = {"room1": d_r1, "room2": d_r2}
        run.check("colour_change_alone_room2", d_r2 <= rl.DIFF_OUTSIDE_TOLERANCE,
                  f"pokój 2 sama zmiana koloru {d_r2} (pokój 1 {d_r1}), tolerancja {rl.DIFF_OUTSIDE_TOLERANCE}")
    finally:
        if zb is not None:
            try:
                zb.call("shutdown")
            except Exception:
                pass
        try:
            program.wait(timeout=120)
        except subprocess.TimeoutExpired:
            program.kill()
        rl.restore_dll(backup, old_hash)
        run.check("previous_dll_restored", sa.sha256(GAME_DLL) == old_hash)
        run.check("source_world_unchanged", sa.sha256(sg.WORLD) == world_hash)
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń -> {out_dir}",
          flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
