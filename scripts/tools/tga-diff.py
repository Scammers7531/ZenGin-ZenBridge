import sys
def load(p):
    d = open(p, 'rb').read()
    w = d[12] | (d[13] << 8); h = d[14] | (d[15] << 8)
    return w, h, d[18:18 + w * h * 4]
def diff(a, b, w, h, thr=60):
    cells = {}
    cnt = 0; x0 = y0 = 10**9; x1 = y1 = -1
    for y in range(h):
        for x in range(w):
            o = (y * w + x) * 4
            d = abs(a[o] - b[o]) + abs(a[o+1] - b[o+1]) + abs(a[o+2] - b[o+2])
            if d > thr:
                cnt += 1
                x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y)
                k = (y // 100, x // 160)
                cells[k] = cells.get(k, 0) + 1
    return cnt, (x0, y0, x1, y1), sorted(cells.items(), key=lambda kv: -kv[1])[:6]
w, h, a = load(sys.argv[1]); _, _, b = load(sys.argv[2])
cnt, bb, top = diff(a, b, w, h)
print("changed", cnt, "frac %.3f%%" % (100.0 * cnt / (w * h)), "bbox", bb)
print("top 100x160 cells (row,col):count", top)
