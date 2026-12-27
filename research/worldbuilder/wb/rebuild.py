"""Przebudowa istniejącej geometrii: wyszukanie ściany między pomieszczeniem a zewnętrzem i wycięcie otworu z ościeżem oraz portalem.

Skompilowana siatka jest pocięta przez BSP, więc ściana to zbiór współpłaszczyznowych kawałków, a nie jedna ściana. Dlatego warunkiem
jest pełne pokrycie prostokąta otworu po obu stronach muru i brak innej geometrii w środku (belki, schody).
"""
import math
from collections import defaultdict

from .mesh import Mesh, clip, newell, subtract_prism


def area(points):
    return math.sqrt(sum(c * c for c in newell(points))) / 2


class Index:
    """Ściany w kubełkach przestrzennych. faces: [{id, material, vertices, uv, facing}] z geometry_faces."""

    def __init__(self, faces, cell=400.0):
        self.cell, self.grid, self.faces = cell, defaultdict(list), faces
        for n, f in enumerate(faces):
            lo = [min(p[a] for p in f["vertices"]) for a in range(3)]
            hi = [max(p[a] for p in f["vertices"]) for a in range(3)]
            if max(hi[a] - lo[a] for a in range(3)) > 40 * cell:
                continue  # niebo, woda i zasłony: nie są murem
            for i in range(int(lo[0] // cell), int(hi[0] // cell) + 1):
                for j in range(int(lo[1] // cell), int(hi[1] // cell) + 1):
                    for k in range(int(lo[2] // cell), int(hi[2] // cell) + 1):
                        self.grid[i, j, k].append(n)

    def near(self, point, reach):
        c = self.cell
        out = set()
        for i in range(int((point[0] - reach) // c), int((point[0] + reach) // c) + 1):
            for j in range(int((point[1] - reach) // c), int((point[1] + reach) // c) + 1):
                for k in range(int((point[2] - reach) // c), int((point[2] + reach) // c) + 1):
                    out.update(self.grid.get((i, j, k), ()))
        return out


def prism(centre, normal, width, height, before, behind):
    """Płaszczyzny graniastosłupa otworu: od `before` przed płaszczyzną ściany do `behind` za nią."""
    side = (normal[2], 0.0, -normal[0])
    d = lambda v: sum(v[a] * centre[a] for a in range(3))  # noqa: E731
    neg = lambda v: tuple(-c for c in v)  # noqa: E731
    up = (0.0, 1.0, 0.0)
    return [(*side, d(side) + width / 2), (*neg(side), -d(side) + width / 2), (*up, d(up) + height / 2), (*neg(up), -d(up) + height / 2),
            (*normal, d(normal) + before), (*neg(normal), -d(normal) + behind)]


def inside_area(face, planes):
    rest = (face["vertices"], face["uv"])
    for plane in planes:
        rest = clip(*rest, plane, keep_inside=True)
        if rest is None:
            return 0.0
    return area(rest[0])


def measure_wall(index, centre, normal, width, height, thickest=130.0):
    """Czy w tym miejscu jest pełny mur? Zwraca (grubość, numery ścian wewnętrznych, numery zewnętrznych) albo None."""
    planes = prism(centre, normal, width + 30, height + 30, 3.0, thickest)
    want = (width + 30) * (height + 30)
    inner, layers = [], defaultdict(list)
    for n in index.near(centre, max(width, height) + thickest):
        f = index.faces[n]
        part = inside_area(f, planes)
        if part < 1.0 or f["facing"] is None:
            if part >= 1.0:
                return None
            continue
        facing = sum(f["facing"][a] * normal[a] for a in range(3))
        depth = [sum((centre[a] - p[a]) * normal[a] for a in range(3)) for p in f["vertices"]]
        if facing > 0.99 and max(abs(d) for d in depth) < 1.5:
            inner.append((n, part))
        elif facing < -0.99 and max(depth) - min(depth) < 1.5:
            layers[round(sum(depth) / len(depth))].append((n, part))
        else:
            return None  # coś innego wchodzi w mur
    if abs(sum(a for _, a in inner) - want) > 0.02 * want or not layers:
        return None
    thickness = min(layers)
    joined = [q for t, items in layers.items() if abs(t - thickness) <= 1 for q in items]
    if thickness < 12 or abs(sum(a for _, a in joined) - want) > 0.02 * want:
        return None
    return float(thickness), [n for n, _ in inner], [n for n, _ in joined]


def cut_opening(index, centre, normal, width, height, thickness, sector, inner_material, outer_material):
    """Zwraca (id ścian do usunięcia, nowe ściany [materiał, punkty, uv, facing]) dla otworu z ościeżem i parą portali w połowie muru."""
    planes = prism(centre, normal, width, height, 3.0, thickness + 3.0)
    removed, m = [], Mesh()
    for n in index.near(centre, max(width, height) + thickness + 50):
        f = index.faces[n]
        if inside_area(f, planes) < 1e-3:
            continue
        piece = Mesh()
        piece.faces = [(f["material"], [tuple(p) for p in f["vertices"]], [tuple(t) for t in f["uv"]])]
        if subtract_prism(piece, planes):
            removed.append(f["id"])
            m.faces += piece.faces
    side, up = (normal[2], 0.0, -normal[0]), (0.0, 1.0, 0.0)

    def corner(s, h, depth):
        return tuple(centre[a] + side[a] * s * width / 2 + up[a] * h * height / 2 - normal[a] * depth for a in range(3))
    half = thickness / 2
    for material, a, b in ((inner_material, 0.0, half), (outer_material, half, thickness)):
        for (s0, h0), (s1, h1), facing in (((-1, -1), (-1, 1), side), ((1, -1), (1, 1), tuple(-c for c in side)), ((-1, -1), (1, -1), up), ((-1, 1), (1, 1), (0.0, -1.0, 0.0))):
            m.poly(material, [corner(s0, h0, a), corner(s1, h1, a), corner(s1, h1, b), corner(s0, h0, b)], facing, 250.0)
    middle = [corner(s, h, half) for s, h in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    m.poly(f"P:{sector}_", middle, normal)
    m.poly(f"P:_{sector}", middle, tuple(-c for c in normal))
    return removed, m.faces
