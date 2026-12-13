"""Testy walidatora struktury BIN_SAFE (scripts/validate/binsafe_validate.py).

Pliki testowe buduje ten moduł (własny, minimalny koder zgodny z opisem formatu), a następnie
uszkadza je na wiele sposobów. Walidator musi zgłosić każdy błąd. Prawdziwe zapisy gry są
sprawdzane, jeśli istnieją w sandbox\\save-test (poza repozytorium; pomijane w przeciwnym razie).

Uruchomienie: build\\tools\\python\\python.exe -m unittest discover -s tests\\tools -v
"""

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "validate"))
import binsafe_validate as bv  # noqa: E402

HEADER = (b"ZenGin Archive\nver 1\nzCArchiverBinSafe\nBIN_SAFE\nsaveGame 0\n"
          b"date 13.12.2026 10:00:00\nuser test\nEND\n")


class Encoder:
    """Minimalny koder BIN_SAFE (tylko do testów). Klucze numerowane w kolejności pierwszego użycia."""

    def __init__(self):
        self.body = bytearray()
        self.keys = {}
        self.named = 0

    def _key(self, name):
        if name not in self.keys:
            self.keys[name] = len(self.keys)
        return self.keys[name]

    def begin(self, name, cls="zCVob", version=0):
        if cls in ("%", "\xa7"):  # obiekt bez klasy i odniesienie: indeks 0, nie zwiększa licznika (jak ZenKit)
            idx = 0
        else:
            idx = self.named
            self.named += 1
        text = f"[{name} {cls} {version} {idx}]".encode("latin-1")
        self.body += b"\x01" + struct.pack("<H", len(text)) + text

    def end(self):
        self.body += b"\x01" + struct.pack("<H", 2) + b"[]"

    def int_prop(self, name, value):
        self.body += b"\x12" + struct.pack("<I", self._key(name)) + b"\x02" + struct.pack("<i", value)

    def str_prop(self, name, value):
        raw = value.encode("latin-1")
        self.body += b"\x12" + struct.pack("<I", self._key(name)) + b"\x01" + struct.pack("<H", len(raw)) + raw

    def raw_blob(self, name_key, blob):
        """Pole surowe (RAW) — nie obiekt; używane do wpisów nieznanych typów w testach."""
        self.body += b"\x12" + struct.pack("<I", self._key(name_key)) + b"\x09" + struct.pack("<H", len(blob)) + blob

    def build(self, *, count=None, table_extra=b"", corrupt_hash=False):
        table_offset = len(HEADER) + 12 + len(self.body)
        table = bytearray(struct.pack("<I", len(self.keys)))
        for key, idx in self.keys.items():
            kb = key.encode("latin-1")
            h = bs_hash(kb) + (1 if corrupt_hash else 0)
            table += struct.pack("<HHI", len(kb), idx, h) + kb
        table += table_extra
        declared = self.named if count is None else count
        head = HEADER + struct.pack("<III", 2, declared, table_offset)
        return bytes(head + self.body + table)


def bs_hash(key: bytes) -> int:
    return bv.bs_key_hash(key)


def sample_file(extra_object=False) -> bytes:
    e = Encoder()
    e.begin("%", "oCWorld:zCWorld", 64513)
    e.int_prop("version", 7)
    e.str_prop("name", "NEWWORLD.ZEN")
    e.begin("CHEST", "zCVob", 0)
    e.int_prop("showVisual", 1)
    e.end()
    if extra_object:
        e.begin("LAMP", "zCVobLight", 0)
        e.raw_blob("data", b"\x01\x02\x03")
        e.end()
    e.end()
    return e.build()


FIRST_PROP = len(HEADER) + 12 + 3 + len(b"[% oCWorld:zCWorld 64513 0]")  # pierwszy wpis właściwości w sample_file


def mesh_blob(chunks, bsp=b"", version=0x4090000) -> bytes:
    body = bytearray()
    for ctype, payload in chunks:
        body += struct.pack("<HI", ctype, len(payload)) + payload
    body += bsp
    return struct.pack("<II", version, len(body)) + bytes(body)


def world_with_mesh(blob: bytes) -> bytes:
    e = Encoder()
    e.begin("%", "oCWorld:zCWorld", 64513)
    e.begin("MeshAndBsp", "%", 0)
    # Surowy blok MeshAndBsp nie jest wpisami BIN_SAFE: jest wpisywany bezpośrednio do strumienia.
    e.body += blob
    e.end()
    e.end()
    return e.build()


class ValidBinsafe(unittest.TestCase):
    def test_minimal_valid_file_passes(self):
        r = bv.validate_bytes(sample_file())
        self.assertTrue(r["ok"], r["errors"])
        self.assertEqual(r["stats"]["named_objects"], 2)
        self.assertEqual(r["stats"]["key_count"], 3)  # version, name, showVisual

    def test_reference_object_is_accepted(self):
        e = Encoder()
        e.begin("%", "oCWorld:zCWorld", 1)
        e.begin("REF", "\xa7", 0)  # odniesienie: klasa \xa7, indeks wskazuje wcześniejszy obiekt
        e.end()
        e.end()
        data = e.build()
        # indeks odniesienia 0 < liczba obiektów (1)
        r = bv.validate_bytes(data)
        self.assertTrue(r["ok"], r["errors"])


class CorruptedBinsafe(unittest.TestCase):
    def assertCode(self, data, code):
        r = bv.validate_bytes(data)
        self.assertFalse(r["ok"], "walidator przepuścił uszkodzony plik")
        codes = {e["code"] for e in r["errors"]}
        self.assertIn(code, codes, f"oczekiwano {code}, jest {sorted(codes)}")

    def test_truncated_file(self):
        self.assertCode(sample_file()[:-3], "hash_table_truncated")

    def test_object_count_mismatch(self):
        e = Encoder()
        e.begin("%", "oCWorld:zCWorld", 1)
        e.end()
        self.assertCode(e.build(count=5), "object_count")

    def test_unknown_key_index(self):
        data = bytearray(sample_file())
        i = FIRST_PROP
        assert data[i] == 0x12
        data[i + 1:i + 5] = struct.pack("<I", 999)
        self.assertCode(bytes(data), "entry_key_unknown")

    def test_wrong_hash_value(self):
        e = Encoder()
        e.begin("%", "oCWorld:zCWorld", 1)
        e.int_prop("a", 1)
        e.end()
        self.assertCode(e.build(corrupt_hash=True), "hash_value")

    def test_unknown_payload_type(self):
        data = bytearray(sample_file())
        i = FIRST_PROP
        assert data[i] == 0x12
        data[i + 5] = 0x40  # nieznany typ
        self.assertCode(bytes(data), "entry_type_unknown")

    def test_unclosed_object(self):
        e = Encoder()
        e.begin("%", "oCWorld:zCWorld", 1)
        e.int_prop("a", 1)
        self.assertCode(e.build(), "unclosed_object")

    def test_trailing_bytes_after_table(self):
        self.assertCode(sample_file() + b"\x00\x00", "trailing_bytes")

    def test_bad_bs_version(self):
        data = bytearray(sample_file())
        pos = len(HEADER)
        data[pos:pos + 4] = struct.pack("<I", 3)
        self.assertCode(bytes(data), "bs_version")

    def test_mesh_blob_overrun(self):
        blob = mesh_blob([(0xB000, b""), (0xB060, b"")])
        data = bytearray(world_with_mesh(blob))
        # blob zaczyna się zaraz po tekście nagłówka obiektu MeshAndBsp; pole rozmiaru to bajty 4..8 bloku
        blob_pos = data.index(b"[MeshAndBsp %") + len(b"[MeshAndBsp % 0 0]")
        data[blob_pos + 4:blob_pos + 8] = struct.pack("<I", 0x7FFFFFFF)
        self.assertCode(bytes(data), "mesh_blob_overrun")

    def test_mesh_without_end_chunk(self):
        blob = mesh_blob([(0xB000, b"x"), (0xB010, b"yy")])
        self.assertCode(world_with_mesh(blob), "mesh_end_missing")


class MeshBlob(unittest.TestCase):
    def test_valid_mesh_section_is_framed_and_bsp_bytes_counted(self):
        blob = mesh_blob([(0xB000, b"m"), (0xB020, b"mat"), (0xB060, b"")], bsp=b"BSPDATA")
        r = bv.validate_bytes(world_with_mesh(blob))
        self.assertTrue(r["ok"], r["errors"])
        mb = r["stats"]["mesh_blob"]
        self.assertEqual(mb["mesh_chunks"], 3)
        self.assertEqual(mb["bsp_bytes"], 7)
        self.assertEqual(mb["bsp_version"], "0x04090000")

    def test_unknown_bsp_version_rejected(self):
        blob = mesh_blob([(0xB060, b"")], version=0x1234)
        self.assertCode(world_with_mesh(blob), "bsp_version_unknown")

    def assertCode(self, data, code):
        r = bv.validate_bytes(data)
        self.assertFalse(r["ok"])
        self.assertIn(code, {e["code"] for e in r["errors"]})


class RealSaves(unittest.TestCase):
    """Zapisy wykonane przez backend w sandboxie (poza repozytorium). Pomijane, gdy ich nie ma."""

    CANDIDATES = [
        ROOT / "sandbox" / "save-test" / "preserve" / "NEWWORLD_pres.ZEN",
        ROOT / "sandbox" / "save-test" / "preserve" / "OLDWORLD_pres.ZEN",
        ROOT / "sandbox" / "save-test" / "preserve" / "ADDONWORLD_pres.ZEN",
    ]

    def test_real_saves_are_structurally_valid(self):
        present = [p for p in self.CANDIDATES if p.is_file()]
        if not present:
            self.skipTest("brak zapisów w sandbox\\save-test\\preserve")
        for p in present:
            with self.subTest(file=p.name):
                r = bv.validate_file(p)
                self.assertTrue(r["ok"], r["errors"][:3])
                self.assertEqual(r["stats"]["named_objects"], r["stats"]["declared_object_count"])


if __name__ == "__main__":
    unittest.main()
