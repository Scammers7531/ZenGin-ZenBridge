"""Proceduralne modele 3D (obiekty, nie teren): studnia, płot, stragan. Początek układu na ziemi, przód w stronę +z."""
import math

from .mesh import Mesh
from .noise import unit


def beam(m, a, b, size, material, scale=130.0):
    """Belka o kwadratowym przekroju między punktami a i b."""
    d = [b[i] - a[i] for i in range(3)]
    length = math.sqrt(sum(c * c for c in d))
    d = [c / length for c in d]
    side = (0.0, 0.0, 1.0) if abs(d[1]) > 0.9 else (d[2], 0.0, -d[0])
    n = math.sqrt(sum(c * c for c in side))
    u = [c / n * size / 2 for c in side]
    v = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
    ring = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    lo = [tuple(a[i] + p * u[i] + q * v[i] for i in range(3)) for p, q in ring]
    hi = [tuple(b[i] + p * u[i] + q * v[i] for i in range(3)) for p, q in ring]
    for j in range(4):
        k = (j + 1) % 4
        out = tuple((ring[j][0] + ring[k][0]) * u[i] + (ring[j][1] + ring[k][1]) * v[i] for i in range(3))
        w = j * size / scale
        m.poly(material, [lo[j], lo[k], hi[k], hi[j]], out, uv=[(w, 0), (w + size / scale, 0), (w + size / scale, length / scale), (w, length / scale)])
    m.poly(material, lo, [-c for c in d], scale)
    m.poly(material, hi, d, scale)


def well(seed, stone="NW_MISC_STRONG_STONEWALL_01", wood="NW_CITY_WOODBEAM_02", roof="NW_CITY_ROOF_04"):
    m = Mesh()
    sides, outer, inner, height = 12, 95.0 + 20 * unit(seed, 1), 70.0, 85.0 + 15 * unit(seed, 2)
    ring = [(math.cos(2 * math.pi * i / sides), math.sin(2 * math.pi * i / sides)) for i in range(sides)]
    for i in range(sides):
        (a, b), (c, d) = ring[i], ring[(i + 1) % sides]
        mid = (a + c, 0.0, b + d)
        u0, u1 = i * 6 / sides, (i + 1) * 6 / sides
        m.poly(stone, [(a * outer, -30, b * outer), (c * outer, -30, d * outer), (c * outer, height, d * outer), (a * outer, height, b * outer)], mid, uv=[(u0, 1.2), (u1, 1.2), (u1, 0), (u0, 0)])
        m.poly(stone, [(a * inner, -30, b * inner), (c * inner, -30, d * inner), (c * inner, height, d * inner), (a * inner, height, b * inner)], (-mid[0], 0.0, -mid[2]), uv=[(u0, 1.2), (u1, 1.2), (u1, 0), (u0, 0)])
        m.poly(stone, [(a * inner, height, b * inner), (c * inner, height, d * inner), (c * outer, height, d * outer), (a * outer, height, b * outer)], (0, 1, 0), 200.0)
    top = 260.0
    for x in (-outer + 8, outer - 8):
        beam(m, (x, 0, 0), (x, top, 0), 16, wood)
    beam(m, (-outer - 25, height + 80, 0), (outer + 25, height + 80, 0), 14, wood)
    X, Z, rise = outer + 35, 95.0, 70.0
    for s in (-1, 1):
        quad = [(-X, top - 12, s * Z), (X, top - 12, s * Z), (X, top + rise, 0), (-X, top + rise, 0)]
        uv = [(0, 1), (1.2, 1), (1.2, 0), (0, 0)]
        m.poly(roof, quad, (0, Z, s * rise), uv=uv)
        m.poly(roof, quad, (0, -Z, -s * rise), uv=uv)
    return m
