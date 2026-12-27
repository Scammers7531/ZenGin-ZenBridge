#!/usr/bin/env python3
"""E11-E13 bez kompilacji: automatyczny WayNet, opóźnienia przyszłych pędzli i porównywanie siatek.

  python research/worldbuilder/e11_offline.py <świat z E2>
"""
import json
import math
import statistics
import sys
import time
from collections import defaultdict

from e2_island import Run
from wb import diff, terrain
from wb.client import ApiError, ZenBridge
from wb.mesh import Mesh


def components(points, edges):
    near, seen, sizes = defaultdict(set), set(), []
    for a, b in edges:
        near[a].add(b)
        near[b].add(a)
    for p in points:
        if p not in seen:
            stack, size = [p], 0
            seen.add(p)
            while stack:
                q = stack.pop()
                size += 1
                for r in near[q] - seen:
                    seen.add(r)
                    stack.append(r)
            sizes.append(size)
    return sorted(sizes, reverse=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    run = Run("e11")
    with ZenBridge() as zb:
        try:
            zb.call("open_world", path=sys.argv[1])
            net = zb.call("waynet_export")
            own = components([n["name"] for n in net["nodes"]], [(e["a"], e["b"]) for e in net["edges"]])
            run.check("generated_waynet_is_one_component", len(own) == 1, own[:5])
            town = next(n for n in net["nodes"] if n["name"] == "WB_TOWN")["position"]
            area = {"min": [town[0] - 3000, town[2] - 3000], "max": [town[0] + 3000, town[2] + 3000]}
            clock = time.perf_counter()
            s = zb.call("suggest_waypoints", area=area, spacing=500, cell=100, max_points=500)
            seconds = time.perf_counter() - clock
            run.data["suggest"] = {"seconds": round(seconds, 1), "keys": sorted(s), "points": len(s.get("waypoints") or s.get("points") or []), "edges": len(s.get("edges") or []), "sample": json.dumps(s, ensure_ascii=False)[:900]}
            clock = time.perf_counter()
            nav = zb.call("navigation_analysis", area=area, cell=100, limit=5)
            run.data["navigation"] = {"seconds": round(time.perf_counter() - clock, 1), "reply": json.dumps(nav, ensure_ascii=False)[:1500]}
            clock = time.perf_counter()
            rules = zb.call("diagnose_world", limit=50)
            run.data["diagnose"] = {"seconds": round(time.perf_counter() - clock, 1), "reply": json.dumps(rules, ensure_ascii=False)[:1800]}

            run.step("opóźnienia pędzla: odczyt punktu i edycja warsztatu")
            zb.call("geometry_open")
            total = zb.call("geometry_status")["faces"]
            rays, moves = [], []
            for i in range(20):
                clock = time.perf_counter()
                hit = zb.call("raycast", origin=[town[0] + 40 * i, 5000, town[2] + 37 * i], direction=[0, -1, 0])
                rays.append(time.perf_counter() - clock)
            box = [town[0] - 900, -500, town[2] - 900], [town[0] + 900, 3000, town[2] + 900]
            for i in range(6):  # jedno pociągnięcie: odczyt ścian w kole pędzla i przesunięcie ich wierzchołków
                clock = time.perf_counter()
                faces = zb.call("geometry_faces", box_min=box[0], box_max=box[1], limit=2000)["faces"]
                verts = {tuple(p) for f in faces if not f["material"].startswith("P:") and len(f["vertices"]) == 3 and f["facing"][1] > 0.7 for p in f["vertices"]}
                step = [{"from": list(p), "to": [p[0], p[1] + 2 * max(0.0, 1 - math.hypot(p[0] - town[0], p[2] - town[2]) / 900), p[2]]} for p in list(verts)[:60]]
                try:
                    zb.call("geometry_move_vertices", moves=step, tolerance=0.05)
                except ApiError as e:
                    run.data["move_error"] = str(e)[:300]
                moves.append(time.perf_counter() - clock)
            run.data["brush"] = {"workshop_faces": total, "raycast_ms": round(1000 * statistics.median(rays), 1), "stroke_ms": round(1000 * statistics.median(moves)), "vertices": len(step), "last_hit": hit.get("material")}
        except ApiError as e:
            run.check("scenario_completed", False, f"{e} {json.dumps(e.details, ensure_ascii=False)[:900]}")

    run.step("porównanie i selektywne przywracanie siatek")

    def make(bump):
        t = terrain.island(65, 500, 11, 11000, 4000)
        for x, z, h in bump:
            i, k = t.node(x, z)
            t.h[k * t.n + i] += h
        m = Mesh()
        for a, b, c, _ in terrain.triangles(t, 11):
            m.poly("G", [a, b, c], (0, 1, 0))
        return m.faces
    a, b = make([]), make([(2000, 2000, 300), (-5000, 1000, 250)])
    clock = time.perf_counter()
    changes = diff.compare(a, b)
    took = time.perf_counter() - clock
    first = [t for t in changes if t[0] >= 0]
    mixed = diff.restore(b, changes, first)
    left = diff.compare(a, mixed)
    run.check("diff_finds_only_touched_tiles", 0 < len(changes) <= 8, f"{len(changes)} kafli z {len({diff.tile(f, 2000.0) for f in a})}, {took:.2f} s na {len(a)} ścian")
    run.check("selective_restore", left and all(t[0] < 0 for t in left) and not diff.compare(a, diff.restore(b, changes, list(changes))), f"zostało {len(left)} kafli")
    return run.finish()


if __name__ == "__main__":
    sys.exit(main())
