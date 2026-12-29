"""Jak przebudowano istniejącą mapę: porównanie świata z jego pierwowzorem ściana po ścianie, bez wskazywania różnic ręcznie.

Ściana jest ta sama, gdy ma te same wierzchołki (z tolerancją) i materiał albo leży na dawnej powierzchni (kompilator za każdym razem tnie ją inaczej); „przemalowana”, gdy zmienił się tylko materiał; „przemapowana”, gdy tylko UV.
Wynik to udziały powierzchni, materiały i skupiska zmian w kaflach, czyli statystyka technik, a nie geometria.
"""
import math
from array import array
from collections import Counter, defaultdict

from .architecture import shape
from .knowledge import split_material, stream

STEP = 2.0  # tolerancja położenia: zapis ASCII i ponowna kompilacja przesuwają wierzchołki o ułamki centymetra
TILE = 4000.0


def _key(points, offset=(0.0, 0.0, 0.0)):
    """Klucz ściany niezależny od kolejności wierzchołków i od podziału na trójkąty tylko w obrębie tej samej ściany."""
    return hash(tuple(sorted((round((p[0] + offset[0]) / STEP), round((p[1] + offset[1]) / STEP), round((p[2] + offset[2]) / STEP)) for p in points)))


class _Skin:
    """Trójkąty pierwowzoru w kubełkach 3D: czy punkt leży na powierzchni o tej samej płaszczyźnie."""

    def __init__(self, cell=700.0):
        self.cell, self.grid, self.data, self.kind = cell, {}, array("f"), array("H")

    def add(self, points, normal, number):
        w = normal[0] * points[0][0] + normal[1] * points[0][1] + normal[2] * points[0][2]
        c = self.cell
        for i in range(1, len(points) - 1):
            t = (points[0], points[i], points[i + 1])
            index = len(self.kind)
            for p in t:
                self.data.extend(p)
            self.data.extend((*normal, w))
            self.kind.append(number)
            lo, hi = [int(min(p[a] for p in t) // c) for a in range(3)], [int(max(p[a] for p in t) // c) for a in range(3)]
            if (hi[0] - lo[0] + 1) * (hi[1] - lo[1] + 1) * (hi[2] - lo[2] + 1) > 400:
                continue  # morze i niebo: szuka się ich po wierzchołkach
            for x in range(lo[0], hi[0] + 1):
                for y in range(lo[1], hi[1] + 1):
                    for z in range(lo[2], hi[2] + 1):
                        bucket = self.grid.get((x, y, z))
                        if bucket is None:
                            bucket = self.grid[x, y, z] = array("I")
                        bucket.append(index)

    def find(self, q, normal, wanted):
        """Numer materiału powierzchni pod punktem; najpierw taki sam jak wanted. None: nic tu nie było."""
        d, other = self.data, None
        for index in self.grid.get((int(q[0] // self.cell), int(q[1] // self.cell), int(q[2] // self.cell)), ()):
            ax, ay, az, bx, by, bz, cx, cy, cz, nx, ny, nz, w = d[13 * index:13 * index + 13]
            if nx * normal[0] + ny * normal[1] + nz * normal[2] < 0.995 or abs(nx * q[0] + ny * q[1] + nz * q[2] - w) > 3.0:
                continue
            inside, sign = True, 0
            for px, py, pz, rx, ry, rz in ((ax, ay, az, bx, by, bz), (bx, by, bz, cx, cy, cz), (cx, cy, cz, ax, ay, az)):
                ex, ey, ez, fx, fy, fz = rx - px, ry - py, rz - pz, q[0] - px, q[1] - py, q[2] - pz
                v = (ey * fz - ez * fy) * nx + (ez * fx - ex * fz) * ny + (ex * fy - ey * fx) * nz
                if abs(v) > 1.0:
                    if sign and (v > 0) != (sign > 0):
                        inside = False
                        break
                    sign = v
            if inside:
                if self.kind[index] == wanted:
                    return wanted
                other = self.kind[index]
        return other


def _corners(points):
    return [hash((round(p[0] / STEP), round(p[1] / STEP), round(p[2] / STEP))) for p in points]


def compare(base, made):
    """base, made: pliki OBJ. Zwraca słownik miar w m² i skupiska zmian."""
    known, vertices, base_area, names = {}, set(), 0.0, {}
    numbers = lambda name: names.setdefault(name, len(names))  # noqa: E731
    left, skin = Counter(), _Skin()
    for material, _, points, uv in stream(base):
        kind, _, name = split_material(material)
        area, normal = shape(points)
        if kind == "P" or not area:
            continue
        base_area += area
        skin.add(points, normal, numbers(name))
        left[name] += area
        known[_key(points)] = (numbers(name), round(area), hash(tuple(round(c, 2) for q in sorted(uv) for c in q)))
        vertices.update(_corners(points))
    total = same = painted = mapped = moved = new = 0.0
    paint, added, tiles, by_kind = Counter(), Counter(), defaultdict(lambda: [0.0, 0.0]), Counter()
    ids = list(names)
    for material, _, points, uv in stream(made):
        kind, _, name = split_material(material)
        area, normal = shape(points)
        if kind == "P" or not area:
            continue
        total += area
        tile = tiles[int(points[0][0] // TILE), int(points[0][2] // TILE)]
        tile[1] += area
        found = known.pop(_key(points), None)
        if found:
            old = ids[found[0]]
            left[old] -= area
            if old != name:
                painted += area
                paint[old, name] += area
            elif found[2] != hash(tuple(round(c, 2) for q in sorted(uv) for c in q)):
                mapped += area
            else:
                same += area
                continue
            tile[0] += area
            continue
        middle = [sum(p[i] for p in points) / len(points) for i in range(3)]
        old = skin.find(middle, normal, names.get(name, -1))
        if old is not None:  # ta sama powierzchnia, inaczej pocięta
            left[ids[old]] -= area
            if ids[old] == name:
                same += area
            else:
                painted += area
                paint[ids[old], name] += area
                tile[0] += area
            continue
        tile[0] += area
        touching = sum(c in vertices for c in _corners(points))
        if touching:  # doszyta do starej siatki albo stara ściana z przesuniętym wierzchołkiem
            moved += area
        else:
            new += area
        added[name] += area
        by_kind["wnętrza" if kind == "S" else "grunt" if normal[1] > 0.6 else "stok" if normal[1] > 0.25 else "ściany"] += area
    square = lambda v: round(v / 1e4)  # noqa: E731
    changed = sorted(((c / a, k) for k, (c, a) in tiles.items() if a > 4e6), reverse=True)
    share = [q[0] for q in changed]
    return {"base_m2": square(base_area), "world_m2": square(total), "kept_share": round(same / total, 3), "repainted_share": round(painted / total, 3), "remapped_share": round(mapped / total, 3),
            "stitched_share": round(moved / total, 3), "new_share": round(new / total, 3), "removed_m2": square(max(0.0, sum(v for v in left.values() if v > 0))),
            "repainted": [[a, b, square(v)] for (a, b), v in paint.most_common(25)], "added_materials": [[k, square(v)] for k, v in added.most_common(40)], "added_kind_m2": {k: square(v) for k, v in by_kind.items()},
            "new_materials": sorted((k for k in added if k not in names), key=lambda k: -added[k])[:40],
            "tiles": {"size_m": TILE / 100, "count": len(changed), "untouched": sum(s < 0.02 for s in share), "partly": sum(0.02 <= s < 0.6 for s in share), "rebuilt": sum(s >= 0.6 for s in share)}}


def objects(base, made, reach=30.0):
    """Obiekty dodane, usunięte i przesunięte; klucz: klasa, nazwa i model."""
    label = lambda o: (o["type"], (o.get("name") or "").upper(), (o.get("visual") or "").upper())  # noqa: E731
    where = defaultdict(list)
    for o in base:
        where[label(o)].append(o["position"])
    kept, moved, added = 0, 0, Counter()
    models = Counter()
    for o in made:
        spots = where.get(label(o))
        if not spots:
            added[o["type"]] += 1
            models[(o.get("visual") or "").upper()] += bool(o.get("visual"))
            continue
        near = min(range(len(spots)), key=lambda i: math.dist(spots[i], o["position"]))
        if math.dist(spots[near], o["position"]) <= reach:
            kept += 1
        else:
            moved += 1
        spots.pop(near)
    removed = Counter()
    for (kind, _, _), spots in where.items():
        removed[kind] += len(spots)
    return {"base": len(base), "world": len(made), "kept": kept, "moved": moved, "added": sum(added.values()), "added_types": added.most_common(12), "added_models": models.most_common(25), "removed_types": removed.most_common(12)}
