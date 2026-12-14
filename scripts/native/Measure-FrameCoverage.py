"""Pokrycie obiektu w kadrze: porownanie zrzutu z obiektem widocznym (A) i ukrytym (B).

Uzycie: python Measure-FrameCoverage.py A.tga B.tga [--threshold N]
Piksel nalezy do obiektu, gdy roznica max kanalu miedzy A i B przekracza threshold (domyslnie 16).
Zwraca JSON: liczba zmienionych pikseli, udzial w kadrze, prostokat (bbox), srodek ciezkosci
znormalizowany do [0,1] (0.5,0.5 = srodek kadru) oraz szerokosc bboxa jako udzial kadru.
Pusty wynik (changed = 0) oznacza, ze obiekt nie jest widoczny w tym ujeciu.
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
    args = [a for a in sys.argv[1:]]
    threshold = 16
    if '--threshold' in args:
        i = args.index('--threshold')
        threshold = int(args[i + 1])
        del args[i:i + 2]
    roi = None
    if '--roi' in args:
        i = args.index('--roi')
        roi = [int(v) for v in args[i + 1:i + 5]]
        del args[i:i + 5]
    a_path, b_path = args[0], args[1]
    wa, ha, bpa, ra = read_tga(a_path)
    wb, hb, bpb, rb = read_tga(b_path)
    if (wa, ha) != (wb, hb):
        raise SystemExit('rozne rozmiary zrzutow')
    w, h = wa, ha
    changed = 0
    x0, y0, x1, y1 = w, h, -1, -1
    sx = sy = 0
    rx0, ry0, rx1, ry1 = (0, 0, w - 1, h - 1) if roi is None else (max(0, roi[0]), max(0, roi[1]), min(w - 1, roi[2]), min(h - 1, roi[3]))
    for y in range(ry0, ry1 + 1):
        ya, yb = ra[y], rb[y]
        row_hit = False
        for x in range(rx0, rx1 + 1):
            i = x * bpa
            j = x * bpb
            d = max(abs(ya[i] - yb[j]), abs(ya[i + 1] - yb[j + 1]), abs(ya[i + 2] - yb[j + 2]))
            if d > threshold:
                changed += 1
                sx += x
                sy += y
                if x < x0: x0 = x
                if x > x1: x1 = x
                row_hit = True
        if row_hit:
            if y < y0: y0 = y
            if y > y1: y1 = y
    out = {
        'width': w,
        'height': h,
        'threshold': threshold,
        'roi': [rx0, ry0, rx1, ry1] if roi is not None else None,
        'roi_area': (rx1 - rx0 + 1) * (ry1 - ry0 + 1),
        'changed': changed,
        'fraction': round(changed / float(w * h), 6),
    }
    if changed:
        out['bbox'] = [x0, y0, x1, y1]
        out['centroid_norm'] = [round(sx / changed / float(w), 4), round(sy / changed / float(h), 4)]
        out['bbox_width_frac'] = round((x1 - x0 + 1) / float(w), 4)
        out['bbox_height_frac'] = round((y1 - y0 + 1) / float(h), 4)
    print(json.dumps(out))


if __name__ == '__main__':
    main()
