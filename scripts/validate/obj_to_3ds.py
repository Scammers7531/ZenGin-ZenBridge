# D5/5: konwersja OBJ -> 3DS (trojkaty, wierzcholki z UV) dla poziomu zCVobLevelCompo.
# Uzycie: python obj_to_3ds.py <wejscie.obj> <wyjscie.3ds> [nazwa_obiektu] [tryb] [reverse_winding] [--overwrite]
# Bez --overwrite istniejacy plik wyjsciowy nie jest zastepowany (ZB-19); zapis idzie przez plik tymczasowy.
# Wielokaty sa triangulowane wachlarzem. Wierzcholek 3DS = para (pozycja, UV) z OBJ, bo 3DS ma jedno UV na wierzcholek.
# Normalne sa pomijane (silnik liczy je z geometrii). Materialy: grupy 'usemtl' z OBJ; kazdy material to MAT_ENTRY
# z nazwa i (jesli jest w pliku .mtl przez 'mtllib') mapa tekstury (MAT_TEXMAP/MAT_MAPNAME). Bez .mtl: nazwa bez tekstury.
import os
import re
import struct
import sys


def chunk(cid, body):
    return struct.pack('<HI', cid, 6 + len(body)) + body


def read_mtl(path):
    """Zwraca {nazwa_materialu: nazwa_tekstury_lub_None} z pliku .mtl (tylko newmtl i map_Kd)."""
    mats, cur = {}, None
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            p = line.split(None, 1)
            if not p:
                continue
            if p[0] == 'newmtl' and len(p) > 1:
                cur = p[1].strip()
                mats[cur] = None
            elif p[0] == 'map_Kd' and len(p) > 1 and cur is not None:
                mats[cur] = os.path.basename(p[1].strip().replace('\\', '/'))
    return mats


def _obj_index(raw, count, what, line):
    """ZB-19: indeks OBJ od 1 (dodatni) albo wzgledny od konca listy w chwili odwolania (ujemny, -1 = ostatni).
    Zwraca indeks 0-based; indeks spoza zakresu lub 0 to blad, a nie cichy fallback."""
    if raw > 0:
        idx = raw - 1
    elif raw < 0:
        idx = count + raw
    else:
        raise ValueError('indeks %s 0 jest niedozwolony w linii: %s' % (what, line.strip()))
    if not 0 <= idx < count:
        raise ValueError('indeks %s %d poza zakresem (%d) w linii: %s' % (what, raw, count, line.strip()))
    return idx


def read_obj(path):
    """Zwraca (wierzcholki, UV, wielokaty, mtl). Wielokat: (lista (vi, vti), nazwa_materialu lub '')."""
    vs, vts = [], []
    faces = []
    mtl = {}
    current = ''
    base = os.path.dirname(os.path.abspath(path))
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            if line.startswith('v '):
                p = line.split()
                vs.append((float(p[1]), float(p[2]), float(p[3])))
            elif line.startswith('vt '):
                p = line.split()
                vts.append((float(p[1]), float(p[2]) if len(p) > 2 else 0.0))
            elif line.startswith('usemtl '):
                current = line.split(None, 1)[1].strip()
            elif line.startswith('mtllib '):
                mtl_path = os.path.join(base, line.split(None, 1)[1].strip())
                if os.path.exists(mtl_path):
                    mtl.update(read_mtl(mtl_path))
            elif line.startswith('f '):
                cs = []
                for c in line.split()[1:]:
                    q = (c.split('/') + ['', ''])[:2]
                    vi = _obj_index(int(q[0]), len(vs), 'wierzcholka', line)
                    vti = _obj_index(int(q[1]), len(vts), 'UV', line) if q[1] else -1
                    cs.append((vi, vti))
                faces.append((cs, current))
    return vs, vts, faces, mtl


def build_groups(vs, vts, faces, limit=60000):
    """Split triangles into groups, each with at most `limit` unique vertices and triangles (16-bit 3DS counts).
    Kazdy trojkat niesie nazwe materialu swojego wielokata: (a, b, c, material)."""
    groups = []
    index, verts, tris = {}, [], []

    def flush():
        if tris:
            groups.append((verts[:], tris[:]))

    def fresh():
        index.clear(); verts.clear(); tris.clear()

    for poly, mat in faces:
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
            tris.append((idx[0], idx[1], idx[2], mat))
    flush()
    return groups


KEEP_WINDING = True  # domyslnie zachowana kolejnosc z OBJ; False odwraca trojkaty (zle: silnik odrzuca sciany)


def safe_label(text, keep_colon=False):
    """Nazwa w 3DS: bez dwukropkow i spacji (tryby 'material', 'texture'): zostaja litery, cyfry, '_', '.', '-'.
    keep_colon=True (tryb 'keep') zachowuje ':' - to prefiks semantyczny ZenGin: P:, PN:, PI: (portale)."""
    allowed = r'[^A-Za-z0-9_.\-:]' if keep_colon else r'[^A-Za-z0-9_.\-]'
    return re.sub(allowed, '_', text)


PORTAL_PREFIXES = ('P:', 'PN:', 'PI:')  # portale ZenGin (zewnetrzne P:/PN:, wewnetrzne PI:)


def is_semantic_name(text):
    """Nazwy materialow, od ktorych ZenGin zalezy w kompilacji: portale i GHOSTOCCLUDER (bez S: i innych)."""
    up = text.upper()
    return up.startswith(PORTAL_PREFIXES) or up == 'GHOSTOCCLUDER'


def keep_label(text):
    """Etykieta 3DS w trybie 'keep': nazwa materialu bez zmian semantycznych (':' i prefiksy zostaja),
    tylko znaki spoza ASCII i spacje sa zastepowane; limit 3DS to 63 bajty + NUL."""
    return safe_label(text, keep_colon=True)[:63]


def write_3ds(path, name, groups, mtl=None, name_mode='material'):
    """name_mode: 'material' - MAT_NAME z nazwy materialu; 'texture' - MAT_NAME z nazwy pliku tekstury (jak w
    plikach 3DS Gothica). MAT_MAPNAME zawsze niesie pelna nazwe tekstury z .mtl."""
    mtl = mtl or {}
    # Materialy w kolejnosci pierwszego uzycia; jeden MAT_ENTRY na nazwe.
    names = []
    for _, tris in groups:
        for t in tris:
            if t[3] not in names:
                names.append(t[3])

    def label_of(mname):
        tex = mtl.get(mname)
        if name_mode == 'keep':
            return keep_label(mname) if mname else 'ZB_LEVEL'
        if name_mode == 'portal':
            # Portale i GHOSTOCCLUDER dokladnie jak w zrodle; reszta bez dwukropkow (S: psuje LoadGame).
            if mname and is_semantic_name(mname):
                return keep_label(mname)
            # Pozostale: nazwa tekstury z indeksem (jak 'texture_unique'), ktora przeszla wczytanie w silniku.
            if tex:
                return '%s_%d' % (safe_label(tex.replace(' ', '_')), names.index(mname))
            return safe_label(mname) if mname else 'ZB_LEVEL'
        if name_mode == 'texture' and tex:
            return safe_label(tex)
        if name_mode == 'texture_unique' and tex:
            return '%s_%d' % (safe_label(tex), names.index(mname))
        return safe_label(mname) if mname else 'ZB_LEVEL'

    mat_entries = []
    for mname in names:
        tex = mtl.get(mname)
        if name_mode == 'portal' and tex:
            tex = tex.replace(' ', '_')  # spacja w nazwie tekstury psuje wczytanie (LoadGame)
        label = label_of(mname)
        body = chunk(0xA000, label.encode('ascii', 'replace') + b'\x00')
        if tex:
            body += chunk(0xA200, chunk(0xA300, tex.encode('ascii', 'replace') + b'\x00'))
        mat_entries.append(chunk(0xAFFF, body))
    objects = []
    for n, (verts, tris) in enumerate(groups):
        # The engine's 3DS loader maps file (x, y, z) to world (x, z, y) (Z-up file). Write (x, z, y) so the world
        # coordinates match the OBJ; a swap of two axes mirrors the mesh, so the winding is reversed to keep the faces.
        vbody = struct.pack('<H', len(verts)) + b''.join(struct.pack('<3f', x, z, y) for x, y, z, _, _ in verts)
        # Kolejnosc scian: zachowana z OBJ. Poprzednio odwracana po zamianie osi; to dawalo sciany zwrocone do wewnatrz,
        # ktore silnik pomijal (widac byla tylko mgla). Test na OLDWORLD: po zachowaniu kolejnosci geometria jest widoczna.
        if KEEP_WINDING:
            fbody = struct.pack('<H', len(tris)) + b''.join(struct.pack('<4H', a, b, c, 0x7) for a, b, c, _ in tris)
        else:
            fbody = struct.pack('<H', len(tris)) + b''.join(struct.pack('<4H', a, c, b, 0x7) for a, b, c, _ in tris)
        mbody = struct.pack('<H', len(verts)) + b''.join(struct.pack('<2f', u, v) for _, _, _, u, v in verts)
        # TRI_MATERIAL (0x4130) w TRI_FACEL1: nazwa materialu, liczba scian, indeksy scian tego materialu.
        mats_here = []
        for mname in names:
            idxs = [i for i, t in enumerate(tris) if t[3] == mname]
            if not idxs:
                continue
            label = label_of(mname)
            payload = label.encode('ascii', 'replace') + b'\x00' + struct.pack('<H', len(idxs)) + b''.join(struct.pack('<H', i) for i in idxs)
            mats_here.append(chunk(0x4130, payload))
        trimesh = chunk(0x4100, chunk(0x4110, vbody) + chunk(0x4120, fbody + b''.join(mats_here)) + chunk(0x4140, mbody))
        objects.append(chunk(0x4000, ('%s_%d' % (name, n)).encode('ascii', 'replace') + b'\x00' + trimesh))
    edit = chunk(0x3D3D, b''.join(mat_entries) + b''.join(objects))
    version = chunk(0x0002, struct.pack('<I', 3))
    # ZB-19: zapis do pliku tymczasowego i podmiana: blad w trakcie nie obcina istniejacego wyjscia.
    tmp = path + '.tmp-%d' % os.getpid()
    try:
        with open(tmp, 'wb') as f:
            f.write(chunk(0x4D4D, version + edit))
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


if __name__ == '__main__':
    overwrite = '--overwrite' in sys.argv[1:]
    argv = [a for a in sys.argv if a != '--overwrite']
    if len(argv) < 3:
        raise SystemExit(__doc__)
    obj, out = argv[1], argv[2]
    if os.path.exists(out) and not overwrite:
        raise SystemExit('wyjscie istnieje, nic nie zapisano (dodaj --overwrite, aby je zastapic): ' + out)
    name = argv[3] if len(argv) > 3 else 'LEVEL'
    name_mode = argv[4] if len(argv) > 4 else 'material'
    KEEP_WINDING = not (len(argv) > 5 and argv[5] == 'reverse_winding')
    vs, vts, faces, mtl = read_obj(obj)
    groups = build_groups(vs, vts, faces)
    write_3ds(out, name, groups, mtl, name_mode)
    total_v = sum(len(g[0]) for g in groups)
    total_t = sum(len(g[1]) for g in groups)
    print('objects', len(groups), 'vertices', total_v, 'triangles', total_t, 'bytes', __import__('os').path.getsize(out))
