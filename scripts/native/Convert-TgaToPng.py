"""Konwersja nieskompresowanego TGA (24/32 bit) do PNG bez bibliotek zewnetrznych.
Uzycie: python Convert-TgaToPng.py wejscie.tga wyjscie.png [--scale 0.5]"""
import struct
import sys
import zlib


def read_tga(path):
    b = open(path, 'rb').read()
    idl, itype, bpp, desc = b[0], b[2], b[16], b[17]
    w, h = struct.unpack('<HH', b[12:16])
    if itype != 2 or bpp not in (24, 32):
        raise SystemExit('nieobslugiwany TGA')
    bp = bpp // 8
    off = 18 + idl
    rows = []
    for y in range(h):
        sy = y if (desc & 0x20) else (h - 1 - y)
        row = b[off + sy * w * bp: off + (sy + 1) * w * bp]
        out = bytearray(w * 3)
        for x in range(w):
            i = x * bp
            out[x * 3] = row[i + 2]
            out[x * 3 + 1] = row[i + 1]
            out[x * 3 + 2] = row[i]
        rows.append(bytes(out))
    return w, h, rows


def write_png(path, w, h, rows):
    raw = b''.join(b'\x00' + r for r in rows)
    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
    png += chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')
    open(path, 'wb').write(png)


if __name__ == '__main__':
    w, h, rows = read_tga(sys.argv[1])
    write_png(sys.argv[2], w, h, rows)
    print(f'{w}x{h} -> {sys.argv[2]}')
