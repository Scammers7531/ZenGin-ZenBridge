"""read_obj po optymalizacji (geometry_open na dużych światach) daje te same ściany co poprzednia, ogólna wersja.

Wersja odniesienia to dosłowna kopia read_obj sprzed optymalizacji (2026-12-21). Losowe pliki obejmują trójkąty i czworokąty, ściany
zdegenerowane, brak UV, flip, skalę z przesunięciem, materiał domyślny i zamianę materiałów.
"""
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "app"))
from zenbridge import geometry  # noqa: E402
from zenbridge.errors import ZbError  # noqa: E402


def reference_read_obj(path, mesh, offset=(0.0, 0.0, 0.0), scale=1.0, flip=False, material_map=None, default_material=None):
    verts, texcoords, added, skipped = [], [], 0, 0
    material = default_material
    off = geometry._point(offset)
    mapping = material_map or {}
    with open(path, encoding="latin-1") as f:
        for line in f:
            parts = line.split()
            if not parts:
                continue
            key = parts[0]
            if key == "v":
                verts.append(tuple(float(parts[i + 1]) * scale + off[i] for i in range(3)))
            elif key == "vt":
                texcoords.append((float(parts[1]), 1.0 - float(parts[2]) if len(parts) > 2 else 0.0))
            elif key == "mtllib":
                geometry._read_mtl(path.parent / line.split(None, 1)[1].strip(), mesh, mapping)
            elif key == "usemtl":
                raw = line.split(None, 1)[1].strip()
                material = mapping.get(raw, raw)
                geometry._check_material(material)
            elif key == "f":
                if material is None:
                    raise ZbError("invalid_geometry", "plik OBJ ma ściany bez materiału; podaj default_material")
                points, uv = [], []
                for corner in parts[1:]:
                    idx = corner.split("/")
                    vi = int(idx[0])
                    points.append(verts[vi - 1 if vi > 0 else vi])
                    if len(idx) > 1 and idx[1]:
                        ti = int(idx[1])
                        uv.append(texcoords[ti - 1 if ti > 0 else ti])
                if flip:
                    points.reverse()
                    uv.reverse()
                normal = geometry.facing_of(points)
                if normal is None:
                    skipped += 1
                    continue
                mesh._new(material, points, uv if len(uv) == len(points) else geometry.planar_uv(points, normal, geometry.DEFAULT_UV_SCALE))
                added += 1
    return added, skipped


def write_obj(path, rng, with_usemtl=True, uv_mode="all"):
    lines = ["mtllib m.mtl"] if with_usemtl else []
    for _ in range(60):
        lines.append(f"v {rng.uniform(-500, 500):.3f} {rng.uniform(0, 80):.3f} {rng.uniform(-500, 500):.3f}")
    lines.append("v 1 2 3")          # trzy współliniowe punkty dadzą ścianę zdegenerowaną
    lines.append("v 2 4 6")
    lines.append("v 3 6 9")
    for _ in range(40):
        lines.append(f"vt {rng.random():.4f} {rng.random():.4f}")
    if with_usemtl:
        lines.append("usemtl WALL_A")
    for i in range(80):
        if with_usemtl and i == 40:
            lines.append("usemtl WALL_B")
        n = rng.choice([3, 3, 3, 4, 5])
        ids = rng.sample(range(1, 61), n)
        if i % 17 == 0:
            ids = [61, 62, 63]
        with_uv = uv_mode == "all" or (uv_mode == "mixed" and i % 3 != 0)
        if with_uv:
            lines.append("f " + " ".join(f"{v}/{rng.randint(1, 40)}" for v in ids))
        else:
            lines.append("f " + " ".join(str(v) for v in ids))
    Path(path).write_text("\n".join(lines) + "\n", encoding="latin-1")
    Path(path).with_name("m.mtl").write_text("newmtl WALL_A\nmap_Kd WALL_A-C.TGA\nnewmtl WALL_B\n", encoding="latin-1")


def snapshot(mesh, result):
    return result, [(f.id, f.material, f.points, f.uv) for f in mesh.faces.values()], dict(mesh.textures), mesh._next_id


class ReadObjEquivalence(unittest.TestCase):
    def check(self, seed, **kwargs):
        rng = random.Random(seed)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.obj"
            write_obj(path, rng, with_usemtl=kwargs.pop("with_usemtl", True), uv_mode=kwargs.pop("uv_mode", "all"))
            a, b = geometry.SourceMesh(), geometry.SourceMesh()
            ra = reference_read_obj(path, a, **kwargs)
            rb = geometry.read_obj(path, b, **kwargs)
            self.assertEqual(snapshot(a, ra), snapshot(b, rb))
            self.assertGreater(ra[0], 20)

    def test_with_uv(self):
        for seed in range(5):
            self.check(seed)

    def test_without_uv_and_mixed(self):
        self.check(10, uv_mode="none")
        self.check(11, uv_mode="mixed")

    def test_flip_scale_offset(self):
        self.check(20, flip=True)
        self.check(21, scale=2.5, offset=(10.0, -4.0, 7.0))
        self.check(22, flip=True, scale=0.5, offset=(1.0, 2.0, 3.0), uv_mode="mixed")

    def test_default_material_and_map(self):
        self.check(30, with_usemtl=False, default_material="DEFAULT_MAT")
        self.check(31, material_map={"WALL_A": "MAPPED_A"})

    def test_faces_without_material_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.obj"
            write_obj(path, random.Random(1), with_usemtl=False)
            with self.assertRaises(ZbError):
                geometry.read_obj(path, geometry.SourceMesh())


    def test_world_material_without_texture_stays_without_texture(self):
        """FELS, _NIXDRAUF, SUN_BLOCKER_2000 w oryginalnych światach: kompilacja dopisywała im nieistniejącą teksturę <nazwa>.TGA."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.obj"
            write_obj(path, random.Random(1))
            world, user = geometry.SourceMesh(), geometry.SourceMesh()
            geometry.read_obj(path, world, exact_textures=True)
            geometry.read_obj(path, user)
            self.assertEqual((world.textures["WALL_A"], world.textures["WALL_B"]), ("WALL_A-C.TGA", ""))
            self.assertEqual(user.textures["WALL_B"], "WALL_B.TGA")  # plik użytkownika: domysł zostaje
            out = Path(tmp) / "a.3DS"
            geometry.write_3ds(out, [(f.material, f.points, f.uv) for f in world.faces.values()], world.textures)
            self.assertNotIn(b"WALL_B.TGA", out.read_bytes())


if __name__ == "__main__":
    unittest.main()
