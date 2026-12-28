"""Jaskinia organiczna: pole odległości (kule, kapsuły, szum), siatka metodą naive surface nets, płaskie wejście łączone z prostokątnym otworem."""
import math

from .mesh import Mesh, clip, newell
from .noise import perlin


def capsule(p, a, b, ra, rb):
    ab = [b[i] - a[i] for i in range(3)]
    ap = [p[i] - a[i] for i in range(3)]
    l2 = sum(c * c for c in ab) or 1.0
    u = max(0.0, min(1.0, sum(ap[i] * ab[i] for i in range(3)) / l2))
    return math.sqrt(sum((ap[i] - u * ab[i]) ** 2 for i in range(3))) - (ra + (rb - ra) * u), a[1] + ab[1] * u


def smooth_min(a, b, k):
    h = max(0.0, min(1.0, 0.5 + 0.5 * (b - a) / k))
    return b + (a - b) * h - k * h * (1 - h)


class Cave:
    """tunnels: [(a, b, promień_a, promień_b)]. Punkty leżą na osi tunelu, a dno jest ścięte floor_drop poniżej osi, żeby dało się chodzić."""

    def __init__(self, tunnels, seed, roughness=45.0, floor_drop=110.0):
        self.tunnels, self.seed, self.rough, self.drop = tunnels, seed, roughness, floor_drop

    def value(self, x, y, z):
        """< 0: wnętrze jaskini."""
        d, near = 1e9, []
        for a, b, ra, rb in self.tunnels:
            q, level = capsule((x, y, z), a, b, ra, rb)
            d = smooth_min(d, q, 90.0) if d < 1e8 else q
            near.append((q, level))
        axis_y = self.level(near)
        s = self.seed
        d += self.rough * (perlin(s, x / 210 + y / 340, z / 210 - y / 290) + 0.5 * perlin(s + 9, x / 95 - y / 120, z / 95 + y / 130))
        floor = axis_y - self.drop + 10 * perlin(s + 5, x / 160, z / 160) - y
        return max(d, floor)

    @staticmethod
    def level(near):
        """Poziom osi zmieszany z pobliskich tuneli. Poziom samego najbliższego dawał w rozwidleniu uskok, na którym postać stawała (E2, ziarno 13)."""
        least = min(q for q, _ in near)
        weights = [math.exp(-(q - least) / 70.0) for q, _ in near]
        return sum(w * level for w, (_, level) in zip(weights, near)) / sum(weights)

    def surface(self, lo, hi, cell, floor_material, wall_material, scale=350.0):
        """Naive surface nets w pudle lo..hi: jeden wierzchołek na komórkę, czworokąt na każdą krawędź przecinającą powierzchnię."""
        n = [int(math.ceil((hi[a] - lo[a]) / cell)) + 1 for a in range(3)]
        nx, ny, nz = n
        values = [self.value(lo[0] + i * cell, lo[1] + j * cell, lo[2] + k * cell) for k in range(nz) for j in range(ny) for i in range(nx)]

        def at(i, j, k):
            return values[(k * ny + j) * nx + i]
        vertex = {}
        corner = [(i, j, k) for k in (0, 1) for j in (0, 1) for i in (0, 1)]
        edges = [(a, b) for a in range(8) for b in range(a + 1, 8) if sum(corner[a][q] != corner[b][q] for q in range(3)) == 1]
        for k in range(nz - 1):
            for j in range(ny - 1):
                for i in range(nx - 1):
                    v = [at(i + c[0], j + c[1], k + c[2]) for c in corner]
                    if min(v) >= 0 or max(v) < 0:
                        continue
                    total, count = [0.0, 0.0, 0.0], 0
                    for a, b in edges:
                        if (v[a] < 0) != (v[b] < 0):
                            u = v[a] / (v[a] - v[b])
                            for q in range(3):
                                total[q] += corner[a][q] + u * (corner[b][q] - corner[a][q])
                            count += 1
                    vertex[i, j, k] = tuple(lo[q] + cell * ((i, j, k)[q] + total[q] / count) for q in range(3))
        m = Mesh()
        for k in range(nz):
            for j in range(ny):
                for i in range(nx):
                    here = at(i, j, k) < 0
                    for axis, (di, dj, dk) in enumerate(((1, 0, 0), (0, 1, 0), (0, 0, 1))):
                        if i + di >= nx or j + dj >= ny or k + dk >= nz:
                            continue
                        there = at(i + di, j + dj, k + dk) < 0
                        if here == there:
                            continue
                        u, w = [((0, 1, 0), (0, 0, 1)), ((1, 0, 0), (0, 0, 1)), ((1, 0, 0), (0, 1, 0))][axis]
                        keys = [(i - a * u[0] - b * w[0], j - a * u[1] - b * w[1], k - a * u[2] - b * w[2]) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
                        if any(q not in vertex for q in keys):
                            continue
                        p = [vertex[q] for q in keys]
                        facing = [0.0, 0.0, 0.0]
                        facing[axis] = -1.0 if there is False else 1.0  # widoczna od środka jaskini
                        triangles = ((p[0], p[1], p[2]), (p[0], p[2], p[3])) if math.dist(p[0], p[2]) <= math.dist(p[1], p[3]) else ((p[0], p[1], p[3]), (p[1], p[2], p[3]))
                        for tri in triangles:
                            e = newell(tri)
                            size = math.sqrt(sum(c * c for c in e)) or 1.0
                            m.poly(floor_material if abs(e[1]) / size > 0.75 and facing[1] >= 0 and tri[0][1] < self.axis_at(tri[0]) else wall_material, list(tri), facing, scale)
        return m

    def axis_at(self, p):
        return self.level([capsule(p, a, b, ra, rb) for a, b, ra, rb in self.tunnels])


class Outcrop(Cave):
    """Skała widziana z zewnątrz, z przejściem wzdłuż Z: zasłania murowany portal jaskini. Bryła obejmuje prostopadłościan (±half, wysokość, 0..depth)."""

    FLAT = 0.6  # skała jest szersza niż wyższa

    def __init__(self, half, height, depth, gate, seed):
        self.radius = math.hypot(half, height / 2) + 75.0
        self.a, self.b = (0.0, height / 2, 110.0), (0.0, height / 2, depth - 40.0)
        self.gate, self.end, self.seed = gate, depth, seed

    def value(self, x, y, z):
        s = self.seed
        rock = capsule((x * self.FLAT, y, z), self.a, self.b, self.radius, self.radius * 1.12)[0]
        rock += 62 * perlin(s, x / 230 + y / 400, z / 230 - y / 300) + 30 * perlin(s + 3, x / 95 - y / 110, z / 95 + y / 120)
        # za portalem zaczyna się tunel: skała nie może wejść w jego światło (ściana w korytarzu zatrzymała postać, ziarno 37)
        passage = max(min(self.gate[0] - abs(x), self.gate[1] - y, self.end - z), min(300 - abs(x), 345 - y, z - self.end + 60))
        return -max(rock, passage)

    def axis_at(self, p):
        return -math.inf

    def shell(self, material, scale, cell=72.0):
        r = self.radius * 1.12 + 110
        w = r / self.FLAT
        return self.surface((-w, -130.0, self.a[2] - r), (w, self.a[1] + r, self.b[2] + r), cell, material, material, scale)


def open_mouth(mesh, z, rectangle, material, scale=350.0):
    """Ucina jaskinię płaszczyzną z = const (zostaje część z większym z) i zszywa brzeg z prostokątem (x0, y0, x1, y1) ścianą czołową.

    Prostokąt musi leżeć wewnątrz przekroju (inaczej powstaje szpara, przez którą widać niebo: E2). Zwraca (punkty brzegu, pętle, zapas)."""
    kept, rim = [], []
    for material_, points, uv in mesh.faces:
        part = clip(points, uv, (0.0, 0.0, -1.0, -z), keep_inside=True)
        if part:
            kept.append((material_, *part))
            edge = [p for p in part[0] if abs(p[2] - z) < 0.02]
            if len(edge) == 2:
                rim.append(edge)
    mesh.faces = kept
    x0, y0, x1, y1 = rectangle
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    key = lambda p: (round(p[0], 1), round(p[1], 1))  # noqa: E731
    follow = {}
    for a, b in rim:
        follow.setdefault(key(a), []).append(b)
        follow.setdefault(key(b), []).append(a)
    loops, seen = [], set()
    for start in list(follow):
        if start in seen:
            continue
        loop, current = [], start
        while current not in seen:
            seen.add(current)
            point = next(p for q in follow[current] for p in follow[key(q)] if key(p) == current)
            loop.append((point[0], point[1]))
            following = [key(q) for q in follow[current] if key(q) not in seen]
            if not following:
                break
            current = following[0]
        loops.append(loop)
    loop = max(loops, key=len)
    angle = lambda p: math.atan2(p[1] - cy, p[0] - cx)  # noqa: E731
    outer = sorted(loop, key=angle)
    inner = sorted([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], key=angle)
    i = j = 0
    while i < len(outer) or j < len(inner):  # scalanie dwóch pierścieni po kącie
        a, b = outer[i % len(outer)], inner[j % len(inner)]
        next_outer = angle(outer[(i + 1) % len(outer)]) + (2 * math.pi if i + 1 >= len(outer) else 0)
        next_inner = angle(inner[(j + 1) % len(inner)]) + (2 * math.pi if j + 1 >= len(inner) else 0)
        if j >= len(inner) or (i < len(outer) and next_outer <= next_inner):
            c = outer[(i + 1) % len(outer)]
            i += 1
        else:
            c = inner[(j + 1) % len(inner)]
            j += 1
        mesh.poly(material, [(a[0], a[1], z), (b[0], b[1], z), (c[0], c[1], z)], (0.0, 0.0, 1.0), scale)
    return len(outer), len(loops), rectangle_margin(loop, rectangle)


def rectangle_margin(loop, rectangle):
    """Najmniejsza odległość prostokąta od brzegu przekroju; ujemna, gdy któryś punkt prostokąta wystaje na zewnątrz."""
    x0, y0, x1, y1 = rectangle
    around = [(x0 + (x1 - x0) * u, y) for u in (0, .25, .5, .75, 1) for y in (y0, y1)] + [(x, y0 + (y1 - y0) * u) for u in (.25, .5, .75) for x in (x0, x1)]
    least = math.inf
    for x, y in around:
        inside, near = False, math.inf
        for (ax, ay), (bx, by) in zip(loop, loop[1:] + loop[:1]):
            if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx - ax):
                inside = not inside
            l2 = (bx - ax) ** 2 + (by - ay) ** 2 or 1.0
            u = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / l2))
            near = min(near, math.hypot(x - ax - u * (bx - ax), y - ay - u * (by - ay)))
        least = min(least, near if inside else -near)
    return least
