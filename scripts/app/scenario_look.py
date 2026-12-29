#!/usr/bin/env python3
"""Przegląd wyglądu wygenerowanej wyspy: te same ujęcia dla każdego ziarna, żeby porównywać wersje generatora i nie wybierać ładnych kadrów.

Buduje świat publicznymi poleceniami, ustawia południe i robi klatki silnika: każdy dom z ukosa, wnętrza, klatki schodowe, plac, port, brzeg, las, podziemia i góry.
Sprawdza też, czy po kompilacji nie zostały ściany bez mapy światła (czarne kliny, E29). Ocena obrazu należy do oglądającego.

  python scripts/app/scenario_look.py --seed 70 [--only house,stairs] [--world zapis.ZEN]     -> build/app-look/<znacznik>/
"""
import argparse
import json
import math
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_worldbuilder import ROOT, Program  # noqa: E402


def views(points, report):
    """[(nazwa, kamera, cel)] z nazw waypointów planu; te same reguły dla każdej wyspy."""
    out = []
    town = points["WB_TOWN"]

    def towards(a, b, back, up=0.0, rise=0.0):
        """Kamera za punktem a, patrzy na b."""
        d = math.hypot(b[0] - a[0], b[2] - a[2]) or 1.0
        return [a[0] - (b[0] - a[0]) / d * back, a[1] + up, a[2] - (b[2] - a[2]) / d * back], [b[0], b[1] + rise, b[2]]
    out.append(("square", *towards(town, points.get("WB_PORT_SHORE", [town[0], town[1], town[2] - 900]), 900, 60, 40)))
    index = 0
    while index < 12:
        outer, inner = points.get(f"WB_H{index}_DOOR_OUT"), points.get(f"WB_H{index}_DOOR_IN")
        if outer and inner:
            ax, az = outer[0] - inner[0], outer[2] - inner[2]
            d = math.hypot(ax, az) or 1.0
            ax, az = ax / d, az / d
            for side, tag in ((1, "a"), (-1, "b")):  # front z obu narożników
                out.append((f"house{index}{tag}", [outer[0] + ax * 620 + side * az * 620, outer[1] + 130, outer[2] + az * 620 - side * ax * 620], [inner[0] - ax * 250, inner[1] + 130, inner[2] - az * 250]))
            out.append((f"inside{index}", [inner[0], inner[1] + 60, inner[2]], [inner[0] - ax * 500, inner[1] - 20, inner[2] - az * 500]))
        top, low = points.get(f"WB_H{index}_S0B"), points.get(f"WB_H{index}_S0A")
        if top and low:
            out.append((f"stairs{index}", *towards(top, low, 40, 80, 0)))
        index += 1
    for name, point, look in (("crypt", "WB_CRYPT_HALL_C", "WB_CRYPT_SIDEA"), ("cave", "WB_CAVE_ROOM_A", "WB_CAVE_OUT"), ("ruin", "WB_RUIN_OUT", "WB_RUIN_LOW"), ("camp", "WB_CAMP_0", "WB_TOWN")):
        if point in points and look in points:
            out.append((name, *towards(points[point], points[look], 60 if name in ("crypt", "cave") else 700, 60)))
    shore = points.get("WB_PORT_SHORE")
    pier = next((points[f"WB_PORT_PIER_{n}"] for n in range(12, 0, -1) if f"WB_PORT_PIER_{n}" in points), None)
    if shore and pier:
        d = math.hypot(pier[0] - shore[0], pier[2] - shore[2]) or 1.0
        px, pz = (pier[2] - shore[2]) / d, -(pier[0] - shore[0]) / d
        out.append(("port", *towards(shore, pier, 500, 260)))
        out.append(("from_pier", *towards(pier, town, 0, 60, 200)))
        out.append(("shore", [shore[0] + px * 300, shore[1] + 120, shore[2] + pz * 300], [shore[0] + px * 2600, 0.0, shore[2] + pz * 2600]))
    roads = sorted(n for n in points if n.startswith("WB_ROAD_CRYPT"))
    if len(roads) > 2:
        a, b = points[roads[len(roads) // 2]], points[roads[len(roads) // 2 + 1]]
        out.append(("road", *towards(a, b, 300, 90)))
        out.append(("inland", [a[0], a[1] + 1400, a[2]], [0.0, 1500.0, 9000.0]))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=70)
    parser.add_argument("--houses", type=int, default=9)
    parser.add_argument("--lighting", default="mid")
    parser.add_argument("--only", default="", help="początki nazw ujęć po przecinku")
    parser.add_argument("--world", help="gotowy zapis WorldBuildera zamiast budowy")
    parser.add_argument("--recover", action="store_true", help="dokończ przerwany przebieg z odzyskanej sesji")
    parser.add_argument("--hour", type=int, default=12)
    a = parser.parse_args()
    out = ROOT / "build" / "app-look" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    result, program = {"seed": a.seed, "views": []}, Program()
    call = program.call
    try:
        if a.recover:
            print("odzyskano:", call("recover_session"))
            result["saved"] = call("save_world", name=f"look-{a.seed}-{out.name}")["path"]
        elif a.world:
            call("open_world", path=str(Path(a.world).resolve()))
        else:
            call("new_world", name=f"LOOK{a.seed}_{int(time.time())}")
            plan = call("wb_plan", spec={"type": "island", "seed": a.seed, "houses": a.houses})
            result["plan"] = {k: plan[k] for k in ("plan", "generator_version", "problems", "faces", "objects", "report")}
            print("plan:", plan["problems"] or "bez problemów", plan["report"].get("notes"))
            shutil.copyfile(call("wb_plan_view", plan=plan["plan"], name="look-map", size=480)["path"], out / "map.png")
            made = call("wb_apply", plan=plan["plan"], lighting=a.lighting)
            result["compiled"] = made["compiled"]
            result["check"] = call("wb_check", plan=plan["plan"])
            print("światło:", made["compiled"].get("light_repair"), "BSP:", made["compiled"]["bsp_repair"], "wb_check:", result["check"]["ok"])
            result["saved"] = call("save_world", name=f"look-{a.seed}-{out.name}")["path"]
        points = {w["name"]: w["position"] for w in call("list_waypoints", limit=1000)["waypoints"]}
        call("refresh_preview")
        call("engine_set_time", hour=a.hour, minute=0)
        for name, camera, target in views(points, result):
            if a.only and not name.startswith(tuple(a.only.split(","))):
                continue
            call("set_camera", position=[round(v, 1) for v in camera], target=[round(v, 1) for v in target])
            time.sleep(1.0)
            shutil.copyfile(call("screenshot", name="look")["path"], out / f"{name}.png")
            result["views"].append({"name": name, "camera": camera, "target": target})
    finally:
        (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        program.close()
    print(len(result["views"]), "klatek ->", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
