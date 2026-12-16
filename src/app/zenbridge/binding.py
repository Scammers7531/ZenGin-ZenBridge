"""Powiązanie trwałych identyfikatorów backendu offline z VObami widocznymi w silniku.

Silnik nie zna identyfikatorów ZenBridge, więc po każdym wczytaniu świata obiekty są dopasowywane po klasie, nazwie
i pozycji. Wynik jest jawny: dopasowanie jednoznaczne, niejednoznaczne albo brak. Niczego nie zgadujemy po cichu.
"""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class EngineVob:
    cls: str
    name: str
    visual: str
    position: tuple
    right: tuple
    up: tuple

    def to_json(self):
        return {"class": self.cls, "name": self.name, "visual": self.visual,
                "position": list(self.position), "right": list(self.right), "up": list(self.up)}


def parse_dump(data):
    """Plik zenbridge-vobdump.tsv: klasa, nazwa, wizualizacja, x, y, z, right(3), up(3); tekst w CP1250."""
    out = []
    for line in data.decode("cp1250", errors="replace").splitlines():
        parts = line.split("\t")
        if len(parts) != 12:
            continue
        nums = [float(x) for x in parts[3:]]
        out.append(EngineVob(parts[0], parts[1], parts[2], tuple(nums[0:3]), tuple(nums[3:6]), tuple(nums[6:9])))
    return out


def _distance(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


class Binding:
    """Mapa id offline -> EngineVob dla jednej wczytanej rewizji świata."""

    def __init__(self, objects, vobs, tolerance=1.0):
        self.tolerance = tolerance
        self.vobs = vobs
        self._matched = {}
        self._ambiguous = {}
        self._unmatched = set()
        self._id_of_vob = {}

        # Siatka przestrzenna: w dużym świecie kilkanaście tysięcy VObów ma tę samą klasę i pustą nazwę.
        self._cell = max(tolerance, 1e-6)
        self._grid = {}
        for index, vob in enumerate(vobs):
            self._grid.setdefault((vob.cls, vob.name.upper(), self._cell_of(vob.position)), []).append(index)
        claimed = set()
        pending = {}
        for obj in objects:
            near = self._near(obj["type"], obj.get("name") or "", obj["position"])
            visual = (obj.get("visual") or "").upper()
            if len(near) > 1 and visual:
                same_visual = [i for i in near if vobs[i].visual.upper() == visual]
                if same_visual:
                    near = same_visual
            if len(near) == 1:
                pending.setdefault(near[0], []).append(obj["id"])
            elif near:
                self._ambiguous[obj["id"]] = len(near)
            else:
                self._unmatched.add(obj["id"])
        # Dwa obiekty offline wskazujące ten sam VOb silnika są niejednoznaczne oba.
        for index, ids in pending.items():
            if len(ids) == 1:
                self._matched[ids[0]] = index
                self._id_of_vob[index] = ids[0]
                claimed.add(index)
            else:
                for obj_id in ids:
                    self._ambiguous[obj_id] = len(ids)
        self.engine_only = len(vobs) - len(claimed)

    def _cell_of(self, position):
        return tuple(math.floor(c / self._cell) for c in position)

    def _near(self, cls, name, position):
        """Indeksy VObów silnika o tej klasie i nazwie, nie dalej niż `tolerance` od pozycji."""
        key = name.upper()
        cx, cy, cz = self._cell_of(position)
        found = []
        for x in (cx - 1, cx, cx + 1):
            for y in (cy - 1, cy, cy + 1):
                for z in (cz - 1, cz, cz + 1):
                    for i in self._grid.get((cls, key, (x, y, z)), ()):
                        if _distance(self.vobs[i].position, position) <= self.tolerance:
                            found.append(i)
        return sorted(found)

    def put(self, obj_id, vob):
        """Zapisuje stan obiektu po synchronizacji na żywo (nowy albo przesunięty VOb)."""
        self.remove(obj_id)
        index = len(self.vobs)
        self.vobs.append(vob)
        self._grid.setdefault((vob.cls, vob.name.upper(), self._cell_of(vob.position)), []).append(index)
        self._matched[obj_id] = index
        self._id_of_vob[index] = obj_id

    def remove(self, obj_id):
        index = self._matched.pop(obj_id, None)
        self._ambiguous.pop(obj_id, None)
        self._unmatched.discard(obj_id)
        if index is None:
            return
        vob = self.vobs[index]
        self._grid[(vob.cls, vob.name.upper(), self._cell_of(vob.position))].remove(index)
        self._id_of_vob.pop(index, None)
        self.vobs[index] = None

    def summary(self):
        return {"engine_objects": sum(1 for v in self.vobs if v is not None), "matched": len(self._matched), "ambiguous": len(self._ambiguous),
                "unmatched": len(self._unmatched), "engine_only": self.engine_only, "tolerance": self.tolerance}

    def lookup(self, obj_id):
        if obj_id in self._matched:
            return {"status": "matched", "engine": self.vobs[self._matched[obj_id]].to_json()}
        if obj_id in self._ambiguous:
            return {"status": "ambiguous", "candidates": self._ambiguous[obj_id]}
        if obj_id in self._unmatched:
            return {"status": "unmatched"}
        return {"status": "unknown_id"}

    def resolve_hit(self, cls, name, position):
        """Identyfikator offline VOba trafionego w silniku albo None, gdy nie da się go wskazać jednoznacznie."""
        found = [i for i in self._near(cls, name, position) if self.vobs[i].name == name]
        ids = [self._id_of_vob[i] for i in found if i in self._id_of_vob]
        return ids[0] if len(found) == 1 and len(ids) == 1 else None
