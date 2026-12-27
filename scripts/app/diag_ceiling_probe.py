"""G-10: skad bierze sie rozjazd cech (242,2)/(227,0) w swiecie w procesie po regionie `ceiling` (uklad grid)?
Sonda, nie test: zrzuty tuz przed regionem, tuz po compile_light_region i po save_world_compiled (bez ponownego wczytania)."""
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
import region_compare as rc  # noqa: E402
import scenario_region_light as rl  # noqa: E402
import diag_region_polygons as dp  # noqa: E402

KEYS = [(242, 2), (227, 0), (228, 0)]


def main():
    quality = sys.argv[1] if len(sys.argv) > 1 else "mid"
    out_dir = dp.ROOT / "build" / "app-region-light-scenario" / (time.strftime("%Y%m%d-%H%M%S") + "-ceilingprobe")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(dp.GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(dp.GAME_DLL, backup)
    shutil.copy2(dp.NEW_DLL, dp.GAME_DLL)
    ini_hash = sa.ini_baseline()
    sg.house_faces_original = sg.house_faces
    sg.house_faces = dp.grid_faces
    env = dict(os.environ, PYTHONPATH=str(dp.ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=dp.ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb = None
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        rl.build_house(run, zb)
        zb.call("refresh_preview")
        dumps = {}

        def dump(label):
            path = out_dir / f"dump_{label}.jsonl"
            dp.raw_call(f"light_dump {path}")
            dumps[label] = dp.parse_file(path)
            rows = dumps[label]["rows"]
            print(label, {k: (rows[k]["fid"], rows[k]["attrs"][3:5]) for k in KEYS if k in rows}, flush=True)

        def stat(label):
            m = dp.raw_call("memstat")
            print(label, {k: m.get(k) for k in ("feature_copies",)}, flush=True)

        dump("0_pre")
        stat("pre")
        box = dp.REGIONS_GRID["ceiling"]
        corners = " ".join(str(v) for v in box["min"] + box["max"])
        response = dp.raw_call(f"compile_light_region {corners} {quality}")
        print({k: response.get(k) for k in ("changed_outside_corners", "restored_corners", "remaining_changed_corners")}, flush=True)
        dump("1_after_region")
        stat("after_region")
        saved = dp.raw_call(f"save_world_compiled probe-ceiling-{os.getpid()}.ZEN")
        print("save:", saved.get("ok"), flush=True)
        dump("2_after_save")
        stat("after_save")
        for label in ("1_after_region", "2_after_save"):
            at = rc.attribute_stats(dumps["0_pre"], dumps[label], set(dumps["0_pre"]["rows"]), f"attributes {label} vs pre")
            print(label, {k: at[k] for k in ("corners", "changed", "max_normal_uv")}, flush=True)
            col = rc.lighting_stats(dumps["0_pre"], dumps[label], set(dumps["0_pre"]["rows"]), f"colours {label} vs pre")
            print(label, "colours vs pre: max", col.get("max"), "changed corners", sum(1 for k in dumps["0_pre"]["rows"] if dumps["0_pre"]["rows"][k]["col"] != dumps[label]["rows"][k]["col"]), flush=True)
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
        run.check("previous_dll_restored", sa.sha256(dp.GAME_DLL) == old_hash)
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    print("->", out_dir)


if __name__ == "__main__":
    main()
