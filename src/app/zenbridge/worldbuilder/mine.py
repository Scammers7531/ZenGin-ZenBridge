"""Kopalnia: sztolnia w stoku, dwa boczne chodniki i trzy przodki z rudą, podparte stemplami (F3, F16, F17).

Wzorem jest kopalnia złota w Jarkendarze (E40): chodnik ma tam zwykle 4,6 m szerokości i 2,35 m wysokości, bloki rudy stoją co 2-4 m, przy co drugim pali się pochodnia,
a wokół są stemple, beczki, skrzynie i stoły. Blok ORE_GROUND działa tylko z kilofem ITMW_2H_AXE_L_01, więc kilofy leżą przy przodkach.
Układ lokalny jak w jaskini: wejście w z = 0, sztolnia w stronę +z; punkty to osie tuneli, a dno leży 110 niżej.
"""
import math

from . import dressing, interactive, loot
from .furnish import turn
from .noise import unit

DROP = 110.0
TUNNELS = [((0, 85, 400), (0, 85, 700), 215, 210), ((0, 85, 700), (0, -110, 1600), 210, 200), ((0, -110, 1600), (0, -150, 2450), 200, 200), ((0, -150, 2450), (120, -165, 3000), 200, 370),
           ((0, -110, 1600), (-850, -180, 1760), 195, 195), ((-850, -180, 1760), (-1300, -195, 2250), 195, 350), ((0, -145, 2300), (820, -210, 2150), 190, 190), ((820, -210, 2150), (1270, -225, 1660), 190, 340)]
FACES = [("A", TUNNELS[3]), ("B", TUNNELS[5]), ("C", TUNNELS[7])]  # przodki: końce tych tuneli
ORE, PICKAXE, NUGGET = "ORE_GROUND.ASC", "ITMW_2H_AXE_L_01", "ITMI_NUGGET"
PROP, TABLE, BOX, BARREL = "ADDON_MISC_WOODPILLAR_M03.3DS", "OM_ORETABLE.3DS", "OM_OREBOX_01.3DS", "NW_HARBOUR_BARREL_01.3DS"
BOUNDS = ((-1900.0, -850.0), (1850.0, 560.0), 3600.0)


def visuals():
    return {ORE, PROP, TABLE, BOX, BARREL}


def instances():
    return [PICKAXE, NUGGET]


def waypoints():
    """([(nazwa, x, oś, z)], [(a, b)]) po osiach tuneli, co najwyżej 450 od siebie."""
    points, links, names = [], [], {}

    def node(p, name=None):
        if p not in names:
            names[p] = name or f"W{len(names)}"
            points.append((names[p], *p))
        return names[p]
    face = {t[1]: n for n, t in FACES}
    for a, b, _, _ in TUNNELS[1:]:
        cuts = {0.0, 1.0} | {_along(a, b, p) for t in TUNNELS for p in t[:1] if 0.02 < _along(a, b, p) < 0.98 and math.dist(_mix(a, b, _along(a, b, p)), p) < 30}
        stops = sorted(cuts)
        previous = node(a)
        for u, v in zip(stops, stops[1:]):
            n = max(1, math.ceil(math.dist(a, b) * (v - u) / 450))
            for k in range(1, n + 1):
                w = u + (v - u) * k / n
                p = next((t[0] for t in TUNNELS if math.dist(t[0], _mix(a, b, w)) < 30), _mix(a, b, w)) if w < 1 else b
                here = node(tuple(p), f"ROOM_{face[b]}" if w == 1 and b in face else None)
                links.append((previous, here))
                previous = here
    return points, links


def _mix(a, b, u):
    return tuple(a[i] + (b[i] - a[i]) * u for i in range(3))


def _along(a, b, p):
    d = [b[i] - a[i] for i in range(3)]
    return sum((p[i] - a[i]) * d[i] for i in range(3)) / sum(c * c for c in d)


def _edge(cave, centre, angle, clear):
    """Odległość od środka przodka do miejsca, gdzie do skały brakuje clear, na wysokości pasa."""
    r = 0.0
    while r < 700 and cave.value(centre[0] + r * math.cos(angle), centre[1] - 30.0, centre[2] + r * math.sin(angle)) < -clear:
        r += 10.0
    return r


def equip(plan, t, models, cave, front, yaw, seed, to_world, item_info, lane_distance):
    """Ruda, stemple, światło i zapasy. Wszystko poza osią chodnika, żeby nie zastawić przejścia."""
    place = dressing.Place(plan, front, yaw)
    used = 0
    for number, (name, (start, end, _, _)) in enumerate(FACES):
        back = math.atan2(start[2] - end[2], start[0] - end[0])  # od tej strony przychodzi gracz
        base = end[1] - DROP
        s = seed + 7000 + 50 * number
        plan.place = "mine"
        for k, offset in enumerate((-1.95, -2.75, 2.75, 1.95)):
            a = back + offset + 0.12 * (unit(s, k) - 0.5)
            r = _edge(cave, end, a, 70.0)
            if r < 130:
                continue
            x, z = end[0] + r * math.cos(a), end[2] + r * math.sin(a)
            box = models.get(ORE)
            stand = box["stand"][0] if box["stand"] else (0.0, -90.0)
            towards = math.degrees(math.atan2(end[0] - x, end[2] - z) - math.atan2(stand[0], stand[1]))
            cls, fields = interactive.recipe(ORE)
            plan.add(cls, to_world(front, yaw, (x, base - box["min"][1] - 8, z)), ORE, (yaw + towards) % 360, properties={**fields, "cd_static": True, "cd_dynamic": True})
            sx, sz = turn(*stand, towards)
            plan.report.setdefault("interaction_points", []).append([round(v, 1) for v in to_world(front, yaw, (x + sx, base, z + sz))])
            used += 1
        plan.place = None
        a = back + math.pi + 0.05
        r = _edge(cave, end, a, 70.0)
        x, z = end[0] + r * math.cos(a), end[2] + r * math.sin(a)
        facing = math.degrees(math.atan2(math.cos(a), math.sin(a)))
        for visual, side in ((BOX, 0.0), (BARREL, 125.0)):
            dx, dz = turn(side, 0.0, facing)
            place.model(visual, (x + dx, base - models.get(visual)["min"][1] - 4, z + dz), facing, True)
        for k, offset in enumerate((-1.25, 1.25)):  # światło przy wejściu do przodka
            a = back + offset
            r = _edge(cave, end, a, 20.0)
            place.torch((end[0] + r * math.cos(a), base + 165.0, end[2] + r * math.sin(a)), math.degrees(math.atan2(-math.cos(a), -math.sin(a))), 850.0)
        if item_info is not None:
            for k, item in enumerate((PICKAXE, NUGGET, NUGGET)):
                if item in item_info:
                    a = back + (0.75, -0.7, -0.85)[k]
                    r = 0.55 * _edge(cave, end, a, 60.0)
                    wx, wy, wz = to_world(front, yaw, (end[0] + r * math.cos(a), base + 2, end[2] + r * math.sin(a)))
                    loot.put(plan, models, item_info, item, wx, wy, wz, 360 * unit(s, 20 + k))
    for index, (a, b, _, _) in enumerate(TUNNELS):  # stemple parami co ok. 430, w przodkach ich nie ma
        last = 0.55 if index in (3, 5, 7) else 1.0
        n = max(1, round(math.dist(a, b) * last / 430))
        length = math.hypot(b[0] - a[0], b[2] - a[2]) or 1.0
        nx, nz = -(b[2] - a[2]) / length, (b[0] - a[0]) / length
        for k in range(n):
            x, axis, z = _mix(a, b, last * (k + 0.5) / n)
            if any(math.dist((x, z), (t[0][0], t[0][2])) < 330 for t in TUNNELS[2:]):
                continue  # w rozwidleniu stempel stałby w przejściu
            for side in (-1, 1):
                px, pz = x + side * nx * 165.0, z + side * nz * 165.0
                box = models.get(PROP)
                place.model(PROP, (px, axis - DROP - box["min"][1] - 60, pz), math.degrees(math.atan2(nx, nz)) + 90 * (side > 0), True)
        if index in (1, 2, 4, 6):
            x, axis, z = _mix(a, b, 0.5)
            side = 1 if unit(seed, 7100 + index) < 0.5 else -1
            place.torch((x + side * nx * 150.0, axis + 45.0, z + side * nz * 150.0), math.degrees(math.atan2(-side * nx, -side * nz)), 800.0)
    for a, b, ra, rb in TUNNELS:
        for u in (0.25, 0.75) if math.dist(a, b) > 500 else (0.5,):
            x, axis, z = _mix(a, b, u)
            plan.light(to_world(front, yaw, (x, axis + 20, z)), dressing.CRYPT_LOW, 2.6 * (ra + (rb - ra) * u))
    for side in (-1, 1):  # wejście: bez stempli i światła widać z drogi tylko skałę
        place.model(PROP, (side * 150.0, -models.get(PROP)["min"][1] - 45, -95.0), 90.0 if side > 0 else 270.0, True)
        place.torch((side * 150.0, 165.0, -118.0), 180.0, 700.0)
    supplies = [BOX, BARREL, BARREL]
    for x, z, turned in ((340.0, -230.0, 20.0), (-340.0, -230.0, -20.0), (350.0, -400.0, 0.0), (-350.0, -400.0, 0.0), (520.0, -260.0, 40.0), (-520.0, -260.0, -40.0), (540.0, -430.0, 0.0), (-540.0, -430.0, 0.0)):
        wx, _, wz = to_world(front, yaw, (x, 0.0, z))
        if not supplies or lane_distance(wx, wz) < 300:  # droga dochodzi z różnych stron; skrzynia stojąca na niej zatrzymała postać (ziarno 101)
            continue
        visual = supplies.pop(0)
        lift = t.sample(wx, wz) - front[1]
        place.model(visual, (x, lift - models.get(visual)["min"][1] - 6, z), turned, True)
    return used
