"""Sonda G-10: czy mapy swiatla maja osobne tekstury i czy odczyt pikseli (zCTexture::GetTextureBuffer) jest wiarygodny.

Buduje dom, wczytuje go w silniku i zrzuca light_dump (rekord mapy ma numer tekstury, jej rozmiar i licznik referencji).
Wynik: build/app-region-light-scenario/<znacznik>-textures/result.json (rozklad: ile map, ile tekstur, ile roznych buforow).
Uruchomienie: build\\tools-python\\python.exe -I scripts\\app\\diag_lightmap_textures.py
"""
import hashlib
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

ROOT = sa.ROOT


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-region-light-scenario" / (time.strftime("%Y%m%d-%H%M%S") + "-textures")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(dp.GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(dp.GAME_DLL, backup)
    shutil.copy2(dp.NEW_DLL, dp.GAME_DLL)
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb = None
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        rl.build_house(run, zb)
        zb.call("refresh_preview")
        path = out_dir / "dump_before.jsonl"
        run.measurements["light_dump"] = dp.raw_call(f"light_dump {path}")
        with open(path, encoding="utf-8") as handle:
            lines = handle.readlines()
        raw = [json.loads(l) for l in lines if '"kind":"map"' in l]
        by_tex, by_buffer = {}, {}
        for m in raw:
            by_tex.setdefault(m["tex_id"], []).append(m["map_id"])
            by_buffer.setdefault(hashlib.md5(m["px"].encode()).hexdigest()[:8], []).append(m["map_id"])
        run.measurements["maps"] = len(raw)
        run.measurements["textures"] = {str(k): v for k, v in by_tex.items()}
        run.measurements["distinct_pixel_buffers"] = {k: len(v) for k, v in by_buffer.items()}
        run.measurements["texture_sizes"] = sorted({(m["tex_w"], m["tex_h"], m["bytes"]) for m in raw})
        run.measurements["tex_refs"] = {str(m["map_id"]): m["tex_ref"] for m in raw}
        run.check("probe_has_maps", len(raw) > 0, str(len(raw)))
    except Exception as e:
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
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
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(run.measurements, ensure_ascii=False, indent=1)[:3000])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
