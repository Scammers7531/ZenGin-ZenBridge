"""Porownanie dwoch zrzutow TGA (32/24 bit, nieskompresowane) w prostokatnym obszarze.

Uzycie: python Compare-TgaRegion.py A.tga B.tga cx cy half_w half_h [--threshold N]
  cx, cy       - srodek obszaru w pikselach obrazu TGA (poczatek w lewym gornym rogu)
  half_w/h     - polowy szerokosci/wysokosci obszaru
Zwraca JSON: liczba pikseli obszaru, liczba zmienionych (max roznica kanalu > threshold),
udzial, oraz liczba zmienionych pikseli poza obszarem (kontrola, czy zmiana jest lokalna).
"""
import json
import struct
import sys


def read_tga(path):
    b = open(path, 'rb').read()
    idl = b[0]
    itype = b[2]
    w, h = struct.unpack('<HH', b[12:16])
    bpp = b[16]
    desc = b[17]
    if itype != 2 or bpp not in (24, 32):
        raise SystemExit(f'nieobslugiwany TGA: type={itype} bpp={bpp}')
    bp = bpp // 8
    off = 18 + idl
    rows = []
    for y in range(h):
        sy = y if (desc & 0x20) else (h - 1 - y)
        rows.append(b[off + sy * w * bp: off + (sy + 1) * w * bp])
    return w, h, bp, rows


def main():
    a_path, b_path = sys.argv[1], sys.argv[2]
    cx, cy, hw, hh = (int(float(v)) for v in sys.argv[3:7])
    threshold = 16
    if '--threshold' in sys.argv:
        threshold = int(sys.argv[sys.argv.index('--threshold') + 1])
    wa, ha, bpa, ra = read_tga(a_path)
    wb, hb, bpb, rb = read_tga(b_path)
    if (wa, ha) != (wb, hb):
        raise SystemExit('rozne rozmiary zrzutow')
    inside = inside_changed = outside = outside_changed = 0
    x0, x1 = max(0, cx - hw), min(wa, cx + hw)
    y0, y1 = max(0, cy - hh), min(ha, cy + hh)
    for y in range(ha):
        pa, pb = ra[y], rb[y]
        for x in range(wa):
            i = x * bpa
            j = x * bpb
            diff = max(abs(pa[i + k] - pb[j + k]) for k in range(3))
            changed = diff > threshold
            if x0 <= x < x1 and y0 <= y < y1:
                inside += 1
                inside_changed += changed
            else:
                outside += 1
                outside_changed += changed
    print(json.dumps({
        'region': [x0, y0, x1, y1],
        'threshold': threshold,
        'region_pixels': inside,
        'region_changed': inside_changed,
        'region_changed_ratio': round(inside_changed / inside, 5) if inside else 0,
        'outside_changed': outside_changed,
    }))


if __name__ == '__main__':
    main()
