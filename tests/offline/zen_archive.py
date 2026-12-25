"""Niezależny zapis i odczyt archiwów ZEN (ASCII, BIN_SAFE, BINARY) do testów. Nie używa ZenKit ani kodu ZenBridge.

Archiwum to drzewo: Obj(name, cls, version, items), a items to wpisy (klucz, typ, wartość) i zagnieżdżone Obj.
Raw(nazwa, bajty) to sekcja z surowymi danymi (MeshAndBsp).
"""
import struct

TYPES = {"string": 1, "int": 2, "float": 3, "byte": 4, "word": 5, "bool": 6, "vec3": 7, "color": 8, "raw": 9, "rawFloat": 0x10, "enum": 0x11}
NAMES = {v: k for k, v in TYPES.items()}


class Obj:
    def __init__(self, name, cls="%", version=0, items=()):
        self.name, self.cls, self.version, self.items = name, cls, version, list(items)

    def find(self, cls):
        for item in self.items:
            if isinstance(item, Obj):
                if item.cls == cls:
                    return item
                hit = item.find(cls)
                if hit:
                    return hit
        return None

    def index(self, key):
        return next(i for i, e in enumerate(self.items) if isinstance(e, tuple) and e[0] == key)


class Raw:
    def __init__(self, name, data):
        self.name, self.data = name, data


def _numbers(value):
    return value if isinstance(value, (list, tuple)) else [value]


def _header(fmt):
    return f"ZenGin Archive\nver 1\nzCArchiverGeneric\n{fmt}\nsaveGame 0\ndate 1.1.2000 0:00:00\nuser test\nEND\n".encode("ascii")


def _count(obj):
    return (0 if obj.cls in ("%", "\xa7") else 1) + sum(_count(i) for i in obj.items if isinstance(i, Obj))


def _marker(obj, counter):
    if obj.cls == "%":
        return f"[{obj.name} % {obj.version} 0]"
    counter[0] += 1
    return f"[{obj.name} {obj.cls} {obj.version} {counter[0] - 1}]"


def write_ascii(root):
    out, counter = [], [0]

    def text(kind, value):
        if kind in ("raw",):
            return value.hex()
        if kind == "string":
            return value
        if kind in ("float", "vec3", "rawFloat"):
            return " ".join(f"{v:.6f}" for v in _numbers(value)) + (" " if kind == "rawFloat" else "")
        return " ".join(str(int(v)) for v in _numbers(value))

    def emit(obj, depth):
        tab = b"\t" * depth
        if isinstance(obj, Raw):
            out.append(tab + f"[{obj.name} % 0 0]\n".encode() + obj.data + tab + b"[]\n")  # blok binarny nie kończy się nową linią
            return
        out.append(tab + _marker(obj, counter).encode("latin-1") + b"\n")
        for item in obj.items:
            if isinstance(item, tuple):
                key, kind, value = item
                out.append(tab + b"\t" + f"{key}={kind}:{text(kind, value)}\n".encode("latin-1"))
            else:
                emit(item, depth + 1)
        out.append(tab + b"[]\n")

    emit(root, 0)
    return _header("ASCII") + f"objects {_count(root)}\nEND\n\n".encode() + b"".join(out)


def _payload(kind, value):
    if kind == "string":
        data = value.encode("latin-1")
        return struct.pack("<H", len(data)) + data
    if kind == "raw":
        return struct.pack("<H", len(value)) + value
    if kind == "rawFloat":
        data = struct.pack(f"<{len(value)}f", *value)
        return struct.pack("<H", len(data)) + data
    if kind == "vec3":
        return struct.pack("<3f", *value)
    if kind == "float":
        return struct.pack("<f", value)
    if kind == "byte":
        return struct.pack("<B", value)
    if kind == "word":
        return struct.pack("<H", value)
    if kind == "color":
        r, g, b, a = value
        return bytes((b, g, r, a))
    return struct.pack("<i", int(value))


def write_binsafe(root):
    keys, body, counter = {}, bytearray(), [0]

    def string(s):
        data = s.encode("latin-1")
        body.extend(b"\x01" + struct.pack("<H", len(data)) + data)

    def emit(obj):
        if isinstance(obj, Raw):
            string(f"[{obj.name} % 0 0]")
            body.extend(obj.data)
            string("[]")
            return
        string(_marker(obj, counter))
        for item in obj.items:
            if isinstance(item, tuple):
                key, kind, value = item
                body.extend(b"\x12" + struct.pack("<IB", keys.setdefault(key, len(keys)), TYPES[kind]) + _payload(kind, value))
            else:
                emit(item)
        string("[]")

    emit(root)
    head = _header("BIN_SAFE")
    start = len(head) + 12
    table = bytearray(struct.pack("<I", len(keys)))
    for key, i in keys.items():
        data = key.encode("latin-1")
        h = 0
        for c in data:
            h = (h * 33 + c) & 0xFFFFFFFF
        table += struct.pack("<HHI", len(data), i, h % 97) + data
    return head + struct.pack("<III", 2, _count(root), start + len(body)) + bytes(body) + bytes(table)


def write_binary(root):
    counter = [0]

    def value_bytes(kind, value):
        if kind == "string":
            return value.encode("latin-1") + b"\0"
        if kind == "raw":
            return value
        if kind == "rawFloat":
            return struct.pack(f"<{len(value)}f", *value)
        if kind in ("bool", "enum"):
            return struct.pack("<B", int(value))
        return _payload(kind, value)

    def emit(obj):
        if isinstance(obj, Raw):
            data = struct.pack("<HI", 0, 0) + obj.name.encode() + b"\0%\0" + obj.data
            return struct.pack("<I", len(data) + 4) + data
        index = 0
        if obj.cls != "%":
            index, counter[0] = counter[0], counter[0] + 1
        data = struct.pack("<HI", obj.version, index) + obj.name.encode() + b"\0" + obj.cls.encode("latin-1") + b"\0"
        for item in obj.items:
            data += value_bytes(item[1], item[2]) if isinstance(item, tuple) else emit(item)
        return struct.pack("<I", len(data) + 4) + data

    body = emit(root)
    return _header("BINARY") + f"objects {_count(root)}\nEND\n\n".encode() + body


WRITERS = {"ascii": write_ascii, "binsafe": write_binsafe, "binary": write_binary}


def read_fields(data):
    """Płaska lista (głębokość, klasa, nazwa obiektu, klucz, typ, wartość) z ASCII albo BIN_SAFE, w kolejności pliku. Bez MeshAndBsp."""
    lines_end = data.index(b"\nEND\n") + 5
    fmt = data.split(b"\n", 4)[3].decode()
    out, stack = [], []
    if fmt == "ASCII":
        pos = data.index(b"END\n", lines_end) + 4
        while pos < len(data):
            nl = data.find(b"\n", pos)
            if nl < 0:
                break
            line, pos = data[pos:nl].strip(b"\t\r").decode("latin-1"), nl + 1
            if not line:
                continue
            if line == "[]":
                stack.pop()
            elif line.startswith("[") and line.endswith("]") and len(line[1:-1].split()) == 4:
                name, cls = line[1:-1].split()[:2]
                stack.append((name, cls))
                if name == "MeshAndBsp":
                    pos += 8 + struct.unpack_from("<I", data, pos + 4)[0]
            else:
                key, rest = line.split("=", 1)
                kind, value = rest.split(":", 1)
                out.append((len(stack), stack[-1][1], stack[-1][0], key, kind, value.strip()))
        return out
    if fmt != "BIN_SAFE":
        raise ValueError(fmt)
    table = struct.unpack_from("<I", data, lines_end + 8)[0]
    keys, p = {}, table + 4
    for _ in range(struct.unpack_from("<I", data, table)[0]):
        n, i, _h = struct.unpack_from("<HHI", data, p)
        keys[i] = data[p + 8:p + 8 + n].decode("latin-1")
        p += 8 + n
    p = lines_end + 12
    while p < table:
        if data[p] == 1:
            n = struct.unpack_from("<H", data, p + 1)[0]
            s, p = data[p + 3:p + 3 + n].decode("latin-1"), p + 3 + n
            if s == "[]":
                stack.pop()
                continue
            name, cls = s[1:-1].split()[:2]
            stack.append((name, cls))
            if name == "MeshAndBsp":
                p += 8 + struct.unpack_from("<I", data, p + 4)[0]
        else:
            key, kind = struct.unpack_from("<IB", data, p + 1)
            p += 6
            size = 2 + struct.unpack_from("<H", data, p)[0] if kind in (1, 9, 0x10) else {4: 1, 5: 2, 7: 12}.get(kind, 4)
            out.append((len(stack), stack[-1][1], stack[-1][0], keys[key], NAMES[kind], data[p:p + size]))
            p += size
    return out


def mesh_section(data):
    """Bajty sekcji MeshAndBsp z pliku BIN_SAFE (wersja, rozmiar, dane)."""
    marker = b"[MeshAndBsp % 0 0]"
    p = data.index(marker) + len(marker)
    return data[p:p + 8 + struct.unpack_from("<I", data, p + 4)[0]]


IDENTITY = struct.pack("<9f", 1, 0, 0, 0, 1, 0, 0, 0, 1)


def vob(name, position=(0.0, 0.0, 0.0), cls="zCVob", version=52224, extra=()):
    x, y, z = position
    return Obj("%", cls, version, [
        ("pack", "int", 0), ("presetName", "string", ""), ("bbox3DWS", "rawFloat", [x - 1, y - 1, z - 1, x + 1, y + 1, z + 1]),
        ("trafoOSToWSRot", "raw", IDENTITY), ("trafoOSToWSPos", "vec3", [x, y, z]), ("vobName", "string", name), ("visual", "string", ""),
        ("showVisual", "bool", 1), ("visualCamAlign", "enum", 0), ("visualAniMode", "enum", 0), ("visualAniModeStrength", "float", 0.0),
        ("vobFarClipZScale", "float", 1.0), ("cdStatic", "bool", 1), ("cdDyn", "bool", 0), ("staticVob", "bool", 0), ("dynShadow", "enum", 0),
        ("zbias", "int", 0), ("isAmbient", "bool", 0), Obj("visual"), Obj("ai"), *extra])


def spot(name, position):
    return vob(name, position, "zCVobSpot:zCVob", 52224)


def world(vobs, mesh=None, sections=()):
    """vobs: lista obiektów albo par (obiekt, [dzieci])."""
    items, number = [("childs0", "int", len(vobs))], [1]

    def add(node):
        obj, kids = node if isinstance(node, tuple) else (node, [])
        items.append(obj)
        items.append((f"childs{number[0]}", "int", len(kids)))
        number[0] += 1
        for kid in kids:
            add(kid)

    for v in vobs:
        add(v)
    waynet = Obj("%", "zCWayNet", 0, [("waynetVersion", "int", 1), ("numWaypoints", "int", 0), ("numWays", "int", 0)])
    return Obj("%", "oCWorld:zCWorld", 64513,
               ([Raw("MeshAndBsp", mesh)] if mesh else []) + [Obj("VobTree", items=items), *sections, Obj("WayNet", items=[waynet]), Obj("EndMarker")])
