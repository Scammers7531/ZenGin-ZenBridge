"""Powierzchnia terenu: rozkład materiałów z przejściami w stylu Gothica (borders) i reguły: gdzie ściółka, gdzie skała, gdzie piasek.

Kolejność od wody w głąb lądu: dno, pas dno-piasek, piasek, strand (piasek-trawa), trawa. Las i skała nigdy nie stykają się z plażą ani drogą
bezpośrednio: zawsze zostaje między nimi trawa, bo tylko dla takich par gra ma tekstury przejściowe.
"""
import math

from .borders import FAR, Contour, split
from .mesh import Mesh, newell
from .noise import fbm, perlin

GRASS, FOREST, SAND, BED, ROCK, GRAVEL = ("NW_NATURE_WALDBODEN_03", "NW_NATURE_DARKWOOD_BODEN_01", "NW_NATURE_SEESAND_01", "NW_NATURE_SEEBODEN_01", "NW_NATURE_STEIN_03", "NW_NATURE_KIES_01")
SHORE, FOREST_EDGE, ROCK_EDGE, BED_EDGE, GRAVEL_EDGE = ("NW_NATURE_SEESTRAND_01", "NW_NATURE_WALDBODEN_TRANS_01", "NW_NATURE_STEIN_02", "NW_NATURE_SEESTRAND_TRANS_BODEN_01", "NW_NATURE_TRANS_KIES_WALDBODEN_01")
# jednostek na powtórzenie: mediany z oryginału (E1, E14). Dla pasów: (wzdłuż, szerokość w rzucie poziomym)
REPEAT = {GRASS: 502.0, FOREST: 504.0, SAND: 1062.0, BED: 443.0, ROCK: 1960.0, GRAVEL: 645.0}
BAND = {SHORE: (668.0, 760.0), FOREST_EDGE: (428.0, 380.0), ROCK_EDGE: (1023.0, 520.0), BED_EDGE: (611.0, 800.0), GRAVEL_EDGE: (975.0, 460.0)}
BEACH = 650.0  # szerokość piasku od wody; dalej biegnie jeszcze pas przejścia w trawę
SANDY = {SAND, SHORE, BED, BED_EDGE}
ROCKY = {ROCK, ROCK_EDGE}


def slopes(t):
    n = t.n
    out = [0.0] * (n * n)
    for k in range(n):
        for i in range(n):
            out[k * n + i] = t.slope(i, k)
    return out


class Cover:
    """Granice wszystkich materiałów wyspy. roads: łamane XZ; quiet: koła (x, z, promień) bez lasu i skał (osada, budowle); stony: koła, w których grunt jest skałą (wejście do jaskini); plaza: (x, z, promień)."""

    def __init__(self, t, seed, roads=(), quiet=(), plaza=None, stony=()):
        n = t.n
        self.t, self.seed = t, seed
        nodes = [(*t.world(i, k), k * n + i) for k in range(n) for i in range(n)]
        steep = slopes(t)
        near_road = Distance(roads)

        def calm(x, z, wide):
            """Dodatnie wewnątrz spokojnej strefy (drogi, osada)."""
            d = max((r + wide - math.hypot(x - a, z - b) for a, b, r in quiet), default=-FAR)
            return max(d, wide + 160 - near_road(x, z))
        rock = [0.0] * (n * n)
        for x, z, p in nodes:
            tilt = (41 + 5 * perlin(seed + 50, x / 1700, z / 1700) - steep[p]) * 60
            if t.h[p] < 60:
                tilt = max(tilt, (53 - steep[p]) * 60)
            rock[p] = min(max(tilt, calm(x, z, 120)), min((math.hypot(x - a, z - b) - r for a, b, r in stony), default=FAR))
        self.rock = Contour(t, rock)
        water = Contour(t, list(t.h))
        sand = [0.0] * (n * n)
        for x, z, p in nodes:
            low = t.h[p] - 150 - 70 * perlin(seed + 51, x / 1300, z / 1300) - 30 * perlin(seed + 52, x / 420, z / 420)
            if t.h[p] > 40:  # plaża jest pasem wzdłuż wody: niska łąka w głębi lądu i podwórza to trawa
                inland = water.signed(x, z) - BEACH - 260 * perlin(seed + 54, x / 1900, z / 1900)
                yard = max((r + BAND[SHORE][1] - math.hypot(x - a, z - b) for a, b, r in quiet), default=-FAR)
                low = max(low, 0.17 * min(max(inland, yard), 900.0))
            sand[p] = low
        self.sand = Contour(t, sand)
        self.bed = Contour(t, [t.h[p] + 150 + 50 * perlin(seed + 53, x / 1500, z / 1500) for x, z, p in nodes])
        forest = [0.0] * (n * n)
        for x, z, p in nodes:
            wild = (0.06 - forest_noise(seed, x, z)) * 9000
            forest[p] = max(wild, 520 - self.rock.signed(x, z), 1150 - self.sand.signed(x, z), calm(x, z, 330))
        self.forest = Contour(t, forest)
        self.gravel = None
        if plaza:
            px, pz, radius = plaza
            self.gravel = Contour(t, [math.hypot(x - px, z - pz) - radius * (1 + 0.28 * perlin(seed + 55, x / 600, z / 600)) for x, z, p in nodes], smooth=0)
        self.cache = {}

    def at(self, x, z):
        """(skała, piasek, dno, las, żwir): odległości ze znakiem, dodatnie po stronie trawy."""
        key = (round(x, 2), round(z, 2))
        found = self.cache.get(key)
        if found is None:
            found = (self.rock.signed(x, z), self.sand.signed(x, z), self.bed.signed(x, z), self.forest.signed(x, z), self.gravel.signed(x, z) if self.gravel else FAR)
            self.cache[key] = found
        return found

    def in_forest(self, x, z):
        return self.forest.signed(x, z) < 0

    def paint(self, triangles):
        """Trójkąty [(p, q, r, ...)] -> Mesh z materiałami i przejściami."""
        out = Mesh()
        for a, b, c, *_ in triangles:
            polygon = [(*p, *self.at(p[0], p[2])) for p in (a, b, c)]
            stone, rest = split(polygon, 3, 0.0)
            if stone:
                if sum(p[4] for p in stone) / len(stone) < 250:  # skała przy plaży i pod wodą: w oryginale też styka się z piaskiem wprost
                    self._flat(out, ROCK, stone)
                else:
                    deep, edge = split(stone, 3, -BAND[ROCK_EDGE][1])
                    self._flat(out, ROCK, deep)
                    self._band(out, ROCK_EDGE, edge, self.rock, lambda p: -p[3] / BAND[ROCK_EDGE][1])
            if not rest:
                continue
            wet, land = split(rest, 4, 0.0)
            if wet:
                deep, shallow = split(wet, 5, 0.0)
                if deep:
                    bottom, edge = split(deep, 5, -BAND[BED_EDGE][1])
                    self._flat(out, BED, bottom)
                    self._band(out, BED_EDGE, edge, self.bed, lambda p: 1 + p[5] / BAND[BED_EDGE][1])
                self._flat(out, SAND, shallow)
            if not land:
                continue
            edge, land = split(land, 4, BAND[SHORE][1])
            self._band(out, SHORE, edge, self.sand, lambda p: 1 - p[4] / BAND[SHORE][1])
            if not land:
                continue
            square, land = split(land, 7, 0.0)
            self._flat(out, GRAVEL, square)
            if land:
                edge, land = split(land, 7, BAND[GRAVEL_EDGE][1])
                self._band(out, GRAVEL_EDGE, edge, self.gravel, lambda p: p[7] / BAND[GRAVEL_EDGE][1])
            if not land:
                continue
            wood, open_ = split(land, 6, 0.0)
            self._flat(out, GRASS, open_)
            if wood:
                deep, edge = split(wood, 6, -BAND[FOREST_EDGE][1])
                self._flat(out, FOREST, deep)
                self._band(out, FOREST_EDGE, edge, self.forest, lambda p: -p[6] / BAND[FOREST_EDGE][1])
        return out

    @staticmethod
    def _flat(out, material, polygon):
        if not polygon:
            return
        points = [p[:3] for p in polygon]
        scale = REPEAT[material]
        n = newell(points)
        if material == ROCK and abs(n[1]) < 0.75 * math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2):
            uv = [((p[2] if abs(n[0]) >= abs(n[2]) else p[0]) / scale, -p[1] / scale) for p in points]
        else:
            uv = [(p[0] / scale, p[2] / scale) for p in points]
        out.poly(material, points, (0.0, 1.0, 0.0), uv=uv)

    @staticmethod
    def _band(out, material, polygon, contour, across):
        if not polygon:
            return
        points = [p[:3] for p in polygon]
        period = BAND[material][0]
        out.poly(material, points, (0.0, 1.0, 0.0), uv=[(u / period, 0.01 + 0.98 * min(1.0, max(0.0, across(p)))) for u, p in zip(contour.along(points), polygon)])


class Distance:
    """Odległość XZ od zbioru łamanych; dalej niż 2 oczka siatki: 1e5."""

    def __init__(self, lines, cell=800.0):
        self.cell, self.grid = cell, {}
        for line in lines:
            for a, b in zip(line, line[1:]):
                for i in range(int(min(a[0], b[0]) // cell), int(max(a[0], b[0]) // cell) + 1):
                    for k in range(int(min(a[1], b[1]) // cell), int(max(a[1], b[1]) // cell) + 1):
                        self.grid.setdefault((i, k), []).append((a, b))

    def __call__(self, x, z):
        i, k, best = int(x // self.cell), int(z // self.cell), FAR
        for u in (-1, 0, 1):
            for v in (-1, 0, 1):
                for a, b in self.grid.get((i + u, k + v), ()):
                    dx, dz = b[0] - a[0], b[1] - a[1]
                    l2 = dx * dx + dz * dz or 1.0
                    q = max(0.0, min(1.0, ((x - a[0]) * dx + (z - a[1]) * dz) / l2))
                    best = min(best, math.hypot(x - a[0] - q * dx, z - a[1] - q * dz))
        return best


def forest_noise(seed, x, z):
    return fbm(seed + 60, x / 5200, z / 5200, 3) + 0.10 * perlin(seed + 61, x / 900, z / 900)
