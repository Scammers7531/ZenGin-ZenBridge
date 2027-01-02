"""Światło i wystrój według oryginału (EXPERIMENTS, E30): zestawy lampa + płomień + światła + dźwięk oraz drobiazgi, które robią klimat.

W NEWWORLD pomieszczenie ma jedno chłodne światło wypełniające o dużym zasięgu, a każdy płomień parę ciepłych: statyczne (trafia do mapy światła)
i ruchome, migoczące. Podziemia mają wiele słabych, zimnych świateł nisko nad posadzką i pochodnie na ścianach. Przesunięcia płomieni i wysokości
zawieszenia to mediany z NEWWORLD.
"""
import math

from .furnish import rectangle, turn
from .noise import unit

# Kolory z NEWWORLD; wypełniające i podziemne rozjaśnione po porównaniu klatek z oryginałem, bo tam na to samo miejsce przypada więcej świateł
COOL, CRYPT_LOW, CRYPT_HIGH = (150, 172, 208), (82, 92, 116), (40, 45, 56)
WARM, WARM_FLICKER, CREAM = (255, 102, 0), (204, 53, 0), (245, 200, 130)
TORCH_GLOW, TORCH_FLICKER = (126, 103, 71), (184, 122, 107)
FLAME, FLARE, WEB = "FIRE_COMPLETE_A0.TGA", "ZFLARE6.TGA", "DECAL_MISC_SPIDERWEBHANG.TGA"
DECALS = {FLAME: {"decal_dimension": [15.0, 40.0], "decal_alpha_func": 3, "decal_alpha_weight": 255, "decal_tex_ani_fps": 10.0, "decal_ignore_daylight": True, "sprite_camera_facing_mode": 1, "bias": 1},
          FLARE: {"decal_dimension": [40.0, 40.0], "decal_alpha_func": 3, "decal_alpha_weight": 200, "decal_tex_ani_fps": 0.0, "decal_ignore_daylight": False, "sprite_camera_facing_mode": 1, "bias": 0},
          WEB: {"decal_dimension": [110.0, 110.0], "decal_alpha_func": 2, "decal_alpha_weight": 100, "decal_tex_ani_fps": 0.0, "decal_ignore_daylight": False, "sprite_camera_facing_mode": 0, "bias": 0}}
TORCH, LAMP, CANDLE, PICTURE, HEAD, CARPET = ("OW_MISC_WALL_TORCH_01.3DS", "NW_CITY_OILLAMP_01.3DS", "NW_CITY_CANDLE_01.3DS", "NW_CITY_DECO_PICTURE_01.3DS", "NW_CITY_DECO_WOLFHEAD_01.3DS", "NW_CITY_CARPET_01.3DS")
# co wisi na ścianie: (odstęp środka od ściany, wysokość środka nad podłogą, czy oś +z modelu wchodzi w ścianę)
HANGS = {TORCH: (15.0, 163.0, False), LAMP: (12.0, 167.0, True), PICTURE: (7.0, 192.0, True), HEAD: (34.0, 226.0, True)}
SKELETONS = ("NW_MISC_SKELETON_01.3DS", "NW_MISC_SKELETON_02.3DS", "NW_MISC_SKELETON_03.3DS")
GRAVES = ("NW_MISC_GRAVESTONE_01.3DS", "NW_MISC_GRAVESTONE_02.3DS")
COFFIN, WELL, CAMPFIRE, BENCH, STREETLAMP = "NW_EVT_CEMENTARYCOFFIN_01.3DS", "OC_WELL_V1.3DS", "NW_MISC_FIREPLACE_01.3DS", "BENCH_NW_CITY_02.ASC", "NW_CITY_STREETLAMP_01.3DS"
MUSHROOM, STONES, LOGS = "OW_MUSHROOM_V2.3DS", "MIN_LOB_COUPLESTONES.3DS", "OC_FIREWOOD_V2.3DS"


def visuals():
    """Modele, które muszą być w zasobach gry; płomienie i cząsteczki nie mają siatki."""
    return {TORCH, LAMP, CANDLE, PICTURE, HEAD, CARPET, *SKELETONS, *GRAVES, COFFIN, WELL, CAMPFIRE, BENCH, STREETLAMP, MUSHROOM, STONES, LOGS}


class Place:
    """Układ lokalny budynku: obiekty i światła podawane w nim, a dodawane do planu w świecie."""

    def __init__(self, plan, origin, yaw):
        self.plan, self.origin, self.yaw = plan, origin, yaw

    def world(self, p):
        x, z = turn(p[0], p[2], self.yaw)
        return self.origin[0] + x, self.origin[1] + p[1], self.origin[2] + z

    def model(self, visual, p, yaw=0.0, solid=False, cls="zCVob", **properties):
        self.plan.add(cls, self.world(p), visual, (yaw + self.yaw) % 360, properties={"cd_static": solid, "cd_dynamic": solid, **properties})

    def effect(self, visual, p, yaw=0.0):
        """Płomień, blask, pajęczyna (naklejka) albo cząsteczki."""
        self.plan.effect(self.world(p), visual, (yaw + self.yaw) % 360, DECALS.get(visual, {}))

    def sound(self, name, p, radius):
        self.plan.sound(self.world(p), name, radius)

    def light(self, p, colour, reach, flicker=False):
        self.plan.light(self.world(p), colour, reach, flicker)

    def around(self, p, yaw, offset):
        x, z = turn(offset[0], offset[2], yaw)
        return p[0] + x, p[1] + offset[1], p[2] + z

    def torch(self, p, yaw, reach=750.0):
        at = lambda *o: self.around(p, yaw, o)  # noqa: E731
        self.model(TORCH, p, yaw)
        self.effect(FLARE, at(0, 33, 18), yaw)
        self.effect("FIRE_MEDIUM.pfx", at(0, 27, 17), yaw)
        self.effect("FIRE_SPARKS.pfx", at(0, 31, 19), yaw)
        self.sound("TORCH_BURN", at(1, 15, 18), 600.0)
        self.light(at(0, 20, 96), TORCH_GLOW, reach)
        self.light(at(1, 29, 40), TORCH_FLICKER, 0.6 * reach, True)

    def lamp(self, p, yaw, reach=600.0):
        self.model(LAMP, p, yaw)
        self.light(self.around(p, yaw, (0, 12, -45)), CREAM, reach)
        self.light(self.around(p, yaw, (5, 12, -35)), WARM_FLICKER, 0.65 * reach, True)

    def candle(self, p, yaw, height, reach=350.0):
        """height: wysokość środka świecy nad blatem (połowa modelu)."""
        p = (p[0], p[1] + height, p[2])
        self.model(CANDLE, p, yaw)
        self.effect(FLAME, self.around(p, yaw, (1, 33, -2)), yaw)
        self.light(self.around(p, yaw, (0, 60, 0)), WARM, reach)
        self.light(self.around(p, yaw, (1, 40, 0)), WARM_FLICKER, reach, True)

    def campfire(self, p, yaw, reach=700.0):
        self.model(CAMPFIRE, p, yaw)
        self.effect("FIRE_HOT.pfx", self.around(p, yaw, (-12, -7, 3)), yaw)
        self.sound("FIRE_MEDIUM", self.around(p, yaw, (-10, 10, -2)), 800.0)
        self.light(self.around(p, yaw, (-18, 60, 1)), WARM, reach)
        self.light(self.around(p, yaw, (-18, 40, 1)), (210, 59, 0), reach, True)


def wall_spots(lo, hi, doors, taken, blocks=(), step=40.0, half=20.0):
    """[(x, z, yaw)] wzdłuż czterech ścian; yaw kieruje oś +z do wnętrza. Bez miejsc przy drzwiach, za meblami i tam, gdzie ściana działowa dochodzi do muru."""
    out = []
    for axis, at, yaw in ((0, lo[0], 90.0), (0, hi[0], 270.0), (2, lo[2], 0.0), (2, hi[2], 180.0)):
        a, b = (lo[2], hi[2]) if axis == 0 else (lo[0], hi[0])
        for k in range(1, int((b - a) / step)):
            s = a + k * step
            if not a + half + 25 <= s <= b - half - 25:
                continue
            x, z = (at, s) if axis == 0 else (s, at)
            if any(math.hypot(x - q[0], z - q[1]) < 95 + half for q in doors):
                continue
            if any(q[0] - half < x < q[2] + half and q[1] - half < z < q[3] + half for q in (*taken, *blocks)):
                continue
            out.append((x, z, yaw))
    return out


def spread(spots, count, chosen=(), least=170.0):
    """Miejsca możliwie daleko od siebie i od już zajętych (najdalszy z pozostałych, zawsze w tej samej kolejności)."""
    picked, fixed = [], list(chosen)
    while spots and len(picked) < count:
        if fixed:
            far = max(spots, key=lambda s: (round(min(math.hypot(s[0] - q[0], s[1] - q[1]) for q in fixed), 3), s))
            if min(math.hypot(far[0] - q[0], far[1] - q[1]) for q in fixed) < least:
                break
        else:
            far = min(spots)
        picked.append(far)
        fixed.append(far)
    return picked


def hang(place, visual, spot, floor, ceiling, half_height):
    """Punkt i obrót rzeczy wiszącej na ścianie, nie wyżej niż pod stropem."""
    gap, height, inward = HANGS[visual]
    x, z, yaw = spot
    dx, dz = turn(0.0, gap, yaw)
    return (x + dx, floor + min(height, ceiling - floor - half_height - 12.0), z + dz), (yaw + 180.0) % 360 if inward else yaw


LAMPS = {"hut": 1, "cottage": 2, "town": 3, "farm": 4, "castle": 4}


def house_room(place, room, kind, items, doors, blocks, models, seed):
    """Izba mieszkalna: światło wypełniające, lampy na ścianach, świeca na stole, trofeum albo obraz i dywan pod stołem."""
    lo, hi = room["min"], room["max"]
    floor, ceiling = lo[1], hi[1]
    wide, deep = hi[0] - lo[0], hi[2] - lo[2]
    parts = 2 if deep > 1100 else 1
    for n in range(parts):
        place.light(((lo[0] + hi[0]) / 2, floor + 0.62 * (ceiling - floor), lo[2] + deep * (n + 0.5) / parts), COOL, 1.4 * math.hypot(wide, deep / parts))
    taken = [rectangle(models.get(i["visual"]), i["position"][0], i["position"][2], i["yaw"], 8.0) for i in items]
    spots = wall_spots(lo, hi, doors, taken, blocks)
    lamps = spread(spots, LAMPS[kind])
    for spot in lamps:
        place.lamp(*hang(place, LAMP, spot, floor, ceiling, 26.0))
    for item in items:
        if "TABLE" not in item["visual"]:
            continue
        box = models.get(item["visual"])
        x, z = turn(30.0 * (1 if unit(seed, 71) < 0.5 else -1), 12.0, item["yaw"])
        top = item["position"][1] + box["max"][1]
        place.candle((item["position"][0] + x, top, item["position"][2] + z), 360 * unit(seed, 72), -models.get(CANDLE)["min"][1])
        area = rectangle(models.get(CARPET), item["position"][0], item["position"][2], item["yaw"])
        if kind in ("town", "farm") and area[0] > lo[0] + 5 and area[2] < hi[0] - 5 and area[1] > lo[2] + 5 and area[3] < hi[2] - 5 and not any(area[0] < b[2] and b[0] < area[2] and area[1] < b[3] and b[1] < area[3] for b in blocks):
            place.model(CARPET, (item["position"][0], floor + 2.5, item["position"][2]), item["yaw"])
    if ceiling - floor > 235:  # w chacie pod niskim okapem duża rzecz by się nie zmieściła
        visual = PICTURE if unit(seed, 73) < 0.5 else HEAD
        box = models.get(visual)
        for spot in spread(wall_spots(lo, hi, doors, taken, blocks, half=box["max"][0] + 10), 1, lamps, 150.0):
            place.model(visual, *hang(place, visual, spot, floor, ceiling, box["max"][1]))


def underground(place, lo, hi, doors, seed, torches, bones=0, graves=0, webs=0, taken=(), models=None):
    """Komora podziemna: zimne światło nisko nad posadzką, pochodnie, pajęczyny w narożnikach, kości i nagrobki pod ścianami."""
    wide, deep = hi[0] - lo[0], hi[2] - lo[2]
    nx, nz = max(1, round(wide / 520)), max(1, round(deep / 520))
    for i in range(nx):
        for k in range(nz):
            x, z = lo[0] + wide * (i + 0.5) / nx, lo[2] + deep * (k + 0.5) / nz
            place.light((x, lo[1] + 55, z), CRYPT_LOW, 420.0)
            if (i + k) % 2 == 0:
                place.light((x, lo[1] + 0.6 * (hi[1] - lo[1]), z), CRYPT_HIGH, 520.0)
    lit = spread(wall_spots(lo, hi, doors, taken), torches, least=230.0)
    for spot in lit:
        place.torch(*hang(place, TORCH, spot, lo[1], hi[1], 40.0))
    for number, (x, z, yaw) in enumerate(((lo[0], lo[2], 45.0), (hi[0], hi[2], 225.0), (hi[0], lo[2], 315.0), (lo[0], hi[2], 135.0))[:webs]):
        dx, dz = turn(0.0, 72.0, yaw)
        place.effect(WEB, (x + dx, hi[1] - 105.0, z + dz), yaw)
    walls = [s for s in wall_spots(lo, hi, doors, taken, half=100.0)]
    for number, spot in enumerate(spread(walls, graves + bones, lit, 150.0)):
        x, z, yaw = spot
        if number < graves:
            visual = GRAVES[int(unit(seed, 80 + number) * len(GRAVES))]
            dx, dz = turn(0.0, 24.0, yaw)
            place.model(visual, (x + dx, lo[1] - models.get(visual)["min"][1] - 6, z + dz), yaw, True)
        else:
            visual = SKELETONS[int(unit(seed, 90 + number) * len(SKELETONS))]
            dx, dz = turn(0.0, 42.0, yaw)
            place.model(visual, (x + dx, lo[1] - models.get(visual)["min"][1], z + dz), yaw + (unit(seed, 95 + number) - 0.5) * 30)
