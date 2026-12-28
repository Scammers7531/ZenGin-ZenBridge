"""Składanie całej wyspy z jednego ziarna: teren, rzeka, osada, port, krypta, jaskinia, drogi, rośliny, wyposażenie, światła i WayNet.

Wynik (Plan) nie dotyka świata: to siatka źródłowa oraz lista operacji changeset. Program stosuje go istniejącymi poleceniami ZenBridge.
"""
import math
from collections import Counter

from . import building, furnish, nav, terrain
from .cave import Cave, open_mouth
from .cells import LINK, OUTSIDE, Cells
from .mesh import Edges, Mesh, footprint_planes, paint_strip, subtract_prism
from .noise import fbm, unit

PALETTE = {"grass": "NW_NATURE_WALDBODEN_03", "forest": "NW_NATURE_DARKWOOD_BODEN_01", "beach": "NW_NATURE_GREATSEA_SAND_01", "seabed": "NW_NATURE_GREATSEA_SAND_03",
           "rock": "NW_NATURE_STEIN_03", "scree": "NW_NATURE_STEIN_02", "road": "NW_NATURE_PATH_06", "plaza": "NW_NATURE_KIES_01"}
UV = {"NW_NATURE_WALDBODEN_03": 502, "NW_NATURE_DARKWOOD_BODEN_01": 504, "NW_NATURE_GREATSEA_SAND_01": 1048, "NW_NATURE_GREATSEA_SAND_03": 3008,
      "NW_NATURE_STEIN_03": 1960, "NW_NATURE_STEIN_02": 1550, "NW_NATURE_PATH_06": 444, "NW_NATURE_KIES_01": 645}  # mediany z NEWWORLD (E1)
STYLES = [
    dict(floor="NW_CITY_BODENDIELEN_01", inner="NW_CITY_INSIDEWALL_12", ceiling="NW_CITY_ROOF_INSIDE_01", wall="NW_MISC_BAUERNHAUS_01", top="NW_CITY_BODENDIELEN_02", roof="NW_CITY_ROOF_04",
         gable="NW_CITY_HAFEN_HOLZWAND_01", beam="NW_CITY_WOODBEAM_02", stairs="NW_CITY_BODENDIELEN_02", step="NW_MISC_STRONG_STONEWALL_01", cellar_floor="NW_CITY_DUNGEONFLOOR_02", cellar_wall="NW_CITY_DUNGEONWALL_05"),
    dict(floor="NW_CITY_BODENDIELEN_02", inner="NW_CITY_HAFEN_HOLZWAND_02", ceiling="NW_CITY_ROOF_INSIDE_01", wall="NW_CITY_HAFEN_HOLZWAND_01", top="NW_CITY_BODENDIELEN_02", roof="NW_MISC_ROOF_01",
         gable="NW_CITY_HAFEN_HOLZWAND_01", beam="NW_CITY_WOODBEAM_02", stairs="NW_CITY_BODENDIELEN_02", step="NW_CITY_BODENDIELEN_02", cellar_floor="NW_CITY_DUNGEONFLOOR_02", cellar_wall="NW_CITY_DUNGEONWALL_05"),
]
STONE, STONE_FLOOR = "NW_CITY_DUNGEONWALL_05", "NW_CITY_DUNGEONFLOOR_02"
WATER = "NW_MISC_SWAMPWATER_SEA_01"
WATER_TEXTURE = "NW_WATER_LAKE01_A0.TGA"
PROPERTIES = {
    **{m: {"group": "EARTH", "smooth_angle": 90} for k, m in PALETTE.items() if k not in ("rock", "scree")},
    **{PALETTE[k]: {"group": "STONE", "smooth_angle": 90} for k in ("rock", "scree")},
    "ZB_SEA": {"group": "WATER", "alpha_func": 2, "environment_mapping": True, "environment_mapping_strength": 0.4, "texture_anim_fps": 8,
               "wave_mode": 1, "wave_speed": 1, "wave_max_amplitude": 20, "wave_grid_size": 500},
    "ZB_RIVER": {"group": "WATER", "alpha_func": 2, "environment_mapping": True, "environment_mapping_strength": 0.4, "texture_anim_fps": 8},
    **{m: {"group": "WOOD"} for m in ("NW_CITY_BODENDIELEN_01", "NW_CITY_BODENDIELEN_02", "NW_CITY_HAFEN_HOLZWAND_01", "NW_CITY_HAFEN_HOLZWAND_02", "NW_CITY_WOODBEAM_02", "NW_CITY_ROOF_INSIDE_01")},
    **{m: {"group": "STONE"} for m in (STONE, STONE_FLOOR, "NW_MISC_STRONG_STONEWALL_01", "NW_CITY_INSIDEWALL_12", "NW_MISC_BAUERNHAUS_01", "NW_MISC_CAVEWALL_02")},
}
TEXTURES = {"ZB_SEA": WATER_TEXTURE, "ZB_RIVER": WATER_TEXTURE}


SEA_FLOOR = -600.0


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
CAVE_PROBES = [(a[0] + (b[0] - a[0]) * u + side * (ra + (rb - ra) * u), a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u + ahead * (ra + (rb - ra) * u), (ra + (rb - ra) * u) * (1.0 if not side and not ahead else 0.4) + 40)
               for a, b, ra, rb in CAVE_TUNNELS for u in (0.25, 0.6, 1.0) for side, ahead in ((0, 0), (1, 0), (-1, 0), (0, 1))]


class Plan:
    def __init__(self, seed, models=None):
        self.models = models  # wymiary modeli: changeset, inaczej niż add_object, nie liczy brył otaczających (E11)
        self.seed, self.mesh, self.ops, self.report = seed, Mesh(), [], {"seed": seed, "problems": []}
        self.points, self.edges, self.names = {}, [], Counter()
        self.solid = []  # koła XZ zajęte przez budowle
        self.blocked = []  # koła XZ, w których nie rosną rośliny

    def add(self, cls, position, visual=None, yaw=0.0, name="", rotation=None, properties=None):
        s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
        self.names[cls, name] += 1
        op = {"op": "add", "key": f"{cls}|{name or '@' + str(visual)}|{len(self.ops)}", "type": cls, "name": name, "position": [round(v, 3) for v in position],
              "rotation": rotation or [c, 0.0, s, 0.0, 1.0, 0.0, -s, 0.0, c], "properties": properties or {}}
        fields = {k: op["properties"].pop(k) for k in ("cd_static", "cd_dynamic") if k in op["properties"]}
        reach = op["properties"].get("range") if cls == "zCVobLight" else None
        if visual:
            op["visual"] = visual
            fields.update(show_visual=True, vob_static=True)
            if self.models:
                box = self.models.get(visual)
                corners = [furnish.turn(x, z, yaw) for x in (box["min"][0], box["max"][0]) for z in (box["min"][2], box["max"][2])]
                fields["bbox"] = {"min": [round(position[0] + min(q[0] for q in corners), 3), round(position[1] + box["min"][1], 3), round(position[2] + min(q[1] for q in corners), 3)],
                                  "max": [round(position[0] + max(q[0] for q in corners), 3), round(position[1] + box["max"][1], 3), round(position[2] + max(q[1] for q in corners), 3)]}
        elif reach:
            fields["bbox"] = {"min": [round(v - reach, 3) for v in position], "max": [round(v + reach, 3) for v in position]}
        if fields:
            op["fields"] = fields
        self.ops.append(op)

    def light(self, position, colour, reach):
        self.add("zCVobLight", position, properties={"color": [*colour, 255], "range": float(reach), "is_static": True, "light_type": 0, "quality": 2, "can_move": True})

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


def generate(seed, models, n=97, cell=500.0, radius=15500.0, peak=5200.0, houses=7, features=("port", "crypt", "cave"), progress=lambda text: None):
    house_count = houses
    plan = Plan(seed, models)
    progress("teren")
    t = terrain.island(n, cell, seed, radius, peak)
    terrain.droplets(t, n * n, seed + 5)
    terrain.thermal(t, 8, 52)
    summit = max(range(n * n), key=lambda p: t.h[p])
    px, pz = t.world(summit % n, summit // n)
    river, level = terrain.river(t, (px * 0.75, pz * 0.6), seed)
    near_river = lambda x, z: terrain._nearest_on(river, x, z)[0]  # noqa: E731

    # osada: płasko, nad morzem, z dala od rzeki, bliżej południa
    def town_score(x, z, h, spread):
        if not 150 < h < 1100 or near_river(x, z) < 3600:
            return None
        sea = min((r for r in range(1500, 9001, 500) for a in range(0, 360, 30) if t.sample(x + r * math.cos(math.radians(a)), z + r * math.sin(math.radians(a))) < 0), default=9999)
        return None if sea < 3000 else -spread - 0.12 * abs(sea - 3500) - 0.02 * (z + radius)
    town = choose_site(t, radius, town_score)
    if town is None:
        plan.report["problems"].append("nie ma miejsca na osadę: zwiększ radius albo zmień ziarno")
        plan.terrain = t
        return plan
    progress("układ i drogi")
    plaza_y = terrain.flatten(t, *town, 1500, 1600)
    river_nodes = {(i, k) for k in range(n) for i in range(n) if near_river(*t.world(i, k)) < 520}
    saved = {q: t.h[q[1] * n + q[0]] for q in river_nodes}
    for q in river_nodes:  # rzeka jest przeszkodą dla dróg; most to osobny generator (roadmapa)
        t.h[q[1] * n + q[0]] = -50.0

    # port: najbliższy łagodny brzeg
    def shore_score(x, z, h, spread):
        return None if not 40 < h < 170 or near_river(x, z) < 2200 else -math.hypot(x - town[0], z - town[1]) - spread
    shore = choose_site(t, radius * 1.25, shore_score) if "port" in features else None
    # krypta: wzgórze w głębi, z zapasem gruntu nad podziemiami
    crypt = "crypt" in features and choose_site(t, radius * 0.8, lambda x, z, h, s: None if h < 500 or s > 900 or near_river(x, z) < 1700 or not 5000 < math.hypot(x - town[0], z - town[1]) < 12000 else -s - 0.05 * math.hypot(x - town[0], z - town[1]))
    roads = []
    avoid, crypt_yaw = (), None
    if crypt:  # droga prowadzi przed drzwi kaplicy i omija budynek, zejście i jaskinię od tyłu
        crypt_yaw = _crypt_yaw(t, crypt, t.sample(*crypt), CRYPT_BOXES)[1]
        behind = furnish.turn(0, 700, crypt_yaw)
        avoid = ((*crypt, 760.0), (crypt[0] + behind[0], crypt[1] + behind[1], 620.0))
        front = furnish.turn(0, -1150, crypt_yaw)
    for name, goal in (("PORT", shore), ("CRYPT", crypt and (crypt[0] + front[0], crypt[1] + front[1]))):
        road = goal and terrain.path(t, town, goal, avoid=avoid)
        if road:
            roads.append((name, road))
        elif name.lower() in features:
            plan.report["problems"].append(f"brak drogi: {name}")
    # jaskinia: stok, do którego da się dojść, a teren za wejściem szybko rośnie
    best = None
    for k in range(6, n - 6, 2) if "cave" in features else ():
        for i in range(6, n - 6, 2):
            x, z = t.world(i, k)
            h = t.sample(x, z)
            if h < 200 or near_river(x, z) < 2000 or math.hypot(x - town[0], z - town[1]) < 4500 or (crypt and math.hypot(x - crypt[0], z - crypt[1]) < 4000):
                continue
            for yaw in range(0, 360, 30):
                dx, dz = furnish.turn(0, 1, yaw)
                front = abs(t.sample(x - dx * 700, z - dz * 700) - h)
                if front > 220:
                    continue
                cover = math.inf  # grunt nad stropem w osi i na obu bokach każdego tunelu
                for px, py, pz, r in CAVE_PROBES:
                    ox, oz = furnish.turn(px, pz - 550, yaw)  # portal stoi 550 przed punktem stoku
                    cover = min(cover, t.sample(x + ox, z + oz) - h - py - r)
                    if cover < -700:
                        break
                if cover >= -700:  # brakujący grunt dosypuje raise_over
                    score = 0.8 * min(cover, 120) - front - 0.04 * math.hypot(x - town[0], z - town[1])
                    if best is None or score > best[0]:
                        best = (score, x, z, yaw)
    cave_site = best and best[1:]
    if cave_site:
        dx, dz = furnish.turn(0, 1, cave_site[2])
        road = terrain.path(t, town, (cave_site[0] - dx * 900, cave_site[1] - dz * 900), avoid=avoid)
        if road:
            roads.append(("CAVE", road))
        else:
            plan.report["problems"].append("brak drogi: CAVE")
    elif "cave" in features:
        plan.report["problems"].append("nie znaleziono stoku na jaskinię")
    for q, h in saved.items():
        t.h[q[1] * n + q[0]] = h
    for _, road in roads:
        terrain.carve_road(t, road, 420, 900, "road")
    for k in range(n):
        for i in range(n):
            x, z = t.world(i, k)
            if math.hypot(x - town[0], z - town[1]) < 1000:
                t.flags[i, k] = "plaza"
    plan.report.update(town=town, port=shore, crypt=crypt, cave=cave_site, roads={n_: round(sum(math.dist(a, b) for a, b in zip(r, r[1:]))) for n_, r in roads}, plaza_y=round(plaza_y))

    # place pod budynki muszą powstać przed trójkątami terenu
    houses, start = [], unit(seed, 77) * 360
    count = house_count
    progress("budynki i siatka terenu")
    for h in range(count):
        a = math.radians(start + h * 360 / count)
        x, z = town[0] + 2150 * math.cos(a), town[1] + 2150 * math.sin(a)
        if min((terrain._nearest_on(r, x, z)[0] for _, r in roads), default=9999) < 720:
            a += math.radians(180 / count)
            x, z = town[0] + 2300 * math.cos(a), town[1] + 2300 * math.sin(a)
        if min((terrain._nearest_on(r, x, z)[0] for _, r in roads), default=9999) < 650 or any(math.hypot(x - q[0], z - q[1]) < 1250 for q in houses):
            continue
        y = terrain.flatten(t, x, z, 650, 500, plaza_y + (t.sample(x, z) - plaza_y) * 0.4)
        houses.append((x, z, y, math.degrees(math.atan2(-(town[0] - x), -(town[1] - z)))))
    if crypt:
        crypt_y = terrain.flatten(t, *crypt, 900, 900)
    if cave_site:
        cx, cz, cave_yaw = cave_site
        dx, dz = furnish.turn(0, 1, cave_yaw)
        fx, fz = cx - dx * 550, cz - dz * 550
        cave_y = terrain.flatten(t, fx, fz, 420, 350)
        # próbki są w układzie portalu (front w z=0); portal zostaje odsłonięty, więc podnosimy dopiero za nim
        lift = terrain.raise_over(t, [(fx + furnish.turn(px, pz, cave_yaw)[0], fz + furnish.turn(px, pz, cave_yaw)[1], 420, cave_y + py + r + 160) for px, py, pz, r in CAVE_PROBES if pz > CAVE_DEPTH - 100], 900,
                                  lambda x, z: terrain.smoothstep(CAVE_DEPTH - 330, CAVE_DEPTH - 60, (x - fx) * dx + (z - fz) * dz))
        plan.report["cave_lift"] = round(lift)

    t.h = [max(h, SEA_FLOOR) for h in t.h]
    ground = Mesh()
    kinds = Counter()
    for tri in terrain.triangles(t, seed, floor=SEA_FLOOR):
        material = terrain.classify(t, tri, seed, PALETTE)
        kinds[material] += 1
        a, b, c, _ = tri
        steep = material in (PALETTE["rock"], PALETTE["scree"])
        if steep:
            ground.poly(material, [a, b, c], (0.0, 1.0, 0.0), UV[material])
        else:
            ground.poly(material, [a, b, c], (0.0, 1.0, 0.0), uv=[(p[0] / UV[material], p[2] / UV[material]) for p in (a, b, c)])
    for name, road in roads:
        plan.report.setdefault("road_faces", {})[name] = paint_strip(ground, _thin(road, 380), 330.0, PALETTE["road"], UV[PALETTE["road"]])
    for x0, z0, x1, z1 in terrain.flat_cells(t, SEA_FLOOR):
        ground.poly(PALETTE["seabed"], [(x0, SEA_FLOOR, z0), (x1, SEA_FLOOR, z0), (x1, SEA_FLOOR, z1), (x0, SEA_FLOOR, z1)], (0.0, 1.0, 0.0), 3008.0)
    plan.report["terrain"] = {"triangles": len(ground.faces), "materials": dict(kinds), "highest": round(max(t.h)), "land_m2": round(sum(1 for h in t.h if h > 0) * cell * cell / 1e4)}

    rooms_done = []
    for index, (x, z, y, yaw) in enumerate(houses):
        w, d = 860.0 + 40 * int(unit(seed, index, 3) * 5), 880.0 + 40 * int(unit(seed, index, 4) * 3)
        storeys = 2 if unit(seed, index, 5) < 0.45 else 1
        mesh, info = building.house(f"H{index}", w, d, storeys, 270.0, cellar=index % 3 == 0, style=STYLES[index % len(STYLES)], rise=300.0 + 60 * int(unit(seed, index, 6) * 3))
        subtract_prism(ground, footprint_planes(x, z, w / 2 - 5, d / 2 - 5, yaw))
        plan.mesh.extend(mesh, (x, y, z), yaw)
        plan.blocked.append((x, z, 0.75 * max(w, d)))
        plan.solid.append((x, z, 0.5 * min(w, d)))
        _outfit(plan, models, info, (x, y, z), yaw, seed + index * 31, f"H{index}", town, plaza_y)
        rooms_done.append(len(info["rooms"]))
    plan.report["houses"] = {"count": len(houses), "rooms": sum(rooms_done)}

    if shore and roads and roads[0][0] == "PORT":
        _pier(plan, t, shore, roads[0][1])
    if crypt:
        _crypt(plan, t, ground, models, crypt, crypt_y, seed, crypt_yaw)
    if cave_site:
        _cave(plan, t, ground, models, (fx, cave_y, fz), cave_yaw, seed)
    plan.edges_xz = Edges(ground.faces)
    plan.mesh.faces += ground.faces
    _water(plan, river, level)
    _roads_net(plan, t, roads, town, plaza_y, len(houses))
    progress("rośliny")
    _plants(plan, t, models, seed, roads, near_river, town)
    _clear_ground(plan, t)
    hub = plan.points["WB_TOWN"]
    plan.add("zCVobStartpoint", hub, name="START_WB")
    plan.add("zCZoneVobFarPlaneDefault", hub, properties={"vob_far_plane_z": 22000.0, "inner_range_percentage": 0.7})
    plan.add("zCZoneZFogDefault", hub, properties={"range_center": 26000.0, "inner_range_percentage": 0.4, "color": [120, 130, 140, 255], "fade_out_sky": False, "override_color": False})
    plan.terrain = t
    return plan


def _outfit(plan, models, info, origin, yaw, seed, tag, town, plaza_y):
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
    for room in info["rooms"]:
        name, lo, hi = room["name"], room["min"], room["max"]
        free = [(x - 60, z - 60, x + 60, z + 60) for _, x, z in ports[name]]
        blocks = [s["opening"] for s in stairs if name in (s["from"], s["to"])]
        kind = "cellar" if room["level"] < 0 else "living" if name.endswith("0A") else "bedroom"
        items, skipped, space = furnish.furnish(room, kind, free + blocks, models, seed + room["level"] * 7 + ord(name[-1]), blocks, [(x, z) for _, x, z in ports[name]])
        for v in skipped:
            plan.report.setdefault("furniture_skipped", Counter())[v] += 1
        for item in items:
            solid = item["type"] != "zCVob" or any(w in item["visual"] for w in ("CUPBOARD", "TABLE", "BARREL"))
            plan.add(item["type"], to_world(origin, yaw, item["position"]), item["visual"], (item["yaw"] + yaw) % 360, properties={**item["properties"], "cd_static": solid, "cd_dynamic": True})
            for sx, sz in item["stand"]:
                plan.report.setdefault("interaction_points", []).append([round(v, 1) for v in to_world(origin, yaw, (sx, lo[1], sz))])
        centre = ((lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2)
        plan.light(to_world(origin, yaw, (centre[0], hi[1] - 60, centre[1])), (225, 170, 110) if room["level"] >= 0 else (170, 120, 80), 950)
        cells = space.grid(radius=nav.RADIUS + 8) or space.grid()
        spot = space.point(min(cells, key=lambda c: math.dist(space.point(c), centre))) if cells else centre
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
    plan.blocked.append((shore[0], shore[1], 700))
    plan.report["pier"] = {"length": round(length + 380), "yaw": yaw, "deck": round(deck)}


CRYPT_D, CRYPT_HALL = -460.0, 1540.0
CRYPT_BOXES = {"HALL": ((-650, CRYPT_D, CRYPT_HALL), (650, CRYPT_D + 340, CRYPT_HALL + 1160)),
               "SIDEA": ((-1180, CRYPT_D, CRYPT_HALL + 260), (-690, CRYPT_D + 280, CRYPT_HALL + 760)),
               "SIDEB": ((690, CRYPT_D, CRYPT_HALL + 260), (1180, CRYPT_D + 280, CRYPT_HALL + 760))}


def _crypt_yaw(t, site, y, boxes):
    """(najmniejszy grunt nad podziemiami, obrót), przy którym jest go najwięcej."""
    best = None
    for yaw in range(0, 360, 15):
        cover = min(t.sample(*_xz((site[0], y, site[1]), yaw, (x, 0, z))) - (y + b[1][1]) for b in boxes.values()
                    for x in (b[0][0], (b[0][0] + b[1][0]) / 2, b[1][0]) for z in (b[0][2], (b[0][2] + b[1][2]) / 2, b[1][2]))
        if best is None or cover > best[0]:
            best = (cover, yaw)
    return best


def _crypt(plan, t, ground, models, site, y, seed, yaw):
    """Kamienna kaplica, prosty bieg w dół pod opadającym stropem, sala z filarami i dwie boczne komory."""
    H, D, floor = 320.0, CRYPT_D, 15.0  # wysokość kaplicy, poziom posadzki podziemi i kaplicy względem terenu
    top, run = 500.0, (floor - D) * building.STAIR_RUN
    low = top + run
    hall, boxes = CRYPT_HALL, CRYPT_BOXES
    cover = min(t.sample(*_xz((site[0], y, site[1]), yaw, (x, 0, z))) - (y + b[1][1]) for b in boxes.values()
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
    c.opening(2, hall - 40, 40, (-65, D), (65, D + 240), "CORR", "HALL")
    c.opening(0, -690, 40, (D, hall + 420), (D + 230, hall + 580), "SIDEA", "HALL")
    c.opening(0, 650, 40, (D, hall + 420), (D + 230, hall + 580), "HALL", "SIDEB")
    for x in (-330, 270):
        for z in (hall + 260, hall + 840):
            c.solid((x, D, z), (x + 60, D + 340, z + 60), STONE)
    mesh, info = c.build({"*": {"floor": STONE_FLOOR, "wall": STONE, "ceiling": STONE}, "": {"floor": STONE, "wall": "NW_MISC_STRONG_STONEWALL_01", "ceiling": STONE}})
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
    for name, reach in (("CHAPEL", 900), ("HALL", 1500), ("SIDEA", 700), ("SIDEB", 700)):
        lo, hi = ((-410, floor, -360), (410, floor + H, 360)) if name == "CHAPEL" else boxes[name]
        plan.light(to_world(origin, yaw, ((lo[0] + hi[0]) / 2, hi[1] - 80, (lo[2] + hi[2]) / 2)), (200, 150, 95), reach)
    for z0, z1, ceiling in segments[1::2]:
        plan.light(to_world(origin, yaw, (0, ceiling - 40, (z0 + z1) / 2)), (190, 130, 80), 550)
    for side in ("SIDEA", "SIDEB"):
        lo, hi = boxes[side]
        near = hi[0] - 60 if side == "SIDEA" else lo[0] + 60
        items, _, _ = furnish.furnish({"min": lo, "max": hi}, "crypt", [(near - 70, hall + 420, near + 70, hall + 580), (min(near, (lo[0] + hi[0]) / 2) - 50, hall + 450, max(near, (lo[0] + hi[0]) / 2) + 50, hall + 550)],
                                      models, seed + len(side) + ord(side[-1]), (), [(near, hall + 500), ((lo[0] + hi[0]) / 2, hall + 500)])
        for item in items:
            plan.add(item["type"], to_world(origin, yaw, item["position"]), item["visual"], (item["yaw"] + yaw) % 360, properties={**item["properties"], "cd_static": True, "cd_dynamic": True})


def _xz(origin, yaw, p):
    q = to_world(origin, yaw, p)
    return q[0], q[2]


def _cave(plan, t, ground, models, front, yaw, seed):
    """Kamienny portal w stoku i jaskinia z dwiema komorami; sektor zaczyna się w połowie portalu."""
    x0, y, z0 = front
    depth = CAVE_DEPTH
    top = max(t.sample(*_xz(front, yaw, (a, 0, b))) for a in (-260, 0, 260) for b in (0, 200, depth + 60)) - y
    height = max(330.0, top + 60)
    c = Cells(ground=-120.0)
    c.solid((-260, -120, 0), (260, height, depth), "NW_MISC_STRONG_STONEWALL_01")
    c.room((-85, 0, 0), (85, 235, depth / 2), OUTSIDE)
    c.room((-85, 0, depth / 2), (85, 235, depth), "CAVE")
    c.ops.append(((-85, 0, depth), (85, 235, depth + 40), LINK, None))
    mesh, _ = c.build({"*": {"floor": STONE_FLOOR, "wall": STONE, "ceiling": STONE}, "": {"floor": STONE_FLOOR, "wall": "NW_MISC_STRONG_STONEWALL_01", "ceiling": STONE}})
    axis, tunnels = CAVE_AXIS, CAVE_TUNNELS
    cave = Cave(tunnels, seed + 400)
    lo, hi = (-1500, axis - 800, depth - 420), (1000, axis + 520, depth + 2520)
    surface = cave.surface(lo, hi, 90.0, "NW_NATURE_KIES_01", "NW_MISC_CAVEWALL_02", 700.0)
    rim, loops, margin = open_mouth(surface, depth, (-85, 0, 85, 235), "NW_MISC_CAVEWALL_02", 700.0)
    cover = min(t.sample(*_xz(front, yaw, p)) - y - p[1] for _, points, _ in surface.faces for p in points if p[2] > depth + 60)
    plan.report["cave"] = {"site": [round(x0), round(y), round(z0)], "yaw": yaw, "faces": len(surface.faces), "rim_points": rim, "rim_loops": loops, "mouth_margin": round(margin, 1), "cover": round(cover)}
    if cover < 30 or loops != 1 or margin < 4:
        plan.report["problems"].append(f"jaskinia: pokrycie {cover:.0f}, pętle brzegu {loops}, zapas otworu {margin:.0f}")
    subtract_prism(ground, footprint_planes(*_xz(front, yaw, (0, 0, depth / 2)), 255, depth / 2 - 5, yaw))
    plan.mesh.extend(mesh, front, yaw)
    plan.mesh.extend(surface, front, yaw)
    plan.blocked.append((*_xz(front, yaw, (0, 0, -100)), 600))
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
        plan.light(to_world(front, yaw, p), (150, 130, 110), reach)


def _water(plan, river, level):
    size, reach = 6000.0, 48000.0
    k = int(2 * reach / size)
    for i in range(k):
        for j in range(k):
            x, z = -reach + i * size, -reach + j * size
            plan.mesh.poly("ZB_SEA", [(x, 0.0, z), (x + size, 0.0, z), (x + size, 0.0, z + size), (x, 0.0, z + size)], (0, 1, 0), 2000.0)
    # za krawędzią terenu dno widoczne pod wodą
    half = plan_half = 24000.0
    for x0, z0, x1, z1 in ((-reach, -reach, reach, -half), (-reach, half, reach, reach), (-reach, -half, -half, half), (half, -plan_half, reach, half)):
        plan.mesh.poly(PALETTE["seabed"], [(x0, SEA_FLOOR, z0), (x1, SEA_FLOOR, z0), (x1, SEA_FLOOR, z1), (x0, SEA_FLOOR, z1)], (0, 1, 0), 3008.0)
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
        rows.append(((river[j][0] - dz / size_ * wide, y, river[j][1] + dx / size_ * wide), (river[j][0] + dz / size_ * wide, y, river[j][1] - dx / size_ * wide), along / 900))
    for (a, b, v0), (c, d, v1) in zip(rows, rows[1:]):
        plan.mesh.poly("ZB_RIVER", [a, b, d], (0, 1, 0), uv=[(0, v0), (1, v0), (1, v1)])
        plan.mesh.poly("ZB_RIVER", [a, d, c], (0, 1, 0), uv=[(0, v0), (1, v1), (0, v1)])


def _roads_net(plan, t, roads, town, plaza_y, houses):
    centre = plan.waypoint("WB_TOWN", (town[0], plaza_y + 95, town[1]))
    ring = []
    for name in [p for p in plan.points if p.endswith("_DOOR_OUT")]:
        x, _, z = plan.points[name]
        gx, gz = town[0] + (x - town[0]) * 0.55, town[1] + (z - town[1]) * 0.55
        gate = plan.waypoint(name.replace("DOOR_OUT", "GATE"), (gx, t.sample(gx, gz) + 95, gz))
        plan.link(name, gate)
        ring.append(gate)
        plan.link(gate, centre)
        px, py, pz = plan.points[name]
        plan.points[name] = (px, t.sample(px, pz) + 95, pz)
    for a, b in zip(ring, ring[1:] + ring[:1]):
        if len(ring) > 2:
            plan.link(a, b)
    ends = {"PORT": "WB_PORT_SHORE", "CRYPT": "WB_CRYPT_OUT", "CAVE": "WB_CAVE_OUT"}
    for name, road in roads:
        previous, travelled, index = centre, 0.0, 0
        for a, b in zip(road, road[1:]):
            travelled += math.dist(a, b)
            if travelled >= 700:
                travelled, index = 0.0, index + 1
                w = plan.waypoint(f"WB_ROAD_{name}_{index:02d}", (b[0], t.sample(*b) + 95, b[1]))
                plan.link(previous, w)
                previous = w
        if ends[name] in plan.points:
            plan.link(previous, ends[name])
    for name, p in plan.points.items():  # waypoint drogi wewnątrz budowli jest nieosiągalny (E2, ziarno 13)
        if name.startswith("WB_ROAD") and any(math.hypot(p[0] - x, p[2] - z) < r for x, z, r in plan.solid):
            plan.report["problems"].append(f"waypoint w budowli: {name}")


PLANTS = [("tree", 620.0, 0.55, [("NW_NATURE_TANNE_75P.3DS", 4), ("OW_NATURE_SMALLTREE_01.3DS", 3), ("NW_NATURE_TANNE_100P.3DS", 2), ("NW_NATURE_BIGTREE_356P.3DS", 1)], 32, 30, 420),
          ("bush", 430.0, 0.35, [("NW_NATURE_BUSH_120P.3DS", 4), ("NW_NATURE_BUSH_25P.3DS", 2), ("NW_NATURE_FARN_102P.3DS", 3)], 34, 60, 330),
          ("plant", 420.0, 0.45, [("NW_NATURE_GRASSGROUP_01.3DS", 5), ("NW_NATURE_FARN_SMALL_102P.3DS", 3)], 30, 25, 260),
          ("stone", 1900.0, 0.30, [("NW_NATURE_STONE_BIGFLAT_02.3DS", 1), ("MIN_LOB_COUPLESTONES.3DS", 2)], 38, 40, 700)]


def visuals():
    """Wszystkie modele, których używa generator: sprawdzane przed planowaniem."""
    names = {v for items in furnish.SETS.values() for _, v, _, _ in items} | {v for kind in PLANTS for v, _ in kind[3]}
    return sorted(names | {"NW_HARBOUR_BARRELGROUP_01.3DS", "NW_HARBOUR_BARREL_01.3DS"})


def _clear_ground(plan, t):
    """Odsuwa punkty stojące na terenie od krawędzi siatki i sprawdza wynik."""
    outside = [n for n in plan.points if n == "WB_TOWN" or n.startswith("WB_ROAD") or n.endswith(("_GATE", "_DOOR_OUT")) and n.startswith("WB_H") or n in ("WB_CRYPT_OUT", "WB_CAVE_OUT")]
    for name in outside:
        x, y, z = plan.points[name]
        nx, nz = plan.edges_xz.clear_spot(x, z)
        plan.points[name] = (nx, y + t.sample(nx, nz) - t.sample(x, z), nz)
        if plan.edges_xz.distance(nx, nz) < 6:
            plan.report["problems"].append(f"punkt na krawędzi terenu: {name}")


def _plants(plan, t, models, seed, roads, near_river, town):
    """Próbkowanie Poissona: gęstość zależy od strefy, nachylenia i szumu; pnie są zagłębione tak jak w oryginalnych światach."""
    kinds = PLANTS
    placed, summary = [], {}
    for index, (kind, spacing, chance, visuals, steepest, sink, clear) in enumerate(kinds):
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
                forest = fbm(seed + 60, x / 5200, z / 5200, 3) > 0.12
                density = chance * (1.0 if forest else 0.22 if kind == "tree" else 0.5)
                if unit(s + 2, a, b) > density or any(math.hypot(x - q[0], z - q[1]) < q[2] for q in plan.blocked):
                    continue
                if min((terrain._nearest_on(r, x, z)[0] for _, r in roads), default=1e9) < clear:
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
                low = min(t.sample(x + u, z + v) for u in (-60, 60) for v in (-60, 60))
                plan.add("zCVob", (x, low - model["min"][1] - sink, z), visual, unit(s + 4, a, b) * 360, properties={"cd_static": kind in ("tree", "stone"), "cd_dynamic": kind in ("tree", "stone")})
                if kind == "tree":
                    placed.append((x, z))
                total += 1
        summary[kind] = total
    plan.report["plants"] = summary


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
    for a, b in plan.edges:
        p, q = plan.points[a], plan.points[b]
        n = max(1, int(math.dist(p, q) / step * 1.5))
        for k in range(n + 1):
            dot(p[0] + (q[0] - p[0]) * k / n, p[2] + (q[2] - p[2]) * k / n, (240, 215, 60))
    for x, z, r in plan.solid:
        for k in range(120):
            dot(x + r * math.cos(k * math.pi / 60), z + r * math.sin(k * math.pi / 60), (205, 40, 40))
    return out
