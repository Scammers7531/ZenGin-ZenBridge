"""Źródłowa geometria poziomu: ściany z materiałem i UV, edycja oraz zapis 3DS dla kompilatora silnika.

Skompilowany świat ZenGin zawiera siatkę pociętą przez BSP, lightmapy i drzewo. Edycja odbywa się na postaci źródłowej
(lista wypukłych ścian), którą oryginalny silnik kompiluje od nowa - tak samo jak Spacer kompiluje plik 3DS.

Konwencje:
  * współrzędne ZenGin: lewoskrętne, Y w górę;
  * kolejność wierzchołków jak w siatce ZenGin: iloczyn wektorowy (b-a)x(c-a) wskazuje PRZECIWNIE do strony widocznej;
  * UV jak w siatce ZenGin (v w dół obrazu).
"""
import math
import re
import struct

from .errors import ZbError

DEFAULT_UV_SCALE = 256.0       # jednostek świata na jedno powtórzenie tekstury
MAX_TRIANGLES_PER_OBJECT = 20000  # 3DS liczy wierzchołki i ściany obiektu w u16
MAX_MATERIAL_NAME = 255  # NEWWORLD ma materiał nazwany pełną ścieżką z dysku twórców (89 znaków)
_SECTOR_NAME = re.compile(r"^[A-Z0-9]+$")


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _newell(points):
    """Wektor powierzchni wielokąta (dwukrotność pola) w konwencji prawoskrętnej; odporny na punkty współliniowe."""
    x = y = z = 0.0
    for i, a in enumerate(points):
        b = points[(i + 1) % len(points)]
        x += (a[1] - b[1]) * (a[2] + b[2])
        y += (a[2] - b[2]) * (a[0] + b[0])
        z += (a[0] - b[0]) * (a[1] + b[1])
    return (x, y, z)


def facing_of(points):
    """Jednostkowa normalna strony widocznej albo None dla ściany bez pola."""
    n = _newell(points)
    length = math.sqrt(_dot(n, n))
    if length < 1e-6:
        return None
    return (-n[0] / length, -n[1] / length, -n[2] / length)


def planar_uv(points, facing, scale):
    """UV z rzutu na płaszczyznę świata; ciągłe między sąsiednimi ścianami o tej samej orientacji."""
    ax, ay, az = (abs(c) for c in facing)
    if ay >= ax and ay >= az:
        return [(p[0] / scale, -p[2] / scale) for p in points]
    if ax >= az:
        return [(p[2] / scale, -p[1] / scale) for p in points]
    return [(p[0] / scale, -p[1] / scale) for p in points]


def texture_for(material):
    if material.upper().startswith(("P:", "PN:", "PI:")) or material.upper() == "GHOSTOCCLUDER":
        return ""
    return material + ".TGA"


class Face:
    __slots__ = ("id", "material", "points", "uv")

    def __init__(self, id, material, points, uv):
        self.id, self.material, self.points, self.uv = id, material, points, uv

    def to_json(self):
        f = facing_of(self.points)
        return {"id": self.id, "material": self.material, "vertices": [list(p) for p in self.points],
                "uv": [list(t) for t in self.uv], "facing": [round(c, 4) for c in f] if f else None}


# Właściwości materiału, które kompilator może nadać: typ logiczny albo zakres liczby. Koloru tu nie ma: silnik liczy go z tekstury.
MATERIAL_PROPERTIES = {"disable_collision": bool, "disable_lightmap": bool, "dont_collapse": bool, "force_occluder": bool, "ignore_sun": bool,
                       "smooth_angle": (0, 360), "texture_anim_fps": (0, 1000), "group": (0, 6), "alpha_func": (0, 6),
                       "texture_scale": ((-1e6, 1e6), 2), "default_mapping": ((-1e6, 1e6), 2),
                       "texture_anim_map_mode": (0, 1), "texture_anim_map_dir": ((-1000, 1000), 2),
                       "environment_mapping": bool, "environment_mapping_strength": (0, 1), "detail_object_scale": (0, 1000), "detail_object": str,
                       "wave_mode": (0, 7), "wave_speed": (0, 3), "wave_max_amplitude": (0, 10000), "wave_grid_size": (0, 100000)}
# Pola liczbowe, które silnik trzyma jako wyliczenie: ułamek zostałby po cichu obcięty.
WHOLE_NUMBERS = {"group", "alpha_func", "texture_anim_map_mode", "wave_mode", "wave_speed"}

# Grupy materiału wg zMAT_GROUP silnika (ZenKit: MaterialGroup); liczba to wartość enum.
MATERIAL_GROUPS = {"UNDEFINED": 0, "METAL": 1, "STONE": 2, "WOOD": 3, "EARTH": 4, "WATER": 5, "SNOW": 6}


def _material_group(value):
    """Grupa materiału: nazwa z MATERIAL_GROUPS (bez względu na wielkość liter) albo liczba całkowita; zakres sprawdza set_properties."""
    if isinstance(value, str) and value.upper() in MATERIAL_GROUPS:
        return MATERIAL_GROUPS[value.upper()]
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    raise ZbError("invalid_params", "niepoprawna grupa materiału", {"field": "group", "value": value, "supported": sorted(MATERIAL_GROUPS)})


class SourceMesh:
    """Geometria źródłowa z historią zmian. Ściany są niemodyfikowalne: zmiana tworzy nowy obiekt Face o tym samym id."""

    def __init__(self):
        self.faces = {}
        self.textures = {}  # materiał -> nazwa pliku tekstury
        self.properties = {}  # materiał (wielkimi literami) -> właściwości nadawane przy kompilacji
        self._next_id = 1
        self._undo = []

    # ------------------------------------------------------------- historia

    def checkpoint(self):
        self._undo.append((dict(self.faces), dict(self.textures), dict(self.properties), self._next_id))
        del self._undo[:-20]

    def undo(self):
        if not self._undo:
            raise ZbError("nothing_to_undo", "nie ma zmian geometrii do cofnięcia")
        self.faces, self.textures, self.properties, self._next_id = self._undo.pop()

    # ------------------------------------------------------------ tworzenie

    def _new(self, material, points, uv):
        face = Face(self._next_id, material, tuple(points), tuple(uv))
        self.faces[face.id] = face
        self._next_id += 1
        if material not in self.textures:  # setdefault liczyłby texture_for przy każdej ścianie (setki tysięcy razy w dużym świecie)
            self.textures[material] = texture_for(material)
        return face.id

    def add_face(self, material, vertices, facing=None, uv=None, uv_scale=DEFAULT_UV_SCALE):
        _check_material(material)
        points = [_point(v) for v in vertices]
        if len(points) < 3:
            raise ZbError("invalid_geometry", "ściana wymaga co najmniej trzech wierzchołków")
        normal = facing_of(points)
        if normal is None:
            raise ZbError("invalid_geometry", "ściana ma zerowe pole", {"vertices": vertices})
        offset = max(abs(_dot(_sub(p, points[0]), normal)) for p in points)
        if offset > 1.0:
            raise ZbError("invalid_geometry", "wierzchołki ściany nie leżą w jednej płaszczyźnie; podziel ją na trójkąty", {"deviation": round(offset, 2)})
        if not _convex(points, normal):
            raise ZbError("invalid_geometry", "ściana nie jest wypukła; podziel ją na wypukłe części", {"vertices": vertices})
        if uv is not None:
            if len(uv) != len(points) or any(len(t) != 2 for t in uv):
                raise ZbError("invalid_geometry", "uv musi mieć po jednej parze [u,v] na wierzchołek")
            tex = [(float(t[0]), float(t[1])) for t in uv]
        else:
            tex = None
        if facing is not None:
            wanted = _point(facing)
            agreement = _dot(normal, wanted)
            if abs(agreement) < 1e-6:
                raise ZbError("invalid_geometry", "facing leży w płaszczyźnie ściany", {"facing": facing})
            if agreement < 0:
                points.reverse()
                if tex:
                    tex.reverse()
                normal = (-normal[0], -normal[1], -normal[2])
        if tex is None:
            tex = planar_uv(points, normal, float(uv_scale))
        return self._new(material, points, tex)

    def add_box(self, lo, hi, material, inward=False, skip=(), materials=None, uv_scale=DEFAULT_UV_SCALE):
        """Prostopadłościan: inward=True daje ściany widoczne od środka (pomieszczenie), False od zewnątrz (bryła)."""
        lo, hi = _point(lo), _point(hi)
        if any(a >= b for a, b in zip(lo, hi)):
            raise ZbError("invalid_geometry", "min musi być mniejsze od max na każdej osi")
        sides = {"-x": (0, lo[0], -1), "+x": (0, hi[0], 1), "-y": (1, lo[1], -1), "+y": (1, hi[1], 1), "-z": (2, lo[2], -1), "+z": (2, hi[2], 1)}
        unknown = (set(skip) | set(materials or {})) - set(sides)
        if unknown:
            raise ZbError("invalid_params", "strony bryły to -x +x -y +y -z +z", {"unknown": sorted(unknown)})
        ids = {}
        for side, (axis, value, sign) in sides.items():
            if side in skip:
                continue
            u, v = [a for a in range(3) if a != axis]
            corners = []
            for cu, cv in ((lo[u], lo[v]), (hi[u], lo[v]), (hi[u], hi[v]), (lo[u], hi[v])):
                p = [0.0, 0.0, 0.0]
                p[axis], p[u], p[v] = value, cu, cv
                corners.append(p)
            facing = [0.0, 0.0, 0.0]
            facing[axis] = float(-sign if inward else sign)
            ids[side] = self.add_face((materials or {}).get(side, material), corners, facing, uv_scale=uv_scale)
        return ids

    def add_portal(self, vertices, facing, front, back):
        """Para ścian portalu. front: nazwa sektora po stronie wskazanej przez facing, back: po drugiej; '' = na zewnątrz."""
        front, back = front.upper(), back.upper()
        for name in (front, back):
            if name and not _SECTOR_NAME.match(name):
                raise ZbError("invalid_params", "nazwa sektora: wielkie litery i cyfry, bez _ i spacji", {"sector": name})
        if front == back:
            raise ZbError("invalid_params", "portal musi łączyć dwa różne obszary", {"front": front, "back": back})
        reverse = [-c for c in _point(facing)]
        a = self.add_face(f"P:{front}_{back}", vertices, facing)
        b = self.add_face(f"P:{back}_{front}", vertices, reverse)
        return [a, b]

    # ------------------------------------------------------------- wybieranie

    def select(self, ids=None, material=None, box_min=None, box_max=None, touching=False):
        if ids is None and material is None and box_min is None and box_max is None:
            raise ZbError("invalid_params", "wskaż ściany: ids, material albo box_min i box_max")
        if (box_min is None) != (box_max is None):
            raise ZbError("invalid_params", "box_min i box_max podaje się razem")
        if ids is not None:
            missing = [i for i in ids if i not in self.faces]
            if missing:
                raise ZbError("face_not_found", "ściany o tych identyfikatorach nie istnieją", {"ids": missing[:20]})
            faces = [self.faces[i] for i in dict.fromkeys(ids)]
        else:
            faces = list(self.faces.values())
        if material is not None:
            key = material.upper()
            faces = [f for f in faces if f.material.upper() == key]
        if box_min is not None:
            lo, hi = _point(box_min), _point(box_max)
            if touching:  # ściany, których prostopadłościan otaczający przecina bryłę (teren to duże trójkąty, więc "w całości" często nic nie daje)
                faces = [f for f in faces if all(min(p[i] for p in f.points) <= hi[i] and max(p[i] for p in f.points) >= lo[i] for i in range(3))]
            else:
                faces = [f for f in faces if all(lo[i] <= p[i] <= hi[i] for p in f.points for i in range(3))]
        return faces

    # --------------------------------------------------------------- zmiany

    def remove(self, faces):
        for f in faces:
            del self.faces[f.id]

    def set_material(self, faces, material):
        _check_material(material)
        self.textures.setdefault(material, texture_for(material))
        for f in faces:
            self.faces[f.id] = Face(f.id, material, f.points, f.uv)

    def set_properties(self, material, properties):
        if not isinstance(properties, dict) or not properties:
            raise ZbError("invalid_params", "properties musi być niepustym obiektem {pole: wartość}")
        if "group" in properties:
            properties = {**properties, "group": _material_group(properties["group"])}
        for field, value in properties.items():
            kind = MATERIAL_PROPERTIES.get(field)

            def in_range(v, limits, whole=field in WHOLE_NUMBERS):
                return isinstance(v, int if whole else (int, float)) and not isinstance(v, bool) and limits[0] <= v <= limits[1]  # NaN nie przechodzi
            if kind is None:
                raise ZbError("invalid_params", "nieobsługiwana właściwość materiału", {"field": field, "supported": sorted(MATERIAL_PROPERTIES)})
            if kind is bool:
                valid = isinstance(value, bool)
            elif kind is str:
                valid = isinstance(value, str) and len(value) <= 255 and value.isprintable() and "\t" not in value
            elif isinstance(kind[0], tuple):
                valid = isinstance(value, (list, tuple)) and len(value) == kind[1] and all(in_range(v, kind[0]) for v in value)
            else:
                valid = in_range(value, kind)
            if not valid:
                raise ZbError("invalid_params", "niepoprawna wartość właściwości materiału", {"field": field, "value": value})
        key = material.upper()
        self.properties[key] = {**self.properties.get(key, {}), **properties}

    def set_uv(self, faces, scale=None, offset=(0.0, 0.0)):
        for f in faces:
            uv = planar_uv(f.points, facing_of(f.points) or (0, 1, 0), float(scale)) if scale else list(f.uv)
            self.faces[f.id] = Face(f.id, f.material, f.points, tuple((u + offset[0], v + offset[1]) for u, v in uv))

    def map_uv(self, faces, mode, group="selection", axis=None, scale=None, repeat=None, degrees=0.0, factor=None, flip=None, source=None):
        """Narzędzia UV. mode:
        planar: jeden wspólny rzut na płaszczyznę (axis x/y/z albo średni kierunek ścian), scale jednostek na powtórzenie;
        box: każda ściana rzutowana wzdłuż swojej najbliższej osi, ciągłe między ścianami tej samej orientacji;
        fit: dopasowanie do repeat [u, v] powtórzeń tekstury, wspólnie (group=selection) albo dla każdej ściany (group=face);
        align: obrót tak, żeby najdłuższa krawędź ściany biegła wzdłuż U, z zachowaniem gęstości;
        rotate, scale, flip: przekształcenie obecnych UV wokół ich środka (degrees, factor [u, v], flip "u" albo "v");
        continue: przedłużenie mapowania ściany source na wskazane ściany leżące w jej płaszczyźnie lub za krawędzią."""
        if not faces:
            return 0
        scale = float(scale) if scale else DEFAULT_UV_SCALE
        if not math.isfinite(scale) or scale <= 0:
            raise ZbError("invalid_params", "scale musi być dodatnie")
        groups = [[f] for f in faces] if group == "face" else [list(faces)]
        if group not in ("face", "selection"):
            raise ZbError("invalid_params", "group: selection albo face", {"group": group})
        new = {}

        def frame(normal):
            """Dwie osie płaszczyzny o normalnej `normal`: U poziomo (gdy się da), V w dół obrazu."""
            up = (0.0, 1.0, 0.0) if abs(normal[1]) < 0.999 else (0.0, 0.0, 1.0)
            u = _cross(up, normal)
            length = math.sqrt(_dot(u, u))
            u = tuple(c / length for c in u)
            v = _cross(normal, u)
            return u, tuple(-c for c in v)

        def centred(uvs, change):
            cu = (min(t[0] for t in uvs) + max(t[0] for t in uvs)) / 2
            cv = (min(t[1] for t in uvs) + max(t[1] for t in uvs)) / 2
            return [tuple(c + d for c, d in zip((cu, cv), change(t[0] - cu, t[1] - cv))) for t in uvs]

        for members in groups:
            if mode == "planar":
                if axis is None:
                    total = [0.0, 0.0, 0.0]
                    for f in members:
                        n = _newell(f.points)
                        total = [a - b for a, b in zip(total, n)]
                    length = math.sqrt(_dot(total, total))
                    if length < 1e-6:
                        raise ZbError("invalid_params", "ściany patrzą w przeciwne strony, więc nie mają wspólnego kierunku; podaj axis x, y albo z")
                    normal = tuple(c / length for c in total)
                elif axis in ("x", "y", "z"):
                    normal = tuple(1.0 if a == axis else 0.0 for a in "xyz")
                else:
                    raise ZbError("invalid_params", "axis: x, y albo z", {"axis": axis})
                u, v = frame(normal)
                uvs = {f.id: [(_dot(p, u) / scale, _dot(p, v) / scale) for p in f.points] for f in members}
            elif mode == "box":
                uvs = {f.id: planar_uv(f.points, facing_of(f.points) or (0, 1, 0), scale) for f in members}
            elif mode == "align":
                uvs = {}
                for f in members:
                    pts = f.points
                    i = max(range(len(pts)), key=lambda k: math.dist(pts[k], pts[(k + 1) % len(pts)]))
                    edge = _sub(pts[(i + 1) % len(pts)], pts[i])
                    length = math.sqrt(_dot(edge, edge))
                    u = tuple(c / length for c in edge)
                    v = _cross(u, facing_of(pts) or (0.0, 1.0, 0.0))
                    if v[1] > 1e-6:  # V rośnie w dół obrazu, więc na ścianie ma wskazywać w dół świata
                        u, v = tuple(-c for c in u), tuple(-c for c in v)
                    uvs[f.id] = [(_dot(_sub(p, pts[i]), u) / scale, _dot(_sub(p, pts[i]), v) / scale) for p in pts]
            elif mode == "continue":
                base = self.faces.get(source)
                if base is None:
                    raise ZbError("invalid_params", "continue wymaga source: identyfikatora ściany wzorcowej", {"source": source})
                uvs = {f.id: _continue_uv(base, f) for f in members if f.id != base.id}
            elif mode in ("fit", "rotate", "scale", "flip"):
                flat = [t for f in members for t in f.uv]
                if mode == "fit":
                    ru, rv = _pair(repeat if repeat is not None else (1.0, 1.0), "repeat")
                    lo, hi = [min(t[k] for t in flat) for k in (0, 1)], [max(t[k] for t in flat) for k in (0, 1)]
                    if hi[0] - lo[0] < 1e-9 or hi[1] - lo[1] < 1e-9:
                        raise ZbError("invalid_params", "obecne UV nie mają rozmiaru w jednym z kierunków; najpierw planar albo box")
                    moved = [((t[0] - lo[0]) / (hi[0] - lo[0]) * ru, (t[1] - lo[1]) / (hi[1] - lo[1]) * rv) for t in flat]
                elif mode == "rotate":
                    c, s = math.cos(math.radians(float(degrees))), math.sin(math.radians(float(degrees)))
                    moved = centred(flat, lambda x, y: (x * c - y * s, x * s + y * c))
                elif mode == "scale":
                    fu, fv = _pair(factor, "factor")
                    moved = centred(flat, lambda x, y: (x * fu, y * fv))
                else:
                    if flip not in ("u", "v"):
                        raise ZbError("invalid_params", "flip: u albo v", {"flip": flip})
                    moved = centred(flat, lambda x, y: (-x, y) if flip == "u" else (x, -y))
                uvs, k = {}, 0
                for f in members:
                    uvs[f.id] = moved[k:k + len(f.uv)]
                    k += len(f.uv)
            else:
                raise ZbError("invalid_params", "mode: planar, box, fit, align, rotate, scale, flip albo continue", {"mode": mode})
            new.update(uvs)
        for f in faces:
            if f.id in new:
                if any(not math.isfinite(c) or abs(c) > 1e6 for t in new[f.id] for c in t):
                    raise ZbError("invalid_params", "wynikowe UV są poza zakresem", {"face": f.id})
                self.faces[f.id] = Face(f.id, f.material, f.points, tuple(tuple(t) for t in new[f.id]))
        return len(new)

    def transform(self, faces, translate=(0.0, 0.0, 0.0), yaw=0.0, scale=1.0, pivot=None):
        if scale <= 0:
            raise ZbError("invalid_params", "scale musi być dodatnie")
        t = _point(translate)
        if pivot is None:
            pts = [p for f in faces for p in f.points]
            pivot = [(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)] if pts else [0, 0, 0]
        c = _point(pivot)
        s, k = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))

        def move(p):
            x, y, z = ((p[i] - c[i]) * scale for i in range(3))
            return (c[0] + x * k + z * s + t[0], c[1] + y + t[1], c[2] - x * s + z * k + t[2])

        for f in faces:
            self.faces[f.id] = Face(f.id, f.material, tuple(move(p) for p in f.points), f.uv)

    def move_vertices(self, moves, tolerance=0.5):
        """Przesuwa wierzchołki wskazane pozycją, we wszystkich ścianach naraz - sąsiednie ściany się nie rozchodzą."""
        pairs = [(_point(m["from"]), _point(m["to"])) for m in moves]
        hits = [0] * len(pairs)
        changed = []
        for f in self.faces.values():
            points, touched = [], False
            for p in f.points:
                for n, (src, dst) in enumerate(pairs):
                    if all(abs(p[i] - src[i]) <= tolerance for i in range(3)):
                        p, touched = dst, True
                        hits[n] += 1
                        break
                points.append(p)
            if touched:
                normal = facing_of(points)
                if normal is None or max(abs(_dot(_sub(q, points[0]), normal)) for q in points) > 1.0:
                    raise ZbError("invalid_geometry", "po przesunięciu ściana przestałaby być płaska albo straciła pole; podziel ją najpierw na trójkąty", {"face": f.id})
                changed.append(Face(f.id, f.material, tuple(points), f.uv))
        missing = [list(pairs[n][0]) for n, h in enumerate(hits) if not h]
        if missing:
            raise ZbError("vertex_not_found", "w geometrii nie ma wierzchołków w podanych miejscach", {"from": missing[:20]})
        for f in changed:
            self.faces[f.id] = f
        return len(changed)

    # ------------------------------------------------------------- opis

    def summary(self):
        materials = {}
        lo, hi = [math.inf] * 3, [-math.inf] * 3
        for f in self.faces.values():
            materials[f.material] = materials.get(f.material, 0) + 1
            for p in f.points:
                for i in range(3):
                    if p[i] < lo[i]:
                        lo[i] = p[i]
                    if p[i] > hi[i]:
                        hi[i] = p[i]
        sectors = {}
        for name in materials:
            if name.upper().startswith("P:") and "_" in name:
                for side in name[2:].upper().split("_", 1):
                    if side:
                        sectors[side] = sectors.get(side, 0) + materials[name]
        return {"faces": len(self.faces), "materials": len(materials), "portal_sectors": sorted(sectors),
                "bounding_box": {"min": lo, "max": hi} if self.faces else None}

    def validate(self):
        problems = []
        portals = {}
        for f in self.faces.values():
            if facing_of(f.points) is None:
                problems.append({"severity": "warning", "problem": "degenerate_face", "face": f.id})
            name = f.material.upper()
            if name.startswith("P:"):
                sides = name[2:].split("_", 1)
                if len(sides) != 2 or sides[0] == sides[1]:
                    problems.append({"severity": "error", "problem": "portal_name", "face": f.id, "material": f.material,
                                     "hint": "portal nazywa się P:<sektor po stronie widocznej>_<sektor po drugiej stronie>; zewnętrze to pusta nazwa"})
                else:
                    portals.setdefault(tuple(sides), []).append(f.id)
            elif name.startswith("S:"):
                problems.append({"severity": "error", "problem": "sector_prefix", "face": f.id, "material": f.material,
                                 "hint": "prefiks S:<sektor>_ nadaje kompilator; w źródle użyj nazwy bez prefiksu"})
            elif not self.textures.get(f.material) and texture_for(f.material):
                problems.append({"severity": "warning", "problem": "material_without_texture", "face": f.id, "material": f.material})
        for (a, b), ids in portals.items():
            if (b, a) not in portals:
                problems.append({"severity": "error", "problem": "portal_without_pair", "faces": ids[:20], "material": f"P:{a}_{b}",
                                 "hint": f"dodaj ścianę P:{b}_{a} o odwrotnej orientacji (geometry_add_portal tworzy obie)"})
        if not self.faces:
            problems.append({"severity": "error", "problem": "empty_geometry"})
        return problems


def _pair(value, label):
    if not (isinstance(value, (list, tuple)) and len(value) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v != 0 for v in value)):
        raise ZbError("invalid_params", f"{label}: [u, v], dwie liczby różne od zera", {label: value})
    return float(value[0]), float(value[1])


def _continue_uv(base, face):
    """UV ściany `face` jako przedłużenie mapowania `base`. Za krawędzią (inna płaszczyzna) ściana jest rozwijana wokół wspólnej krawędzi."""
    normal = facing_of(base.points)
    # odwzorowanie afiniczne płaszczyzny base: uv = uv0 + (p - p0)·gu, (p - p0)·gv
    p0, t0 = base.points[0], base.uv[0]
    best = max(((i, j) for i in range(1, len(base.points)) for j in range(i + 1, len(base.points))),
               key=lambda ij: _dot(*(2 * [_cross(_sub(base.points[ij[0]], p0), _sub(base.points[ij[1]], p0))])))
    a, b = _sub(base.points[best[0]], p0), _sub(base.points[best[1]], p0)
    aa, ab, bb = _dot(a, a), _dot(a, b), _dot(b, b)
    det = aa * bb - ab * ab
    if normal is None or det < 1e-9:
        raise ZbError("invalid_geometry", "ściana wzorcowa nie ma pola", {"face": base.id})

    def mapped(p):
        d = _sub(p, p0)
        x, y = _dot(d, a), _dot(d, b)
        s, t = (x * bb - y * ab) / det, (y * aa - x * ab) / det
        return tuple(t0[k] + s * (base.uv[best[0]][k] - t0[k]) + t * (base.uv[best[1]][k] - t0[k]) for k in (0, 1))

    other = facing_of(face.points)
    if other is not None and _dot(other, normal) < 0.9999:
        shared = [p for p in face.points if any(math.dist(p, q) < 0.5 for q in base.points)]
        if len(shared) < 2:
            raise ZbError("invalid_params", "ściana nie leży w płaszczyźnie wzorca i nie ma z nim wspólnej krawędzi", {"face": face.id, "source": base.id})
        origin, axis = shared[0], _sub(shared[1], shared[0])
        length = math.sqrt(_dot(axis, axis))
        axis = tuple(c / length for c in axis)
        # składowa prostopadła do krawędzi: w płaszczyźnie face -> ten sam odcinek w płaszczyźnie base, po drugiej stronie krawędzi
        inward = _cross(other, axis)
        middle = tuple(sum(p[k] for p in face.points) / len(face.points) for k in range(3))
        if _dot(_sub(middle, origin), inward) < 0:
            inward = tuple(-c for c in inward)
        outward = _cross(normal, axis)
        centre = tuple(sum(p[k] for p in base.points) / len(base.points) for k in range(3))
        if _dot(_sub(centre, origin), outward) > 0:
            outward = tuple(-c for c in outward)

        def unfold(p):
            d = _sub(p, origin)
            along, across = _dot(d, axis), _dot(d, inward)
            return tuple(origin[k] + axis[k] * along + outward[k] * across for k in range(3))
        return [mapped(unfold(p)) for p in face.points]
    return [mapped(p) for p in face.points]


def _check_material(name):
    # Spacje są dozwolone: oryginalne światy mają takie materiały.
    if not isinstance(name, str) or not name.strip() or len(name) > MAX_MATERIAL_NAME or any(ord(c) < 32 or ord(c) > 126 for c in name):
        raise ZbError("invalid_params", f"nazwa materiału: 1-{MAX_MATERIAL_NAME} drukowalne znaki ASCII", {"material": name})


def _point(v):
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        raise ZbError("invalid_params", "punkt musi mieć postać [x, y, z]", {"value": v})
    out = tuple(float(c) for c in v)
    if not all(math.isfinite(c) and abs(c) < 1e7 for c in out):
        raise ZbError("invalid_params", "współrzędna poza zakresem", {"value": list(v)})
    return out


def _convex(points, facing):
    n = len(points)
    for i in range(n):
        a, b, c = points[i], points[(i + 1) % n], points[(i + 2) % n]
        e1, e2 = _sub(b, a), _sub(c, b)
        turn = _dot(_cross(e1, e2), facing)
        if turn > 1e-3 * math.sqrt(_dot(e1, e1) * _dot(e2, e2)):
            return False
    return True


# ------------------------------------------------------------------------ OBJ


def read_obj(path, mesh, offset=(0.0, 0.0, 0.0), scale=1.0, flip=False, material_map=None, default_material=None, exact_textures=False):
    """Dodaje ściany z pliku OBJ (z MTL obok, jeśli jest). Zwraca (dodane, pominięte bez pola).

    exact_textures: MTL opisuje świat, więc materiał bez map_Kd naprawdę nie ma tekstury (FELS, _NIXDRAUF, SUN_BLOCKER_2000). Bez tego
    dostawał nazwę materiału z .TGA i kompilacja zapisywała w świecie nieistniejącą teksturę i kolor wyliczony przez silnik.
    Dla plików użytkownika zostaje domysł, bo eksportery często pomijają map_Kd.

    Pętla jest zoptymalizowana pod duże światy (geometry_open na NEWWORLD czyta ok. 460 tys. ścian): trójkąty idą ścieżką bez list
    pośrednich i bez Newella, reszta (czworokąty i więcej) ogólną gałęzią; oba warianty dają te same ściany (test_geometry_read_obj)."""
    verts, texcoords, added, skipped = [], [], 0, 0
    material = default_material
    ox, oy, oz = _point(offset)
    identity = scale == 1.0 and ox == 0.0 and oy == 0.0 and oz == 0.0
    mapping = material_map or {}
    faces, textures, new_id = mesh.faces, mesh.textures, mesh._next_id
    seen_usemtl = False
    with open(path, encoding="latin-1") as f:
        for line in f:
            parts = line.split()
            if not parts:
                continue
            key = parts[0]
            if key == "f":
                if material is None:
                    raise ZbError("invalid_geometry", "plik OBJ ma ściany bez materiału; podaj default_material")
                n = len(parts)
                if n == 4:
                    corners = [c.split("/") for c in parts[1:]]
                    vi = [int(c[0]) for c in corners]
                    pa, pb, pc = (verts[i - 1 if i > 0 else i] for i in vi)
                    has_uv = all(len(c) > 1 and c[1] for c in corners)
                    if has_uv:
                        uvs = [texcoords[int(c[1]) - 1 if int(c[1]) > 0 else int(c[1])] for c in corners]
                    if flip:
                        pa, pc = pc, pa
                        if has_uv:
                            uvs.reverse()
                    # Newell trójkąta to iloczyn wektorowy (b-a)x(c-a); odrzucamy ściany o długości < 1e-6 jak facing_of
                    ux, uy, uz = pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2]
                    wx, wy, wz = pc[0] - pa[0], pc[1] - pa[1], pc[2] - pa[2]
                    cx, cy, cz = uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx
                    if cx * cx + cy * cy + cz * cz < 1e-12:
                        skipped += 1
                        continue
                    points = (pa, pb, pc)
                    if has_uv:
                        uv = tuple(uvs)
                    else:
                        uv = tuple(planar_uv(points, facing_of(points), DEFAULT_UV_SCALE))
                    faces[new_id] = Face(new_id, material, points, uv)
                    new_id += 1
                    added += 1
                    continue
                points, uv = [], []
                for corner in parts[1:]:
                    idx = corner.split("/")
                    vi = int(idx[0])
                    points.append(verts[vi - 1 if vi > 0 else vi])
                    if len(idx) > 1 and idx[1]:
                        ti = int(idx[1])
                        uv.append(texcoords[ti - 1 if ti > 0 else ti])
                if flip:
                    points.reverse()
                    uv.reverse()
                normal = facing_of(points)
                if normal is None:
                    skipped += 1
                    continue
                faces[new_id] = Face(new_id, material, tuple(points), tuple(uv if len(uv) == len(points) else planar_uv(points, normal, DEFAULT_UV_SCALE)))
                new_id += 1
                added += 1
            elif key == "v":
                x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
                verts.append((x, y, z) if identity else (x * scale + ox, y * scale + oy, z * scale + oz))
            elif key == "vt":
                texcoords.append((float(parts[1]), 1.0 - float(parts[2]) if len(parts) > 2 else 0.0))
            elif key == "mtllib":
                _read_mtl(path.parent / line.split(None, 1)[1].strip(), mesh, mapping, exact_textures)
            elif key == "usemtl":
                raw = line.split(None, 1)[1].strip()
                if not seen_usemtl and added and default_material is not None and default_material not in textures:
                    textures[default_material] = texture_for(default_material)  # ściany sprzed pierwszego usemtl mają materiał domyślny
                seen_usemtl = True
                material = mapping.get(raw, raw)
                _check_material(material)
                if material not in textures:
                    textures[material] = texture_for(material)
    if not seen_usemtl and added and default_material is not None and default_material not in textures:
        textures[default_material] = texture_for(default_material)
    mesh._next_id = new_id
    return added, skipped


def _read_mtl(path, mesh, mapping, exact_textures=False):
    if not path.is_file():
        return
    name = None
    with open(path, encoding="latin-1") as f:
        for line in f:
            parts = line.split(None, 1)
            if len(parts) < 2:
                continue
            if parts[0] == "newmtl":
                raw = parts[1].strip()
                name = mapping.get(raw, raw)
                if exact_textures:
                    mesh.textures.setdefault(name, "")
            elif parts[0] == "map_Kd" and name:
                mesh.textures[name] = parts[1].strip().replace("\\", "/").rsplit("/", 1)[-1]


def write_obj(path, mesh):
    mtl = path.with_suffix(".mtl")
    materials = sorted({f.material for f in mesh.faces.values()})
    with open(mtl, "w", encoding="latin-1", newline="\n") as out:
        for name in materials:
            out.write(f"newmtl {name}\nKd 1 1 1\n")
            if mesh.textures.get(name):
                out.write(f"map_Kd {mesh.textures[name]}\n")
    with open(path, "w", encoding="latin-1", newline="\n") as out:
        out.write(f"mtllib {mtl.name}\n")
        vertex, current = 1, None
        for f in mesh.faces.values():
            if f.material != current:
                current = f.material
                out.write(f"usemtl {current}\n")
            for p, t in zip(f.points, f.uv):
                out.write(f"v {p[0]:.6g} {p[1]:.6g} {p[2]:.6g}\nvt {t[0]:.6g} {1.0 - t[1]:.6g}\n")
            out.write("f " + " ".join(f"{vertex + i}/{vertex + i}" for i in range(len(f.points))) + "\n")
            vertex += len(f.points)


# ------------------------------------------------------ przygotowanie i 3DS


def close_t_junctions(faces, tolerance=0.1, cell=128.0):
    """Wstawia na krawędzie ścian wierzchołki sąsiadów, które na nich leżą.

    Kompilator silnika rozlewa sektor od portalu po wspólnych krawędziach. Krawędź, na której środku kończy się krawędź
    sąsiada (T-złącze), zatrzymuje to rozlewanie: pomieszczenie nie staje się sektorem i nie dostaje lightmap.
    Zwraca ([(material, punkty, uv)], liczba wstawionych wierzchołków).
    """
    weld = {}
    for f in faces:
        for p in f.points:
            weld.setdefault((round(p[0], 2), round(p[1], 2), round(p[2], 2)), p)
    grid = {}
    for p in weld.values():
        grid.setdefault((int(p[0] // cell), int(p[1] // cell), int(p[2] // cell)), []).append(p)

    def candidates(a, b):
        length = math.dist(a, b)
        steps = int(length / cell) + 1
        seen = set()
        for s in range(steps + 1):
            u = s / steps
            base = [int((a[i] + (b[i] - a[i]) * u) // cell) for i in range(3)]
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        key = (base[0] + dx, base[1] + dy, base[2] + dz)
                        if key not in seen:
                            seen.add(key)
                            yield from grid.get(key, ())

    cache = {}

    def on_edge(a, b):
        key = (a, b) if a < b else (b, a)
        found = cache.get(key)
        if found is None:
            p0, p1 = key
            d = _sub(p1, p0)
            l2 = _dot(d, d)
            found = []
            if l2 > tolerance * tolerance:
                lo = [min(p0[i], p1[i]) - tolerance for i in range(3)]
                hi = [max(p0[i], p1[i]) + tolerance for i in range(3)]
                margin = tolerance / math.sqrt(l2)
                for q in candidates(p0, p1):
                    if not (lo[0] <= q[0] <= hi[0] and lo[1] <= q[1] <= hi[1] and lo[2] <= q[2] <= hi[2]):
                        continue
                    w = _sub(q, p0)
                    u = _dot(w, d) / l2
                    if not margin < u < 1 - margin:
                        continue
                    if sum((w[i] - u * d[i]) ** 2 for i in range(3)) <= tolerance * tolerance:
                        found.append((u, q))
                found.sort()
            cache[key] = found
        if a == key[0]:
            return found
        return [(1 - u, q) for u, q in reversed(found)]

    out, inserted = [], 0
    for f in faces:
        points, uv = [], []
        n = len(f.points)
        for k in range(n):
            a, b = f.points[k], f.points[(k + 1) % n]
            ta, tb = f.uv[k], f.uv[(k + 1) % n]
            points.append(a)
            uv.append(ta)
            for u, q in on_edge(a, b):
                points.append(q)
                uv.append((ta[0] + u * (tb[0] - ta[0]), ta[1] + u * (tb[1] - ta[1])))
                inserted += 1
        out.append((f.material, points, uv))
    return out, inserted


def _flip(points, triangles):
    """Zamienia przekątne tak, żeby najmniejszy kąt był jak największy (Delaunay). Wachlarz na długiej ścianie z gęstymi punktami daje igły,
    a na igłach kompilator silnika źle liczy mapy światła: całe ściany wychodzą prawie czarne (E32)."""
    normal = [0.0, 0.0, 0.0]
    for a, b, c in triangles:
        x = _cross(_sub(points[b], points[a]), _sub(points[c], points[a]))
        normal = [normal[i] + x[i] for i in range(3)]
    drop = max(range(3), key=lambda i: abs(normal[i]))
    i, j = [k for k in range(3) if k != drop]
    flat = [(p[i], p[j]) for p in points]
    side = lambda a, b, c: (flat[b][0] - flat[a][0]) * (flat[c][1] - flat[a][1]) - (flat[b][1] - flat[a][1]) * (flat[c][0] - flat[a][0])  # noqa: E731
    way = 1.0 if sum(side(*t) for t in triangles) > 0 else -1.0

    def sharp(a, b, c):
        """Kosinus najmniejszego kąta; mniej znaczy lepiej. Rzut zniekształca kąty, więc liczy się w przestrzeni."""
        worst = -1.0
        for p, q, r in ((a, b, c), (b, c, a), (c, a, b)):
            u, v = _sub(points[q], points[p]), _sub(points[r], points[p])
            size = math.sqrt(_dot(u, u) * _dot(v, v))
            worst = max(worst, _dot(u, v) / size if size else 1.0)
        return worst
    triangles = [tuple(t) for t in triangles]
    for _ in range(4 * len(triangles) ** 2 + 8):
        owner, better = {}, None
        for n, (a, b, c) in enumerate(triangles):
            for u, v, w in ((a, b, c), (b, c, a), (c, a, b)):
                owner[u, v] = (n, w)
        for (u, v), (n, w) in owner.items():
            m, x = owner.get((v, u), (None, None))
            if m is None or u > v:
                continue
            first, second = (w, u, x), (x, v, w)
            if side(*first) * way <= 1e-3 * abs(side(u, v, w)) or side(*second) * way <= 1e-3 * abs(side(u, v, w)):
                continue  # czworokąt nie jest wypukły
            gain = max(sharp(u, v, w), sharp(v, u, x)) - max(sharp(*first), sharp(*second))
            if gain > 1e-6 and (better is None or gain > better[0]):
                better = (gain, n, m, first, second)
        if better is None:
            break
        _, n, m, first, second = better
        triangles[n], triangles[m] = first, second
    return triangles


def _triangles(points):
    """Trójkąty wypukłej ściany. Ściana z punktami współliniowymi dostaje wachlarz od środka, żeby żaden punkt nie zginął; potem przekątne są poprawiane."""
    n = len(points)
    if n == 3:
        return [(0, 1, 2)], False

    def flat(a, b, c):
        e1, e2 = _sub(b, a), _sub(c, a)
        x = _cross(e1, e2)
        return _dot(x, x) <= 1e-6 * _dot(e1, e1) * _dot(e2, e2)

    fan = [(0, i, i + 1) for i in range(1, n - 1)]
    if not any(flat(points[a], points[b], points[c]) for a, b, c in fan):
        return fan if n == 4 else _flip(points, fan), False
    middle = tuple(sum(p[i] for p in points) / n for i in range(3))
    return _flip([*points, middle], [(n, k, (k + 1) % n) for k in range(n)]), True


def _chunk(ident, payload):
    return struct.pack("<HI", ident, 6 + len(payload)) + payload


def _cstr(text):
    return text.encode("ascii") + b"\0"


def write_3ds(path, prepared, textures):
    """Zapisuje [(material, punkty, uv)] jako 3DS w postaci, którą wczytuje zCWorld::LoadWorld. Zwraca liczbę trójkątów."""
    objects, current = [], None
    for material, points, uv in prepared:
        tris, centre = _triangles(points)
        if current is None or len(current["faces"]) + len(tris) > MAX_TRIANGLES_PER_OBJECT or len(current["verts"]) + len(points) + 1 > 65000:
            current = {"verts": [], "uv": [], "faces": [], "groups": {}}
            objects.append(current)
        base = len(current["verts"])
        current["verts"].extend(points)
        current["uv"].extend(uv)
        if centre:
            count = len(points)
            current["verts"].append(tuple(sum(p[i] for p in points) / count for i in range(3)))
            current["uv"].append((sum(t[0] for t in uv) / count, sum(t[1] for t in uv) / count))
        for a, b, c in tris:
            current["groups"].setdefault(material, []).append(len(current["faces"]))
            current["faces"].append((base + a, base + b, base + c))
    body = _chunk(0x3D3E, struct.pack("<I", 3))
    used = dict.fromkeys(m for o in objects for m in o["groups"])
    for material in used:
        texture = textures.get(material, texture_for(material))
        entry = _chunk(0xA000, _cstr(material))
        if texture:
            entry += _chunk(0xA200, _chunk(0xA300, _cstr(texture)))
        body += _chunk(0xAFFF, entry)
    total = 0
    for index, o in enumerate(objects):
        faces = struct.pack("<H", len(o["faces"])) + b"".join(struct.pack("<4H", a, b, c, 7) for a, b, c in o["faces"])
        for material, indices in o["groups"].items():
            faces += _chunk(0x4130, _cstr(material) + struct.pack(f"<H{len(indices)}H", len(indices), *indices))
        nv = len(o["verts"])
        mesh = (_chunk(0x4110, struct.pack("<H", nv) + b"".join(struct.pack("<3f", p[0], p[2], p[1]) for p in o["verts"]))
                + _chunk(0x4140, struct.pack("<H", nv) + b"".join(struct.pack("<2f", u, 1.0 - v) for u, v in o["uv"]))
                + _chunk(0x4160, struct.pack("<12f", 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0))
                + _chunk(0x4120, faces))
        body += _chunk(0x4000, _cstr(f"zb{index:04d}") + _chunk(0x4100, mesh))
        total += len(o["faces"])
    with open(path, "wb") as out:
        out.write(_chunk(0x4D4D, _chunk(0x0002, struct.pack("<I", 3)) + _chunk(0x3D3D, body)))
    return total


# ------------------------------------------------------ odczyt 3DS

def _chunks(data, start, end):
    """Kolejne chunki 3DS w zakresie [start, end): (identyfikator, początek danych, koniec chunka)."""
    pos = start
    while pos < end:
        if pos + 6 > end:
            raise ValueError("uszkodzony nagłówek chunka 3DS")
        ident, length = struct.unpack_from("<HI", data, pos)
        if length < 6 or pos + length > end:
            raise ValueError("chunk 3DS wykracza poza plik albo ma zły rozmiar")
        yield ident, pos + 6, pos + length
        pos += length


def _cstring(data, pos, end):
    stop = data.index(b"\0", pos, end)
    return data[pos:stop].decode("latin-1"), stop + 1


def _read_3ds_material(data, start, end, textures):
    name = None
    for ident, b, e in _chunks(data, start, end):
        if ident == 0xA000:
            name, _ = _cstring(data, b, e)
            textures.setdefault(name, "")
        elif ident == 0xA200 and name is not None:
            for ident2, b2, e2 in _chunks(data, b, e):
                if ident2 == 0xA300:
                    textures[name] = _cstring(data, b2, e2)[0]


def _read_3ds_object(data, start, end):
    name, pos = _cstring(data, start, end)
    obj = {"name": name, "verts": [], "uv": [], "faces": [], "groups": [], "matrix": None}
    for ident, b, e in _chunks(data, pos, end):
        if ident != 0x4100:
            continue
        for ident2, b2, e2 in _chunks(data, b, e):
            if ident2 == 0x4110:
                count = struct.unpack_from("<H", data, b2)[0]
                obj["verts"] = [struct.unpack_from("<3f", data, b2 + 2 + 12 * i) for i in range(count)]
            elif ident2 == 0x4140:
                count = struct.unpack_from("<H", data, b2)[0]
                obj["uv"] = [struct.unpack_from("<2f", data, b2 + 2 + 8 * i) for i in range(count)]
            elif ident2 == 0x4160:
                obj["matrix"] = struct.unpack_from("<12f", data, b2)
            elif ident2 == 0x4120:
                count = struct.unpack_from("<H", data, b2)[0]
                obj["faces"] = [struct.unpack_from("<3H", data, b2 + 2 + 8 * i) for i in range(count)]
                for ident3, b3, e3 in _chunks(data, b2 + 2 + 8 * count, e2):
                    if ident3 == 0x4130:
                        material, p = _cstring(data, b3, e3)
                        n = struct.unpack_from("<H", data, p)[0]
                        obj["groups"].append((material, list(struct.unpack_from(f"<{n}H", data, p + 2))))
    return obj


def _transform_3ds(v, matrix):
    """Pozycja z pliku 3DS po macierzy obiektu (osie X, Y, Z i przesunięcie T); osie Y i Z zamienione jak przy zapisie."""
    x, y, z = v
    if matrix is not None:
        m = matrix
        x, y, z = (m[0] * x + m[3] * y + m[6] * z + m[9],
                   m[1] * x + m[4] * y + m[7] * z + m[10],
                   m[2] * x + m[5] * y + m[8] * z + m[11])
    return (x, z, y)


def _read_3ds(data, mesh, offset, scale, flip, mapping):
    if not data:
        raise ValueError("pusty plik 3DS")
    textures, objects = {}, []
    for ident, b, e in _chunks(data, 0, len(data)):
        if ident != 0x4D4D:
            raise ValueError("to nie jest plik 3DS (brak głównego chunka 0x4D4D)")
        for ident2, b2, e2 in _chunks(data, b, e):
            if ident2 != 0x3D3D:
                continue
            for ident3, b3, e3 in _chunks(data, b2, e2):
                if ident3 == 0xAFFF:
                    _read_3ds_material(data, b3, e3, textures)
                elif ident3 == 0x4000:
                    objects.append(_read_3ds_object(data, b3, e3))
    added = skipped = 0
    for obj in objects:
        verts = [_transform_3ds(v, obj["matrix"]) for v in obj["verts"]]
        for material_name, indices in obj["groups"]:
            material = mapping.get(material_name, material_name)
            _check_material(material)
            if textures.get(material_name) and material not in mesh.textures:
                mesh.textures[material] = textures[material_name]
            for fi in indices:
                corners = obj["faces"][fi]
                points = [verts[c] for c in corners]
                uv = [(obj["uv"][c][0], 1.0 - obj["uv"][c][1]) if c < len(obj["uv"]) else (0.0, 0.0) for c in corners]
                if flip:
                    points.reverse()
                    uv.reverse()
                points = [tuple(p[i] * scale + offset[i] for i in range(3)) for p in points]
                if facing_of(points) is None:
                    skipped += 1
                    continue
                mesh._new(material, points, uv)
                added += 1
    return added, skipped


def read_3ds(path, mesh, offset=(0.0, 0.0, 0.0), scale=1.0, flip=False, material_map=None):
    """Dodaje ściany trójkątne z pliku 3DS (zapis ZenBridge albo program 3D). Materiał ściany to nazwa grupy 3DS,
    po zamianie z material_map. Zwraca (dodane, pominięte bez pola). Uszkodzony plik daje ValueError."""
    with open(path, "rb") as f:
        data = f.read()
    try:
        return _read_3ds(data, mesh, _point(offset), float(scale), bool(flip), material_map or {})
    except (struct.error, IndexError) as e:
        raise ValueError(f"uszkodzony plik 3DS: {e}") from None
