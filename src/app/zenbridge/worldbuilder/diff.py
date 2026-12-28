"""Porównanie dwóch siatek źródłowych i selektywne przywracanie: ściany porównywane po treści, zgrupowane w kafle XZ."""
from collections import Counter, defaultdict


def key(face):
    material, points, uv = face
    corners = [(*(round(c, 2) for c in p), *(round(c, 4) for c in t)) for p, t in zip(points, uv)]
    first = corners.index(min(corners))  # ta sama ściana zapisana od innego wierzchołka to nadal ta sama ściana
    return material, tuple(corners[first:] + corners[:first])


def tile(face, size):
    n = len(face[1])
    return int(sum(p[0] for p in face[1]) / n // size), int(sum(p[2] for p in face[1]) / n // size)


def compare(a, b, size=2000.0):
    """{kafel: (usunięte, dodane)} dla kafli, które się różnią."""
    left, right = Counter(map(key, a)), Counter(map(key, b))
    out = defaultdict(lambda: ([], []))
    for side, faces, other in ((0, a, right), (1, b, left)):
        spare = Counter(other)
        for f in faces:
            k = key(f)
            if spare[k]:
                spare[k] -= 1
            else:
                out[tile(f, size)][side].append(f)
    return dict(out)


def restore(b, changes, tiles):
    """b z przywróconym stanem a w wybranych kaflach; reszta zmian zostaje."""
    drop = Counter(key(f) for t in tiles for f in changes[t][1])
    out = []
    for f in b:
        k = key(f)
        if drop[k]:
            drop[k] -= 1
        else:
            out.append(f)
    return out + [f for t in tiles for f in changes[t][0]]
