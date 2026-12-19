"""Planowanie synchronizacji podglądu bez przeładowania świata.

Silnik ma wczytaną rewizję A, świat jest w rewizji B. Jeżeli wszystkie zmiany między A i B to przesunięcia, obroty,
usunięcia albo dodania prostych VObów, da się je nanieść w działającej grze poleceniem wtyczki `vob_sync`. W każdym
innym przypadku planer odmawia i program przeładowuje świat w całości. Odmowa jest zawsze bezpieczna.
"""
from .errors import ZbError

# Klasy, których VOb po ustawieniu macierzy wygląda tak samo jak po wczytaniu świata. Poza listą są m.in. movery
# (klatki kluczowe), triggery, strefy i kamery fabularne.
MOVABLE = {"zCVob", "zCVobSpot", "zCVobLight", "zCVobSound", "zCVobSoundDaytime", "oCItem", "oCMobInter", "oCMobBed",
           "oCMobContainer", "oCMobDoor", "oCMobFire", "oCMobSwitch", "oCMobLadder", "oCMobWheel", "oCMOB"}
ADDABLE = {"zCVob"}


class NeedsReload(Exception):
    """Zmiany nie da się nanieść na żywo; komunikat mówi dlaczego."""


def touched_by(command, params, result):
    """Identyfikatory obiektów zmienionych przez polecenie albo None, gdy polecenie wymaga przeładowania świata."""
    if command == "add_object":
        # bbox wyliczany z modelu (defaults.with_defaults) silnik i tak wyznacza z wizualizacji, więc nie wymusza przeładowania.
        extra = set(params.get("properties") or {}) - {"bbox"}
        if params.get("type") in ADDABLE and not params.get("parent_id") and not extra:
            return {result["id"]}
        return None
    if command in ("move_object", "place_on_ground"):
        return None if params.get("with_children") else {params["id"]}
    if command == "rotate_object":
        return {params["id"]}
    if command == "remove_object":
        return None if params.get("recursive") else {params["id"]}
    if command == "set_property" and params.get("field") in ("position", "rotation"):
        return {params["id"]}
    return None


class History:
    """Drzewo rewizji: każda rewizja zna poprzednią i zbiór obiektów, którymi się od niej różni."""

    def __init__(self):
        self._edges = {}

    def record(self, revision, parent, touched):
        self._edges[revision] = (parent, touched)

    def touched_between(self, a, b):
        def chain(revision):
            out = [revision]
            while out[-1] in self._edges:
                out.append(self._edges[out[-1]][0])
            return out

        up_a, up_b = chain(a), chain(b)
        common = next((r for r in up_a if r in set(up_b)), None)
        if common is None:
            raise NeedsReload("rewizje nie mają wspólnej historii")
        ids = set()
        for path in (up_a, up_b):
            for revision in path[:path.index(common)]:
                touched = self._edges[revision][1]
                if touched is None:
                    raise NeedsReload("zmiana dotyczy czegoś więcej niż położenie, dodanie lub usunięcie prostego obiektu")
                ids |= touched
        return ids


def plan(ids, binding, fetch):
    """Operacje vob_sync doprowadzające silnik do stanu opisanego przez fetch(id) (None = obiektu nie ma).

    Zwraca listę (id, operacja), gdzie operacja to lista pól wiersza łatki.
    """
    ops = []
    for obj_id in sorted(ids):
        entry = binding.lookup(obj_id)
        try:
            current = fetch(obj_id)
        except ZbError as e:
            if e.code != "unknown_object":
                raise
            current = None
        status = entry["status"]
        if status in ("ambiguous", "unmatched"):
            raise NeedsReload(f"obiektu {obj_id} nie da się jednoznacznie wskazać w silniku ({status})")
        if status == "matched":
            vob = entry["engine"]
            where = [vob["class"], vob["name"], *vob["position"]]
            if current is None:
                ops.append((obj_id, ["D", *where]))
                continue
            if current["type"] not in MOVABLE or current["type"] != vob["class"]:
                raise NeedsReload(f"klasa {current['type']} nie jest przesuwana na żywo")
            if current.get("children_count"):
                raise NeedsReload(f"obiekt {obj_id} ma dzieci, a silnik przesunąłby je razem z nim")
            if (current.get("name") or "").upper() != vob["name"].upper():
                raise NeedsReload(f"obiekt {obj_id} zmienił nazwę")
            ops.append((obj_id, ["M", *where, *current["rotation"], *current["position"]]))
            continue
        # Identyfikator, którego silnik nie zna: obiekt dodany po wczytaniu podglądu.
        if current is None:
            continue
        if current["type"] not in ADDABLE or current.get("parent_id") or current.get("children_count"):
            raise NeedsReload(f"obiektu {obj_id} ({current['type']}) nie da się dodać na żywo")
        ops.append((obj_id, ["A", current.get("name") or "", current.get("visual") or "", *current["rotation"], *current["position"]]))
    return ops
