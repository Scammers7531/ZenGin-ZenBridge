"""Składanie całej wyspy z jednego ziarna: teren, rzeka, osada, port, krypta, jaskinia, drogi, rośliny, wyposażenie, światła i WayNet.

Wynik (Plan) nie dotyka świata: to siatka źródłowa oraz lista operacji changeset. Program stosuje go istniejącymi poleceniami ZenBridge.
"""
import math
from collections import Counter

from .. import defaults
from . import building, castle, dressing, facade, furnish, interactive, loot, mine, secrets, terrain, tower, workshops
from .borders import chaikin
from .cave import Cave, Outcrop, open_mouth
from .cells import LINK, OUTSIDE, Cells, rectangles
from .cottage import cottage
from .ground import BAND, BED, FOREST, GRASS, GRAVEL, ROCK, SAND, Cover, Distance
from .mesh import Edges, Mesh, footprint_planes, paint_strip, subtract_prism
from .noise import perlin, unit

PALETTE = {"grass": GRASS, "forest": FOREST, "beach": SAND, "seabed": BED, "rock": ROCK, "road": "NW_NATURE_PATH_06", "plaza": GRAVEL}
ROAD_SCALE = 445.0  # jednostek na powtórzenie wzdłuż drogi (E14)
DEEP = 3008.0  # dno widoczne tylko z daleka
_COMMON = dict(ceiling="NW_CITY_ROOF_INSIDE_01", beam="NW_CITY_WOODBEAM_02", roof_under="NW_CITY_HAFEN_HOLZWAND_02", stairs="NW_CITY_BODENDIELEN_02", top="NW_CITY_BODENDIELEN_02",
               step="NW_MISC_STRONG_STONEWALL_01", cellar_floor="NW_CITY_DUNGEONFLOOR_02", cellar_wall="NW_CITY_DUNGEONWALL_05")
INTERIORS = [  # wnętrza domów; elewację dobiera facade według typu domu (E28)
    dict(_COMMON, floor="NW_CITY_BODENDIELEN_01", inner="NW_CITY_INSIDEWALL_12"),
    dict(_COMMON, floor="NW_CITY_BODENDIELEN_02", inner="NW_CITY_HAFEN_HOLZWAND_01"),
]
VILLAGE = ("town", "cottage", "farm", "hut", "town", "cottage", "farm", "cottage", "hut")  # kolejność typów domów
OPEN = ("smithy", "tower")  # budowle osady bez izb: nie liczą się jako domy
STONE, STONE_FLOOR = "NW_CITY_DUNGEONWALL_05", "NW_CITY_DUNGEONFLOOR_02"
WATER = "NW_MISC_SWAMPWATER_SEA_01"
WATER_TEXTURE = "NW_WATER_LAKE01_A0.TGA"
PROPERTIES = {
    **{m: {"group": "EARTH", "smooth_angle": 90} for m in (*PALETTE.values(), *BAND)},
    **{m: {"group": "STONE", "smooth_angle": 90} for m in (ROCK, "NW_NATURE_STEIN_02")},
    "ZB_SEA": {"group": "WATER", "alpha_func": 2, "environment_mapping": True, "environment_mapping_strength": 0.4, "texture_anim_fps": 8,
               "wave_mode": 1, "wave_speed": 1, "wave_max_amplitude": 20, "wave_grid_size": 500},
    "ZB_RIVER": {"group": "WATER", "alpha_func": 2, "environment_mapping": True, "environment_mapping_strength": 0.4, "texture_anim_fps": 8},
    **{m: {"group": "WOOD"} for m in ("NW_CITY_BODENDIELEN_01", "NW_CITY_BODENDIELEN_02", "NW_CITY_HAFEN_HOLZWAND_01", "NW_CITY_HAFEN_HOLZWAND_02", "NW_CITY_WOODBEAM_02", "NW_CITY_ROOF_INSIDE_01")},
    **{m: {"group": "STONE"} for m in (STONE, STONE_FLOOR, "NW_MISC_STRONG_STONEWALL_01", "NW_CITY_INSIDEWALL_12", "NW_MISC_CAVEWALL_02", *(m for m in facade.materials() if "ROOF" not in m and "HOLZWAND" not in m and "GIEBEL" not in m and "WOOD" not in m))},
    **{m: {"group": "WOOD"} for m in facade.materials() if "HOLZWAND" in m or "GIEBEL" in m or "WOOD" in m or "ROOF" in m},
}
TEXTURES = {"ZB_SEA": WATER_TEXTURE, "ZB_RIVER": WATER_TEXTURE}


SEA_FLOOR = -600.0
SEA_REACH = 48000.0
FOG = 30000.0  # silnik nie rysuje terenu za mgłą: przy 14000 z gór po drugiej stronie wyspy zostawały wiszące kawałki (E26); mniej niż od brzegu do końca morza
SHORE = 4.0  # tafla sięga do miejsca, w którym grunt jest tyle nad morzem


def _thin(line, step):
    out = [line[0]]
    for p in line[1:-1]:
        if math.dist(p, out[-1]) >= step:
            out.append(p)
    return out + [line[-1]]


def to_world(origin, yaw, p):
    x, z = furnish.turn(p[0], p[2], yaw)
    return origin[0] + x, origin[1] + p[1], origin[2] + z


CAVE_DEPTH, CAVE_AXIS = 520.0, 85.0  # długość portalu i oś tunelu nad jego posadzką; tunel od wejścia schodzi w dół
CAVE_TUNNELS = [((0, 85, 400), (0, 85, 700), 225, 215), ((0, 85, 700), (0, -60, 1350), 215, 185), ((0, -60, 1350), (420, -110, 2150), 185, 420),
                ((0, -60, 1350), (-620, -170, 1900), 175, 190), ((-620, -170, 1900), (-1000, -220, 2550), 190, 360)]


def _probes(tunnels):
    """(x, oś, z, promień) punktów, w których nad tunelami musi być grunt: oś, oba boki i przód."""
    return [(a[0] + (b[0] - a[0]) * u + side * (ra + (rb - ra) * u), a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u + ahead * (ra + (rb - ra) * u), (ra + (rb - ra) * u) * (1.0 if not side and not ahead else 0.4) + 40)
            for a, b, ra, rb in tunnels for u in (0.25, 0.6, 1.0) for side, ahead in ((0, 0), (1, 0), (-1, 0), (0, 1))]


def _cave_zone(x, z, yaw, tunnels=CAVE_TUNNELS):
    """Środki obszaru, który może podnieść raise_over nad tunelami jaskini albo kopalni w (x, z)."""
    out = []
    for a, b, _, _ in tunnels:
        for p in (a, b):
            ox, oz = furnish.turn(p[0], p[2] - 550, yaw)
            out.append((x + ox, z + oz))
    return out


class Plan:
    def __init__(self, seed, models=None):
        self.models = models  # wymiary modeli: changeset, inaczej niż add_object, nie liczy brył otaczających (E11)
        self.seed, self.mesh, self.ops, self.report = seed, Mesh(), [], {"seed": seed, "problems": [], "notes": []}
        self.points, self.edges, self.names = {}, [], Counter()
        self.solid = []  # koła XZ zajęte przez budowle
        self.blocked = []  # koła XZ, w których nie rosną rośliny
        self.place, self.where = None, {}  # rodzaj miejsca, w którym stoją właśnie dodawane obiekty, i numer obiektu -> miejsce (łupy)
        self.river = []  # punkty osi rzeki (x, z) powyżej poziomu morza, dla mapy

    def add(self, cls, position, visual=None, yaw=0.0, name="", rotation=None, properties=None):
        if cls.startswith(("oCMob", "zCMover", "zCTrigger", "oCTrigger")):  # zestaw zmian nie uzupełnia pól jak add_object, a mebel z zerem stanów jest atrapą (E33)
            properties = defaults.with_defaults(cls, properties)[0]
        s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
        self.names[cls, name] += 1
        op = {"op": "add", "key": f"{cls}|{name or '@' + str(visual)}|{len(self.ops)}", "type": cls, "name": name, "position": [round(v, 3) for v in position],
              "rotation": rotation or [c, 0.0, s, 0.0, 1.0, 0.0, -s, 0.0, c], "parent": None, "visual": None, "properties": properties or {}}  # puste pola też: backend 1.0 czyta je bez sprawdzenia i bez nich sporadycznie pada
        op["properties"].pop("vob_static", None)
        fields = {k: op["properties"].pop(k) for k in ("cd_static", "cd_dynamic") if k in op["properties"]}
        reach = op["properties"].get("range") if cls == "zCVobLight" else None
        if visual:
            op["visual"] = visual
            fields.update(show_visual=True, vob_static=cls != "zCMover")
            if self.models:
                box = self.models.get(visual)
                corners = [furnish.turn(x, z, yaw) for x in (box["min"][0], box["max"][0]) for z in (box["min"][2], box["max"][2])]
                fields["bbox"] = {"min": [round(position[0] + min(q[0] for q in corners), 3), round(position[1] + box["min"][1], 3), round(position[2] + min(q[1] for q in corners), 3)],
                                  "max": [round(position[0] + max(q[0] for q in corners), 3), round(position[1] + box["max"][1], 3), round(position[2] + max(q[1] for q in corners), 3)]}
        elif cls in ("zCVobSpot", "zCVobStartpoint"):  # silnik szuka freepointów po bryle; z bryłą w (0, 0, 0) potwory ich nie widzą (E20)
            point = [round(v, 3) for v in position]
            fields.update(cd_static=False, cd_dynamic=False, show_visual=True, bbox={"min": point, "max": point})
        elif reach:
            fields["bbox"] = {"min": [round(v - reach, 3) for v in position], "max": [round(v + reach, 3) for v in position]}
        if fields:
            op["fields"] = fields
        if self.place:
            self.where[len(self.ops)] = self.place
        self.ops.append(op)

    def light(self, position, colour, reach, flicker=False):
        """Statyczne trafia do map światła; migoczące świeci w grze przy płomieniu."""
        properties = {"color": [*colour, 255], "range": round(float(reach), 1), "is_static": not flicker, "light_type": 0, "quality": 2, "can_move": not flicker}
        if flicker:
            shade = lambda k: [*(min(255, round(c * k)) for c in colour), 255]  # noqa: E731
            properties.update(on=True, color_animation_list=[shade(1.0), shade(0.86), shade(1.1), shade(0.93)], color_animation_fps=4.0, color_animation_smooth=True)
        self.add("zCVobLight", position, properties=properties)

    def _raw(self, cls, position, name, visual, yaw, half, properties, **fields):
        """Obiekt bez siatki: naklejka, cząsteczki albo dźwięk; bryłę podaje wołający."""
        s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
        self.names[cls, name] += 1
        self.ops.append({"op": "add", "key": f"{cls}|{name or '@' + str(visual)}|{len(self.ops)}", "type": cls, "name": name, "position": [round(v, 3) for v in position],
                         "rotation": [c, 0.0, s, 0.0, 1.0, 0.0, -s, 0.0, c], "parent": None, "visual": visual, "properties": dict(properties),
                         "fields": {"cd_static": False, "cd_dynamic": False, "show_visual": True, "vob_static": False,
                                    "bbox": {"min": [round(v - half, 3) for v in position], "max": [round(v + half, 3) for v in position]}, **fields}})

    def effect(self, position, visual, yaw=0.0, properties=None):
        properties = properties or {}
        self._raw("zCVob", position, "", visual, yaw, max(properties.get("decal_dimension", [40.0])), properties)

    def sound(self, position, name, radius):
        self._raw("zCVobSound", position, name, None, 0.0, radius, {"sound_name": name, "radius": float(radius), "volume": 100.0, "mode": 0, "volume_type": 0, "initially_playing": True})

    def waypoint(self, name, position):
        self.points[name] = (position[0] + 3.1, position[1], position[2] + 1.7)  # silnik gubi podłoże dokładnie pod wierzchołkiem siatki (E2)
        return name

    def link(self, a, b):
        if a != b and (a, b) not in self.edges and (b, a) not in self.edges:
            self.edges.append((a, b))

    def changeset(self):
        ops = list(self.ops)
        for name, p in self.points.items():
            ops.append({"op": "wp_add", "name": name, "position": [round(v, 3) for v in p], "direction": [0.0, 0.0, 1.0], "in_main_list": True, "water_depth": 0, "under_water": False})
        ops += [{"op": "edge_add", "a": a, "b": b} for a, b in self.edges]
        return {"format": "zenbridge-changeset-1", "base": "worldbuilder", "target": f"island-{self.seed}", "op_count": len(ops), "counts": dict(Counter(o["op"] for o in ops)), "ops": ops}


def choose_site(t, radius, want):
    """Najlepsze miejsce wg funkcji oceny want(x, z, wysokość, nachylenie lokalne) -> liczba albo None."""
    best = None
    for k in range(4, t.n - 4, 2):
        for i in range(4, t.n - 4, 2):
            x, z = t.world(i, k)
            if math.hypot(x, z) > radius:
                continue
            values = [t.sample(x + a * 900, z + b * 900) for a in (-1, 0, 1) for b in (-1, 0, 1)]
            score = want(x, z, values[4], max(values) - min(values))
            if score is not None and (best is None or score > best[0]):
                best = (score, x, z)
    return best and best[1:]


def generate(seed, models, n=97, cell=500.0, radius=15500.0, peak=5200.0, houses=7, features=("port", "crypt", "cave", "ruin", "smithy", "alchemy", "tower", "castle", "mine"), items=1.0, loot_value=1.0, locked_chests=0.68, furnishing=1.0, doors=0.6, secret_places=5, item_info=None, progress=lambda text: None):
    house_count = houses
    plan = Plan(seed, models)
    progress("teren")
    t = terrain.island(n, cell, seed, radius, peak)
    terrain.droplets(t, n * n, seed + 5)
    terrain.thermal(t, 8, 52)
    summit = max(range(n * n), key=lambda p: t.h[p])
    px, pz = t.world(summit % n, summit // n)
    terrain.coast(t, seed)
    river, level = terrain.river(t, (px * 0.75, pz * 0.6), seed, mouth_z=-0.12 * radius)
    plan.river = [p for p, y in zip(river, level) if y > 0]
    plan.report["river"] = {"length": round(sum(math.dist(a, b) for a, b in zip(plan.river, plan.river[1:]))), "source": [round(v) for v in river[0]], "mouth": [round(v) for v in river[-1]]}
    river_line = terrain.Line(river, 4000.0)
    near_river = lambda x, z: river_line(x, z)[0]  # noqa: E731

    # osada: płasko, nad morzem, z dala od rzeki, bliżej południa
    def town_score(x, z, h, spread):
        if not 150 < h < 1100 or near_river(x, z) < 3600:
            return None
        sea = min((r for r in range(1500, 9001, 500) for a in range(0, 360, 30) if t.sample(x + r * math.cos(math.radians(a)), z + r * math.sin(math.radians(a))) < 0), default=9999)
        return None if sea < 3000 else -spread - 0.12 * abs(sea - 3500) - 0.02 * (z + radius) - 0.35 * max(0.0, h - 350)
    town = choose_site(t, radius, town_score)
    if town is None:
        plan.report["problems"].append("nie ma miejsca na osadę: zwiększ radius albo zmień ziarno")
        plan.terrain = t
        return plan
    progress("układ i drogi")
    plaza_y = terrain.flatten(t, *town, 850, 2600)
    river_nodes = {(i, k) for k in range(n) for i in range(n) if near_river(*t.world(i, k)) < 520}
    saved = {q: t.h[q[1] * n + q[0]] for q in river_nodes}
    for q in river_nodes:  # droga przechodzi przez rzekę tylko mostem
        t.h[q[1] * n + q[0]] = -50.0

    # port: najbliższy łagodny brzeg
    def shore_score(x, z, h, spread):
        return None if not 40 < h < 170 or near_river(x, z) < 2200 else -math.hypot(x - town[0], z - town[1]) - spread
    shore = choose_site(t, radius * 1.25, shore_score) if "port" in features else None
    # krypta: wzgórze w głębi, z zapasem gruntu nad podziemiami
    crypt = "crypt" in features and choose_site(t, radius * 0.8, lambda x, z, h, s: None if h < 500 or s > 900 or near_river(x, z) < 1700 or not 5000 < math.hypot(x - town[0], z - town[1]) < 12000 else -s + 0.06 * min(9000.0, math.hypot(x - town[0], z - town[1])))
    # ruina: najchętniej za rzeką, żeby wyprawa prowadziła przez most
    ruin = None
    if "ruin" in features:
        def over_river(x, z):
            return any(near_river(town[0] + (x - town[0]) * u / 24, town[1] + (z - town[1]) * u / 24) < 350 for u in range(1, 24))

        def ruin_score(x, z, h, spread):
            far = math.hypot(x - town[0], z - town[1])
            if h < 260 or spread > 800 or near_river(x, z) < 1900 or not 4500 < far < 14000 or (crypt and math.hypot(x - crypt[0], z - crypt[1]) < 3500):
                return None
            apart = min(9000.0, math.hypot(x - crypt[0], z - crypt[1])) if crypt else 0.0
            return -spread + 0.03 * min(far, 9000.0) + 0.06 * apart + 0.15 * min(h, 1500) + (900 if over_river(x, z) else 0)
        ruin = choose_site(t, radius * 0.85, ruin_score)
        if ruin is None:
            plan.report["problems"].append("brak miejsca na ruinę")
    fort = None
    if "castle" in features:  # zamek: rozległe, możliwie równe wzniesienie z dala od osady i pozostałych celów
        def fort_score(x, z, h, spread):
            far = math.hypot(x - town[0], z - town[1])
            if h < 250 or near_river(x, z) < 3300 or not 5600 < far < 15000 or any(q and math.hypot(x - q[0], z - q[1]) < 4700 for q in (crypt, ruin, shore)):
                return None
            around = [t.sample(x + r * math.cos(k * 0.5236), z + r * math.sin(k * 0.5236)) for r in (1100, 2200) for k in range(12)]
            uneven = max(*around, h) - min(*around, h)
            crowd = 1.5 * max(0.0, 8200.0 - far)  # bliżej wypiera domy i kuźnię, bo cały pas do 3650 zostaje bez zabudowy (ziarno 91)
            return None if min(around) < 110 or uneven > 1300 else -uneven - crowd + 0.12 * min(h, 1500)
        fort = choose_site(t, radius * 0.85, fort_score)
        if fort is None:
            plan.report["notes"].append("nie znaleziono miejsca na zamek")
    roads, bridges = [], []
    avoid, crypt_yaw = (), None
    if crypt:  # droga prowadzi przed drzwi kaplicy i omija budynek, zejście i jaskinię od tyłu
        crypt_yaw = _crypt_yaw(t, crypt, t.sample(*crypt), {**CRYPT_BOXES, "SECRET": secrets.chamber_boxes(CRYPT_D, CRYPT_HALL + 1160.0)[-1]})[1]
        behind = furnish.turn(0, 700, crypt_yaw)
        avoid = ((*crypt, 760.0), (crypt[0] + behind[0], crypt[1] + behind[1], 620.0))
        front = furnish.turn(0, -1150, crypt_yaw)
    if ruin:
        ruin_yaw = math.degrees(math.atan2(-(town[0] - ruin[0]), -(town[1] - ruin[1])))
        step = furnish.turn(-185, -1000, ruin_yaw)
        ruin_door = (ruin[0] + step[0], ruin[1] + step[1])
        avoid = (*avoid, (*ruin, 700.0))
    if fort:
        fort_yaw = math.degrees(math.atan2(-(town[0] - fort[0]), -(town[1] - fort[1])))
        step = furnish.turn(0, -2300, fort_yaw)
        fort_door = (fort[0] + step[0], fort[1] + step[1])
        avoid = (*avoid, (*fort, 2180.0))
    for name, goal in (("PORT", shore), ("CRYPT", crypt and (crypt[0] + front[0], crypt[1] + front[1])), ("RUIN", ruin and ruin_door), ("CASTLE", fort and fort_door)):
        road = goal and terrain.path(t, town, goal, avoid=avoid, ford=river_nodes)
        if road:
            roads.append((name, _crossings(chaikin(chaikin(_thin(road, 420))), near_river, bridges)))
        elif name == "CASTLE":  # nieobowiązkowy: bez drogi nie powstaje
            fort = None
            if "castle" in features and goal:
                plan.report["notes"].append("zamek pominięty: brak drogi")
        elif name.lower() in features:
            plan.report["problems"].append(f"brak drogi: {name}")
    # jaskinia: stok, do którego da się dojść, a teren za wejściem szybko rośnie. Pagórek nad tunelami nie może przykryć niczego, co już stoi (E21).
    taken = [(*p, 1500.0) for _, r in roads for p in _thin(r, 300)] + [(*town, 2300.0)] + [(*q, 2300.0) for q in (crypt, ruin) if q] + ([(*fort, 3900.0)] if fort else [])

    def hillside(tunnels, others, taken, distances=(4500, 4000, 3600, 4000)):
        """(x, z, obrót) najlepszego stoku na podziemia o podanych tunelach albo None."""
        best, probes = None, _probes(tunnels)
        for k in range(6, n - 6, 2):
            for i in range(6, n - 6, 2):
                x, z = t.world(i, k)
                h = t.sample(x, z)
                if h < 200 or near_river(x, z) < 2000 or any(q and math.hypot(x - q[0], z - q[1]) < least for q, least in zip(others, distances)):
                    continue
                for yaw in range(0, 360, 30):
                    dx, dz = furnish.turn(0, 1, yaw)
                    front = abs(t.sample(x - dx * 700, z - dz * 700) - h)
                    if front > 220:
                        continue
                    cover = math.inf  # grunt nad stropem w osi i na obu bokach każdego tunelu
                    for px, py, pz, r in probes:
                        ox, oz = furnish.turn(px, pz - 550, yaw)  # portal stoi 550 przed punktem stoku
                        cover = min(cover, t.sample(x + ox, z + oz) - h - py - r)
                        if cover < -700:
                            break
                    if cover >= -700:  # brakujący grunt dosypuje raise_over
                        apart = min(math.hypot(x - q[0], z - q[1]) for q in others if q)
                        score = 0.8 * min(cover, 120) - front + 0.05 * min(apart, 8000.0) - 0.06 * max(0.0, math.hypot(x - town[0], z - town[1]) - 11000.0)  # cele rozrzucone po wyspie, nie stłoczone przy osadzie (E27)
                        if (best is None or score > best[0]) and all(math.dist(p, q[:2]) > q[2] for p in _cave_zone(x, z, yaw, tunnels) for q in taken):
                            best = (score, x, z, yaw)
        return best and best[1:]

    def approach(name, site, tunnels):
        """Droga do wejścia w stoku; obchodzi pagórek nad tunelami, także gdy wejście jest od strony przeciwnej niż osada (ziarno 46)."""
        dx, dz = furnish.turn(0, 1, site[2])
        mouth = (site[0] - dx * 900, site[1] - dz * 900)
        mound = [(*p, min(1250.0, math.dist(p, mouth) - 60)) for p in _cave_zone(*site, tunnels)]
        road = terrain.path(t, town, mouth, avoid=(*avoid, *mound), ford=river_nodes)
        if road:
            roads.append((name, _crossings(chaikin(chaikin(_thin(road, 420))), near_river, bridges)))
        return bool(road)
    cave_site = hillside(CAVE_TUNNELS, (town, crypt, ruin), taken) if "cave" in features else None
    if cave_site:
        if not approach("CAVE", cave_site, CAVE_TUNNELS):
            plan.report["problems"].append("brak drogi: CAVE")
    elif "cave" in features:
        plan.report["problems"].append("nie znaleziono stoku na jaskinię")
    mine_site = None
    if "mine" in features:  # nieobowiązkowa: bez stoku albo drogi nie powstaje
        around = [(*p, 1500.0) for _, r in roads for p in _thin(r, 300)] + taken + ([(*p, 2800.0) for p in _cave_zone(*cave_site)] if cave_site else [])
        mine_site = hillside(mine.TUNNELS, (town, crypt, ruin, cave_site), around, (7500, 4000, 3600, 4000))  # dalej od osady niż jaskinia, bo zajmuje dużo miejsca i wypierała domy
        if mine_site is None or not approach("MINE", mine_site, mine.TUNNELS):
            plan.report["notes"].append("nie znaleziono stoku na kopalnię" if mine_site is None else "kopalnia pominięta: brak drogi")
            mine_site = None
    underground = [(site, tunnels) for site, tunnels in ((cave_site, CAVE_TUNNELS), (mine_site, mine.TUNNELS)) if site]
    for q, h in saved.items():
        t.h[q[1] * n + q[0]] = h
    bed = {(i, k) for k in range(n) for i in range(n) if near_river(*t.world(i, k)) < 470}
    for bridge in bridges:  # oba przyczółki na jednym poziomie, z zapasem nad wodą
        a, b = bridge["ends"]
        water = max(level[min(range(len(river)), key=lambda j: math.dist(river[j], p))] for p in (a, b))
        bridge["y"] = max((t.sample(*a) + t.sample(*b)) / 2, water + 150)
        for p in (a, b):
            terrain.flatten(t, *p, 260, 520, bridge["y"], bed)
    for _, road in roads:
        for part in _parts(road, bridges):
            terrain.carve_road(t, part, 420, 900, "road", bed)
    for k in range(n):
        for i in range(n):
            x, z = t.world(i, k)
            if math.hypot(x - town[0], z - town[1]) < PLAZA:
                t.flags[i, k] = "plaza"
    plan.report.update(town=town, port=shore, crypt=crypt, cave=cave_site, ruin=ruin, castle=fort, mine=mine_site, bridges=len(bridges), roads={n_: round(sum(math.dist(a, b) for a, b in zip(r, r[1:]))) for n_, r in roads}, plaza_y=round(plaza_y))

    # place pod budynki muszą powstać przed trójkątami terenu; domy omijają cały obszar, który dalej wyrównuje zamek i krypta (promień + przejście), bo zasypałby im drzwi (ziarno 104)
    progress("budynki i siatka terenu")
    sites = _village(t, seed, house_count, town, plaza_y, roads, near_river, [q for q in (shore and (*shore, 900.0), crypt and (*crypt, 1800.0), *((*site[:2], 1500.0) for site, _ in underground), *((*p, 1450.0) for site, tunnels in underground for p in _cave_zone(*site, tunnels)), ruin and (*ruin, 1500.0), fort and (*fort, 3650.0)) if q], [kind for kind in OPEN if kind in features])
    built = sum(site["info"]["kind"] not in OPEN for site in sites)
    if built < house_count:
        plan.report["notes"].append(f"zmieściło się {built} z {house_count} domów")
    for kind, label in (("smithy", "kuźnię"), ("tower", "wieżę strażniczą")):
        if kind in features and not any(site["info"]["kind"] == kind for site in sites):
            plan.report["notes"].append(f"nie znaleziono miejsca na {label}")
    if crypt:
        crypt_y = terrain.flatten(t, *crypt, 900, 900)
    if ruin:
        ruin_y = terrain.flatten(t, *ruin, 720, 700)
    if fort:
        fort_y = terrain.flatten(t, *fort, 2350, 1300, sum(t.sample(fort[0] + a * 1400, fort[1] + b * 1400) for a in (-1, 0, 1) for b in (-1, 0, 1)) / 9)
    fronts = []
    for site, tunnels in underground:
        cx, cz, turned = site
        dx, dz = furnish.turn(0, 1, turned)
        fx, fz = cx - dx * 550, cz - dz * 550
        base = terrain.flatten(t, fx, fz, 420, 350)
        # próbki są w układzie portalu (front w z=0); portal zostaje odsłonięty, więc podnosimy dopiero za nim
        lift = terrain.raise_over(t, [(fx + furnish.turn(px, pz, turned)[0], fz + furnish.turn(px, pz, turned)[1], 420, base + py + r + 160) for px, py, pz, r in _probes(tunnels) if pz > CAVE_DEPTH - 100], 900,
                                  lambda x, z: terrain.smoothstep(CAVE_DEPTH - 330, CAVE_DEPTH - 60, (x - fx) * dx + (z - fz) * dz))  # noqa: B023
        plan.report["cave_lift" if tunnels is CAVE_TUNNELS else "mine_lift"] = round(lift)
        fronts.append(((fx, base, fz), turned, tunnels))

    t.h = [max(h, SEA_FLOOR) for h in t.h]
    parts = [(name, part) for name, r in roads for part in _parts(r, bridges)]
    lanes = [_lane(r, 385.0, seed + 7 * q, town) for q, (_, r) in enumerate(parts)] + [_lane(site["lane"], 205.0, seed + 90 + q, town) for q, site in enumerate(sites) if site["lane"]]
    lane_distance = Distance([line for line, _ in lanes])
    quiet = [(site["x"], site["z"], 0.62 * max(site["size"])) for site in sites] + [(*town, PLAZA)] + ([(*crypt, 700.0)] if crypt else []) + ([(*ruin, 760.0)] if ruin else []) + ([(*fort, 2250.0)] if fort else [])
    cover = Cover(t, seed, [line for line, _ in lanes], quiet, (*town, PLAZA), [(*_xz(front, turned, (0, 0, CAVE_DEPTH * 0.8)), 1150.0) for front, turned, _ in fronts])
    ground = cover.paint(terrain.triangles(t, seed, floor=SEA_FLOOR))
    kinds = Counter(f[0] for f in ground.faces)
    for number, (line, widths) in enumerate(lanes):
        painted = paint_strip(ground, line, widths, PALETTE["road"], ROAD_SCALE)
        if number < len(parts):
            faces = plan.report.setdefault("road_faces", {})
            faces[parts[number][0]] = faces.get(parts[number][0], 0) + painted
    for x0, z0, x1, z1 in terrain.flat_cells(t, SEA_FLOOR):
        ground.poly(PALETTE["seabed"], [(x0, SEA_FLOOR, z0), (x1, SEA_FLOOR, z0), (x1, SEA_FLOOR, z1), (x0, SEA_FLOOR, z1)], (0.0, 1.0, 0.0), DEEP)
    sea = _sea_cells(t, ground.faces)  # przed wycięciem otworów na budynki
    for index, site in enumerate(sites):
        reach = 0.72 * max(site["size"])
        if any(math.hypot((i + 0.5) * t.cell / 2 - t.half - site["x"], (k + 0.5) * t.cell / 2 - t.half - site["z"]) < reach for i, k in sea):
            plan.report["problems"].append(f"dom {index} stoi nad wodą")
    plan.report["terrain"] = {"triangles": len(ground.faces), "materials": dict(kinds), "highest": round(max(t.h)), "land_m2": round(sum(1 for h in t.h if h > 0) * cell * cell / 1e4)}

    rooms_done = []
    suited = sorted((k for k, site in enumerate(sites) if site["info"]["kind"] in DOORS), key=lambda k: unit(seed, 640, k))
    with_door = set(suited[:round(doors * len(suited))])  # w NEWWORLD drzwi ma mniejszość domów, reszta stoi otworem
    for index, site in enumerate(sites):
        x, z, y, yaw, mesh, info = (site[k] for k in ("x", "z", "y", "yaw", "mesh", "info"))
        w, d = info["size"]
        subtract_prism(ground, footprint_planes(x, z, w / 2 - 5, d / 2 - 5, yaw))
        plan.mesh.extend(mesh, (x, y, z), yaw)
        plan.blocked.append((x, z, 1000.0 if info["kind"] == "tower" else 0.72 * max(w, d)))  # drzewa nie zasłaniają strażnikowi drogi
        plan.solid.append((x, z, 0.5 * min(w, d)))
        if info["kind"] == "smithy":
            workshops.equip(plan, models, (x, y, z), yaw, f"H{index}", to_world)
            continue
        if info["kind"] == "tower":
            tower.equip(plan, models, (x, y, z), yaw, f"H{index}", to_world)
            continue
        if info["kind"] == "town" and "alchemy" in features and "alchemy" not in plan.report:
            info["role"], plan.report["alchemy"] = "alchemist", f"H{index}"
        _outfit(plan, models, info, (x, y, z), yaw, seed + index * 31, f"H{index}", town, plaza_y, furnishing, index in with_door)
        _yard(plan, t, models, info, (x, y, z), yaw, seed + index * 37, lane_distance)
        rooms_done.append(len(info["rooms"]))
    plan.report["houses"] = {"count": built, "rooms": sum(rooms_done), "kinds": dict(Counter(site["info"]["kind"] for site in sites))}

    if shore and roads and roads[0][0] == "PORT":
        _pier(plan, t, shore, roads[0][1])
    for number, bridge in enumerate(bridges):
        _bridge(plan, number, bridge, t)
    if ruin:
        _ruin(plan, t, ground, models, (ruin[0], ruin_y, ruin[1]), ruin_yaw, seed)
    if fort:
        _castle(plan, ground, models, (fort[0], fort_y, fort[1]), fort_yaw, seed, town, plaza_y, furnishing)
    if crypt:
        _crypt(plan, t, ground, models, crypt, crypt_y, seed, crypt_yaw, item_info if secret_places else None, loot_value)
    for front, turned, tunnels in fronts:
        if tunnels is CAVE_TUNNELS:
            _cave(plan, t, ground, models, front, turned, seed)
        else:
            _mine(plan, t, ground, models, front, turned, seed, item_info, lane_distance)
    plan.edges_xz = Edges(ground.faces)
    plan.mesh.faces += ground.faces
    _water(plan, t, river, level, sea)
    _roads_net(plan, t, roads, town, plaza_y, sites, bridges)
    plan.blocked.append((*town, PLAZA + 260))
    _life(plan, t, seed, town, plaza_y, sites, near_river, lane_distance, cover)
    progress("rośliny")
    _plants(plan, t, models, seed, lane_distance, near_river, cover)
    plan.surroundings = (t, lane_distance, near_river, cover)
    if item_info is not None:  # bez danych o przedmiotach ze skryptów gry (testy geometrii) wyspa powstaje bez łupów
        progress("łupy")
        add_loot(plan, models, item_info, seed, items, loot_value, locked_chests)
        found = plan.report.setdefault("secrets", [])
        found += secrets.outdoors(plan, models, item_info, seed, secret_places - len(found), loot_value, *plan.surroundings)
        plan.report["loot"]["lockpicks"] = loot.lockpicks(plan, item_info)
        if items > 0:
            plan.report["notes"] += [f"{visual} jest nie do użycia: na wyspie nie ma {name}" for name, visual in loot.missing_tools(plan)]
    _clear_ground(plan, t)
    _check_ground(plan, t, sites, [part for _, part in parts])
    hub = plan.points["WB_TOWN"]
    plan.add("zCVobStartpoint", hub, name="START_WB")
    plan.add("zCZoneVobFarPlaneDefault", hub, properties={"vob_far_plane_z": 11500.0, "inner_range_percentage": 1.0})
    plan.add("zCZoneZFogDefault", hub, properties={"range_center": FOG, "inner_range_percentage": 0.7, "color": [120, 130, 140, 255], "fade_out_sky": False, "override_color": False})
    plan.terrain = t
    return plan


def add_loot(plan, models, item_info, seed, items=1.0, loot_value=1.0, locked_chests=0.68):
    """Zawartość skrzyń, zamki i przedmioty na gotowym planie; terenu i budynków nie rusza."""
    plan.report["loot"] = {**loot.chests(plan, item_info, seed, loot_value, locked_chests), "on_furniture": loot.tops(plan, models, item_info, seed, items),
                           "in_the_wild": loot.wild(plan, models, item_info, seed, items, *plan.surroundings)}


PLAZA = 720.0


def _widths(line, base, seed):
    """Szerokość drogi waha się o kilkanaście procent, jak wydeptana ścieżka."""
    out, s = [], 0.0
    for a, b in zip(line, line[1:] + line[-1:]):
        out.append(base * (1 + 0.24 * perlin(seed + 71, s / 900, 0.5)))
        s += math.dist(a, b)
    return out


def _lane(line, base, seed, town):
    """(łamana, szerokości) bez odcinka na placu; koniec przy placu zwęża się, więc droga rozpływa się w żwirze, a nie kończy prostokątem."""
    widths = _widths(line, base, seed)
    outside = [math.dist(p, town) > PLAZA * 0.86 for p in line]
    if all(outside) or sum(outside) < 2:
        return line, widths
    inner_first = not outside[0]
    points = [(p, w) for p, w, o in zip(line, widths, outside) if o]
    if not inner_first:
        points.reverse()
    run, out = 0.0, []
    for q, (p, w) in enumerate(points):
        run += math.dist(p, points[q - 1][0]) if q else 0.0
        out.append((p, w * (0.35 + 0.65 * min(1.0, run / 420))))
    if not inner_first:
        out.reverse()
    return [p for p, _ in out], [w for _, w in out]


CAMPS = 4


def _check_ground(plan, t, sites, roads):
    """Gotowy teren wobec tego, co na nim stoi: drzwi nie mogą być zasypane ani wisieć, a droga nie może mieć ściany (E21, ziarno 11)."""
    for index, site in enumerate(sites):
        door = site["info"]["door"]
        gaps = [t.sample(*_xz((site["x"], 0.0, site["z"]), site["yaw"], (door[0], 0, door[1] - far))) - site["y"] for far in (90, 220)]
        if max(abs(g) for g in gaps) > 70:
            plan.report["problems"].append(f"drzwi domu {index} {'zasypane' if max(gaps) > 70 else 'nad ziemią'}: {max(gaps, key=abs):.0f}")
    steepest = 0.0
    for road in roads:
        line = _thin(road, 200)
        for a, b in zip(line, line[1:]):
            length = math.dist(a, b)
            if length > 120:
                steepest = max(steepest, abs(t.sample(*a) - t.sample(*b)) / length)
    plan.report["steepest_road_deg"] = round(math.degrees(math.atan(steepest)), 1)
    if steepest > 0.5:
        plan.report["problems"].append(f"droga za stroma: {plan.report['steepest_road_deg']} stopni")


def _life(plan, t, seed, town, plaza_y, sites, near_river, lane_distance, cover):
    """Freepointy, z których korzystają skrypty gry. Odległości z NEWWORLD (E20): rozmowa 170 między parą, FP_ROAM ok. 320 od waypointu obozowiska, 20 nad gruntem."""
    count = Counter()

    def spot(kind, x, z, yaw, y=None):
        count[kind] += 1
        x, z = plan.edges_xz.clear_spot(x, z)
        plan.add("zCVobSpot", (x, (t.sample(x, z) if y is None else y) + 20, z), name=f"FP_{kind}_WB_{count[kind]:02d}", yaw=yaw)
    for pair in range(2):  # dwie pary naprzeciw siebie, obok środka placu
        a = 2 * math.pi * (unit(seed, 81) + 0.5 * pair)
        x, z = town[0] + 330 * math.cos(a), town[1] + 330 * math.sin(a)
        for side in (-1, 1):
            px, pz = x - side * 85 * math.sin(a), z + side * 85 * math.cos(a)
            spot("SMALLTALK", px, pz, math.degrees(math.atan2(x - px, z - pz)))
    for site in sites:
        origin, door, back = (site["x"], site["y"], site["z"]), site["info"]["door"], site["info"]["walls"][1]
        side = -1 if door[0] > 0 else 1
        x, _, z = to_world(origin, site["yaw"], (door[0] + side * 190, 0, door[1] - 95))
        spot("GUARD" if site["info"]["kind"] == "tower" else "STAND", x, z, site["yaw"] + 180)
        if site["info"]["kind"] not in ("hut", *OPEN):
            for k in (-1, 1):
                x, _, z = to_world(origin, site["yaw"], (k * 150, 0, back + 250))
                spot("PICK", x, z, site["yaw"] + 90 * k)
    camps = []
    roads = [(n, p) for n, p in plan.points.items() if n.startswith("WB_ROAD")]
    for attempt in range(1500):
        if len(camps) == CAMPS or not roads:
            break
        u = lambda q: unit(seed + 640, attempt, q)  # noqa: E731, B023
        near, p = roads[int(u(1) * len(roads))]
        a, r = u(2) * 2 * math.pi, 1000 + 1100 * u(3)
        x, z = p[0] + r * math.cos(a), p[2] + r * math.sin(a)
        if math.dist((x, z), town) < 3300 or lane_distance(x, z) < 780 or any(math.dist((x, z), c) < 2600 for c in camps):
            continue
        ring = [(x + 320 * math.cos(k * math.pi / 2 + a), z + 320 * math.sin(k * math.pi / 2 + a)) for k in range(4)]
        path = [(x + (p[0] - x) * s / 8, z + (p[2] - z) * s / 8) for s in range(9)]
        if any(near_river(*q) < 900 or cover.at(*q)[1] < 300 or cover.at(*q)[0] < 100 for q in ring + path):
            continue
        heights = [t.sample(*q) for q in path]
        step = r / 8
        if max(abs(b - c) / step for b, c in zip(heights, heights[1:])) > 0.32 or max(t.sample(*q) for q in ring) - min(t.sample(*q) for q in ring) > 170:
            continue
        if any(math.dist(q, (s[0], s[1])) < s[2] + 160 for q in ring + path for s in plan.solid):
            continue
        name = plan.waypoint(f"WB_CAMP_{len(camps)}", (x, t.sample(x, z) + 95, z))
        plan.link(near, name)
        for q in ring:
            spot("ROAM", *q, math.degrees(math.atan2(x - q[0], z - q[1])))
        plan.blocked += [(x, z, 480.0)] + [(*q, 170.0) for q in path]
        camps.append((x, z))
    plan.report["freepoints"], plan.report["camps"] = dict(count), len(camps)
    ground = lambda x, z, visual, sink=4.0: t.sample(x, z) - plan.models.get(visual)["min"][1] - sink  # noqa: E731
    outside = dressing.Place(plan, (0.0, 0.0, 0.0), 0.0)
    for number, (x, z) in enumerate(camps):
        a = 2 * math.pi * unit(seed, 660 + number)
        fx, fz = x + 150 * math.cos(a), z + 150 * math.sin(a)
        if number % 2 == 0:  # obóz ludzi; pozostałe to legowiska zwierząt
            outside.campfire((fx, ground(fx, fz, dressing.CAMPFIRE), fz), 360 * unit(seed, 670 + number), 900.0)
        for k in range(3):
            b = a + 1.3 + 1.7 * k
            sx, sz = x + 215 * math.cos(b), z + 215 * math.sin(b)
            visual = dressing.LOGS if k == 0 and number % 2 == 0 else dressing.STONES if k else dressing.SKELETONS[number % 3]
            outside.model(visual, (sx, ground(sx, sz, visual, 6.0), sz), 360 * unit(seed, 680 + number, k))
    _square(plan, t, seed, town, lane_distance, outside, ground)
    if len(camps) < CAMPS:
        plan.report["notes"].append(f"zmieściło się {len(camps)} z {CAMPS} obozowisk")


def _square(plan, t, seed, town, lane_distance, place, ground):
    """Plac osady: studnia, ognisko z ławkami i latarnie, wszystko z dala od wylotów dróg i punktów rozmów."""
    busy = [(o["position"][0], o["position"][2], 130.0) for o in plan.ops if o["type"] == "zCVobSpot"] + [(p[0], p[2], 150.0) for p in plan.points.values()]
    start = unit(seed, 700) * 2 * math.pi

    def free(radius, reach):
        """Najspokojniejsze miejsce na okręgu wokół środka placu."""
        spots = []
        for k in range(36):
            a = start + k * math.pi / 18
            x, z = town[0] + radius * math.cos(a), town[1] + radius * math.sin(a)
            room = min([math.hypot(x - q[0], z - q[1]) - q[2] for q in busy] + [lane_distance(x, z) - 190])
            if room > reach and not any(math.hypot(x - s[0], z - s[1]) < s[2] + reach for s in plan.solid):
                spots.append((round(min(room, 900.0), 1), x, z, a))
        return max(spots) if spots else None

    def turned(x, z):
        return math.degrees(math.atan2(town[0] - x, town[1] - z))
    placed = Counter()
    for visual, radius, reach in ((dressing.WELL, 0.62 * PLAZA, 150.0), (dressing.CAMPFIRE, 0.66 * PLAZA, 190.0), *[(dressing.STREETLAMP, 0.86 * PLAZA, 40.0)] * 3):
        spot = free(radius, reach)
        if not spot:
            continue
        _, x, z, a = spot
        y, yaw = ground(x, z, visual), turned(x, z)
        placed[visual] += 1
        busy.append((x, z, reach + 120))
        if visual == dressing.CAMPFIRE:
            place.campfire((x, y, z), yaw, 900.0)
            for side in (-1, 1):  # ławki po obu stronach ognia, przodem do niego
                bx, bz = x - side * 195 * math.sin(a), z + side * 195 * math.cos(a)
                place.model(dressing.BENCH, (bx, ground(bx, bz, dressing.BENCH), bz), math.degrees(math.atan2(x - bx, z - bz)), True, "oCMobInter", mob_name="MOBNAME_BENCH")
                plan.solid.append((bx, bz, 90.0))
        else:
            place.model(visual, (x, y, z), yaw, True)
        if visual == dressing.STREETLAMP:
            place.light((x, y + 165, z), dressing.WARM, 900.0)
            place.light((x, y + 165, z), (253, 217, 134), 700.0, True)
        plan.solid.append((x, z, reach if visual != dressing.STREETLAMP else 40.0))
    plan.report["square"] = dict(placed)


def _bridge_at(bridges, a, b):
    """(numer mostu, czy w odwrotnym kierunku), jeśli odcinek drogi jest mostem."""
    for number, bridge in enumerate(bridges):
        for back, ends in ((False, bridge["ends"]), (True, bridge["ends"][::-1])):
            if (a, b) == ends:
                return number, back
    return None


def _crossings(road, near_river, bridges, bank=760.0):
    """Zastępuje odcinki drogi w korycie prostym mostem. Kolejna droga korzysta z istniejącego mostu, jeśli jest blisko."""
    out, i = [], 0
    while i < len(road):
        if near_river(*road[i]) >= bank or not out:
            out.append(road[i])
            i += 1
            continue
        while i < len(road) and near_river(*road[i]) < bank:
            i += 1
        if i == len(road):
            break
        a, b = out[-1], road[i]
        for bridge in bridges:
            p, q = bridge["ends"]
            if math.dist(a, p) + math.dist(b, q) < 2600 or math.dist(a, q) + math.dist(b, p) < 2600:
                ends = (p, q) if math.dist(a, p) + math.dist(b, q) <= math.dist(a, q) + math.dist(b, p) else (q, p)
                while len(out) > 1 and math.dist(out[-1], ends[0]) < 500:
                    out.pop()
                while i < len(road) - 1 and math.dist(road[i], ends[1]) < 500:
                    i += 1
                out += [*ends]
                break
        else:
            bridges.append({"ends": (a, b)})
            out.append(b)
            i += 1
    return out


def _parts(road, bridges):
    """Odcinki drogi po ziemi, bez mostów."""
    out, part = [], [road[0]]
    for a, b in zip(road, road[1:]):
        if _bridge_at(bridges, a, b):
            out.append(part)
            part = [b]
        else:
            part.append(b)
    return [p for p in [*out, part] if len(p) > 1]


def _bridge(plan, number, bridge, t):
    """Drewniany most na palach: poziomy pomost, podłużnice i poręcze, a tam, gdzie pomost kończy się nad ziemią, stopnie."""
    a, b = bridge["ends"]
    length, yaw = math.dist(a, b), math.degrees(math.atan2(b[0] - a[0], b[1] - a[1]))
    wood, post = "NW_CITY_BODENDIELEN_02", "NW_CITY_WOODBEAM_02"
    c = Cells(ground=-900.0)
    c.solid((-165, -20, -110), (165, 10, length + 110), wood)
    for x in (-120, 90):
        c.solid((x, -56, -40), (x + 30, -20, length + 40), post)
    spans = max(2, round(length / 420))
    for s in range(1, spans):
        z = length * s / spans
        for x in (-150, 120):
            c.solid((x, -900, z - 15), (x + 30, -20, z + 15), post)
    rails = max(3, round(length / 230))
    for x in (-165, 153):
        for s in range(rails + 1):
            z = min(length - 12, length * s / rails)
            c.solid((x, 10, z), (x + 12, 104, z + 12), post)
        c.solid((x, 92, 0), (x + 12, 104, length), post)
    origin = (a[0], bridge["y"], a[1])
    steps = []  # przyczółek leży wyżej niż droga, gdy po jednej stronie rzeki grunt jest niski (E34, ziarno 82)
    for side, edge in ((-1, -110.0), (1, length + 110.0)):
        reach, drop = 0.0, 0.0
        for _ in range(4):  # stopnie schodzą aż do gruntu, a grunt może dalej opadać
            low = min(t.sample(*_xz(origin, yaw, (x, 0, edge + side * reach))) for x in (-130, 0, 130)) - bridge["y"]
            drop = 10.0 - low
            reach = max(0.0, drop) / 0.42
        for k in range(math.ceil(drop / 17) if drop > 14 else 0):
            n = math.ceil(drop / 17)
            near, far = edge + side * reach * k / n, edge + side * reach * (k + 1) / n
            c.solid((-150, -900, min(near, far)), (150, 10 - drop * (k + 1) / (n + 1), max(near, far)), wood)
        steps.append(reach if drop > 14 else 0.0)
    bridge["steps"] = [round(s) for s in steps]
    mesh, _ = c.build({"*": {"floor": wood, "wall": post, "ceiling": wood}}, 300.0)
    plan.mesh.extend(mesh, origin, yaw)
    ends = [plan.waypoint(f"WB_BRIDGE{number}_{tag}", to_world(origin, yaw, (0, 105, z))) for tag, z in (("A", 60.0), ("B", length - 60.0))]
    for tag, near, side, z in (("A", ends[0], -1, -110.0), ("B", ends[1], 1, length + 110.0)):
        far = steps[0 if side < 0 else 1]
        if far:  # punkt u stóp stopni: droga dochodzi pod kątem, a wejść można tylko na wprost
            foot = plan.waypoint(f"WB_BRIDGE{number}_{tag}0", to_world(origin, yaw, (0, 95, z + side * (far + 60))))
            x, _, w = plan.points[foot]
            plan.points[foot] = (x, t.sample(x, w) + 95, w)
            plan.link(foot, near)
    middle = plan.waypoint(f"WB_BRIDGE{number}_M", to_world(origin, yaw, (0, 105, length / 2)))
    plan.link(ends[0], middle)
    plan.link(middle, ends[1])
    plan.report.setdefault("bridge_lengths", []).append(round(length))


RUIN_STYLE = dict(floor="NW_CITY_DUNGEONFLOOR_02", inner="NW_CITY_DUNGEONWALL_05", ceiling="NW_CITY_DUNGEONWALL_05", wall="NW_MISC_STRONG_STONEWALL_01", top="NW_MISC_STRONG_STONEWALL_01",
                  step="NW_MISC_STRONG_STONEWALL_01", stairs="NW_CITY_DUNGEONFLOOR_02", cellar_floor="NW_CITY_DUNGEONFLOOR_02", cellar_wall="NW_CITY_DUNGEONWALL_05", roof="", gable="", beam="")


def _ruin(plan, t, ground, models, origin, yaw, seed):
    """Zarośnięta ruina strażnicy: wyszczerbione mury pod gołym niebem i ocalała piwnica ze skrzynią."""
    mesh, info = building.house("RUIN", 900, 960, 2, 270, cellar=True, style=RUIN_STYLE, decay=0.6, seed=seed)
    subtract_prism(ground, footprint_planes(origin[0], origin[2], 445, 475, yaw))
    plan.mesh.extend(mesh, origin, yaw)
    plan.solid.append((origin[0], origin[2], 440.0))
    plan.blocked.append((origin[0], origin[2], 620.0))
    stairs = next(q for q in info["links"] if q["kind"] == "stairs" and q["from"] == "RUINK")
    chain = [plan.waypoint(f"WB_RUIN_{tag}", to_world(origin, yaw, (p[0], p[1] + 95, p[2]))) for tag, p in
             (("OUT", (-185, 0, -680)), ("IN", (-185, 15, -370)), ("MID", (-185, 15, -100)), ("D1", (-20, 15, -100)), ("D2", (130, 15, -100)), ("TOP0", (150, 15, 370)), ("TOP", stairs["top"]), ("LOW", stairs["bottom"]))]
    for a, b in zip(chain, chain[1:]):
        plan.link(a, b)
    cellar = next(r for r in info["rooms"] if r["name"] == "RUINK")
    x, _, z = stairs["bottom"]
    items, _, _ = furnish.furnish(cellar, "crypt", [(x - 60, z - 60, x + 60, z + 60), stairs["opening"]], models, seed + 77, [stairs["opening"]], [(x, z)])
    plan.place = "ruin"
    for item in items:
        plan.add(item["type"], to_world(origin, yaw, item["position"]), item["visual"], (item["yaw"] + yaw) % 360, properties={**item["properties"], "cd_static": True, "cd_dynamic": True})
    plan.place = None
    dressing.underground(dressing.Place(plan, origin, yaw), cellar["min"], cellar["max"], [(x, z)], seed + 61, 2, bones=2, webs=3,
                         taken=[stairs["opening"], *(furnish.rectangle(models.get(i["visual"]), i["position"][0], i["position"][2], i["yaw"], 10.0) for i in items)], models=models)
    for q in range(22):  # zarastanie: przy murach i w środku, poza ścieżką do schodów
        a, b = (unit(seed, 950 + q, 1) - 0.5) * 1350, (unit(seed, 950 + q, 2) - 0.5) * 1350
        inside = abs(a) < 400 and abs(b) < 420
        if inside and (a > -90 or b < -40) or not inside and (abs(a) < 500 and abs(b) < 530 or b < -480 and abs(a + 185) < 260):
            continue
        visual = ("NW_NATURE_FARN_102P.3DS", "NW_NATURE_BUSH_25P.3DS", "NW_NATURE_GRASSGROUP_01.3DS")[q % 3]
        wx, _, wz = to_world(origin, yaw, (a, 0.0, b))
        plan.add("zCVob", (wx, (origin[1] + 15 if inside else t.sample(wx, wz)) - models.get(visual)["min"][1] - 20, wz), visual, unit(seed, 950 + q, 3) * 360, properties={"cd_static": False, "cd_dynamic": False, "far_clip_scale": 0.5})


def _castle(plan, ground, models, origin, yaw, seed, town, plaza_y, furnishing):
    """Zamek z castle.py: mury i donżon, mechanizm bramy, a komnaty wyposażone tak jak izby domów, lecz według przeznaczenia."""
    walls, keep, info = castle.castle(seed)
    subtract_prism(ground, footprint_planes(origin[0], origin[2], castle.HALF - 5, castle.HALF - 5, yaw))
    plan.mesh.extend(walls, origin, yaw)
    place = to_world(origin, yaw, (0.0, 0.0, castle.KEEP_Z))
    plan.mesh.extend(keep, place, yaw)
    plan.solid.append((origin[0], origin[2], castle.HALF))
    for sx in (-1, 1):  # koło o promieniu połowy boku nie obejmuje baszt: obozowisko stawało w murze (E39)
        for sz in (-1, 1):
            x, _, z = to_world(origin, yaw, (sx * 1170.0, 0.0, sz * 1170.0))
            plan.solid.append((x, z, 560.0))
    plan.blocked.append((origin[0], origin[2], 2350.0))
    yard = castle.equip(plan, models, origin, yaw, to_world)
    _outfit(plan, models, info, place, yaw, seed + 4100, "KEEP", town, plaza_y, furnishing)
    plan.link(yard, "WB_KEEP_DOOR_OUT")
    plan.report["castle_rooms"] = len(info["rooms"])


def _village(t, seed, count, town, plaza_y, roads, near_river, reserved, extras=()):
    """Domy przy placu i drogach, a nie na okręgu: każdy frontem do najbliższej drogi, w nierównych odstępach, na możliwie płaskim gruncie."""
    lines = [r for _, r in roads]
    sites = []

    def nearest(x, z):
        """Punkt drogi albo brzegu placu, do którego dom ma ścieżkę."""
        d = math.hypot(x - town[0], z - town[1]) or 1.0
        rim = (town[0] + (x - town[0]) / d * PLAZA * 0.8, town[1] + (z - town[1]) / d * PLAZA * 0.8)
        spots = [(math.dist((x, z), rim), rim)] + [(math.dist((x, z), p), p) for r in lines for p in r]
        return min(spots)

    def add(kind, index, mesh, info, score=lambda uneven, r, gap, h: uneven + 0.16 * (r - PLAZA) + 0.25 * gap):
        half = 0.5 * math.hypot(*info["size"])
        best = None
        for attempt in range(1260):
            if attempt == 420 and best:
                break  # dalej szukamy tylko wtedy, gdy przy placu nie ma miejsca: osada nad brzegiem rośnie wzdłuż dróg (ziarna 5 i 11)
            u = lambda q: unit(seed + 500 + index, attempt, q)  # noqa: E731, B023
            a, r = u(1) * 2 * math.pi, PLAZA + half + 60 + (u(2) ** 1.4 * 3600 if attempt < 420 else 1200 + 5400 * u(2))
            x, z = town[0] + r * math.cos(a), town[1] + r * math.sin(a)
            h = t.sample(x, z)
            if h < 170 or near_river(x, z) < 1100 + half or any(math.hypot(x - q[0], z - q[1]) < q[2] + half for q in reserved):
                continue
            if any(math.hypot(x - q["x"], z - q["z"]) < half + q["half"] + 190 for q in sites):
                continue
            gap, goal = nearest(x, z)
            if gap < half + 230 or gap > half + 1500:
                continue
            around = [t.sample(x + half * math.cos(k * 0.785), z + half * math.sin(k * 0.785)) for k in range(8)]
            rated = score(max(around) - min(around), r, abs(gap - half - 420), h) + 90 * u(3)
            if best is None or rated < best[0]:
                best = (rated, x, z, goal, u(4))
        if best is None:
            return
        _, x, z, goal, turn = best
        yaw = math.degrees(math.atan2(-(goal[0] - x), -(goal[1] - z))) + (turn - 0.5) * 34
        sites.append(dict(x=x, z=z, yaw=yaw, mesh=mesh, info=info, size=info["size"], half=half, goal=goal))
    for index in range(count):
        kind = VILLAGE[index % len(VILLAGE)]
        choice = facade.FOR_KIND[kind]
        style = facade.styled(INTERIORS[int(unit(seed, index, 41) * len(INTERIORS))], choice[int(unit(seed, index, 42) * len(choice))])
        add(kind, index, *cottage(f"H{index}", kind, seed * 13 + index, style, cellar=index % 4 == 0))
    if "smithy" in extras:  # kuźnia stoi jak dom: przy placu lub drodze, ale nie wprost przy cudzej ścianie
        add("smithy", count, *workshops.smithy())
    if "tower" in extras:  # wieża na skraju osady, możliwie wysoko, żeby strażnik widział drogę
        add("tower", count + 1, *tower.tower(), score=lambda uneven, r, gap, h: 1.5 * uneven - 0.25 * (r - PLAZA) + 0.25 * gap - 0.8 * h)
    for site in sites:  # podłoga na średniej wysokości gruntu, więc fundament widać tylko od strony stoku
        x, z = site["x"], site["z"]
        level = sum(t.sample(x + a * site["half"] * 0.7, z + b * site["half"] * 0.7) for a in (-1, 0, 1) for b in (-1, 0, 1)) / 9
        site["y"] = terrain.flatten(t, x, z, site["half"] + 120, 420, max(level, 150.0))
        door = furnish.turn(site["info"]["door"][0], site["info"]["door"][1] - 70, site["yaw"])
        step = furnish.turn(site["info"]["door"][0], site["info"]["door"][1] - 330, site["yaw"])
        start, middle = (x + door[0], z + door[1]), (x + step[0], z + step[1])
        at_plaza = math.dist(middle, town) < PLAZA * 1.15  # drzwi wychodzą wprost na żwir: ścieżka byłaby zawijasem bez sensu
        site["lane"] = None if at_plaza else chaikin(chaikin([start, middle, site["goal"]])) if math.dist(middle, site["goal"]) > 120 else [start, middle]
        site["gate"] = middle if at_plaza else site["lane"][-1]
    return sites


YARD = [("OC_FIREWOOD_V2.3DS", 0.8, 0), ("NW_HARBOUR_BARREL_01.3DS", 0.7, 0), ("NW_HARBOUR_CRATE_01.3DS", 0.45, 0), ("NW_MISC_STRAW_01.3DS", 0.5, 14), ("OC_SAECKE_01.3DS", 0.35, 0), ("NW_CITY_CART_01.3DS", 0.3, 0)]


def _yard(plan, t, models, info, origin, yaw, seed, lane_distance):
    """Otoczenie domu: okna i okiennice, zapasy pod okapem, trawa przy murze i płot ogródka na tyłach."""
    X, Z = info["walls"]
    u = lambda a, b=0: unit(seed, 700 + a, b)  # noqa: E731

    def put(visual, x, z, turn, y=None, sink=0.0, solid=True):
        wx, _, wz = to_world(origin, yaw, (x, 0.0, z))
        ground = t.sample(wx, wz) if y is None else origin[1] + y
        base = -models.get(visual)["min"][1] - sink if y is None else 0.0
        plan.add("zCVob", (wx, ground + base, wz), visual, (turn + yaw) % 360, properties={"cd_static": solid, "cd_dynamic": solid})
    for w in info["windows"]:
        x, y, z = w["at"]
        side = 1 if x > 0 else -1
        put("NW_CITY_WINDOW_WOOD_OUT_01.3DS", x + 5 * side, z, w["yaw"], y=y, solid=False)
    taken = []
    for number, (visual, chance, sink) in enumerate(YARD):
        if u(number, 1) > chance:
            continue
        box = furnish.rectangle(models.get(visual), 0.0, 0.0, 0.0)
        side = 1 if u(number, 2) < 0.5 else -1
        half = max(box[2] - box[0], box[3] - box[1]) / 2
        z = -Z + 160 + u(number, 3) * (2 * Z - 260)
        x = side * (X + half + 14)
        if any(s == side and abs(z - q) < half + r + 15 for s, q, r in taken):
            continue
        taken.append((side, z, half))
        put(visual, x, z, 90.0 * int(u(number, 4) * 4) + (u(number, 5) - 0.5) * 22, sink=sink)
    for number in range(9):  # kępy przy murze zasłaniają ostrą krawędź między ścianą a ziemią
        side, z = (1 if number % 2 else -1), -Z + 80 + u(40 + number) * (2 * Z - 160)
        if number < 7:
            if not any(s == side and abs(z - q) < r + 90 for s, q, r in taken):
                put("NW_NATURE_SIDEPLANT_01.3DS", side * (X + 22), z, -90.0 * side, sink=4, solid=False)
        else:
            put("NW_NATURE_SIDEPLANT_01.3DS", (u(60 + number) - 0.5) * 1.5 * X, Z + 22, 180.0, sink=4, solid=False)
    if info["kind"] != "hut" and u(80) < 0.75:  # ogródek: trzy boki płotu, przęsło 320
        wide, deep = 3, 2
        x0 = -160.0 * wide
        z0 = Z + 60
        panels = [(x0 + 160 + 320 * k, z0 + 320 * deep, 0.0) for k in range(wide) if k != 1] + [(s * 160.0 * wide, z0 + 160 + 320 * k, 90.0) for s in (-1, 1) for k in range(deep)]
        for x, z, turn in panels:
            wx, _, wz = to_world(origin, yaw, (x, 0.0, z))
            if lane_distance(wx, wz) > 330 and not any(math.hypot(wx - q[0], wz - q[1]) < q[2] * 0.7 for q in plan.solid[:-1]):
                put("NW_NATURE_FENCE_01.3DS", x, z, turn, sink=22)
                plan.blocked.append((wx, wz, 130.0))


# typ domu -> modele drzwi; chata ma na nie za niski otwór
DOORS = {"cottage": ("DOOR_NW_POOR_01.MDS", "DOOR_NW_NORMAL_01.MDS"), "farm": ("DOOR_NW_POOR_01.MDS", "DOOR_NW_NORMAL_01.MDS"), "town": ("DOOR_NW_NORMAL_01.MDS", "DOOR_NW_RICH_01.MDS")}
SWING = (95.0, 130.0)  # wolne miejsce przy drzwiach: połowa szerokości i głębokość w głąb pokoju


def _door(plan, info, origin, yaw, seed):
    """Drzwi w wejściu. Model z ramą ma 170 x 250 i środek 10 od osi, więc rama kryje się w ościeżu; przód (ZS_POS0_FRONT) patrzy na zewnątrz."""
    x, y, z = next(q["at"] for q in info["links"] if q["kind"] == "door" and q["from"] == "")
    visual = DOORS[info["kind"]][unit(seed, 641) < 0.5]
    cls, fields = interactive.recipe(visual)
    plan.add(cls, to_world(origin, yaw, (x + 10.0, y, z)), visual, yaw, properties={**fields, "cd_static": False, "cd_dynamic": True})
    plan.report["doors"] = plan.report.get("doors", 0) + 1


def _outfit(plan, models, info, origin, yaw, seed, tag, town, plaza_y, furnishing=1.0, door=False):
    """Wyposażenie i WayNet budynku: meble nie mogą rozciąć przejść, a waypointy wynikają z tras omijających to, co stoi."""
    doors = [l for l in info["links"] if l["kind"] == "door"]
    stairs = [l for l in info["links"] if l["kind"] == "stairs"]
    ports = {r["name"]: [] for r in info["rooms"]}  # pomieszczenie -> [(waypoint, x, z)]
    place = lambda name, x, y, z: plan.waypoint(f"WB_{tag}_{name}", to_world(origin, yaw, (x, y + 95, z)))  # noqa: E731
    for index, d in enumerate(doors):
        x, y, z = d["at"]
        if d["from"] == "":
            outer, inner = place("DOOR_OUT", x, 0, z - 190), place("DOOR_IN", x, y, z + 75)
            ports[d["to"]].append((inner, x, z + 75))
            plan.link(outer, inner)
        else:
            a, b = place(f"D{index}A", x - 65, y, z), place(f"D{index}B", x + 65, y, z)
            ports[d["from"]].append((a, x - 65, z))
            ports[d["to"]].append((b, x + 65, z))
            plan.link(a, b)
    for index, s in enumerate(stairs):
        (ax, ay, az), (bx, by, bz) = s["bottom"], s["top"]
        a, b = place(f"S{index}A", ax, ay, az), place(f"S{index}B", bx, by, bz)
        ports[s["from"]].append((a, ax, az))
        ports[s["to"]].append((b, bx, bz))
        plan.link(a, b)
    if door:
        _door(plan, info, origin, yaw, seed)
    for room in info["rooms"]:
        name, lo, hi = room["name"], room["min"], room["max"]
        free = [(x - 60, z - 60, x + 60, z + 60) for _, x, z in ports[name]]
        if door:
            free += [(q["at"][0] - SWING[0], lo[2], q["at"][0] + SWING[0], lo[2] + SWING[1]) for q in doors if q["from"] == "" and q["to"] == name]
        blocks = [s["opening"] for s in stairs if name in (s["from"], s["to"])] + info["blocks"].get(name, [])
        kind = "cellar" if room["level"] < 0 else info["kind"]
        items, skipped, space = furnish.furnish(room, info.get("roles", {}).get(name) or (info.get("role", kind) if room["level"] == 0 else kind), free + blocks, models, seed + room["level"] * 7 + ord(name[-1]), blocks, [(x, z) for _, x, z in ports[name]], furnishing)
        for v in skipped:
            plan.report.setdefault("furniture_skipped", Counter())[v] += 1
        plan.place = kind
        for item in items:
            solid = "BEDHIGH" not in item["visual"] and (item["type"] != "zCVob" or any(w in item["visual"] for w in ("CUPBOARD", "TABLE", "BARREL")))  # łóżka w NEWWORLD nie mają kolizji statycznej
            plan.add(item["type"], to_world(origin, yaw, item["position"]), item["visual"], (item["yaw"] + yaw) % 360, properties={**item["properties"], "cd_static": solid, "cd_dynamic": True})
            for sx, sz in item["stand"]:
                plan.report.setdefault("interaction_points", []).append([round(v, 1) for v in to_world(origin, yaw, (sx, lo[1], sz))])
        plan.place = None
        centre = ((lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2)
        place_in, doorways = dressing.Place(plan, origin, yaw), [(x, z) for _, x, z in ports[name]]
        if room["level"] < 0:
            dressing.underground(place_in, lo, hi, doorways, seed + 31, 1, webs=2, taken=blocks + [furnish.rectangle(models.get(i["visual"]), i["position"][0], i["position"][2], i["yaw"]) for i in items], models=models)
        else:
            dressing.house_room(place_in, room, kind, items, doorways, blocks, models, seed)
        spot = space.middle(centre, doorways)
        node = place(name, spot[0], lo[1], spot[1])
        for number, (port, x, z) in enumerate(ports[name]):
            middle = space.route((x, z), spot)
            if middle is None:
                plan.report["problems"].append(f"brak przejścia {port} -> {node}")
                continue
            previous = port
            for step, (mx, mz) in enumerate(middle):
                w = place(f"{name}_V{number}{step}", mx, lo[1], mz)
                plan.link(previous, w)
                previous = w
            plan.link(previous, node)


def _pier(plan, t, shore, road):
    # kierunek w morze: najkrótsza droga do głębokiej wody
    best = min(((r, a) for a in range(0, 360, 10) for r in range(400, 6001, 200) if t.sample(shore[0] + r * math.sin(math.radians(a)), shore[1] + r * math.cos(math.radians(a))) < -260), default=None)
    if not best:
        plan.report["problems"].append("brak głębokiej wody przy porcie")
        return
    reach, yaw = best
    base = t.sample(*shore)
    deck = base + 12
    length = reach + 500.0
    c = Cells(ground=-900.0)
    wood, post = "NW_CITY_BODENDIELEN_02", "NW_CITY_WOODBEAM_02"
    c.solid((-190, deck - 28, -120), (190, deck, length), wood)
    c.solid((-650, deck - 28, length), (650, deck, length + 380), wood)
    z = 260.0
    while z < length + 380:
        for x in (-175, 145):
            c.solid((x, -900, z), (x + 30, deck - 28, z + 30), post)
        z += 420
    for x in (-630, 600):
        c.solid((x, -900, length + 180), (x + 30, deck + 90, length + 210), post)
    mesh, _ = c.build({"*": {"floor": wood, "wall": wood, "ceiling": wood}})
    origin = (shore[0], 0.0, shore[1])
    plan.mesh.extend(mesh, origin, yaw)
    previous = plan.waypoint("WB_PORT_SHORE", to_world(origin, yaw, (0, deck + 95, -60)))
    steps = max(1, round(length / 800))
    for s in range(1, steps + 1):
        w = plan.waypoint(f"WB_PORT_PIER_{s}", to_world(origin, yaw, (0, deck + 95, length * s / steps + (150 if s == steps else 0))))
        plan.link(previous, w)
        previous = w
    for index, (x, z, visual) in enumerate(((-480, length + 110, "NW_HARBOUR_BARRELGROUP_01.3DS"), (430, length + 120, "NW_HARBOUR_BARREL_01.3DS"), (500, length + 240, "NW_HARBOUR_BARREL_01.3DS"))):
        plan.add("zCVob", to_world(origin, yaw, (x, deck + (98 if "GROUP" in visual else 56), z)), visual, yaw, properties={"cd_static": True, "cd_dynamic": True})
    for side, share in ((1, 0.62), (-1, 0.86)):  # łodzie cumują tam, gdzie jest dość głęboko
        at = to_world(origin, yaw, (side * 390, 0.0, length * share))
        if t.sample(at[0], at[2]) < -120:
            plan.add("zCVob", at, "NW_HARBOUR_SMALL_BOAT_01.3DS" if side > 0 else "NW_HARBOUR_SMALL_BOAT_02.3DS", yaw + (0 if side > 0 else 180), properties={"cd_static": True, "cd_dynamic": True, "far_clip_scale": 1.5})
    plan.blocked.append((shore[0], shore[1], 700))
    plan.report["pier"] = {"length": round(length + 380), "yaw": yaw, "deck": round(deck)}


CRYPT_D, CRYPT_HALL = -460.0, 1540.0
CRYPT_BOXES = {"HALL": ((-650, CRYPT_D, CRYPT_HALL), (650, CRYPT_D + 340, CRYPT_HALL + 1160)),
               "SIDEA": ((-1180, CRYPT_D, CRYPT_HALL + 260), (-690, CRYPT_D + 280, CRYPT_HALL + 760)),
               "SIDEB": ((690, CRYPT_D, CRYPT_HALL + 260), (1180, CRYPT_D + 280, CRYPT_HALL + 760))}


PLATE_ROOM = (1060.0, CRYPT_HALL + 560.0, 1180.0, CRYPT_HALL + 720.0)  # wolne miejsce przed płytką w komorze SIDEB


def _crypt_yaw(t, site, y, boxes):
    """(najmniejszy grunt nad podziemiami, obrót), przy którym jest go najwięcej."""
    best = None
    for yaw in range(0, 360, 15):
        cover = min(t.sample(*_xz((site[0], y, site[1]), yaw, (x, 0, z))) - (y + b[1][1]) for b in boxes.values()
                    for x in (b[0][0], (b[0][0] + b[1][0]) / 2, b[1][0]) for z in (b[0][2], (b[0][2] + b[1][2]) / 2, b[1][2]))
        if best is None or cover > best[0]:
            best = (cover, yaw)
    return best


def _crypt(plan, t, ground, models, site, y, seed, yaw, item_info=None, loot_value=1.0):
    """Kamienna kaplica, prosty bieg w dół pod opadającym stropem, sala z filarami, dwie boczne komory, a z danymi o przedmiotach także ukryta komora za salą."""
    H, D, floor = 320.0, CRYPT_D, 15.0  # wysokość kaplicy, poziom posadzki podziemi i kaplicy względem terenu
    top, run = 500.0, (floor - D) * building.STAIR_RUN
    low = top + run
    hall, boxes = CRYPT_HALL, CRYPT_BOXES
    cover = min(t.sample(*_xz((site[0], y, site[1]), yaw, (x, 0, z))) - (y + b[1][1]) for b in (*boxes.values(), secrets.chamber_boxes(D, hall + 1160.0)[-1])
                for x in (b[0][0], (b[0][0] + b[1][0]) / 2, b[1][0]) for z in (b[0][2], (b[0][2] + b[1][2]) / 2, b[1][2]))
    plan.report["crypt_cover"] = round(cover)
    if cover < 60:
        plan.report["problems"].append(f"za mało gruntu nad kryptą: {cover:.0f}")
    c = Cells(ground=D - 40)
    c.solid((-450, D - 40, -400), (450, floor + H + 40, 400))
    segments, parts = [], 5
    for i in range(-1, parts):  # -1: podest na górze; strop każdego odcinka 240 nad jego najwyższym stopniem
        z0, z1 = (390.0, top) if i < 0 else (top + run * i / parts, top + run * (i + 1) / parts)
        ceiling = floor + 240 - (floor - D) * max(i, 0) / parts
        segments.append((z0, z1, ceiling))
        c.solid((-105, D - 40, z0), (105, ceiling + 40, z1))
    c.solid((-150, D - 40, low), (150, D + 290, hall))
    c.solid((-1220, D - 40, hall - 40), (1220, D + 380, hall + 1200))
    c.room((-410, floor, -360), (410, floor + H, 360), "CHAPEL")
    c.opening(2, -400, 40, (-80, floor), (80, floor + 240), OUTSIDE, "CHAPEL")
    c.opening(2, 360, 30, (-65, floor), (65, floor + 230), "CHAPEL", "CORR")
    c.solid((-120, D - 40, -460), (120, floor - 7, -400), STONE)
    for z0, z1, ceiling in segments:
        c.room((-65, D, z0), (65, ceiling, z1), "CORR")
    c.solid((-65, D, 390), (65, floor, top), STONE_FLOOR)
    c.stairs((-65, D, top), (65, floor, low), "-z", 24, STONE_FLOOR)
    c.room((-110, D, low), (110, D + 250, hall - 40), "CORR")
    for name, box in boxes.items():
        c.room(*box, name)
    end = hall + 1160.0
    if item_info is not None:
        hidden = secrets.chamber_boxes(D, end)
        c.solid((-230, D - 40, end), (230, D + 340, hidden[-1][1][2] + 40))
        for box in hidden:
            c.room(*box, "HALL")
    c.opening(2, hall - 40, 40, (-65, D), (65, D + 240), "CORR", "HALL")
    c.opening(0, -690, 40, (D, hall + 420), (D + 230, hall + 580), "SIDEA", "HALL")
    c.opening(0, 650, 40, (D, hall + 420), (D + 230, hall + 580), "HALL", "SIDEB")
    for x in (-330, 270):
        for z in (hall + 260, hall + 840):
            c.solid((x, D, z), (x + 60, D + 340, z + 60), STONE)
    mesh, info = c.build({"*": {"floor": STONE_FLOOR, "wall": STONE, "ceiling": STONE}, "": {"floor": STONE, "wall": "NW_MISC_STRONG_STONEWALL_01", "ceiling": STONE}})
    mesh.fit_walls(STONE, D, 340.0)
    mesh.extend(building.gable_roof(800, 900, floor + H + 40, 430, 75, "NW_CITY_ROOF_04", "NW_MISC_STRONG_STONEWALL_01", "NW_CITY_HAFEN_HOLZWAND_02", 24.0), (0.0, 0.0, 0.0), 90)
    origin = (site[0], y, site[1])
    subtract_prism(ground, footprint_planes(*_xz(origin, yaw, (0, 0, 0)), 445, 395, yaw))
    out = max(z1 for _, z1, ceiling in segments if ceiling + 40 > -60)  # zejście wystaje z ziemi do tego miejsca
    subtract_prism(ground, footprint_planes(*_xz(origin, yaw, (0, 0, (395 + out) / 2)), 100, (out - 395) / 2, yaw))
    plan.mesh.extend(mesh, origin, yaw)
    plan.report["crypt_portals"] = len(info["portals"])
    plan.solid += [(site[0], site[1], 430.0), (*_xz(origin, yaw, (0, 0, 700)), 130.0)]
    for z in (0, 600, 1000):
        plan.blocked.append((*_xz(origin, yaw, (0, 0, z)), 900 if z == 0 else 420))
    w = lambda name, x, h, z: plan.waypoint(f"WB_CRYPT_{name}", to_world(origin, yaw, (x, h + 95, z)))  # noqa: E731
    chain = [w("OUT", 0, t.sample(*_xz(origin, yaw, (0, 0, -620))) - y, -620), w("DOOR", 0, floor, -300), w("CHAPEL", 0, floor, 250), w("STAIR_TOP", 0, floor, 445), w("STAIR_LOW", 0, D, low + 70),
             w("HALL_A", 0, D, hall + 100), w("HALL_B", 0, D, hall + 500), w("HALL_C", 0, D, hall + 1060)]
    for a, b in zip(chain, chain[1:]):
        plan.link(a, b)
    plan.link(chain[6], w("SIDEA", -935, D, hall + 500))
    plan.link(chain[6], w("SIDEB", 935, D, hall + 500))
    place = dressing.Place(plan, origin, yaw)
    lo, hi = boxes["HALL"]
    coffins = [(side * 480.0, hall + 860.0) for side in (-1, 1)]  # między filarami a ścianą, z dala od przejść do komór
    stand = models.get(dressing.COFFIN)
    plan.place = "crypt"
    for x, z in coffins:
        place.model(dressing.COFFIN, (x, D - stand["min"][1], z), 0.0, True)
    solid = [furnish.rectangle(stand, x, z, 0.0) for x, z in coffins]
    dressing.underground(place, (-410, floor, -360), (410, floor + H, 360), [(0, -360), (0, 360)], seed + 51, 2, graves=1, webs=2, models=models)
    passages = [(0, hall), (lo[0], hall + 500), (hi[0], hall + 500)]
    if item_info is not None:  # na ukrytej ścianie nic nie wisi: zostałoby w powietrzu, a pochodnia na wysokości głowy zawraca postać (E34)
        passages += [(x, hi[2]) for x in (-150, 0, 150)]
    if item_info is not None:  # ruchoma ściana nie ma mapy światła: bez światła dynamicznego przed nią jest czarna i zdradza przejście (E34)
        place.light((0, D + 155, end - 250), (150, 160, 150), 700.0, True)
    dressing.underground(place, lo, hi, passages, seed + 52, 6, bones=4, graves=3, webs=4, taken=solid, models=models)
    for z0, z1, ceiling in segments[1::2]:
        place.light((0, ceiling - 130, (z0 + z1) / 2), dressing.CRYPT_LOW, 480.0)
        place.torch((-65.0 + 15, ceiling - 90, (z0 + z1) / 2), 90.0, 400.0)
    for side in ("SIDEA", "SIDEB"):
        lo, hi = boxes[side]
        near = hi[0] - 60 if side == "SIDEA" else lo[0] + 60
        items, _, _ = furnish.furnish({"min": lo, "max": hi}, "crypt", [*([PLATE_ROOM] if side == "SIDEB" else []), (near - 70, hall + 420, near + 70, hall + 580), (min(near, (lo[0] + hi[0]) / 2) - 50, hall + 450, max(near, (lo[0] + hi[0]) / 2) + 50, hall + 550)],
                                      models, seed + len(side) + ord(side[-1]), (), [(near, hall + 500), ((lo[0] + hi[0]) / 2, hall + 500)])
        for item in items:
            plan.add(item["type"], to_world(origin, yaw, item["position"]), item["visual"], (item["yaw"] + yaw) % 360, properties={**item["properties"], "cd_static": True, "cd_dynamic": True})
        full = [furnish.rectangle(models.get(i["visual"]), i["position"][0], i["position"][2], i["yaw"], 10.0) for i in items] + ([PLATE_ROOM] if side == "SIDEB" else [])
        dressing.underground(place, lo, hi, [(near, hall + 500)], seed + 53 + ord(side[-1]), 2, bones=2, webs=3, taken=full, models=models)
    plan.place = None
    if item_info is not None:
        plan.report.setdefault("secrets", []).append(secrets.chamber(plan, models, item_info, to_world, origin, yaw, D, end, ((boxes["SIDEB"][1][0] - 1, hall + 640.0), 90.0), seed, loot_value))
        place.light((0.0, D + 190.0, end + 330.0), dressing.CRYPT_LOW, 420.0)


def _xz(origin, yaw, p):
    q = to_world(origin, yaw, p)
    return q[0], q[2]


def _burrow(plan, t, ground, front, yaw, seed, sector, label, tunnels, bounds):
    """Wejście pod skałą w stoku i tunele za nim; sektor zaczyna się w połowie portalu. Zwraca pole tuneli."""
    x0, y, z0 = front
    depth = CAVE_DEPTH
    top = max(t.sample(*_xz(front, yaw, (a, 0, b))) for a in (-135, 0, 135) for b in (0, 200, depth + 60)) - y
    height = max(330.0, top + 60)
    c = Cells(ground=-120.0)
    c.solid((-135, -120, 0), (135, height, depth), "NW_MISC_CAVEWALL_02")
    c.room((-85, 0, 0), (85, 235, depth / 2), OUTSIDE)
    c.room((-85, 0, depth / 2), (85, 235, depth), sector)
    c.ops.append(((-85, 0, depth), (85, 235, depth + 40), LINK, None))
    mesh, _ = c.build({"*": {"floor": "NW_NATURE_KIES_01", "wall": "NW_MISC_CAVEWALL_02", "ceiling": "NW_MISC_CAVEWALL_02"}, "": {"floor": "NW_NATURE_KIES_01", "wall": "NW_MISC_CAVEWALL_02", "ceiling": "NW_MISC_CAVEWALL_02"}}, 1307.0)
    mesh.extend(Outcrop(135.0, height, depth, (118.0, 268.0), seed + 420).shell(ROCK, 1000.0))
    cave = Cave(tunnels, seed + 400)
    lo, hi = bounds
    surface = cave.surface(lo, hi, 90.0, "NW_NATURE_KIES_01", "NW_MISC_CAVEWALL_02", 700.0)
    rim, loops, margin = open_mouth(surface, depth, (-85, 0, 85, 235), "NW_MISC_CAVEWALL_02", 700.0)
    cover = min(t.sample(*_xz(front, yaw, p)) - y - p[1] for _, points, _ in surface.faces for p in points if p[2] > depth + 60)
    plan.report[sector.lower()] = {"site": [round(x0), round(y), round(z0)], "yaw": yaw, "faces": len(surface.faces), "rim_points": rim, "rim_loops": loops, "mouth_margin": round(margin, 1), "cover": round(cover)}
    if cover < 30 or loops != 1 or margin < 4:
        plan.report["problems"].append(f"{label}: pokrycie {cover:.0f}, pętle brzegu {loops}, zapas otworu {margin:.0f}")
    subtract_prism(ground, footprint_planes(*_xz(front, yaw, (0, 0, depth / 2)), 130, depth / 2 - 5, yaw))
    plan.mesh.extend(mesh, front, yaw)
    plan.mesh.extend(surface, front, yaw)
    plan.blocked.append((*_xz(front, yaw, (0, 0, -100)), 600))
    return cave


def _cave(plan, t, ground, models, front, yaw, seed):
    """Jaskinia z dwiema komorami."""
    depth = CAVE_DEPTH
    _burrow(plan, t, ground, front, yaw, seed, "CAVE", "jaskinia", CAVE_TUNNELS, ((-1500, CAVE_AXIS - 800, depth - 420), (1000, CAVE_AXIS + 520, depth + 2520)))
    w = lambda name, x, h, z: plan.waypoint(f"WB_CAVE_{name}", to_world(front, yaw, (x, h + 95, z)))  # noqa: E731
    hub = w("FORK", 0, -170, 1350)
    chain = [w("OUT", 0, 0, -300), w("GATE", 0, 0, depth / 2), w("IN", 0, 0, depth + 150), hub]
    for a, b in zip(chain, chain[1:]):
        plan.link(a, b)
    plan.link(hub, w("ROOM_A", 420, -220, 2150))
    low = w("BEND", -620, -280, 1900)
    plan.link(hub, low)
    plan.link(low, w("ROOM_B", -1000, -330, 2550))
    for p, reach in (((0, 170, depth + 150), 550), ((0, 20, 1350), 700), ((420, 90, 2150), 1100), ((-620, -110, 1900), 650), ((-1000, -110, 2550), 1000)):
        plan.light(to_world(front, yaw, p), (120, 134, 164), 1.25 * reach)
    place = dressing.Place(plan, front, yaw)
    place.campfire((575.0, -220.0 + 40.0, 2290.0), 0.0, 900.0)  # ślad po ludziach: ciepły punkt w zimnej jaskini, poza trasą


def _mine(plan, t, ground, models, front, yaw, seed, item_info, lane_distance):
    """Kopalnia z mine.py: sztolnia, chodniki i przodki z rudą."""
    (x0, z0), (x1, top), z1 = mine.BOUNDS
    cave = _burrow(plan, t, ground, front, yaw, seed + 60, "MINE", "kopalnia", mine.TUNNELS, ((x0, z0, CAVE_DEPTH - 420), (x1, top, z1)))
    w = lambda name, x, h, z: plan.waypoint(f"WB_MINE_{name}", to_world(front, yaw, (x, h + 95, z)))  # noqa: E731
    points, links = mine.waypoints()
    names = {name: w(name, x, axis - mine.DROP, z) for name, x, axis, z in points}
    chain = [w("OUT", 0, 0, -300), w("GATE", 0, 0, CAVE_DEPTH / 2), names[points[0][0]]]
    for a, b in [*zip(chain, chain[1:]), *((names[a], names[b]) for a, b in links)]:
        plan.link(a, b)
    plan.report["mine"]["ore"] = mine.equip(plan, t, models, cave, front, yaw, seed, to_world, item_info, lane_distance)


def _sea_cells(t, ground):
    """Pola siatki (połowa komórki terenu), na których grunt schodzi do poziomu morza. Tafla pod lądem jest szkodliwa: gdy przecina piwnicę,
    kompilator przypisuje całe morze do jej sektora i z brzegu widać samo dno (E24)."""
    size, cells = t.cell / 2, set()
    for face in ground:
        points = face[1]
        if min(p[1] for p in points) >= SHORE:
            continue
        wet = []
        for p, q in zip(points, points[1:] + points[:1]):
            if p[1] < SHORE:
                wet.append(p)
            if (p[1] < SHORE) != (q[1] < SHORE):
                k = (SHORE - p[1]) / (q[1] - p[1])
                wet.append(tuple(p[a] + k * (q[a] - p[a]) for a in range(3)))
        i0, i1 = (f((e(p[0] for p in wet) + t.half) / size) for f, e in ((math.floor, min), (math.ceil, max)))
        k0, k1 = (f((e(p[2] for p in wet) + t.half) / size) for f, e in ((math.floor, min), (math.ceil, max)))
        cells.update((i, k) for i in range(i0, max(i1, i0 + 1)) for k in range(k0, max(k1, k0 + 1)))
    return cells


def _water(plan, t, river, level, sea):
    reach, half, size = SEA_REACH, t.half, t.cell / 2
    around = ((-reach, -reach, reach, -half), (-reach, half, reach, reach), (-reach, -half, -half, half), (half, -half, reach, half))
    inside = [(a * size - half, b * size - half, c * size - half, d * size - half) for a, b, c, d in rectangles(sea)]
    for x0, z0, x1, z1 in (*around, *inside):
        nx, nz = max(1, math.ceil((x1 - x0) / 6000)), max(1, math.ceil((z1 - z0) / 6000))
        for i in range(nx):
            for k in range(nz):
                xa, xb, za, zb = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx, z0 + (z1 - z0) * k / nz, z0 + (z1 - z0) * (k + 1) / nz
                plan.mesh.poly("ZB_SEA", [(xa, 0.0, za), (xb, 0.0, za), (xb, 0.0, zb), (xa, 0.0, zb)], (0, 1, 0), 2000.0)
    for x0, z0, x1, z1 in around:  # za krawędzią terenu dno widoczne pod wodą
        plan.mesh.poly(PALETTE["seabed"], [(x0, SEA_FLOOR, z0), (x1, SEA_FLOOR, z0), (x1, SEA_FLOOR, z1), (x0, SEA_FLOOR, z1)], (0, 1, 0), DEEP)
    plan.report["sea"] = {"cells": len(sea), "faces": len(inside)}

    def bank(x, z, dx, dz, y):
        """Odległość od osi rzeki, w której brzeg wychodzi nad wodę; dalej tafla leżałaby pod ziemią."""
        return next((min(wide, d + 30.0) for d in range(60, int(wide), 30) if t.sample(x + dx * d, z + dz * d) > y + 15), wide)
    wide = 430.0
    rows, along = [], 0.0
    keep = [0]
    for j in range(1, len(river)):
        if math.dist(river[j], river[keep[-1]]) >= 400 or j == len(river) - 1:
            keep.append(j)
    for q, j in enumerate(keep):
        a, b = river[keep[max(0, q - 1)]], river[keep[min(len(keep) - 1, q + 1)]]
        dx, dz = b[0] - a[0], b[1] - a[1]
        size_ = math.hypot(dx, dz) or 1.0
        if q:
            along += math.dist(river[j], river[keep[q - 1]])
        y = max(level[j], 4.0)
        (x, z), ux, uz = river[j], -dz / size_, dx / size_
        left, right = bank(x, z, ux, uz, y), bank(x, z, -ux, -uz, y)
        rows.append(((x + ux * left, y, z + uz * left), (x - ux * right, y, z - uz * right), along / 900))
    for (a, b, v0), (c, d, v1) in zip(rows, rows[1:]):
        plan.mesh.poly("ZB_RIVER", [a, b, d], (0, 1, 0), uv=[(0, v0), (1, v0), (1, v1)])
        plan.mesh.poly("ZB_RIVER", [a, d, c], (0, 1, 0), uv=[(0, v0), (1, v1), (0, v1)])


CUT = 110.0  # odcinek między waypointami nie odchodzi od osi drogi dalej niż tyle: przy zakręcie skracałby drogę przez skałę albo wodę (E36)


def _strays(trail):
    """Największa odległość punktów drogi od cięciwy między pierwszym a ostatnim z nich."""
    (ax, az), (bx, bz) = trail[0], trail[-1]
    length = math.dist(trail[0], trail[-1])
    if length < 1:
        return 0.0
    out = 0.0
    for x, z in trail[1:-1]:
        q = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (z - az) * (bz - az)) / length ** 2))
        out = max(out, math.hypot(x - ax - q * (bx - ax), z - az - q * (bz - az)))
    return out


def _roads_net(plan, t, roads, town, plaza_y, sites, bridges):
    centre = plan.waypoint("WB_TOWN", (town[0], plaza_y + 95, town[1]))
    gates = []
    for index, site in enumerate(sites):  # dom łączy się ścieżką z placem albo z drogą, przy której stoi
        name = f"WB_H{index}_DOOR_OUT"
        px, _, pz = plan.points[name]
        plan.points[name] = (px, t.sample(px, pz) + 95, pz)
        gx, gz = site["gate"]
        gate = plan.waypoint(name.replace("DOOR_OUT", "GATE"), (gx, t.sample(gx, gz) + 95, gz))
        plan.link(name, gate)
        gates.append((gate, gx, gz))
    ends = {"PORT": "WB_PORT_SHORE", "CRYPT": "WB_CRYPT_OUT", "CAVE": "WB_CAVE_OUT", "RUIN": "WB_RUIN_OUT", "CASTLE": "WB_CASTLE_ROAD", "MINE": "WB_MINE_OUT"}
    along = [(centre, *town)]
    for name, road in roads:
        previous, travelled, index, trail = centre, 0.0, 0, [tuple(road[0])]

        def mark(p):
            nonlocal previous, travelled, index, trail
            travelled, index, trail = 0.0, index + 1, [tuple(p)]
            w = plan.waypoint(f"WB_ROAD_{name}_{index:02d}", (p[0], t.sample(*p) + 95, p[1]))  # noqa: B023
            plan.link(previous, w)
            previous = w
            along.append((w, *p))
        for a, b in zip(road, road[1:]):
            crossing = _bridge_at(bridges, a, b)
            if crossing:  # po moście prowadzą jego własne punkty, na wysokości pomostu
                number, back = crossing
                for end in ("B0", "B", "A", "A0") if back else ("A0", "A", "B", "B0"):
                    w = f"WB_BRIDGE{number}_{end}"
                    if w in plan.points:
                        plan.link(previous, w)
                        previous = w
                travelled, trail = 0.0, [tuple(b)]
                continue
            if len(trail) > 1 and _strays([*trail, tuple(b)]) > CUT:
                mark(a)
            travelled += math.dist(a, b)
            trail.append(tuple(b))
            if travelled >= 700:
                mark(b)
        if ends[name] in plan.points:
            x, _, z = plan.points[ends[name]]
            if len(trail) > 1 and _strays([*trail, (x, z)]) > CUT:
                mark(road[-1])
            plan.link(previous, ends[name])
    for gate, gx, gz in gates:
        plan.link(gate, min(along, key=lambda q: math.hypot(q[1] - gx, q[2] - gz))[0])
    for name, p in plan.points.items():  # waypoint drogi wewnątrz budowli jest nieosiągalny (E2, ziarno 13)
        if name.startswith("WB_ROAD") and any(math.hypot(p[0] - x, p[2] - z) < r for x, z, r in plan.solid):
            plan.report["problems"].append(f"waypoint w budowli: {name}")


# (rodzaj, odstęp, gęstość w lesie, gęstość na łące, modele, największe nachylenie, zagłębienie, odstęp od drogi, zasięg widoczności)
PLANTS = [("tree", 640.0, 0.62, 0.05, [("NW_NATURE_TANNE_75P.3DS", 4), ("OW_NATURE_SMALLTREE_01.3DS", 3), ("NW_NATURE_TANNE_100P.3DS", 2), ("NW_NATURE_BIGTREE_356P.3DS", 1)], 34, 30, 420, 1.3),
          ("bush", 640.0, 0.42, 0.12, [("NW_NATURE_BUSH_120P.3DS", 4), ("NW_NATURE_BUSH_25P.3DS", 2), ("NW_NATURE_FARN_102P.3DS", 3)], 36, 60, 330, 0.55),
          ("plant", 640.0, 0.45, 0.30, [("NW_NATURE_GRASSGROUP_01.3DS", 5), ("NW_NATURE_FARN_SMALL_102P.3DS", 3)], 30, 25, 260, 0.35),
          ("stone", 1900.0, 0.30, 0.22, [("NW_NATURE_STONE_BIGFLAT_02.3DS", 1), ("MIN_LOB_COUPLESTONES.3DS", 2)], 38, 40, 700, 0.8)]


def visuals():
    """Wszystkie modele, których używa generator: sprawdzane przed planowaniem."""
    names = {secrets.WALL, secrets.PLATE} | workshops.visuals() | tower.visuals() | castle.visuals() | mine.visuals() | {v for pair in interactive.CHESTS.values() for v in pair} | {v for pair in DOORS.values() for v in pair} | {v for items in furnish.MORE.values() for _, v, _, _ in items} | dressing.visuals() | {v for items in furnish.SETS.values() for _, v, _, _ in items} | {v for kind in PLANTS for v, _ in kind[4]} | {v for v, _, _ in YARD}
    return sorted(names | {"NW_HARBOUR_BARRELGROUP_01.3DS", "NW_HARBOUR_BARREL_01.3DS", "NW_CITY_WINDOW_WOOD_OUT_01.3DS", "NW_NATURE_SIDEPLANT_01.3DS", "NW_NATURE_FENCE_01.3DS", "NW_HARBOUR_SMALL_BOAT_01.3DS", "NW_HARBOUR_SMALL_BOAT_02.3DS"})


def _clear_ground(plan, t):
    """Odsuwa punkty stojące na terenie od krawędzi siatki i sprawdza wynik."""
    outside = [n for n in plan.points if n == "WB_TOWN" or n.startswith(("WB_ROAD", "WB_CAMP")) or n.endswith(("_GATE", "_DOOR_OUT")) and n.startswith("WB_H") or n in ("WB_CRYPT_OUT", "WB_CAVE_OUT", "WB_MINE_OUT", "WB_RUIN_OUT")]
    for name in outside:
        x, y, z = plan.points[name]
        nx, nz = plan.edges_xz.clear_spot(x, z)
        plan.points[name] = (nx, y + t.sample(nx, nz) - t.sample(x, z), nz)
        if plan.edges_xz.distance(nx, nz) < 6:
            plan.report["problems"].append(f"punkt na krawędzi terenu: {name}")


def _plants(plan, t, models, seed, lane_distance, near_river, cover):
    """Próbkowanie Poissona: gęstość zależy od strefy, nachylenia i szumu; pnie są zagłębione tak jak w oryginalnych światach."""
    kinds = PLANTS
    placed, summary = [], {}
    for index, (kind, spacing, wood, meadow, visuals, steepest, sink, clear, reach) in enumerate(kinds):
        size = spacing / math.sqrt(2)
        half, grid, total = t.half, {}, 0
        cells = int(2 * half / size)
        weight = sum(w for _, w in visuals)
        for a in range(cells):
            for b in range(cells):
                s = seed + 900 + index * 50
                x, z = -half + (a + unit(s, a, b)) * size, -half + (b + unit(s + 1, a, b)) * size
                h = t.sample(x, z)
                if h < 130:
                    continue
                i, k = t.node(x, z)
                if t.slope(i, k) > steepest or t.flags.get((i, k)) or near_river(x, z) < 560:
                    continue
                edge = cover.forest.signed(x, z)  # ujemne w lesie; na skraju gęstość maleje stopniowo
                share = terrain.smoothstep(260, -420, edge)
                density = meadow * (1 + 0.8 * perlin(s + 9, x / 1500, z / 1500)) + (wood - meadow) * share
                if unit(s + 2, a, b) > density or any(math.hypot(x - q[0], z - q[1]) < q[2] for q in plan.blocked):
                    continue
                rock, sand = cover.at(x, z)[:2]
                if sand < 500 or (kind in ("tree", "plant") and rock < 60):
                    continue
                if lane_distance(x, z) < clear:
                    continue
                if any(math.hypot(x - q[0], z - q[1]) < spacing for u in (-2, -1, 0, 1, 2) for v in (-2, -1, 0, 1, 2) for q in grid.get((a + u, b + v), ())):
                    continue
                if kind != "tree" and any(math.hypot(x - q[0], z - q[1]) < 170 for q in placed[-400:]):
                    continue
                grid.setdefault((a, b), []).append((x, z))
                pick = unit(s + 3, a, b) * weight
                for visual, w in visuals:
                    pick -= w
                    if pick <= 0:
                        break
                model = models.get(visual)
                foot = 60 if kind == "tree" else max(60.0, min(0.6 * max(model["max"][0], model["max"][2]), 260.0))
                low = min(t.sample(x + u, z + v) for u in (-foot, 0, foot) for v in (-foot, 0, foot))
                plan.add("zCVob", (x, low - model["min"][1] - sink, z), visual, unit(s + 4, a, b) * 360, properties={"cd_static": kind in ("tree", "stone"), "cd_dynamic": kind in ("tree", "stone"), "far_clip_scale": reach})
                if kind == "tree":
                    placed.append((x, z))
                total += 1
        summary[kind] = total
    plan.report["plants"] = summary


RIVER_COLOUR = (62, 112, 158)


def map_image(plan, size):
    """Mapa z góry (bajty RGB): cieniowana rzeźba, woda, WayNet i budowle. Góra obrazu to +Z."""
    t = plan.terrain
    out, step = bytearray(size * size * 3), 2 * t.half / size
    for row in range(size):
        z = t.half - (row + 0.5) * step
        for column in range(size):
            x = -t.half + (column + 0.5) * step
            h = t.sample(x, z)
            if h < 0:
                depth = min(1.0, -h / 600)
                colour = (70 - 40 * depth, 120 - 50 * depth, 160 - 40 * depth)
            else:
                light = max(0.45, min(1.35, 1.0 + (t.sample(x - 250, z + 250) - t.sample(x + 250, z - 250)) / -900))
                base = (194, 178, 128) if h < 150 else (96, 128, 66) if h < 1600 else (134, 126, 112)
                colour = tuple(min(255.0, c * light) for c in base)
            i = 3 * (row * size + column)
            out[i:i + 3] = bytes(int(c) for c in colour)

    def dot(x, z, colour):
        column, row = int((x + t.half) / step), int((t.half - z) / step)
        if 0 <= column < size and 0 <= row < size:
            i = 3 * (row * size + column)
            out[i:i + 3] = bytes(colour)
    wide = max(1, round(200 / step))  # rzeka płynie powyżej morza, więc sama wysokość gruntu jej nie pokaże
    for a, b in zip(plan.river, plan.river[1:]):
        n = max(1, int(math.dist(a, b) / step))
        for k in range(n + 1):
            x, z = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
            for u in range(-wide, wide + 1):
                for v in range(-wide, wide + 1):
                    if u * u + v * v <= wide * wide:
                        dot(x + u * step, z + v * step, RIVER_COLOUR)
    for a, b in plan.edges:
        p, q = plan.points[a], plan.points[b]
        n = max(1, int(math.dist(p, q) / step * 1.5))
        for k in range(n + 1):
            dot(p[0] + (q[0] - p[0]) * k / n, p[2] + (q[2] - p[2]) * k / n, (240, 215, 60))
    for x, z, r in plan.solid:
        for k in range(120):
            dot(x + r * math.cos(k * math.pi / 60), z + r * math.sin(k * math.pi / 60), (205, 40, 40))
    return out
