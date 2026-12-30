"""Polecenia WorldBuildera bez gry i bez zasobów: atrapa modeli, prawdziwy generator i atrapa backendu dla zastosowania planu.

  python tests/app/test_worldbuilder.py
"""
import copy
import json
import math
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
from zenbridge.worldbuilder import assets, loot, commands, island, playtest, rules  # noqa: E402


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
        self.assertEqual((spec["houses"], spec["features"]), (7, ["port", "crypt", "cave", "ruin"]))
        for bad in (None, [], {}, {"type": "zamek"}, {"type": "island"}, {"type": "island", "seed": True}, {"type": "island", "seed": 1.5}, {"type": "island", "seed": 1, "radius": float("nan")},
                    {"type": "island", "seed": 1, "houses": 0}, {"type": "island", "seed": 1, "features": ["port", "port"]}, {"type": "island", "seed": 1, "x": 1}):
            with self.assertRaises(ZbError) as caught:
                commands.check_spec(bad)
            self.assertEqual(caught.exception.code, "invalid_spec", bad)

    def test_components(self):
        self.assertEqual(commands.components("abcd", [("a", "b"), ("b", "c")]), [3, 1])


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
        picks = sum(op["properties"]["contents"].count(loot.PICK) for op in chests if not op["properties"].get("locked"))
        self.assertGreater(picks, 0)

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
            "fog_beyond_world": lambda p: first(p, "zCZoneZFogDefault")["properties"].update(range_center=14000.0),
        }
        self.assertEqual(set(cases), set(rules.RULES))  # nowa reguła bez testu nie przejdzie
        for code, damage in cases.items():
            self.assertIn(code, broken(damage))
        self.assertIn("portal_pair", broken(underscore))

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

        def engine(blocked):
            def call(command, params):
                if command == "engine_hero_teleport" or command == "engine_hero_walk" and params["position"] != blocked:
                    state["pos"] = list(params["position"])
                return {"pos": state["pos"]}
            return call
        clock, sleep = lambda: state["t"], lambda s: state.update(t=state["t"] + s)
        goal = playtest.goals(self.plan)[:1]
        self.assertTrue(playtest.run(engine(None), self.plan, goal, clock, sleep)["ok"])
        last = list(self.plan.points[goal[0]])
        failed = playtest.run(engine(last), self.plan, goal, clock, sleep)
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["results"][0]["failed"]["waypoint"], goal[0])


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
