"""Mapowanie obrazu na wspolrzedne ekranu dla Etapu 3 (tylko biblioteka standardowa).

Wejscie:
  --on  ON.tga      zrzut z obiektami testowymi
  --off OFF.tga     zrzut tych samych obiektow przesunietych poza scene
  --pred pred.json  {"xdim":..,"ydim":..,"objects":{"NAZWA":[sx,sy],...}}  (sx,sy: wspolrzędne rzutu silnika)
  --out out.json    wynik

Dla kazdego obiektu liczy roznice ON-OFF w oknie +-WIN px wokol punktu przewidzianego przez
rzut silnika. Dwie hipotezy:
  identity : pixel obrazu = (sx, sy)
  scaled   : pixel obrazu = (sx * W / xdim, sy * H / ydim)  (gdy bufor zrzutu ma inny rozmiar niz viewport)
Wybrana hipoteza to ta, dla ktorej srodek ciezkosci roznicy w oknach jest najblizej przewidywania.
Wynik jest test statycznym mapowania miedzy zrzutem a rzutem; nie jest dowodem dokladnosci pikseli.
"""
import argparse
import json
import struct


def read_tga(path):
    d = open(path, "rb").read()
    idlen, imtype = d[0], d[2]
    w, h, bpp, desc = struct.unpack("<HHBB", d[12:18])
    off = 18 + idlen
    bpx = bpp // 8
    n = w * h
    if imtype == 2:
        data = bytearray(d[off:off + n * bpx])
    elif imtype == 10:
        data = bytearray()
        p = off
        while len(data) < n * bpx:
            hdr = d[p]
            p += 1
            cnt = (hdr & 0x7F) + 1
            if hdr & 0x80:
                data += d[p:p + bpx] * cnt
                p += bpx
            else:
                data += d[p:p + cnt * bpx]
                p += cnt * bpx
    else:
        raise SystemExit("nieobslugiwany typ TGA %d" % imtype)
    # Ustalenie porzadku wierszy: bit 5 w desc = poczatek gorny.
    if not (desc & 0x20):
        rows = [data[y * w * bpx:(y + 1) * w * bpx] for y in range(h)]
        data = bytearray(b"".join(reversed(rows)))
    return w, h, bpx, data


def diff_mask(a, b, w, h, bpx, thr):
    mask = bytearray(w * h)
    for i in range(w * h):
        o = i * bpx
        if abs(a[o] - b[o]) + abs(a[o + 1] - b[o + 1]) + abs(a[o + 2] - b[o + 2]) > thr:
            mask[i] = 1
    return mask


def window_stats(mask, w, h, cx, cy, win):
    xs, ys, n = 0.0, 0.0, 0
    for y in range(max(0, int(cy) - win), min(h, int(cy) + win + 1)):
        base = y * w
        for x in range(max(0, int(cx) - win), min(w, int(cx) + win + 1)):
            if mask[base + x]:
                xs += x
                ys += y
                n += 1
    if n == 0:
        return 0, None, None
    return n, xs / n, ys / n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--on", required=True)
    ap.add_argument("--off", required=True)
    ap.add_argument("--pred", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--noise", default=None, help="drugi zrzut bez zmian (off2): poziom szumu czasowego")
    ap.add_argument("--thr", type=int, default=40)
    ap.add_argument("--win", type=int, default=30)
    a = ap.parse_args()

    w, h, bpx, on = read_tga(a.on)
    w2, h2, bpx2, off = read_tga(a.off)
    if (w, h, bpx) != (w2, h2, bpx2):
        raise SystemExit("rozmiary zrzutow roznia sie")
    pred = json.load(open(a.pred, encoding="utf-8-sig"))
    mask = diff_mask(on, off, w, h, bpx, a.thr)
    total = sum(mask)
    noise_px = None
    if a.noise:
        _, _, _, off2 = read_tga(a.noise)
        noise_px = sum(diff_mask(off, off2, w, h, bpx, a.thr))

    hyps = {
        "identity": lambda sx, sy: (sx, sy),
        "scaled": lambda sx, sy: (sx * w / float(pred["xdim"]), sy * h / float(pred["ydim"])),
    }
    result = {"image": [w, h], "viewport": [pred["xdim"], pred["ydim"]], "diff_pixels": total,
              "noise_pixels_off_vs_off2": noise_px, "hypotheses": {}}
    for hname, fn in hyps.items():
        per = {}
        for name, (sx, sy) in pred["objects"].items():
            px, py = fn(sx, sy)
            n, cx, cy = window_stats(mask, w, h, px, py, a.win)
            err = None if cx is None else ((cx - px) ** 2 + (cy - py) ** 2) ** 0.5
            per[name] = {"predicted_px": [round(px, 2), round(py, 2)], "diff_pixels": n,
                         "centroid_px": None if cx is None else [round(cx, 2), round(cy, 2)],
                         "centroid_error_px": None if err is None else round(err, 2)}
        errs = [v["centroid_error_px"] for v in per.values() if v["centroid_error_px"] is not None]
        result["hypotheses"][hname] = {"objects": per,
                                       "found": len(errs),
                                       "max_centroid_error_px": max(errs) if errs else None}
    best = min(result["hypotheses"].items(),
               key=lambda kv: (-kv[1]["found"], kv[1]["max_centroid_error_px"] if kv[1]["max_centroid_error_px"] is not None else 1e9))
    result["best"] = best[0]
    json.dump(result, open(a.out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print("best=%s found=%d max_err=%s diff_pixels=%d" % (best[0], best[1]["found"], best[1]["max_centroid_error_px"], total))


if __name__ == "__main__":
    main()
