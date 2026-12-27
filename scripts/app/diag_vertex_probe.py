"""G-10: czy tryb `vertex` zalezy od swiatel? Sonda (odczyt kolorow cech po kompilacjach), nie test zaliczajacy.

Hipoteza H1: kolory cech wierzcholkow w domu testowym nie zaleza od koloru swiatel w zadnym trybie kompilacji, wiec
czulosc regionu w trybie vertex nie jest mierzalna na tym swiecie. Hipoteza H2: zaleza, ale tylko przy kompilacji
geometrii (compile_geometry lighting=vertex), a nie przy samym compile_lighting. Kroki: kolory swiatel A -> compile_geometry
vertex -> zrzut; kolory B -> compile_geometry vertex -> zrzut; kolory C -> compile_lighting vertex -> zrzut; kolory D ->
compile_lighting vertex region -> zrzut. Wynik: ile rogow i o ile zmienilo sie miedzy zrzutami.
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
import region_compare as rc  # noqa: E402
import scenario_region_light as rl  # noqa: E402
import diag_region_polygons as dp  # noqa: E402

STEPS = [("A_same_vertex", [], "lighting"),
         ("B_out_near_range3000", [("ZB_LIGHT_OUT", "position", [2000, 150, 500]), ("ZB_LIGHT_OUT", "range", 3000)], "lighting"),
         ("C_out_tiny_range", [("ZB_LIGHT_OUT", "range", 10)], "lighting"),
         ("D_room1_low", [("ZB_LIGHT_ROOM1", "position", [500, 40, 1400]), ("ZB_LIGHT_ROOM1", "range", 1500)], "lighting"),
         ("E_room1_low_region_empty", [], "region")]


def main():
    out_dir = dp.ROOT / "build" / "app-region-light-scenario" / (time.strftime("%Y%m%d-%H%M%S") + "-vertexprobe")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(dp.GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(dp.GAME_DLL, backup)
    shutil.copy2(dp.NEW_DLL, dp.GAME_DLL)
    ini_hash = sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(dp.ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=dp.ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb = None
    dumps = {}
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        rl.build_house(run, zb)
        zb.call("refresh_preview")
        ids = {n: zb.call("find_objects", name_contains=n)["objects"][0]["id"] for n in dp.LIGHTS}

        def dump(label):
            path = out_dir / f"dump_{label}.jsonl"
            dp.raw_call(f"light_dump {path}")
            dumps[label] = dp.parse_file(path)

        dump("0_start_mid")
        for label, colour, how in STEPS:
            for light, field, value in colour:
                zb.call("set_property", id=ids[light], field=field, value=value)
            if how == "geometry":
                zb.call("compile_geometry", lighting="vertex")
            elif how == "lighting":
                zb.call("compile_lighting", quality="vertex")
            else:
                zb.call("compile_lighting", quality="vertex", region=dp.REGIONS["empty"], feather=0)
            zb.call("refresh_preview")
            dump(label)
        names = ["0_start_mid"] + [s[0] for s in STEPS]
        report = []
        for a, b in zip(names, names[1:]):
            ra, rb = dumps[a], dumps[b]
            common = set(ra["rows"]) & set(rb["rows"])
            diff = [max(abs(x - y) for x, y in zip(ra["rows"][k]["col"][:3], rb["rows"][k]["col"][:3])) for k in common]
            report.append({"from": a, "to": b, "corners_a": len(ra["rows"]), "corners_b": len(rb["rows"]), "common": len(common),
                           "changed": sum(1 for d in diff if d > 0), "max": max(diff) if diff else None})
        run.measurements["pairs"] = report
        for r in report:
            print(json.dumps(r), flush=True)
        # rozklad kolorow w ostatnim zrzucie
        last = dumps[names[-1]]["rows"]
        dist = {}
        for v in last.values():
            dist[tuple(v["col"][:3])] = dist.get(tuple(v["col"][:3]), 0) + 1
        run.measurements["last_colours_top"] = sorted(dist.items(), key=lambda kv: -kv[1])[:8]
        print("top colours in last dump:", run.measurements["last_colours_top"], flush=True)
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
    (out_dir / "result.json").write_text(json.dumps({"measurements": run.measurements, "checks": run.checks}, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("->", out_dir)


if __name__ == "__main__":
    main()
