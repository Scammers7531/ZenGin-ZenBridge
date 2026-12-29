"""Teren: pole wysokości (wyspa, góry, klify, rzeka, droga, plaże), erozja, klasyfikacja materiałów i siatka z otworami.

Siatka jest regularna z przesunięciem wierzchołków (jitter), a trójkąty dzielą się tam, gdzie teren się załamuje, dlatego
wynik nie wygląda jak szachownica. Wszystko liczy się lokalnie i deterministycznie.
"""
import heapq
import math

from .noise import fbm, perlin, ridged, smoothstep, unit


class Height:
    """Pole wysokości n x n węzłów co cell jednostek, środek w (0, 0). Poziom morza = 0."""

    def __init__(self, n, cell):
        self.n, self.cell = n, cell
        self.h = [0.0] * (n * n)
        self.flags = {}  # (i, k) -> materiał wymuszony (droga, plac, koryto)
        self.half = (n - 1) * cell / 2

    def at(self, i, k):
        n = self.n
        return self.h[min(max(k, 0), n - 1) * n + min(max(i, 0), n - 1)]

    def sample(self, x, z):
        fx, fz = (x + self.half) / self.cell, (z + self.half) / self.cell
        i, k = math.floor(fx), math.floor(fz)
        u, v = fx - i, fz - k
        a = self.at(i, k) * (1 - u) + self.at(i + 1, k) * u
        b = self.at(i, k + 1) * (1 - u) + self.at(i + 1, k + 1) * u
        return a * (1 - v) + b * v

    def slope(self, i, k):
        dx = (self.at(i + 1, k) - self.at(i - 1, k)) / (2 * self.cell)
        dz = (self.at(i, k + 1) - self.at(i, k - 1)) / (2 * self.cell)
        return math.degrees(math.atan(math.hypot(dx, dz)))

    def node(self, x, z):
        return round((x + self.half) / self.cell), round((z + self.half) / self.cell)

    def world(self, i, k):
        return i * self.cell - self.half, k * self.cell - self.half


def island(n, cell, seed, radius, peak, sea_floor=-1200.0):
    """Wyspa o nieregularnym brzegu: plaże od południa, góry na północy, klif na zachodzie."""
    t = Height(n, cell)
    bays = []  # zatoki (ujemne) i przylądki (dodatnie) o losowym kierunku i szerokości
    for q in range(6):
        a, wide = 2 * math.pi * (q + 0.8 * unit(seed, q, 911)) / 6, 0.16 + 0.12 * unit(seed, q, 912)
        bays.append((math.cos(a) * 0.98, math.sin(a) * 0.98, wide, (-1 if unit(seed, q, 913) < 0.55 else 0.8) * (0.14 + 0.16 * unit(seed, q, 914))))
    for k in range(n):
        for i in range(n):
            x, z = t.world(i, k)
            wx = x + 0.16 * radius * fbm(seed + 1, x / radius * 1.7, z / radius * 1.7, 4)
            wz = z + 0.16 * radius * fbm(seed + 2, x / radius * 1.7, z / radius * 1.7, 4)
            d = math.hypot(wx, wz) / radius
            angle = math.atan2(z, x)
            shore = 1.0 + 0.10 * math.sin(3 * angle + seed % 7) + 0.06 * math.sin(5 * angle)
            inland = shore - d  # > 0: ląd
            if -0.5 < inland < 0.5:
                u, v = x / radius, z / radius
                inland += sum(size * math.exp(-((u - a) ** 2 + (v - b) ** 2) / wide ** 2) for a, b, wide, size in bays)
                inland += 0.15 * fbm(seed + 6, u * 3.4, v * 3.4, 4) * (1 - smoothstep(0.2, 0.5, abs(inland)))
            cliff = smoothstep(0.2, 0.8, math.cos(angle - math.pi))  # zachód
            coast = smoothstep(0.0, 0.42 - 0.36 * cliff, inland)
            hills = 0.5 + 0.5 * fbm(seed + 3, x / radius * 2.6, z / radius * 2.6, 5)
            north = smoothstep(-0.15, 0.75, z / radius)
            mountains = ridged(seed + 4, x / radius * 1.5, z / radius * 1.5, 5) * north
            land = 60 + coast * (260 + 900 * hills * (0.35 + 0.65 * north)) + coast * smoothstep(0.1, 0.5, inland) * peak * mountains
            land += coast * cliff * 700
            sea = -80 + (sea_floor + 80) * smoothstep(0.0, 0.45, -inland)
            t.h[k * n + i] = land * smoothstep(-0.02, 0.05, inland) + sea * (1 - smoothstep(-0.02, 0.05, inland))
    return t


def thermal(t, rounds, talus_deg):
    """Erozja termiczna: osypuje stoki stromsze niż talus, ale nie rusza wskazanych klifów (nic nie znika, masa zachowana)."""
    n, limit = t.n, math.tan(math.radians(talus_deg)) * t.cell
    for _ in range(rounds):
        delta = [0.0] * (n * n)
        for k in range(1, n - 1):
            for i in range(1, n - 1):
                p = k * n + i
                h, worst, target = t.h[p], limit, -1
                for q in (p - 1, p + 1, p - n, p + n):
                    if h - t.h[q] > worst:
                        worst, target = h - t.h[q], q
                if target >= 0:
                    move = 0.25 * (worst - limit)
                    delta[p] -= move
                    delta[target] += move
        for p, d in enumerate(delta):
            t.h[p] += d


def droplets(t, count, seed, capacity=5.0, erode=0.3, deposit=0.3, steps=48):
    """Erozja wodna: krople spływają po gradiencie, żłobią żleby i osadzają materiał niżej."""
    n = t.n
    for c in range(count):
        x, z = 1 + unit(seed, c, 1) * (n - 3), 1 + unit(seed, c, 2) * (n - 3)
        dx = dz = 0.0
        speed, water, load = 1.0, 1.0, 0.0
        for _ in range(steps):
            i, k = int(x), int(z)
            u, v = x - i, z - k
            p = k * n + i
            a, b, d, e = t.h[p], t.h[p + 1], t.h[p + n], t.h[p + n + 1]
            gx, gz = (b - a) * (1 - v) + (e - d) * v, (d - a) * (1 - u) + (e - b) * u
            h = (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + e * u) * v
            if h < -60:
                break
            dx, dz = dx * 0.1 - gx * 0.9, dz * 0.1 - gz * 0.9
            length = math.hypot(dx, dz)
            if length < 1e-9:
                break
            dx, dz = dx / length, dz / length
            nx, nz = x + dx, z + dz
            if not (1 <= nx < n - 2 and 1 <= nz < n - 2):
                break
            ni, nk = int(nx), int(nz)
            nu, nv = nx - ni, nz - nk
            q = nk * n + ni
            nh = (t.h[q] * (1 - nu) + t.h[q + 1] * nu) * (1 - nv) + (t.h[q + n] * (1 - nu) + t.h[q + n + 1] * nu) * nv
            drop = h - nh
            can = max(drop, 1.0) * speed * water * capacity / 10
            if drop < 0 or load > can:
                amount = min(load, -drop) if drop < 0 else (load - can) * deposit
                load -= amount
            else:
                amount = -min((can - load) * erode, drop)
                load -= amount
            for o, w in ((0, (1 - u) * (1 - v)), (1, u * (1 - v)), (n, (1 - u) * v), (n + 1, u * v)):
                t.h[p + o] += amount * w
            speed = math.sqrt(max(0.05, speed * speed + drop / t.cell))
            water *= 0.97
            x, z = nx, nz


def path(t, start, goal, max_slope=18.0, avoid_water=True, weight=6.0, avoid=(), ford=()):
    """Trasa A* po polu wysokości: koszt rośnie z kwadratem nachylenia, więc droga trawersuje stok zamiast iść na wprost. avoid: koła (x, z, promień), przez które droga nie przechodzi.
    ford: węzły rzeki, przez które wolno przejść mostem; są drogie, więc trasa wybiera krótką przeprawę."""
    n = t.n
    s, g = t.node(*start), t.node(*goal)
    ring = [(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1), (2, 1), (1, 2), (-2, 1), (-1, 2), (2, -1), (1, -2), (-2, -1), (-1, -2)]
    ring = [(a, b, math.hypot(a, b)) for a, b in ring]
    best, previous, queue = {s: 0.0}, {}, [(0.0, s)]
    while queue:
        _, node = heapq.heappop(queue)
        if node == g:
            break
        base = best[node]
        for a, b, length in ring:
            i, k = node[0] + a, node[1] + b
            if not (1 <= i < n - 1 and 1 <= k < n - 1):
                continue
            h = t.h[k * n + i]
            wet = (i, k) in ford
            if avoid_water and h < 25 and not wet:
                continue
            if avoid and (i, k) != g and any(math.hypot(i * t.cell - t.half - x, k * t.cell - t.half - z) < r for x, z, r in avoid):
                continue
            grade = 0.0 if wet or node in ford else math.degrees(math.atan(abs(h - t.h[node[1] * n + node[0]]) / (length * t.cell)))
            cost = base + length * (1 + (9 if wet else 0) + weight * (grade / max_slope) ** 2 + (40 if grade > max_slope else 0))
            if cost < best.get((i, k), math.inf):
                best[i, k] = cost
                previous[i, k] = node
                heapq.heappush(queue, (cost + math.hypot(i - g[0], k - g[1]), (i, k)))
    if g not in previous and g != s:
        return None
    route = [g]
    while route[-1] != s:
        route.append(previous[route[-1]])
    points = [t.world(*p) for p in reversed(route)]
    for _ in range(2):  # Chaikin: łagodne zakręty
        points = [points[0]] + [q for a, b in zip(points, points[1:]) for q in ((a[0] * .75 + b[0] * .25, a[1] * .75 + b[1] * .25), (a[0] * .25 + b[0] * .75, a[1] * .25 + b[1] * .75))] + [points[-1]]
    return points


class Line:
    """Łamana XZ z szybkim pytaniem o najbliższy punkt: (odległość, droga wzdłuż); dalej niż reach: (nieskończoność, 0)."""

    def __init__(self, points, reach):
        self.cell, self.grid, travelled = reach, {}, 0.0
        for (ax, az), (bx, bz) in zip(points, points[1:]):
            ex, ez = bx - ax, bz - az
            l2 = ex * ex + ez * ez
            if not l2:
                continue
            length = math.sqrt(l2)
            for i in range(int((min(ax, bx) - reach) // reach), int((max(ax, bx) + reach) // reach) + 1):
                for k in range(int((min(az, bz) - reach) // reach), int((max(az, bz) + reach) // reach) + 1):
                    self.grid.setdefault((i, k), []).append((ax, az, ex, ez, l2, length, travelled))
            travelled += length

    def __call__(self, x, z):
        best, along = self.cell * self.cell, None
        for ax, az, ex, ez, l2, length, travelled in self.grid.get((int(x // self.cell), int(z // self.cell)), ()):
            px, pz = x - ax, z - az
            u = (px * ex + pz * ez) / l2
            if u > 0.0:
                if u > 1.0:
                    u = 1.0
                px -= u * ex
                pz -= u * ez
            else:
                u = 0.0
            d = px * px + pz * pz
            if d < best:
                best, along = d, travelled + u * length
        return (math.inf, 0.0) if along is None else (math.sqrt(best), along)


def carve_road(t, points, width, shoulder, flag, skip=()):
    """Wyrównuje teren pod drogą do wygładzonego profilu podłużnego i oznacza jezdnię."""
    lengths, total = [0.0], 0.0
    for a, b in zip(points, points[1:]):
        total += math.dist(a, b)
        lengths.append(total)
    profile = [t.sample(*p) for p in points]
    for _ in range(30):
        profile = [profile[0]] + [(profile[j - 1] + 2 * profile[j] + profile[j + 1]) / 4 for j in range(1, len(profile) - 1)] + [profile[-1]]

    def level(s):
        lo, hi = 0, len(lengths) - 1
        while hi - lo > 1:
            m = (lo + hi) // 2
            lo, hi = (m, hi) if lengths[m] <= s else (lo, m)
        span = lengths[hi] - lengths[lo] or 1.0
        return profile[lo] + (profile[hi] - profile[lo]) * (s - lengths[lo]) / span
    reach = width / 2 + shoulder
    nearest = Line(points, reach)
    xs, zs = [p[0] for p in points], [p[1] for p in points]
    i0, k0 = t.node(min(xs) - reach, min(zs) - reach)
    i1, k1 = t.node(max(xs) + reach, max(zs) + reach)
    for k in range(max(0, k0), min(t.n, k1 + 1)):
        for i in range(max(0, i0), min(t.n, i1 + 1)):
            if (i, k) in skip:  # koryto pod mostem
                continue
            d, s = nearest(*t.world(i, k))
            if d < reach:
                w = 1 - smoothstep(width / 2, reach, d)
                p = k * t.n + i
                t.h[p] = t.h[p] * (1 - w) + level(s) * w
                if d < width / 2 + 0.2 * t.cell:
                    t.flags[i, k] = flag


def _meander(t, points, seed, wave=4600.0, swing=750.0, rise=90.0):
    """Zakola: oś odchyla się na boki falą o zmiennej długości. Najkrótsza droga po siatce biegnie po łagodnym stoku prosto jak kanał (E27).
    Odchylenie maleje przy źródle i ujściu oraz tam, gdzie grunt obok jest wyższy o ponad rise: rzeka nie wcina się w zbocze."""
    lengths = [0.0]
    for a, b in zip(points, points[1:]):
        lengths.append(lengths[-1] + math.dist(a, b))
    total, line = lengths[-1], []
    count = max(2, round(total / 400))
    j = 0
    for q in range(count + 1):  # równe odstępy, potem wygładzenie schodków siatki
        s = total * q / count
        while j < len(points) - 2 and lengths[j + 1] < s:
            j += 1
        u = (s - lengths[j]) / ((lengths[j + 1] - lengths[j]) or 1.0)
        line.append(tuple(points[j][i] + (points[j + 1][i] - points[j][i]) * u for i in (0, 1)))
    for _ in range(3):
        line = [line[0]] + [tuple((a[i] + 2 * b[i] + c[i]) / 4 for i in (0, 1)) for a, b, c in zip(line, line[1:], line[2:])] + [line[-1]]
    phase, shifts, sides = 2 * math.pi * unit(seed, 77, 3), [], []
    for q, (x, z) in enumerate(line):
        a, b = line[max(0, q - 1)], line[min(count, q + 1)]
        size = math.dist(a, b) or 1.0
        side = (-(b[1] - a[1]) / size, (b[0] - a[0]) / size)
        s = total * q / count
        phase += 2 * math.pi * (total / count) / (wave * (0.75 + 0.5 * unit(seed, int(s // 2500), 78)))
        want = swing * math.sin(phase) * smoothstep(0, 2500, s) * smoothstep(0, 2500, total - s)
        ground = t.sample(x, z)
        while abs(want) > 40 and t.sample(x + side[0] * want, z + side[1] * want) > ground + rise:
            want *= 0.8
        shifts.append(want)
        sides.append(side)
    for _ in range(2):  # bez skoków tam, gdzie ograniczył ją stok
        shifts = [shifts[0]] + [(a + 2 * b + c) / 4 for a, b, c in zip(shifts, shifts[1:], shifts[2:])] + [shifts[-1]]
    return [(x + s[0] * d, z + s[1] * d) for (x, z), s, d in zip(line, sides, shifts)]


def river(t, source, seed, width=420.0, depth=140.0, mouth_z=None):
    """Rzeka z punktu source w dół do morza (Dijkstra po wysokości), koryto z monotonicznie malejącym dnem.
    mouth_z: ujście tylko tam, gdzie z jest mniejsze; bez tego rzeka ucieka najkrótszą drogą do morza i omija środek wyspy."""
    n, s = t.n, t.node(*source)
    best, previous, queue, end = {s: 0.0}, {}, [(0.0, s)], None
    while queue:
        cost, node = heapq.heappop(queue)
        if cost > best[node]:
            continue
        h = t.h[node[1] * n + node[0]]
        if h < -40:
            if mouth_z is not None and t.world(*node)[1] > mouth_z:
                continue  # tędy nie: morze po niewłaściwej stronie
            end = node
            break
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                i, k = node[0] + a, node[1] + b
                if (a or b) and 1 <= i < n - 1 and 1 <= k < n - 1:
                    climb = t.h[k * n + i] - h
                    c = cost + math.hypot(a, b) * (1 + 1.2 * unit(seed, i, k)) + (climb * 0.05 if climb > 0 else 0) + max(0.0, t.h[k * n + i]) * 0.002
                    if c < best.get((i, k), math.inf):
                        best[i, k] = c
                        previous[i, k] = node
                        heapq.heappush(queue, (c, (i, k)))
    if end is None:
        return river(t, source, seed, width, depth)
    route = [end]
    while route[-1] != s:
        route.append(previous[route[-1]])
    points = _meander(t, [t.world(*p) for p in reversed(route)], seed)
    for _ in range(2):
        points = [points[0]] + [q for a, b in zip(points, points[1:]) for q in ((a[0] * .75 + b[0] * .25, a[1] * .75 + b[1] * .25), (a[0] * .25 + b[0] * .75, a[1] * .25 + b[1] * .75))] + [points[-1]]
    lengths, total = [0.0], 0.0
    for a, b in zip(points, points[1:]):
        total += math.dist(a, b)
        lengths.append(total)
    level, floor = [], math.inf
    for j, p in enumerate(points):  # lustro poniżej obu brzegów: na zboczu woda nie może stać wyżej niż grunt po niższej stronie (most, E30)
        a, b = points[max(0, j - 1)], points[min(len(points) - 1, j + 1)]
        size = math.dist(a, b) or 1.0
        side = (-(b[1] - a[1]) / size * width * 1.2, (b[0] - a[0]) / size * width * 1.2)
        floor = min(floor, t.sample(*p) - 30, *(t.sample(p[0] + s * side[0], p[1] + s * side[1]) - 30 for s in (-1, 1)))
        level.append(floor)
    level = [max(v, 0.0) for v in level]  # lustro wody; przy ujściu poziom morza
    reach = width * 1.6
    nearest = Line(points, reach)
    for k in range(n):
        for i in range(n):
            x, z = t.world(i, k)
            d, along = nearest(x, z)
            if d < reach:
                j = min(range(len(lengths)), key=lambda q: abs(lengths[q] - along))
                bed = level[j] - depth
                w = 1 - smoothstep(width * 0.45, reach, d)
                p = k * n + i
                t.h[p] = min(t.h[p], t.h[p] * (1 - w) + bed * w)
    return points, level


def coast(t, seed, keep=()):
    """Profil brzegu: na przemian łagodne plaże (około 10 stopni) i urwiska; o rodzaju decyduje wolny szum. keep: koła (x, z, r), w których zawsze jest plaża."""
    from .borders import Contour
    line = Contour(t, list(t.h), cell=1200.0, smooth=1)
    for k in range(t.n):
        for i in range(t.n):
            p = k * t.n + i
            if t.h[p] <= 25:
                continue
            x, z = t.world(i, k)
            d = line.nearest(x, z, 4)[0]
            if d > 5000:
                continue
            gentle = smoothstep(-0.12, 0.10, perlin(seed + 81, x / 5200, z / 5200) + 0.08)
            for a, b, r in keep:
                gentle = max(gentle, 1 - smoothstep(r, r + 1800, math.hypot(x - a, z - b)))
            cap = 20 + 0.17 * d + 260 * (d / 1500) ** 2
            if t.h[p] > cap:
                t.h[p] += (cap - t.h[p]) * gentle


def flatten(t, x, z, radius, blend, level=None, skip=()):
    """Wypłaszcza plac pod zabudowę; zwraca przyjętą wysokość."""
    if level is None:
        level = t.sample(x, z)
    for k in range(t.n):
        for i in range(t.n):
            px, pz = t.world(i, k)
            d = math.hypot(px - x, pz - z)
            if d < radius + blend and (i, k) not in skip:
                w = 1 - smoothstep(radius, radius + blend, d)
                p = k * t.n + i
                t.h[p] = t.h[p] * (1 - w) + level * w
    return level


def raise_over(t, probes, blend=1500.0, mask=None):
    """Podnosi teren tak, żeby przykrył podziemia. probes: (x, z, promień, wymagana wysokość). mask(x, z) 0..1 chroni wejście przed zasypaniem. Zwraca największe podniesienie."""
    most = 0.0
    for k in range(t.n):
        for i in range(t.n):
            x, z = t.world(i, k)
            p = k * t.n + i
            h = t.h[p]
            for px, pz, r, need in probes:
                d = math.hypot(x - px, z - pz)
                if d < r + blend and h < need:
                    h = max(h, t.h[p] + (need - t.h[p]) * (1 - smoothstep(r, r + blend, d)))
            if mask:
                h = t.h[p] + (h - t.h[p]) * mask(x, z)
            most = max(most, h - t.h[p])
            t.h[p] = h
    return most


def triangles(t, seed, jitter=0.28, holes=(), pinned=(), floor=None):
    """Trójkąty terenu [(p0, p1, p2, (i, k))]. holes: prostokąty XZ bez terenu (jaskinia, piwnica); pinned: węzły bez przesunięcia.

    holes to krotki (min_x, min_z, max_x, max_z) wyrównane do węzłów siatki, żeby brzeg otworu był prostą krawędzią."""
    n, cell = t.n, t.cell
    fixed = set(pinned)
    if floor is not None:  # płaskie dno: węzły bez przesunięcia, komórki scala flat_cells
        fixed.update((i, k) for k in range(n) for i in range(n) if t.h[k * n + i] <= floor + 0.01)
    for x0, z0, x1, z1 in holes:
        i0, k0 = t.node(x0, z0)
        i1, k1 = t.node(x1, z1)
        fixed.update((i, k) for i in range(i0, i1 + 1) for k in range(k0, k1 + 1))
    points = {}
    for k in range(n):
        for i in range(n):
            x, z = t.world(i, k)
            if 0 < i < n - 1 and 0 < k < n - 1 and (i, k) not in fixed and (i, k) not in t.flags:
                x += (unit(seed, i, k) * 2 - 1) * jitter * cell
                z += (unit(seed + 7, i, k) * 2 - 1) * jitter * cell
                y = t.sample(x, z)
            else:
                y = t.h[k * n + i]
            points[i, k] = (x, y, z)
    out = []
    for k in range(n - 1):
        for i in range(n - 1):
            cx, cz = t.world(i, k)
            cx, cz = cx + cell / 2, cz + cell / 2
            if any(x0 < cx < x1 and z0 < cz < z1 for x0, z0, x1, z1 in holes):
                continue
            if floor is not None and all(t.at(i + u, k + v) <= floor + 0.01 for u in (0, 1) for v in (0, 1)):
                continue
            a, b, c, d = points[i, k], points[i + 1, k], points[i + 1, k + 1], points[i, k + 1]
            if abs(a[1] - c[1]) <= abs(b[1] - d[1]):  # przekątna wzdłuż mniejszej różnicy: grzbiety i doliny bez ząbków
                out += [(a, b, c, (i, k)), (a, c, d, (i, k))]
            else:
                out += [(a, b, d, (i, k)), (b, c, d, (i, k))]
    return out


def classify(t, tri, seed, palette):
    """Materiał trójkąta z wysokości, nachylenia, wilgotności i oznaczeń; progi pochodzą z biblioteki wiedzy (E1)."""
    a, b, c, (i, k) = tri
    corners = [(i, k), (i + 1, k), (i, k + 1), (i + 1, k + 1)]
    marks = [t.flags.get(q) for q in corners]
    marked = [m for m in marks if m and m != "road"]  # drogę maluje paint_strip z dokładną krawędzią
    if len(marked) >= 3:
        return palette[marked[0]]
    y = (a[1] + b[1] + c[1]) / 3
    ux, uy, uz = (b[j] - a[j] for j in range(3))
    vx, vy, vz = (c[j] - a[j] for j in range(3))
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    slope = math.degrees(math.acos(min(1.0, abs(ny) / (math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0))))
    x, z = (a[0] + b[0] + c[0]) / 3, (a[2] + b[2] + c[2]) / 3
    wobble = perlin(seed + 50, x / 1500, z / 1500)
    if y < -60:
        return palette["seabed"]
    if slope > 46 + 6 * wobble:
        return palette["rock"]
    if y < 150 + 60 * wobble:
        return palette["beach"]
    if slope > 33 + 6 * wobble:
        return palette["scree"]
    if fbm(seed + 60, x / 5200, z / 5200, 3) > 0.12:
        return palette["forest"]
    return palette["grass"]


def flat_cells(t, floor):
    """Prostokąty XZ (x0, z0, x1, z1) scalające komórki całkowicie na płaskim dnie."""
    from .cells import rectangles
    cells = {(i, k) for k in range(t.n - 1) for i in range(t.n - 1) if all(t.at(i + u, k + v) <= floor + 0.01 for u in (0, 1) for v in (0, 1))}
    return [(*t.world(a, b), *t.world(c, d)) for a, b, c, d in rectangles(cells)]
