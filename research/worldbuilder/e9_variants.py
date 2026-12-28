#!/usr/bin/env python3
"""E9: cztery stany tego samego domu z jednego ziarna (cały, opuszczony, ruina, zima), skompilowane obok siebie; wejście do ruiny i jej piwnicy."""
import json
import sys
import time

from e2_island import GAME, Run, build_world, shot, walk, route
from wb import building, furnish, island
from wb.assets import Models
from wb.client import ROOT, ApiError, ZenBridge
from wb.mesh import footprint_planes, subtract_prism, Mesh
from wb.noise import perlin, unit

SNOW = {"NW_NATURE_WALDBODEN_03": "OW_ICEDRAGON_SNOW_03", "NW_CITY_ROOF_04": "OW_ICEDRAGON_SNOW_03"}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    run = Run("e9")
    with ZenBridge() as zb:
        try:
            zb.call("new_world", name=f"wbe9-{int(time.time())}")
            zb.call("asset_mount_game", game_dir=GAME)
            models = Models(zb, ROOT / "sandbox/zenbridge/exports")
            plan = island.Plan(21, models)
            style = island.STYLES[0]
            for index, variant in enumerate(("whole", "abandoned", "ruin", "winter")):
                ox = index * 2400.0
                ground = Mesh()
                cell, n = 300.0, 8
                height = lambda x, z: 25 * perlin(5, x / 700, z / 700) * min(1.0, max(0.0, (max(abs(x - ox), abs(z)) - 600) / 300))  # noqa: E731, B023
                for i in range(n):
                    for k in range(n):
                        x, z = ox - 1200 + i * cell, -1200 + k * cell
                        p = [(a, height(a, b), b) for a, b in ((x, z), (x + cell, z), (x + cell, z + cell), (x, z + cell))]
                        for tri in ((p[0], p[1], p[2]), (p[0], p[2], p[3])):
                            ground.poly("NW_NATURE_WALDBODEN_03", list(tri), (0, 1, 0), 502.0)
                mesh, info = building.house(f"V{index}", 900, 960, 2, 270, cellar=True, style=style, decay=0.65 if variant == "ruin" else 0.0, seed=21)
                subtract_prism(ground, footprint_planes(ox, 0, 445, 475, 0))
                part = Mesh()
                part.extend(mesh, (ox, 0, 0))
                part.faces += ground.faces
                if variant == "winter":
                    part.faces = [(SNOW.get(m, m), p, uv) for m, p, uv in part.faces]
                plan.mesh.faces += part.faces
                if variant != "ruin":
                    island._outfit(plan, models, info, (ox, 0.0, 0.0), 0.0, 21, f"H{index}", (0, 0), 0)
                else:
                    s = next(q for q in info["links"] if q["kind"] == "stairs" and q["from"] == "V2K")
                    names = [plan.waypoint(f"WB_RUIN_{t}", (ox + p[0], p[1] + 95, p[2])) for t, p in
                             (("OUT", (-185, 0, -680)), ("IN", (-185, 15, -370)), ("MID", (-185, 15, -100)), ("D1", (-20, 15, -100)), ("D2", (130, 15, -100)), ("TOP0", (150, 15, 370)), ("TOP", s["top"]), ("LOW", s["bottom"]))]
                    for a, b in zip(names, names[1:]):
                        plan.link(a, b)
                if variant in ("abandoned", "ruin"):  # zarastanie: krzewy i paprocie przy murach i w środku ruiny
                    for q in range(26):
                        x, z = (unit(9, q, 1) - .5) * 1500, (unit(9, q, 2) - .5) * 1400
                        if abs(x) < 480 and abs(z) < 400 and variant == "abandoned":
                            continue
                        visual = ("NW_NATURE_FARN_102P.3DS", "NW_NATURE_BUSH_25P.3DS", "NW_NATURE_GRASSGROUP_01.3DS")[q % 3]
                        plan.add("zCVob", (ox + x, 15 - models.get(visual)["min"][1] - 20 if abs(x) < 400 and abs(z) < 320 else -models.get(visual)["min"][1] - 20, z), visual, unit(9, q, 3) * 360, properties={"cd_static": False, "cd_dynamic": False})
            if True:  # abandoned: meble znikają z planu, budynek zostaje
                keep = [o for o in plan.ops if not (o["type"].startswith("oCMob") and 1200 < o["position"][0] < 3600)]
                run.data["abandoned_removed_furniture"] = len(plan.ops) - len(keep)
                plan.ops = keep
            plan.add("zCVobStartpoint", (-185, 100, -700), name="START_WB")
            saved = build_world(run, zb, plan, f"WB_E9_{int(time.time())}", "low")
            zb.call("open_world", path=saved["path"], discard=True)
            zb.call("refresh_preview")
            shot(run, zb, "1_all", [3600, 1500, -3900], [3600, 200, 0])
            shot(run, zb, "2_ruin", [4800 - 900, 620, -1150], [4800, 150, 0])
            shot(run, zb, "3_whole", [-900, 520, -1150], [0, 200, 0])
            shot(run, zb, "4_winter", [7200 - 900, 520, -1150], [7200, 200, 0])
            walk(run, zb, plan, "ruin_cellar", names)
            for goal in ("WB_H0_V01B", "WB_H0_V0K", "WB_H3_V31A"):
                way = route(plan, goal[:6] + "DOOR_OUT", goal)
                walk(run, zb, plan, goal, way) if way else run.check(f"walk_{goal}", False, "brak trasy")
        except ApiError as e:
            run.check("scenario_completed", False, f"{e} {json.dumps(e.details, ensure_ascii=False)[:1500]}")
    _ = furnish
    return run.finish()


if __name__ == "__main__":
    sys.exit(main())
