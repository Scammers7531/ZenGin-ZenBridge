"""Geometria kamery i brył. Czyste funkcje, bez backendów.

Układ ZenGina: lewoskrętny, Y w górę. Macierz obrotu VOba jest podawana wierszami; jej kolumny to osie obiektu
w świecie: right, up, at. Kamera nie ma przechyłu bocznego.
"""
import math
from dataclasses import dataclass


def sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def add(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]


def scale(a, k):
    return [a[0] * k, a[1] * k, a[2] * k]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def normalize(a):
    length = math.sqrt(dot(a, a))
    if length < 1e-12:
        raise ValueError("wektor zerowy")
    return scale(a, 1.0 / length)


def yaw_matrix(degrees):
    """Obrót wokół pionowej osi świata, w tym samym znaku co rotate_object z osią [0, 1, 0]."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [c, 0.0, s, 0.0, 1.0, 0.0, -s, 0.0, c]


def quaternion(rotation):
    """Kwaternion [x, y, z, w] macierzy obrotu podanej wierszami, w konwencji klatek movera.

    Silnik zapisuje w klatce obrót odwrotny (sprzężony) do zwykłego wzoru: na oryginalnych moverach OLDWORLD tak jest w 9 z 9 przypadków."""
    m = [float(v) for v in rotation]
    trace = m[0] + m[4] + m[8]
    if trace > 0:
        s = math.sqrt(trace + 1.0) * 2
        q = [(m[7] - m[5]) / s, (m[2] - m[6]) / s, (m[3] - m[1]) / s, s / 4]
    elif m[0] > m[4] and m[0] > m[8]:
        s = math.sqrt(1.0 + m[0] - m[4] - m[8]) * 2
        q = [s / 4, (m[1] + m[3]) / s, (m[2] + m[6]) / s, (m[7] - m[5]) / s]
    elif m[4] > m[8]:
        s = math.sqrt(1.0 + m[4] - m[0] - m[8]) * 2
        q = [(m[1] + m[3]) / s, s / 4, (m[5] + m[7]) / s, (m[2] - m[6]) / s]
    else:
        s = math.sqrt(1.0 + m[8] - m[0] - m[4]) * 2
        q = [(m[2] + m[6]) / s, (m[5] + m[7]) / s, s / 4, (m[3] - m[1]) / s]
    length = math.sqrt(sum(v * v for v in q))
    return [-q[0] / length, -q[1] / length, -q[2] / length, q[3] / length]


def yaw_of(at):
    """Kąt (stopnie) między osią +Z świata a poziomym rzutem osi `at` obiektu."""
    return math.degrees(math.atan2(at[0], at[2]))


def ray_box(origin, direction, low, high):
    """Odległość wejścia promienia w bryłę [low, high] albo None. Promień zaczynający się wewnątrz bryły nie jest trafieniem."""
    near, far = -math.inf, math.inf
    for o, d, lo, hi in zip(origin, direction, low, high):
        if abs(d) < 1e-9:
            if not lo <= o <= hi:
                return None
            continue
        a, b = (lo - o) / d, (hi - o) / d
        near, far = max(near, min(a, b)), min(far, max(a, b))
    return near if near <= far and near > 0 else None


@dataclass(frozen=True)
class Camera:
    position: tuple
    forward: tuple
    right: tuple
    up: tuple
    fov_x: float  # stopnie
    fov_y: float
    width: int
    height: int

    @classmethod
    def from_view(cls, position, forward, fov_x, fov_y, width, height):
        f = normalize(list(forward))
        flat = cross([0.0, 1.0, 0.0], f)
        r = normalize(flat) if dot(flat, flat) > 1e-12 else [1.0, 0.0, 0.0]
        u = cross(f, r)
        return cls(tuple(position), tuple(f), tuple(r), tuple(u), float(fov_x), float(fov_y), int(width), int(height))

    def ray(self, px, py):
        """Jednostkowy kierunek promienia przez piksel (px, py); (0, 0) to lewy górny róg obrazu."""
        x = (px - self.width / 2) / (self.width / 2) * math.tan(math.radians(self.fov_x) / 2)
        y = -(py - self.height / 2) / (self.height / 2) * math.tan(math.radians(self.fov_y) / 2)
        return normalize(add(list(self.forward), add(scale(list(self.right), x), scale(list(self.up), y))))

    def project(self, point):
        """Zwraca (px, py, głębokość) albo None, gdy punkt leży za kamerą."""
        v = sub(list(point), list(self.position))
        depth = dot(v, self.forward)
        if depth <= 1e-6:
            return None
        x = dot(v, self.right) / depth / math.tan(math.radians(self.fov_x) / 2)
        y = dot(v, self.up) / depth / math.tan(math.radians(self.fov_y) / 2)
        return (self.width / 2 * (1 + x), self.height / 2 * (1 - y), depth)

    def to_json(self):
        r = lambda v: [round(c, 5) for c in v]  # noqa: E731
        return {"position": r(self.position), "forward": r(self.forward), "right": r(self.right), "up": r(self.up),
                "fov_x": self.fov_x, "fov_y": self.fov_y, "width": self.width, "height": self.height}


def box_corners(position, right, up, at, local_min, local_max):
    """Osiem narożników bryły lokalnej obiektu w układzie świata."""
    out = []
    for i in range(8):
        lx = local_max[0] if i & 1 else local_min[0]
        ly = local_max[1] if i & 2 else local_min[1]
        lz = local_max[2] if i & 4 else local_min[2]
        out.append([position[k] + right[k] * lx + up[k] * ly + at[k] * lz for k in range(3)])
    return out


def bounds(points):
    return [min(p[k] for p in points) for k in range(3)], [max(p[k] for p in points) for k in range(3)]


def footprint_overlap(corners, box_min, box_max, margin=0.0):
    """Głębokość przenikania bryły (narożniki z box_corners, obrót tylko wokół pionu) z prostopadłościanem osiowym.

    Zwraca 0.0, gdy bryły się nie przecinają; w przeciwnym razie najmniejsze przesunięcie wzdłuż osi rozdzielającej.
    """
    lo, hi = bounds(corners)
    depth = min(hi[1], box_max[1] + margin) - max(lo[1], box_min[1] - margin)
    if depth <= 0:
        return 0.0
    best = depth
    other = [(x, z) for x in (box_min[0] - margin, box_max[0] + margin) for z in (box_min[2] - margin, box_max[2] + margin)]
    own = [(c[0], c[2]) for c in corners]
    axes = [(1.0, 0.0), (0.0, 1.0)]
    for a, b in ((own[0], own[1]), (own[0], own[4])):
        ex, ez = b[0] - a[0], b[1] - a[1]
        length = math.hypot(ex, ez)
        if length > 1e-9:
            axes.append((ex / length, ez / length))
    for ax, az in axes:
        p = [x * ax + z * az for x, z in own]
        q = [x * ax + z * az for x, z in other]
        overlap = min(max(p), max(q)) - max(min(p), min(q))
        if overlap <= 0:
            return 0.0
        best = min(best, overlap)
    return best


def framing_distance(radius, fov_x, fov_y, fill=0.8):
    """Odległość, z której kula o promieniu `radius` zajmuje ok. `fill` węższego wymiaru kadru."""
    half = math.radians(min(fov_x, fov_y)) / 2
    return max(radius / math.sin(half * fill), radius + 50.0)


def orbit(target, distance, azimuth, elevation):
    az, el = math.radians(azimuth), math.radians(elevation)
    return [target[0] + distance * math.cos(el) * math.sin(az), target[1] + distance * math.sin(el),
            target[2] + distance * math.cos(el) * math.cos(az)]
