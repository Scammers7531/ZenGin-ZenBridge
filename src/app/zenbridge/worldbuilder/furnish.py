"""Wyposażanie pomieszczeń: meble przy ścianach, wolne drzwi, okna i schody, a przed każdym obiektem interaktywnym miejsce dla postaci."""
import math

from . import interactive, nav
from .noise import unit

HERO = 38.0  # połowa szerokości wolnego miejsca dla postaci

# rodzaj pomieszczenia -> [(typ, model, ile, sposób)]; dobór wg współwystępowania z biblioteki wiedzy (E1)
SETS = {
    "bedroom": [("oCMobDoor", "BEDHIGH_NW_NORMAL_01.ASC", 1, "wall"), ("oCMobContainer", "CHESTBIG_NW_NORMAL_OPEN.MDS", 1, "wall"),
                ("zCVob", "NW_CITY_CUPBOARD_POOR_01.3DS", 1, "wall"), ("oCMobInter", "CHAIR_NW_NORMAL_01.ASC", 1, "wall")],
    "living": [("oCMobInter", "STOVE_NW_CITY_01.ASC", 1, "wall"), ("zCVob", "NW_CITY_CUPBOARD_POOR_02.3DS", 1, "wall"), ("zCVob", "NW_CITY_TABLE_PEASANT_01.3DS", 1, "centre"),
               ("oCMobInter", "BENCH_NW_CITY_02.ASC", 1, "wall"), ("oCMobInter", "CHAIR_NW_NORMAL_01.ASC", 2, "wall")],
    "hut": [("oCMobDoor", "BEDHIGH_NW_NORMAL_01.ASC", 1, "wall"), ("zCVob", "NW_CITY_TABLE_PEASANT_01.3DS", 1, "centre"), ("oCMobContainer", "CHESTBIG_NW_NORMAL_OPEN.MDS", 1, "wall"),
            ("oCMobInter", "CHAIR_NW_NORMAL_01.ASC", 1, "wall")],
    "cottage": [("oCMobDoor", "BEDHIGH_NW_NORMAL_01.ASC", 1, "wall"), ("oCMobInter", "STOVE_NW_CITY_01.ASC", 1, "wall"), ("zCVob", "NW_CITY_TABLE_PEASANT_01.3DS", 1, "centre"),
                ("zCVob", "NW_CITY_CUPBOARD_POOR_02.3DS", 1, "wall"), ("oCMobContainer", "CHESTBIG_NW_NORMAL_OPEN.MDS", 1, "wall"), ("oCMobInter", "CHAIR_NW_NORMAL_01.ASC", 1, "wall")],
    "town": [("oCMobDoor", "BEDHIGH_NW_NORMAL_01.ASC", 1, "wall"), ("oCMobInter", "STOVE_NW_CITY_01.ASC", 1, "wall"), ("zCVob", "NW_CITY_TABLE_PEASANT_01.3DS", 1, "centre"),
             ("zCVob", "NW_CITY_CUPBOARD_POOR_01.3DS", 1, "wall"), ("zCVob", "NW_CITY_CUPBOARD_POOR_02.3DS", 1, "wall"), ("oCMobContainer", "CHESTBIG_NW_NORMAL_OPEN.MDS", 1, "wall"),
             ("oCMobInter", "CHAIR_NW_NORMAL_01.ASC", 2, "wall")],
    "alchemist": [("oCMobInter", "LAB_PSI.ASC", 1, "wall"), ("oCMobDoor", "BEDHIGH_NW_NORMAL_01.ASC", 1, "wall"), ("zCVob", "NW_CITY_TABLE_PEASANT_01.3DS", 1, "centre"),
                  ("zCVob", "NW_CITY_CUPBOARD_POOR_01.3DS", 1, "wall"), ("oCMobContainer", "CHESTBIG_NW_NORMAL_OPEN.MDS", 1, "wall"), ("oCMobInter", "CHAIR_NW_NORMAL_01.ASC", 1, "wall")],
    "farm": [("oCMobDoor", "BEDHIGH_NW_NORMAL_01.ASC", 2, "wall"), ("oCMobInter", "STOVE_NW_CITY_01.ASC", 1, "wall"), ("zCVob", "NW_CITY_TABLE_PEASANT_01.3DS", 1, "centre"),
             ("zCVob", "NW_CITY_CUPBOARD_POOR_01.3DS", 1, "wall"), ("zCVob", "NW_CITY_CUPBOARD_POOR_02.3DS", 1, "wall"), ("oCMobInter", "BENCH_NW_CITY_02.ASC", 1, "wall"),
             ("oCMobContainer", "CHESTBIG_NW_NORMAL_OPEN.MDS", 1, "wall"), ("oCMobInter", "CHAIR_NW_NORMAL_01.ASC", 2, "wall"), ("zCVob", "NW_HARBOUR_BARREL_01.3DS", 1, "wall")],
    "cellar": [("zCVob", "NW_HARBOUR_BARREL_01.3DS", 4, "wall"), ("oCMobContainer", "CHESTBIG_NW_NORMAL_OPEN.MDS", 1, "wall"), ("zCVob", "NW_HARBOUR_BARRELGROUP_01.3DS", 1, "wall")],
    "hall": [("oCMobInter", "THRONE_NW_CITY_01.ASC", 1, "wall"), ("zCVob", "NW_CITY_TABLE_PEASANT_01.3DS", 1, "centre"), ("oCMobInter", "BENCH_NW_CITY_02.ASC", 2, "wall"), ("zCVob", "NW_CITY_CUPBOARD_POOR_01.3DS", 1, "wall"),
             ("oCMobInter", "CHAIR_NW_NORMAL_01.ASC", 2, "wall")],
    "kitchen": [("oCMobInter", "STOVE_NW_CITY_01.ASC", 1, "wall"), ("zCVob", "NW_CITY_TABLE_PEASANT_01.3DS", 1, "centre"), ("oCMobInter", "CAULDRON_OC.ASC", 1, "wall"), ("zCVob", "NW_CITY_CUPBOARD_POOR_02.3DS", 1, "wall"),
                ("zCVob", "NW_HARBOUR_BARREL_01.3DS", 2, "wall")],
    "barracks": [("oCMobDoor", "BEDHIGH_NW_NORMAL_01.ASC", 3, "wall"), ("oCMobContainer", "CHESTBIG_NW_NORMAL_OPEN.MDS", 1, "wall"), ("oCMobInter", "CHAIR_NW_NORMAL_01.ASC", 1, "wall"), ("zCVob", "NW_CITY_CUPBOARD_POOR_01.3DS", 1, "wall")],
    "lord": [("oCMobDoor", "BEDHIGH_NW_MASTER_01.ASC", 1, "wall"), ("oCMobContainer", "CHESTBIG_NW_RICH_OPEN.MDS", 1, "wall"), ("zCVob", "NW_CITY_TABLE_PEASANT_01.3DS", 1, "centre"), ("oCMobInter", "THRONE_NW_CITY_01.ASC", 1, "wall"),
             ("zCVob", "NW_CITY_CUPBOARD_POOR_02.3DS", 1, "wall")],
    "crypt": [("oCMobContainer", "CHESTBIG_OCCHESTMEDIUM.MDS", 1, "wall"), ("zCVob", "ADDON_DUNGEON_BROKENSTONE_03.3DS", 1, "wall")],
}
# dodatkowe wyposażenie według ważności; ile z niego trafi do pokoju, mówi ustawienie furnishing
MORE = {
    "hut": [("zCVob", "NW_HARBOUR_BARREL_01.3DS", 1, "wall"), ("oCMobInter", "CHAIR_NW_NORMAL_01.ASC", 1, "wall"), ("zCVob", "OC_SAECKE_01.3DS", 1, "wall"), ("zCVob", "NW_HARBOUR_CRATE_01.3DS", 1, "wall")],
    "cottage": [("oCMobInter", "BENCH_NW_CITY_01.ASC", 1, "wall"), ("zCVob", "NW_HARBOUR_BARREL_01.3DS", 1, "wall"), ("oCMobInter", "CHAIR_NW_NORMAL_01.ASC", 1, "wall"), ("zCVob", "OC_SAECKE_01.3DS", 1, "wall"),
                ("oCMobContainer", "CHESTSMALL_NW_POOR_OPEN.MDS", 1, "wall"), ("zCVob", "NW_HARBOUR_CRATE_01.3DS", 1, "wall")],
    "town": [("oCMobInter", "THRONE_NW_CITY_01.ASC", 1, "wall"), ("oCMobInter", "BENCH_NW_CITY_01.ASC", 1, "wall"), ("oCMobContainer", "CHESTBIG_NW_RICH_OPEN.MDS", 1, "wall"), ("zCVob", "NW_HARBOUR_BARREL_01.3DS", 1, "wall"),
             ("oCMobInter", "CHAIR_NW_NORMAL_01.ASC", 1, "wall"), ("zCVob", "NW_HARBOUR_CRATE_01.3DS", 1, "wall")],
    "farm": [("oCMobInter", "CAULDRON_OC.ASC", 1, "wall"), ("zCVob", "OC_SAECKE_01.3DS", 2, "wall"), ("oCMobInter", "BENCH_NW_CITY_01.ASC", 1, "wall"), ("zCVob", "NW_HARBOUR_BARREL_01.3DS", 1, "wall"),
             ("oCMobContainer", "CHESTSMALL_NW_POOR_OPEN.MDS", 1, "wall"), ("zCVob", "NW_HARBOUR_CRATE_01.3DS", 1, "wall")],
    "cellar": [("zCVob", "NW_HARBOUR_CRATE_01.3DS", 2, "wall"), ("zCVob", "OC_SAECKE_01.3DS", 2, "wall"), ("oCMobContainer", "CHESTSMALL_NW_POOR_OPEN.MDS", 1, "wall")],
}
EXTRA = {"oCMobContainer": {"mob_name": "MOBNAME_CHEST", "contents": "ItMi_Gold:12"}}  # pola pozostałych modeli: interactive.RECIPES


def turn(x, z, yaw):
    s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    return x * c + z * s, -x * s + z * c


def rectangle(model, x, z, yaw, margin=0.0):
    corners = [turn(a, b, yaw) for a in (model["min"][0], model["max"][0]) for b in (model["min"][2], model["max"][2])]
    return (x + min(p[0] for p in corners) - margin, z + min(p[1] for p in corners) - margin, x + max(p[0] for p in corners) + margin, z + max(p[1] for p in corners) + margin)


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def furnish(room, kind, keep_free, models, seed, obstacles=(), key_points=(), furnishing=0.0):
    """Obiekty w układzie lokalnym budynku. keep_free: prostokąty XZ, na których nic nie stoi (drzwi, schody); obstacles: bryły w pokoju (schody);
    key_points: punkty, które muszą pozostać połączone przejściem dla postaci. Zwraca (obiekty, niezmieszczone)."""
    x0, y0, z0 = room["min"]
    x1, _, z1 = room["max"]
    taken, needed, out, skipped = [], [], [], []
    index = 0
    space, points = nav.Room(x0, z0, x1, z1, obstacles), list(key_points)
    more = MORE.get(kind, [])
    wanted = [*SETS[kind], *more[:round(len(more) * min(1.0, furnishing / 2))]]
    if furnishing < 1:  # poniżej 1 ubywa też z zestawu podstawowego, od końca listy
        wanted = wanted[:max(1, math.ceil(len(SETS[kind]) * (0.4 + 0.6 * furnishing)))]
    for cls, visual, count, how in wanted:
        model = models.get(visual)
        for n in range(count):
            index += 1
            best = None
            for attempt in range(160):
                r = lambda q: unit(seed + index * 1009, attempt, q)  # noqa: E731, B023
                if how == "centre":
                    yaw = 90.0 * int(r(1) * 2)
                    x, z = x0 + (x1 - x0) * (0.3 + 0.4 * r(2)), z0 + (z1 - z0) * (0.3 + 0.4 * r(3))
                else:
                    wall = int(r(1) * 4)
                    # dłuższy bok przy ścianie; obiekt z punktem ZS_POS odwraca się tak, żeby ten punkt wypadł w pokoju
                    size_x, size_z = model["max"][0] - model["min"][0], model["max"][2] - model["min"][2]
                    along = 0.0 if size_x >= size_z else 90.0
                    yaw = (along + (0.0 if wall < 2 else 90.0) + 180.0 * int(r(4) * 2)) % 360
                    box = rectangle(model, 0.0, 0.0, yaw)
                    x = x0 - box[0] + 4 if wall == 2 else x1 - box[2] - 4 if wall == 3 else x0 - box[0] + 4 + r(2) * max(0.0, x1 - x0 - (box[2] - box[0]) - 8)
                    z = z0 - box[1] + 4 if wall == 0 else z1 - box[3] - 4 if wall == 1 else z0 - box[1] + 4 + r(3) * max(0.0, z1 - z0 - (box[3] - box[1]) - 8)
                area = rectangle(model, x, z, yaw)
                if area[0] < x0 or area[1] < z0 or area[2] > x1 or area[3] > z1:
                    continue
                if any(overlap(area, t) for t in taken) or any(overlap(area, t) for t in needed) or any(overlap(area, t) for t in keep_free):
                    continue
                stands = []
                if model["stand"]:
                    for sx, sz in model["stand"]:
                        px, pz = turn(sx, sz, yaw)
                        spot = (x + px - HERO, z + pz - HERO, x + px + HERO, z + pz + HERO)
                        if spot[0] >= x0 and spot[1] >= z0 and spot[2] <= x1 and spot[3] <= z1 and not any(overlap(spot, t) for t in taken):
                            stands.append(spot)
                    if not stands:
                        continue
                use = [((q[0] + q[2]) / 2, (q[1] + q[3]) / 2) for q in stands[:1]]
                wide = 35.0 if how == "centre" else 0.0
                if len(points + use) > 1 and not space.connected(points + use, (area[0] - wide, area[1] - wide, area[2] + wide, area[3] + wide)):
                    continue
                best = (x, z, yaw, area, stands[:1])
                break
            if best is None:
                skipped.append(visual)
                continue
            x, z, yaw, area, stands = best
            taken.append(area)
            loose = 35.0 if how == "centre" else 0.0  # przy stole na środku pokoju postać ścina zakręt i klinuje się o róg (E2, ziarna 12 i 14)
            space.obstacles.append((area[0] - loose, area[1] - loose, area[2] + loose, area[3] + loose))
            needed += stands
            points += [((q[0] + q[2]) / 2, (q[1] + q[3]) / 2) for q in stands]
            props = interactive.recipe(visual)[1] if visual in interactive.RECIPES else dict(EXTRA.get(cls, {}))
            out.append({"type": cls, "visual": visual, "position": (x, y0 - model["min"][1], z), "yaw": yaw, "properties": props,
                        "stand": [((s[0] + s[2]) / 2, (s[1] + s[3]) / 2) for s in stands]})
    return out, skipped, space
