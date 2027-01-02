"""Nawigacja w pomieszczeniu: siatka wolnego miejsca dla postaci, spójność kluczowych punktów i trasy zamieniane na waypointy."""
import heapq
import math

STEP = 15.0
SHORT = 99.0  # silnik uznaje punkt za osiągnięty 65-99 cm wcześniej i stamtąd rusza do następnego (E2)
RADIUS = 44.0  # silnik przepuszcza postać przez 60 cm (E5); zapas jest na bryły mebli, które są większe niż pudełka modeli


class Room:
    """Prostokąt x0..x1, z0..z1 z przeszkodami (prostokąty XZ). Punkt jest wolny, gdy postać o promieniu RADIUS się mieści."""

    def __init__(self, x0, z0, x1, z1, obstacles=()):
        self.box, self.obstacles = (x0, z0, x1, z1), list(obstacles)
        self.nx, self.nz = int((x1 - x0) / STEP) + 1, int((z1 - z0) / STEP) + 1

    def free(self, x, z, extra=None, radius=RADIUS):
        x0, z0, x1, z1 = self.box
        if not (x0 + radius <= x <= x1 - radius and z0 + radius <= z <= z1 - radius):
            return False
        for r in self.obstacles if extra is None else [*self.obstacles, extra]:
            dx, dz = max(r[0] - x, 0.0, x - r[2]), max(r[1] - z, 0.0, z - r[3])
            if dx * dx + dz * dz < radius * radius:
                return False
        return True

    def cell(self, p):
        return round((p[0] - self.box[0]) / STEP), round((p[1] - self.box[1]) / STEP)

    def point(self, c):
        return self.box[0] + c[0] * STEP, self.box[1] + c[1] * STEP

    def grid(self, extra=None, radius=RADIUS):
        return {(i, k) for i in range(self.nx) for k in range(self.nz) if self.free(*self.point((i, k)), extra, radius)}

    def snap(self, cells, p, reach=5):
        """Najbliższa wolna komórka; punkty przy drzwiach i schodach leżą blisko ściany."""
        c = self.cell(p)
        near = [(math.hypot(i, k), (c[0] + i, c[1] + k)) for i in range(-reach, reach + 1) for k in range(-reach, reach + 1) if (c[0] + i, c[1] + k) in cells]
        return min(near)[1] if near else None

    def connected(self, points, extra=None):
        cells = self.grid(extra)
        goals = [self.snap(cells, p) for p in points]
        if any(g is None for g in goals):
            return False
        seen, stack = {goals[0]}, [goals[0]]
        while stack:
            i, k = stack.pop()
            for q in ((i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)):
                if q in cells and q not in seen:
                    seen.add(q)
                    stack.append(q)
        return all(g in seen for g in goals)

    def reachable(self, cells, start):
        """Komórki, do których da się dojść od punktu start."""
        first = self.snap(cells, start)
        seen, stack = {first} if first else set(), [first] if first else []
        while stack:
            i, k = stack.pop()
            for q in ((i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)):
                if q in cells and q not in seen:
                    seen.add(q)
                    stack.append(q)
        return seen

    def middle(self, centre, doors):
        """Wolne miejsce najbliżej środka, do którego prowadzi przejście od drzwi i schodów; samo najbliższe bywa kieszenią między meblami (E39)."""
        walk = self.grid()
        open_ = self.reachable(walk, doors[0]) if doors else walk
        cells = (self.grid(radius=RADIUS + 8) & open_) or open_ or walk
        return self.point(min(cells, key=lambda c: math.dist(self.point(c), centre))) if cells else centre

    def clear(self, a, b):
        n = max(1, int(math.dist(a, b) / 8))
        return all(self.free(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n, radius=RADIUS - 4) for i in range(n + 1))

    def route(self, a, b):
        """Punkty pośrednie (bez końców) trasy a-b albo None."""
        if self.clear(a, b):
            return []
        cells = self.grid()
        s, g = self.snap(cells, a), self.snap(cells, b)
        if s is None or g is None:
            return None
        best, previous, queue = {s: 0.0}, {}, [(0.0, s)]
        while queue:
            _, c = heapq.heappop(queue)
            if c == g:
                break
            for i in (-1, 0, 1):
                for k in (-1, 0, 1):
                    q = (c[0] + i, c[1] + k)
                    if (i or k) and q in cells and (c[0] + i, c[1]) in cells and (c[0], c[1] + k) in cells:
                        cost = best[c] + math.hypot(i, k)
                        if cost < best.get(q, math.inf):
                            best[q], previous[q] = cost, c
                            heapq.heappush(queue, (cost + math.dist(q, g), q))
        if g not in best:
            return None
        path = [g]
        while path[-1] != s:
            path.append(previous[path[-1]])
        path = [self.point(c) for c in reversed(path)]
        out, current, stop, i = [], path[0], path[0], 0
        while i < len(path) - 1:  # naciąganie sznurka: najdalszy punkt widoczny z bieżącego i z miejsca, w którym postać naprawdę stanie
            seen = [n for n in range(i + 1, len(path)) if self.clear(current, path[n])]
            j = max((n for n in seen if self.clear(stop, path[n])), default=max(seen, default=i + 1))
            if j < len(path) - 1 or not out:
                out.append(path[j])
            length = math.dist(current, path[j]) or 1.0
            back = min(SHORT, length) / length
            stop = (path[j][0] + (current[0] - path[j][0]) * back, path[j][1] + (current[1] - path[j][1]) * back)
            current, i = path[j], j
        return ([path[0]] if math.dist(path[0], a) > 25 else []) + [p for p in out if math.dist(p, b) > 25]
