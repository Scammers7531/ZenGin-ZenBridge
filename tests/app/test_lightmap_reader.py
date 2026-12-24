"""Niezależny czytnik lightmap (scripts/app/lightmap_reader.py): musi wykryć każde pojedyncze uszkodzenie. Bez gry i bez plików gry."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "app"))
import lightmap_reader as lm  # noqa: E402


def chunk(kind, body):
    return struct.pack("<HI", kind, len(body)) + body


def texture(fmt, width, height, mips, seed):
    head = b"ZTEX" + struct.pack("<8I", 0, fmt, width, height, mips, width, height, 0x112233)
    sizes = [lm.level_size(fmt, width, height, level) for level in range(max(1, mips) - 1, -1, -1)]
    return head + b"".join(bytes((seed + i) % 256 for i in range(size)) for size in sizes)


def polygon(lightmap, corners):
    return struct.pack("<Hh4fBhB", 0, lightmap, 0, 0, 1, 0, 0, -1, corners) + b"\0" * (8 * corners)


def world(shared=True):
    a, b = texture(8, 8, 4, 3, 1), texture(8, 4, 4, 1, 99)
    vectors = [struct.pack("<9f", *range(i, i + 9)) for i in range(3)]
    if shared:
        maps = chunk(lm.LIGHTMAPS_SHARED, struct.pack("<I", 2) + a + b + struct.pack("<I", 3) + b"".join(v + struct.pack("<I", t) for v, t in zip(vectors, (0, 0, 1))))
    else:
        maps = chunk(lm.LIGHTMAPS, struct.pack("<I", 2) + vectors[0] + a + vectors[1] + b)
    polygons = chunk(lm.POLYGONS, struct.pack("<I", 4) + polygon(0, 3) + polygon(-1, 4) + polygon(1, 3) + polygon(1 if not shared else 2, 5))
    return b"[MeshAndBsp % 0 0]\n" + struct.pack("<II", 0x04090000, 0) + chunk(lm.MESH, b"\1\1" + b"\0" * 20) + maps + polygons + chunk(lm.MESH_END, b"")


class LightmapReaderTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "świat.ZEN"

    def read(self, data):
        self.path.write_bytes(data)
        return lm.read(self.path)

    def test_reads_format_size_all_mipmaps_and_polygon_assignment(self):
        for shared in (True, False):
            got = self.read(world(shared))
            first = got["textures"][0]
            self.assertEqual((first["format"], first["width"], first["height"], first["mipmaps"]), ("R5G6B5", 8, 4, 3))
            self.assertEqual([level["bytes"] for level in first["levels"]], [64, 16, 4])
            self.assertEqual(list(got["polygons"]), [0, -1, 1, 2 if shared else 1])
            self.assertEqual([m["texture"] for m in got["maps"]], [0, 0, 1] if shared else [0, 1])

    def test_every_single_changed_byte_of_every_mipmap_is_found(self):
        data = world()
        clean = self.read(data)
        self.assertEqual(lm.differences(clean, self.read(data)), [])
        for index, t in enumerate(clean["textures"]):
            for level in t["levels"]:
                for byte in range(level["offset"], level["offset"] + level["bytes"]):
                    damaged = self.read(data[:byte] + bytes([data[byte] ^ 1]) + data[byte + 1:])
                    self.assertEqual(lm.differences(clean, damaged), [{"what": "textures", "index": index, "field": f"pixels, level {level['level']}"}])
                    self.assertNotEqual(lm.fingerprint(clean), lm.fingerprint(damaged))

    def test_changed_header_vectors_and_assignment_are_found(self):
        data = world()
        clean = self.read(data)
        average = data.index(b"ZTEX") + 4 + 7 * 4
        vectors = data.index(struct.pack("<9f", *range(9)))
        assignment = data.index(polygon(0, 3)) + 2
        for offset, what in ((average, "textures"), (vectors, "maps"), (assignment, "polygons")):
            damaged = self.read(data[:offset] + bytes([data[offset] ^ 1]) + data[offset + 1:])
            self.assertEqual({x["what"] for x in lm.differences(clean, damaged)}, {what})
            self.assertNotEqual(lm.fingerprint(clean), lm.fingerprint(damaged))

    def test_canonical_ignores_only_numbering(self):
        clean = self.read(world())
        swapped = {"textures": clean["textures"][::-1], "maps": [{**m, "texture": 1 - m["texture"]} for m in clean["maps"][::-1]],
                   "polygons": [m if m < 0 else 2 - m for m in clean["polygons"]], "kind": clean["kind"]}
        self.assertNotEqual(lm.differences(clean, swapped), [])
        self.assertEqual(lm.differences(lm.canonical(clean), lm.canonical(swapped)), [])
        self.assertEqual(lm.fingerprint(lm.canonical(clean)), lm.fingerprint(lm.canonical(swapped)))
        wrong = [{**swapped, "textures": clean["textures"]},  # mapy pokazują cudze obrazy
                 {**swapped, "maps": clean["maps"]},
                 {**swapped, "polygons": [m if m < 0 else (2 - m + (i == 0)) % 3 for i, m in enumerate(clean["polygons"])]}]
        for damaged in wrong:
            self.assertNotEqual(lm.differences(lm.canonical(clean), lm.canonical(damaged)), [])
        lm.flip_one_bit(self.path, 1, 5)
        self.assertEqual([x["field"] for x in lm.differences(lm.canonical(clean), lm.canonical(lm.read(self.path)))], ["pixels, level 0"])

    def test_flip_one_bit_changes_exactly_one_byte(self):
        data = world()
        clean = self.read(data)
        lm.flip_one_bit(self.path, 1, 5)
        after = self.path.read_bytes()
        self.assertEqual([i for i, (a, b) in enumerate(zip(data, after)) if a != b], [clean["textures"][1]["levels"][0]["offset"] + 5])

    def test_truncated_or_inconsistent_data_is_an_error_not_a_pass(self):
        data = world()
        size = data.index(b"ZTEX") - 8  # rozmiar fragmentu lightmap
        for broken in (data[:-40], data.replace(b"ZTEX", b"ZTEY", 1), b"ZenGin Archive", data[:size] + struct.pack("<I", struct.unpack_from("<I", data, size)[0] - 1) + data[size + 4:]):
            with self.assertRaises((lm.LightmapError, struct.error)):
                self.read(broken)


if __name__ == "__main__":
    unittest.main()
