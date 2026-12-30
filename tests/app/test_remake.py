"""library_remake: bilans powierzchni między światem a pierwowzorem na małych siatkach, których wynik można policzyć ręcznie."""
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "app"))
from zenbridge.worldbuilder import architecture, mesh, remake  # noqa: E402

UP = (0, 1, 0)
FLAT = lambda points: [(p[0] / 500, p[2] / 500) for p in points]  # noqa: E731
SQUARE = [(0, 0, 0), (1000, 0, 0), (1000, 0, 1000), (0, 0, 1000)]  # 100 m²
TRIANGLE = [(0, 0, 0), (1000, 0, 0), (0, 0, 1000)]  # 50 m²


def face(points, material="GRASS", uv=None, facing=UP):
    return material, points, facing, uv or FLAT(points)


class Remake(unittest.TestCase):
    def compare(self, base, made, tiles=False):
        """Porównanie z kontrolą obu bilansów: udziały muszą się sumować, a część wspólna być równa po obu stronach."""
        with tempfile.TemporaryDirectory() as folder:
            paths = []
            for name, faces in (("a", base), ("b", made)):
                m = mesh.Mesh()
                for material, points, facing, uv in faces:
                    m.poly(material, points, facing, uv=uv)
                paths.append(Path(folder) / f"{name}.obj")
                m.write_obj(paths[-1])
            where = {}
            out = remake.compare(*paths, where)
            self.assertAlmostEqual(sum(q[1] for q in where.values()) / 1e4, out["world_m2"], delta=0.05)  # kafle mają ten sam bilans co cały świat
            changed = sum(world for k, world in out["world_areas_m2"].items() if k != "kept")
            self.assertAlmostEqual(sum(q[0] for q in where.values()) / 1e4, changed, delta=0.05 + 0.002 * out["world_m2"])
            self.assertTrue(all(-1 <= q[0] <= q[1] + 1 for q in where.values()), where)
        world, old = out["world_areas_m2"], out["base_areas_m2"]
        self.assertAlmostEqual(sum(world.values()), out["world_m2"], delta=0.05)
        self.assertAlmostEqual(sum(old.values()), out["base_m2"], delta=0.05)
        self.assertAlmostEqual(sum(out[f"{k}_share"] for k in world), 1.0, delta=0.0005)
        self.assertAlmostEqual(sum(out["base_shares"].values()), 1.0, delta=0.0005)
        for k in remake.KINDS:
            self.assertAlmostEqual(world[k], old[k], delta=0.05)
        self.assertTrue(all(v >= -0.01 for v in (*world.values(), *old.values())), out)
        if tiles:
            return out["tiles"], {k: (round(a / 1e4, 1), round(b / 1e4, 1)) for k, (a, b) in where.items() if b > 1e3}
        return {k: round(v, 1) for k, v in {**world, "removed": old["removed"]}.items() if abs(v) >= 0.05}

    def test_identical_mesh_is_kept_whatever_the_order_of_corners_and_faces(self):
        base = [face(SQUARE), face([(p[0] + 1000, 0, p[2]) for p in TRIANGLE], "ROAD"), face([(0, 0, 0), (0, 0, 1000), (0, 500, 1000), (0, 500, 0)], "WALL", [(0, 1), (1, 1), (1, 0), (0, 0)], (1, 0, 0))]
        turned = [(m, p[1:] + p[:1], f, u[1:] + u[:1]) for m, p, f, u in reversed(base)]
        noisy = [(m, [(a + 0.2, b, c - 0.2) for a, b, c in p], f, u) for m, p, f, u in base]
        for made in (base, turned, noisy):
            self.assertEqual(self.compare(base, made), {"kept": 200.0})

    def test_swapped_uv_is_remapped_not_kept(self):
        """Audyt 2026-12-29: te same trzy pary UV przypisane innym wierzchołkom to inny obraz."""
        uv = [(0, 0), (1, 0), (0, 1)]
        for other in ([(1, 0), (0, 1), (0, 0)], [(0, 0), (0, 1), (1, 0)], [(0, 0), (2, 0), (0, 2)], [(0.5, 0), (1.5, 0), (0.5, 1)]):
            self.assertEqual(self.compare([face(TRIANGLE, uv=uv)], [face(TRIANGLE, uv=other)]), {"remapped": 50.0}, other)
        whole = [(u + 3, v - 2) for u, v in uv]  # przesunięcie o całe powtórzenia daje ten sam obraz
        self.assertEqual(self.compare([face(TRIANGLE, uv=uv)], [face(TRIANGLE, uv=whole)]), {"kept": 50.0})

    def test_enlarged_triangle_is_kept_only_where_it_covers_the_old_one(self):
        """Audyt 2026-12-29: trójkąt większy o 80% z tym samym środkiem był w całości „zachowany”."""
        c, k = (1000 / 3, 1000 / 3), math.sqrt(1.8)
        big = [(c[0] + (p[0] - c[0]) * k, 0, c[1] + (p[2] - c[1]) * k) for p in TRIANGLE]
        self.assertEqual(self.compare([face(TRIANGLE)], [face(big)]), {"kept": 50.0, "stitched": 40.0})
        self.assertEqual(self.compare([face(big)], [face(TRIANGLE)]), {"kept": 50.0, "removed": 40.0})
        self.assertEqual(self.compare([face(TRIANGLE, uv=[(0, 0), (1, 0), (0, 1)])], [face(big, uv=[(0, 0), (1, 0), (0, 1)])]), {"remapped": 50.0, "stitched": 40.0})  # rozciągnięta tekstura

    def test_deformed_triangle(self):
        raised = [(0, 0, 0), (1000, 0, 0), (0, 300, 1000)]
        out = self.compare([face(TRIANGLE)], [face(raised, uv=FLAT(TRIANGLE))])
        self.assertLess(out.get("kept", 0), 0.5)  # wspólna zostaje najwyżej krawędź w granicach tolerancji
        self.assertAlmostEqual(out["stitched"], 52.2, delta=0.5)
        sheared = [(0, 0, 0), (1000, 0, 0), (1000, 0, 1000)]  # to samo pole, inny kształt: wspólna jest połowa
        self.assertEqual(self.compare([face(TRIANGLE)], [face(sheared)]), {"kept": 25.0, "stitched": 25.0, "removed": 25.0})

    def test_other_triangulation_changes_nothing(self):
        a, b, c, d = SQUARE
        m = (400, 0, 300)
        for made in ([[a, b, c], [a, c, d]], [[a, b, d], [b, c, d]], [[a, b, m], [b, c, m], [c, d, m], [d, a, m]]):
            faces = [face(p) for p in made]
            self.assertEqual(self.compare([face(SQUARE)], faces), {"kept": 100.0})
            self.assertEqual(self.compare(faces, [face(SQUARE)]), {"kept": 100.0})
        self.assertEqual(self.compare([face([a, b, c]), face([a, c, d])], [face([a, b, d]), face([b, c, d])]), {"kept": 100.0})
        turned = [face([a, b, c], uv=[(p[2] / 500, p[0] / 500) for p in (a, b, c)]), face([a, c, d])]
        self.assertEqual(self.compare([face(SQUARE)], turned), {"kept": 50.0, "remapped": 50.0})

    def test_partial_cover_repaint_and_removal(self):
        moved = [(p[0] + 300, 0, p[2]) for p in SQUARE]
        self.assertEqual(self.compare([face(SQUARE)], [face(moved)]), {"kept": 70.0, "stitched": 30.0, "removed": 30.0})
        half = [(0, 0, 0), (500, 0, 0), (500, 0, 1000), (0, 0, 1000)]
        other = [(p[0] + 500, 0, p[2]) for p in half]
        self.assertEqual(self.compare([face(SQUARE)], [face(half), face(other, "ROAD")]), {"kept": 50.0, "repainted": 50.0})
        self.assertEqual(self.compare([face(SQUARE)], [face(half)]), {"kept": 50.0, "removed": 50.0})
        far = [(p[0] + 9000, 0, p[2]) for p in SQUARE]
        self.assertEqual(self.compare([face(SQUARE)], [face(SQUARE), face(far)]), {"kept": 100.0, "new": 100.0})

    def test_one_old_surface_is_never_counted_twice(self):
        self.assertEqual(self.compare([face(SQUARE)], [face(SQUARE), face(SQUARE)]), {"kept": 100.0, "stitched": 100.0})
        self.assertEqual(self.compare([face(SQUARE)], [face(SQUARE, "ROAD"), face(SQUARE)]), {"kept": 100.0, "stitched": 100.0})  # zachowana ma pierwszeństwo przed przemalowaną
        above = [(p[0], 40, p[2]) for p in SQUARE]
        self.assertEqual(self.compare([face(SQUARE)], [face(above)]), {"new": 100.0, "removed": 100.0})
        self.assertEqual(self.compare([face(SQUARE)], [face(SQUARE, facing=(0, -1, 0))]), {"stitched": 100.0, "removed": 100.0})  # druga strona ściany to inna ściana

    def test_huge_faces_are_compared_too(self):
        """Tafla morza: ogromne ściany wypadały wcześniej z indeksu i były naraz dodane i usunięte."""
        w = 90000
        sea = [(-w, 0, -w), (w, 0, -w), (w, 0, w), (-w, 0, w)]
        out = self.compare([face(sea, "SEA")], [face(sea[:3], "SEA"), face([sea[0], sea[2], sea[3]], "SEA")])
        self.assertEqual(out, {"kept": 3240000.0})

    def test_concave_face(self):
        shape = [(0, 0, 0), (1000, 0, 0), (1000, 0, 1000), (500, 0, 200), (0, 0, 1000)]
        self.assertEqual(self.compare([face(shape)], [face(shape[:1] + shape[3:]), face(shape[:4])]), {"kept": 60.0})
        self.assertEqual(self.compare([face(SQUARE)], [face(shape)]), {"kept": 60.0, "removed": 40.0})

    def test_random_recuts_on_slopes_keep_the_balance(self):
        """Dowolne cięcie nachylonej ściany zostawia ją zachowaną, a losowa zmiana części daje dokładnie jej pole."""
        rng = random.Random(7)
        for trial in range(25):
            slope, side = rng.uniform(-1.2, 1.2), rng.uniform(-1.2, 1.2)
            lift = lambda x, z: (x, slope * x + side * z, z)  # noqa: E731, B023
            x, z = rng.uniform(100, 900), rng.uniform(100, 900)
            corners = [(0, 0), (1000, 0), (1000, 1000), (0, 1000)]
            base = [face([lift(*p) for p in corners])]
            pieces = [[lift(x, z), lift(*a), lift(*b)] for a, b in zip(corners, corners[1:] + corners[:1])]
            whole = 100 * math.sqrt(1 + slope ** 2 + side ** 2)
            self.assertAlmostEqual(self.compare(base, [face(p) for p in pieces])["kept"], whole, delta=0.2)
            painted = 0.0005 * 1000 * z * math.sqrt(1 + slope ** 2 + side ** 2) / 10
            out = self.compare(base, [face(pieces[0], "ROAD"), *(face(p) for p in pieces[1:])])
            self.assertAlmostEqual(out["repainted"], painted, delta=0.2)
            self.assertAlmostEqual(out["kept"], whole - painted, delta=0.2)

    def turns(self, faces):
        """Ta sama siatka z wierzchołkami przestawionymi cyklicznie o 0, 1, 2, ... w każdej ścianie."""
        return [[(m, p[k % len(p):] + p[:k % len(p)], f, u[k % len(p):] + u[:k % len(p)]) for m, p, f, u in faces] for k in range(4)]

    def test_tiles_do_not_depend_on_the_first_corner(self):
        """Audyt 2026-12-30: obrót wierzchołków zmieniał jeden kafel częściowo przebudowany w nietknięty i przebudowany."""
        strip = lambda x0, x1, material="GRASS": face([(x0, 0, 0), (x1, 0, 0), (x1, 0, 4000), (x0, 0, 4000)], material)  # noqa: E731
        base = [strip(0, 2000), strip(2000, 4000)]
        for made in self.turns([strip(0, 2000), strip(2000, 4000, "ROAD")]):
            tiles, where = self.compare(base, made, tiles=True)
            self.assertEqual([tiles[k] for k in ("count", "untouched", "partly", "rebuilt")], [1, 0, 1, 0])
            self.assertEqual(where, {(0, 0): (800.0, 1600.0)})

    def test_one_face_over_many_tiles_with_negative_coordinates(self):
        big = [(-6000, 0, -5000), (6000, 0, -5000), (6000, 0, 3000), (-6000, 0, 3000)]
        old = [(-6000, 0, -5000), (-1000, 0, -5000), (-1000, 0, 3000), (-6000, 0, 3000)]  # dawna ściana pokrywa tylko lewą część nowej
        expected = {}
        for i, k in ((i, k) for i in range(-2, 2) for k in range(-2, 1)):
            over = lambda a0, a1, n: max(0, min(a1, 4000 * n + 4000) - max(a0, 4000 * n)) / 100  # noqa: E731, B023
            whole, kept = over(-6000, 6000, i) * over(-5000, 3000, k), over(-6000, -1000, i) * over(-5000, 3000, k)
            expected[i, k] = (whole - kept, whole)
        for made in (*self.turns([face(big)]), [face([big[0], big[1], big[2]]), face([big[0], big[2], big[3]])], [face([a, b, (700, 0, -900)]) for a, b in zip(big, big[1:] + big[:1])]):
            self.assertEqual(self.compare([face(old)], made, tiles=True)[1], expected)

    def test_vertical_walls_are_divided_between_tiles(self):
        wall = lambda x0, x1, y=1000: [(x0, 0, x0 / 2), (x1, 0, x1 / 2), (x1, y, x1 / 2), (x0, y, x0 / 2)]  # noqa: E731
        uv, facing, slant = [(0, 0), (1, 0), (1, 1), (0, 1)], (1, 0, -2), math.sqrt(1.25)
        made = [face(wall(-2000, 6000), "WALL", uv, facing)]
        expected = {(-1, -1): (200 * slant,) * 2, (0, 0): (400 * slant,) * 2, (1, 0): (200 * slant,) * 2}
        for turned in self.turns(made):
            where = self.compare([face(SQUARE)], turned, tiles=True)[1]
            self.assertEqual(set(where), set(expected))
            for tile, (changed, whole) in expected.items():
                self.assertAlmostEqual(where[tile][0], changed, delta=0.2)
                self.assertAlmostEqual(where[tile][1], whole, delta=0.2)
        edge = [(4000, 0, 0), (4000, 0, 4000), (4000, 1000, 4000), (4000, 1000, 0)]  # ściana dokładnie na granicy kafli należy w całości do jednego
        for turned in self.turns([face(edge, "WALL", uv, (1, 0, 0))]):
            self.assertEqual(self.compare([face(SQUARE)], turned, tiles=True)[1], {(1, 0): (400.0, 400.0)})

    def test_random_change_on_a_slope_lands_in_the_right_tiles(self):
        """Prostokąt zmieniony na pochyłej ścianie: pole w każdym kaflu policzone z samych przedziałów, niezależnie od kodu; cięcie i obrót są losowe."""
        rng = random.Random(11)
        for trial in range(12):
            slope, side = rng.uniform(-1, 1), rng.uniform(-1, 1)
            lift = lambda x, z: (x, slope * x + side * z, z)  # noqa: E731, B023
            x = [-7000, *sorted(rng.uniform(-6500, 5500) for _ in range(2)), 6000]
            z = [-5000, *sorted(rng.uniform(-4500, 6500) for _ in range(2)), 7000]
            made = []
            for i in range(3):
                for k in range(3):
                    corners = [lift(x[a], z[b]) for a, b in ((i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1))]
                    m = lift(rng.uniform(x[i], x[i + 1]), rng.uniform(z[k], z[k + 1]))
                    cut = rng.choice(([corners], [corners[:3], [corners[0], *corners[2:]]], [[a, b, m] for a, b in zip(corners, corners[1:] + corners[:1])]))
                    for p in cut:
                        n = rng.randrange(len(p))
                        made.append(face(p[n:] + p[:n], "ROAD" if i == k == 1 else "GRASS"))
            rng.shuffle(made)
            where = self.compare([face([lift(x[a], z[b]) for a, b in ((0, 0), (3, 0), (3, 3), (0, 3))])], made, tiles=True)[1]
            steep = math.sqrt(1 + slope ** 2 + side ** 2) / 1e4
            for tile in {(i, k) for i in range(-2, 2) for k in range(-2, 2)}:
                over = lambda line, a, b, n: max(0.0, min(line[b], 4000 * n + 4000) - max(line[a], 4000 * n))  # noqa: E731
                for got, a, b in zip(where[tile], (1, 0), (2, 3)):
                    self.assertAlmostEqual(got, over(x, a, b, tile[0]) * over(z, a, b, tile[1]) * steep, delta=0.6, msg=(trial, tile))

    def test_partly_kept_face_is_changed_only_where_it_really_changed(self):
        """Dawna ściana kończy się na granicy kafla: przedłużenie zmienia tylko drugi kafel."""
        long = [(0, 0, 0), (8000, 0, 0), (8000, 0, 4000), (0, 0, 4000)]
        old = [(0, 0, 0), (4000, 0, 0), (4000, 0, 4000), (0, 0, 4000)]
        for made in self.turns([face(long)]):
            tiles, where = self.compare([face(old)], made, tiles=True)
            self.assertEqual(where, {(0, 0): (0.0, 1600.0), (1, 0): (1600.0, 1600.0)})
            self.assertEqual([tiles[k] for k in ("untouched", "partly", "rebuilt")], [1, 0, 1])

    def test_new_floor_beside_the_old_one_is_stitched_however_it_is_cut(self):
        beside = [(p[0] + 1000, 0, p[2]) for p in SQUARE]
        fan = [face([a, b, (1500, 0, 500)]) for a, b in zip(beside, beside[1:] + beside[:1])]  # jeden trójkąt nie dotyka dawnej siatki
        for made in ([face(beside)], fan):
            self.assertEqual(self.compare([face(SQUARE)], [face(SQUARE), *made]), {"kept": 100.0, "stitched": 100.0})
        fold = [(2000, 0, 0), (3000, 400, 0), (3000, 400, 1000), (2000, 0, 1000)]  # ściana pod kątem to już inny płat
        self.assertEqual(self.compare([face(SQUARE)], [face(SQUARE), *fan, face(fold)]), {"kept": 100.0, "stitched": 100.0, "new": round(100 * math.hypot(1, 0.4), 1)})

    def test_the_layer_with_the_same_uv_is_matched_first(self):
        """Dwie warstwy w jednym miejscu: gorsze dopasowanie nie może zająć miejsca lepszemu, jak dotąd przy innym podziale na trójkąty."""
        other = [(p[2] / 300, p[0] / 300) for p in SQUARE]
        base = [face(SQUARE, uv=other), face(SQUARE)]
        a, b, c, d = SQUARE
        self.assertEqual(self.compare(base, [face([a, b, c]), face([a, c, d])]), {"kept": 100.0, "removed": 100.0})

    def test_world_statistics_do_not_depend_on_corners_or_cuts(self):
        """Wysokości terenu i długości krawędzi w library_build miały ten sam błąd: liczył się średni wierzchołek i pierwsza krawędź."""
        slope = [(-1000, -1500, -500), (3000, 4500, -500), (3000, 4500, 500), (-1000, -1500, 500)]
        seen = []
        for made in (*self.turns([face(slope)]), [face(slope[:3]), face([slope[0], *slope[2:]])]):
            with tempfile.TemporaryDirectory() as folder:
                m = mesh.Mesh()
                for material, points, facing, uv in made:
                    m.poly(material, points, facing, uv=uv)
                m.write_obj(Path(folder) / "a.obj")
                seen.append(architecture.survey(Path(folder) / "a.obj")["land"])
        self.assertEqual(len({str(s["height_m2"]) for s in seen}), 1)
        self.assertEqual(len({str(s["edge"]) for s in seen[:4]}), 1)
        whole = 400 * math.hypot(1, 1.5)
        self.assertEqual(seen[0]["height_m2"], {str(10 * k): round(whole * (1000 if -1 <= k <= 4 else 0) / 6000) for k in range(-1, 5)})

    def test_objects(self):
        thing = lambda name, x: {"type": "zCVob", "name": name, "visual": "A.3DS", "position": [x, 0, 0]}  # noqa: E731
        moved = remake.objects([thing("A", 0), thing("B", 0), thing("C", 0)], [thing("A", 5), thing("B", 500), thing("D", 0)])
        self.assertEqual([moved[k] for k in ("kept", "moved", "added", "removed_types")], [1, 1, 1, [("zCVob", 1)]])


if __name__ == "__main__":
    unittest.main()
