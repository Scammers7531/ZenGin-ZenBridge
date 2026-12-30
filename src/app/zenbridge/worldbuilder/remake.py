"""Jak przebudowano istniejącą mapę: porównanie świata z jego pierwowzorem według rzeczywistego pokrycia powierzchni.

Każdy kawałek nowej powierzchni odpowiada najwyżej jednemu kawałkowi dawnej i odwrotnie, więc udziały po obu stronach sumują się do całości:
  świat     = zachowane + przemapowane + przemalowane + doszyte + nowe
  pierwowzór = zachowane + przemapowane + przemalowane + usunięte
Ściany leżą na sobie, gdy ich płaszczyzny się pokrywają (odległość w narożnikach części wspólnej), a pole części wspólnej liczy przycinanie
wielokątów. Dlatego inny podział na trójkąty niczego nie zmienia, a powiększona lub odkształcona ściana jest zachowana tylko tam, gdzie naprawdę
pokrywa dawną. Mapowanie jest to samo, gdy w każdym narożniku części wspólnej UV są równe z dokładnością do całych powtórzeń tekstury.
Skupiska zmian liczą się w kaflach: pole każdej ściany i każdej jej zmienionej części jest dzielone wzdłuż granic kafli tam, gdzie naprawdę leży,
więc wynik nie zależy od kolejności wierzchołków ani od podziału na trójkąty (audyt 2026-12-30).
Wynik to udziały, materiały i skupiska zmian, czyli statystyka technik, a nie geometria.
"""
import math
from array import array
from collections import Counter, defaultdict

from .architecture import shape, spread
from .knowledge import split_material, stream

STEP = 2.0  # kubełek klucza dokładnego dopasowania
NEAR = 1.0  # tolerancja położenia: zapis ASCII i ponowna kompilacja przesuwają wierzchołki o ułamki centymetra
UV_NEAR = 0.02  # tolerancja UV w powtórzeniach tekstury
CRUMB = 1.0  # cm²: mniejsze resztki przycinania są pomijane jako kawałki, ale ich pole nie ginie (liczy się jako niedopasowane)
TILE = 4000.0


def _key(points):
    return hash(tuple(sorted((round(p[0] / STEP), round(p[1] / STEP), round(p[2] / STEP)) for p in points)))


def _corners(points):
    return [hash((round(p[0] / STEP), round(p[1] / STEP), round(p[2] / STEP))) for p in points]


def _axes(normal):
    """Dwie osie rzutu, w którym ściana jest najmniej ściśnięta, i oś pominięta."""
    a = max(range(3), key=lambda i: abs(normal[i]))
    return ((1, 2), (0, 2), (0, 1))[a], a


def _flat_area(points, i, j):
    return sum(a[i] * b[j] - b[i] * a[j] for a, b in zip(points, points[1:] + points[:1])) / 2


def _split(points, i, j, a, b, sign):
    """(część wewnątrz, część na zewnątrz) wypukłego wielokąta względem prostej a-b w rzucie (i, j)."""
    ex, ey = b[i] - a[i], b[j] - a[j]
    length = math.hypot(ex, ey)
    if length < 1e-6:
        return points, []
    side = [((p[j] - a[j]) * ex - (p[i] - a[i]) * ey) * sign / length for p in points]
    if min(side) >= -1e-3:
        return points, []
    if max(side) <= 1e-3:
        return [], points
    inside, outside = [], []
    for n, p in enumerate(points):
        q, sp, sq = points[(n + 1) % len(points)], side[n], side[(n + 1) % len(points)]
        if sp >= 0:
            inside.append(p)
        if sp <= 0:
            outside.append(p)
        if (sp > 0 > sq) or (sp < 0 < sq):
            u = sp / (sp - sq)
            c = tuple(x + u * (y - x) for x, y in zip(p, q))
            inside.append(c)
            outside.append(c)
    return (inside if len(inside) > 2 else []), (outside if len(outside) > 2 else [])


def _cut(points, by, i, j):
    """(część wspólna, [reszta w wypukłych kawałkach]) dwóch wypukłych wielokątów w rzucie (i, j)."""
    sign, rest = 1.0 if _flat_area(by, i, j) > 0 else -1.0, []
    for a, b in zip(by, by[1:] + by[:1]):
        points, out = _split(points, i, j, a, b, sign)
        if out:
            rest.append(out)
        if not points:
            break
    return points, rest


def _convex(points, normal):
    """Podział na wypukłe kawałki: zwykle [points]; ściana wklęsła jest cięta na trójkąty metodą uszu."""
    (i, j), _ = _axes(normal)
    points = [p for p, q in zip(points, points[1:] + points[:1]) if math.dist(p, q) > 1e-4]
    if len(points) < 4:
        return [points] if len(points) == 3 else []
    way = 1.0 if _flat_area(points, i, j) > 0 else -1.0
    turn = lambda a, b, c: ((b[i] - a[i]) * (c[j] - a[j]) - (b[j] - a[j]) * (c[i] - a[i])) * way  # noqa: E731
    if all(turn(points[n - 2], points[n - 1], points[n]) >= -1.0 for n in range(len(points))):
        return [points]
    out = []
    while len(points) > 3:
        for n in range(len(points)):
            a, b, c = points[n - 1], points[n], points[(n + 1) % len(points)]
            if turn(a, b, c) > 0 and not any(turn(a, b, p) > 0 and turn(b, c, p) > 0 and turn(c, a, p) > 0 for p in points if p not in (a, b, c)):
                break
        out.append([a, b, c])
        points = points[:n] + points[n + 1:]
    return [*out, points]


def _mapping(points, uv, i, j):
    """UV jako funkcja afiniczna rzutu: (u0, ui, uj, v0, vi, vj) dopasowana do wszystkich wierzchołków naraz, więc bez wyróżnionego; None, gdy ściana nie ma UV."""
    if len(uv) != len(points):
        return None
    x, y = (sum(p[a] for p in points) / len(points) for a in (i, j))
    flat = [(p[i] - x, p[j] - y) for p in points]
    xx, yy, xy = sum(a * a for a, _ in flat), sum(b * b for _, b in flat), sum(a * b for a, b in flat)
    d = xx * yy - xy * xy
    if d < 1e-6:
        return None
    out = []
    for c in (0, 1):
        middle = sum(t[c] for t in uv) / len(uv)
        sx, sy = sum(a * (t[c] - middle) for (a, _), t in zip(flat, uv)), sum(b * (t[c] - middle) for (_, b), t in zip(flat, uv))
        gi, gj = (sx * yy - sy * xy) / d, (sy * xx - sx * xy) / d
        out += [middle - gi * x - gj * y, gi, gj]
    return out


def _same_uv(pairs):
    """pairs: [((u, v) nowe, (u, v) dawne)] w tych samych punktach. Wspólne przesunięcie o całe powtórzenia nie zmienia obrazu."""
    shift = None
    for new, old in pairs:
        d = (new[0] - old[0], new[1] - old[1])
        if shift is None:
            shift = (round(d[0]), round(d[1]))
        if abs(d[0] - shift[0]) > UV_NEAR or abs(d[1] - shift[1]) > UV_NEAR:
            return False
    return True


class _Store:
    """Ściany pierwowzoru w tablicach: punkty z UV, normalna, materiał, pole."""

    def __init__(self):
        self.data, self.first, self.size, self.kind, self.normal, self.area = array("f"), array("I"), array("B"), array("H"), array("f"), array("d")

    def add(self, points, uv, normal, kind, area):
        self.first.append(len(self.data) // 5)
        self.size.append(len(points))
        self.kind.append(kind)
        self.normal.extend(normal)
        self.area.append(area)
        for n, p in enumerate(points):
            self.data.extend((*p, *(uv[n] if len(uv) == len(points) else (math.nan, math.nan))))

    def get(self, k):
        f, d = 5 * self.first[k], self.data
        rows = [d[f + 5 * n:f + 5 * n + 5] for n in range(self.size[k])]
        uv = [(r[3], r[4]) for r in rows]
        return [(r[0], r[1], r[2]) for r in rows], uv if uv[0][0] == uv[0][0] else [], tuple(self.normal[3 * k:3 * k + 3])


class _Levels:
    """Indeks przestrzenny z poziomami według rozmiaru ściany, więc tafla morza i deska schodów szukane są tak samo tanio."""

    def __init__(self):
        self.levels = {}

    @staticmethod
    def box(points):
        return [min(p[a] for p in points) - NEAR for a in range(3)], [max(p[a] for p in points) + NEAR for a in range(3)]

    def add(self, k, points):
        lo, hi = self.box(points)
        level = max(7, math.ceil(math.log2(max(b - a for a, b in zip(lo, hi)))))
        cell, grid = 2.0 ** level, self.levels.setdefault(level, {})
        for x in range(int(lo[0] // cell), int(hi[0] // cell) + 1):
            for y in range(int(lo[1] // cell), int(hi[1] // cell) + 1):
                for z in range(int(lo[2] // cell), int(hi[2] // cell) + 1):
                    grid.setdefault((x, y, z), array("I")).append(k)

    def near(self, points):
        lo, hi = self.box(points)
        found = set()
        for level, grid in self.levels.items():
            cell = 2.0 ** level
            a, b = [int(v // cell) for v in lo], [int(v // cell) for v in hi]
            if (b[0] - a[0] + 1) * (b[1] - a[1] + 1) * (b[2] - a[2] + 1) > len(grid):
                for key, numbers in grid.items():
                    if all(a[n] <= key[n] <= b[n] for n in range(3)):
                        found.update(numbers)
                continue
            for x in range(a[0], b[0] + 1):
                for y in range(a[1], b[1] + 1):
                    for z in range(a[2], b[2] + 1):
                        found.update(grid.get((x, y, z), ()))
        return sorted(found)


def _match(face, store, k, left, same_only):
    """Dopasowuje wolne części ściany pierwowzoru k do niedopasowanych kawałków ściany; zmniejsza oba zapasy. Zwraca [(część wspólna, pole, czy to samo UV)]."""
    points, uv, normal = face["points"], face["uv"], face["normal"]
    old, old_uv, old_normal = store.get(k)
    (i, j), skip = _axes(old_normal)
    if sum(a * b for a, b in zip(normal, old_normal)) < 0.98 or abs(normal[skip]) < 0.3:
        return []
    if k not in left:
        left[k] = _convex(old, old_normal)
    free, plane, scale = left[k], sum(a * b for a, b in zip(old_normal, old[0])), 1.0 / abs(normal[skip])
    size = lambda part: abs(_flat_area(part, i, j)) * scale  # noqa: E731
    maps, work, done, found = None, face["pieces"], [], []
    while work:
        part = work.pop()
        for f, hole in enumerate(free):
            common, rest = _cut(part, hole, i, j)
            if not common or size(common) < CRUMB or any(abs(sum(a * b for a, b in zip(old_normal, p)) - plane) > NEAR for p in common):
                continue
            if maps is None:
                maps = [_mapping(points, uv, i, j), _mapping(old, old_uv, i, j)]
            if None in maps:
                equal = maps[0] is maps[1]  # obie bez UV
            else:
                equal = _same_uv([[(m[0] + m[1] * p[i] + m[2] * p[j], m[3] + m[4] * p[i] + m[5] * p[j]) for m in maps] for p in common])
            if same_only and not equal:
                continue
            found.append((common, size(common), equal))
            _, unused = _cut(hole, common, i, j)  # ten kawałek dawnej ściany jest już zajęty
            free[f:f + 1] = [r for r in unused if size(r) >= CRUMB]
            work += [r for r in rest if size(r) >= CRUMB]
            break
        else:
            done.append(part)
    face["pieces"] = done
    return found


def _twin(points, uv, normal, name, candidates, store, ids, used):
    """Numer wolnej ściany pierwowzoru o tych samych wierzchołkach, materiale i UV w każdym wierzchołku albo None."""
    for k in candidates:
        if used[k] or ids[store.kind[k]] != name or store.size[k] != len(points):
            continue
        old, old_uv, old_normal = store.get(k)
        if bool(uv) != bool(old_uv) or sum(a * b for a, b in zip(normal, old_normal)) < 0.98:  # druga strona ściany to inna ściana
            continue
        pairs, free = [], list(range(len(old)))
        for n, p in enumerate(points):
            m = min(free, key=lambda q: math.dist(p, old[q]))
            if math.dist(p, old[m]) > NEAR / 2:
                break
            free.remove(m)
            if uv:
                pairs.append((uv[n], old_uv[m]))
        if not free and _same_uv(pairs):
            return k
    return None


def _patches(faces, vertices):
    """Dla każdej ściany: czy jej płaski, spójny płat z tego samego materiału dotyka dawnej siatki. Płat, a nie ściana, bo środek inaczej pociętej ściany nie dotyka niczego."""
    parent, seen = list(range(len(faces))), {}

    def root(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n
    touches = []
    for n, face in enumerate(faces):
        corners = _corners(face["points"])
        touches.append(bool(face["covered"]) or any(c in vertices for c in corners))
        for c in corners:
            known = seen.setdefault((face["name"], c), [])
            for m in known:
                if sum(a * b for a, b in zip(face["normal"], faces[m]["normal"])) > 0.99999:
                    parent[root(n)] = root(m)
                    break
            else:
                known.append(n)
    joined = {root(n) for n, t in enumerate(touches) if t}
    return [root(n) in joined for n in range(len(faces))]


KINDS = ("kept", "remapped", "repainted")


def compare(base, made, where=None):
    """base, made: pliki OBJ; where: opcjonalny słownik, do którego trafią kafle {(i, k): [pole zmienione, całe pole]} w cm². Pola w m² oraz udziały w świecie i w pierwowzorze (oba bilanse sumują się do całości), materiały i skupiska zmian."""
    store, exact, vertices, names, base_area = _Store(), {}, set(), {}, 0.0
    for material, _, points, uv in stream(base):
        kind, _, name = split_material(material)
        area, normal = shape(points)
        if kind == "P" or not area:
            continue
        exact.setdefault(_key(points), array("I")).append(len(store.kind))
        store.add(points, uv, normal, names.setdefault(name, len(names)), area)
        vertices.update(_corners(points))
        base_area += area
    ids, used = list(names), bytearray(len(store.kind))
    world, old_side, total = Counter(), Counter(), 0.0
    paint, added, tiles, by_kind, waiting = Counter(), Counter(), defaultdict(lambda: [0.0, 0.0]), Counter(), []
    for material, _, points, uv in stream(made):
        kind, _, name = split_material(material)
        area, normal = shape(points)
        if kind == "P" or not area:
            continue
        total += area
        lies = spread(points, area, TILE)
        for tile, part in lies:
            tiles[tile][1] += part
        twin = _twin(points, uv, normal, name, exact.get(_key(points), ()), store, ids, used)
        if twin is not None:
            used[twin] = 1
            world["kept"] += area
            old_side["kept"] += store.area[twin]
            continue
        waiting.append({"points": points, "uv": uv, "normal": normal, "pieces": _convex(points, normal), "name": name, "kind": kind, "area": area, "covered": 0.0,
                        "tile": lies[0][0], "open": dict(lies) if len(lies) > 1 else None})  # open: pole jeszcze niedopasowane w każdym kaflu
    del exact
    index, left = _Levels(), {}
    for k in range(len(used)):
        if not used[k]:
            index.add(k, store.get(k)[0])
    # najpierw własny materiał z tym samym UV, potem z innym, na końcu cudzy: gorsze dopasowanie nie zajmie miejsca lepszego
    for own, same_only in ((True, True), (True, False), (False, False)):
        for face in waiting:
            number = names.get(face["name"], -1)
            if not face["pieces"] or own and number < 0:
                continue
            for k in index.near(face["points"]):
                if (store.kind[k] == number) != own or left.get(k) == []:
                    continue
                for piece, area, equal in _match(face, store, k, left, same_only):
                    what = "repainted" if not own else "kept" if equal else "remapped"
                    if not own:
                        paint[ids[store.kind[k]], face["name"]] += area
                    world[what] += area
                    old_side[what] += area
                    face["covered"] += area
                    for tile, part in spread(piece, area, TILE) if face["open"] else ((face["tile"], area),):
                        if face["open"]:
                            face["open"][tile] = face["open"].get(tile, 0.0) - part
                        tiles[tile][0] += part if what != "kept" else 0.0
                if not face["pieces"]:
                    break
    for face, joined in zip(waiting, _patches(waiting, vertices)):
        rest = face["area"] - face["covered"]
        # doszyta: jej płat dotyka dawnej siatki albo jest dawną ścianą powiększoną lub odkształconą; nowa: nie ma z nią nic wspólnego
        world["stitched" if joined else "new"] += rest
        if rest > max(CRUMB, 1e-3 * face["area"]):  # mniejsze resztki to dokładność przycinania
            up = face["normal"][1]
            added[face["name"]] += rest
            by_kind["wnętrza" if face["kind"] == "S" else "grunt" if up > 0.6 else "stok" if up > 0.25 else "ściany"] += rest
            free = {tile: v for tile, v in (face["open"] or {}).items() if v > 0} or {face["tile"]: 1.0}
            for tile, v in free.items():
                tiles[tile][0] += rest * v / sum(free.values())
    old_side["removed"] = base_area - sum(old_side[k] for k in KINDS)
    square = lambda v: round(v / 1e4, 2)  # noqa: E731
    if where is not None:
        where.update(tiles)
    share = [q[0] / q[1] for q in tiles.values() if q[1] > 4e6]
    parts = (*KINDS, "stitched", "new")
    return {"base_m2": square(base_area), "world_m2": square(total), **{f"{k}_share": round(world[k] / total, 4) if total else 0.0 for k in parts}, "removed_m2": square(old_side["removed"]),
            "world_areas_m2": {k: square(world[k]) for k in parts}, "base_areas_m2": {k: square(old_side[k]) for k in (*KINDS, "removed")},
            "base_shares": {k: round(old_side[k] / base_area, 4) if base_area else 0.0 for k in (*KINDS, "removed")},
            "repainted": [[a, b, square(v)] for (a, b), v in paint.most_common(25)], "added_materials": [[k, square(v)] for k, v in added.most_common(40)], "added_kind_m2": {k: square(v) for k, v in by_kind.items()},
            "new_materials": sorted((k for k in added if k not in names), key=lambda k: -added[k])[:40],
            "tiles": {"size_m": TILE / 100, "count": len(share), "untouched": sum(s < 0.02 for s in share), "partly": sum(0.02 <= s < 0.6 for s in share), "rebuilt": sum(s >= 0.6 for s in share)}}


def objects(base, made, reach=30.0):
    """Obiekty dodane, usunięte i przesunięte; klucz: klasa, nazwa i model."""
    label = lambda o: (o["type"], (o.get("name") or "").upper(), (o.get("visual") or "").upper())  # noqa: E731
    where = defaultdict(list)
    for o in base:
        where[label(o)].append(o["position"])
    kept, moved, added = 0, 0, Counter()
    models = Counter()
    for o in made:
        spots = where.get(label(o))
        if not spots:
            added[o["type"]] += 1
            models[(o.get("visual") or "").upper()] += bool(o.get("visual"))
            continue
        near = min(range(len(spots)), key=lambda i: math.dist(spots[i], o["position"]))
        if math.dist(spots[near], o["position"]) <= reach:
            kept += 1
        else:
            moved += 1
        spots.pop(near)
    removed = Counter()
    for (kind, _, _), spots in where.items():
        removed[kind] += len(spots)
    return {"base": len(base), "world": len(made), "kept": kept, "moved": moved, "added": sum(added.values()), "added_types": added.most_common(12), "added_models": models.most_common(25), "removed_types": removed.most_common(12)}
