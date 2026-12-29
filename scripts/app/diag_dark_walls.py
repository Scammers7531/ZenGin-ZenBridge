#!/usr/bin/env python3
"""Ściany z popsutym światłem: czy sąsiednie kawałki tego samego muru mają podobną jasność? (E29, E32)

Mur jest płaski i ma jeden materiał, więc jego światło zmienia się płynnie. Gdy dwa stykające się wielokąty w tej samej płaszczyźnie różnią się
na wspólnej krawędzi wielokrotnie, silnik źle policzył mapę jednego z nich. Skrypt czyta zapisany świat bez gry.

  python scripts/app/diag_dark_walls.py <świat.ZEN> [...]
"""
import json
import math
import struct
import sys
from collections import defaultdict
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2] / "src" / "app")]
import lightmap_reader  # noqa: E402
from zenbridge import bsptree  # noqa: E402

RATIO, FLOOR = 2.5, 14.0  # ile razy jaśniejszy musi być sąsiad i od jakiej jasności (0..255) liczy się różnica


def measure(path):
    world, f = lightmap_reader.read(path), bsptree._File(path)
    data, count = f.data, f.polygon_count()
    points, p, polygons = f.polygons(set(range(count))), f.chunks[bsptree.POLYGONS][0] + 4, []
    for i in range(count):
        material, number = struct.unpack_from("<Hh", data, p)
        polygons.append((material, number, struct.unpack_from("<4f", data, p + 4)))
        p += 24 + 8 * data[p + 23]

    def bright(number, q):
        m = world["maps"][number]
        v, t = struct.unpack("<9f", bytes.fromhex(m["vectors"])), world["textures"][m["texture"]]
        d = [q[a] - v[a] for a in range(3)]
        x = int(min(max(sum(d[a] * v[3 + a] for a in range(3)) * t["width"], 0), t["width"] - 1))
        y = int(min(max(sum(d[a] * v[6 + a] for a in range(3)) * t["height"], 0), t["height"] - 1))
        c, = struct.unpack_from("<H", data, t["levels"][0]["offset"] + 2 * (y * t["width"] + x))
        return 0.3 * (c >> 11) * 255 / 31 + 0.59 * (c >> 5 & 63) * 255 / 63 + 0.11 * (c & 31) * 255 / 31

    def area(q):
        x = y = z = 0.0
        for a, b in zip(q, q[1:] + q[:1]):
            x += (a[1] - b[1]) * (a[2] + b[2])
            y += (a[2] - b[2]) * (a[0] + b[0])
            z += (a[0] - b[0]) * (a[1] + b[1])
        return math.sqrt(x * x + y * y + z * z) / 2e4
    edges, lit = defaultdict(list), 0.0
    key = lambda q: tuple(round(c) for c in q)  # noqa: E731
    for i, (material, number, plane) in enumerate(polygons):
        if number < 0:
            continue
        lit += area(points[i])
        for a, b in zip(points[i], points[i][1:] + points[i][:1]):
            edges[tuple(sorted((key(a), key(b))))].append(i)
    bad, pairs = set(), 0
    for (a, b), users in edges.items():
        for n, i in enumerate(users):
            for j in users[n + 1:]:
                if polygons[i][0] != polygons[j][0] or sum(x * y for x, y in zip(polygons[i][2][1:], polygons[j][2][1:])) < 0.99 or polygons[i][1] == polygons[j][1]:
                    continue
                pairs += 1
                worst = 1.0
                for u in (0.25, 0.5, 0.75):
                    q = [a[k] + (b[k] - a[k]) * u for k in range(3)]
                    x, y = bright(polygons[i][1], q), bright(polygons[j][1], q)
                    if max(x, y) >= FLOOR:
                        worst = max(worst, max(x, y) / max(min(x, y), 1.0))
                        darker = i if x < y else j
                if worst > RATIO:
                    bad.add(darker)
    by_map = {polygons[i][1] for i in bad}
    wrong = sum(area(points[i]) for i, q in enumerate(polygons) if q[1] in by_map)
    return {"world": Path(path).name, "lit_m2": round(lit), "seams_checked": pairs, "bad_polygons": len(bad), "bad_maps": len(by_map), "bad_m2": round(wrong, 1), "bad_share": round(wrong / lit, 4) if lit else 0.0,
            "examples": [[round(c) for c in points[i][0]] for i in sorted(bad, key=lambda i: -area(points[i]))[:5]]}


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(json.dumps(measure(name), ensure_ascii=False))
