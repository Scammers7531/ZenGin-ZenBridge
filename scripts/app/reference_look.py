#!/usr/bin/env python3
"""Ujęcia oryginalnej lokacji tym samym narzędziem co scenario_look: wzorzec jasności i zagęszczenia, a nie materiał do publikacji.

Kamera staje w pomieszczeniu wskazanego sektora przy obiekcie o podanym modelu i patrzy na niego.

  python scripts/app/reference_look.py <plik ZEN> SEKTOR:MODEL [SEKTOR:MODEL ...]     -> build/app-look/reference-<znacznik>/
"""
import json
import math
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_worldbuilder import ROOT, Program  # noqa: E402


def main():
    out = ROOT / "build" / "app-look" / f"reference-{time.strftime('%Y%m%d-%H%M%S')}"
    out.mkdir(parents=True)
    program, done = Program(), []
    call = program.call
    try:
        call("open_world", path=str(Path(sys.argv[1]).resolve()))
        call("refresh_preview")
        call("engine_set_time", hour=12, minute=0)
        for number, wanted in enumerate(sys.argv[2:]):
            sector, _, model = wanted.partition(":")
            things = call("find_objects", visual_contains=model, limit=1000)["objects"]
            where = call("bsp_summary", locate=[o["position"] for o in things])["locate"]
            inside = [o for o, e in zip(things, where) if sector in (e.get("sectors") or [])]
            if not inside:
                print("brak", wanted)
                continue
            x, y, z = inside[0]["position"]
            best = None
            for k in range(16):  # najdalszy wolny widok na obiekt
                a = k * math.pi / 8
                hit = call("raycast", origin=[x, y + 60, z], direction=[math.cos(a), 0.12, math.sin(a)], max_distance=900)
                far = hit["distance"] if hit.get("hit") else 900.0
                if best is None or far > best[0]:
                    best = (far, a)
            far, a = min(best[0] - 60, 560.0), best[1]
            camera = [x + far * math.cos(a), y + 60 + 0.12 * far, z + far * math.sin(a)]
            call("set_camera", position=camera, target=[x, y, z])
            time.sleep(1.5)
            name = f"{number:02d}_{sector}_{model}"
            shutil.copyfile(call("screenshot", name="look")["path"], out / f"{name}.png")
            done.append({"name": name, "camera": camera, "target": [x, y, z]})
    finally:
        (out / "result.json").write_text(json.dumps(done, indent=1), encoding="utf-8")
        program.close()
    print(len(done), "klatek ->", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
