"""Elewacje z całych przęseł, tak jak w Khorinis (EXPERIMENTS, E28).

Tekstura ściany w oryginale nie jest powtarzalnym wzorem, tylko gotowym przęsłem: cokół albo mech na dole, belka u góry, czasem okno pośrodku.
Dlatego V biegnie przez całą kondygnację dokładnie raz, a U ma na każdej ścianie całkowitą liczbę przęseł. Domy należą do rodzin:
ściana, szczyt, belki i dach zawsze pochodzą z tego samego zestawu.
"""
import math

from .noise import unit

GIEBEL = "NW_CITY_HAFEN_GIEBEL_01"
# rows: kondygnacje od dołu, każda z przęsłem gładkim, okiennym i szerokością przęsła; gable: (materiał, szerokość, wysokość przęsła) albo (materiał, skala) dla desek
FAMILIES = {
    "harbour": {"rows": [{"plain": "NW_CITY_HAFEN_HOLZWAND_01", "window": "NW_CITY_HAFEN_HOLZWAND_02", "bay": 286.0}], "gable": (GIEBEL, 300.0),
                "beam": "NW_CITY_WOODBEAM_02", "roof": "NW_CITY_ROOF_01", "roof_under": "NW_CITY_ROOF_INSIDE_01", "posts": True, "inner": "NW_CITY_HAFEN_HOLZWAND_01"},
    "farm": {"rows": [{"plain": "NW_MISC_BAUERNHAUS_04", "window": "NW_MISC_BAUERNHAUS_03", "bay": 400.0}], "gable": ("NW_MISC_BAUERNHAUS_01", 400.0, 390.0),
             "beam": "NW_CITY_WOODBEAM_02", "roof": "NW_MISC_ROOF_01", "roof_under": "NW_MISC_ROOF_01", "posts": False, "inner": "NW_MISC_BAUERNHAUS_01"},
    "stone": {"rows": [{"plain": "NW_CITY_FACHWERKBASEMENT_EMPTY_01", "window": "NW_CITY_FACHWERKBASEMENT_WINDOW_01", "bay": 296.0}], "gable": (GIEBEL, 300.0),
              "beam": "NW_CITY_WOODBEAM_02", "roof": "NW_CITY_ROOF_04", "roof_under": "NW_CITY_ROOF_INSIDE_01", "posts": False},
    "town": {"rows": [{"plain": "NW_CITY_FACHWERKBASEMENT_EMPTY_01", "window": "NW_CITY_FACHWERKBASEMENT_WINDOW_01", "bay": 296.0},
                      {"plain": "NW_CITY_WALL_03", "window": "NW_CITY_WINDOW_03", "bay": 212.0}], "gable": ("NW_CITY_WALL_05", 212.0, 212.0),
             "beam": "NW_CITY_WOODBEAM_02", "roof": "NW_CITY_ROOF_01", "roof_under": "NW_CITY_ROOF_INSIDE_01", "posts": False},
    "rich": {"rows": [{"plain": "NW_MISC_STRONG_STONEWALL_01", "window": "NW_MISC_STRONG_STONEWALL_HOLE_01", "bay": 480.0},
                      {"plain": "NW_CITY_RICH_WALL_01", "window": "NW_CITY_RICH_WINDOW_01", "bay": 240.0}], "gable": ("NW_CITY_RICH_WALL_HALF_01", 240.0, 200.0),
             "beam": "NW_CITY_RICH_BLACKWOOD_01", "roof": "NW_CITY_ROOF_04", "roof_under": "NW_CITY_ROOF_INSIDE_01", "posts": False, "steeper": 11.0},
}
FOR_KIND = {"hut": ("harbour",), "cottage": ("harbour", "stone"), "farm": ("farm",), "town": ("town", "town", "rich")}


def materials():
    """Wszystkie materiały rodzin: ich tekstury muszą być w zasobach gry."""
    names = {f[k] for f in FAMILIES.values() for k in ("beam", "roof", "roof_under")} | {f["gable"][0] for f in FAMILIES.values()}
    return names | {row[k] for f in FAMILIES.values() for row in f["rows"] for k in ("plain", "window")}


def styled(base, name):
    """Styl domu (wnętrze z base) z elewacją rodziny name."""
    family = FAMILIES[name]
    return {**base, "facade": family, "family": name, "wall": family["rows"][0]["plain"], **{k: family[k] for k in ("beam", "roof", "roof_under", "inner") if k in family}, "gable": family["gable"][0]}


def bays(length, wide):
    """(liczba przęseł, szerokość przęsła) na ścianie: zawsze całkowita liczba, rozciągnięcie najwyżej ok. 1/3."""
    n = max(1, round(length / wide))
    return n, length / n


def cut(points, axis, value, upper):
    """Część wypukłej ściany po jednej stronie płaszczyzny axis = value."""
    out = []
    for a, b in zip(points, points[1:] + points[:1]):
        p, q = a[axis] - value, b[axis] - value
        if not upper:
            p, q = -p, -q
        if p >= -1e-6:
            out.append(a)
        if (p > 1e-6 and q < -1e-6) or (p < -1e-6 and q > 1e-6):
            u = p / (p - q)
            c = [s + u * (t - s) for s, t in zip(a, b)]
            c[axis] = value
            out.append(tuple(c))
    return out if len(out) >= 3 else []


def panels(points, axis, sign, half, wide, low, tall, name):
    """Ściana w płaszczyźnie prostopadłej do osi axis (0 albo 2) podzielona na przęsła. half: połowa długości muru; name(przęsło, rząd) -> materiał."""
    along = 2 - axis
    n, width = bays(2 * half, wide)
    flip = -1.0 if (axis == 0) == (sign < 0) else 1.0  # U rośnie w prawo dla patrzącego z zewnątrz
    lo, hi = min(p[along] for p in points), max(p[along] for p in points)
    bottom, top = min(p[1] for p in points), max(p[1] for p in points)
    out = []
    for b in range(max(0, int((lo + half) / width + 1e-6)), min(n, math.ceil((hi + half) / width - 1e-6))):
        left = -half + b * width
        strip = cut(cut(points, along, left, True), along, left + width, False)
        for r in range(max(0, int((bottom - low) / tall + 1e-6)), max(1, math.ceil((top - low) / tall - 1e-6))):
            piece = strip and cut(strip, 1, low + r * tall, True)
            piece = piece and cut(piece, 1, low + (r + 1) * tall, False)
            if piece:
                u = [(p[along] - left) / width for p in piece]
                out.append((name(b, r), piece, [(a if flip > 0 else 1.0 - a, (low + (r + 1) * tall - p[1]) / tall) for a, p in zip(u, piece)]))
    return out


def dress(mesh, style, storeys, door, seed):
    """Zamienia ściany zewnętrzne (materiał style['wall'] w płaszczyznach murów) na przęsła. storeys: [(X, Z, dół, góra)]; door: (x, szerokość) w murze -z."""
    family, done = style["facade"], []
    for material, points, uv in mesh.faces:
        found = None
        if material == style["wall"]:
            for row, (X, Z, low, high) in enumerate(storeys):
                middle = sum(p[1] for p in points) / len(points)
                for axis, at, half in ((0, X, Z), (2, Z, X)):
                    for sign in (-1, 1):
                        if low - 1 < middle < high + 1 and all(abs(p[axis] - sign * at) < 0.01 for p in points):
                            found = row, axis, sign, half, low, high
        if not found:
            done.append((material, points, uv))
            continue
        row, axis, sign, half, low, high = found
        kind = family["rows"][min(row, len(family["rows"]) - 1)]
        n, width = bays(2 * half, kind["bay"])
        phase = int(unit(seed, 31 + row * 7 + axis, sign) * 2)

        def name(b, r):
            if row == 0 and axis == 2 and sign < 0:  # drzwi nie mogą przecinać namalowanego okna
                a = -half + b * width
                if a < door[0] + door[1] / 2 + 20 and a + width > door[0] - door[1] / 2 - 20:
                    return kind["plain"]
            return kind["window"] if (b + phase) % 2 == 0 or n == 1 else kind["plain"]  # noqa: B023
        below = cut(points, 1, low, False) if min(p[1] for p in points) < low - 0.01 else []
        if below:  # pod przęsłem wystaje tylko fundament
            done.append((style["step"], below, [((p[2] if axis == 0 else p[0]) / 510.0, -p[1] / 493.0) for p in below]))
        above = cut(points, 1, low, True)
        if above:
            done += panels(above, axis, sign, half, kind["bay"], low, high - low, name)
    mesh.faces = done


def gable(mesh, style, points, sign, half, eave):
    """Trójkąt szczytu: deski albo przęsła o tym samym podziale co mur."""
    name, *size = style["facade"]["gable"]
    facing = (0.0, 0.0, float(sign))
    if len(size) == 1:
        mesh.poly(name, points, facing, uv=[(p[0] / size[0], (eave - p[1]) / size[0]) for p in points])
        return
    for material, piece, uv in panels(points, 2, sign, half, size[0], eave, size[1], lambda b, r: name):
        mesh.poly(material, piece, facing, uv=uv)
