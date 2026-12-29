"""Mapy światła dla pominiętych klinów: tylko sąsiad z tej samej płaszczyzny i materiału, tylko w obszarze jego mapy, reszta pliku bez zmian."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src" / "app"), str(ROOT / "scripts" / "app")]
import lightmap_reader  # noqa: E402
from zenbridge import lightpatch  # noqa: E402


def chunk(ident, payload):
    return struct.pack("<HI", ident, len(payload)) + payload


def world(faces, archive_maps=True):
    """Ściany w płaszczyźnie z=0 (chyba że podano inną): (materiał, mapa, płaszczyzna, numery wierzchołków). Jedna mapa 64x64 obejmuje 0..640."""
    points = [(0, 0, 0), (320, 0, 0), (320, 320, 0), (0, 320, 0), (326, 320, 0), (900, 320, 0), (320, 0, 50), (350, 100, 0)]
    texture = b"ZTEX" + struct.pack("<8I", 0, 8, 64, 64, 1, 64, 64, 0) + bytes(64 * 64 * 2)
    record = struct.pack("<9fI", 0, 0, 0, 1 / 640, 0, 0, 0, 1 / 640, 0, 0)
    body = chunk(0xB000, b"x\n") + chunk(0xB030, struct.pack("<I", len(points)) + b"".join(struct.pack("<3f", *p) for p in points))
    if archive_maps:
        body += chunk(0xB026, struct.pack("<I", 1) + texture + struct.pack("<I", 1) + record)
    polygons = b"".join(struct.pack("<Hh4fBhB", m, lm, *plane, 0, -1, len(v)) + b"".join(struct.pack("<II", i, 0) for i in v) for m, lm, plane, v in faces)
    body += chunk(0xB050, struct.pack("<I", len(faces)) + polygons) + chunk(0xB060, b"")
    return b"ZenGin Archive\nEND\n[MeshAndBsp % 0 0]" + struct.pack("<II", 0x04090000, len(body)) + body + b"[]"


FLAT, SIDE = (0, 0, 0, 1), (320, 1, 0, 0)
WALL = (5, 0, FLAT, (0, 1, 2, 3))


class LightPatch(unittest.TestCase):
    def run_on(self, data):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "w.ZEN"
            path.write_bytes(data)
            report = lightpatch.repair(path)
            self.assertEqual([p.name for p in Path(folder).iterdir()], ["w.ZEN"])
            maps = list(lightmap_reader.read(path)["polygons"]) if b"ZTEX" in data else None
            return report, maps, path.read_bytes()

    def test_sliver_gets_the_map_of_its_neighbour_and_nothing_else_changes(self):
        data = world([WALL, (5, -1, FLAT, (1, 4, 2))])
        report, maps, after = self.run_on(data)
        self.assertEqual((report, maps), ({"dark": 1, "repaired": 1}, [0, 0]))
        self.assertEqual(sum(a != b for a, b in zip(data, after)), 2)
        self.assertEqual(len(data), len(after))

    def test_chain_of_slivers_is_repaired(self):
        # klin 1-7-2 sąsiaduje z murem, a 2-7-4 tylko z klinem
        report, maps, _ = self.run_on(world([(5, -1, FLAT, (2, 7, 4)), (5, -1, FLAT, (1, 7, 2)), (5, 0, FLAT, (1, 4, 7)), WALL]))
        self.assertEqual((report, maps), ({"dark": 2, "repaired": 2}, [0, 0, 0, 0]))

    def test_other_plane_material_or_a_face_beyond_the_map_stays_dark(self):
        for face, dark in (((5, -1, SIDE, (1, 6, 2)), 0), ((6, -1, FLAT, (1, 4, 2)), 0), ((5, -1, FLAT, (1, 5, 2)), 1)):
            data = world([WALL, face])
            report, maps, after = self.run_on(data)
            self.assertEqual((report, maps, after), ({"dark": dark, "repaired": 0}, [0, -1], data), face)

    def test_world_without_maps_and_unknown_layout(self):
        plain = world([(5, -1, FLAT, (0, 1, 2, 3))], archive_maps=False)
        self.assertEqual(self.run_on(plain)[0], {"dark": 0, "repaired": 0})
        with self.assertRaises(lightpatch.LightPatchError):
            self.run_on(world([WALL]).replace(b"ZTEX", b"XTEX"))


if __name__ == "__main__":
    unittest.main()
