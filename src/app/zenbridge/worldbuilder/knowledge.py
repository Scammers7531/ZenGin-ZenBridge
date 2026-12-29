"""Biblioteka wiedzy: reguły liczbowe z lokalnych światów ZEN użytkownika.

Wejściem są pliki z jego własnej instalacji; wyjściem wyłącznie statystyki (rozkłady, liczności, nazwy materiałów i modeli jako
identyfikatory). Do wyniku nie trafia żadna geometria, tekstura ani układ mapy, z których dałoby się odtworzyć świat.
Jednostki: centymetry gry (100 = 1 m).
"""
import math
import re
from array import array
from collections import Counter, defaultdict

VEGETATION = {
    "tree": ("TREE", "BAUM", "PALM", "TANNE", "BIRKE"),
    "bush": ("BUSH", "BUSCH", "UNTERHOLZ", "HEDGE"),
    "plant": ("GRASS", "WEED", "FARN", "FERN", "PLANT", "FLOWER", "MUSHROOM", "WHEAT", "REED", "SCHILF"),
    "stone": ("STONE", "ROCK", "STEIN", "FELS"),
}
ROOM_TOKENS = ("BED", "CHEST", "CHAIR", "THRONE", "BENCH", "TABLE", "BOOK", "SHELF", "OVEN", "HEARTH", "STOVE", "CAULDRON", "KESSEL", "FIREPLACE", "CHIMNEY",
               "ANVIL", "FORGE", "COOL", "GRIND", "LAB", "ALCH", "RUNE", "BARREL", "BASKET", "CRATE", "BOX", "TORCH", "CANDLE", "LAMP",
               "LANTERN", "CHANDEL", "SMOKE", "BARBQ", "INNOS", "SHRINE", "SKELETON", "CARPET", "PICTURE", "CURTAIN", "DOOR", "LADDER", "BUCKET", "CUPBOARD", "WARDROBE")


def percentiles(values, points=(5, 25, 50, 75, 95)):
    if not len(values):
        return None
    v = sorted(values)
    return {f"p{p}": round(v[min(len(v) - 1, int(p / 100 * len(v)))], 1) for p in points} | {"n": len(v)}


def weighted(pairs, points=(5, 25, 50, 75, 95)):
    pairs = sorted(pairs)
    total = sum(w for _, w in pairs)
    out, acc, k = {}, 0.0, 0
    for value, w in pairs:
        acc += w
        while k < len(points) and acc >= points[k] / 100 * total:
            out[f"p{points[k]}"] = round(value, 1)
            k += 1
    return out


def stream(path):
    """Kolejne ściany: (materiał, numery wierzchołków, punkty, uv). Współrzędne leżą w tablicach, więc świat z ponad milionem ścian mieści się na komputerze z 4 GB."""
    v, t, material = array("f"), array("f"), ""
    with open(path, encoding="latin-1") as f:
        for line in f:
            head = line[:2]
            if head == "v ":
                v.extend(map(float, line.split()[1:4]))
            elif head == "vt":
                t.extend(map(float, line.split()[1:3]))
            elif head == "us":
                material = line.split(None, 1)[1].strip()
            elif head == "f ":
                numbers, points, uv = [], [], []
                for corner in line.split()[1:]:
                    q = corner.split("/")
                    n = int(q[0]) - 1
                    numbers.append(n)
                    points.append((v[3 * n], v[3 * n + 1], v[3 * n + 2]))
                    if len(q) > 1 and q[1]:
                        k = 2 * (int(q[1]) - 1)
                        uv.append((t[k], t[k + 1]))
                yield material, numbers, points, uv


def split_material(name):
    """('S'|'P'|'', sektor lub (a, b), nazwa bez prefiksu)."""
    up = name.upper()
    if up[:2] == "P:" or up[:3] in ("PN:", "PI:"):
        a, _, b = up.split(":", 1)[1].partition("_")
        return "P", (a, b), up
    if up.startswith("S:"):
        sector, _, rest = up[2:].partition("_")
        return "S", sector, rest
    return "", None, up


class Ground:
    """Najwyższa powierzchnia skierowana w górę nad punktem XZ, z siatki kubełków. Trójkąty leżą w tablicach, a kubełki trzymają ich numery."""

    def __init__(self, cell=1000.0):
        self.cell, self.grid = cell, {}
        self.data, self.kind, self.names = array("f"), array("H"), []
        self.numbers = {}

    def add(self, a, b, c, slope, material):
        s, index = self.cell, len(self.kind)
        self.data.extend((*a, *b, *c, slope))
        if material not in self.numbers:
            self.numbers[material] = len(self.names)
            self.names.append(material)
        self.kind.append(self.numbers[material])
        for i in range(int(min(a[0], b[0], c[0]) // s), int(max(a[0], b[0], c[0]) // s) + 1):
            for k in range(int(min(a[2], b[2], c[2]) // s), int(max(a[2], b[2], c[2]) // s) + 1):
                bucket = self.grid.get((i, k))
                if bucket is None:
                    bucket = self.grid[i, k] = array("I")
                bucket.append(index)

    def below(self, x, y, z, reach):
        best, d = None, self.data
        for index in self.grid.get((int(x // self.cell), int(z // self.cell)), ()):
            ax, ay, az, bx, by, bz, cx, cy, cz, slope = d[10 * index:10 * index + 10]
            area = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
            if abs(area) < 1e-9:
                continue
            u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / area
            v = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / area
            if u < -1e-6 or v < -1e-6 or u + v > 1 + 1e-6:
                continue
            h = u * ay + v * by + (1 - u - v) * cy
            if y - reach <= h <= y + reach and (best is None or h > best[0]):
                best = (h, slope, self.names[self.kind[index]])
        return best


def geometry_rules(obj, water_names):
    ground = Ground()
    outdoor, by_material, edges, uv_scale = defaultdict(float), defaultdict(list), array("f"), defaultdict(list)
    sector_floor, sector_box, sector_mats, portals = defaultdict(float), {}, defaultdict(Counter), defaultdict(list)
    borders, edge_owner = Counter(), {}
    tri_count = total = 0
    for material, vi, pts, t in stream(obj):
        total += 1
        kind, sector, name = split_material(material)
        n = [0.0, 0.0, 0.0]
        for i, p in enumerate(pts):  # Newell
            q = pts[(i + 1) % len(pts)]
            n[0] += (p[1] - q[1]) * (p[2] + q[2])
            n[1] += (p[2] - q[2]) * (p[0] + q[0])
            n[2] += (p[0] - q[0]) * (p[1] + q[1])
        size = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
        if size < 1.0:
            continue
        area, up = size / 2, -n[1] / size  # normalna strony widocznej jest przeciwna do iloczynu wektorowego
        if kind == "P":
            portals[sector].append(pts)
            continue
        if kind == "S":
            lo, hi = sector_box.get(sector, ([math.inf] * 3, [-math.inf] * 3))
            for p in pts:
                for i in range(3):
                    lo[i], hi[i] = min(lo[i], p[i]), max(hi[i], p[i])
            sector_box[sector] = (lo, hi)
            sector_mats[sector][name] += area
            if up > 0.9:
                sector_floor[sector] += area
            continue
        if name in water_names:
            outdoor["__water"] += area if up > 0.5 else 0
            continue
        slope = math.degrees(math.acos(max(-1.0, min(1.0, up))))
        by_material[name].append((slope, area))
        if len(t) == len(pts):
            uv_area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(t, t[1:] + t[:1]))) / 2
            if uv_area > 1e-6:
                uv_scale[name].append((math.sqrt(area / uv_area), area))
        if up > 0.17:
            tri_count += 1
            for i in range(1, len(pts) - 1):
                ground.add(pts[0], pts[i], pts[i + 1], slope, name)
            for i, a in enumerate(vi):
                b = vi[(i + 1) % len(vi)]
                edges.append(math.dist(pts[i], pts[(i + 1) % len(pts)]))
                key = a << 32 | b if a < b else b << 32 | a
                other = edge_owner.pop(key, None)
                if other is None:
                    edge_owner[key] = name
                elif other != name:
                    borders[tuple(sorted((other, name)))] += 1
    materials = []
    for name, pairs in by_material.items():
        area = sum(a for _, a in pairs)
        flat = sum(a for s, a in pairs if s < 80)
        materials.append({"name": name, "area_m2": round(area / 1e4), "ground_share": round(flat / area, 2), "slope": weighted(pairs),
                          "uv_units_per_repeat": weighted(uv_scale[name]).get("p50") if uv_scale[name] else None, "polygons": len(pairs)})
    materials.sort(key=lambda m: -m["area_m2"])
    rooms = []
    for sector, (lo, hi) in sector_box.items():
        rooms.append({"floor_m2": sector_floor[sector] / 1e4, "height": hi[1] - lo[1], "w": hi[0] - lo[0], "d": hi[2] - lo[2]})
    openings = []
    for pair, polys in portals.items():
        for pts in polys:
            lo, hi = [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]
            openings.append((math.hypot(hi[0] - lo[0], hi[2] - lo[2]), hi[1] - lo[1]))
    doors = [(w, h) for w, h in openings if 60 <= w <= 400 and 150 <= h <= 450]
    summary = {
        "polygons": total,
        "ground": {"edge_length": percentiles(edges), "polygons": tri_count, "slope_all": weighted([p for v in by_material.values() for p in v if p[0] < 80])},
        "water_m2": round(outdoor["__water"] / 1e4),
        "materials_top": materials[:60],
        "material_borders_top": [{"pair": list(k), "edges": n} for k, n in borders.most_common(40)],
        "rooms": {"count": len(rooms), "floor_m2": percentiles([r["floor_m2"] for r in rooms if r["floor_m2"] > 1]), "height": percentiles([r["height"] for r in rooms]),
                  "long_side": percentiles([max(r["w"], r["d"]) for r in rooms]), "short_side": percentiles([min(r["w"], r["d"]) for r in rooms])},
        "openings": {"portal_polygons": len(openings), "door_like_width": percentiles([w for w, _ in doors]), "door_like_height": percentiles([h for _, h in doors])},
    }
    return summary, ground


def classify(visual):
    v = visual.upper()
    for kind, words in VEGETATION.items():
        if any(w in v for w in words):
            return kind
    return None


def nearest(points, cell=2000.0):
    grid = defaultdict(list)
    for p in points:
        grid[int(p[0] // cell), int(p[2] // cell)].append(p)
    out = []
    for p in points:
        i, k = int(p[0] // cell), int(p[2] // cell)
        best = min((math.hypot(p[0] - q[0], p[2] - q[2]) for a in (-1, 0, 1) for b in (-1, 0, 1) for q in grid.get((i + a, k + b), ()) if q is not p), default=None)
        if best is not None:
            out.append(best)
    return out


def object_rules(objects, ground):
    groups, visuals = defaultdict(list), defaultdict(Counter)
    for o in objects:
        if o.get("visual") and o["type"] != "zCVobLevelCompo":
            kind = classify(o["visual"])
            if kind:
                groups[kind].append(o["position"])
                visuals[kind][re.sub(r"\.(3DS|MMS|ASC|MDS)$", "", o["visual"].upper())] += 1
    out = {}
    for kind, points in groups.items():
        slopes, mats, sink = [], Counter(), []
        for x, y, z in points:
            hit = ground.below(x, y, z, 800.0)
            if hit:
                slopes.append(hit[1])
                mats[hit[2]] += 1
                sink.append(y - hit[0])
        out[kind] = {"count": len(points), "distinct_models": len(visuals[kind]), "nearest_neighbour": percentiles(nearest(points)), "slope": percentiles(slopes),
                     "ground_found": len(slopes), "origin_above_ground": percentiles(sink), "ground_materials": mats.most_common(12), "models": visuals[kind].most_common(15)}
    return out


def room_rules(objects, sectors_of):
    """Co stoi razem w pomieszczeniach: liczność i współwystępowanie kategorii wyposażenia w obrębie sektora."""
    rooms = defaultdict(Counter)
    lights = Counter()
    for o, sectors in zip(objects, sectors_of):
        if not sectors:
            continue
        room = sectors[0]
        if o["type"] == "zCVobLight":
            lights[room] += 1
            continue
        text = f"{o.get('visual') or ''} {o.get('name') or ''}".upper()
        for token in ROOM_TOKENS:
            if token in text:
                rooms[room][token] += 1
                break
    single, pairs, amount = Counter(), Counter(), defaultdict(list)
    for tokens in rooms.values():
        names = sorted(tokens)
        for i, a in enumerate(names):
            single[a] += 1
            amount[a].append(tokens[a])
            for b in names[i + 1:]:
                pairs[a, b] += 1
    n = len(rooms) or 1
    strong = [{"pair": list(p), "rooms": c, "lift": round(c * n / (single[p[0]] * single[p[1]]), 2)} for p, c in pairs.items() if c >= 3]
    strong.sort(key=lambda r: (-r["lift"], -r["rooms"]))
    return {"rooms_with_equipment": len(rooms), "presence": single.most_common(30), "typical_amount": {k: percentiles(v, (50, 95)) for k, v in amount.items() if len(v) >= 3},
            "co_occurrence": strong[:40], "lights_per_lit_room": percentiles(list(lights.values()))}


def waynet_rules(points, edges):
    where = {p["name"]: p["position"] for p in points}
    lengths, slopes, degree = [], [], Counter()
    for a, b in edges:
        if a in where and b in where:
            p, q = where[a], where[b]
            flat = math.hypot(p[0] - q[0], p[2] - q[2])
            lengths.append(math.dist(p, q))
            slopes.append(math.degrees(math.atan2(abs(p[1] - q[1]), max(flat, 1.0))))
            degree[a] += 1
            degree[b] += 1
    return {"points": len(points), "edges": len(lengths), "edge_length": percentiles(lengths), "edge_slope": percentiles(slopes),
            "degree": dict(sorted(Counter(degree[p["name"]] for p in points).items()))}
