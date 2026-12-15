# Testy regresyjne obj_to_3ds.py (uruchom: python -m unittest scripts/validate/test_obj_to_3ds.py).
# Sprawdzaja binarnie plik 3DS: nazwy materialow (MAT_NAME 0xA000, TRI_MATERIAL 0x4130) i kolejnosc scian.
import importlib.util
import os
import struct
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


conv = _load('obj_to_3ds', 'obj_to_3ds.py')
gen = _load('make_portal_test_obj', 'make_portal_test_obj.py')


def walk(data, start, end):
    """Iteruje po chunkach 3DS w [start, end): daje (id, body_start, body_end)."""
    p = start
    while p + 6 <= end:
        cid, length = struct.unpack_from('<HI', data, p)
        if length < 6:
            break
        yield cid, p + 6, p + length
        p += length


def find(data, start, end, path):
    """Schodzi po sciezce identyfikatorow chunkow i daje liste (body_start, body_end) trafien."""
    if not path:
        return [(start, end)]
    out = []
    for cid, bs, be in walk(data, start, end):
        if cid == path[0]:
            out.extend(find(data, bs, be, path[1:]))
    return out


def names_in_3ds(blob):
    """Zwraca (nazwy materialow z MAT_ENTRY, nazwy z TRI_MATERIAL, lista trojkatow pierwszego obiektu)."""
    mat_names, tri_mats, first_faces = [], [], None
    edit = find(blob, 0, len(blob), [0x4D4D, 0x3D3D])
    for bs, be in edit:
        for cid, cbs, cbe in walk(blob, bs, be):
            if cid == 0xAFFF:
                for nid, nbs, nbe in walk(blob, cbs, cbe):
                    if nid == 0xA000:
                        mat_names.append(blob[nbs:nbe].split(b'\x00', 1)[0].decode('ascii'))
            if cid == 0x4000:
                # Cialo 0x4000 zaczyna sie od nazwy obiektu zakonczonej NUL, dopiero potem idzie chunk 0x4100.
                body_start = blob.index(b'\x00', cbs, cbe) + 1
                for tid, tbs, tbe in walk(blob, body_start, cbe):
                    if tid != 0x4100:
                        continue
                    for fid, fbs, fbe in walk(blob, tbs, tbe):
                        if fid != 0x4120:
                            continue
                        n = struct.unpack_from('<H', blob, fbs)[0]
                        if first_faces is None:
                            first_faces = [struct.unpack_from('<4H', blob, fbs + 2 + 8 * i) for i in range(min(n, 2))]
                        for mid, mbs, mbe in walk(blob, fbs + 2 + 8 * n, fbe):
                            if mid == 0x4130:
                                tri_mats.append(blob[mbs:mbe].split(b'\x00', 1)[0].decode('ascii'))
    return mat_names, tri_mats, first_faces


class Obj3dsIndices(unittest.TestCase):
    """ZB-19: indeksy wzgledne OBJ i ochrona wyjscia."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def _obj(self, name, text):
        path = os.path.join(self.tmp.name, name)
        with open(path, 'w', encoding='ascii') as f:
            f.write(text)
        return path

    def test_relative_indices_point_at_the_last_defined_elements(self):
        # f -3/-3 -2/-2 -1/-1 po czterech wierzcholkach i trzech UV: to wierzcholki 2, 3 i 4 (od 1), a nie -2, -3, -4.
        path = self._obj('rel.obj', 'v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n'
                                    'vt 0 0\nvt 1 0\nvt 1 1\n'
                                    'f -3/-3 -2/-2 -1/-1\n')
        vs, vts, faces, mtl = conv.read_obj(path)
        groups = conv.build_groups(vs, vts, faces)
        verts = groups[0][0]
        self.assertEqual([(x, y, z) for x, y, z, _, _ in verts], [(1, 0, 0), (1, 1, 0), (0, 1, 0)])
        # UV: -3 -> vt 1 (0,0), -2 -> vt 2 (1,0), -1 -> vt 3 (1,1).
        self.assertEqual([(u, v) for _, _, _, u, v in verts], [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)])

    def test_index_out_of_range_is_refused(self):
        path = self._obj('bad.obj', 'v 0 0 0\nv 1 0 0\nv 1 1 0\nf 1 2 9\n')
        with self.assertRaises(ValueError):
            conv.read_obj(path)

    def test_zero_index_is_refused(self):
        path = self._obj('zero.obj', 'v 0 0 0\nv 1 0 0\nv 1 1 0\nf 0 1 2\n')
        with self.assertRaises(ValueError):
            conv.read_obj(path)

    def test_existing_output_is_kept_unless_overwrite_is_given(self):
        obj = self._obj('tri.obj', 'v 0 0 0\nv 1 0 0\nv 1 1 0\nf 1 2 3\n')
        out = os.path.join(self.tmp.name, 'tri.3ds')
        with open(out, 'wb') as f:
            f.write(b'PREVIOUS')
        script = os.path.join(HERE, 'obj_to_3ds.py')
        import subprocess
        r = subprocess.run([sys.executable, script, obj, out], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        with open(out, 'rb') as f:
            self.assertEqual(f.read(), b'PREVIOUS')
        r = subprocess.run([sys.executable, script, obj, out, 'LEVEL', 'material', 'keep_winding', '--overwrite'],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(out, 'rb') as f:
            self.assertNotEqual(f.read(), b'PREVIOUS')


class Obj3dsRegression(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        gen.write_variant(os.path.join(self.tmp.name, 'portal_pi.obj'), 'PI:A_B')
        gen.write_variant(os.path.join(self.tmp.name, 'portal_plain.obj'), 'PLAIN_DOOR')

    def tearDown(self):
        conv.KEEP_WINDING = True
        self.tmp.cleanup()

    def convert(self, obj, mode):
        vs, vts, faces, mtl = conv.read_obj(os.path.join(self.tmp.name, obj))
        groups = conv.build_groups(vs, vts, faces)
        out = os.path.join(self.tmp.name, obj + '.' + mode + '.3ds')
        conv.write_3ds(out, 'LEVEL', groups, mtl, mode)
        with open(out, 'rb') as f:
            return names_in_3ds(f.read())

    def test_keep_mode_preserves_portal_prefix(self):
        mats, tris, _ = self.convert('portal_pi.obj', 'keep')
        self.assertIn('PI:A_B', mats)
        self.assertIn('PI:A_B', tris)
        self.assertIn('WALL', mats)
        self.assertIn('FLOOR', mats)

    def test_keep_mode_preserves_p_and_ghost_prefixes(self):
        # Wielokat z 'P:' (portal outdoor) i 'GHOSTOCCLUDER' musi zachowac nazwe dokladnie.
        path = os.path.join(self.tmp.name, 'pp.obj')
        with open(path, 'w', encoding='ascii') as f:
            f.write('mtllib pp.mtl\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n')
            f.write('usemtl P:_ROOM\nf 1 2 3\nusemtl GHOSTOCCLUDER\nf 1 3 4\n')
        with open(os.path.join(self.tmp.name, 'pp.mtl'), 'w', encoding='ascii') as f:
            f.write('newmtl P:_ROOM\nnewmtl GHOSTOCCLUDER\n')
        vs, vts, faces, mtl = conv.read_obj(path)
        groups = conv.build_groups(vs, vts, faces)
        out = os.path.join(self.tmp.name, 'pp.3ds')
        conv.write_3ds(out, 'LEVEL', groups, mtl, 'keep')
        with open(out, 'rb') as f:
            mats, tris, _ = names_in_3ds(f.read())
        self.assertIn('P:_ROOM', mats)
        self.assertIn('GHOSTOCCLUDER', mats)
        self.assertEqual(sorted(tris), ['GHOSTOCCLUDER', 'P:_ROOM'])

    def test_material_mode_still_sanitises_colons(self):
        # Tryb domyslny 'material' celowo zamienia ':' na '_' (zachowanie sprzed zmiany); test pilnuje, ze sie nie zmienil
        # po cichu. Dla portali nalezy uzywac trybu 'keep'.
        mats, _, _ = self.convert('portal_pi.obj', 'material')
        self.assertIn('PI_A_B', mats)
        self.assertNotIn('PI:A_B', mats)

    def test_portal_mode_keeps_portals_and_sanitises_rest(self):
        # Tryb 'portal': PI:/P:/PN:/GHOSTOCCLUDER zachowane, S: i spacje w nazwach tekstur - sanitizowane.
        path = os.path.join(self.tmp.name, 'mix.obj')
        with open(path, 'w', encoding='ascii') as f:
            f.write('mtllib mix.mtl\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n')
            f.write('usemtl PI:A_B\nf 1 2 3\nusemtl S:OWCAVE01_STONE\nf 1 3 4\n')
            f.write('usemtl GHOSTOCCLUDER\nf 2 3 4\n')
        with open(os.path.join(self.tmp.name, 'mix.mtl'), 'w', encoding='ascii') as f:
            f.write('newmtl PI:A_B\nnewmtl S:OWCAVE01_STONE\nmap_Kd OW_FIRE VOLCANO.TGA\nnewmtl GHOSTOCCLUDER\n')
        vs, vts, faces, mtl = conv.read_obj(path)
        groups = conv.build_groups(vs, vts, faces)
        out = os.path.join(self.tmp.name, 'mix.3ds')
        conv.write_3ds(out, 'LEVEL', groups, mtl, 'portal')
        with open(out, 'rb') as f:
            blob = f.read()
        mats, tris, _ = names_in_3ds(blob)
        self.assertIn('PI:A_B', mats)
        self.assertIn('GHOSTOCCLUDER', mats)
        self.assertNotIn('S:OWCAVE01_STONE', mats)
        # Materialy bez portalu: nazwa z tekstury (bez dwukropka), z indeksem.
        self.assertTrue(any(m.startswith('OW_FIRE_VOLCANO.TGA_') for m in mats))
        self.assertIn(b'OW_FIRE_VOLCANO.TGA', blob)
        self.assertNotIn(b'OW_FIRE VOLCANO.TGA', blob)

    def test_plain_variant_has_no_portal_prefix(self):
        mats, _, _ = self.convert('portal_plain.obj', 'keep')
        self.assertIn('PLAIN_DOOR', mats)
        self.assertFalse(any(m.startswith('PI') for m in mats))

    def test_default_winding_keeps_obj_order(self):
        # Pierwszy trojkat pierwszego wielokata z OBJ: (0,1,2) -> zapis (a, b, c) bez odwracania.
        _, _, faces = self.convert('portal_pi.obj', 'keep')
        self.assertIsNotNone(faces)
        self.assertEqual(faces[0][:3], (0, 1, 2))

    def test_reverse_winding_is_optional(self):
        conv.KEEP_WINDING = False
        _, _, faces = self.convert('portal_pi.obj', 'keep')
        self.assertEqual(faces[0][:3], (0, 2, 1))

    def test_label_length_limit(self):
        self.assertLessEqual(len(conv.keep_label('P:' + 'X' * 100)), 63)


if __name__ == '__main__':
    unittest.main(verbosity=2)
