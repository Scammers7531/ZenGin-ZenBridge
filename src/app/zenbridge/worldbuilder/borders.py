"""Przejścia materiałów tak, jak robią je oryginalne światy: wąski pas z osobną teksturą między dwoma materiałami.

Pomiar w NEWWORLD, OLDWORLD i ADDONWORLD (EXPERIMENTS, E14): tekstura przejściowa ma jeden materiał na górnym brzegu, a drugi na dolnym.
V biegnie w poprzek pasa dokładnie raz, U wzdłuż granicy. Granica jest tu gładką izolinią pola, a nie krawędzią trójkątów terenu,
więc trójkąty są przecinane: raz na granicy i raz na drugim brzegu pasa.
"""
import math


class Contour:
    """Granica f = 0 pola w węzłach siatki terenu, ze znakowaną odległością i długością wzdłuż linii."""

    def __init__(self, t, f, cell=700.0, smooth=1):
        self.t, self.f = t, clean(t.n, blur(t.n, f, smooth))
        self.cell, self.grid, self.segments = cell, {}, []
        for line in self._lines():
            line, s = chaikin(chaikin(line)), 0.0
            for a, b in zip(line, line[1:]):
                length = math.dist(a, b)
                if length < 1e-6:
                    continue
                index = len(self.segments)
                self.segments.append((a[0], a[1], (b[0] - a[0]) / length, (b[1] - a[1]) / length, length, s))
                s += length
                for i in range(int(min(a[0], b[0]) // cell), int(max(a[0], b[0]) // cell) + 1):
                    for k in range(int(min(a[1], b[1]) // cell), int(max(a[1], b[1]) // cell) + 1):
                        self.grid.setdefault((i, k), []).append(index)

    def _lines(self):
        """Łamane z metody maszerujących kwadratów; dodatnia strona zawsze po lewej."""
        t, n, f = self.t, self.t.n, self.f
        follow = {}

        def cross(a, b):
            u = f[a] / (f[a] - f[b])
            ax, az = t.world(a % n, a // n)
            bx, bz = t.world(b % n, b // n)
            return ((min(a, b), max(a, b)), (ax + u * (bx - ax), az + u * (bz - az)))
        for k in range(n - 1):
            for i in range(n - 1):
                p = k * n + i
                ring = (p, p + 1, p + n + 1, p + n)
                cuts = [(cross(a, b), f[a] >= 0) for a, b in zip(ring, ring[1:] + ring[:1]) if (f[a] >= 0) != (f[b] >= 0)]
                leaving = [c for c, positive in cuts if positive]
                entering = [c for c, positive in cuts if not positive]
                for (ka, pa), (kb, pb) in zip(leaving, entering):  # od wyjścia z dodatniej strony do powrotu
                    follow[ka] = (pa, kb, pb)
        starts = set(follow) - {v[1] for v in follow.values()}
        lines = []
        while follow:
            key = starts.pop() if starts else next(iter(follow))
            if key not in follow:
                continue
            line = [follow[key][0]]
            while key in follow:
                _, key_next, point = follow.pop(key)
                line.append(point)
                key = key_next
            lines.append(line)
        return lines

    def nearest(self, x, z, reach=2):
        """(odległość, numer odcinka) albo (duża liczba, None)."""
        i, k, near, found = int(x // self.cell), int(z // self.cell), 1e18, None
        for ring in range(reach + 1):
            for a in range(-ring, ring + 1):
                for b in range(-ring, ring + 1):
                    if max(abs(a), abs(b)) != ring:
                        continue
                    for q in self.grid.get((i + a, k + b), ()):
                        ax, az, tx, tz, length, _ = self.segments[q]
                        px, pz = x - ax, z - az
                        u = px * tx + pz * tz
                        if u > 0.0:
                            u = min(u, length)
                            px, pz = px - u * tx, pz - u * tz
                        d = px * px + pz * pz
                        if d < near:
                            near, found = d, q
            if found is not None and near < (ring * self.cell) ** 2:
                break
        return (math.sqrt(near) if found is not None else 1e9), found

    def signed(self, x, z):
        """Odległość od granicy; dodatnia po stronie f >= 0. Dalej niż zasięg siatki: ±FAR."""
        d, q = self.nearest(x, z)
        value = sample(self.t, self.f, x, z)
        if q is None:
            return FAR if value >= 0 else -FAR
        if d < 90.0:  # tuż przy linii o stronie decyduje sama linia, bo jest gładsza niż pole
            ax, az, tx, tz, _, _ = self.segments[q]
            return d if (x - ax) * -tz + (z - az) * tx >= 0 else -d
        return d if value >= 0 else -d

    def along(self, points):
        """U dla wierzchołków jednej ściany: długość łuku najbliższego odcinka i rzut na jego kierunek (bez skoków wewnątrz ściany)."""
        cx, cz = sum(p[0] for p in points) / len(points), sum(p[2] for p in points) / len(points)
        _, q = self.nearest(cx, cz)
        if q is None:
            return [p[0] for p in points]
        ax, az, tx, tz, _, s = self.segments[q]
        return [s + (p[0] - ax) * tx + (p[2] - az) * tz for p in points]


FAR = 1e5


def sample(t, f, x, z):
    fx, fz = (x + t.half) / t.cell, (z + t.half) / t.cell
    n = t.n
    i, k = min(max(math.floor(fx), 0), n - 2), min(max(math.floor(fz), 0), n - 2)
    u, v = min(max(fx - i, 0.0), 1.0), min(max(fz - k, 0.0), 1.0)
    p = k * n + i
    return (f[p] * (1 - u) + f[p + 1] * u) * (1 - v) + (f[p + n] * (1 - u) + f[p + n + 1] * u) * v


def blur(n, f, times):
    for _ in range(times):
        g = f[:]
        for k in range(1, n - 1):
            for i in range(1, n - 1):
                p = k * n + i
                g[p] = (4 * f[p] + f[p - 1] + f[p + 1] + f[p - n] + f[p + n]) / 8
        f = g
    return f


def clean(n, f, least=5):
    """Usuwa plamki mniejsze niż `least` węzłów po obu stronach granicy: jednooczkowe wysepki wyglądają jak błąd, a nie jak natura."""
    f, seen = f[:], [False] * (n * n)
    for start in range(n * n):
        if seen[start]:
            continue
        side, patch, stack = f[start] >= 0, [], [start]
        seen[start] = True
        while stack:
            p = stack.pop()
            patch.append(p)
            i, k = p % n, p // n
            for q, inside in ((p - 1, i > 0), (p + 1, i < n - 1), (p - n, k > 0), (p + n, k < n - 1)):
                if inside and not seen[q] and (f[q] >= 0) == side:
                    seen[q] = True
                    stack.append(q)
        if len(patch) < least:
            for p in patch:
                f[p] = -1e-3 if side else 1e-3
    return f


def chaikin(line):
    if len(line) < 3:
        return line
    closed = math.dist(line[0], line[-1]) < 1e-6
    out = [] if closed else [line[0]]
    for a, b in zip(line, line[1:]):
        out += [(a[0] * .75 + b[0] * .25, a[1] * .75 + b[1] * .25), (a[0] * .25 + b[0] * .75, a[1] * .25 + b[1] * .75)]
    return out + [out[0]] if closed else out + [line[-1]]


SNAP = 1.0  # granica bliżej wierzchołka niż tyle przechodzi dokładnie przez niego; inaczej cięcie zostawia trójkąty o boku milimetra, które kompilator gubi (E35)


def split(polygon, index, level):
    """(część z wartością < level, część >= level); wierzchołek to krotka (x, y, z, wartości...), interpolowana w całości."""
    side = [0.0 if abs(p[index] - level) < SNAP else p[index] - level for p in polygon]  # zależy tylko od wierzchołka, więc sąsiednie trójkąty robią to samo
    if min(side) >= 0:
        return None, polygon
    if max(side) <= 0:
        return polygon, None
    low, high = [], []
    n = len(side)
    for k, (a, sa, b, sb) in enumerate(zip(polygon, side, polygon[1:] + polygon[:1], side[1:] + side[:1])):
        # wierzchołek na samej granicy należy do stron, z którymi sąsiaduje; gdy leży ich kilka obok siebie, wspólny jest tylko jeden, inaczej części nachodzą na siebie
        beside = [sa] if sa else [next(side[(k + step * j) % n] for j in range(1, n) if side[(k + step * j) % n]) for step in (1, -1)]
        if max(beside) > 0:
            high.append(a)
        if max(beside) < 0 or sa < 0 or not sa and min(side[k - 1], sb) < 0:
            low.append(a)
        if sa * sb < 0:
            if sa < sb:  # ten sam punkt z obu stron krawędzi, bit w bit, więc sąsiednie trójkąty się nie rozchodzą
                u = sa / (sa - sb)
                c = tuple(p + u * (q - p) for p, q in zip(a, b))
            else:
                u = sb / (sb - sa)
                c = tuple(p + u * (q - p) for p, q in zip(b, a))
            low.append(c)
            high.append(c)
    return (low if len(low) > 2 else None), (high if len(high) > 2 else None)
