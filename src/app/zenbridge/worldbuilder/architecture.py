"""Anatomia świata do porównań: budynki z zewnątrz, zagęszczenie detali, światło i wyposażenie wnętrz, drogi, przejścia tekstur i rzeźba terenu.

Uzupełnia knowledge (rozkłady dla całego świata) o miary, które da się zestawić między światami i przełożyć na parametry generatorów.
Wynik to wyłącznie liczby i nazwy materiałów lub modeli. Siatka jest czytana strumieniowo dwa razy, bo świat z pół miliona ścian nie mieści się
wygodnie w pamięci słabego komputera.
"""
import math
import re
from collections import Counter, defaultdict

from .knowledge import percentiles, split_material, stream, weighted
from .mesh import newell

AROUND, ABOVE = 260.0, 900.0  # ile na zewnątrz i nad sektorem szukać ścian i dachu
NATURE = ("NATURE", "WATER", "SEA_", "LAVA", "GRASS", "WALD", "SKY", "GROUND", "ROCK", "MOUNTAIN", "FELS")
BAND = ("TRANS", "_UEBER", "BORDER", "STRAND")  # tekstury przejściowe mają to w nazwie
ROAD = ("PATH", "WEG", "ROAD", "STREET", "PFLASTER", "KIES", "PLASTER")
NEAR_HOUSE = 600.0


def faces(path):
    """Kolejne ściany pliku OBJ: (materiał, punkty, uv)."""
    return ((material, points, uv) for material, _, points, uv in stream(path))


def shape(points):
    """(pole, normalna strony widocznej) albo (0, None)."""
    n = newell(points)
    size = math.sqrt(sum(c * c for c in n))
    return (size / 2, [-c / size for c in n]) if size > 1.0 else (0.0, None)


def slices(points, axis, size, origin=0.0):
    """[(numer pasa, część wielokąta)]: podział płaszczyznami prostopadłymi do osi co size. Działa na punktach 3D, więc także na ścianach pionowych."""
    lo, hi = min(p[axis] for p in points), max(p[axis] for p in points)
    first, last = math.floor((lo - origin) / size), math.floor((hi - origin) / size)
    out = []
    for number in range(first, last):
        at, below, above = origin + (number + 1) * size, [], []
        for p, q in zip(points, points[1:] + points[:1]):
            a, b = p[axis] - at, q[axis] - at
            if a <= 0:
                below.append(p)
            if a >= 0:
                above.append(p)
            if a < 0 < b or b < 0 < a:
                u = a / (a - b)
                c = tuple(at if i == axis else p[i] + u * (q[i] - p[i]) for i in range(len(p)))
                below.append(c)
                above.append(c)
        if len(below) > 2:
            out.append((number, below))
        points = above
    if len(points) > 2:
        out.append((last, points))
    return out


def spread(points, area, size, axes=(0, 2), origin=0.0):
    """[(kafel, pole)]: pole ściany rozdzielone według tego, gdzie ona naprawdę leży; suma zawsze równa area. Wynik nie zależy od kolejności wierzchołków."""
    if all(math.floor((min(p[a] for p in points) - origin) / size) == math.floor((max(p[a] for p in points) - origin) / size) for a in axes):
        return [(tuple(math.floor((points[0][a] - origin) / size) for a in axes), area)]  # zwykła, mała ściana
    parts = [((), points)]
    for a in axes:
        parts = [((*tile, number), piece) for tile, part in parts for number, piece in slices(part, a, size, origin)]
    sizes = [(tile, math.sqrt(sum(c * c for c in newell(piece)))) for tile, piece in parts]
    total = sum(v for _, v in sizes)
    if not total:
        return [(tuple(math.floor((min(p[a] for p in points) - origin) / size) for a in axes), area)]
    return [(tile, area * v / total) for tile, v in sizes if v]


def repeats(points, uv, normal):
    """(poziomo, pionowo): ile jednostek świata przypada na powtórzenie tekstury ściany."""
    size = math.hypot(normal[0], normal[2]) or 1.0
    a = [((p[2] * normal[0] - p[0] * normal[2]) / size, p[1]) for p in points]
    for i in range(1, len(a) - 1):
        (x0, y0), (x1, y1), (x2, y2) = a[0], a[i], a[i + 1]
        d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(d) < 100:
            continue
        (u0, v0), (u1, v1), (u2, v2) = uv[0], uv[i], uv[i + 1]
        flat = math.hypot(((u1 - u0) * (y2 - y0) - (u2 - u0) * (y1 - y0)) / d, ((v1 - v0) * (y2 - y0) - (v2 - v0) * (y1 - y0)) / d)
        up = math.hypot(((u2 - u0) * (x1 - x0) - (u1 - u0) * (x2 - x0)) / d, ((v2 - v0) * (x1 - x0) - (v1 - v0) * (x2 - x0)) / d)
        if flat > 1e-6 and up > 1e-6:
            return 1 / flat, 1 / up
    return None


def is_house(lo, hi):
    w, d = hi[0] - lo[0], hi[2] - lo[2]
    return min(w, d) > 400 and max(w, d) < 2600 and 200 < hi[1] - lo[1] < 2200


def survey(obj):
    """Jeden przebieg po siatce: pomieszczenia, otwory, teren, drogi i przejścia. Drugi: ściany wokół budynków."""
    boxes, floor, portals = {}, defaultdict(float), Counter()
    ground, heights, lengths, band, plain, roads, owner = Counter(), Counter(), Counter(), 0.0, 0.0, defaultdict(list), {}
    count = 0
    for material, points, uv in faces(obj):
        count += 1
        kind, sector, name = split_material(material or "")
        if kind == "P":
            portals["/".join(sorted(sector))] += 1
            continue
        area, n = shape(points)
        if not area:
            continue
        if kind == "S":
            lo, hi = boxes.setdefault(sector, ([math.inf] * 3, [-math.inf] * 3))
            for p in points:
                for i in range(3):
                    lo[i], hi[i] = min(lo[i], p[i]), max(hi[i], p[i])
            if n[1] > 0.9:
                floor[sector] += area
            continue
        if n[1] < 0.35:
            continue
        ground[name] += area
        for (level,), part in spread(points, area, 1000.0, (1,), -500.0):
            heights[level] += part
        for a, b in zip(points, points[1:] + points[:1]):
            lengths[round(math.dist(a, b), 1)] += 1
            key = hash(((round(a[0]) + round(b[0])), round(a[1] + b[1]), (round(a[2]) + round(b[2]))))
            other = owner.pop(key, None)
            if other is None:
                owner[key] = name
            elif other != name and any(w in name or w in other for w in ("NATURE", "GROUND", "GRASS", "SAND", "STEIN", "BODEN", "PATH", "WEG")):
                if any(w in name or w in other for w in BAND):
                    band += math.dist(a, b)
                else:
                    plain += math.dist(a, b)
        if any(w in name for w in ROAD) and len(uv) == len(points):
            roads[name].append(area)
    houses = {s: b for s, b in boxes.items() if is_house(*b)}
    grid, near = defaultdict(list), defaultdict(list)
    for s, (lo, hi) in houses.items():
        for i in range(int((lo[0] - AROUND) // 1000), int((hi[0] + AROUND) // 1000) + 1):
            for k in range(int((lo[2] - AROUND) // 1000), int((hi[2] + AROUND) // 1000) + 1):
                grid[i, k].append(s)
    for material, points, uv in faces(obj):
        kind, _, name = split_material(material or "")
        if kind or any(w in name for w in NATURE):
            continue
        m = [sum(p[i] for p in points) / len(points) for i in range(3)]
        for s in grid.get((int(m[0] // 1000), int(m[2] // 1000)), ()):
            lo, hi = houses[s]
            if lo[0] - AROUND < m[0] < hi[0] + AROUND and lo[2] - AROUND < m[2] < hi[2] + AROUND and lo[1] - 150 < m[1] < hi[1] + ABOVE:
                near[s].append((name, points, uv))
    land = {"materials": len(ground), "height_m2": {str(k * 10): round(a / 1e4) for k, a in sorted(heights.items())}, "edge": {**weighted(lengths.items()), "n": sum(lengths.values())} if lengths else None,
            "transition_share": round(band / (band + plain), 3) if band + plain else None, "roads_m2": {k: round(sum(a) / 1e4) for k, a in sorted(roads.items(), key=lambda q: -sum(q[1]))[:8]}}
    return {"polygons": count, "boxes": boxes, "floor": floor, "portals": portals, "houses": houses, "near": near, "land": land}


def anatomy(box, around):
    """Budowa jednego domu z zewnątrz albo None, gdy sektor nie ma własnych ścian i dachu (jaskinia, piwnica)."""
    lo, hi = box
    wall, roof, under, low, scale = Counter(), Counter(), Counter(), Counter(), defaultdict(list)
    slopes, narrow, roof_points, wall_points = [], 0.0, [], []
    for name, points, uv in around:
        area, n = shape(points)
        if not area:
            continue
        bottom, top = min(p[1] for p in points), max(p[1] for p in points)
        if abs(n[1]) < 0.25:
            wall[name] += area
            wall_points += points
            if min(area / max(1.0, top - bottom), top - bottom) < 45:
                narrow += area
            if top < lo[1] + 130:
                low[name] += area
            r = repeats(points, uv, n) if len(uv) == len(points) and area > 5000 else None
            if r:
                scale[name].append((*r, area))
        elif 0.25 <= n[1] < 0.96 and top > lo[1] + 180:
            roof[name] += area
            slopes.append((math.degrees(math.acos(n[1])), area))
            roof_points += points
        elif n[1] < -0.25 and top > lo[1] + 150:
            under[name] += area
    total = sum(wall.values())
    if not total or not roof:
        return None
    eave, ridge = min(p[1] for p in roof_points) - lo[1], max(p[1] for p in roof_points) - lo[1]
    return {"size": [round(hi[0] - lo[0]), round(hi[2] - lo[2])], "room_height": round(hi[1] - lo[1]), "eave": round(eave), "ridge": round(ridge), "slope": weighted(slopes).get("p50"),
            "wall": wall.most_common(6), "low": low.most_common(3), "roof": roof.most_common(3), "under": under.most_common(3), "narrow_share": round(narrow / total, 3),
            "materials": len(set(wall) | set(roof) | set(under)),
            "scale": {k: [round(sum(r[i] * r[2] for r in v) / sum(r[2] for r in v)) for i in (0, 1)] for k, v in scale.items()}}


def details(surveyed, objects, sectors_of):
    """Zagęszczenie rzeczy: przy domach na zewnątrz i w pomieszczeniach, razem ze światłem."""
    grid = defaultdict(list)
    for s, (lo, hi) in surveyed["houses"].items():
        for i in range(int((lo[0] - NEAR_HOUSE) // 1000), int((hi[0] + NEAR_HOUSE) // 1000) + 1):
            for k in range(int((lo[2] - NEAR_HOUSE) // 1000), int((hi[2] + NEAR_HOUSE) // 1000) + 1):
                grid[i, k].append(s)
    outside, inside, lamps, yard, room_things = Counter(), Counter(), Counter(), Counter(), Counter()
    for o, sectors in zip(objects, sectors_of):
        x, y, z = o["position"]
        light = o["type"] == "zCVobLight"
        visual = re.sub(r"\.(3DS|MMS|ASC|MDS|PFX|TGA)$", "", (o.get("visual") or "").upper())
        if sectors:
            if light:
                lamps[sectors[0]] += 1
            elif visual:
                inside[sectors[0]] += 1
                room_things[visual] += 1
        elif visual and not light:
            for s in grid.get((int(x // 1000), int(z // 1000)), ()):
                lo, hi = surveyed["houses"][s]
                if lo[0] - NEAR_HOUSE < x < hi[0] + NEAR_HOUSE and lo[2] - NEAR_HOUSE < z < hi[2] + NEAR_HOUSE and lo[1] - 300 < y < hi[1] + 300:
                    outside[s] += 1
                    yard[visual] += 1
                    break
    floor = surveyed["floor"]
    rooms = [s for s in floor if floor[s] > 4e4]
    return {"per_house_outside": percentiles([outside[s] for s in surveyed["houses"]]), "yard_models": yard.most_common(25),
            "per_10m2_inside": percentiles([inside[s] / (floor[s] / 1e5) for s in rooms]), "room_models": room_things.most_common(30),
            "lights_per_room": percentiles([lamps[s] for s in rooms]), "dark_rooms_share": round(sum(not lamps[s] for s in rooms) / len(rooms), 3) if rooms else None}


def summary(surveyed, objects, sectors_of):
    """Sekcja architecture wpisu biblioteki."""
    found = {s: r for s, b in surveyed["houses"].items() if (r := anatomy(b, surveyed["near"].get(s, [])))}
    first = lambda key: Counter(r[key][0][0] for r in found.values() if r[key]).most_common(14)  # noqa: E731
    scale = defaultdict(list)
    for r in found.values():
        for name, pair in r["scale"].items():
            scale[name].append(pair)
    middle = lambda values: sorted(values)[len(values) // 2]  # noqa: E731
    boxes, floor = surveyed["boxes"], surveyed["floor"]
    deep = [s for s in boxes if s not in found]
    return {"houses": len(found), "main_wall": first("wall"), "base": first("low"), "main_roof": first("roof"), "under": first("under"),
            "wall_and_roof": [[*k, n] for k, n in Counter((r["wall"][0][0], r["roof"][0][0]) for r in found.values()).most_common(20)],
            "eave": percentiles([r["eave"] for r in found.values()]), "ridge": percentiles([r["ridge"] for r in found.values()]), "roof_slope": percentiles([r["slope"] for r in found.values()]),
            "materials_per_house": percentiles([r["materials"] for r in found.values()]), "beam_share": percentiles([round(100 * r["narrow_share"]) for r in found.values()]),
            "wall_scale": {k: {"houses": len(v), "u": middle([q[0] for q in v]), "v": middle([q[1] for q in v])} for k, v in sorted(scale.items(), key=lambda q: -len(q[1]))[:60] if len(v) >= 2},
            "other_rooms": {"count": len(deep), "floor_m2": percentiles([floor[s] / 1e4 for s in deep if floor[s] > 1e4]), "height": percentiles([boxes[s][1][1] - boxes[s][0][1] for s in deep])},
            "portal_pairs": len(surveyed["portals"]), "sectors": len(boxes), "land": surveyed["land"], "details": details(surveyed, objects, sectors_of)}
