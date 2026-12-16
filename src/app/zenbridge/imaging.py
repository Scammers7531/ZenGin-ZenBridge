"""Konwersja klatki z wtyczki (TGA typu 2, 24 lub 32 bity) do PNG bez zewnętrznych bibliotek."""
import struct
import zlib

from .errors import ZbError


def tga_to_png(data):
    """Zwraca (png_bytes, szerokość, wysokość)."""
    if len(data) < 18:
        raise ZbError("invalid_image", "plik TGA jest krótszy niż nagłówek")
    id_length, image_type = data[0], data[2]
    width, height, bpp, descriptor = data[12] | data[13] << 8, data[14] | data[15] << 8, data[16], data[17]
    if image_type != 2 or bpp not in (24, 32) or width == 0 or height == 0:
        raise ZbError("invalid_image", "obsługiwane są tylko nieskompresowane obrazy TGA 24/32 bity",
                      {"type": image_type, "bpp": bpp, "width": width, "height": height})
    step = bpp // 8
    start = 18 + id_length
    size = width * height * step
    pixels = data[start:start + size]
    if len(pixels) != size:
        raise ZbError("invalid_image", "plik TGA jest obcięty", {"expected": size, "got": len(pixels)})

    rgb = bytearray(width * height * 3)
    rgb[0::3] = pixels[2::step]
    rgb[1::3] = pixels[1::step]
    rgb[2::3] = pixels[0::step]

    stride = width * 3
    rows = range(height) if descriptor & 0x20 else range(height - 1, -1, -1)
    raw = bytearray()
    for y in rows:
        raw.append(0)  # filtr PNG: brak
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, payload):
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(raw), 1)) + chunk(b"IEND", b"")
    return png, width, height
