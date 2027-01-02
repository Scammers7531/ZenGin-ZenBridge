"""Polecenia WorldBuildera bez gry i bez zasobów: atrapa modeli, prawdziwy generator i atrapa backendu dla zastosowania planu.

  python tests/app/test_worldbuilder.py
"""
import copy
import json
import math
import random
import re
import struct
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "app"))
from zenbridge.errors import ZbError  # noqa: E402
from zenbridge.imaging import rgb_to_png  # noqa: E402
from zenbridge.worldbuilder import assets, borders, castle, furnish, loot, commands, island, mesh, mine, nav, playtest, rules, secrets, tower, transplant, workshops  # noqa: E402


class FakeModels:
    """Każdy model to prostopadłościan z punktem użycia z przodu."""

    def get(self, visual):
        return {"min": [-45.0, 0.0, -30.0], "max": [45.0, 80.0, 30.0], "stand": [(0.0, -78.0)] if visual.endswith((".ASC", ".MDS")) else []}


class ItemModels(FakeModels):
    """Małe przedmioty i stół, na którym się mieszczą."""

    def get(self, visual):
        if visual.endswith(".ITEM"):
            return {"min": [-6.0, 0.0, -6.0], "max": [6.0, 12.0, 6.0], "stand": []}
        return super().get(visual)


class Spec(unittest.TestCase):
    def test_defaults_and_refusals(self):
        spec = commands.check_spec({"type": "island", "seed": 3})
        self.assertEqual((spec["houses"], spec["features"]), (7, ["port", "crypt", "cave", "ruin", "smithy", "alchemy", "tower", "castle", "mine"]))
        for bad in (None, [], {}, {"type": "zamek"}, {"type": "island"}, {"type": "island", "seed": True}, {"type": "island", "seed": 1.5}, {"type": "island", "seed": 1, "radius": float("nan")},
                    {"type": "island", "seed": 1, "houses": 0}, {"type": "island", "seed": 1, "features": ["port", "port"]}, {"type": "island", "seed": 1, "x": 1}):
            with self.assertRaises(ZbError) as caught:
                commands.check_spec(bad)
            self.assertEqual(caught.exception.code, "invalid_spec", bad)

    def test_components(self):
        self.assertEqual(commands.components("abcd", [("a", "b"), ("b", "c")]), [3, 1])


class Borders(unittest.TestCase):
    def test_a_border_near_a_vertex_leaves_neither_slivers_nor_gaps(self):
        """Ziarno 84: granica lasu 0,1 mm od wierzchołka zostawiała trójkąty, które kompilator gubi (E35)."""
        rng, n = random.Random(3), 9
        for trial in range(20):
            values = {(i, k): (rng.uniform(-300, 300), rng.choice([rng.uniform(-0.9, 0.9), rng.uniform(-300, 300)])) for i in range(n) for k in range(n)}
            point = lambda q: (q[0] * 200.0, 10.0 * (q[0] % 3), q[1] * 200.0, *values[q])  # noqa: E731, B023
            faces, area = [], 0.0
            for i in range(n - 1):
                for k in range(n - 1):
                    a, b, c, d = (i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1)
                    for corners in ((a, b, c), (a, c, d)):
                        source = [point(q) for q in corners]
                        area += math.sqrt(sum(v * v for v in mesh.newell(source))) / 2
                        parts = [p for half in borders.split(source, 3, 0.0) if half for p in borders.split(half, 4, 0.0) if p]
                        faces += parts
            sizes = [math.sqrt(sum(v * v for v in mesh.newell(p))) / 2 for p in faces]
            self.assertAlmostEqual(sum(sizes) / area, 1.0, places=9)
            self.assertGreater(min(sizes), 0.05)
            edges = Counter()
            for p in faces:
                for a, b in zip(p, p[1:] + p[:1]):
                    edges[frozenset((a[:3], b[:3]))] += 1
            outer = sum(any(all(abs(q[axis] - side) < 1e-6 for q in e) for axis in (0, 2) for side in (0.0, (n - 1) * 200.0)) for e, c in edges.items() if c == 1)
            self.assertEqual(outer, sum(c == 1 for c in edges.values()))  # każda krawędź wewnątrz ma sąsiada z identycznymi końcami
            self.assertLessEqual(max(edges.values()), 2)


class Workshops(unittest.TestCase):
    """Kuźnia i pracownia (F16, E36) na wymiarach prawdziwych modeli."""
    SIZES = {"BSFIRE_OC.MDS": ((-99, 0, -132), (92, 383, 82), [(-25, -168)]), "BSANVIL_OC.MDS": ((-45, 0, -41), (83, 89, 41), [(0, -68), (38, 67)]), "BSCOOL_OC.MDS": ((-43, 0, -38), (46, 64, 43), [(8, -75)]),
             "BSSHARP_OC.MDS": ((-38, 0, -57), (47, 120, 46), [(0, -68)]), "NW_CITY_TABLE_PEASANT_01.3DS": ((-100, -45, -60), (100, 45, 60), [])}

    def test_every_object_fits_under_the_roof_and_can_be_reached(self):
        boxes, stands = {}, []
        for visual, x, z in workshops.PLACES:
            lo, hi, spots = self.SIZES[visual]
            boxes[visual] = (x + lo[0], z + lo[2], x + hi[0], z + hi[2])
            stands += [(x + a, z + b) for a, b in spots]
            self.assertLess(max(abs(boxes[visual][0]), abs(boxes[visual][2])), workshops.SIZE[0] / 2 - 32)
            self.assertLess(boxes[visual][3], workshops.SIZE[1] / 2 - 14)
            for edge in (boxes[visual][1], boxes[visual][3]):  # dach nad najwyższym punktem modelu
                roof = workshops.EAVE + workshops.RISE * (1 - abs(edge) / (workshops.SIZE[1] / 2))
                self.assertLess(workshops.FLOOR + hi[1] - lo[1], roof, visual)
        names = list(boxes)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                self.assertFalse(furnish.overlap(boxes[a], boxes[b]), (a, b))
        cells = {(x, z) for x in range(-360, 361, 20) for z in range(-420, 261, 20)
                 if not any(b[0] - 25 < x < b[2] + 25 and b[1] - 25 < z < b[3] + 25 for b in boxes.values())}  # 25: połowa szerokości postaci
        queue, seen = [min(cells, key=lambda q: math.dist(q, workshops.ENTRY))], set()
        while queue:
            q = queue.pop()
            if q in cells and q not in seen:
                seen.add(q)
                queue += [(q[0] + 20, q[1]), (q[0] - 20, q[1]), (q[0], q[1] + 20), (q[0], q[1] - 20)]
        for spot in stands:
            self.assertLess(min(math.dist(spot, q) for q in seen), 60, spot)

    def test_long_tools_lie_along_the_table_without_overlapping(self):
        """Chochla i stal były dłuższe niż pół stołu i znikały bez słowa (ziarno 85, E36); wymiary prawdziwych modeli."""
        real = {"ITMI_SCOOP": ((-11, -8, -3), (98, 8, 5)), "ITMISWORDRAW": ((-69, -2, -1), (16, 1, 1)), "ITMISWORDBLADE": ((-63, -1, -3), (43, 1, 5)), "ITFOMUTTONRAW": ((-5, -6, -29), (10, 7, 18))}

        class Real(ItemModels):
            def get(self, visual):
                lo, hi = real.get(visual.removesuffix(".ITEM")) or Workshops.SIZES.get(visual, (None, None))[:2]
                return {"min": list(lo), "max": list(hi), "stand": []} if lo else super().get(visual)
        info = {n: {"value": 5, "visual": n + ".ITEM"} for n in real}
        for turned in (0, 90, 37):
            for seed in range(30):
                plan = island.Plan(seed, Real())
                plan.place = "smithy"
                table = plan.add("zCVob", (0.0, 45.0, 0.0), workshops.TABLE, turned) or plan.ops[-1]
                for k, item in enumerate(("ITMISWORDRAW", "ITMISWORDBLADE", "ITMI_SCOOP")):
                    plan.add("oCMobInter", (300.0, 0.0, 100.0 * k), "BSFIRE_OC.MDS", properties={"item": item})
                loot.tops(plan, Real(), info, seed, 1.0)
                self.assertEqual(loot.missing_tools(plan), [], (turned, seed))
                boxes = []
                for op in [q for q in plan.ops if q["type"] == "oCItem"]:
                    lo, hi = real[op["name"]]
                    spin = math.degrees(math.atan2(op["rotation"][2], op["rotation"][0]))
                    corners = []
                    for a in (lo[0], hi[0]):
                        for b in (lo[2], hi[2]):
                            x, z = furnish.turn(a, b, spin)
                            corners.append(furnish.turn(op["position"][0] + x - table["position"][0], op["position"][2] + z - table["position"][2], -turned))
                    boxes.append((min(q[0] for q in corners), min(q[1] for q in corners), max(q[0] for q in corners), max(q[1] for q in corners)))
                self.assertTrue(all(b[0] > -100 and b[2] < 100 and b[1] > -60 and b[3] < 60 for b in boxes), (turned, seed, boxes))
                self.assertFalse(any(furnish.overlap(a, b) for i, a in enumerate(boxes) for b in boxes[i + 1:]), (turned, seed))
        self.assertEqual(loot.missing_tools(SimpleNamespace(ops=[{"type": "oCMobInter", "name": "", "visual": "X", "properties": {"item": "ItMi_Scoop"}}])), [("ITMI_SCOOP", "X")])

    def test_the_village_has_one_smithy_and_one_alchemist_with_their_materials(self):
        names = {*loot.instances(), *secrets.instances()}
        info = {n: {"value": 10, "visual": n + ".ITEM"} for n in names}
        plan = island.generate(5, ItemModels(), item_info=info, features=("smithy", "alchemy"))
        found = Counter(op["visual"] for op in plan.ops)
        self.assertEqual([found[v] for v in ("BSFIRE_OC.MDS", "BSANVIL_OC.MDS", "BSCOOL_OC.MDS", "BSSHARP_OC.MDS", "LAB_PSI.ASC")], [1] * 5)
        self.assertEqual((plan.report["problems"], rules.check(plan)), ([], []))
        self.assertIn("WB_SMITHY", playtest.goals(plan))
        at = {n: [op["position"] for op in plan.ops if op["name"] == n] for n in ("ITMISWORDRAW", "ITMISWORDBLADE", "ITMI_FLASK")}
        fire, lab = (next(op["position"] for op in plan.ops if op["visual"] == v) for v in ("BSFIRE_OC.MDS", "LAB_PSI.ASC"))
        self.assertLess(min(math.dist(p, fire) for p in at["ITMISWORDRAW"]), 700)
        self.assertTrue(at["ITMISWORDBLADE"])
        self.assertLess(min(math.dist(p, lab) for p in at["ITMI_FLASK"]), 1300)
        self.assertEqual(plan.report["houses"]["count"] + 1, sum(plan.report["houses"]["kinds"].values()))  # kuźnia nie zabiera miejsca domom


class Tower(unittest.TestCase):
    def test_the_deck_matches_the_ladder_and_nothing_blocks_the_climb(self):
        """LADDER_n stawia postać na wysokości 100 * n, 48,6 za drabiną; w grze wspina się 48,6 przed nią (E38)."""
        made, _ = tower.tower()
        self.assertEqual(tower.DECK, tower.FLOOR + 100 * tower.RUNGS)
        flat = [(f[0], f[1]) for f in made.faces]

        def crosses(lo, hi):
            return [q for _, points in flat for q in [[(min(p[a] for p in points), max(p[a] for p in points)) for a in range(3)]] if all(q[a][0] < hi[a] and q[a][1] > lo[a] for a in range(3))]
        self.assertEqual(crosses((-36, tower.FLOOR + 5, tower.LADDER_Z - 90), (36, tower.DECK + 180, tower.LADDER_Z)), [])  # wspinanie
        self.assertEqual(crosses((-36, tower.DECK + 5, tower.LADDER_Z), (36, tower.DECK + 190, tower.LADDER_Z + 200)), [])  # zejście na podest
        self.assertTrue(crosses((-5, tower.DECK - 1, tower.LADDER_Z + 40), (5, tower.DECK + 1, tower.LADDER_Z + 60)))  # podłoga tam, gdzie silnik stawia postać

    def test_the_village_gets_a_tower_with_a_ladder_a_guard_and_a_chest(self):
        info = {n: {"value": 10, "visual": n + ".ITEM"} for n in {*loot.instances(), *secrets.instances()}}
        placed = 0
        for seed in (5, 11, 21):
            plan = island.generate(seed, ItemModels(), houses=3, item_info=info, features=("port", "tower"))
            if "tower" not in plan.report:
                self.assertIn("nie znaleziono miejsca na wieżę strażniczą", plan.report["notes"])
                continue
            placed += 1
            self.assertEqual((plan.report["problems"], rules.check(plan)), ([], []))
            ladder = [op for op in plan.ops if op["type"] == "oCMobLadder"]
            self.assertEqual([op["visual"] for op in ladder], [tower.LADDER])
            self.assertEqual(sum(op["name"].startswith("FP_GUARD") for op in plan.ops), 1)
            deck = plan.report["tower"]["deck"]
            self.assertTrue(any(op["type"] == "oCMobContainer" and op["properties"].get("contents") and math.dist(op["position"], deck) < 300 for op in plan.ops))
            self.assertIn("WB_TOWER", playtest.goals(plan))
            self.assertIsNotNone(playtest.route(plan, "WB_TOWN", "WB_TOWER"))
        self.assertGreaterEqual(placed, 2)


class Castle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boxes = [(f[0], [(min(p[a] for p in f[1]), max(p[a] for p in f[1])) for a in range(3)]) for f in castle.walls().faces]

    def inside(self, lo, hi):
        return [q for q in self.boxes if all(q[1][a][0] < hi[a] and q[1][a][1] > lo[a] for a in range(3))]

    def test_the_grille_has_a_free_shaft_all_the_way_up(self):
        """Silnik zatrzymuje movera na kolizji ze światem (E34), więc krata 400 x 402 nie może dotykać murów ani w dole, ani w górze."""
        z = castle.GRILLE_Z
        self.assertEqual(self.inside((-200, castle.FLOOR + 2, z - 5), (200, castle.FLOOR + 2 + castle.LIFT + 402, z + 5)), [])
        self.assertGreater(castle.FLOOR + 2 + castle.LIFT, castle.FLOOR + 230)  # pod podniesioną kratą mieści się postać

    def test_the_passage_the_stairs_and_the_wall_walk_are_free(self):
        _, z0, z1 = castle.HOUSE
        self.assertEqual(self.inside((-170, castle.FLOOR + 5, z0 - 50), (170, castle.FLOOR + 220, z1 + 50)), [])
        lane = castle.HALF - (castle.WALL + 30) / 2
        for lo, hi in (((-lane - 60, -lane - 60), (-lane + 60, lane + 60)), ((-lane - 60, lane - 60), (lane + 60, lane + 60)), ((lane - 60, -lane - 60), (lane + 60, lane + 60))):
            self.assertEqual(self.inside((lo[0], castle.WALK + 5, lo[1]), (hi[0], castle.WALK + 200, hi[1])), [])
        slope = math.degrees(math.atan2(castle.WALK - castle.FLOOR, castle.RUN))
        self.assertLess(slope, 30.5)  # na bardziej strome schody postać nie wejdzie (E5)

    def test_the_paving_leaves_the_cellar_stairs_open(self):
        w, d = castle.KEEP
        self.assertEqual([q for q in self.inside((-w / 2 + 5, -300, castle.KEEP_Z - d / 2 + 5), (w / 2 - 5, castle.FLOOR + 1, castle.KEEP_Z + d / 2 - 5))], [])

    def test_levelling_the_castle_ground_does_not_bury_a_house(self):
        """Ziarno 104: dom stał w pasie, w którym teren schodzi się do poziomu zamku, więc ziemia zasypała mu drzwi na 78."""
        self.assertEqual(island.generate(104, ItemModels()).report["problems"], [])

    def test_the_island_castle_is_reachable_and_furnished_by_purpose(self):
        info = {n: {"value": 10, "visual": n + ".ITEM"} for n in {*loot.instances(), *secrets.instances()}}
        plan = island.generate(5, ItemModels(), houses=3, item_info=info, features=("castle",))
        self.assertEqual((plan.report["problems"], rules.check(plan)), ([], []))
        goals = playtest.goals(plan)
        self.assertTrue({"WB_CASTLE_YARD", "WB_CASTLE_WALK_SE", "WB_KEEP_KEEP0A", "WB_KEEP_KEEPK", "WB_KEEP_KEEP1B"} <= set(goals))
        self.assertTrue(all(playtest.route(plan, "WB_TOWN", g) for g in goals))
        levers = [op for op in plan.ops if op["visual"] == castle.LEVER]
        self.assertEqual({op["properties"]["mob_target"] for op in levers}, {"WB_CASTLE_GATE"})
        self.assertEqual(len(levers), 2)  # z zewnątrz i z dziedzińca: nikt nie zostaje zamknięty w środku
        beds = Counter(op["visual"] for op in plan.ops if "BEDHIGH" in str(op["visual"]))
        self.assertEqual(beds["BEDHIGH_NW_MASTER_01.ASC"], 1)


class Mine(unittest.TestCase):
    def test_every_working_face_is_linked_and_the_drifts_are_not_too_steep(self):
        points, links = mine.waypoints()
        at = {n: p for n, *p in points}
        self.assertTrue({"ROOM_A", "ROOM_B", "ROOM_C"} <= set(at))
        seen, stack = set(), [points[0][0]]
        while stack:
            n = stack.pop()
            if n not in seen:
                seen.add(n)
                stack += [b if a == n else a for a, b in links if n in (a, b)]
        self.assertEqual(seen, set(at))
        for a, b in links:
            flat = math.hypot(at[a][0] - at[b][0], at[a][2] - at[b][2])
            self.assertLess(math.degrees(math.atan2(abs(at[a][1] - at[b][1]), flat)), 20)

    def test_the_mine_has_ore_with_pickaxes_and_free_drifts(self):
        info = {n: {"value": 10, "visual": n + ".ITEM"} for n in {*loot.instances(), *secrets.instances(), *mine.instances()}}
        plan = island.generate(101, ItemModels(), item_info=info, features=("mine",))
        self.assertEqual((plan.report["problems"], rules.check(plan)), ([], []))
        ore = [op for op in plan.ops if op["visual"] == mine.ORE]
        axes = [op for op in plan.ops if op["name"] == mine.PICKAXE]
        self.assertEqual((len(ore), len(axes)), (12, 3))
        self.assertTrue(all(op["type"] == "oCMobInter" and op["properties"]["item"] == mine.PICKAXE for op in ore))
        self.assertTrue(all(min(math.dist(o["position"], a["position"]) for a in axes) < 700 for o in ore))  # kilof leży przy przodku
        self.assertEqual(loot.missing_tools(plan), [])
        ways = ("WB_MINE", "WB_ROAD_MINE")
        drift = [(plan.points[a], plan.points[b]) for a, b in plan.edges if a.startswith(ways) and b.startswith(ways)]
        self.assertGreater(len(drift), 20)
        solid = [op for op in plan.ops if op.get("fields", {}).get("cd_dynamic") and op["visual"] in mine.visuals()]
        for a, b in drift:
            for k in range(11):
                x, z = a[0] + (b[0] - a[0]) * k / 10, a[2] + (b[2] - a[2]) * k / 10
                self.assertGreater(min(math.hypot(op["position"][0] - x, op["position"][2] - z) for op in solid), 75)  # stemple i skrzynie poza osią chodnika i drogi (na ziarnie 101 skrzynia stała na drodze)


class RoomCentre(unittest.TestCase):
    def test_the_room_waypoint_is_never_in_a_pocket_between_furniture(self):
        """Ziarna 84 i 91: najbliższe środka wolne miejsce było zamknięte beczkami, więc do piwnicy donżonu nie było przejścia."""
        walls = [(180, 180, 420, 200), (180, 400, 420, 420), (180, 180, 200, 420), (400, 180, 420, 420)]  # zamknięta kieszeń na środku
        room = nav.Room(0, 0, 600, 600, walls)
        door = (60.0, 60.0)
        spot = room.middle((300.0, 300.0), [door])
        self.assertFalse(180 < spot[0] < 420 and 180 < spot[1] < 420)
        self.assertIsNotNone(room.route(door, spot))
        self.assertLess(math.dist(nav.Room(0, 0, 600, 600).middle((300.0, 300.0), [door]), (300.0, 300.0)), 15)


class Gates(unittest.TestCase):
    def test_the_lever_opens_a_closed_gate_and_leaves_an_open_one(self):
        state = {"t": 0.0, "up": 0.0, "moving": False, "mob": None, "uses": 0}

        def engine(command, params):
            if command == "engine_mob_spots":
                return {"spots": [{"name": "ZS_POS0", "pos": [0.0, 98.0, -75.0]}]}
            if command == "engine_mover_state":
                return {"position": [0.0, state["up"], 500.0]}
            if command == "engine_hero_use":
                state["uses"] += 1
                if params["state"] < 0:
                    state["mob"] = None
                elif state["mob"] is None:
                    state["mob"] = {"state": 0}
                else:
                    state.update(mob={"state": 1}, moving=True)
            return {"mob": state["mob"]}

        def sleep(seconds):
            state["t"] += seconds
            if state["moving"]:
                state["up"] = min(372.0, state["up"] + 60 * seconds)
        plan = SimpleNamespace(ops=[{"type": "zCMover", "name": "G", "visual": "X", "position": [0.0, 0.0, 500.0], "properties": {}}]
                               + [{"type": "oCMobSwitch", "name": n, "visual": "LEVER_1_OC.MDS", "position": [0.0, 125.0, 0.0], "properties": {"mob_target": "G"}} for n in "AB"])
        self.assertEqual(playtest.open_gates(engine, plan, lambda: state["t"], sleep), [])
        self.assertEqual((state["up"], state["uses"]), (372.0, 3))
        self.assertEqual(playtest.open_gates(engine, plan, lambda: state["t"], sleep), [])
        self.assertEqual(state["uses"], 3)  # druga dźwignia i drugie przejście nie zamykają bramy


class Climbing(unittest.TestCase):
    def climb(self, slips=False):
        state = {"t": 0.0, "pos": [0.0, 110.0, -400.0], "mob": None, "key": None, "until": 0.0, "health": 40}

        def engine(command, params):
            if command == "engine_mob_spots":
                return {"spots": [{"name": "ZS_POS0", "pos": [0.0, 98.0, -48.0]}, {"name": "ZS_POS1", "pos": [0.0, 598.0, 48.0]}]}
            if command == "engine_hero_teleport":
                state["pos"] = list(params["position"])
            if command == "engine_hero_use":
                state["mob"] = {"state": 0}
            if command == "engine_hero_press":
                state.update(key=params["key"], until=state["t"] + params["hold"])
            if command == "engine_hero_state":
                return {k: state[k] for k in ("pos", "mob", "health")}
            return {}

        def sleep(seconds):
            state["t"] += seconds
            if state["mob"] and state["key"] and state["t"] < state["until"]:
                y = state["pos"][1] + (80 if state["key"] == "up" else -80) * seconds
                if slips and y > 300:
                    state.update(mob=None, pos=[0.0, 98.0, -60.0], health=20)
                elif y >= 598 or y <= 98:
                    state.update(mob=None, pos=[0.0, min(598.0, max(98.0, y)), 48.0 if y >= 598 else -48.0])
                else:
                    state["pos"][1] = y
        plan = SimpleNamespace(ops=[{"type": "oCMobLadder", "name": "L", "position": [0.0, 0.0, 0.0]}, {"type": "oCMobDoor", "name": "D", "position": [0.0, 0.0, 0.0]}])
        return playtest.climb(engine, plan, lambda: state["t"], sleep)

    def test_climbs_up_and_down_every_ladder(self):
        self.assertEqual([(r["ladder"], r["up"], r["down"]) for r in self.climb()], [("L", True, True)])

    def test_a_fall_is_reported(self):
        self.assertEqual([(r["up"], r["down"]) for r in self.climb(slips=True)], [(False, False)])


class Secrets(unittest.TestCase):
    """Sekrety: osiągalne, niewidoczne z drogi, a nagroda rośnie z trudnością (F18)."""

    @classmethod
    def setUpClass(cls):
        names = {*loot.instances(), *secrets.instances()}
        cls.info = {n: {"value": 1 if n == loot.GOLD else 10 + len(n) % 7 * 8, "visual": n + ".ITEM"} for n in names}
        cls.plan = island.generate(5, ItemModels(), item_info=cls.info, secret_places=5)

    def test_the_requested_number_of_at_least_three_kinds(self):
        found = self.plan.report["secrets"]
        self.assertEqual(self.plan.report["problems"], [])
        self.assertEqual(len(found), 5)
        self.assertEqual({s["kind"] for s in found}, {"chamber", "summit", "stash"})
        self.assertEqual(rules.check(self.plan), [])

    def test_paths_are_walkable_and_stashes_hidden(self):
        t = self.plan.terrain
        for s in self.plan.report["secrets"]:
            if s["kind"] == "chamber":
                continue
            path = s["path"]
            self.assertLess(math.dist(path[0], (self.plan.points["WB_TOWN"][0], self.plan.points["WB_TOWN"][2])), 400)
            for a, b in zip(path, path[1:]):
                self.assertLess(abs(t.sample(*a) - t.sample(*b)) / math.dist(a, b), math.tan(math.radians(27)))
                self.assertGreater(t.sample(*b), 59)
            if s["kind"] == "stash":
                self.assertFalse(s["visible_from_road"])
                self.assertGreater(s["value"], 20)

    def test_hidden_wall_is_driven_by_the_plate_and_sinks_below_the_floor(self):
        wall = next(op for op in self.plan.ops if op["name"] == "WB_SECRET_WALL")  # w zamku jest drugi mover: krata
        plate = next(op for op in self.plan.ops if op["name"] == "WB_SECRET_PLATE")
        self.assertEqual(plate["properties"]["mob_target"], wall["name"])
        a, b = (k["position"][1] for k in wall["properties"]["keyframes"])
        self.assertEqual(a - b, 300)
        self.assertEqual([round(v, 2) for v in wall["position"]], [round(v, 2) for v in wall["properties"]["keyframes"][0]["position"]])

    def test_mover_keys_hold_the_inverse_rotation(self):
        """Kontrola na znanym obrocie: sam obrót klucza w złą stronę stawiał ścianę w poprzek wnęki (E34)."""
        self.assertNotIn("mover_first_key", {f["code"] for f in rules.check(self.plan)})
        wall = next(op for op in self.plan.ops if op["type"] == "zCMover")
        keys = wall["properties"]["keyframes"]
        x, y, z, w = keys[0]["rotation"]
        self.assertGreater(abs(y * w), 0.05)
        wall["properties"]["keyframes"] = [{**k, "rotation": [x, -y, z, w]} for k in keys]
        try:
            self.assertIn("mover_first_key", {f["code"] for f in rules.check(self.plan)})
        finally:
            wall["properties"]["keyframes"] = keys
        o = {"op": "add", "key": "k", "type": "zCMover", "name": "M", "visual": None, "position": [100.0, 0.0, 50.0], "rotation": [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0], "fields": {"bbox": {"min": [0, 0, 0], "max": [1, 1, 1]}},
             "properties": {"keyframes": [{"position": [100.0, 0.0, 50.0], "rotation": [0.0, 0.0, 0.0, 1.0]}]}}
        once = transplant.move_ops([o], (0, 0, 0), (0, 0, 0), 70.0, "t")
        twice = transplant.move_ops(once, (0, 0, 0), (500, 0, 0), 35.0, "u")
        for moved in (*once, *twice):
            self.assertEqual(rules._mover_first_key(SimpleNamespace(ops=[moved]), None), [])

    def test_mover_that_would_block_itself_is_reported(self):
        wall = next(op for op in self.plan.ops if op["type"] == "zCMover")
        for where, key in (("fields", "cd_static"), ("properties", "react_to_on_touch")):
            self.assertEqual(rules._mover_stuck(self.plan, None), [])
            before = wall[where].get(key)
            wall[where][key] = True
            self.assertEqual(len(rules._mover_stuck(self.plan, None)), 1)
            wall[where][key] = before

    def test_nothing_hangs_on_the_hidden_wall(self):
        wall = next(op for op in self.plan.ops if op["type"] == "zCMover")
        near = [op["visual"] for op in self.plan.ops if op is not wall and op.get("visual") and "SKELETON" not in op["visual"].upper()
                and math.dist(op["position"], wall["position"]) < 200 and op["position"][1] > wall["position"][1] - 100]
        self.assertEqual(near, [])

    def test_no_secrets_leave_the_crypt_closed(self):
        self.assertFalse([op for op in island.generate(5, ItemModels(), item_info=self.info, secret_places=0, features=("crypt",)).ops if op["type"] == "zCMover"])


class ModelNodes(unittest.TestCase):
    def test_parent_rotation_turns_the_use_point(self):
        """Korzeń obrócony o 180 stopni wokół Y: punkt użycia 78 przed nim wypada po drugiej stronie. Bez tego skrzynie stały przodem do ściany (E33)."""
        def node(name, parent, m):
            return name.encode() + b"\n" + struct.pack("<H16f", parent, *m)
        turned = [-1, 0, 0, 0, 0, 1, 0, 10, 0, 0, -1, 0, 0, 0, 0, 1]
        ahead = [1, 0, 0, 5, 0, 1, 0, 90, 0, 0, 1, 78, 0, 0, 0, 1]
        body = struct.pack("<IH", 3, 2) + node("ROOT", 0xFFFF, turned) + node("ZS_POS0", 0, ahead)
        nodes = assets.hierarchy_nodes(struct.pack("<HI", 0xD100, len(body)) + body)
        self.assertEqual([round(v, 3) for v in nodes["ZS_POS0"][:3]], [-5, 100, -78])


class Loot(unittest.TestCase):
    """Łupy: zawartość zgodna z miejscem i ustawieniami, a nic nie wisi i nie wystaje poza blat."""

    @classmethod
    def setUpClass(cls):
        cls.info = {name: {"value": 1 if name == loot.GOLD else 4 + len(name) % 9 * 5, "visual": name + ".ITEM"} for name in loot.instances()}
        cls.models = ItemModels()
        cls.empty = island.generate(5, cls.models)  # teren raz, a łupy wiele razy: to osobny krok
        cls.plan = cls.make()

    @classmethod
    def make(cls, info=None, **settings):
        plan = copy.copy(cls.empty)
        plan.ops, plan.names, plan.where, plan.report = copy.deepcopy(plan.ops), Counter(plan.names), dict(plan.where), dict(plan.report)
        island.add_loot(plan, cls.models, info or cls.info, 5, **settings)
        return plan

    def items(self, plan):
        return [op for op in plan.ops if op["type"] == "oCItem"]

    def test_same_seed_gives_the_same_loot(self):
        self.assertEqual(self.make().changeset(), self.plan.changeset())

    def test_settings_change_the_amount_the_value_and_the_locks(self):
        self.assertEqual(self.items(self.make(items=0.0)), [])
        self.assertGreater(len(self.items(self.make(items=2.0))), 1.5 * len(self.items(self.plan)))
        none, all_, rich = self.make(locked_chests=0.0), self.make(locked_chests=1.0), self.make(loot_value=3.0)
        count = self.plan.report["loot"]["chests"]
        self.assertEqual((none.report["loot"]["locked"], all_.report["loot"]["locked"]), (0, count))
        for share in (0.25, 0.5, 0.75):
            self.assertAlmostEqual(self.make(locked_chests=share).report["loot"]["locked"], share * count, delta=0.51)
        self.assertGreater(rich.report["loot"]["chest_value"], 2 * self.plan.report["loot"]["chest_value"])

    def test_locked_chests_look_locked_and_can_be_opened(self):
        chests = [op for op in self.plan.ops if op["type"] == "oCMobContainer"]
        self.assertGreater(len(chests), 3)
        for op in chests:
            fields = op["properties"]
            self.assertEqual("LOCKED" in op["visual"], bool(fields.get("locked")))
            self.assertRegex(fields["contents"], "^ITMI_GOLD")
            if fields.get("locked"):
                self.assertRegex(fields["pick_string"], "^(?=.*L)(?=.*R)[LR]{3,7}$")

    def test_lockpicks_cover_every_lock_even_without_knowing_the_combinations(self):
        """Rozgrywka na sucho: szukanie po omacku, wytrych pęka przy 90% pomyłek (zręczność 10); zapas musi zwykle wystarczyć (E35)."""
        plan = self.make()
        count = loot.lockpicks(plan, self.info)
        chests = [op["properties"] for op in plan.ops if op["type"] == "oCMobContainer"]
        inside = [re.search(loot.PICK + r"(?::(\d+))?", c["contents"]) for c in chests if not c.get("locked")]
        self.assertEqual(sum(int(m[1] or 1) for m in inside if m), count)
        self.assertFalse(any(loot.PICK in c["contents"] for c in chests if c.get("locked")))
        moves, rng = sum(len(c.get("pick_string") or "") for c in chests), random.Random(4)
        broken = [sum(rng.random() < 0.5 and rng.random() < 0.9 for _ in range(moves)) for _ in range(400)]
        self.assertGreater(sum(b <= count for b in broken), 0.9 * len(broken))
        self.assertLess(count, moves)  # ale nie tyle, żeby zamki nic nie znaczyły

    def test_every_item_stands_on_furniture_or_on_the_ground(self):
        tops = [op["fields"]["bbox"] for k, op in enumerate(self.plan.ops) if op["visual"] and self.plan.where.get(k) and any(w in op["visual"] for w in ("TABLE", "BARREL_0", "COFFIN"))]
        ground, on_top = self.plan.terrain, 0
        for op in self.items(self.plan):
            x, _, z = op["position"]
            foot = op["position"][1]  # model próbny ma spód w zerze
            if any(b["min"][0] < x < b["max"][0] and b["min"][2] < z < b["max"][2] and abs(foot - b["max"][1]) < 1 for b in tops):
                on_top += 1
                continue
            self.assertLess(abs(foot - ground.sample(x, z)), 25, op["name"])
            self.assertGreater(ground.sample(x, z), 129)
            self.assertTrue(op["name"].startswith("ITPL_"), op["name"])
        self.assertEqual(on_top, self.plan.report["loot"]["on_furniture"])
        self.assertGreater(on_top, 3)

    def test_items_without_a_box_are_a_rule_violation(self):
        self.assertEqual(rules.check(self.plan), [])
        plan = self.make()
        self.items(plan)[0]["fields"].pop("bbox")
        self.assertEqual([b["code"] for b in rules.check(plan)], ["object_without_box"])

    def test_item_missing_from_the_scripts_is_never_used(self):
        info = {k: v for k, v in self.info.items() if k not in ("ITPL_MUSHROOM_01", "ITFO_BREAD", loot.PICK)}
        plan = self.make(info=info)
        text = json.dumps(plan.changeset())
        for name in ("ITPL_MUSHROOM_01", "ITFO_BREAD", loot.PICK):
            self.assertNotIn(name, text)


class Island(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = island.generate(5, FakeModels(), houses=3, features=("port",))

    def test_same_seed_gives_the_same_plan(self):
        again = island.generate(5, FakeModels(), houses=3, features=("port",))
        self.assertEqual(self.plan.mesh.faces, again.mesh.faces)
        self.assertEqual(self.plan.changeset(), again.changeset())
        other = island.generate(6, FakeModels(), houses=3, features=())
        self.assertNotEqual(self.plan.mesh.faces, other.mesh.faces)

    def test_doors_stand_in_entrances_and_follow_the_share(self):
        doors = [op for op in self.plan.ops if (op["visual"] or "").startswith("DOOR")]
        suited = sum(n for kind, n in self.plan.report["houses"]["kinds"].items() if kind in island.DOORS)
        self.assertEqual(len(doors), round(0.6 * suited))
        self.assertGreater(len(doors), 0)
        for op in doors:  # drzwi stoją między punktem przed wejściem a punktem za nim, przodem na zewnątrz
            x, _, z = op["position"]
            index = min((n for n in self.plan.points if n.endswith("_DOOR_OUT")), key=lambda n: math.dist((self.plan.points[n][0], self.plan.points[n][2]), (x, z)))
            out, inside = self.plan.points[index], self.plan.points[index.replace("_OUT", "_IN")]
            self.assertLess(math.dist((out[0], out[2]), (x, z)) + math.dist((inside[0], inside[2]), (x, z)), math.dist((out[0], out[2]), (inside[0], inside[2])) + 12)
            r = op["rotation"]
            front = (-r[2], -r[8])  # -z modelu, czyli strona ZS_POS0_FRONT
            self.assertGreater(front[0] * (out[0] - x) + front[1] * (out[2] - z), 0)

    def test_bridge_above_the_road_gets_steps_down_to_the_ground(self):
        """Ziarno 82: pomost kończył się 74 nad drogą i postać nie mogła na niego wejść (E34)."""
        slope = SimpleNamespace(sample=lambda x, z: 0.0 if z < 500 else 80.0)
        plan = island.Plan(1, FakeModels())
        bridge = {"ends": ((0.0, 0.0), (0.0, 1200.0)), "y": 70.0}
        island._bridge(plan, 0, bridge, slope)
        self.assertGreater(bridge["steps"][0], 150)
        self.assertEqual(bridge["steps"][1], 0)
        surface = rules.Surface(plan.mesh.faces)
        heights = [max((h for h in surface.heights(5.0, -40.0 - 10 * k) if h < 200), default=0.0) for k in range(40)]
        self.assertLess(max(abs(a - b) for a, b in zip(heights, heights[1:])), 25)  # tyle postać wejdzie bez skoku
        self.assertIn("WB_BRIDGE0_A0", plan.points)
        self.assertNotIn("WB_BRIDGE0_B0", plan.points)

    def test_furnishing_adds_and_removes_furniture(self):
        room = {"min": (-450, 0, -550), "max": (450, 260, 550)}
        count = lambda f: len(furnish.furnish(room, "cottage", [], FakeModels(), 7, furnishing=f)[0])  # noqa: E731
        self.assertLess(count(0.0), count(1.0))
        self.assertLess(count(1.0), count(2.0))

    def test_features_can_be_left_out(self):
        self.assertEqual(self.plan.report["problems"], [])
        self.assertFalse([n for n in self.plan.points if "CRYPT" in n or "CAVE" in n])

    def test_water_lies_only_where_the_ground_reaches_it(self):
        """Tafla pod lądem przecinała piwnice, a kompilator przypisywał wtedy całe morze do piwnicy (E24)."""
        sea = [[(p[0], p[2]) for p in f[1]] for f in self.plan.mesh.faces if f[0] == "ZB_SEA"]
        boxes = [(min(x for x, _ in q), min(z for _, z in q), max(x for x, _ in q), max(z for _, z in q)) for q in sea]

        def under(x, z):
            return sum(a - 0.01 <= x <= c + 0.01 and b - 0.01 <= z <= d + 0.01 for a, b, c, d in boxes)
        ground = [f[1] for f in self.plan.mesh.faces if len(f[1]) == 3 and f[0] in island.PALETTE.values()]
        dry = [p for f in ground for p in f if min(q[1] for q in f) > 60]
        wet = [[sum(p[a] for p in f) / 3 for a in range(3)] for f in ground if max(p[1] for p in f) < 0]
        self.assertGreater(len(dry), 5000)
        self.assertGreater(len(wet), 200)
        covered = sum(1 for x, _, z in dry[::7] if under(x, z))
        self.assertLess(covered / len(dry[::7]), 0.02)
        self.assertEqual([p for p in wet[::3] if not under(p[0], p[2])], [])
        for x in range(-47000, 47001, 9400):  # otwarte morze bez przerw i bez podwójnej tafli
            self.assertEqual(under(x + 7, 40007), 1)
        for name, (x, y, z) in self.plan.points.items():
            if y > 250:
                self.assertFalse(under(x, z), name)

    def test_fog_hides_the_end_of_the_sea_but_not_the_island(self):
        """Silnik nie rysuje terenu za mgłą, więc krótka mgła rozrywa góry na wiszące kawałki (E26)."""
        widest = commands.SPECS["island"]["params"]["radius"]["max"]
        fog = [o for o in self.plan.ops if o.get("type") == "zCZoneZFogDefault"]
        self.assertEqual(len(fog), 1)
        self.assertEqual(fog[0]["properties"]["range_center"], island.FOG)
        self.assertGreater(island.FOG, 1.5 * widest)
        self.assertLessEqual(island.FOG, island.SEA_REACH - widest)

    def test_waynet_is_connected_and_every_goal_has_a_route(self):
        self.assertEqual(len(commands.components(list(self.plan.points), self.plan.edges)), 1)
        goals = playtest.goals(self.plan)
        self.assertTrue(goals)
        self.assertTrue(all(playtest.route(self.plan, "WB_TOWN", g) for g in goals))

    def test_every_object_with_a_model_has_a_bounding_box(self):
        self.assertFalse([o for o in self.plan.ops if o.get("visual") and "bbox" not in o["fields"]])

    def test_freepoints_have_their_box_at_their_position(self):
        """Regresja: bryła w (0, 0, 0) ukrywała freepointy przed potworami."""
        spots = [o for o in self.plan.ops if o.get("type") in ("zCVobSpot", "zCVobStartpoint")]
        self.assertGreater(len(spots), 5)
        for o in spots:
            self.assertEqual((o["fields"]["bbox"]["min"], o["fields"]["bbox"]["max"]), (o["position"], o["position"]), o["name"])

    def test_every_add_operation_names_its_parent_and_visual(self):
        """Regresja: bez tych pól backend 1.0 czytał nieistniejące klucze i padał w 48 z 224 prób."""
        self.assertTrue(self.plan.ops)
        self.assertFalse([o for o in self.plan.ops if o["op"] == "add" and not {"parent", "visual"} <= set(o)])

    def test_buried_door_is_a_plan_problem(self):
        """Regresja (ziarno 11): pagórek nad jaskinią zasypał dom, a plan niczego nie zgłosił."""
        t = self.plan.terrain
        site = {"x": 0.0, "z": 0.0, "yaw": 0.0, "y": t.sample(0.0, -400.0) - 300.0, "info": {"door": (0.0, -300.0)}}
        report = {"problems": []}
        island._check_ground(SimpleNamespace(report=report), t, [site], [])
        self.assertEqual(len(report["problems"]), 1, report)

    def test_start_and_outdoor_points_keep_away_from_terrain_edges(self):
        """Regresja: start na wierzchołku terenu wrzucał bohatera pod wyspę, a zwykła gra kończyła się awarią."""
        start = next(o for o in self.plan.ops if o["type"] == "zCVobStartpoint")["position"]
        self.assertGreaterEqual(self.plan.edges_xz.distance(start[0], start[2]), 6)
        for name, p in self.plan.points.items():
            if name == "WB_TOWN" or name.startswith("WB_ROAD"):
                self.assertGreaterEqual(self.plan.edges_xz.distance(p[0], p[2]), 6, name)
        node = self.plan.terrain.world(40, 40)
        self.assertLess(self.plan.edges_xz.distance(*node), 200)

    def test_portals_are_paired(self):
        portals = Counter(f[0] for f in self.plan.mesh.faces if f[0].startswith("P:"))
        self.assertTrue(portals)
        for name, count in portals.items():
            a, b = name[2:].split("_")
            self.assertEqual(portals[f"P:{b}_{a}"], count)

    def test_map_is_a_png(self):
        png = rgb_to_png(64, 64, island.map_image(self.plan, 64))
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")

    def test_engine_rules_accept_the_island_and_catch_each_defect(self):
        """Dobra wyspa przechodzi wszystkie reguły, a każde celowe uszkodzenie łapie dokładnie ta reguła, która ma je złapać."""
        self.assertEqual(rules.check(self.plan), [])

        def broken(damage):
            plan = copy.copy(self.plan)
            plan.points, plan.edges, plan.ops = dict(self.plan.points), list(self.plan.edges), copy.deepcopy(self.plan.ops)
            plan.mesh = copy.copy(self.plan.mesh)
            plan.mesh.faces = list(self.plan.mesh.faces)
            damage(plan)
            return {b["code"] for b in rules.check(plan)}

        def first(plan, kind):
            return next(o for o in plan.ops if o["type"] == kind)

        def on_vertex(plan):
            x, y, z = plan.points["WB_TOWN"]
            corners = [p for m, points, _ in plan.mesh.faces if m == ground for p in points]
            p = min(corners, key=lambda q: math.dist((q[0], q[2]), (x, z)))
            plan.points["WB_TOWN"] = (p[0], p[1] + 95, p[2])
        ground = "NW_NATURE_KIES_01"

        def in_the_air(plan):
            x, y, z = plan.points["WB_TOWN"]
            plan.points["WB_TOWN"] = (x, y + 400, z)

        def lone_portal(plan):
            plan.mesh.faces.remove(next(f for f in plan.mesh.faces if f[0].startswith("P:")))

        def underscore(plan):
            i = next(i for i, f in enumerate(plan.mesh.faces) if f[0].startswith("P:"))
            plan.mesh.faces[i] = ("P:A_B_C", *plan.mesh.faces[i][1:])

        def mover(turned=0.0, **fields):
            key = {"position": [0.0, 50.0, 0.0], "rotation": [0.0, math.sin(turned), 0.0, math.cos(turned)]}
            return {"op": "add", "key": "m", "type": "zCMover", "name": "M", "visual": None, "position": [0.0, 50.0, 0.0], "rotation": [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0], "parent": None,
                    "properties": {"keyframes": [key]}, "fields": {"cd_static": False, "bbox": {"min": [0, 0, 0], "max": [1, 1, 1]}, **fields}}
        self.assertEqual(broken(lambda p: p.ops.append(mover())), set())
        a, b = self.plan.edges[0]
        cases = {
            "point_on_vertex": on_vertex,
            "point_without_floor": in_the_air,
            "start_count": lambda p: p.ops.append(copy.deepcopy(first(p, "zCVobStartpoint"))),
            "portal_pair": lone_portal,
            "edge_too_steep": lambda p: p.points.update({b: (p.points[a][0] + 100, p.points[a][1] + 90, p.points[a][2])}),
            "edge_to_nowhere": lambda p: p.edges.append((a, "WB_NIE_MA")),
            "light_field_on": lambda p: first(p, "zCVobLight")["properties"].update(on=True),
            "object_without_box": lambda p: first(p, "zCVobSpot")["fields"].pop("bbox"),
            "bad_face": lambda p: p.mesh.faces.append(("GRASS", [(0, 0, 0), (100, 0, 0), (200, 0, 0)], [(0, 0)] * 3)),
            "interactive_without_states": lambda p: first(p, "oCMobInter")["properties"].update(state_count=0),
            "interactive_wrong_class": lambda p: next(o for o in p.ops if "BEDHIGH" in (o["visual"] or "")).update(type="oCMobInter"),
            "mover_first_key": lambda p: p.ops.append(mover(turned=0.5)),
            "mover_stuck": lambda p: p.ops.append(mover(cd_static=True)),
            "fog_beyond_world": lambda p: first(p, "zCZoneZFogDefault")["properties"].update(range_center=14000.0),
        }
        self.assertEqual(set(cases), set(rules.RULES))  # nowa reguła bez testu nie przejdzie
        for code, damage in cases.items():
            self.assertIn(code, broken(damage))
        self.assertIn("portal_pair", broken(underscore))

    def test_road_waypoints_do_not_cut_corners(self):
        """Ziarno 85: ostatni odcinek do jaskini szedł na wprost przez skałę, którą droga omija (E36)."""
        road = [(0.0, 100.0 * k) for k in range(7)] + [(100.0 * k, 600.0) for k in range(1, 6)]
        self.assertAlmostEqual(island._strays([(0.0, 0.0), (0.0, 600.0), (600.0, 600.0)]), 600 / math.sqrt(2), places=6)
        plan = island.Plan(1, FakeModels())
        plan.waypoint("WB_CAVE_OUT", (600.0, 95.0, 600.0))
        island._roads_net(plan, SimpleNamespace(sample=lambda x, z: 0.0), [("CAVE", road)], (0.0, 0.0), 0.0, [], [])
        links = [[(plan.points[n][0], plan.points[n][2]) for n in edge] for edge in plan.edges]
        for x, z in road:
            self.assertLess(min(island._strays([a, (x, z), b]) for a, b in links), island.CUT + 1)
        self.assertIn("WB_ROAD_CAVE_01", plan.points)

    def test_river_bends(self):
        """Najdłuższy odcinek osi, który mieści się 150 od cięciwy; przed zakolami miał na 12 ziarnach 55-157 m (E27)."""
        line, longest = self.plan.river, 0.0
        for i, a in enumerate(line):
            for j in range(i + 2, len(line)):
                b = line[j]
                chord = math.dist(a, b)
                if chord > longest and all(abs((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])) < 150 * chord for q in line[i + 1:j]):
                    longest = chord
        self.assertLess(longest, 4500)

    def test_map_shows_the_river(self):
        """Rzeka leży powyżej morza: mapa malująca wodę według wysokości gruntu jej nie pokazywała, więc wyspa wyglądała na wyspę bez rzeki."""
        size, half = 256, self.plan.terrain.half
        image, step = island.map_image(self.plan, size), 2 * half / 256
        self.assertGreater(self.plan.report["river"]["length"], 5000)
        shown = 0
        for x, z in self.plan.river:
            i = 3 * (int((half - z) / step) * size + int((x + half) / step))
            shown += tuple(image[i:i + 3]) == island.RIVER_COLOUR
        self.assertGreater(shown, 0.8 * len(self.plan.river))  # resztę mogą zasłonić linie WayNetu i koła budowli

    def test_playtest_reports_success_and_the_place_of_failure(self):
        state = {"pos": [0.0, 0.0, 0.0], "t": 0.0}

        def engine(blocked, doors_stuck=False):
            def call(command, params):
                if command == "engine_hero_teleport" or command == "engine_hero_walk" and params["position"] != blocked:
                    state["pos"] = list(params["position"])
                if command == "engine_mob_spots":
                    return {"spots": [{"name": "ZS_POS0_FRONT", "pos": list(params["position"])}]}
                return {"pos": state["pos"], "state": 0 if doors_stuck else 1}
            return call
        clock, sleep = lambda: state["t"], lambda s: state.update(t=state["t"] + s)
        goal = playtest.goals(self.plan)[:1]
        self.assertTrue(playtest.run(engine(None), self.plan, goal, clock, sleep)["ok"])
        doors = sum(op["type"] == "oCMobDoor" and op["visual"].upper().startswith("DOOR") for op in self.plan.ops)
        shut = playtest.run(engine(None, doors_stuck=True), self.plan, goal, clock, sleep)
        self.assertEqual((len(shut["stuck_doors"]), shut["ok"]), (doors, not doors))
        last = list(self.plan.points[goal[0]])
        failed = playtest.run(engine(last), self.plan, goal, clock, sleep)
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["results"][0]["failed"]["waypoint"], goal[0])


class Doors(unittest.TestCase):
    def test_open_doors_are_left_open(self):
        """Drugie przejście tej samej gry zamykało drzwi, które otworzyło pierwsze (ziarno 85, E36)."""
        state, clock = {(0.0, 0.0, 0.0): 0, (500.0, 0.0, 0.0): 1}, {"t": 0.0}

        def engine(command, params):
            key = tuple(params.get("position", ()))
            if command == "engine_hero_use":
                state[key] = 1 - state[key]  # silnik przełącza
            if command == "engine_mob_spots":
                return {"spots": [{"name": "ZS_POS0_FRONT", "pos": list(key)}]}
            return {"state": state.get(key, 0)}
        doors = SimpleNamespace(ops=[{"type": "oCMobDoor", "visual": "DOOR_NW_POOR_01.MDS", "position": p} for p in state])
        for _ in range(2):
            self.assertEqual(playtest.open_doors(engine, doors, lambda: clock["t"], lambda s: clock.update(t=clock["t"] + s)), [])
            self.assertEqual(set(state.values()), {1})


class Commit(unittest.TestCase):
    def core(self, replies):
        core = commands.WorldBuilderCommands()
        core.sent = []
        core._backend_call = lambda command, params: core.sent.append((command, params)) or {"results": replies}
        return core

    def test_mesh_and_objects_go_as_one_atomic_undo_step(self):
        core = self.core([{"ok": True, "result": {}}, {"ok": True, "result": {"bsp": 1}}])
        self.assertEqual(core._wb_commit("a.json", "b.ZEN", origin={"seed": 1}), {"geometry": {"bsp": 1}})
        command, params = core.sent[0]
        self.assertEqual((command, params["atomic"], params["single_undo"]), ("batch", True, True))
        self.assertEqual([c["command"] for c in params["commands"]], ["changeset_apply", "replace_world_geometry"])

    def test_failure_inside_the_batch_is_an_error(self):
        core = self.core([{"ok": True, "result": {}}, {"ok": False, "error": {"code": "x_failed", "message": "powód"}}])
        with self.assertRaises(ZbError) as caught:
            core._wb_commit("a.json", "b.ZEN")
        self.assertEqual(caught.exception.code, "x_failed")


class Recovery(unittest.TestCase):
    def test_both_working_files_of_one_entry_survive_recovery(self):
        """Regresja: zestaw zmian i siatka trafiały pod tę samą nazwę, więc drugi plik nadpisywał pierwszy."""
        from zenbridge import sessionlog
        from zenbridge.core import Core
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            session = work / "session"
            log = sessionlog.SessionLog(session, {"source": "x.ZEN"})
            (session / "base.ZEN").write_text("świat", encoding="utf-8")
            changes, mesh = session / "geometry-changeset-2.ZEN", session / "geometry-lit-2.ZEN"
            changes.write_text("zmiany", encoding="utf-8")
            mesh.write_text("siatka", encoding="utf-8")
            log.append(("__wb_apply__", {"changeset": str(changes), "source": str(mesh), "origin": {"spec": {"seed": 4}}}))
            core = Core(SimpleNamespace(work_dir=folder, root=work, game_dir=work), SimpleNamespace(running=False), SimpleNamespace(running=False))
            seen = {}

            def opened(path, discard=False):
                core._session, core._revisions, core._next_revision = "s", [1], 2
                core._log = sessionlog.SessionLog(session, {"source": path})
                return {}

            def commit(changeset, source, origin=None):
                seen.update(changeset=Path(changeset).read_text(encoding="utf-8"), source=Path(source).read_text(encoding="utf-8"))
            core.open_world, core._wb_commit = opened, commit
            self.assertEqual(core.recover_session()["restored_changes"], 1)
            self.assertEqual(seen, {"changeset": "zmiany", "source": "siatka"})
            self.assertEqual(core._wb_applied[core.revision], {"spec": {"seed": 4}})


class Library(unittest.TestCase):
    def test_query_lists_reads_and_refuses(self):
        with tempfile.TemporaryDirectory() as folder:
            core = commands.WorldBuilderCommands()
            core.config = SimpleNamespace(work_dir=folder)
            self.assertEqual(core.library_query()["entries"], [])
            data = {"geometry": {"ground": 1, "openings": 2, "materials_top": [{"name": "GRASS", "area_m2": 5}]}, "nature": {}, "rooms": {"count": 1}, "waynet": {}}
            (core._library() / "W-1.json").write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(core.library_query(entry="W-1", material="grass")["material"]["area_m2"], 5)
            self.assertEqual(core.library_query(entry="W-1", section="rooms")["rooms"], {"count": 1})
            for arguments, code in (({"entry": "../W-1"}, "library_entry_not_found"), ({"entry": "W-1", "section": "x"}, "invalid_params"), ({"entry": "W-1", "material": "x"}, "material_not_in_library")):
                with self.assertRaises(ZbError) as caught:
                    core.library_query(**arguments)
                self.assertEqual(caught.exception.code, code)


    def test_compare_puts_the_same_measures_side_by_side(self):
        with tempfile.TemporaryDirectory() as folder:
            core = commands.WorldBuilderCommands()
            core.config = SimpleNamespace(work_dir=folder)
            for name, eave in (("A", {"p25": 1, "p50": 2, "p75": 3, "n": 9}), ("B", None)):
                (core._library() / f"{name}.json").write_text(json.dumps({"geometry": {"polygons": 7}, "architecture": {"houses": 4, "eave": eave}}), encoding="utf-8")
            table = core.library_compare(["A", "B"])["measures"]
            self.assertEqual((table["polygons"], table["eave"], table["waypoints"]), ({"A": 7, "B": 7}, {"A": [1, 2, 3], "B": None}, {"A": None, "B": None}))
            with self.assertRaises(ZbError) as caught:
                core.library_query(entry="A", section="rooms")
            self.assertEqual(caught.exception.code, "section_not_in_entry")
            for bad, code in ((["A"], "invalid_params"), (["A", "A"], "invalid_params"), (["A", "C"], "library_entry_not_found")):
                with self.assertRaises(ZbError) as caught:
                    core.library_compare(bad)
                self.assertEqual(caught.exception.code, code)

    def test_architecture_reads_a_house_from_the_outside(self):
        """Dom z generatora zapisany do OBJ: analizator odnajduje jego okap, spadek dachu, rodzinę materiałów i szerokość przęsła."""
        from zenbridge.worldbuilder import architecture, cottage, facade, mesh
        style = facade.styled({"step": "STEP", "floor": "FLOOR", "inner": "INNER", "ceiling": "CEIL"}, "harbour")
        house, info = cottage.cottage("H", "cottage", 2, style)
        world = mesh.Mesh()
        inner = {"FLOOR", "INNER", "CEIL"}
        world.faces = [(f"S:H0A_{m}" if m in inner else m, p, uv) for m, p, uv in house.faces]
        world.poly("NW_NATURE_GRASS_01", [(-3000, 0, -3000), (3000, 0, -3000), (3000, 0, 3000), (-3000, 0, 3000)], (0, 1, 0))
        with tempfile.TemporaryDirectory() as folder:
            world.write_obj(Path(folder) / "w.obj")
            found = architecture.survey(Path(folder) / "w.obj")
        things = [{"type": "zCVob", "position": [0, 60, 100], "visual": "CHAIR.ASC"}, {"type": "zCVob", "position": [info["size"][0] / 2 + 200, 20, 0], "visual": "BARREL.3DS"},
                  {"type": "zCVobLight", "position": [0, 200, 0], "visual": None}]
        out = architecture.summary(found, things, [["H0A"], [], ["H0A"]])
        self.assertEqual((out["houses"], out["sectors"], out["main_roof"]), (1, 1, [("NW_CITY_ROOF_01", 1)]))
        self.assertAlmostEqual(out["roof_slope"]["p50"], 31, delta=3)
        self.assertEqual((out["details"]["per_house_outside"]["p50"], out["details"]["lights_per_room"]["p50"], out["details"]["yard_models"]), (1, 1, [("BARREL", 1)]))


if __name__ == "__main__":
    unittest.main()
