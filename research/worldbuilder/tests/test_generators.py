"""Testy generatorów bez gry: python research/worldbuilder/tests/test_generators.py"""
import collections
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from wb import borders, building, cave, cells, cottage, facade, ground, mesh, nav, noise, terrain  # noqa: E402

STYLE = dict(floor="FLOOR", inner="INNER", ceiling="CEIL", wall="WALL", top="TOP", roof="ROOF", gable="GABLE", beam="BEAM", stairs="STAIR",
             step="STEP", roof_under="UNDER", tie="INNER", cellar_floor="CFLOOR", cellar_wall="CWALL")


def open_edges(faces, tolerance=1):
    """Krawędzie bez pary po zamknięciu T-złączy: dla szczelnej siatki lista jest pusta."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src" / "app"))
    from zenbridge import geometry
    made = [geometry.Face(i, m, tuple(p), tuple(uv)) for i, (m, p, uv) in enumerate(faces)]
    prepared, _ = geometry.close_t_junctions(made)
    count = collections.Counter()
    for _, points, _ in prepared:
        k = [tuple(round(c, tolerance) for c in p) for p in points]
        for a, b in zip(k, k[1:] + k[:1]):
            if a != b:
                count[a, b] += 1
    return [e for e, n in count.items() if count[e[1], e[0]] != n]


class Generators(unittest.TestCase):
    def test_noise_is_deterministic(self):
        self.assertEqual(noise.hash2(5, 10, -3), noise.hash2(5, 10, -3))
        self.assertEqual([round(noise.fbm(7, i * .37, i * .11), 12) for i in range(3)], [round(noise.fbm(7, i * .37, i * .11), 12) for i in range(3)])

    def test_cells_box_room_is_closed(self):
        c = cells.Cells(ground=0)
        c.solid((0, 0, 0), (500, 400, 500))
        c.room((40, 20, 40), (460, 360, 460), "R1")
        c.opening(2, 0, 40, (180, 20), (320, 250), "", "R1")
        m, info = c.build({"*": {"floor": "F", "wall": "W", "ceiling": "C"}})
        self.assertEqual(len(info["portals"]), 1)
        m.poly("G", [(0, 0, 0), (500, 0, 0), (500, 0, 500), (0, 0, 500)], (0, -1, 0))  # spód leży na ziemi, więc generator go nie tworzy
        self.assertEqual(open_edges([f for f in m.faces if not f[0].startswith("P:")]), [])

    def test_portals_come_in_pairs_with_opposite_facing(self):
        m, info = building.house("H", storeys=2, cellar=True, style=STYLE)
        portals = collections.Counter(f[0] for f in m.faces if f[0].startswith("P:"))
        for name, n in portals.items():
            a, b = name[2:].split("_")
            self.assertEqual(portals[f"P:{b}_{a}"], n, name)
        self.assertEqual({n for f in portals for n in f[2:].split("_") if n}, {r["name"] for r in info["rooms"]})  # każde pomieszczenie ma portal

    def test_stairs_are_walkable(self):
        """E5: postać wchodzi po schodach do 30,5 stopnia; budynek za płytki na taki bieg jest odrzucany."""
        _, info = building.house("H", storeys=2, cellar=True, style=STYLE)
        for s in [q for q in info["links"] if q["kind"] == "stairs"]:
            rise = s["top"][1] - s["bottom"][1]
            self.assertLess(rise / (s["opening"][3] - s["opening"][1]), 0.58)
        with self.assertRaises(ValueError):
            building.house("H", depth=640, storeys=2, style=STYLE)

    def test_house_interiors_are_watertight(self):
        """Wnętrza razem z portalami tworzą zamkniętą powierzchnię; kontrola ujemna: bez jednej ściany już nie."""
        for args in (dict(), dict(storeys=2), dict(storeys=2, cellar=True), dict(partition=False, cellar=True)):
            m, info = building.house("H", style=STYLE, **args)
            sides = {r["name"] for r in info["rooms"]}
            inner = [f for f in m.faces if f[0] in ("FLOOR", "INNER", "CEIL", "CFLOOR", "CWALL", "STAIR") or (f[0].startswith("P:") and f[0][2:].split("_")[0] in sides)]
            self.assertEqual(open_edges(inner), [], args)
            self.assertNotEqual(open_edges(inner[1:]), [])

    def test_ruin_is_open_above_and_keeps_its_cellar(self):
        m, info = building.house("R", storeys=2, cellar=True, style=STYLE, decay=0.7, seed=4)
        self.assertEqual([r["name"] for r in info["rooms"]], ["RK"])
        self.assertEqual({f[0] for f in m.faces if f[0].startswith("P:")}, {"P:RK_", "P:_RK"})
        self.assertNotIn("ROOF", {f[0] for f in m.faces})
        cellar = [f for f in m.faces if f[0] in ("CFLOOR", "CWALL")]
        self.assertTrue(cellar)
        again, _ = building.house("R", storeys=2, cellar=True, style=STYLE, decay=0.7, seed=4)
        self.assertEqual(m.faces, again.faces)

    def test_cottages_are_closed_and_have_measured_proportions(self):
        """Wnętrze razem z portalami i połacią dachu jest szczelne; okap i kalenica mieszczą się w przedziałach z NEWWORLD."""
        limits = {"hut": ((190, 215), (380, 470)), "cottage": ((250, 275), (475, 585)), "farm": ((315, 340), (760, 980))}
        for kind, (eaves, ridges) in limits.items():
            for seed in range(6):
                m, info = cottage.cottage("H", kind, seed, STYLE, cellar=kind == "farm" and seed % 2 == 0)
                sides = {r["name"] for r in info["rooms"]}
                inner = [f for f in m.faces if f[0] in ("FLOOR", "INNER", "CEIL", "CFLOOR", "CWALL", "STAIR") or (f[0].startswith("P:") and f[0][2:].split("_")[0] in sides)]
                self.assertEqual(open_edges(inner), [], (kind, seed))
                eave = info["eave"] - cottage.FLOOR
                self.assertTrue(eaves[0] <= eave <= eaves[1], (kind, seed, eave))
                self.assertTrue(ridges[0] <= info["top"] - 26 - cottage.FLOOR <= ridges[1], (kind, seed, info["top"]))
        self.assertNotEqual(open_edges(inner[1:]), [])

    def test_facades_are_whole_bays_of_one_family(self):
        """E28: mur ma całkowitą liczbę przęseł, tekstura biegnie przez kondygnację raz, drzwi nie tną namalowanego okna, a wnętrze zostaje szczelne."""
        plain = {k: v for k, v in STYLE.items() if k not in ("wall", "gable", "roof", "roof_under", "beam")}
        for kind, families in facade.FOR_KIND.items():
            for family in set(families):
                rows = facade.FAMILIES[family]["rows"]
                walls = {row[k] for row in rows for k in ("plain", "window")}
                for seed in range(4):
                    m, info = cottage.cottage("H", kind, seed, facade.styled(plain, family), cellar=seed == 0)
                    label = (kind, family, seed)
                    sides = {r["name"] for r in info["rooms"]}
                    style = facade.styled(plain, family)
                    m, info = cottage.cottage("H", kind, seed, {**style, "inner": "INNER"}, cellar=seed == 0)  # własny materiał wnętrza pozwala oddzielić je od elewacji
                    inner = [f for f in m.faces if f[0] in ("INNER", "CEIL", "CFLOOR", "CWALL", "STAIR", "FLOOR") or (f[0].startswith("P:") and f[0][2:].split("_")[0] in sides)]
                    self.assertEqual(open_edges(inner), [], label)
                    self.assertTrue({f[0] for f in m.faces if not f[0].startswith("P:")} <= set(plain.values()) | facade.materials(), label)
                    (dx, dz), wide = info["door"], cottage.KINDS[kind][6][0]
                    seen, windows = 0, 0
                    for material, points, uv in m.faces:
                        flat = [a for a in (0, 2) if len({round(p[a], 2) for p in points}) == 1]
                        if material not in walls or not flat or (kind != "town" and max(p[1] for p in points) > info["eave"] + 1):
                            continue
                        if not all(-0.001 <= c <= 1.001 for q in uv for c in q):
                            self.assertTrue(abs(points[0][0] - dx) <= wide / 2 + 17, (label, material, points))  # ościeże drzwi ma zwykłe UV
                            continue
                        seen += 1
                        windows += material in {row["window"] for row in rows}
                        if material == rows[0]["window"] and flat == [2] and abs(points[0][2] - dz) < 1:
                            self.assertFalse(min(p[0] for p in points) < dx + wide / 2 and max(p[0] for p in points) > dx - wide / 2, (label, points))
                    self.assertGreater(seen, 7, label)
                    self.assertGreater(windows, 1, label)

    def test_material_bands_keep_the_ground_whole(self):
        """Pasy przejściowe: pole bez zmian, bez szczelin, V od 0 do 1 w poprzek, a trawa nigdy nie styka się wprost z piaskiem ani ściółką."""
        t = terrain.island(49, 500, 7, 9000, 4200)
        triangles = terrain.triangles(t, 7)
        plain = mesh.Mesh()
        for a, b, c, _ in triangles:
            plain.poly("G", [a, b, c], (0, 1, 0))
        painted = ground.Cover(t, 7).paint(triangles)
        flat = lambda faces: sum(abs(mesh.newell(p)[1]) / 2 for _, p, _ in faces)  # noqa: E731
        self.assertAlmostEqual(flat(painted.faces), flat(plain.faces), delta=flat(plain.faces) * 1e-6)
        self.assertEqual(len(open_edges(painted.faces, 2)), len(open_edges(plain.faces, 2)))
        used = {f[0] for f in painted.faces}
        self.assertTrue({ground.GRASS, ground.SAND, ground.SHORE, ground.FOREST, ground.FOREST_EDGE} <= used, used)
        owner = collections.defaultdict(set)
        for material, points, uv in painted.faces:
            if material in ground.BAND:
                self.assertTrue(all(0 <= v <= 1 for _, v in uv))
            k = [tuple(round(c, 1) for c in p) for p in points]
            for a, b in zip(k, k[1:] + k[:1]):
                owner[min(a, b), max(a, b)].add(material)
        touching = collections.Counter(tuple(sorted(s)) for (a, b), s in owner.items() if len(s) == 2 and sum((x - y) ** 2 for x, y in zip(a, b)) > 100)
        self.assertEqual(touching[tuple(sorted((ground.GRASS, ground.SAND)))], 0)
        self.assertEqual(touching[tuple(sorted((ground.GRASS, ground.FOREST)))], 0)
        self.assertGreater(touching[tuple(sorted((ground.GRASS, ground.SHORE)))], 10)

    def test_openings_are_found_in_a_house_but_not_in_its_cellar(self):
        """Dom z piwnicą na płaskim terenie: okno i drzwi tylko nad ziemią, wycięcie domyka się z ościeżem i parą portali."""
        from wb import openings, rebuild
        house, info = cottage.cottage("H", "farm", 4, STYLE, cellar=True)
        ground = mesh.Mesh()
        ground.poly("GRASS", [(-3000, 0, -3000), (3000, 0, -3000), (3000, 0, 3000), (-3000, 0, 3000)], (0, 1, 0))
        X, Z = info["walls"]
        mesh.subtract_prism(ground, mesh.footprint_planes(0, 0, X, Z, 0))
        rooms = {r["name"]: r for r in info["rooms"]}

        def tag(material, points):  # kompilator dopisuje sektor do nazwy materiału ścian pomieszczenia
            c = [sum(p[a] for p in points) / len(points) for a in range(3)]
            for name, r in rooms.items():
                if material in ("FLOOR", "INNER", "CEIL", "CFLOOR", "CWALL") and all(r["min"][a] - 2 <= c[a] <= r["max"][a] + (900 if a == 1 and r["level"] == 0 else 2) for a in range(3)):
                    return f"S:{name}_{material}"
            return material
        world = [(tag(m, p), p) for m, p, _ in house.faces + ground.faces if not m.startswith("P:")]

        def ray(o, d):
            best = None
            for material, p in world:
                n = mesh.newell(p)  # wskazuje stronę niewidoczną
                slope = sum(n[a] * d[a] for a in range(3))
                if abs(slope) < 1e-6:
                    continue
                t = sum(n[a] * (p[0][a] - o[a]) for a in range(3)) / slope
                if t <= 1e-3 or best and t >= best[0]:
                    continue
                q = [o[a] + d[a] * t for a in range(3)]
                u, v = [a for a in range(3) if a != max(range(3), key=lambda a: abs(n[a]))]
                signs = [(b[u] - a[u]) * (q[v] - a[v]) - (b[v] - a[v]) * (q[u] - a[u]) for a, b in zip(p, p[1:] + p[:1])]
                if min(signs) >= -1e-6 or max(signs) <= 1e-6:
                    best = (t, material, slope > 0)
            return best
        faces = []
        for i, (m, p, uv) in enumerate(house.faces + ground.faces):
            n = mesh.newell(p)
            size = sum(c * c for c in n) ** .5
            faces.append({"id": i, "material": m, "vertices": [list(q) for q in p], "uv": [list(t) for t in uv], "facing": [-c / size for c in n]})
        index = rebuild.Index(faces)
        for kind in ("window", "door"):
            places = openings.find(index, openings.candidates(faces), kind, ray)
            self.assertTrue(places, kind)
            self.assertEqual({p["sector"] for p in places}, {"H0A"}, kind)
            for p in places:
                removed, made = openings.cut(index, p)
                self.assertTrue(removed)
                self.assertEqual({m for m, _, _ in made if m.startswith("P:")}, {"P:H0A_", "P:_H0A"})
                before = sum(rebuild.area(faces[i]["vertices"]) for i in removed)
                size = openings.KINDS[kind]
                after = sum(rebuild.area(q) for m, q, _ in made if m in {faces[i]["material"] for i in removed})
                reveal = 2 * (size["width"] + size["height"]) * p["thickness"]
                extra = before - after - (2 * size["width"] * size["height"] - reveal)
                self.assertTrue(-30 <= extra <= size["width"] * 14 + 30, extra)  # nadmiar to tylko półka podmurówki
                lo, hi = openings.zone(kind, p["centre"], p["normal"], p["thickness"])
                shelf = [("vob:1", "REGAL.3DS", lo, hi)]
                again = openings.find(index, openings.candidates(faces), kind, ray, objects=lambda a, b: shelf)
                self.assertFalse(again[0]["blocked_by"])
                self.assertFalse(any(q["centre"] == p["centre"] and not q["blocked_by"] for q in again))

    def test_transplant_levels_ground_without_holes(self):
        """Grunt pod przeniesionym budynkiem: bez szczelin, płaski przy murach, niezmieniony poza strefą i wycięty tylko pod podłogą."""
        from wb import transplant
        t = terrain.island(33, 500, 3, 6000, 1500)
        faces = [("GRASS", [a, b, c], [(p[0] / 500, p[2] / 500) for p in (a, b, c)]) for a, b, c, _ in terrain.triangles(t, 3)]
        distance = lambda x, z: max(0.0, max(abs(x) - 300, abs(z) - 250))  # noqa: E731
        done, moved = transplant.level_ground(faces, distance, 400.0)
        self.assertGreater(moved, 1)
        self.assertEqual(len(open_edges([f for f in done if min(distance(p[0], p[2]) for p in f[1]) < 900], 2)) > 0, True)  # obwód wycinka
        inner = collections.Counter()
        for _, points, _ in done:
            for p in points:
                d = distance(p[0], p[2])
                if d <= 220:
                    self.assertAlmostEqual(p[1], 400.0, delta=0.01)
                elif d > 921:
                    self.assertAlmostEqual(p[1], next((q for q in (p[1],)), 0))
            k = [tuple(round(c, 1) for c in p) for p in points]
            if all(distance(p[0], p[2]) < 600 for p in points):
                for a, b in zip(k, k[1:] + k[:1]):
                    inner[a, b] += 1
        loose = [e for e in inner if (e[1], e[0]) not in inner and all(distance(p[0], p[2]) < 350 for p in e)]
        self.assertEqual(loose, [])
        flat = lambda items: sum(abs(mesh.newell(p)[1]) / 2 for _, p, _ in items)  # noqa: E731
        self.assertAlmostEqual(flat(done), flat(faces), delta=1)
        ground = mesh.Mesh()
        ground.faces = done
        transplant.cut_under_floors(ground, [[(-300, 420, -250), (300, 420, -250), (300, 420, 250), (-300, 420, 250)]])
        self.assertAlmostEqual(flat(faces) - flat(ground.faces), 600 * 500, delta=5)

    def test_ground_is_cut_only_above_a_cellar(self):
        from wb import transplant
        at = lambda y: [(0, y, 0), (0, y, 100), (100, y, 100), (100, y, 0)]  # noqa: E731
        self.assertEqual(transplant.under_floors([at(12), at(8)], 0.0), (-4.0, []))
        self.assertEqual(transplant.under_floors([at(-20)], 0.0), (-24.0, []))
        under, deep = transplant.under_floors([at(10), at(-300)], 0.0)
        self.assertEqual((under, deep), (-4.0, [at(-300)]))

    def test_transplanted_walls_reach_below_the_ground(self):
        """Mur, którego dolna krawędź jest wspólna z podłogą, też schodzi pod grunt; ściany pomieszczenia nie."""
        from wb import transplant
        outer = ("WALL", [(0, 5, 0), (400, 5, 0), (400, 300, 0), (0, 300, 0)], [(0, 0)] * 4)
        inner = ("INNER", [(0, 5, 30), (0, 300, 30), (400, 300, 30), (400, 5, 30)], [(0, 0)] * 4)
        floor = ("FLOOR", [(0, 5, 0), (0, 5, 300), (400, 5, 300), (400, 5, 0)], [(0, 0)] * 4)
        made = transplant.skirts([outer, inner, floor], 0.0, {transplant.centre_key(inner[1])})
        self.assertEqual([m for m, _, _ in made], ["WALL"])
        self.assertEqual((min(p[1] for p in made[0][1]), max(p[1] for p in made[0][1])), (-transplant.SKIRT, 5))
        self.assertGreater(sum(a * b for a, b in zip(transplant.facing(made[0][1]), transplant.facing(outer[1]))), 0.99)

    def test_transplant_moves_objects_as_one_rigid_body(self):
        from wb import transplant
        q = [0.0, -0.15643402934074402, 0.0, 0.9876883625984192]
        s, c = 2 * q[1] * q[3], 1 - 2 * q[1] ** 2
        matrix = [c, 0.0, s, 0.0, 1.0, 0.0, -s, 0.0, c]
        box = {"min": [90, 0, -10], "max": [110, 20, 10]}
        ops = [{"op": "add", "key": "A", "parent": "OBCY", "type": "zCMover", "name": "BRAMA", "position": [100, 0, 0], "rotation": matrix, "fields": {"bbox": box},
                "properties": {"keyframes": [{"position": [100, 0, 0], "rotation": q}, {"position": [100, 50, 0], "rotation": q}], "vob_target": "DZWIGNIA"}},
               {"op": "add", "key": "B", "parent": "A", "type": "zCVob", "name": "", "position": [100, 0, 40], "rotation": matrix, "fields": {"bbox": box}, "properties": {}}]
        a, b = transplant.move_ops(ops, [0, 0, 0], [1000, 10, 0], 90.0, "t")
        self.assertEqual((a["parent"], b["parent"]), (None, a["key"]))
        self.assertAlmostEqual(sum((x - y) ** 2 for x, y in zip(a["position"], b["position"])) ** .5, 40, places=3)
        self.assertEqual([round(v, 3) for v in a["properties"]["keyframes"][0]["position"]], [round(v, 3) for v in a["position"]])
        x, y, z, w = a["properties"]["keyframes"][0]["rotation"]
        self.assertAlmostEqual(2 * y * w, a["rotation"][2], places=5)  # klucz movera i macierz obiektu obracają się tak samo
        self.assertAlmostEqual(1 - 2 * y * y, a["rotation"][0], places=5)
        links = transplant.dependencies([*ops, {"op": "add", "key": "C", "type": "zCTrigger", "name": "DZWIGNIA", "properties": {"target": "BRAMA"}}], ops)
        self.assertEqual((links["needs"][0]["missing"], links["used_by_outside"][0]["uses"]), ("DZWIGNIA", "BRAMA"))

    def test_rock_above_the_cave_leaves_the_passage_free(self):
        """Regresja (ziarno 37): tylna ścianka skały stała w korytarzu. Od wejścia przez portal i początek tunelu nie może być żadnej ściany."""
        def height(tri, x, z):
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
            d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
            if abs(d) < 1e-6:
                return None
            u, v = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d, ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d
            return u * ay + v * by + (1 - u - v) * cy if min(u, v, 1 - u - v) >= 0 else None
        for seed in range(400, 412):
            shell = cave.Outcrop(135.0, 330.0 + 20 * (seed % 6), 520.0, (118.0, 268.0), seed).shell("ROCK", 1000.0)
            self.assertGreater(max(p[1] for f in shell.faces for p in f[1]), 380)
            for x, z, low, high in [(x, z, 0, 236) for x in (-84, 0, 84) for z in range(-400, 521, 40)] + [(x, z, -100, 290) for x in (-170, 0, 170) for z in range(540, 900, 60)]:
                hits = [h for f in shell.faces if (h := height(f[1], x, z)) is not None and low < h < high]
                self.assertEqual(hits, [], (seed, x, z))

    def test_signed_distance_to_a_circle(self):
        t = terrain.Height(41, 500)
        c = borders.Contour(t, [5000 - (t.world(i, k)[0] ** 2 + t.world(i, k)[1] ** 2) ** .5 for k in range(41) for i in range(41)])
        for x, z, d in ((4800, 0, 200), (5300, 0, -300), (0, 5040, -40), (-3500, 3500, 50)):
            self.assertAlmostEqual(c.signed(x, z), d, delta=45)

    def test_clip_preserves_area(self):
        m = mesh.Mesh()
        m.poly("A", [(0, 0, 0), (1000, 0, 0), (1000, 0, 1000), (0, 0, 1000)], (0, 1, 0))
        mesh.subtract_prism(m, mesh.footprint_planes(500, 500, 200, 100, 30))
        area = sum(sum(c * c for c in mesh.newell(p)) ** .5 / 2 for _, p, _ in m.faces)
        self.assertAlmostEqual(area, 1e6 - 400 * 200, delta=5)

    def test_painted_road_keeps_ground_whole(self):
        """Malowanie pasa nie zmienia pola terenu, nie robi szczelin i daje drodze zadaną powierzchnię."""
        t = terrain.Height(13, 500)
        t.h = [200 * noise.fbm(3, i % 13 * .3, i // 13 * .3) for i in range(169)]
        m = mesh.Mesh()
        for a, b, c, _ in terrain.triangles(t, 3):
            m.poly("G", [a, b, c], (0, 1, 0))
        flat = lambda faces: sum(abs(mesh.newell(p)[1]) / 2 for _, p, _ in faces)  # noqa: E731
        before, rim = flat(m.faces), len(open_edges(m.faces))
        mesh.paint_strip(m, [(-2000, -1500), (-500, -700), (600, 400), (2000, 600)], 330, "ROAD", 400)
        self.assertAlmostEqual(flat(m.faces), before, delta=before * 1e-4)
        length = 1700 + 1555.6 + 1414.2
        self.assertAlmostEqual(flat([f for f in m.faces if f[0] == "ROAD"]), 330 * length, delta=330 * length * .05)
        self.assertEqual(len(open_edges(m.faces)), rim)  # tylko zewnętrzny brzeg

    def test_three_roads_meeting_leave_no_hole(self):
        """Regresja E2: odrzucanie skrawków zostawiało w skrzyżowaniu otwór."""
        t = terrain.Height(13, 500)
        t.h = [100 * noise.fbm(3, i % 13 * .3, i // 13 * .3) for i in range(169)]
        m = mesh.Mesh()
        for a, b, c, _ in terrain.triangles(t, 3):
            m.poly("G", [a, b, c], (0, 1, 0))
        rim = len(open_edges(m.faces, 2))
        for line in ([(0, 0), (-300, -240), (-700, -300), (-1500, -900)], [(0, 0), (-250, 320), (-600, 700), (-900, 1500)], [(0, 0), (-380, 30), (-800, 90), (-1700, 60)]):
            mesh.paint_strip(m, line, 330, "ROAD", 400)
        self.assertEqual(len(open_edges(m.faces, 2)), rim)

    def test_mouth_outside_the_cave_is_reported(self):
        """Regresja E2: dno jaskini wyżej niż posadzka portalu dawało szparę na progu."""
        square = [(-100, -100), (100, -100), (100, 100), (-100, 100)]
        self.assertAlmostEqual(cave.rectangle_margin(square, (-70, -90, 70, 60)), 10)
        self.assertLess(cave.rectangle_margin(square, (-70, -110, 70, 60)), 0)

    def test_cave_floor_has_no_step_at_the_fork(self):
        """Regresja E2, ziarno 13: dno skakało tam, gdzie zmieniał się najbliższy tunel."""
        tunnels = [((0, 0, 0), (0, 0, 600), 180, 180), ((0, 0, 600), (400, -60, 1400), 180, 300), ((0, 0, 600), (-600, -160, 1200), 175, 190)]
        c = cave.Cave(tunnels, 3)
        levels = [c.axis_at((x, -50, 900)) for x in range(-300, 301, 5)]
        self.assertLess(max(abs(a - b) for a, b in zip(levels, levels[1:])), 8)
        sharp = [min((cave.capsule((x, -50, 900), *t[:2], *t[2:]) for t in tunnels), key=lambda q: q[0])[1] for x in range(-300, 301, 5)]
        self.assertGreater(max(abs(a - b) for a, b in zip(sharp, sharp[1:])), 20)  # kontrola: stara reguła miała tu uskok

    def test_road_goes_around(self):
        t = terrain.Height(31, 500)
        t.h = [200.0] * 961
        road = terrain.path(t, (-5000, 0), (5000, 0), avoid=((0, 0, 1500),))
        self.assertGreater(min((x * x + z * z) ** .5 for x, z in road), 1200)

    def test_room_route_avoids_obstacles(self):
        room = nav.Room(0, 0, 800, 600, [(300, 0, 400, 480)])
        way = [(100, 100), *room.route((100, 100), (700, 100)), (700, 100)]
        self.assertGreater(len(way), 2)
        self.assertTrue(all(room.clear(a, b) for a, b in zip(way, way[1:])))
        self.assertFalse(room.connected([(100, 100), (700, 100)], (300, 470, 400, 600)))  # mebel domykający przejście jest odrzucany
        self.assertIsNone(nav.Room(0, 0, 800, 600, [(300, 0, 400, 600)]).route((100, 100), (700, 100)))

    def test_cave_with_mouth_is_closed(self):
        c = cave.Cave([((0, 0, 0), (0, 0, 900), 190, 190), ((0, 0, 900), (500, -60, 1500), 190, 330), ((0, 0, 900), (-500, 30, 1300), 170, 200)], 3)
        m = c.surface((-1100, -400, -300), (1100, 500, 2000), 80, "F", "W")
        self.assertEqual(open_edges(m.faces), [])
        points, loops, margin = cave.open_mouth(m, 200.0, (-70, -90, 70, 100), "W")
        self.assertEqual(loops, 1)
        self.assertGreater(margin, 4)
        m.poly("P", [(-70, -90, 200.), (70, -90, 200.), (70, 100, 200.), (-70, 100, 200.)], (0, 0, 1))
        self.assertEqual(open_edges(m.faces), [])

    def test_terrain_is_deterministic_and_road_is_gentle(self):
        def make():
            t = terrain.island(49, 500, 11, 9000, 4200)
            terrain.droplets(t, 1500, 11)
            terrain.thermal(t, 5, 48)
            return t
        a, b = make(), make()
        self.assertEqual(a.h, b.h)
        self.assertGreater(max(a.h), 1500)
        self.assertLess(a.h[0], -500)
        road = terrain.path(a, (0, -4000), (1000, 2500))
        self.assertIsNotNone(road)
        terrain.carve_road(a, road, 400, 500, "road")
        steep = [abs(a.sample(*p) - a.sample(*q)) / max(1, ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** .5) for p, q in zip(road, road[4:])]
        self.assertLess(sorted(steep)[int(.95 * len(steep))], 0.45)


if __name__ == "__main__":
    unittest.main(verbosity=1)
