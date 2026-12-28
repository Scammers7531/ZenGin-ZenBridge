"""Naprawa drzewa BSP: ściana zgubiona przez kompilator wraca do liści, przez które przechodzi, a reszta pliku zostaje bez zmian."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "app"))
from zenbridge import bsptree  # noqa: E402


def chunk(ident, payload):
    return struct.pack("<HI", ident, len(payload)) + payload


def world(leaves, bad_size=False, archive=b"BIN_SAFE"):
    """Dwa liście rozdzielone płaszczyzną x=0; ściany: 0 po lewej, 1 po prawej, 2 w poprzek. leaves: numery ścian w liściu przednim i tylnym."""
    points = [(-9, 0, 0), (-5, 0, 0), (-9, 0, 5), (5, 0, 0), (9, 0, 0), (9, 0, 5), (-4, 0, 0), (4, 0, 0), (0, 0, 6)]
    mesh = chunk(0xB000, b"x\n") + chunk(0xB030, struct.pack("<I", 9) + b"".join(struct.pack("<3f", *p) for p in points))
    faces = b"".join(struct.pack("<Hh4fBhB", 0, -1, 0, 0, 1, 0, 0, 0, 3) + b"".join(struct.pack("<II", 3 * i + k, 0) for k in range(3)) for i in range(3))
    mesh += chunk(0xB050, struct.pack("<I", 3) + faces) + chunk(0xB060, b"")
    front, back = leaves
    box = struct.pack("<6f", -9, -1, 0, 9, 1, 6)
    tree = struct.pack("<II", 3, 2) + box + struct.pack("<II", 0, 0) + struct.pack("<B4f", 15, 0, 1, 0, 0)
    tree += box + struct.pack("<II", 0, len(front)) + box + struct.pack("<II", len(front), len(back))
    listed = [*front, *back]
    bsp = chunk(0xC000, b"\x01") + chunk(0xC010, struct.pack(f"<I{len(listed)}I", len(listed), *listed)) + chunk(0xC040, tree) + chunk(0xC0FF, b"")
    block = struct.pack("<II", 0x04090000, len(mesh + bsp) + bad_size) + mesh + bsp
    head = b"ZenGin Archive\nver 1\nzCArchiverBinSafe\n" + archive + b"\nsaveGame 0\nEND\n"
    body = b"\x01\x12\x00[MeshAndBsp % 0 0]" + block + b"\x01\x02\x00[]"
    return head + struct.pack("<III", 2, 1, len(head) + 12 + len(body)) + body + b"TABLICA"


class BspTree(unittest.TestCase):
    def run_on(self, data, action):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "w.ZEN"
            path.write_bytes(data)
            try:
                return action(path), path.read_bytes()
            finally:
                self.assertEqual([p.name for p in Path(folder).iterdir()], ["w.ZEN"])

    def test_lost_polygon_returns_to_every_leaf_it_crosses(self):
        report, data = self.run_on(world(([1], [0])), bsptree.repair)
        self.assertEqual(report, {"polygons": 3, "orphans": 1, "repaired": 1})
        self.assertEqual(data, world(([1, 2], [0, 2])))  # bajt w bajt tak, jak gdyby kompilator niczego nie zgubił
        lost, _ = self.run_on(world(([1, 2], [])), bsptree.orphans)
        self.assertEqual(lost, [0])
        _, data = self.run_on(world(([1, 2], [])), bsptree.repair)
        self.assertEqual(data, world(([1, 2], [0])))

    def test_complete_tree_is_left_untouched(self):
        good = world(([1, 2], [0, 2]))
        report, data = self.run_on(good, bsptree.repair)
        self.assertEqual((report["orphans"], data), (0, good))

    def test_unknown_layout_is_refused_without_writing(self):
        for broken in (world(([1], [0]), bad_size=True), world(([1], [0]), archive=b"BINARY"), b"ZenGin Archive\nEND\n"):
            def attempt(path):
                with self.assertRaises(bsptree.BspError):
                    bsptree.repair(path)
            _, data = self.run_on(broken, attempt)
            self.assertEqual(data, broken)


if __name__ == "__main__":
    unittest.main()
