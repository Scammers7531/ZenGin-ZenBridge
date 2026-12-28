"""Kompleks komórek: budynki, wnętrza i podziemia jako prostopadłościany na wspólnej, nieregularnej siatce.

Każda komórka jest bryłą, ziemią, powietrzem na zewnątrz albo wnętrzem nazwanego pomieszczenia (sektora). Ściany powstają na granicy
wnętrza i bryły, a portale na granicy dwóch różnych wnętrz, więc drzwi, okna, klatki schodowe i piwnice zamykają się z samej konstrukcji:
nie da się zapomnieć ościeża ani portalu.
"""
from collections import defaultdict

from .mesh import Mesh

EARTH, SOLID, OUTSIDE = "~", "#", ""
LINK = "!"  # styk z siatką z innego generatora (jaskinia): na tej granicy nie powstaje ani ściana, ani portal


class Cells:
    def __init__(self, ground=0.0):
        self.ground = ground
        self.ops = []  # (lo, hi, etykieta, materiał bryły)

    def solid(self, lo, hi, material=None):
        self.ops.append((tuple(lo), tuple(hi), SOLID, material))

    def room(self, lo, hi, name):
        self.ops.append((tuple(lo), tuple(hi), name, None))

    def opening(self, axis, at, thickness, lo, hi, front, back):
        """Otwór w ścianie prostopadłej do osi (0/1/2) zajmującej [at, at+thickness]; front: obszar po mniejszej współrzędnej, back: po większej.

        lo, hi: zakres na dwóch pozostałych osiach w kolejności osi. Podział w połowie grubości daje portal w ościeżu."""
        others = [a for a in range(3) if a != axis]
        middle = at + thickness / 2
        for a, b, name in ((at, middle, front), (middle, at + thickness, back)):
            p, q = [0.0] * 3, [0.0] * 3
            p[axis], q[axis] = a, b
            for j, o in enumerate(others):
                p[o], q[o] = lo[j], hi[j]
            self.ops.append((tuple(p), tuple(q), name, None))

    def stairs(self, lo, hi, direction, steps, material=None):
        """Bieg schodów wypełniający bryłę: direction '+x', '-x', '+z' albo '-z' wskazuje, w którą stronę się wznosi."""
        axis = 0 if direction[1] == "x" else 2
        run, rise = (hi[axis] - lo[axis]) / steps, (hi[1] - lo[1]) / steps
        for s in range(steps):
            a, b = list(lo), list(hi)
            b[1] = lo[1] + rise * (s + 1)
            if direction[0] == "+":
                a[axis] = lo[axis] + run * s
                b[axis] = lo[axis] + run * (s + 1)
            else:
                a[axis] = hi[axis] - run * (s + 1)
                b[axis] = hi[axis] - run * s
            self.solid(a, b, material)

    def build(self, style, scale=300.0):
        """style: {obszar: {floor, wall, ceiling}}, '' = elewacja (wall, floor = wierzch dachu, ceiling = spód). '*' to wartość domyślna."""
        axes = []
        for a in range(3):
            values = {round(op[side][a], 3) for op in self.ops for side in (0, 1)}
            if a == 1:
                values.add(round(self.ground, 3))
            line = sorted(values)
            axes.append([line[0] - 100.0] + line + [line[-1] + 100.0])
        where = [{v: i for i, v in enumerate(line)} for line in axes]
        nx, ny, nz = (len(line) - 1 for line in axes)
        label, material = {}, {}
        for lo, hi, name, mat in self.ops:
            i0, j0, k0 = (where[a][round(lo[a], 3)] for a in range(3))
            i1, j1, k1 = (where[a][round(hi[a], 3)] for a in range(3))
            for i in range(i0, i1):
                for j in range(j0, j1):
                    for k in range(k0, k1):
                        label[i, j, k] = name
                        material[i, j, k] = mat
        above = [axes[1][j] >= self.ground - 1e-6 for j in range(ny)]

        def get(i, j, k):
            found = label.get((i, j, k))
            if found is not None:
                return found
            return OUTSIDE if 0 <= j < ny and above[j] or j >= ny else EARTH
        planes, portals = defaultdict(set), defaultdict(set)
        for i in range(-1, nx):
            for j in range(-1, ny):
                for k in range(-1, nz):
                    here = get(i, j, k)
                    for axis, other in ((0, (i + 1, j, k)), (1, (i, j + 1, k)), (2, (i, j, k + 1))):
                        there = get(*other)
                        if here == there or LINK in (here, there):
                            continue
                        spot = (i, j, k)
                        cell = tuple(spot[a] for a in range(3) if a != axis)
                        coordinate = spot[axis] + 1
                        for empty, full, full_at, sign in ((here, there, other, -1), (there, here, spot, 1)):
                            if empty in (SOLID, EARTH) or full not in (SOLID, EARTH) or (empty == OUTSIDE and full == EARTH):
                                continue
                            part = "wall" if axis != 1 else ("floor" if sign > 0 else "ceiling")
                            chosen = material.get(full_at) or style.get(empty, style.get("*", {})).get(part) or style["*"][part]
                            planes[axis, coordinate, sign, chosen, empty].add(cell)
                        if here not in (SOLID, EARTH) and there not in (SOLID, EARTH):
                            portals[axis, coordinate, here, there].add(cell)
        mesh = Mesh()
        info = {"portals": [], "rooms": sorted({op[2] for op in self.ops if op[2] not in (SOLID, OUTSIDE, EARTH, LINK)})}

        def quad(axis, coordinate, rectangle):
            others = [a for a in range(3) if a != axis]
            (u0, v0, u1, v1) = rectangle
            points = []
            for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)):
                p = [0.0] * 3
                p[axis], p[others[0]], p[others[1]] = axes[axis][coordinate], axes[others[0]][u], axes[others[1]][v]
                points.append(tuple(p))
            return points
        for (axis, coordinate, sign, chosen, _), cells in sorted(planes.items(), key=str):
            facing = [0.0] * 3
            facing[axis] = float(sign)
            for rectangle in rectangles(cells):
                mesh.poly(chosen, quad(axis, coordinate, rectangle), facing, scale)
        for (axis, coordinate, a, b), cells in sorted(portals.items(), key=str):
            facing = [0.0] * 3
            facing[axis] = -1.0  # a leży po mniejszej współrzędnej i widzi portal od tej strony
            for rectangle in rectangles(cells):
                points = quad(axis, coordinate, rectangle)
                mesh.poly(f"P:{a}_{b}", points, facing)
                mesh.poly(f"P:{b}_{a}", points, [-c for c in facing])
                info["portals"].append({"between": [a, b], "vertices": points})
        return mesh, info


def rectangles(cells):
    """Zachłanny podział zbioru komórek 2D na prostokąty (u0, v0, u1, v1)."""
    left, out = set(cells), []
    while left:
        u, v = min(left)
        v1 = v
        while (u, v1 + 1) in left:
            v1 += 1
        u1 = u
        while all((u1 + 1, w) in left for w in range(v, v1 + 1)):
            u1 += 1
        for a in range(u, u1 + 1):
            for b in range(v, v1 + 1):
                left.discard((a, b))
        out.append((u, v, u1 + 1, v1 + 1))
    return out
