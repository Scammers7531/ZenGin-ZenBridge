#!/usr/bin/env python3
"""E5: ile miejsca naprawdę potrzebuje postać? Tor pomiarowy: przejścia o różnej szerokości, stropy o różnej wysokości, schody o różnym nachyleniu.

Wynik zasila stałe generatorów (nav.RADIUS, schody, drzwi), które wcześniej były założeniem.
"""
import json
import math
import sys
import time

from e2_island import Run, shot
from wb.cells import OUTSIDE, Cells
from wb.client import ROOT, ApiError, ZenBridge

FLOOR, STONE = "NW_CITY_DUNGEONFLOOR_02", "NW_CITY_DUNGEONWALL_05"
WIDTHS = (60, 70, 80, 90, 100, 110, 130, 160)
HEIGHTS = (170, 180, 190, 200, 210, 230, 260)
STAIRS = [(rise, run) for rise in (15, 20, 25, 30, 40) for run in (28,)] + [(20, 20), (20, 24), (20, 34), (20, 40)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    run = Run("e5")
    c = Cells(ground=0.0)
    lanes = []
    x = 0.0
    for w in WIDTHS:  # szczelina o szerokości w, długości 200
        c.solid((x, 0, 0), (x + 200 - w / 2, 300, 200))
        c.solid((x + 200 + w / 2, 0, 0), (x + 400, 300, 200))
        lanes.append(("width", w, (x + 200, 0, -300), (x + 200, 0, 500)))
        x += 400
    for h in HEIGHTS:  # przejście szerokie na 200, wysokie na h
        c.solid((x, 0, 0), (x + 100, 300, 200))
        c.solid((x + 300, 0, 0), (x + 400, 300, 200))
        c.solid((x + 100, h, 0), (x + 300, 300, 200))
        lanes.append(("height", h, (x + 200, 0, -300), (x + 200, 0, 500)))
        x += 400
    for rise, tread in STAIRS:  # 12 stopni, szerokość biegu 130 jak w domach
        c.stairs((x + 135, 0, 0), (x + 265, 12 * rise, 12 * tread), "+z", 12)
        c.solid((x + 60, 0, 12 * tread), (x + 340, 12 * rise, 12 * tread + 400))
        lanes.append(("stairs", f"{rise}/{tread}", (x + 200, 0, -300), (x + 200, 12 * rise, 12 * tread + 250)))
        x += 400
    mesh, _ = c.build({"*": {"floor": FLOOR, "wall": STONE, "ceiling": STONE}})
    for i in range(-1, int(x // 400) + 2):
        for k in range(-3, 5):
            mesh.poly(FLOOR, [(i * 400, 0, k * 400), (i * 400 + 400, 0, k * 400), (i * 400 + 400, 0, k * 400 + 400), (i * 400, 0, k * 400 + 400)], (0, 1, 0))
    obj = ROOT / "sandbox/zenbridge/exports/wb-clear.obj"
    with ZenBridge() as zb:
        try:
            mesh.write_obj(obj)
            zb.call("new_world", name=f"wbe5-{int(time.time())}")
            zb.call("add_object", type="zCVobStartpoint", name="START", position=[203.0, 100.0, -603.0])
            zb.call("geometry_open", empty=True)
            zb.call("geometry_import_obj", path=str(obj))
            zb.call("compile_geometry", lighting="low")
            zb.call("refresh_preview")
            shot(run, zb, "track", [x / 2, 1500, -2600], [x / 2, 0, 200])

            def go(a, b):
                zb.call("engine_hero_teleport", position=[a[0] + 3, a[1] + 100, a[2] + 2])
                time.sleep(0.8)
                zb.call("engine_hero_walk", position=[b[0] + 3, b[1] + 95, b[2] + 2], turn_first=True)
                limit, best, track = time.time() + 16, math.inf, []
                while time.time() < limit:
                    time.sleep(0.3)
                    p = zb.call("engine_hero_position")["pos"]
                    track.append([round(v) for v in p])
                    best = min(best, math.hypot(p[0] - b[0], p[2] - b[2]))
                    if math.hypot(p[0] - b[0], p[2] - b[2]) < 110 and abs(p[1] - b[1] - 98) < 60:
                        return True, max(abs(q[0] - a[0]) for q in track), track[-1]
                return False, max(abs(q[0] - a[0]) for q in track), track[-1]
            zb.call("engine_world_time", frozen=False)
            rows = []
            for kind, value, a, b in lanes:
                there, back = [go(a, b) for _ in range(2)], [go(b, a) for _ in range(2)]
                row = {"kind": kind, "value": value, "there": sum(r[0] for r in there), "back": sum(r[0] for r in back), "straight": max(r[1] for r in there + back) < 90, "end": there[-1][2]}
                rows.append(row)
                print("   ", json.dumps(row), flush=True)
            run.data["rows"] = rows
            run.check("track_measured", len(rows) == len(lanes))
        except ApiError as e:
            run.check("scenario_completed", False, f"{e} {json.dumps(e.details, ensure_ascii=False)[:900]}")
        finally:
            obj.unlink(missing_ok=True)
            obj.with_suffix(".mtl").unlink(missing_ok=True)
    _ = OUTSIDE
    return run.finish()


if __name__ == "__main__":
    sys.exit(main())
