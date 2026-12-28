#!/usr/bin/env python3
"""Budynek z jednego świata postawiony w drugim jedną rewizją, z obrotem, i sprawdzony wejściem postaci.

  python scripts/app/scenario_transplant.py <świat docelowy.ZEN> <świat źródłowy.ZEN> <SEKTOR> --near WB_CAMP_0 --yaw 35
Wynik i klatki: build/app-transplant/<znacznik>/. Tylko publiczne API i kopia testowa gry; pliki źródłowe się nie zmieniają.
"""
import argparse
import json
import math
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_worldbuilder import ROOT, Program  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("target", type=Path)
    ap.add_argument("source", type=Path)
    ap.add_argument("sector")
    ap.add_argument("--near", nargs="*", help="waypointy, przy których próbować postawić budynek; domyślnie wszystkie obozowiska")
    ap.add_argument("--occupied", default="WB_H0_H00A", help="waypoint w istniejącym budynku (próba odmowy)")
    ap.add_argument("--yaw", type=float, default=35.0)
    args = ap.parse_args()
    out = ROOT / "build" / "app-transplant" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    checks, data, started = [], {}, time.time()

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": str(detail)})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {str(detail)[:400]}", flush=True)
    zb = Program()

    def everything():
        found = []
        while True:
            page = zb.call("find_objects", limit=1000, offset=len(found))
            found += page["objects"]
            if not page["has_more"]:
                return found

    def shot(label, eye, target):
        zb.call("set_camera", position=eye, target=target)
        time.sleep(2.5)
        zb.call("screenshot", name="tp-warmup")
        time.sleep(0.6)
        shutil.copyfile(zb.call("screenshot", name="tp-" + label)["path"], out / f"{label}.png")
    try:
        zb.call("open_world", path=str(args.target.resolve()))
        nodes = {n["name"]: n["position"] for n in zb.call("waynet_export")["nodes"]}
        rooms, before, revision = {s["name"] for s in zb.call("bsp_summary")["sectors"]}, everything(), zb.call("status")["world"]["revision"]
        fragment = zb.call("wb_fragment", path=str(args.source.resolve()), sector=args.sector)
        data["fragment"] = fragment
        busy = nodes[args.occupied]
        check("occupied_place_is_refused", zb.refused("wb_transplant", fragment=fragment["fragment"], position=[busy[0], busy[2]]) == "place_occupied")
        check("refusal_changes_nothing", zb.call("status")["world"]["revision"] == revision)
        made = None
        for near in args.near or sorted(n for n in nodes if n.startswith("WB_CAMP_")):  # pierwsze miejsce, którego program nie odrzuci
            spot = nodes[near]
            try:
                made = zb.call("wb_transplant", fragment=fragment["fragment"], position=[spot[0], spot[2]], yaw=args.yaw)
                break
            except Exception as e:  # noqa: BLE001
                if getattr(e, "code", None) != "place_occupied":
                    raise
        check("free_place_found", made is not None, near)
        data["transplant"] = {k: v for k, v in made.items() if k != "warnings"}
        check("one_revision", made["revision"] == revision + 1, {k: made[k] for k in ("objects_added", "waypoints_added", "ground_moved_up_to", "in_the_way")})
        check("bsp_complete", made["compiled"]["bsp_repair"]["orphans"] == made["compiled"]["bsp_repair"]["repaired"], made["compiled"]["bsp_repair"])
        now = {s["name"] for s in zb.call("bsp_summary")["sectors"]}
        check("room_added_and_others_kept", now == rooms | {args.sector.upper()}, sorted(now ^ rooms))
        after = everything()
        added = Counter(o["type"] for o in after) - Counter(o["type"] for o in before)
        check("objects_added_by_class", dict(added) == fragment["objects"], dict(added))
        check("room_cannot_be_added_twice", zb.refused("wb_transplant", fragment=fragment["fragment"], position=[spot[0], spot[2]]) == "sector_exists")
        x, y, z = made["position"]
        holes, level = [], []
        for a in range(0, 360, 6):  # pierścień tuż za budynkiem i dalej: wszędzie widoczny grunt, bez dziur
            for r in (max(fragment["size"][0], fragment["size"][2]) / 2 * 1.5 + d for d in (40, 200, 500, 850)):
                px, pz = x + r * math.cos(math.radians(a)) + 0.7, z + r * math.sin(math.radians(a)) + 0.3
                hit = zb.call("raycast", origin=[px, y + 1500, pz], direction=[0, -1, 0])
                if not hit["hit"] or hit["front_face"] or hit["material"].startswith("ZB_SEA"):
                    holes.append([round(px), round(pz)])
                elif r < max(fragment["size"][0], fragment["size"][2]) / 2 * 1.5 + 100:
                    level.append(hit["point"][1] - y)
        check("ground_has_no_holes", not holes, holes[:5])
        check("ground_meets_the_building", max(abs(v) for v in sorted(level)[len(level) // 10: -len(level) // 10]) < 40, f"{min(level):.0f}..{max(level):.0f}")
        zb.call("geometry_open")
        portals = zb.call("geometry_faces", material=f"P:{args.sector.upper()}_", limit=50)["faces"]
        widest = max(portals, key=lambda f: max(p[1] for p in f["vertices"]) - min(p[1] for p in f["vertices"]))
        c = [sum(p[a] for p in widest["vertices"]) / len(widest["vertices"]) for a in range(3)]
        n, foot = widest["facing"], min(p[1] for p in widest["vertices"])
        inward = 1 if (x - c[0]) * n[0] + (z - c[2]) * n[2] > 0 else -1
        n = [v * inward for v in n]
        saved = zb.call("save_world", name=f"TRANSPLANT_{int(time.time())}")
        check("save_verified", saved["verified"], saved["path"])
        zb.call("refresh_preview")
        zb.call("engine_set_time", hour=12, minute=0)
        shot("outside", [c[0] - n[0] * 900 + n[2] * 350, y + 330, c[2] - n[2] * 900 - n[0] * 350], [x, y + 120, z])
        shot("far", [c[0] - n[0] * 2000 - n[2] * 900, y + 900, c[2] - n[2] * 2000 + n[0] * 900], [x, y + 80, z])
        shot("inside", [c[0] + n[0] * 60, foot + 175, c[2] + n[2] * 60], [c[0] + n[0] * 400, foot + 90, c[2] + n[2] * 400])
        zb.call("engine_world_time", frozen=False)
        a, b = [c[0] - n[0] * 330, y + 110, c[2] - n[2] * 330], [c[0] + n[0] * 170, foot + 95, c[2] + n[2] * 170]
        zb.call("engine_hero_teleport", position=a)
        time.sleep(2)
        zb.call("engine_hero_walk", position=b, turn_first=True)
        depth, end = -999, time.time() + 14
        while time.time() < end and depth < 60:
            time.sleep(0.4)
            pos = zb.call("engine_hero_position")["pos"]
            depth = (pos[0] - c[0]) * n[0] + (pos[2] - c[2]) * n[2]
        check("character_walks_in", depth >= 60 and abs(pos[1] - foot - 95) < 60, {"depth": round(depth), "height": round(pos[1] - foot)})
        zb.call("engine_world_time", frozen=True)
        zb.call("undo")
        check("one_undo_restores_the_world", {s["name"] for s in zb.call("bsp_summary")["sectors"]} == rooms and len(everything()) == len(before))
    finally:
        zb.close()
    failed = [c for c in checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"passed": not failed, "checks": checks, "data": data}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(checks) - len(failed)}/{len(checks)} sprawdzeń, {time.time() - started:.0f} s -> {out.relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
