"""Zliczanie pikseli w zrzutach PNG bez bibliotek zewnętrznych (tylko zlib i struct).

Obsługuje PNG 8-bitowe, RGB albo RGBA, bez przeplotu, z filtrami 0-4. Zrzuty silnika mają taki format.
Używane przez scenariusze do dowodu wizualnego (np. liczba czerwonych pikseli efektu PFX).
"""
import struct
import zlib

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def read_png(path):
    """Zwraca (szerokość, wysokość, bajty na piksel, surowe bajty pikseli wierszami)."""
    with open(path, "rb") as handle:
        data = handle.read()
    if data[:8] != PNG_SIGNATURE:
        raise ValueError(f"{path}: to nie jest PNG")
    pos = 8
    width = height = depth = ctype = interlace = None
    idat = []
    while pos < len(data):
        length, = struct.unpack(">I", data[pos:pos + 4])
        kind = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
    if depth != 8 or interlace != 0 or ctype not in (2, 6):
        raise ValueError(f"nieobsługiwany PNG: bity={depth} typ={ctype} przeplot={interlace}")
    bpp = 3 if ctype == 2 else 4
    stride = width * bpp
    raw = zlib.decompress(b"".join(idat))
    out = bytearray(height * stride)
    prev = bytearray(stride)
    p = 0
    for y in range(height):
        f = raw[p]
        line = raw[p + 1:p + 1 + stride]
        p += 1 + stride
        cur = bytearray(stride)
        for i in range(stride):
            a = cur[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            x = line[i]
            if f == 0:
                v = x
            elif f == 1:
                v = x + a
            elif f == 2:
                v = x + b
            elif f == 3:
                v = x + ((a + b) >> 1)
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                v = x + pred
            else:
                raise ValueError(f"nieznany filtr PNG: {f}")
            cur[i] = v & 0xFF
        out[y * stride:(y + 1) * stride] = cur
        prev = cur
    return width, height, bpp, out


def count_pixels(path, predicate):
    width, height, bpp, buf = read_png(path)
    total = 0
    for i in range(0, len(buf), bpp):
        if predicate(buf[i], buf[i + 1], buf[i + 2]):
            total += 1
    return total


def count_red(path):
    """Piksele wyraźnie czerwone (czerwony kanał dominuje nad zielonym i niebieskim)."""
    return count_pixels(path, lambda r, g, b: r >= 160 and g <= 90 and b <= 90 and r - g >= 100)



def count_different_pixels(path_a, path_b, threshold=24):
    """Piksele, w których którykolwiek kanał różni się o więcej niż threshold (zrzuty tego samego rozmiaru)."""
    wa, ha, ba, a = read_png(path_a)
    wb, hb, bb, b = read_png(path_b)
    if (wa, ha) != (wb, hb):
        raise ValueError(f"różne rozmiary zrzutów: {wa}x{ha} i {wb}x{hb}")
    total = 0
    for i in range(0, len(a), ba):
        j = i // ba * bb
        if max(abs(a[i] - b[j]), abs(a[i + 1] - b[j + 1]), abs(a[i + 2] - b[j + 2])) > threshold:
            total += 1
    return total
