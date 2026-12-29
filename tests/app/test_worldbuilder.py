"""Polecenia WorldBuildera bez gry i bez zasobów: atrapa modeli, prawdziwy generator i atrapa backendu dla zastosowania planu.

  python tests/app/test_worldbuilder.py
"""
import copy
import json
import math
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
from zenbridge.worldbuilder import commands, island, playtest, rules  # noqa: E402


class FakeModels:
    """Każdy model to prostopadłościan z punktem użycia z przodu."""

    def get(self, visual):
        return {"min": [-45.0, 0.0, -30.0], "max": [45.0, 80.0, 30.0], "stand": [(0.0, -78.0)] if visual.endswith((".ASC", ".MDS")) else []}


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

    def test_remake_tells_kept_repainted_moved_and_new_apart(self):
        """Dziesięć pól gruntu: zostaje, zostaje inaczej pocięte, przemalowane, z przesuniętym rogiem i jedno usunięte; do tego nowy budynek z dala od starej siatki."""
        from zenbridge.worldbuilder import mesh, remake
        square = lambda x, h=0.0: [(x, 0, 0), (x + 1000, 0, 0), (x + 1000, h, 1000), (x, 0, 1000)]  # noqa: E731
        base, made = mesh.Mesh(), mesh.Mesh()
        for k in range(10):
            base.poly("GRASS", square(1000 * k), (0, 1, 0))
        for k in range(5):
            made.poly("GRASS", square(1000 * k), (0, 1, 0))
        a = square(5000)
        made.poly("GRASS", [a[0], a[1], a[2]], (0, 1, 0))
        made.poly("GRASS", [a[0], a[2], a[3]], (0, 1, 0))
        made.poly("ROAD", square(6000), (0, 1, 0))
        made.poly("GRASS", square(7000), (0, 1, 0), uv=[(0, 0), (9, 0), (9, 9), (0, 9)])
        made.poly("GRASS", [a for a in square(8000, 300)[:3]], (0, 1, 0))
        made.poly("WALL", [(0, 0, 9000), (1000, 0, 9000), (1000, 1000, 9000), (0, 1000, 9000)], (0, 0, -1))
        with tempfile.TemporaryDirectory() as folder:
            base.write_obj(Path(folder) / "a.obj")
            made.write_obj(Path(folder) / "b.obj")
            out = remake.compare(Path(folder) / "a.obj", Path(folder) / "b.obj")
        area = out["world_m2"]
        self.assertEqual([round(out[k] * area / 100) for k in ("kept_share", "repainted_share", "remapped_share", "new_share")], [6, 1, 1, 1])
        self.assertTrue(0 < out["stitched_share"] * area < 100)
        self.assertEqual((out["repainted"], out["new_materials"], out["removed_m2"]), ([["GRASS", "ROAD", 100]], ["WALL"], 200))
        thing = lambda name, x: {"type": "zCVob", "name": name, "visual": "A.3DS", "position": [x, 0, 0]}  # noqa: E731
        moved = remake.objects([thing("A", 0), thing("B", 0), thing("C", 0)], [thing("A", 5), thing("B", 500), thing("D", 0)])
        self.assertEqual([moved[k] for k in ("kept", "moved", "added", "removed_types")], [1, 1, 1, [("zCVob", 1)]])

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
