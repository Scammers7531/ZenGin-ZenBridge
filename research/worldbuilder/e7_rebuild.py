#!/usr/bin/env python3
"""E7: okno w istniejącym budynku OLDWORLD. Miejsce wybiera algorytm, wynik kompiluje oryginalny silnik.

  python research/worldbuilder/e7_rebuild.py
"""
import json
import math
import sys
import time

from e2_island import GAME, Run, shot
from wb import rebuild
from wb.client import ROOT, ApiError, ZenBridge
from pathlib import Path

WORLD = Path(GAME).parents[2] / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN"
WIDTH, HEIGHT = 100.0, 110.0


def find_places(zb, run, faces, index):
    walls = []
    for f in faces:
        if f["facing"] and abs(f["facing"][1]) < 0.02 and not f["material"].startswith(("P:", "GHOST")) and rebuild.area(f["vertices"]) > 12000:
            c = [sum(p[a] for p in f["vertices"]) / len(f["vertices"]) for a in range(3)]
            walls.append((f, c))
    sectors = []
    for i in range(0, len(walls), 1000):
        points = [[c[a] + f["facing"][a] * 45 for a in range(3)] for f, c in walls[i:i + 1000]]
        sectors += [e.get("sector") for e in zb.call("bsp_summary", locate=points)["locate"]]
    run.data["wall_faces"] = {"vertical": len(walls), "in_sectors": sum(1 for s in sectors if s)}
    found = []
    for (f, c), sector in zip(walls, sectors):
        if not sector:
            continue
        n = f["facing"]
        length = math.hypot(n[0], n[2])
        n = (n[0] / length, 0.0, n[2] / length)
        for dy in (0, 40, -40):
            centre = (c[0], c[1] + dy, c[2])
            wall = rebuild.measure_wall(index, centre, n, WIDTH, HEIGHT)
            if wall:
                found.append({"sector": sector, "centre": centre, "normal": n, "thickness": wall[0], "inner": index.faces[wall[1][0]]["material"], "outer": index.faces[wall[2][0]]["material"]})
                break
    if found:
        outside = zb.call("bsp_summary", locate=[[p["centre"][a] - p["normal"][a] * (p["thickness"] + 60) for a in range(3)] for p in found])["locate"]
        found = [p for p, e in zip(found, outside) if not e.get("sector")]
    good = []
    for p in found:  # wolna przestrzeń po obu stronach i podłoga w wygodnej odległości
        n, c = p["normal"], p["centre"]
        outer = [c[a] - n[a] * (p["thickness"] + 5) for a in range(3)]
        hit = zb.call("raycast", origin=outer, direction=[-v for v in n])
        room = zb.call("raycast", origin=[c[a] + n[a] * 5 for a in range(3)], direction=list(n))
        floor = zb.call("raycast", origin=[c[a] + n[a] * 60 for a in range(3)], direction=[0, -1, 0])
        if (not hit["hit"] or hit["distance"] > 500) and room["hit"] and room["distance"] > 250 and floor["hit"] and 100 < floor["distance"] < 220:
            good.append({**p, "view": hit.get("distance"), "room": room["distance"], "floor": floor["distance"]})
    good.sort(key=lambda p: (-min(p["room"], 700), p["centre"]))
    return found, good


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    run = Run("e7")
    with ZenBridge() as zb:
        try:
            zb.call("open_world", path=str(WORLD), discard=True)
            before = {s["name"]: s["portals"] for s in zb.call("bsp_summary")["sectors"]}
            zb.call("geometry_open")
            faces, offset = [], 0
            while True:
                page = zb.call("geometry_faces", limit=2000, offset=offset)
                faces += page["faces"]
                offset += len(page["faces"])
                if not page["has_more"]:
                    break
            run.step(f"{len(faces)} ścian w warsztacie")
            index = rebuild.Index(faces)
            found, good = find_places(zb, run, faces, index)
            run.data["candidates"] = {"solid_wall_between_sector_and_outside": len(found), "with_free_space": len(good), "sectors": sorted({p["sector"] for p in good})}
            run.check("algorithm_finds_places", len(good) > 0, run.data["candidates"])
            place = good[0]
            run.data["place"] = place
            c, n, t = place["centre"], place["normal"], place["thickness"]
            inside = [c[a] + n[a] * min(330, place["room"] - 60) for a in range(3)]
            outside = [c[a] - n[a] * 480 + (60 if a == 1 else 0) for a in range(3)]
            zb.call("refresh_preview")
            zb.call("engine_set_time", hour=12, minute=0)
            shot(run, zb, "1_inside_before", inside, list(c))
            shot(run, zb, "2_outside_before", outside, list(c))
            removed, pieces = rebuild.cut_opening(index, c, n, WIDTH, HEIGHT, t, place["sector"], place["inner"], place["outer"])
            zb.call("geometry_remove", ids=removed)
            new = [{"material": m, "vertices": [list(p) for p in pts], "uv": [list(q) for q in uv]} for m, pts, uv in pieces]
            zb.call("geometry_add_faces", faces=new)
            run.data["edit"] = {"removed": len(removed), "added": len(new)}
            valid = zb.call("geometry_validate")
            run.data["validate_errors"] = valid["errors"]

            def ray():
                """Pierwsza widzialna powierzchnia za ścianą: raycast offline trafia także w niewidzialne portale, więc idziemy dalej za nimi."""
                start = 50.0
                while True:
                    hit = zb.call("raycast", origin=[c[a] + n[a] * start for a in range(3)], direction=[-v for v in n])
                    if not hit["hit"] or not hit["material"].startswith("P:"):
                        return {**hit, "distance": 50 - start + hit["distance"] if hit["hit"] else math.inf}
                    start -= hit["distance"] + 0.5
            blocked = ray()
            run.step("kompilacja OLDWORLD z nowym oknem")
            report = zb.call("compile_geometry", lighting="low", timeout=5400)
            run.data["compile"] = {"seconds": report["seconds"], "compiled": {k: v for k, v in report["compiled"].items() if k != "sectors"}, "warnings": len(report["warnings"])}
            after = {s["name"]: s["portals"] for s in report["compiled"]["sectors"]}
            run.check("sectors_kept", set(after) == set(before), f"{len(after)}/{len(before)}")
            run.check("sector_has_more_portals", after.get(place["sector"], 0) > before[place["sector"]], f"{place['sector']}: {before[place['sector']]} -> {after.get(place['sector'])}")
            changed = sorted(s for s in before if after.get(s) != before[s] and s != place["sector"])
            run.data["other_sectors_with_changed_portals"] = {s: [before[s], after.get(s)] for s in changed}
            opened = ray()
            run.check("wall_is_open", blocked["distance"] < 52 and (not opened["hit"] or opened["distance"] > 60 + t), f"{blocked['distance']:.0f} -> {opened.get('distance')}")
            zb.call("refresh_preview")
            zb.call("engine_set_time", hour=12, minute=0)
            shot(run, zb, "3_inside_after", inside, list(c))
            shot(run, zb, "4_outside_after", outside, list(c))
            zb.call("undo")
            run.check("undo_closes_the_wall", ray()["distance"] < 52)
        except ApiError as e:
            run.check("scenario_completed", False, f"{e} {json.dumps(e.details, ensure_ascii=False)[:1500]}")
    return run.finish()


if __name__ == "__main__":
    _ = time
    _ = ROOT
    sys.exit(main())
