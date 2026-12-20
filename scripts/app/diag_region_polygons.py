"""Diagnostyka G-10 na poziomie wierzchołków: region kontra pełne przeliczenie, rogi wielokątów.

Ten sam dom testowy co scenario_region_light.py. Zrzuca kolory każdego rogu każdego wielokąta (plugin, polecenie
light_dump) w trzech stanach: przed zmianą (kolorowe światło), po przeliczeniu regionu i po pełnym przeliczeniu.
Rogi łączy po pozycji. Pokazuje, które rogi wewnątrz pudła różnią się od pełnego przeliczenia, a które rogi
poza pudłem zmieniły się względem stanu wyjściowego (powinno być zero dla regionu).

Uruchomienie: build\\tools\\python\\python.exe -I scripts\\app\\diag_region_polygons.py
Wynik: build/app-region-light-scenario/<znacznik>-polygons/result.json
"""
import json
import os
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402
import scenario_geometry as sg  # noqa: E402
import scenario_region_light as rl  # noqa: E402

ROOT = sa.ROOT
GAME_DLL = rl.GAME_DLL
NEW_DLL = rl.NEW_DLL
REGION_MIN = rl.REGION["min"]
REGION_MAX = rl.REGION["max"]


def raw_call(command):
    sys.path.insert(0, str(ROOT / "src" / "app"))  # -I ignoruje PYTHONPATH
    from zenbridge.offline_backend import zenbridge_client
    with zenbridge_client.connect("native:" + str(GAME_DLL.parent.parent), timeout=600) as conn:
        return conn.call(command)


def load(path):
    """Kolory rogów zgrupowane po pozycji: {(x, y, z): [(r, g, b), ...]}."""
    corners = defaultdict(list)
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            key = (round(row["x"], 2), round(row["y"], 2), round(row["z"], 2))
            corners[key].append((row["r"], row["g"], row["b"]))
    return corners


def inside(key):
    return all(REGION_MIN[a] <= key[a] <= REGION_MAX[a] for a in range(3))


def worst(a, b):
    """Największa różnica kanału między dwoma listami kolorów (po sparowaniu w kolejności)."""
    best = 0
    for ca, cb in zip(sorted(a), sorted(b)):
        best = max(best, max(abs(x - y) for x, y in zip(ca, cb)))
    return best


def compare(name, left, right, keys):
    diffs = []
    for key in keys:
        if key in left and key in right:
            diffs.append((worst(left[key], right[key]), key))
    values = [d for d, _ in diffs]
    summary = {"name": name, "corners": len(values)}
    if values:
        summary.update({"mean": round(sum(values) / len(values), 2), "max": max(values),
                        "over_8": sum(1 for v in values if v > 8), "over_24": sum(1 for v in values if v > 24)})
    summary["worst"] = [{"pos": list(k), "diff": d} for d, k in sorted(diffs, reverse=True)[:12]]
    return summary


def main():
    if os.name != "nt":
        sys.exit("diagnostyka wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-region-light-scenario" / (time.strftime("%Y%m%d-%H%M%S") + "-polygons")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    shutil.copy2(GAME_DLL, backup)
    shutil.copy2(NEW_DLL, GAME_DLL)
    world_hash, ini_hash = sa.sha256(sg.WORLD), sa.sha256(sa.INI)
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
        before = out_dir / "dump_before.jsonl"
        raw_call(f"light_dump {before}")
        zb.call("set_property", id=white_id, field="color", value=[255, 255, 255, 255])
        region = zb.call("compile_lighting", quality=rl.QUALITY, region=rl.REGION)
        region_dump = out_dir / "dump_region.jsonl"
        raw_call(f"light_dump {region_dump}")
        full = zb.call("compile_lighting", quality=rl.QUALITY)
        full_dump = out_dir / "dump_full.jsonl"
        raw_call(f"light_dump {full_dump}")
        run.measurements["region_engine"] = region.get("engine", {})
        run.measurements["full_lightmaps"] = full.get("lightmaps")
        b, r, f = load(before), load(region_dump), load(full_dump)
        all_keys = set(b) | set(r) | set(f)
        inside_keys = [k for k in all_keys if inside(k)]
        outside_keys = [k for k in all_keys if not inside(k)]
        boundary_keys = [k for k in all_keys if REGION_MIN[0] - 0.5 <= k[0] <= REGION_MAX[0] + 0.5 and not
                         (REGION_MIN[0] + 0.5 < k[0] < REGION_MAX[0] - 0.5) and inside(k)]
        run.measurements["inside_region_vs_full"] = compare("inside: region vs full", r, f, inside_keys)
        run.measurements["inside_before_vs_full"] = compare("inside: before vs full", b, f, inside_keys)
        run.measurements["outside_region_vs_before"] = compare("outside: region vs before", r, b, outside_keys)
        run.measurements["outside_full_vs_before"] = compare("outside: full vs before", f, b, outside_keys)
        run.measurements["boundary_region_vs_full"] = compare("on boundary x: region vs full", r, f, boundary_keys)
        inside_ok = run.measurements["inside_region_vs_full"].get("mean", 99) <= rl.DIFF_INSIDE_TOLERANCE
        run.check("diagnostic_inside_corners_counted", len(inside_keys) > 0, f"corners inside {len(inside_keys)}")
        run.check("diagnostic_outside_unchanged_by_region", run.measurements["outside_region_vs_before"].get("max", 0) == 0,
                  json.dumps({k: v for k, v in run.measurements["outside_region_vs_before"].items() if k != "worst"}))
        run.check("diagnostic_inside_region_matches_full_corners", inside_ok,
                  json.dumps({k: v for k, v in run.measurements["inside_region_vs_full"].items() if k != "worst"}))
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
    print(json.dumps({k: {x: y for x, y in v.items() if x != "worst"} if isinstance(v, dict) and "corners" in v else v
                      for k, v in run.measurements.items()}, ensure_ascii=False, indent=1), flush=True)
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} -> {out_dir}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
