"""Deterministyczny szum i losowość: te same ziarno i współrzędne dają te same bity na każdym komputerze (tylko arytmetyka całkowita i IEEE)."""
import math

_M = 0xFFFFFFFF


def hash2(seed, x, y):
    h = (seed * 0x9E3779B1 ^ (x & _M) * 0x85EBCA77 ^ (y & _M) * 0xC2B2AE3D) & _M
    h = ((h ^ h >> 15) * 0x2C1B3C6D) & _M
    h = ((h ^ h >> 12) * 0x297A2D39) & _M
    return h ^ h >> 15


def unit(seed, x, y=0):
    """Liczba z [0, 1)."""
    return hash2(seed, x, y) / 4294967296.0


_GRAD = [(1, 0), (0.7071067811865476, 0.7071067811865476), (0, 1), (-0.7071067811865476, 0.7071067811865476),
         (-1, 0), (-0.7071067811865476, -0.7071067811865476), (0, -1), (0.7071067811865476, -0.7071067811865476)]


def perlin(seed, x, y):
    """Szum gradientowy, ok. [-1, 1]."""
    x0, y0 = math.floor(x), math.floor(y)
    fx, fy = x - x0, y - y0

    def corner(ix, iy):
        g = _GRAD[hash2(seed, x0 + ix, y0 + iy) & 7]
        return g[0] * (fx - ix) + g[1] * (fy - iy)
    u, v = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10)
    a, b = corner(0, 0), corner(1, 0)
    c, d = corner(0, 1), corner(1, 1)
    p, q = a + (b - a) * u, c + (d - c) * u
    return 1.5 * (p + (q - p) * v)


def fbm(seed, x, y, octaves=5, gain=0.5, lacunarity=2.03):
    total, amplitude, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        total += amplitude * perlin(seed + o * 101, x, y)
        norm += amplitude
        amplitude *= gain
        x, y = x * lacunarity + 17.3, y * lacunarity - 9.1
    return total / norm


def ridged(seed, x, y, octaves=5):
    """Grzbiety górskie, [0, 1]."""
    total, amplitude, norm, previous = 0.0, 1.0, 0.0, 1.0
    for o in range(octaves):
        r = 1.0 - min(1.0, abs(perlin(seed + o * 131, x, y)) * 1.35)
        r *= r
        total += amplitude * r * previous
        norm += amplitude
        previous, amplitude = r, amplitude * 0.5
        x, y = x * 2.07 + 5.1, y * 2.07 + 3.7
    return total / norm


def smoothstep(a, b, x):
    if a == b:
        return 1.0 if x >= a else 0.0
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)
