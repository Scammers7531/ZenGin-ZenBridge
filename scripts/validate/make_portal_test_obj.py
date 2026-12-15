# Kontrolowany test portali ZenGin (indoor): dwa identyczne pokoje (A: x 0..4, B: x 4..8) polaczone drzwiami.
# Uzycie: python make_portal_test_obj.py <katalog_wyjsciowy>
# Powstaja dwa warianty o tej samej geometrii; roznia sie tylko nazwa materialu wielokata w drzwiach:
#   portal_pi.obj    - drzwi z materialem 'PI:A_B'  (portal indoor wg dokumentacji ZenGin, jeden wielokat)
#   portal_plain.obj - drzwi z materialem 'PLAIN_DOOR' (kontrola: ta sama geometria bez prefiksu PI:)
# Sciany dzialowe sa dwustronne (dwa wielokaty o przeciwnych kierunkach), drzwi jednostronne (kompilator
# generuje druga strone portalu). Wspolrzedne w jednostkach OBJ (y w gore).
import os
import sys


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def oriented(quad, toward):
    """Zwraca czworokat z kolejnoscia wierzcholkow, ktora daje normalna wskazujaca na punkt 'toward'."""
    p0, p1, p2, _ = quad
    n = cross(sub(p1, p0), sub(p2, p0))
    if dot(n, sub(toward, p0)) < 0:
        return (quad[0], quad[3], quad[2], quad[1])
    return quad


def write_variant(path_obj, door_name):
    base = os.path.splitext(path_obj)[0]
    mtl_name = os.path.basename(base) + '.mtl'
    quads = []  # (material, quad)
    A, B = (2.0, 1.5, 2.0), (6.0, 1.5, 2.0)  # srodki pokojow
    # Podloga i sufit (y=0, y=3), sciany zewnetrzne x=0, x=8, z=0, z=4 - wszystkie skierowane do wnetrza.
    floor = [(0, 0, 0), (8, 0, 0), (8, 0, 4), (0, 0, 4)]
    ceil = [(0, 3, 0), (8, 3, 0), (8, 3, 4), (0, 3, 4)]
    quads.append(('FLOOR', oriented(tuple(floor), A)))
    quads.append(('CEIL', oriented(tuple(ceil), A)))
    quads.append(('WALL', oriented(((0, 0, 0), (0, 3, 0), (0, 3, 4), (0, 0, 4)), A)))
    quads.append(('WALL', oriented(((8, 0, 0), (8, 3, 0), (8, 3, 4), (8, 0, 4)), A)))
    quads.append(('WALL', oriented(((0, 0, 0), (8, 0, 0), (8, 3, 0), (0, 3, 0)), A)))
    quads.append(('WALL', oriented(((0, 0, 4), (8, 0, 4), (8, 3, 4), (0, 3, 4)), A)))
    # Sciana dzialowa x=4 z otworem z=1.5..2.5, y=0..2.5 (lintel y=2.5..3). Dwustronna.
    def divider(z0, z1, y0, y1):
        q = ((4, y0, z0), (4, y1, z0), (4, y1, z1), (4, y0, z1))
        quads.append(('WALL', oriented(q, A)))
        quads.append(('WALL', oriented(q, B)))
    divider(0.0, 1.5, 0.0, 3.0)
    divider(2.5, 4.0, 0.0, 3.0)
    divider(1.5, 2.5, 2.5, 3.0)
    # Drzwi: jeden wielokat, jednostronny, skierowany do pokoju B.
    door = ((4, 0, 1.5), (4, 2.5, 1.5), (4, 2.5, 2.5), (4, 0, 2.5))
    quads.append((door_name, oriented(door, B)))

    mats = []
    for m, _ in quads:
        if m not in mats:
            mats.append(m)
    with open(path_obj, 'w', encoding='ascii') as f:
        f.write('mtllib %s\n' % mtl_name)
        verts = []
        for _, q in quads:
            for v in q:
                verts.append(v)
        for v in verts:
            f.write('v %g %g %g\n' % v)
        for m in mats:
            f.write('usemtl %s\n' % m)
            for i, (qm, _) in enumerate(quads):
                if qm != m:
                    continue
                b = 4 * i + 1
                f.write('f %d %d %d %d\n' % (b, b + 1, b + 2, b + 3))
    with open(os.path.join(os.path.dirname(path_obj), mtl_name), 'w', encoding='ascii') as f:
        for m in mats:
            f.write('newmtl %s\nKd 0.8 0.8 0.8\n' % m)


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    write_variant(os.path.join(out, 'portal_pi.obj'), 'PI:A_B')
    write_variant(os.path.join(out, 'portal_plain.obj'), 'PLAIN_DOOR')
    print('ok', out)
