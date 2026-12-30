"""Reguły silnika ZenGin sprawdzane na gotowym planie, zanim cokolwiek trafi do gry.

Każda reguła pochodzi z błędu, który kiedyś wyszedł dopiero w silniku (ARCHITECTURE, rozdz. 9). Nowy generator dostaje je za darmo:
wystarczy, że zwraca plan z siatką, operacjami i WayNetem. Reguła to funkcja plan -> [(opis, pozycja albo None)] zarejestrowana pod kodem.
"""
import math
from collections import Counter, defaultdict

from . import interactive
from .mesh import newell

RULES = {}
MAX_CLIMB = 30.5  # stopni: tyle postać wchodzi (E5)
HEAD = (20.0, 260.0)  # dopuszczalna wysokość punktu WayNet nad podłogą
SHOWN = 5  # tyle przykładów jednej reguły trafia do raportu


def rule(code, why):
    def add(function):
        RULES[code] = (why, function)
        return function
    return add


class Surface:
    """Powierzchnie, po których się chodzi: wysokości nad punktem XZ i krawędzie w pobliżu."""

    def __init__(self, faces, cell=400.0):
        self.cell, self.grid = cell, defaultdict(list)
        for material, points, _ in faces:
            if material.upper().startswith(("P:", "ZB_SEA", "ZB_RIVER")):
                continue
            n = newell(points)
            size = math.sqrt(sum(c * c for c in n))
            if size < 1e-6 or -n[1] / size < 0.3:  # strona widoczna jest przeciwna do iloczynu
                continue
            for i in range(int(min(p[0] for p in points) // cell), int(max(p[0] for p in points) // cell) + 1):
                for k in range(int(min(p[2] for p in points) // cell), int(max(p[2] for p in points) // cell) + 1):
                    self.grid[i, k].append((points, n))

    def heights(self, x, z):
        out = []
        for points, n in self.grid.get((int(x // self.cell), int(z // self.cell)), ()):
            sides = [(b[0] - a[0]) * (z - a[2]) - (b[2] - a[2]) * (x - a[0]) for a, b in zip(points, points[1:] + points[:1])]
            if min(sides) >= -1e-3 or max(sides) <= 1e-3:
                a = points[0]
                out.append(a[1] - (n[0] * (x - a[0]) + n[2] * (z - a[2])) / n[1])
        return out

    def corner(self, x, z, y, reach):
        """Odległość XZ do najbliższego wierzchołka powierzchni pod punktem (do 300 niżej)."""
        near = [math.hypot(p[0] - x, p[2] - z) for points, _ in self.grid.get((int(x // self.cell), int(z // self.cell)), ()) for p in points if -300 < p[1] - y < 60]
        return min((d for d in near if d < reach), default=None)


def _starts(plan):
    return [o for o in plan.ops if o["type"] == "zCVobStartpoint"]


@rule("point_on_vertex", "silnik gubi podłoże dokładnie pod wierzchołkiem siatki i postać spada pod teren (E2, E17)")
def _point_on_vertex(plan, surface):
    spots = [(n, p) for n, p in plan.points.items()] + [("punkt startu", o["position"]) for o in _starts(plan)]
    return [(name, p) for name, p in spots if surface.corner(p[0], p[2], p[1], 0.5) is not None]


@rule("point_without_floor", "punkt WayNet wisi w powietrzu albo jest pod podłogą: NPC do niego nie dojdzie")
def _point_without_floor(plan, surface):
    return [(name, p) for name, p in plan.points.items() if not any(HEAD[0] <= p[1] - h <= HEAD[1] for h in surface.heights(p[0], p[2]))]


@rule("start_count", "świat potrzebuje dokładnie jednego punktu startu")
def _start_count(plan, surface):
    n = len(_starts(plan))
    return [] if n == 1 else [(f"punktów startu: {n}", None)]


@rule("portal_pair", "portal to para ścian P:A_B i P:B_A; bez pary sektor nie powstaje")
def _portal_pair(plan, surface):
    count, where = Counter(), {}
    for material, points, _ in plan.mesh.faces:
        if material.upper().startswith("P:"):
            count[material.upper()] += 1
            where[material.upper()] = points[0]
    out = []
    for name, n in sorted(count.items()):
        parts = name[2:].split("_")
        if len(parts) != 2:
            out.append((f"{name}: nazwa sektora nie może zawierać podkreślenia", where[name]))
        elif count.get(f"P:{parts[1]}_{parts[0]}") != n:
            out.append((name, where[name]))
    return out


@rule("edge_too_steep", "postać wchodzi najwyżej pod 30,5 stopnia (E5)")
def _edge_too_steep(plan, surface):
    out = []
    for a, b in plan.edges:
        p, q = plan.points.get(a), plan.points.get(b)
        if p and q and abs(p[1] - q[1]) > 40 and math.degrees(math.atan2(abs(p[1] - q[1]), math.hypot(p[0] - q[0], p[2] - q[2]))) > MAX_CLIMB:
            out.append((f"{a} - {b}", p))
    return out


@rule("edge_to_nowhere", "krawędź WayNet wskazuje punkt, którego nie ma")
def _edge_to_nowhere(plan, surface):
    return [(f"{a} - {b}", None) for a, b in plan.edges if a not in plan.points or b not in plan.points]


@rule("light_field_on", "pole on nie jest zapisywane dla świateł statycznych i save_world odrzuca świat (E2)")
def _light_field_on(plan, surface):
    return [(o["name"] or o["type"], o["position"]) for o in plan.ops if o["type"] == "zCVobLight" and "on" in o["properties"] and o["properties"].get("is_static")]


@rule("object_without_box", "silnik szuka obiektów i rysuje je według bryły: bez niej freepointów i świateł nie widzi, a przedmiotów nie rysuje (E11, E20, E33)")
def _object_without_box(plan, surface):
    out = []
    for o in plan.ops:
        box = o.get("fields", {}).get("bbox")
        needs = o["type"] in ("zCVobSpot", "zCVobStartpoint", "zCVobLight", "oCItem") or (o["visual"] and plan.models)
        if needs and (not box or any(not box["min"][i] - 1 <= o["position"][i] <= box["max"][i] + 1 for i in range(3)) and o["type"] != "zCVob" and not o["visual"]):
            out.append((o["name"] or o["visual"] or o["type"], o["position"]))
    return out


@rule("bad_face", "zdegenerowana ściana znika przy kompilacji i zostawia dziurę")
def _bad_face(plan, surface):
    return [(m, p[0]) for m, p, uv in plan.mesh.faces if len(p) < 3 or len(uv) != len(p) or sum(c * c for c in newell(p)) < 1e-4 or not all(math.isfinite(c) for q in (*p, *uv) for c in q)]


@rule("fog_beyond_world", "teren za mgłą nie jest rysowany; zasięg musi objąć wyspę, a kończyć się przed krawędzią morza (E26)")
def _fog_beyond_world(plan, surface):
    reach = max((abs(c) for m, points, _ in plan.mesh.faces if m == "ZB_SEA" for p in points for c in (p[0], p[2])), default=None)
    out = []
    for o in plan.ops:
        far = o["properties"].get("range_center")
        if o["type"] == "zCZoneZFogDefault" and reach and far and not plan.terrain.half * 0.9 < far < reach:
            out.append((f"zasięg {far:g}, krawędź morza {reach:g}", None))
    return out


@rule("interactive_without_states", "obiekt interaktywny z zerem stanów jest atrapą: postać siada i od razu wstaje, skrzynia się nie otwiera (E33)")
def _interactive_without_states(plan, surface):
    return [(o["visual"] or o["type"], o["position"]) for o in plan.ops if o["type"].startswith("oCMob") and not o["properties"].get("state_count")]


@rule("mover_first_key", "pierwszy klucz movera musi być jego położeniem w świecie, z obrotem odwrotnym do macierzy obiektu; inaczej silnik przestawi go po wczytaniu (E34)")
def _mover_first_key(plan, surface):
    out = []
    for o in plan.ops:
        keys = o["properties"].get("keyframes") if o["type"] == "zCMover" else None
        if keys:
            x, y, z, w = keys[0]["rotation"]
            inverse = (1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y), 2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x), 2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y))
            if math.dist(keys[0]["position"], o["position"]) > 1 or max(abs(a - b) for a, b in zip(inverse, o["rotation"])) > 0.01:
                out.append((o["name"] or o["visual"], o["position"]))
    return out


@rule("mover_stuck", "mover z cd_static blokuje się o posadzkę i ściany, a z react_to_on_touch rusza od dotknięcia; w oryginałach 150 z 150 ma cd_static wyłączone (E34)")
def _mover_stuck(plan, surface):
    return [(o["name"] or o["visual"], o["position"]) for o in plan.ops if o["type"] == "zCMover" and (o["fields"].get("cd_static") or o["properties"].get("react_to_on_touch"))]


@rule("interactive_wrong_class", "model interaktywny z inną klasą lub bez wymaganych pól niż w oryginalnych światach nie działa jak w grze (E32)")
def _interactive_wrong_class(plan, surface):
    out = []
    chests = {v for pair in interactive.CHESTS.values() for v in pair}
    for o in plan.ops:
        visual = (o["visual"] or "").upper()
        if visual in chests:
            good = o["type"] == "oCMobContainer" and ("LOCKED" in visual) == bool(o["properties"].get("locked"))
        elif visual in interactive.RECIPES:
            cls, fields = interactive.RECIPES[visual]
            good = o["type"] == cls and all(str(o["properties"].get(k, "")).upper() == str(v).upper() for k, v in fields.items())
        else:
            continue
        if not good:
            out.append((f"{visual} jako {o['type']}", o["position"]))
    return out


def check(plan):
    """[{code, why, count, examples: [{what, position}]}] dla złamanych reguł; pusta lista: plan jest zgodny ze wszystkimi."""
    surface, out = Surface(plan.mesh.faces), []
    for code, (why, function) in RULES.items():
        found = function(plan, surface)
        if found:
            out.append({"code": code, "why": why, "count": len(found),
                        "examples": [{"what": what, "position": [round(c, 1) for c in p] if p else None} for what, p in found[:SHOWN]]})
    return out
