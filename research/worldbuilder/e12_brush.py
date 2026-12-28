#!/usr/bin/env python3
"""E12: ile trwa pociągnięcie pędzla, gdy warsztat ma indeks wierzchołków? Porównanie z obecnym SourceMesh.move_vertices na tych samych danych."""
import json
import math
import statistics
import sys
import time
from collections import defaultdict

from wb import terrain
from wb.client import ROOT

sys.path.insert(0, str(ROOT / "src" / "app"))
from zenbridge import geometry  # noqa: E402

CELL = 500.0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rows = []
    for n, cell in ((97, 500.0), (193, 250.0)):
        t = terrain.island(n, cell, 11, 15500.0, 5200.0)
        mesh = geometry.SourceMesh()
        for a, b, c, _ in terrain.triangles(t, 11):
            pts = (a, b, c) if geometry.facing_of((a, b, c))[1] > 0 else (c, b, a)
            mesh._new("G", pts, ((0, 0), (1, 0), (0, 1)))
        clock = time.perf_counter()
        index, grid = defaultdict(list), defaultdict(set)
        for f in mesh.faces.values():
            for p in f.points:
                index[p].append(f.id)
                grid[int(p[0] // CELL), int(p[2] // CELL)].add(p)
        built = time.perf_counter() - clock
        fast, undo = [], []
        for s in range(40):
            x, z, r = 40.0 * s, 25.0 * s, 1200.0
            clock = time.perf_counter()
            moved, before = {}, {}
            for i in range(int((x - r) // CELL), int((x + r) // CELL) + 1):
                for k in range(int((z - r) // CELL), int((z + r) // CELL) + 1):
                    for p in grid.get((i, k), ()):
                        d = math.hypot(p[0] - x, p[2] - z)
                        if d < r:
                            moved[p] = (p[0], p[1] + 15 * (1 - (d / r) ** 2) ** 2, p[2])
            for i in {i for p in moved for i in index[p]}:
                f = mesh.faces[i]
                before[i] = f
                mesh.faces[i] = geometry.Face(i, f.material, tuple(moved.get(p, p) for p in f.points), f.uv)
            for p, q in moved.items():
                index[q] = index.pop(p)
                g = grid[int(p[0] // CELL), int(p[2] // CELL)]
                g.discard(p)
                g.add(q)
            fast.append(time.perf_counter() - clock)
            undo.append(len(before))
        moves = [{"from": list(p), "to": [p[0], p[1] + 1, p[2]]} for p in list(moved.values())]
        clock = time.perf_counter()
        mesh.move_vertices(moves, 0.05)
        slow = time.perf_counter() - clock
        rows.append({"faces": len(mesh.faces), "index_build_ms": round(1000 * built), "stroke_ms_median": round(1000 * statistics.median(fast), 1), "stroke_ms_max": round(1000 * max(fast), 1),
                     "faces_per_stroke": round(statistics.median(undo)), "vertices": len(moves), "current_move_vertices_ms": round(1000 * slow)})
        print(json.dumps(rows[-1]), flush=True)
    out = ROOT / "build/worldbuilder/e12"
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
