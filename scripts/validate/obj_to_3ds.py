# D5/5: konwersja OBJ -> 3DS (trojkaty, wierzcholki z UV) dla poziomu zCVobLevelCompo.
# Uzycie: python obj_to_3ds.py <wejscie.obj> <wyjscie.3ds> [nazwa_obiektu]
# Wielokaty sa triangulowane wachlarzem. Wierzcholek 3DS = para (pozycja, UV) z OBJ, bo 3DS ma jedno UV na wierzcholek.
# Normalne sa pomijane (silnik liczy je z geometrii). Brak materialow: obiekt bez TRI_MATERIAL.
import struct
import sys


def chunk(cid, body):
    return struct.pack('<HI', cid, 6 + len(body)) + body


def read_obj(path):
    vs, vts = [], []
    faces = []  # list of lists of (vi, vti) 0-based; vti may be -1
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            if line.startswith('v '):
                p = line.split()
                vs.append((float(p[1]), float(p[2]), float(p[3])))
            elif line.startswith('vt '):
                p = line.split()
                vts.append((float(p[1]), float(p[2]) if len(p) > 2 else 0.0))
            elif line.startswith('f '):
                cs = []
                for c in line.split()[1:]:
                    q = (c.split('/') + ['', ''])[:2]
                    vi = int(q[0]) - 1
                    vti = int(q[1]) - 1 if q[1] else -1
                    cs.append((vi, vti))
                faces.append(cs)
    return vs, vts, faces


def build_groups(vs, vts, faces, limit=60000):
    """Split triangles into groups, each with at most `limit` unique vertices and triangles (16-bit 3DS counts)."""
    groups = []
    index, verts, tris = {}, [], []

    def flush():
        if tris:
            groups.append((verts[:], tris[:]))

    def fresh():
        index.clear(); verts.clear(); tris.clear()

    for poly in faces:
        if len(poly) < 3:
            continue
        for k in range(1, len(poly) - 1):
            tri = (poly[0], poly[k], poly[k + 1])
            new_keys = [key for key in tri if key not in index]
            if (len(verts) + len(new_keys) > limit) or (len(tris) + 1 > limit):
                flush()
                fresh()
            idx = []
            for vi, vti in tri:
                key = (vi, vti)
                if key not in index:
                    x, y, z = vs[vi]
                    u, v = vts[vti] if 0 <= vti < len(vts) else (0.0, 0.0)
                    index[key] = len(verts)
                    verts.append((x, y, z, u, v))
                idx.append(index[key])
            tris.append(tuple(idx))
    flush()
    return groups


def write_3ds(path, name, groups):
    objects = []
    for n, (verts, tris) in enumerate(groups):
        # The engine's 3DS loader maps file (x, y, z) to world (x, z, y) (Z-up file). Write (x, z, y) so the world
        # coordinates match the OBJ; a swap of two axes mirrors the mesh, so the winding is reversed to keep the faces.
        vbody = struct.pack('<H', len(verts)) + b''.join(struct.pack('<3f', x, z, y) for x, y, z, _, _ in verts)
        fbody = struct.pack('<H', len(tris)) + b''.join(struct.pack('<4H', a, c, b, 0x7) for a, b, c in tris)
        mbody = struct.pack('<H', len(verts)) + b''.join(struct.pack('<2f', u, v) for _, _, _, u, v in verts)
        # TRI_MATERIAL inside TRI_FACEL1: one material (name, face count, face indices) for all faces of the group.
        mat_name = b'ZB_LEVEL\x00'
        face_idx = struct.pack('<H', len(tris)) + b''.join(struct.pack('<H', i) for i in range(len(tris)))
        tri_material = chunk(0x4130, mat_name + face_idx)
        fbody_full = fbody + tri_material
        trimesh = chunk(0x4100, chunk(0x4110, vbody) + chunk(0x4120, fbody_full) + chunk(0x4140, mbody))
        objects.append(chunk(0x4000, ('%s_%d' % (name, n)).encode('ascii', 'replace') + b'\x00' + trimesh))
    # MAT_ENTRY (0xAFFF) with MAT_NAME (0xA000) for the material used by the TRI_MATERIAL chunks.
    mat_entry = chunk(0xAFFF, chunk(0xA000, b'ZB_LEVEL\x00'))
    edit = chunk(0x3D3D, mat_entry + b''.join(objects))
    version = chunk(0x0002, struct.pack('<I', 3))
    with open(path, 'wb') as f:
        f.write(chunk(0x4D4D, version + edit))


if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    obj, out = sys.argv[1], sys.argv[2]
    name = sys.argv[3] if len(sys.argv) > 3 else 'LEVEL'
    vs, vts, faces = read_obj(obj)
    groups = build_groups(vs, vts, faces)
    write_3ds(out, name, groups)
    total_v = sum(len(g[0]) for g in groups)
    total_t = sum(len(g[1]) for g in groups)
    print('objects', len(groups), 'vertices', total_v, 'triangles', total_t, 'bytes', __import__('os').path.getsize(out))
