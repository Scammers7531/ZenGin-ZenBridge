#!/usr/bin/env python3
"""Niezależny odczyt lightmap z pliku ZEN Gothic II (sekcja MeshAndBsp), bez ZenKit i bez backendu ZenBridge.

Służy testom: ma wykryć uszkodzenie także wtedy, gdy ZenKit albo program myli się tak samo przy zapisie i odczycie. Czyta całość
danych każdej tekstury: format, wymiary, wymiary odniesienia, średni kolor, liczbę mipmap i bajty KAŻDEGO poziomu, a także rekordy map
(położenie, osie, numer tekstury) i numer mapy KAŻDEGO wielokąta. Każdy fragment musi się zużyć co do bajta, inaczej jest błąd.

Układ (Gothic II): 0xB025 = mapy z osobną teksturą, 0xB026 = tekstury wspólne i mapy z numerem tekstury, 0xB050 = wielokąty,
0xB060 = koniec siatki. Mipmapy są zapisane od najmniejszej do największej.

  python scripts/app/lightmap_reader.py <świat.ZEN>      wypisuje podsumowanie
"""
import hashlib
import json
import mmap
import struct
import sys
from array import array
from collections import Counter
from pathlib import Path

LIGHTMAPS, LIGHTMAPS_SHARED, POLYGONS, MESH, MESH_END = 0xB025, 0xB026, 0xB050, 0xB000, 0xB060
P8 = 9
# bity na piksel; DXT liczone blokami 4x4 (bajty na blok)
BITS = {0: 32, 1: 32, 2: 32, 3: 32, 4: 24, 5: 24, 6: 16, 7: 16, 8: 16, P8: 8}
BLOCK = {10: 8, 11: 16, 12: 16, 13: 16, 14: 16}
NAMES = {0: "B8G8R8A8", 1: "R8G8B8A8", 2: "A8B8G8R8", 3: "A8R8G8B8", 4: "B8G8R8", 5: "R8G8B8", 6: "A4R4G4B4", 7: "A1R5G5B5", 8: "R5G6B5",
         P8: "P8", 10: "DXT1", 11: "DXT2", 12: "DXT3", 13: "DXT4", 14: "DXT5"}


class LightmapError(ValueError):
    pass


def level_size(fmt, width, height, level):
    w, h = max(1, width >> level), max(1, height >> level)
    if fmt in BLOCK:
        return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * BLOCK[fmt]
    if fmt not in BITS:
        raise LightmapError(f"nieznany format tekstury {fmt}")
    return w * h * BITS[fmt] // 8


def _chunks(data):
    """Fragmenty siatki: (typ, początek danych, koniec). Początek sekcji to fragment 0xB000 po nagłówku (wersja, rozmiar)."""
    at = data.find(b"MeshAndBsp")
    if at < 0:
        raise LightmapError("świat nie ma sekcji MeshAndBsp")
    start = None
    probe = at
    while start is None:
        probe = data.find(struct.pack("<H", MESH), probe + 1, at + 256)
        if probe < 0:
            raise LightmapError("nie znaleziono początku siatki")
        size = struct.unpack_from("<I", data, probe + 2)[0]
        following = probe + 6 + size
        if following + 6 <= len(data) and struct.unpack_from("<H", data, following)[0] & 0xFF00 == 0xB000:
            start = probe
    pos = start
    while True:
        kind, size = struct.unpack_from("<HI", data, pos)
        pos += 6
        if pos + size > len(data):
            raise LightmapError(f"fragment 0x{kind:04X} wychodzi poza plik")
        yield kind, pos, pos + size
        pos += size
        if kind == MESH_END:
            return


def _texture(data, pos, end):
    if data[pos:pos + 4] != b"ZTEX":
        raise LightmapError(f"brak podpisu ZTEX na pozycji {pos}")
    version, fmt, width, height, mips, ref_w, ref_h, average = struct.unpack_from("<8I", data, pos + 4)
    if version != 0 or not (0 < width <= 4096 and 0 < height <= 4096) or mips > 13:
        raise LightmapError(f"niepoprawny nagłówek tekstury na pozycji {pos}")
    pos += 36
    palette = None
    if fmt == P8:
        palette = hashlib.sha256(data[pos:pos + 1024]).hexdigest()
        pos += 1024
    levels = []
    for level in range(max(1, mips) - 1, -1, -1):
        size = level_size(fmt, width, height, level)
        if pos + size > end:
            raise LightmapError("tekstura wychodzi poza fragment")
        levels.append({"level": level, "bytes": size, "offset": pos, "sha256": hashlib.sha256(data[pos:pos + size]).hexdigest()})
        pos += size
    levels.reverse()
    return {"format": NAMES.get(fmt, fmt), "width": width, "height": height, "mipmaps": mips, "reference": [ref_w, ref_h],
            "average_color": average, "palette": palette, "levels": levels}, pos


def read(path):
    """{"kind", "textures", "maps", "polygons"}: polygons to lista numerów map (-1 = bez mapy) w kolejności pliku."""
    out = {"kind": None, "textures": [], "maps": [], "polygons": array("i")}
    with open(path, "rb") as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as data:
        for kind, pos, end in _chunks(data):
            if kind in (LIGHTMAPS, LIGHTMAPS_SHARED):
                out["kind"] = f"0x{kind:04X}"
                if kind == LIGHTMAPS_SHARED:
                    count = struct.unpack_from("<I", data, pos)[0]
                    pos += 4
                    for _ in range(count):
                        texture, pos = _texture(data, pos, end)
                        out["textures"].append(texture)
                count = struct.unpack_from("<I", data, pos)[0]
                pos += 4
                for _ in range(count):
                    vectors = data[pos:pos + 36]
                    pos += 36
                    if kind == LIGHTMAPS_SHARED:
                        index = struct.unpack_from("<I", data, pos)[0]
                        pos += 4
                    else:
                        texture, pos = _texture(data, pos, end)
                        index = len(out["textures"])
                        out["textures"].append(texture)
                    if index >= len(out["textures"]):
                        raise LightmapError(f"mapa wskazuje nieistniejącą teksturę {index}")
                    out["maps"].append({"vectors": vectors.hex(), "texture": index})
            elif kind == POLYGONS:
                count = struct.unpack_from("<I", data, pos)[0]
                pos += 4
                for _ in range(count):
                    out["polygons"].append(struct.unpack_from("<h", data, pos + 2)[0])
                    corners = data[pos + POLYGON_HEAD - 1]
                    pos += POLYGON_HEAD + corners * CORNER
            else:
                continue
            if pos != end:
                raise LightmapError(f"fragment 0x{kind:04X}: zostało {end - pos} bajtów")
    return out


# materiał u16, mapa i16, odległość i normalna płaszczyzny 4 x f32, flagi u8, sektor i16, liczba rogów u8; róg: wierzchołek i cecha
POLYGON_HEAD, CORNER = 2 + 2 + 16 + 1 + 2 + 1, 8


def canonical(world):
    """Te same dane z numerami map i tekstur w kolejności pierwszego użycia przez wielokąty. Gra przy każdym zapisie numeruje je od nowa,
    więc porównuje się to, co widzi wielokąt: jego mapę, jej osie i cały obraz. Nieużywane mapy i tekstury zostają na końcu."""
    map_order = dict.fromkeys(m for m in world["polygons"] if m >= 0)
    rest = [m for m in range(len(world["maps"])) if m not in map_order]
    map_order = {old: new for new, old in enumerate([*map_order, *sorted(rest, key=lambda m: json.dumps(world["maps"][m]["vectors"]))])}
    used = dict.fromkeys(world["maps"][m]["texture"] for m in map_order)
    rest = [t for t in range(len(world["textures"])) if t not in used]
    texture_order = {old: new for new, old in enumerate([*used, *sorted(rest, key=lambda t: world["textures"][t]["levels"][0]["sha256"])])}
    return {**world, "textures": [world["textures"][t] for t in texture_order],
            "maps": [{**world["maps"][m], "texture": texture_order[world["maps"][m]["texture"]]} for m in map_order],
            "polygons": array("i", (m if m < 0 else map_order[m] for m in world["polygons"]))}


def differences(a, b):
    """Każda różnica między dwoma odczytami (plików albo pamięci silnika): lista {"co", "numer", "pole"}. Pusta lista = dane identyczne."""
    out = []
    for part in ("textures", "maps", "polygons"):
        if len(a[part]) != len(b[part]):
            out.append({"what": part, "field": "count", "values": [len(a[part]), len(b[part])]})
    for i, (x, y) in enumerate(zip(a["textures"], b["textures"])):
        for field in x.keys() | y.keys():
            if field != "levels" and x.get(field) != y.get(field):
                out.append({"what": "textures", "index": i, "field": field, "values": [x.get(field), y.get(field)]})
        if len(x["levels"]) != len(y["levels"]):
            out.append({"what": "textures", "index": i, "field": "levels", "values": [len(x["levels"]), len(y["levels"])]})
        for level, (m, n) in enumerate(zip(x["levels"], y["levels"])):
            if (m["bytes"], m["sha256"]) != (n["bytes"], n["sha256"]):
                out.append({"what": "textures", "index": i, "field": f"pixels, level {level}"})
    for part in ("maps", "polygons"):
        out += [{"what": part, "index": i} for i, (x, y) in enumerate(zip(a[part], b[part])) if x != y]
    return out


def fingerprint(world):
    digest = hashlib.sha256()
    for x in world["textures"]:
        digest.update(json.dumps([[k, x[k]] for k in sorted(x) if k != "levels"] + [[m["bytes"], m["sha256"]] for m in x["levels"]]).encode())
    digest.update(json.dumps(world["maps"], sort_keys=True).encode())
    digest.update(array("i", world["polygons"]).tobytes())
    return digest.hexdigest()


def used_pixels(world):
    """Ile map używanych przez wielokąty korzysta z obrazu o danej zawartości (poziom 0); wspólna miara dla pliku i pamięci silnika."""
    return Counter(world["textures"][world["maps"][m]["texture"]]["levels"][0]["sha256"] for m in set(world["polygons"]) if m >= 0)


def flip_one_bit(path, texture, byte):
    """Kontrola negatywna: zmienia najmłodszy bit jednego bajtu obrazu (poziom 0). Tylko dla roboczych kopii testu."""
    level = read(path)["textures"][texture]["levels"][0]
    if not 0 <= byte < level["bytes"]:
        raise LightmapError("bajt poza obrazem")
    with open(path, "r+b") as handle:
        handle.seek(level["offset"] + byte)
        old = handle.read(1)[0]
        handle.seek(level["offset"] + byte)
        handle.write(bytes([old ^ 1]))
    return {"texture": texture, "byte": byte, "values": [old, old ^ 1]}


def summary(world):
    formats = {}
    for t in world["textures"]:
        key = f"{t['format']} {t['width']}x{t['height']} mipmap {t['mipmaps']}"
        formats[key] = formats.get(key, 0) + 1
    return {"kind": world["kind"], "textures": len(world["textures"]), "maps": len(world["maps"]), "polygons": len(world["polygons"]),
            "polygons_with_map": sum(1 for p in world["polygons"] if p >= 0), "formats": formats,
            "bytes": sum(level["bytes"] for t in world["textures"] for level in t["levels"])}


if __name__ == "__main__":
    print(json.dumps(summary(read(Path(sys.argv[1]))), ensure_ascii=False, indent=1))
