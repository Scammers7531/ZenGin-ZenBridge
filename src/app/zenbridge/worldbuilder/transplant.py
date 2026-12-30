"""Przenoszenie fragmentu jednego świata do drugiego: siatka z sektorami, obiekty z rodzicami i właściwościami, WayNet i lista zależności.

Fragment opisują zwykłe dane (ściany oraz operacje changeset), więc moduł nie zna programu. Układ fragmentu: środek pomieszczenia w (0, 0),
poziom gruntu wokół budynku w źródle na y = 0.
"""
import math
from collections import Counter, defaultdict

from . import furnish
from .mesh import Mesh, clip, newell, subtract_prism

GROUND = ("GRASS", "GROUND", "WASTELAND", "PATH", "MOUNTAIN", "FOREST", "GREENSTONES", "DIRT", "SNOW", "WALDBODEN", "KIES", "SEESAND", "SEESTRAND", "BODEN_0")
SKIRT = 160.0  # o tyle przedłużamy mury w dół, żeby nierówny grunt nie odsłonił szczeliny
FINE = 240.0  # najdłuższa krawędź gruntu w strefie wyrównania


def facing(points):
    n = newell(points)
    size = math.sqrt(sum(c * c for c in n)) or 1.0
    return tuple(-c / size for c in n)


def is_ground(material, points):
    name = material.upper()
    return facing(points)[1] > 0.35 and any(w in name for w in GROUND) and "BODENDIELEN" not in name


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def objects_inside(ops, lo, hi, extra=()):
    """Operacje add obiektów w prostopadłościanie, razem z całymi poddrzewami; extra: nazwy obiektów spoza niego, które też mają iść."""
    wanted, extra = set(), {n.upper() for n in extra}
    for o in ops:
        if o["op"] != "add" or o["type"] in ("zCVobLevelCompo", "zCVobStartpoint") or "zCZone" in o["type"] and o["type"].endswith("Default"):
            continue
        inside = all(lo[a] <= o["position"][a] <= hi[a] for a in range(3))
        if inside or o.get("parent") in wanted or o["name"] and o["name"].upper() in extra:
            wanted.add(o["key"])
    return [o for o in ops if o["op"] == "add" and o["key"] in wanted]


def dependencies(ops, chosen):
    """Powiązania po nazwach, które przeniesienie by zerwało: czego fragment potrzebuje i kto spoza niego go używa."""
    keys, names = {o["key"] for o in chosen}, defaultdict(list)
    for o in ops:
        if o["op"] == "add" and o["name"]:
            names[o["name"].upper()].append(o)
    mine = {o["name"].upper() for o in chosen if o["name"]}
    needs, used_by, scripts = [], [], set()
    for o in ops:
        if o["op"] != "add":
            continue
        for field, value in o["properties"].items():
            if field == "instance":  # instancja przedmiotu, a nie odwołanie do obiektu
                continue
            for text in _strings(value):
                name = text.strip().upper()
                if not name:
                    continue
                if o["key"] in keys:
                    if field.endswith("_function") or field in ("condition_function", "on_state_change_function"):
                        scripts.add(text.strip())
                    elif name in names and name not in mine:
                        needs.append({"object": o["name"] or o["visual"], "type": o["type"], "field": field, "missing": text.strip(), "missing_type": names[name][0]["type"]})
                elif name in mine and not field.endswith("_function"):
                    used_by.append({"object": o["name"] or o["visual"], "type": o["type"], "field": field, "uses": text.strip()})
    return {"needs": needs, "used_by_outside": used_by, "script_functions": sorted(scripts)}


def rotate_matrix(r, yaw):
    s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    return [round(v, 7) for v in (c * r[0] + s * r[6], c * r[1] + s * r[7], c * r[2] + s * r[8], r[3], r[4], r[5], -s * r[0] + c * r[6], -s * r[1] + c * r[7], -s * r[2] + c * r[8])]


def rotate_quaternion(q, yaw):
    """q = [x, y, z, w] klucza movera po obrocie świata wokół pionu. ZenGin trzyma tu obrót odwrotny do macierzy obiektu (25 z 25 obróconych moverów NEWWORLD, E34), więc składa się z prawej, sprzężony."""
    s, c = math.sin(math.radians(yaw) / 2), math.cos(math.radians(yaw) / 2)
    x, y, z, w = q
    return [c * x + s * z, c * y - s * w, c * z - s * x, c * w + s * y]


def placed(p, anchor, target, yaw):
    x, z = furnish.turn(p[0] - anchor[0], p[2] - anchor[2], yaw)
    return [round(target[0] + x, 4), round(target[1] + p[1] - anchor[1], 4), round(target[2] + z, 4)]


def move_ops(ops, anchor, target, yaw, tag, prefix=""):
    """Operacje fragmentu w układzie świata docelowego; tag odróżnia klucze, prefix nazwy waypointów."""
    out, keys = [], {o["key"] for o in ops if o["op"] == "add"}
    for o in ops:
        if o["op"] == "add":
            fields, properties = dict(o["fields"]), dict(o["properties"])
            box = fields["bbox"]
            corners = [placed((x, y, z), anchor, target, yaw) for x in (box["min"][0], box["max"][0]) for y in (box["min"][1], box["max"][1]) for z in (box["min"][2], box["max"][2])]
            fields["bbox"] = {"min": [min(c[a] for c in corners) for a in range(3)], "max": [max(c[a] for c in corners) for a in range(3)]}
            if isinstance(properties.get("keyframes"), list):  # klucze movera są w układzie świata
                properties["keyframes"] = [{**k, "position": placed(k["position"], anchor, target, yaw), "rotation": rotate_quaternion(k["rotation"], yaw)} for k in properties["keyframes"]]
            out.append({**o, "key": f"{tag}|{o['key']}", "parent": f"{tag}|{o['parent']}" if o.get("parent") in keys else None, "position": placed(o["position"], anchor, target, yaw),
                        "rotation": rotate_matrix(o["rotation"], yaw), "fields": fields, "properties": properties})
        elif o["op"] == "wp_add":
            dx, dz = furnish.turn(o["direction"][0], o["direction"][2], yaw)
            out.append({**o, "name": prefix + o["name"], "position": placed(o["position"], anchor, target, yaw), "direction": [round(dx, 6), o["direction"][1], round(dz, 6)]})
        else:
            out.append({**o, "a": prefix + o["a"], "b": prefix + o["b"]})
    return out


def centre_key(points):
    return tuple(round(sum(p[a] for p in points) / len(points), 1) for a in range(3))


def cut_out(faces, lo, hi, room_lo, room_hi, room=frozenset()):
    """Ściany (materiał, punkty, uv) przycięte do prostopadłościanu lo..hi wokół pomieszczenia room_lo..room_hi. Zwraca (budynek, grunt źródła).

    room: centre_key ścian należących do sektora. Klepisko ma materiał gruntu, a jest podłogą: bez niego sektor się nie zamyka."""
    planes = [(1, 0, 0, hi[0]), (-1, 0, 0, -lo[0]), (0, 1, 0, hi[1]), (0, -1, 0, -lo[1]), (0, 0, 1, hi[2]), (0, 0, -1, -lo[2])]
    house, ground = [], []
    for material, points, uv in faces:
        if material.upper() == "GHOSTOCCLUDER":
            continue
        rest = ([tuple(p) for p in points], [tuple(t) for t in uv])
        for plane in planes:
            rest = clip(*rest, plane, keep_inside=True)
            if rest is None:
                break
        if rest and sum(c * c for c in newell(rest[0])) > 1.0:
            c = [sum(p[a] for p in rest[0]) / len(rest[0]) for a in range(3)]
            over = c[1] > room_lo[1] + 120 and all(room_lo[a] - 120 < c[a] < room_hi[a] + 120 for a in (0, 2))  # śnieg albo darń na dachu to nie grunt
            mine = centre_key(points) in room
            (ground if is_ground(material, points) and not over and not mine else house).append((material, *rest))
    return _whole_pieces(house, lo, hi, room_lo, room_hi), ground


def _whole_pieces(house, lo, hi, room_lo, room_hi):
    """Bez kikutów: części leżące poza obrysem pomieszczenia i ucięte granicą wycinania (sąsiedni płot, mur) zostają w źródle."""
    key = lambda p: tuple(round(v) for v in p)  # noqa: E731
    parent = {}

    def root(k):
        while parent.setdefault(k, k) != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k
    for _, points, _ in house:
        for p in points[1:]:
            parent[root(key(p))] = root(key(points[0]))
    keep, cut = set(), set()
    for _, points, _ in house:
        r = root(key(points[0]))
        if any(all(room_lo[a] - 45 < p[a] < room_hi[a] + 45 for a in (0, 2)) for p in points):
            keep.add(r)
        if any(abs(p[a] - e[a]) < 0.5 for p in points for a in (0, 2) for e in (lo, hi)):
            cut.add(r)

    def stays(points):
        r = root(key(points[0]))
        if r not in cut:
            return True
        # część przyrośnięta do budynku, ale ucięta: nisko poza murem to płot, wyżej okap albo dach
        aside = all(any(not room_lo[a] - 45 < p[a] < room_hi[a] + 45 for a in (0, 2)) for p in points)
        return r in keep and not (aside and max(p[1] for p in points) < room_lo[1] + 200)
    return [f for f in house if stays(f[1])]


def ground_level(ground, lo, hi):
    """Poziom gruntu przy budynku w źródle: mediana wierzchołków gruntu ważona liczbą; bez gruntu: podłoga."""
    ys = sorted(p[1] for _, points, _ in ground for p in points if lo[1] - 300 <= p[1] <= hi[1])
    return ys[len(ys) // 2] if ys else lo[1]


def skirts(house, level, room=frozenset()):
    """Pionowe przedłużenia dolnych krawędzi zewnętrznych murów. Liczą się tylko inne mury: krawędź wspólna z podłogą albo progiem też kończy się
    nad gruntem. Ściany pomieszczenia (room) są pominięte, bo przez przedłużenie pod progiem sektor wylałby się na zewnątrz."""
    count, owner = Counter(), {}
    key = lambda p: tuple(round(v) for v in p)  # noqa: E731
    for material, points, _ in house:
        if abs(facing(points)[1]) > 0.2 or material.upper().startswith("P:") or centre_key(points) in room:
            continue
        for a, b in zip(points, points[1:] + points[:1]):
            count[key(a), key(b)] += 1
            owner[key(a), key(b)] = (material, points, a, b)
    out = Mesh()
    for (a, b), n in count.items():
        if count.get((b, a)) or n > 1:
            continue
        material, points, p, q = owner[a, b]
        side = facing(points)
        if math.dist((p[0], p[2]), (q[0], q[2])) < 1.0:
            continue
        if max(p[1], q[1]) > level + 60 or (p[1] + q[1]) / 2 > sum(v[1] for v in points) / len(points):
            continue  # górna krawędź albo krawędź wysoko nad gruntem
        low = min(p[1], q[1], level) - SKIRT
        out.poly(material, [p, q, (q[0], low, q[2]), (p[0], low, p[2])], side, 400.0)
    return out.faces


def _halve(points, uv, longest):
    """Podział trójkąta w środkach zbyt długich krawędzi. Decyduje tylko długość krawędzi w rzucie, więc sąsiedzi dzielą się tak samo."""
    middle = []
    for i in range(3):
        a, b = points[i], points[(i + 1) % 3]
        if math.dist((a[0], a[2]), (b[0], b[2])) > longest:
            s, t = uv[i], uv[(i + 1) % 3]
            middle.append((tuple((a[k] + b[k]) / 2 for k in range(3)), tuple((s[k] + t[k]) / 2 for k in (0, 1))))
        else:
            middle.append(None)
    v = list(zip(points, uv))
    cut = [i for i in range(3) if middle[i]]
    if not cut:
        return [(points, uv)]
    if len(cut) == 3:
        m = middle
        parts = [(v[0], m[0], m[2]), (m[0], v[1], m[1]), (m[2], m[1], v[2]), (m[0], m[1], m[2])]
    elif len(cut) == 1:
        i = cut[0]
        parts = [(v[i], middle[i], v[(i + 2) % 3]), (middle[i], v[(i + 1) % 3], v[(i + 2) % 3])]
    else:
        whole = next(i for i in range(3) if not middle[i])  # krawędź bez podziału: v[whole]-v[whole+1]
        a, b, c = v[whole], v[(whole + 1) % 3], v[(whole + 2) % 3]
        bc, ca = middle[(whole + 1) % 3], middle[(whole + 2) % 3]
        parts = [(a, b, bc), (a, bc, ca), (ca, bc, c)]
    return [([p[0] for p in part], [p[1] for p in part]) for part in parts]


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def level_ground(faces, distance, level, flat=220.0, blend=700.0):
    """Wyrównuje grunt pod budynek. faces: [(materiał, punkty, uv)] gruntu; distance(x, z): odległość od obrysu budynku.

    Trójkąty w strefie są zagęszczane, wierzchołki do flat od obrysu trafiają na level, dalej przejście jest łagodne. Poza strefą nic się nie zmienia."""
    out, moved = [], 0.0
    for material, points, uv in faces:
        near = min(distance(p[0], p[2]) for p in [*points, tuple(sum(q[a] for q in points) / len(points) for a in range(3))])
        span = max(math.dist((a[0], a[2]), (b[0], b[2])) for a in points for b in points)
        if near - span > flat + blend:
            out.append((material, points, uv))
            continue
        pieces = [([points[0], points[i], points[i + 1]], [uv[0], uv[i], uv[i + 1]]) for i in range(1, len(points) - 1)]
        for _ in range(5):
            pieces = [q for p in pieces for q in _halve(*p, FINE)]
        for tri, tex in pieces:
            new = []
            for p in tri:
                w = 1.0 - smooth((distance(p[0], p[2]) - flat) / blend)
                moved = max(moved, abs(level - p[1]) * w)
                new.append((p[0], p[1] + (level - p[1]) * w, p[2]))
            out.append((material, new, tex))
    return out, moved


def under_floors(floors, level):
    """(poziom gruntu, podłogi do wycięcia). Grunt przechodzi tuż pod podłogą parteru, więc pod progiem nie ma szpary; wycinamy go tylko nad piwnicą."""
    lows = [min(p[1] for p in f) for f in floors]
    under = min([level, *(y for y in lows if y > level - 60)]) - 4.0
    return under, [f for f, y in zip(floors, lows) if y < under]


def cut_under_floors(ground, floors, reach=600.0):
    """Usuwa grunt dokładnie pod podłogami pomieszczeń (wypukłe wielokąty), żeby nie wchodził do środka ani do piwnicy."""
    for points in floors:
        flat = [(p[0], p[2]) for p in points]
        cx, cz = sum(p[0] for p in flat) / len(flat), sum(p[1] for p in flat) / len(flat)
        planes = []
        for a, b in zip(flat, flat[1:] + flat[:1]):
            nx, nz = b[1] - a[1], a[0] - b[0]
            size = math.hypot(nx, nz)
            if size < 0.5:
                continue
            nx, nz = nx / size, nz / size
            d = nx * a[0] + nz * a[1]
            if nx * cx + nz * cz > d:
                nx, nz, d = -nx, -nz, -d
            planes.append((nx, 0.0, nz, d))
        if len(planes) >= 3:
            subtract_prism(ground, planes, only=lambda m, p: min(math.dist((q[0], q[2]), (cx, cz)) for q in p) < reach)  # noqa: B023
