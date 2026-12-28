"""Wiejskie domy w proporcjach zmierzonych w NEWWORLD (EXPERIMENTS, E15): jedna kondygnacja, wnętrze otwarte aż po dach, niski okap,
szeroki wysięg dachu, drzwi w ścianie szczytowej. Okna to modele na ścianie, jak w oryginale, a nie otwory w murze.

Układ lokalny: środek w (0, 0), teren na y=0, drzwi od strony -z, kalenica wzdłuż Z.
"""
import math

from .building import INNER, SLAB, STAIR_RUN, WALL
from .cells import LINK, OUTSIDE, Cells
from .mesh import Mesh
from .noise import unit

# typ -> (wnętrze X, wnętrze Z, okap nad podłogą, wysokość dachu nad okapem, wysięg boczny, wysięg szczytowy, drzwi)
KINDS = {
    "hut": ((640, 760), (840, 960), (196, 210), (185, 215), 95.0, 70.0, (135.0, 188.0)),
    "cottage": ((780, 960), (900, 1120), (256, 268), (275, 330), 130.0, 90.0, (150.0, 232.0)),
    "farm": ((1080, 1240), (1240, 1440), (320, 334), (430, 540), 140.0, 110.0, (160.0, 240.0)),
}
FLOOR = 15.0


def pick(span, value):
    return round((span[0] + (span[1] - span[0]) * value) / 10.0) * 10.0


def cottage(name, kind, seed, style, cellar=False):
    """(siatka, opis): opis jak w building.house, a do tego windows i blocks (przeszkody w pokoju)."""
    xs, zs, eaves, rises, side, front, door = KINDS[kind]
    u = lambda n: unit(seed, n, 901)  # noqa: E731
    ix, iz = pick(xs, u(1)) / 2, pick(zs, u(2)) / 2
    X, Z = ix + WALL, iz + WALL
    eave = FLOOR + pick(eaves, u(3))
    slope = pick(rises, u(4)) / ix
    room, foundation = f"{name}0A", 260.0
    height = 270.0
    if cellar:
        foundation = height + 2 * SLAB - FLOOR
    c = Cells(ground=-foundation)
    plinth, beam = style["step"], style["beam"]
    base = 34.0 + 14.0 * u(5)
    c.solid((-X - 7, -foundation, -Z - 7), (X + 7, base, Z + 7), plinth)
    for x in (-1, 1):  # słupy narożne, a w dłuższych ścianach także pośrednie
        for z in (-Z - 5, Z - 17, *([-11.0] if iz > 480 else [])):
            c.solid((min(x * (X + 5), x * (X - 17)), base, z), (max(x * (X + 5), x * (X - 17)), eave, z + 22), beam)
    for z0, z1 in ((-Z - 5, -Z), (Z, Z + 5)):  # belka pod szczytem
        c.solid((-X - 5, eave - 22, z0), (X + 5, eave, z1), beam)
    c.solid((-X, -foundation, -Z), (X, eave, Z))
    c.room((-ix, FLOOR, -iz), (ix, eave, iz), room)
    c.ops.append(((-X - 7, eave, -Z - 7), (X + 7, eave + 60, Z + 7), LINK, None))  # dach dołącza osobna siatka
    width, tall = door
    dx = round((u(6) - 0.5) * (ix - width / 2 - 90) / 10) * 10.0
    lintel = FLOOR + tall
    top = min(eave - 1.0, lintel + 14)
    c.solid((dx - width / 2 - 16, 0, -Z - 11), (dx - width / 2, top, -Z), beam)
    c.solid((dx + width / 2, 0, -Z - 11), (dx + width / 2 + 16, top, -Z), beam)
    if top > lintel + 4:
        c.solid((dx - width / 2, lintel, -Z - 11), (dx + width / 2, top, -Z), beam)
    c.room((dx - width / 2, FLOOR, -Z - 11), (dx + width / 2, lintel, -Z), OUTSIDE)
    c.opening(2, -Z, WALL, (dx - width / 2, FLOOR), (dx + width / 2, lintel), OUTSIDE, room)
    c.solid((dx - width / 2 - 30, -foundation, -Z - 62), (dx + width / 2 + 30, FLOOR - 7.5, -Z - 7), plinth)
    rooms = [{"name": room, "min": (-ix, FLOOR, -iz), "max": (ix, eave, iz), "level": 0}]
    links = [{"kind": "door", "from": "", "to": room, "at": (dx, FLOOR, -Z + WALL / 2)}]
    blocks = []
    wing = None
    if kind == "farm":  # izba przedzielona ścianą do okapu; ponad nią powietrze się łączy, więc to nadal jeden sektor
        z0 = round((0.1 + 0.15 * u(7)) * iz / 10) * 10.0
        gate = (0.35 if dx < 0 else -0.35) * ix
        c.solid((-ix, FLOOR, z0), (gate - 75, eave - 12, z0 + INNER), style["inner"])
        c.solid((gate + 75, FLOOR, z0), (ix, eave - 12, z0 + INNER), style["inner"])
        blocks = [(-ix, z0, gate - 75, z0 + INNER), (gate + 75, z0, ix, z0 + INNER)]
        wing = (z0 + INNER, gate)
    if kind != "hut":  # belki wiążące pod okapem; w chacie zabrakłoby pod nimi 180 cm wysokości
        for q in (-0.45, 0.42):
            z = round(q * iz / 10) * 10.0
            if not (wing and abs(z - wing[0]) < 60):
                c.solid((-ix, eave - 32, z - 9), (ix, eave - 12, z + 9), style.get("tie", beam))
    if cellar:
        y0 = FLOOR - SLAB - height
        below = f"{name}K"
        c.room((-ix, y0, -iz), (ix, y0 + height, iz), below)
        rooms.append({"name": below, "min": (-ix, y0, -iz), "max": (ix, y0 + height, iz), "level": -1})
        run = (FLOOR - y0) * STAIR_RUN
        x0, x1 = (ix - 130.0, ix) if dx <= 0 else (-ix, -ix + 130.0)
        zb = -iz + 170.0  # zejście w przedniej izbie, od drzwi w głąb
        ze = zb + run
        c.room((x0, FLOOR - SLAB, zb), (x1, FLOOR - SLAB / 2, ze), below)
        c.room((x0, FLOOR - SLAB / 2, zb), (x1, FLOOR, ze), room)
        if wing:  # ściana działowa kończy się przed schodami
            c.room((x0, FLOOR, wing[0] - INNER), (x1, eave, wing[0]), room)
            blocks = [(max(a, x1) if x0 == -ix else a, b, min(e, x0) if x1 == ix else e, d) for a, b, e, d in blocks]
        c.stairs((x0, y0, zb), (x1, FLOOR, ze), "-z", max(4, round((FLOOR - y0) / 20.0)), style.get("stairs"))
        links.append({"kind": "stairs", "from": below, "to": room, "bottom": ((x0 + x1) / 2, y0, ze + 75), "top": ((x0 + x1) / 2, FLOOR, zb - 75), "opening": (x0, zb, x1, ze)})
    materials = {"*": {"floor": style["floor"], "wall": style["inner"], "ceiling": style["ceiling"]}, "": {"floor": plinth, "wall": style["wall"], "ceiling": beam}}
    if cellar:
        materials[f"{name}K"] = {"floor": style["cellar_floor"], "wall": style["cellar_wall"], "ceiling": style["ceiling"]}
    mesh, info = c.build(materials, style.get("wall_scale", 330.0))
    ridge = eave + slope * ix
    mesh.extend(_roof(ix, iz, X, Z, eave, slope, side, front, style))
    if kind != "hut":
        cx = (0.35 + 0.25 * u(8)) * ix * (1 if u(9) < 0.5 else -1)
        cz = (0.2 + 0.5 * u(10)) * iz
        box(mesh, (cx - 38, eave + slope * (ix - abs(cx)) - 60, cz - 38), (cx + 38, ridge + 75, cz + 38), plinth, 300.0)
    windows = []
    for s in (-1, 1):
        spots = (-0.5, 0.45) if iz > 480 else (0.1,)
        for q, z in enumerate(spots):
            if u(20 + q + 5 * s) < 0.75 and kind != "hut" or kind == "hut" and s == 1:
                windows.append({"at": (s * X, FLOOR + min(125.0, eave - 118), z * iz), "yaw": 90.0 * -s})  # oś +z modelu wchodzi w ścianę
    info.update(rooms=rooms, links=links, windows=windows, size=(2 * X, 2 * Z), top=ridge + 26, blocks={room: blocks}, kind=kind, eave=eave,
                overhang=(side, front), walls=(X, Z), door=(dx, -Z), inside=(ix, iz))
    return mesh, info


def box(mesh, lo, hi, material, scale):
    for axis in range(3):
        a, b = [q for q in range(3) if q != axis]
        for value, sign in ((lo[axis], -1.0), (hi[axis], 1.0)):
            if axis == 1 and sign < 0:
                continue
            points = []
            for p, q in ((lo[a], lo[b]), (hi[a], lo[b]), (hi[a], hi[b]), (lo[a], hi[b])):
                v = [0.0] * 3
                v[axis], v[a], v[b] = value, p, q
                points.append(tuple(v))
            facing = [0.0] * 3
            facing[axis] = sign
            mesh.poly(material, points, facing, scale)


def _roof(ix, iz, X, Z, eave, slope, side, front, style, thickness=26.0, scale=660.0):
    """Połacie z grubością, spód wysięgu, szczyty z obu stron i wnętrze pod dachem (należy do sektora izby, bo styka się z jej ścianami)."""
    m = Mesh()
    apex = eave + slope * ix
    under = lambda x: eave + slope * (ix - abs(x))  # noqa: E731
    W, D = X + side, Z + front
    stretch = math.hypot(1.0, slope)
    for s in (-1.0, 1.0):
        out = (s * slope, 1.0, 0.0)
        inward = (-s * slope, -1.0, 0.0)
        # wnętrze: połać od okapu ściany do kalenicy
        m.poly(style["ceiling"], [(s * ix, eave, -iz), (s * ix, eave, iz), (0.0, apex, iz), (0.0, apex, -iz)], inward,
               uv=[(-iz / 735, 0), (iz / 735, 0), (iz / 735, ix * stretch / 735), (-iz / 735, ix * stretch / 735)])
        top = [(s * W, under(W) + thickness, -D), (s * W, under(W) + thickness, D), (0.0, apex + thickness, D), (0.0, apex + thickness, -D)]
        m.poly(style["roof"], top, out, uv=[(-D / scale, W * stretch / scale), (D / scale, W * stretch / scale), (D / scale, 0), (-D / scale, 0)])
        # spód: wysięg boczny i dwa pasy szczytowe
        m.poly(style["roof_under"], [(s * X, under(X), -D), (s * X, under(X), D), (s * W, under(W), D), (s * W, under(W), -D)], inward, 330.0)
        for z0, z1 in ((-D, -Z), (Z, D)):
            m.poly(style["roof_under"], [(0.0, apex, z0), (0.0, apex, z1), (s * X, under(X), z1), (s * X, under(X), z0)], inward, 330.0)
        # deska okapu i wiatrownice
        m.poly(style["beam"], [(s * W, under(W), -D), (s * W, under(W), D), (s * W, under(W) + thickness, D), (s * W, under(W) + thickness, -D)], (s, 0.0, 0.0), 128.0)
        for z, facing in ((-D, -1.0), (D, 1.0)):
            m.poly(style["beam"], [(s * W, under(W), z), (0.0, apex, z), (0.0, apex + thickness, z), (s * W, under(W) + thickness, z)], (0.0, 0.0, facing), 128.0)
    for z, facing in ((-iz, 1.0), (iz, -1.0)):
        m.poly(style["inner"], [(-ix, eave, z), (ix, eave, z), (0.0, apex, z)], (0.0, 0.0, facing), 330.0)
    for z, facing in ((-Z, -1.0), (Z, 1.0)):
        m.poly(style["gable"], [(-ix, eave, z), (ix, eave, z), (0.0, apex, z)], (0.0, 0.0, facing), 300.0)
    return m
