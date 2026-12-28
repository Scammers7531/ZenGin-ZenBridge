"""Kontrola i naprawa drzewa BSP po kompilacji geometrii.

Kompilator Gothic II gubi w większych światach po kilka ścian: są w siatce, ale nie należą do żadnego liścia, więc silnik ich nie rysuje i w terenie
widać dziurę (zmierzone: 2-35 z około 17-27 tys. ścian; w NEWWORLD i ADDONWORLD ani jednej). Naprawa dopisuje takie ściany do liści, przez które
przechodzą, według tych samych płaszczyzn podziału. Siatka, płaszczyzny i sektory się nie zmieniają.
"""
import os
import struct
import sys
from pathlib import Path

VERTICES, POLYGONS, INDICES, TREE, END = 0xB030, 0xB050, 0xC010, 0xC040, 0xC0FF
MARKER = b"[MeshAndBsp % 0 0]"
EPSILON = 0.01


class BspError(ValueError):
    pass


class _File:
    def __init__(self, path):
        self.data = Path(path).read_bytes()
        at = self.data.find(MARKER)
        if at < 0:
            raise BspError("plik nie ma siatki poziomu")
        self.head = at + len(MARKER)  # zaraz za znacznikiem: wersja BSP i rozmiar bloku
        self.size = struct.unpack_from("<I", self.data, self.head + 4)[0]
        self.chunks, p = {}, self.head + 8
        while p + 6 <= len(self.data):
            ident, length = struct.unpack_from("<HI", self.data, p)
            if p + 6 + length > len(self.data):
                raise BspError("chunk siatki wykracza poza plik")
            self.chunks[ident] = (p + 6, length)
            p += 6 + length
            if ident == END:
                break
        self.end = p
        if any(c not in self.chunks for c in (VERTICES, POLYGONS, INDICES, TREE, END)):
            raise BspError("niepełna siatka albo drzewo BSP")
        self.nodes()

    def nodes(self):
        """Lista węzłów w kolejności zapisu: [przesunięcie zakresu w pliku, początek, liczba, płaszczyzna albo None, przód, tył]."""
        d, (base, length) = self.data, self.chunks[TREE]
        count, _ = struct.unpack_from("<II", d, base)
        p, self.tree = base + 8, []
        # jawny stos zamiast rekursji: drzewo bywa głębsze niż limit Pythona. Element: (rodzic, pole dziecka, czy liść)
        stack = [(None, None, count == 1)]
        while stack:
            parent, side, leaf = stack.pop()
            index = len(self.tree)
            first, number = struct.unpack_from("<II", d, p + 24)
            node = [p + 24, first, number, None, None, None]
            self.tree.append(node)
            if parent is not None:
                self.tree[parent][side] = index
            p += 32
            if not leaf:
                flags = d[p]
                node[3] = struct.unpack_from("<4f", d, p + 1)
                p += 17
                if flags & 2:
                    stack.append((index, 5, bool(flags & 8)))
                if flags & 1:
                    stack.append((index, 4, bool(flags & 4)))
        if p != base + length or len(self.tree) != count:
            raise BspError("nieznany układ drzewa BSP")

    def indices(self):
        base, _ = self.chunks[INDICES]
        count, = struct.unpack_from("<I", self.data, base)
        return list(struct.unpack_from(f"<{count}I", self.data, base + 4))

    def polygon_count(self):
        return struct.unpack_from("<I", self.data, self.chunks[POLYGONS][0])[0]

    def polygons(self, wanted):
        """{numer ściany: [punkty]} dla podanych numerów."""
        d, (base, length) = self.data, self.chunks[POLYGONS]
        vertices = self.chunks[VERTICES][0] + 4
        for width in (4, 2):  # indeks wierzchołka: 32 bity w Gothic II, 16 w starszych plikach
            p, out, ok = base + 4, {}, True
            for index in range(self.polygon_count()):
                if p + 24 > base + length:
                    ok = False
                    break
                corners = d[p + 23]
                p += 24
                if index in wanted:
                    out[index] = [int.from_bytes(d[p + k * (width + 4):p + k * (width + 4) + width], "little") for k in range(corners)]
                p += corners * (width + 4)
            if ok and p == base + length:
                return {i: [struct.unpack_from("<3f", d, vertices + 12 * v) for v in points] for i, points in out.items()}
        raise BspError("nieznany układ ścian siatki")

    def orphans(self):
        listed, indices = set(), self.indices()
        for _, first, number, plane, _, _ in self.tree:
            if plane is None:
                listed.update(indices[first:first + number])
        return [i for i in range(self.polygon_count()) if i not in listed]

    def leaves(self, points):
        out, stack = [], [0]
        while stack:
            node = self.tree[stack.pop()]
            if node[3] is None:
                out.append(node)
                continue
            w, x, y, z = node[3]
            side = [x * p[0] + y * p[1] + z * p[2] - w for p in points]
            front, back = max(side) > EPSILON, min(side) < -EPSILON
            if (front or not back) and node[4] is not None:
                stack.append(node[4])
            if back and node[5] is not None:
                stack.append(node[5])
        return out


def orphans(path):
    """Numery ścian, których nie ma w żadnym liściu BSP."""
    return _File(path).orphans()


def repair(path):
    """Dopisuje osierocone ściany do liści. Zwraca {"polygons", "orphans", "repaired"}; plik bez sierot pozostaje nietknięty."""
    f = _File(path)
    lost = f.orphans()
    report = {"polygons": f.polygon_count(), "orphans": len(lost), "repaired": 0}
    if not lost:
        return report
    added = {}
    for index, points in f.polygons(set(lost)).items():
        targets = f.leaves(points)
        report["repaired"] += bool(targets)
        for node in targets:
            added.setdefault(node[0], []).append(index)
    if f.end - f.head - 8 != f.size:
        raise BspError("rozmiar bloku siatki się nie zgadza")
    names = f.data.index(b"\nEND\n") + 5 + 8  # nagłówek BinSafe: wersja, liczba obiektów, przesunięcie tablicy nazw za wszystkimi danymi
    table = struct.unpack_from("<I", f.data, names)[0]
    if b"\nBIN_SAFE\n" not in f.data[:names] or not f.end <= table <= len(f.data):
        raise BspError("naprawa BSP działa tylko w zapisie BinSafe")
    old, new, data = f.indices(), [], bytearray(f.data)
    ranges = sorted((n for n in f.tree if n[3] is None), key=lambda n: (n[1], n[2]))
    end = 0
    for node in ranges:
        if node[1] != end:
            raise BspError("zakresy liści BSP nie są ciągłe")
        end = node[1] + node[2]
        extra = added.get(node[0], [])
        struct.pack_into("<II", data, node[0], len(new), node[2] + len(extra))
        new += old[node[1]:end] + extra
    if end != len(old) or any(n[2] for n in f.tree if n[3] is not None):
        raise BspError("nieznany podział ścian między węzły BSP")
    base, length = f.chunks[INDICES]
    grown = 4 * (len(new) - len(old))
    struct.pack_into("<I", data, base - 4, length + grown)
    struct.pack_into("<I", data, f.head + 4, f.size + grown)
    struct.pack_into("<I", data, names, table + grown)
    data[base:base + length] = struct.pack(f"<I{len(new)}I", len(new), *new)
    temporary = Path(f"{path}.bsp")
    temporary.write_bytes(data)
    left = len(_File(temporary).orphans())
    if left != report["orphans"] - report["repaired"]:
        temporary.unlink()
        raise BspError("kontrola po naprawie BSP się nie zgadza")
    os.replace(temporary, path)
    return report


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(name, len(orphans(name)))
