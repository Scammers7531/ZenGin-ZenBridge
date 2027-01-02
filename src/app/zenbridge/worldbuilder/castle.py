"""Zamek: mury z chodnikiem i blankami, baszty w narożnikach, brama z kratą na dźwignię, dziedziniec i donżon z piwnicą (F3, F16).

Krata działa jak w oryginalnych światach: oCMobSwitch wskazuje przez mob_target ruchomy element (zCMover), który jedzie w górę. Silnik zatrzymuje movera na
kolizji ze światem (E34), więc nad przejściem jest prawdziwa szczelina, a w ścianach przejścia prowadnice. Układ lokalny: środek dziedzińca w (0, 0), wjazd od -z.
"""
from . import building, dressing, interactive, transplant
from .cells import LINK, OUTSIDE, Cells

HALF, WALL = 1500.0, 230.0  # połowa boku muru i jego grubość; na chodniku szerokości 120 postać spadała przy zakręcie (E39)
FLOOR, WALK = 12.0, 472.0  # dziedziniec i chodnik na murze
PARAPET, MERLON = WALK + 75.0, WALK + 165.0
BASTION = 420.0  # bok baszty; jej platforma leży na poziomie chodnika
GATE, ARCH = 360.0, 384.0  # przejazd
HOUSE, HOUSE_TOP = (340.0, -1570.0, -1210.0), 850.0  # budynek bramny: połowa szerokości, z od, z do
GRILLE, GRILLE_Z, LIFT = "OC_LOB_GATE_SMALL3.3DS", -1500.0, 372.0  # krata 400 x 402
LEVER, LEVER_Y = "LEVER_1_OC.MDS", 125.0  # wysokość z punktu ZS_POS: postać ma środek 98 nad podłogą
STAIRS = dict(x=(-HALF + WALL, -HALF + WALL + 150.0), z0=-760.0, steps=23)
RUN = (WALK - FLOOR) * building.STAIR_RUN
KEEP, KEEP_Z = (1060.0, 980.0), 580.0
STONE, PAVING, TRIM = "NW_MISC_STRONG_STONEWALL_01", "NW_CITY_DUNGEONFLOOR_02", "NW_CITY_DUNGEONWALL_05"
STYLE = dict(floor="NW_CITY_BODENDIELEN_02", inner="NW_CITY_DUNGEONWALL_05", ceiling="NW_CITY_HAFEN_HOLZWAND_01", wall=STONE, top=STONE, step=STONE, stairs=PAVING, cellar_floor=PAVING, cellar_wall=TRIM,
             roof="NW_CITY_ROOF_04", gable=STONE, beam="NW_CITY_HAFEN_HOLZWAND_02")
ROLES = {"KEEP0A": "hall", "KEEP0B": "kitchen", "KEEP1A": "barracks", "KEEP1B": "lord"}
YARD = (("OC_WELL_V1.3DS", 420.0, -640.0, 0.0), ("NW_CITY_CART_01.3DS", 1000.0, -1000.0, 35.0), ("NW_HARBOUR_CRATE_01.3DS", -1130.0, 700.0, 10.0), ("NW_HARBOUR_CRATE_01.3DS", -1040.0, 830.0, 55.0),
        ("NW_HARBOUR_BARREL_01.3DS", -1190.0, 880.0, 0.0), ("NW_MISC_STRAW_01.3DS", 1120.0, -330.0, 0.0), ("NW_MISC_STRAW_01.3DS", 1100.0, -80.0, 40.0), ("OC_SAECKE_01.3DS", 1190.0, 120.0, 0.0),
        ("NW_HARBOUR_CRATE_01.3DS", 1180.0, 290.0, 0.0), ("NW_HARBOUR_BARREL_01.3DS", 1200.0, 410.0, 0.0), ("OC_FIREWOOD_V2.3DS", 1160.0, 640.0, 90.0))
SHED = dict(x=(HALF - WALL - 360.0, HALF - WALL), z=(-480.0, 500.0), high=345.0, low=245.0)  # wiata przy prawym murze
TIMBER, SHINGLE = "NW_CITY_HAFEN_HOLZWAND_02", "NW_CITY_ROOF_04"


def visuals():
    return {GRILLE, LEVER} | {v for v, *_ in YARD}


def _merlons(c, axis, a, b, lo, hi, base=WALK):
    """Blanki: co druga część parapetu o boku ok. 90; lo i hi to zakres parapetu w poprzek muru."""
    count = max(3, round((b - a) / 90.0) | 1)
    step = (b - a) / count
    for k in range(count):
        top = base + (MERLON if k % 2 == 0 else PARAPET) - WALK
        p, q = a + k * step, a + (k + 1) * step
        if axis == 0:
            c.solid((p, base, lo), (q, top, hi))
        else:
            c.solid((lo, base, p), (hi, top, q))


def walls():
    """Siatka murów, bramy, schodów i bruku."""
    c, H, inner = Cells(ground=-900.0), HALF, HALF - WALL
    c.solid((-H, -450.0, -H), (H, FLOOR, H), None)
    c.room((-KEEP[0] / 2, -450.0, KEEP_Z - KEEP[1] / 2), (KEEP[0] / 2, FLOOR, KEEP_Z + KEEP[1] / 2), LINK)  # tu stoi donżon z piwnicą: bruk zasłoniłby schody
    for lo, hi in (((-H, -H), (H, -inner)), ((-H, inner), (H, H)), ((-H, -H), (-inner, H)), ((inner, -H), (H, H))):
        c.solid((lo[0], FLOOR, lo[1]), (hi[0], WALK, hi[1]))
    out = 60.0  # baszty wystają przed lico muru
    for sx in (-1, 1):
        for sz in (-1, 1):
            x = sorted((sx * (H + out), sx * (H + out - BASTION)))
            z = sorted((sz * (H + out), sz * (H + out - BASTION)))
            c.solid((x[0], -450.0, z[0]), (x[1], WALK, z[1]))
            _merlons(c, 0, x[0], x[1], *sorted((sz * (H + out), sz * (H + out - 30))))
            _merlons(c, 2, z[0] + (30 if sz < 0 else 0), z[1] - (30 if sz > 0 else 0), *sorted((sx * (H + out), sx * (H + out - 30))))
    reach = H + out - BASTION
    for s in (-1, 1):
        _merlons(c, 2, -reach, reach, *sorted((s * H, s * (H - 30))))
    _merlons(c, 0, -reach, reach, H - 30, H)
    w, z0, z1 = HOUSE
    _merlons(c, 0, -reach, -w, -H, -H + 30)
    _merlons(c, 0, w, reach, -H, -H + 30)
    c.solid((-w, -450.0, z0), (w, HOUSE_TOP, z1))
    for a, b in ((z0, z0 + 30), (z1 - 30, z1)):
        _merlons(c, 0, -w, w, a, b, HOUSE_TOP)
    for a, b in ((-w, -w + 30), (w - 30, w)):
        _merlons(c, 2, z0 + 30, z1 - 30, a, b, HOUSE_TOP)
    c.room((-GATE / 2, FLOOR, z0), (GATE / 2, ARCH, z1), OUTSIDE)
    c.room((-206.0, FLOOR, GRILLE_Z - 14), (206.0, FLOOR + LIFT + 412.0, GRILLE_Z + 14), OUTSIDE)
    x = STAIRS["x"]
    c.stairs((x[0], FLOOR, STAIRS["z0"]), (x[1], WALK, STAIRS["z0"] + RUN), "+z", STAIRS["steps"])
    c.solid((x[0], FLOOR, STAIRS["z0"] + RUN), (x[1], WALK, STAIRS["z0"] + RUN + 130.0))
    (sx0, sx1), (sz0, sz1) = SHED["x"], SHED["z"]
    for k in range(4):
        z = sz0 + 20 + (sz1 - sz0 - 64) * k / 3
        c.solid((sx0 + 10, FLOOR, z), (sx0 + 34, SHED["low"] + 4, z + 24), TIMBER)
    mesh = c.build({"*": {"floor": PAVING, "wall": STONE, "ceiling": STONE}}, 300.0)[0]
    fall = (SHED["high"] - SHED["low"]) / (sx1 - sx0)
    edge, a, b = sx0 - 35.0, sz0 - 30.0, sz1 + 30.0
    low = SHED["low"] - 35.0 * fall
    under = [(edge, low, a), (edge, low, b), (sx1, SHED["high"], b), (sx1, SHED["high"], a)]
    over = [(x, y + 14.0, z) for x, y, z in under]
    mesh.poly(SHINGLE, over, (-fall, 1.0, 0.0), 300.0)
    mesh.poly(TIMBER, under, (fall, -1.0, 0.0), 300.0)
    mesh.poly(TIMBER, [under[0], under[1], over[1], over[0]], (-1.0, 0.0, 0.0), 300.0)
    mesh.poly(TIMBER, [under[0], under[3], over[3], over[0]], (0.0, 0.0, -1.0), 300.0)
    mesh.poly(TIMBER, [under[1], under[2], over[2], over[1]], (0.0, 0.0, 1.0), 300.0)
    return mesh


def castle(seed):
    """(siatka murów, siatka donżonu, opis donżonu). Donżon ma własne sektory, więc powstaje jako osobny budynek."""
    keep, info = building.house("KEEP", *KEEP, storeys=2, height=290.0, cellar=True, style=STYLE, rise=300.0, seed=seed)
    info.update(kind="castle", roles=ROLES, blocks=info.get("blocks", {}))
    return walls(), keep, info


def equip(plan, models, origin, yaw, to_world):
    """Krata, dźwignie, pochodnie, dziedziniec i trasa: droga, brama, dziedziniec, schody, chodnik na murze."""
    place = dressing.Place(plan, origin, yaw)
    at = lambda *p: to_world(origin, yaw, p)  # noqa: E731
    low = FLOOR + 2.0 - models.get(GRILLE)["min"][1]
    spin = [round(v, 6) for v in transplant.rotate_quaternion([0.0, 0.0, 0.0, 1.0], yaw)]
    keys = [{"position": [round(v, 3) for v in at(0.0, low + up, GRILLE_Z)], "rotation": spin} for up in (0.0, LIFT)]
    plan.add("zCMover", at(0.0, low, GRILLE_Z), GRILLE, yaw % 360, name="WB_CASTLE_GATE", properties={
        "cd_static": False, "cd_dynamic": True, "react_to_on_trigger": True, "react_to_on_touch": False, "react_to_on_damage": False, "speed": 0.05, "behavior": 0, "lerp_mode": 1, "speed_mode": 2,
        "sfx_open_start": "GATE_START", "sfx_open_end": "GATE_STOP", "sfx_transitioning": "GATE_LOOP", "sfx_close_start": "GATE_START", "sfx_close_end": "GATE_STOP", "keyframes": keys})
    cls, fields = interactive.recipe(LEVER)
    w, z0, z1 = HOUSE
    for name, x, z, turn_ in (("OUT", (w + GATE / 2) / 2, z0 - 2, 0.0), ("IN", -(w + GATE / 2) / 2, z1 + 2, 180.0)):
        plan.add(cls, at(x, FLOOR + LEVER_Y if name == "IN" else LEVER_Y, z), LEVER, (yaw + turn_) % 360, name=f"WB_CASTLE_LEVER_{name}", properties={**fields, "mob_target": "WB_CASTLE_GATE", "cd_static": False, "cd_dynamic": True})
    for x, z, turn_ in (((w + GATE / 2) / 2 + 60, z0, 180.0), (-(w + GATE / 2) / 2 - 60, z0, 180.0), (-(w + GATE / 2) / 2 - 60, z1, 0.0), (-HALF + WALL, 300.0, 90.0), (HALF - WALL, -700.0, 270.0), (HALF - WALL, 800.0, 270.0)):
        place.torch(*dressing.hang(place, dressing.TORCH, (x, z, turn_), FLOOR, WALK, 40.0))
    for visual, x, z, turn_ in YARD:
        place.model(visual, (x, FLOOR - models.get(visual)["min"][1] - 2, z), turn_, True)
    points = {"ROAD": (0.0, 0.0, z0 - 260), "GATE_OUT": (0.0, FLOOR, GRILLE_Z - 150), "GATE_IN": (0.0, FLOOR, z1 + 90), "YARD": (0.0, FLOOR, -620.0)}
    stair = sum(STAIRS["x"]) / 2
    z2 = STAIRS["z0"] + RUN
    lane = HALF - (WALL + 30.0) / 2  # środek chodnika między blankami a krawędzią
    points.update(STAIR_LOW=(stair, FLOOR, STAIRS["z0"] - 110), STAIR_TOP=(stair, WALK, z2 + 65), WALK_W=(-lane, WALK, z2 + 65))
    chain = ["ROAD", "GATE_OUT", "GATE_IN", "YARD", "STAIR_LOW", "STAIR_TOP", "WALK_W"]
    around = [(-lane, 750.0), (-lane, lane), (-lane / 2, lane), (0.0, lane), (lane / 2, lane), (lane, lane), (lane, lane / 2), (lane, 0.0), (lane, -lane / 2), (lane, -lane)]
    for number, (x, z) in enumerate(around):  # gęsto, bo na długim odcinku postać schodzi z kursu i z muru
        chain.append("WALK_SE" if number == len(around) - 1 else f"WALK_{number}")
        points[chain[-1]] = (x, WALK, z)
    points.update(WALK_S=(-lane, WALK, -lane / 2), WALK_SW=(-lane, WALK, -lane))
    names = {k: plan.waypoint(f"WB_CASTLE_{k}", at(p[0], p[1] + 95, p[2])) for k, p in points.items()}
    for a, b in [*zip(chain, chain[1:]), ("WALK_W", "WALK_S"), ("WALK_S", "WALK_SW")]:
        plan.link(names[a], names[b])
    for number, (x, z, turn_) in enumerate(((GATE / 2 + 60, z0 - 120, 180.0), (-GATE / 2 - 60, z1 + 130, 0.0), (700.0, -430.0, 90.0))):
        kind = "GUARD" if number < 2 else "STAND"
        plan.add("zCVobSpot", at(x, FLOOR + 20, z), name=f"FP_{kind}_WB_CASTLE_{number + 1}", yaw=(yaw + turn_) % 360)
    return names["YARD"]
