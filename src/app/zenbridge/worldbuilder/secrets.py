"""Sekrety: miejsca, które nagradzają zbaczanie z drogi (F18). Trzy rodzaje, każdy z dojściem policzonym na terenie:

- "chamber": komora w krypcie za ruchomą kamienną ścianą, otwieraną płytką w innym pomieszczeniu; płyta i dźwięk jak w Khorinis (E34);
- "summit": skrzynia na najwyższym miejscu, na które da się wejść;
- "stash": schowek z dala od drogi, z żadnego punktu drogi niewidoczny.
Nagroda rośnie z trudnością: długością drogi, wysokością i ukryciem.
"""
import heapq
import math

from . import interactive, loot, transplant
from .noise import unit

STEP = 250.0  # siatka chodzenia po terenie
TILT = 33.0  # stopni: największe nachylenie zbocza w dowolnym kierunku, także w poprzek drogi
CLIMB = 26.0  # stopni; postać wchodzi pod 30,5 (E5), zapas na nierówności
EYE, SIGHT = 170.0, 6500.0  # wysokość oczu i odległość, z której mały przedmiot da się jeszcze zauważyć
STASH = [("ITSE_GOLDPOCKET50", 5), ("ITSE_GOLDPOCKET100", 2), ("ITPO_HEALTH_02", 4), ("ITPO_MANA_02", 3), ("ITRI_PROT_EDGE_01", 1), ("ITMI_GOLDCHALICE", 2), ("ITSC_FIREBOLT", 2), ("ITSC_LIGHTHEAL", 2)]
WALL = "NW_EVT_MONASTERYWALL_01.3DS"  # 350 x 300 x 100, środek w połowie
PLATE = "TOUCHPLATE_STONE.MDS"


def instances():
    return sorted({n for n, _ in STASH})


def obstacles(plan):
    """[(x, z, promień)] wszystkiego, na co postać wpada na powierzchni: budowle z zapasem na narożniki, płoty, głazy, beczki; z drzew tylko pnie."""
    out = [(x, z, 1.55 * r) for x, z, r in plan.solid]  # promień w planie to połowa krótszego boku, a narożnik domu jest dalej
    for op in plan.ops:
        fields = op.get("fields", {})
        box = fields.get("bbox")
        if not op["visual"] or not box or not fields.get("cd_dynamic"):
            continue
        tree = any(w in op["visual"].upper() for w in ("TANNE", "TREE"))
        wide = math.hypot(box["max"][0] - box["min"][0], box["max"][2] - box["min"][2]) / 2
        out.append((op["position"][0], op["position"][2], 45.0 if tree else wide))
    return out


class Walk:
    """Najkrótsze drogi postaci po terenie z jednego miejsca: tylko tam, gdzie zbocze nie jest za strome, bez wody i budynków."""

    def __init__(self, t, start, solid, river):
        self.t, self.n = t, int(2 * t.half / STEP)
        self.best, self.previous = {}, {}
        first = self.cell(*start)
        near = {}  # przeszkody w kratkach 1000, żeby nie sprawdzać wszystkich
        for q in solid:
            for a in range(int((q[0] - q[2] - 60) // 1000), int((q[0] + q[2] + 60) // 1000) + 1):
                for b in range(int((q[1] - q[2] - 60) // 1000), int((q[1] + q[2] + 60) // 1000) + 1):
                    near.setdefault((a, b), []).append(q)

        def free(x, z):
            return not any(math.hypot(x - q[0], z - q[1]) < q[2] + 60 for q in near.get((int(x // 1000), int(z // 1000)), ()))
        height = {}

        def ground(c):
            if c not in height:
                x, z = self.centre(c)
                h = t.sample(x, z)
                tilt = math.hypot(t.sample(x + 125, z) - t.sample(x - 125, z), t.sample(x, z + 125) - t.sample(x, z - 125)) / 250  # także w poprzek drogi: ze stromego zbocza postać schodzi z kursu (E34)
                bad = h < 60 or tilt > math.tan(math.radians(TILT)) or river(x, z) < 330 or not free(x, z)
                height[c] = None if bad else h
            return height[c]
        self.best[first], queue = 0.0, [(0.0, first)]
        while queue:
            cost, c = heapq.heappop(queue)
            if cost > self.best[c]:
                continue
            h = ground(c) if c != first else t.sample(*start)
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    q = (c[0] + a, c[1] + b)
                    if (a, b) == (0, 0) or not (0 <= q[0] < self.n and 0 <= q[1] < self.n):
                        continue
                    k = ground(q)
                    flat = STEP * math.hypot(a, b)
                    if k is None or abs(k - h) > flat * math.tan(math.radians(CLIMB)):
                        continue
                    x, z = self.centre(c)
                    middle = t.sample(x + a * STEP / 2, z + b * STEP / 2)  # próg w połowie kroku też musi być do przejścia
                    if not free(x + a * STEP / 2, z + b * STEP / 2):
                        continue
                    if max(abs(middle - h), abs(middle - k)) > flat / 2 * math.tan(math.radians(CLIMB + 4)):
                        continue
                    d = cost + math.hypot(flat, k - h)
                    if d < self.best.get(q, math.inf):
                        self.best[q], self.previous[q] = d, c
                        heapq.heappush(queue, (d, q))

    def cell(self, x, z):
        return int((x + self.t.half) // STEP), int((z + self.t.half) // STEP)

    def centre(self, c):
        return (c[0] + 0.5) * STEP - self.t.half, (c[1] + 0.5) * STEP - self.t.half

    def path(self, c):
        out = [c]
        while out[-1] in self.previous:
            out.append(self.previous[out[-1]])
        return [self.centre(q) for q in reversed(out)]


def visible(t, eyes, x, y, z):
    """Czy z któregoś punktu drogi widać (x, y, z) nad terenem. Drzew nie liczymy, więc wynik jest ostrożny."""
    for ex, ey, ez in eyes:
        d = math.hypot(x - ex, z - ez)
        if d > SIGHT:
            continue
        steps = max(2, int(d / 150))
        if all(t.sample(ex + (x - ex) * k / steps, ez + (z - ez) * k / steps) < ey + EYE + (y - ey - EYE) * k / steps + 5 for k in range(1, steps)):
            return True
    return False


def outdoors(plan, models, info, seed, count, value, t, lane_distance, near_river, cover):
    """Szczyt i schowki. Zwraca opis każdego sekretu z drogą od rynku."""
    town = plan.points["WB_TOWN"]
    walk = Walk(t, (town[0], town[2]), obstacles(plan), near_river)
    eyes = [(x, y - 95, z) for n, (x, y, z) in plan.points.items() if n.startswith("WB_ROAD") or n.endswith("_GATE") or n in ("WB_TOWN", "WB_PORT_SHORE")]
    found, places = [], []

    def level(x, z, reach=110.0):
        h = [t.sample(x + a * reach, z + b * reach) for a in (-1, 0, 1) for b in (-1, 0, 1)]
        return max(h) - min(h)
    free = lambda x, z: all(math.hypot(x - q[0], z - q[1]) > 3000 for q in places)  # noqa: E731
    cells = [(c, *walk.centre(c)) for c in walk.best]
    if count >= 2:
        high = [(t.sample(x, z), c, x, z) for c, x, z in cells if lane_distance(x, z) > 1200 and level(x, z) < 75]
        if high:
            y, c, x, z = max(high)
            contents = loot.fill("cave", info, seed + 9100, 1.6 * value)
            cls, visual, fields = interactive.chest("large", contents, loot.combination(seed + 9100, loot.worth(contents, info)))
            low = min(t.sample(x + a, z + b) for a in (-45, 0, 45) for b in (-45, 0, 45))
            plan.add(cls, (x, low - models.get(visual)["min"][1] - 2, z), visual, 360 * unit(seed, 9101), properties={**fields, "cd_static": True, "cd_dynamic": True})
            places.append((x, z))
            found.append({"kind": "summit", "position": [round(x), round(y), round(z)], "walk_m": round(walk.best[c] / 100), "path": [[round(a), round(b)] for a, b in walk.path(c)], "value": round(loot.worth(contents, info)),
                          "visible_from_road": visible(t, eyes, x, y + 60, z)})
    ranked = sorted(cells, key=lambda q: unit(seed + 9200, *q[0]))
    for c, x, z in ranked:
        if len(found) >= count:
            break
        if lane_distance(x, z) < 1800 or level(x, z) > 90 or not free(x, z) or cover.at(x, z)[1] < 400 or walk.best[c] < 3500:
            continue
        if any(math.hypot(x - q[0], z - q[1]) < q[2] for q in plan.blocked) or visible(t, eyes, x, t.sample(x, z) + 40, z):
            continue
        s, worth, names = seed + 9300 + 40 * len(found), 0, []
        want = (45 + walk.best[c] / 250) * value
        for k in range(4):
            name = loot.draw([q for q in STASH if q[0] not in names], info, unit(s, k))
            if name is None or names and worth + info[name]["value"] > 1.4 * want:
                continue
            a = 2 * math.pi * (k / 4 + unit(s, 10 + k) * 0.15)
            px, pz = x + 38 * math.cos(a), z + 38 * math.sin(a)
            loot.put(plan, models, info, name, px, t.sample(px, pz), pz, 360 * unit(s, 20 + k))
            names.append(name)
            worth += info[name]["value"]
            if worth >= want:
                break
        for k, visual in enumerate(("NW_NATURE_BUSH_25P.3DS", "NW_NATURE_FARN_102P.3DS")):  # zarośla: z daleka zwykła kępa
            a = 2 * math.pi * unit(s, 30 + k)
            px, pz = x + 95 * math.cos(a), z + 95 * math.sin(a)
            plan.add("zCVob", (px, t.sample(px, pz) - models.get(visual)["min"][1] - 15, pz), visual, 360 * unit(s, 32 + k), properties={"cd_static": False, "cd_dynamic": False})
        places.append((x, z))
        found.append({"kind": "stash", "position": [round(x), round(t.sample(x, z)), round(z)], "walk_m": round(walk.best[c] / 100), "path": [[round(a), round(b)] for a, b in walk.path(c)], "value": worth, "items": names,
                      "visible_from_road": False})
    return found


# komora w układzie krypty: za końcową ścianą sali; ściana sali kończy się na z = hall + 1160
CHAMBER = dict(half=150.0, depth=420.0, high=250.0, recess=100.0)


def chamber_boxes(floor, end):
    """[(min, max)] wnęki na płytę i komory za nią, w sektorze sali, więc bez portalu."""
    c = CHAMBER
    return [((-170.0, floor, end), (170.0, floor + 290.0, end + c["recess"])), ((-90.0, floor, end + c["recess"]), (90.0, floor + 230.0, end + c["recess"] + 40)),
            ((-c["half"], floor, end + c["recess"] + 40), (c["half"], floor + c["high"], end + c["recess"] + 40 + c["depth"]))]


def chamber(plan, models, info, to_world, origin, yaw, floor, end, plate, seed, value):
    """Płyta, płytka i skrzynia. plate: ((x, z), obrót) w układzie krypty, na posadzce, przodem do pomieszczenia."""
    middle = to_world(origin, yaw, (0.0, floor + 145.0, end + 52.0))
    keys = [{"position": [round(v, 3) for v in (middle[0], middle[1] - drop, middle[2])], "rotation": [round(v, 6) for v in transplant.rotate_quaternion([0.0, 0.0, 0.0, 1.0], yaw)]} for drop in (0.0, 300.0)]
    plan.add("zCMover", middle, WALL, yaw, name="WB_SECRET_WALL", properties={"cd_static": False, "cd_dynamic": True, "react_to_on_touch": False, "react_to_on_damage": False, "speed": 0.05, "behavior": 0, "lerp_mode": 1, "speed_mode": 1, "sfx_open_start": "STONE_SMALL_START",
                                                                             "sfx_close_start": "STONE_SMALL_START", "keyframes": keys})
    (px, pz), turn_ = plate
    cls, fields = interactive.recipe(PLATE)
    plan.add(cls, to_world(origin, yaw, (px, floor, pz)), PLATE, (yaw + turn_) % 360, name="WB_SECRET_PLATE", properties={**fields, "mob_target": "WB_SECRET_WALL", "cd_static": False, "cd_dynamic": True})
    contents = loot.fill("crypt", info, seed + 9000, 2.2 * value)
    cls, visual, fields = interactive.chest("large", contents)
    back = end + CHAMBER["recess"] + 40 + CHAMBER["depth"]
    plan.add(cls, to_world(origin, yaw, (0.0, floor - models.get(visual)["min"][1], back - 60)), visual, (yaw + 180) % 360, properties={**fields, "cd_static": True, "cd_dynamic": True})
    chest = to_world(origin, yaw, (0.0, floor, back - 60))
    return {"kind": "chamber", "position": [round(v) for v in chest], "plate": [round(v, 1) for v in to_world(origin, yaw, (px, floor, pz))], "wall": "WB_SECRET_WALL", "value": round(loot.worth(contents, info)), "visible_from_road": False}
