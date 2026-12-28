"""Okna i drzwi w istniejących budynkach: wyszukanie pełnego muru i wycięcie otworu z ościeżem oraz parą portali.

Wymiary z NEWWORLD (EXPERIMENTS, E15): drzwi 160 × 240 od podłogi, okno 100 × 110 z parapetem 95 nad podłogą.
Funkcje nie znają programu: dostają ściany i pytanie o promień. Sektor czytamy z nazwy materiału, którą nadaje kompilator (S:SEKTOR_MATERIAŁ);
pytanie o liść BSP myli punkt na zewnątrz z podziemiem, które leży pod nim.
"""
import math

from . import rebuild

KINDS = {"window": {"width": 100.0, "height": 110.0, "sill": 95.0}, "door": {"width": 160.0, "height": 240.0, "sill": 0.0}}
STEP_DOWN = 40.0  # najwyższy próg, z którego postać schodzi i na który wchodzi bez skoku
EYE = 60.0


def room_of(material):
    """Sektor ściany skompilowanego świata albo None na zewnątrz."""
    head, _, rest = material.partition("_")
    return head[2:] if head.upper().startswith("S:") and rest else None


def _moved(p, n, d, up=0.0):
    return (p[0] + n[0] * d, p[1] + up, p[2] + n[2] * d)


def candidates(faces, near=None, radius=2000.0, smallest=6000.0):
    """Pionowe ściany w zasięgu, największe najpierw: (ściana, środek, normalna pozioma)."""
    out = []
    for f in faces:
        n = f["facing"]
        if not n or abs(n[1]) > 0.02 or f["material"].upper().startswith(("P:", "PN:", "GHOST")):
            continue
        size = rebuild.area(f["vertices"])
        if size < smallest:
            continue
        c = tuple(sum(p[a] for p in f["vertices"]) / len(f["vertices"]) for a in range(3))
        if near and math.dist(c, near) > radius:
            continue
        length = math.hypot(n[0], n[2])
        out.append((size, f, c, (n[0] / length, 0.0, n[2] / length)))
    out.sort(key=lambda q: (-q[0], q[2]))
    return [q[1:] for q in out]


def zone(place_kind, centre, normal, thickness, before=110.0):
    """Prostopadłościan (min, max), który musi być wolny, żeby z otworu dało się korzystać: szerokość otworu i miejsce dla postaci po obu stronach."""
    size = KINDS[place_kind]
    half, side = size["width"] / 2 - 10, (normal[2], 0.0, -normal[0])
    corners = [(centre[0] + side[0] * s * half + normal[0] * d, centre[1] + u * (size["height"] / 2 - 12), centre[2] + side[2] * s * half + normal[2] * d) for s in (-1, 1) for d in (before, -thickness - before) for u in (-1, 1)]
    return tuple(min(c[a] for c in corners) for a in range(3)), tuple(max(c[a] for c in corners) for a in range(3))


def find(index, walls, kind, ray, sector=None, limit=20, objects=lambda lo, hi: ()):
    """Miejsca na otwór. ray(punkt, kierunek) -> (odległość, materiał, czy trafiono w widoczną stronę) albo None.

    objects(min, max) -> [(id, model, min, max)] w pobliżu; miejsce bez zastawiających je obiektów wygrywa z zastawionym, a te drugie dostają listę blocked_by.
    Miejsce wymaga: pełnego muru o jednej grubości, pomieszczenia od strony normalnej, wolnej przestrzeni po obu stronach,
    a przy drzwiach także podłoża po drugiej stronie na zbliżonym poziomie."""
    size = KINDS[kind]
    w, h, sill = size["width"], size["height"], size["sill"]
    found = []
    for f, c, n in walls:
        if f["id"] not in index.rooms:  # warsztat ma nazwy bez sektora, więc pytamy o ścianę skompilowanego świata; raz na ścianę
            hit = ray(_moved(c, n, 3.0), tuple(-v for v in n))
            index.rooms[f["id"]] = room_of(hit[1]) if hit and hit[0] < 4.0 else None
        room = index.rooms[f["id"]]
        if not room or (sector and room.upper() != sector.upper()):
            continue
        drop = ray(_moved(c, n, EYE), (0.0, -1.0, 0.0))
        if drop is None:
            continue
        floor = c[1] - drop[0]
        side = (n[2], 0.0, -n[0])
        along = [sum((p[a] - c[a]) * side[a] for a in range(3)) for p in f["vertices"]]
        lo, hi = min(along) + w / 2 + 16, max(along) - w / 2 - 16
        steps = [(lo + hi) / 2] if hi <= lo else [lo + (hi - lo) * q / max(1, round((hi - lo) / 60)) for q in range(max(1, round((hi - lo) / 60)) + 1)]
        spare = None
        for s in sorted(steps, key=lambda v: abs(v)):
            centre = (c[0] + side[0] * s, floor + sill + h / 2, c[2] + side[2] * s)
            if any(math.dist(centre, p["centre"]) < w + 60 for p in found):
                continue
            wall = rebuild.measure_wall(index, centre, n, w, h, floor_level=sill == 0.0)
            if not wall:
                continue
            thickness = wall[0]
            level = ray(_moved(centre, n, EYE), (0.0, -1.0, 0.0))
            inside, outside = ray(_moved(centre, n, 4.0), n), ray(_moved(centre, n, -thickness - 4.0), tuple(-v for v in n))
            if level is None or abs(centre[1] - level[0] - floor) > 2 or (inside is not None and inside[0] < 200) or (outside is not None and outside[0] < 160):
                continue
            behind = _moved(centre, n, -thickness - EYE)
            ground, above = ray(behind, (0.0, -1.0, 0.0)), ray(behind, (0.0, 1.0, 0.0))
            if ground is None or not ground[2] or (above is not None and not above[2]):
                continue  # pod ziemią: nad pustką za murem jest spód terenu, a nie niebo, okap albo strop
            step = floor - (behind[1] - ground[0])
            if kind == "door" and not -5.0 <= step <= STEP_DOWN:
                continue
            other = room_of(ground[1])
            if other and other.upper() == room.upper():
                continue  # ścianka działowa jednego sektora nie potrzebuje portalu i zmieniłaby jego granice
            lo_, hi_ = zone(kind, centre, n, thickness)
            blocked = [{"id": i, "visual": v} for i, v, a, b in objects(lo_, hi_) if all(a[k] < hi_[k] and b[k] > lo_[k] for k in range(3))]
            place = {"kind": kind, "sector": room, "behind": other or "", "centre": [round(v, 3) for v in centre], "normal": list(n), "thickness": thickness, "floor": round(floor, 2),
                          "step_down": round(step, 1), "inner_material": index.faces[wall[1][0]]["material"], "outer_material": index.faces[wall[2][0]]["material"], "blocked_by": blocked}
            if not blocked:
                spare = place
                break  # jedno miejsce na ścianę, żeby lista pokazywała różne ściany
            spare = spare or place
        if spare:
            found.append(spare)
        if sum(1 for p in found if not p["blocked_by"]) >= limit:
            break
    return sorted(found, key=lambda p: len(p["blocked_by"]))[:limit]


def cut(index, place):
    """(numery ścian do usunięcia, nowe ściany) albo None, gdy mur nie jest już taki jak przy wyszukaniu."""
    size = KINDS[place["kind"]]
    wall = rebuild.measure_wall(index, place["centre"], place["normal"], size["width"], size["height"], floor_level=size["sill"] == 0.0)
    if not wall or abs(wall[0] - place["thickness"]) > 1.0:
        return None
    return rebuild.cut_opening(index, place["centre"], place["normal"], size["width"], size["height"], wall[0], place["sector"], place["inner_material"], place["outer_material"], place["behind"])
