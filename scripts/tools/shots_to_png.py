#!/usr/bin/env python3
"""Bezstratna zamiana zrzutów ekranu TGA na PNG, z weryfikacją piksel po pikselu.

Każdy zapisany PNG jest odczytywany z pliku, dekodowany i porównywany z danymi TGA (wszystkie kanały, łącznie z alfą).
TGA jest usuwany wyłącznie z opcją --delete i wyłącznie po zgodnej weryfikacji. Stały kanał alfa nie jest zapisywany
jako przezroczystość: PNG jest wtedy RGB, a wartość alfy trafia do pola tEXt `tga-alpha`.

  python scripts/tools/shots_to_png.py <plik|katalog>...                 konwersja i weryfikacja, TGA zostają
  python scripts/tools/shots_to_png.py --delete <plik|katalog>...        jw., a zweryfikowane TGA są usuwane
  python scripts/tools/shots_to_png.py --delete --rewrite-json <katalog> jw., a result.json/summary.json wskazują PNG

Tylko biblioteka standardowa. Kod wyjścia 1, jeśli choć jeden plik nie przeszedł weryfikacji.
"""
import argparse
import hashlib
import json
import os
import struct
import sys
import zlib
from pathlib import Path

SIGNATURE = b"\x89PNG\r\n\x1a\n"


def read_tga(path):
    """(szerokość, wysokość, piksele BGR(A) wierszami od góry, bajtów na piksel)."""
    data = Path(path).read_bytes()
    if len(data) < 18 or data[2] != 2 or data[16] not in (24, 32) or data[1] != 0:
        raise ValueError("obsługiwany jest tylko nieskompresowany TGA 24/32-bit")
    width, height = struct.unpack("<HH", data[12:16])
    bpp = data[16] // 8
    start, stride = 18 + data[0], width * bpp
    pixels = data[start:start + stride * height]
    if not width or not height or len(pixels) != stride * height or data[17] & 0x10:
        raise ValueError("niepełny albo nietypowo zorientowany TGA")
    if not data[17] & 0x20:  # początek w lewym dolnym rogu
        pixels = b"".join(pixels[y * stride:(y + 1) * stride] for y in range(height - 1, -1, -1))
    return width, height, pixels, bpp


def _chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def encode_png(width, height, pixels, bpp):
    alpha = None
    if bpp == 4:
        channel = pixels[3::4]
        if channel.count(channel[0]) == len(channel):
            alpha = channel[0]
    channels = 4 if bpp == 4 and alpha is None else 3
    out = bytearray(width * height * channels)
    out[0::channels], out[1::channels], out[2::channels] = pixels[2::bpp], pixels[1::bpp], pixels[0::bpp]
    if channels == 4:
        out[3::4] = pixels[3::4]
    stride = width * channels
    raw = b"".join(b"\0" + out[y * stride:(y + 1) * stride] for y in range(height))
    png = SIGNATURE + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6 if channels == 4 else 2, 0, 0, 0))
    if alpha is not None:
        png += _chunk(b"tEXt", b"tga-alpha\0" + str(alpha).encode())
    return png + _chunk(b"IDAT", zlib.compress(raw, 6)) + _chunk(b"IEND", b"")


def decode_png(png):
    """Odwrotność encode_png: (szerokość, wysokość, piksele RGB(A), kanałów, zapisana alfa albo None)."""
    if not png.startswith(SIGNATURE):
        raise ValueError("to nie jest PNG")
    pos, idat, header, alpha, ended = 8, b"", None, None, False
    while pos < len(png):
        size = struct.unpack(">I", png[pos:pos + 4])[0]
        tag, data = png[pos + 4:pos + 8], png[pos + 8:pos + 8 + size]
        if struct.unpack(">I", png[pos + 8 + size:pos + 12 + size])[0] != zlib.crc32(tag + data):
            raise ValueError("błędna suma kontrolna fragmentu PNG")
        if tag == b"IHDR":
            header = struct.unpack(">IIBBBBB", data)
        elif tag == b"tEXt" and data.startswith(b"tga-alpha\0"):
            alpha = int(data[10:])
        elif tag == b"IDAT":
            idat += data
        elif tag == b"IEND":
            ended = True
        pos += 12 + size
    if not ended or not header or header[2] != 8 or header[3] not in (2, 6):
        raise ValueError("niepełny albo nieobsługiwany PNG")
    width, height = header[0], header[1]
    channels = 4 if header[3] == 6 else 3
    raw = zlib.decompress(idat)
    stride = width * channels
    if len(raw) != (stride + 1) * height or any(raw[y * (stride + 1)] for y in range(height)):
        raise ValueError("nieoczekiwany układ wierszy PNG")
    return width, height, b"".join(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)] for y in range(height)), channels, alpha


def matches(png_path, width, height, pixels, bpp):
    w, h, rgb, channels, alpha = decode_png(Path(png_path).read_bytes())
    if (w, h) != (width, height):
        return False
    back = bytearray(width * height * bpp)
    back[2::bpp], back[1::bpp], back[0::bpp] = rgb[0::channels], rgb[1::channels], rgb[2::channels]
    if bpp == 4:
        if channels == 4:
            back[3::4] = rgb[3::4]
        elif alpha is not None:
            back[3::4] = bytes([alpha]) * (width * height)
        else:
            return False
    return bytes(back) == pixels


def target_for(tga):
    """Ścieżka PNG obok TGA. Istniejący plik o tej nazwie (np. pomniejszony podgląd) nie jest nadpisywany."""
    first = tga.with_suffix(".png")
    return first if not first.exists() else tga.with_suffix(".full.png")


def convert(tga):
    width, height, pixels, bpp = read_tga(tga)
    existing = tga.with_suffix(".png")
    if existing.exists():
        try:
            if matches(existing, width, height, pixels, bpp):
                return existing
        except ValueError:
            pass
    png = target_for(tga)
    partial = png.with_name(png.name + ".part")
    partial.write_bytes(encode_png(width, height, pixels, bpp))
    if not matches(partial, width, height, pixels, bpp):
        partial.unlink()
        raise ValueError("PNG po odczycie różni się od TGA")
    os.replace(partial, png)
    stat = tga.stat()
    os.utime(png, (stat.st_atime, stat.st_mtime))
    return png


def rewrite_json(directory, renamed):
    for name in ("result.json", "summary.json"):
        path = directory / name
        if not path.is_file():
            continue
        text = original = path.read_text(encoding="utf-8-sig")
        for old, new in renamed.items():
            text = text.replace(json.dumps(old)[1:-1], json.dumps(new)[1:-1])
        if text != original:
            path.write_text(text, encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--delete", action="store_true", help="usuń TGA po zgodnej weryfikacji")
    parser.add_argument("--rewrite-json", action="store_true", help="popraw nazwy zrzutów w result.json i summary.json obok plików")
    parser.add_argument("--manifest", type=Path, help="zapisz listę {path, size, sha1, png} przekonwertowanych TGA")
    args = parser.parse_args(argv)
    found = []
    for path in args.paths:
        if path.is_dir():
            found += sorted(p for p in path.rglob("*") if p.suffix.lower() == ".tga" and p.is_file())
        elif path.suffix.lower() == ".tga" and path.is_file():
            found.append(path)
    items, failed, before, after, renamed = [], 0, 0, 0, {}
    for tga in found:
        try:
            png = convert(tga)
        except (OSError, ValueError, zlib.error) as e:
            failed += 1
            print(f"BŁĄD {tga}: {e}", file=sys.stderr)
            continue
        size = tga.stat().st_size
        before += size
        after += png.stat().st_size
        if args.manifest:
            items.append({"path": str(tga.resolve()), "size": size, "sha1": hashlib.sha1(tga.read_bytes()).hexdigest(),
                          "png": str(png.resolve()), "category": "B1", "reason": "zweryfikowany odpowiednik PNG"})
        renamed.setdefault(tga.parent, {})[tga.name] = png.name
        if args.delete:
            tga.unlink()
    if args.rewrite_json:
        for directory, names in renamed.items():
            rewrite_json(directory, names)
    if args.manifest:
        args.manifest.write_text(json.dumps(items, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"zweryfikowano {len(found) - failed} z {len(found)} plików TGA: {before / 2**20:.0f} MB -> {after / 2**20:.0f} MB PNG"
          + (", TGA usunięte" if args.delete else ", TGA zachowane"))
    return 1 if failed else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
