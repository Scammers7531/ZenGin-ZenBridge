"""Mapy światła dla ścian, którym silnik ich nie nadał.

Przy oświetlaniu Gothic II grupuje współpłaszczyznowe ściany w płaty z jedną mapą światła i gubi przy tym wąskie trójkąty (E29). Taka ściana jest
rysowana samym światłem wierzchołków, w pomieszczeniu prawie czarno, więc wygląda jak klinowata dziura w murze. Naprawa daje jej mapę sąsiada:
z tej samej płaszczyzny, z tym samym materiałem i wspólną krawędzią, o ile ściana mieści się w obszarze tej mapy. Zmienia się tylko numer mapy.
"""
import os
import struct
from pathlib import Path

LIGHTMAPS, VERTICES, POLYGONS, END = 0xB026, 0xB030, 0xB050, 0xB060
BYTES = {0: 4, 1: 4, 2: 4, 3: 4, 4: 3, 5: 3, 6: 2, 7: 2, 8: 2}  # bajtów na piksel formatu ZTEX; silnik zapisuje mapy jako R5G6B5
MARKER = b"[MeshAndBsp % 0 0]"
HEAD, CORNER = 24, 8  # nagłówek ściany: materiał u16, mapa i16, płaszczyzna 4 x f32, flagi u8, sektor i16, liczba rogów u8


class LightPatchError(ValueError):
    pass


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _chunks(data):
    at = data.find(MARKER)
    if at < 0:
        raise LightPatchError("plik nie ma siatki poziomu")
    found, p = {}, at + len(MARKER) + 8
    while p + 6 <= len(data):
        ident, length = struct.unpack_from("<HI", data, p)
        if p + 6 + length > len(data):
            raise LightPatchError("chunk siatki wykracza poza plik")
        found[ident] = (p + 6, length)
        p += 6 + length
        if ident == END:
            return found
    raise LightPatchError("niepełna siatka")


def _maps(data, base, length):
    """([(początek, oś U, oś V, tekstura)], [(szerokość, wysokość)])."""
    p, sizes = base, []
    count, = struct.unpack_from("<I", data, p)
    p += 4
    for _ in range(count):
        if data[p:p + 4] != b"ZTEX":
            raise LightPatchError("nieznana tekstura mapy światła")
        form, width, height, mips = struct.unpack_from("<4I", data, p + 8)
        if form not in BYTES or not 0 < width <= 4096 or not 0 < height <= 4096 or mips > 13:
            raise LightPatchError("nieznany format mapy światła")
        sizes.append((width, height))
        p += 36 + sum(max(1, width >> k) * max(1, height >> k) * BYTES[form] for k in range(max(1, mips)))
    count, = struct.unpack_from("<I", data, p)
    p += 4
    if p + 40 * count != base + length:
        raise LightPatchError("nieznany układ map światła")
    maps = []
    for i in range(count):
        v = struct.unpack_from("<9fI", data, p + 40 * i)
        maps.append((v[:3], v[3:6], v[6:9], v[9]))
    return maps, sizes


def repair(path):
    """Zwraca {"dark", "repaired"}: ile ścian bez mapy sąsiaduje w swojej płaszczyźnie ze ścianą z mapą i ile z nich ją dostało."""
    data = bytearray(Path(path).read_bytes())
    chunks = _chunks(data)
    if LIGHTMAPS not in chunks:
        return {"dark": 0, "repaired": 0}  # światło tylko w wierzchołkach
    maps, sizes = _maps(data, *chunks[LIGHTMAPS])
    base, length = chunks[POLYGONS]
    points = chunks[VERTICES][0] + 4
    count, = struct.unpack_from("<I", data, base)
    where, p = [], base + 4
    for _ in range(count):
        if p + HEAD > base + length:
            raise LightPatchError("nieznany układ ścian siatki")
        where.append(p)
        p += HEAD + CORNER * data[p + 23]
    if p != base + length:
        raise LightPatchError("nieznany układ ścian siatki")

    def corners(at):
        return [struct.unpack_from("<I", data, at + HEAD + CORNER * k)[0] for k in range(data[at + 23])]

    def place(m, at):
        origin, right, up, _ = maps[m]
        for v in corners(at):
            q = struct.unpack_from("<3f", data, points + 12 * v)
            d = (q[0] - origin[0], q[1] - origin[1], q[2] - origin[2])
            yield _dot(d, right), _dot(d, up)
    lit, dark, users = {}, [], {}
    for at in where:
        m, = struct.unpack_from("<h", data, at + 2)
        if m < 0:
            dark.append(at)
            continue
        users.setdefault(m, []).append(at)
        c = corners(at)
        for a, b in zip(c, c[1:] + c[:1]):
            lit.setdefault((min(a, b), max(a, b)), []).append(at)
    area = {}

    def bounds(m):
        if m not in area:
            uv = [q for at in users[m] for q in place(m, at)]
            half = [0.75 / s for s in sizes[maps[m][3]]]  # próbka obok krawędzi płata należy jeszcze do jego obrzeża
            area[m] = [(min(q[i] for q in uv) - half[i], max(q[i] for q in uv) + half[i]) for i in (0, 1)]
        return area[m]
    touching, repaired, again = set(), 0, True
    while again and dark:
        again, rest = False, []
        for at in dark:
            plane, material = struct.unpack_from("<4f", data, at + 4), data[at:at + 2]
            c, chosen = corners(at), None
            for a, b in zip(c, c[1:] + c[:1]):
                for other in lit.get((min(a, b), max(a, b)), ()):
                    theirs = struct.unpack_from("<4f", data, other + 4)
                    if data[other:other + 2] != material or _dot(plane[1:], theirs[1:]) < 0.9995 or abs(plane[0] - theirs[0]) > 1.0:
                        continue
                    touching.add(at)
                    m, = struct.unpack_from("<h", data, other + 2)
                    (u0, u1), (v0, v1) = bounds(m)
                    if all(u0 <= u <= u1 and v0 <= v <= v1 for u, v in place(m, at)):
                        chosen = m
                        break
                if chosen is not None:
                    break
            if chosen is None:
                rest.append(at)
                continue
            struct.pack_into("<h", data, at + 2, chosen)
            repaired, again = repaired + 1, True
            for a, b in zip(c, c[1:] + c[:1]):  # klin za klinem: następny może sąsiadować tylko z tym
                lit.setdefault((min(a, b), max(a, b)), []).append(at)
        dark = rest
    if repaired:
        temporary = Path(f"{path}.light")
        temporary.write_bytes(data)
        os.replace(temporary, path)
    return {"dark": len(touching), "repaired": repaired}
