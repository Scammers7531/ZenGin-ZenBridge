#!/usr/bin/env python3
"""E28: jak zbudowane są z zewnątrz domy oryginalnych światów: materiały ścian, szczytów i dachów, skala tekstur, spadek i wysięg dachu, podmurówka, belki.

  python research/worldbuilder/e28_architecture.py <plik ZEN> [--name NK_NEWWORLD]
Wynik: build/worldbuilder/architecture/<ŚWIAT>.json: wyłącznie statystyki i nazwy materiałów, bez geometrii. OBJ jest tymczasowy.
"""
import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from wb.client import ROOT, ZenBridge
from wb import knowledge

OUT = ROOT / "build" / "worldbuilder" / "architecture"
AROUND, ABOVE = 260.0, 900.0  # ile na zewnątrz i nad sektorem szukać ścian i dachu
NATURE = ("NATURE", "WATER", "SEA", "LAVA", "GRASS", "WALD", "SKY")


def faces(path):
    """Kolejne ściany: (materiał, punkty, uv). Wierzchołki w tablicach, żeby 460 tys. wielokątów zmieściło się na komputerze z 4 GB."""
    from array import array
    v, t, material = array("f"), array("f"), None
    with open(path, encoding="latin-1") as f:
        for line in f:
            head = line[:2]
            if head == "v ":
                v.extend(map(float, line.split()[1:4]))
            elif head == "vt":
                t.extend(map(float, line.split()[1:3]))
            elif head == "us":
                material = line.split(None, 1)[1].strip()
            elif head == "f ":
                pts, uvs = [], []
                for c in line.split()[1:]:
                    q = c.split("/")
                    i = 3 * (int(q[0]) - 1)
                    pts.append((v[i], v[i + 1], v[i + 2]))
                    if len(q) > 1 and q[1]:
                        k = 2 * (int(q[1]) - 1)
                        uvs.append((t[k], t[k + 1]))
                yield material, pts, uvs


def shape(pts):
    n = [0.0, 0.0, 0.0]
    for p, q in zip(pts, pts[1:] + pts[:1]):
        n[0] += (p[1] - q[1]) * (p[2] + q[2])
        n[1] += (p[2] - q[2]) * (p[0] + q[0])
        n[2] += (p[0] - q[0]) * (p[1] + q[1])
    size = math.sqrt(sum(a * a for a in n))
    return (size / 2, [-a / size for a in n]) if size > 1.0 else (0.0, None)  # strona widoczna jest przeciwna do iloczynu


def repeats(pts, uvs, normal):
    """Ile jednostek świata przypada na powtórzenie tekstury w poziomie i w pionie ściany."""
    along = (-normal[2], 0.0, normal[0])
    size = math.hypot(along[0], along[2]) or 1.0
    a = [((p[0] * along[0] + p[2] * along[2]) / size, p[1]) for p in pts]
    for i in range(1, len(a) - 1):
        (x0, y0), (x1, y1), (x2, y2) = a[0], a[i], a[i + 1]
        d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(d) < 100:
            continue
        (u0, v0), (u1, v1), (u2, v2) = uvs[0], uvs[i], uvs[i + 1]
        ux = ((u1 - u0) * (y2 - y0) - (u2 - u0) * (y1 - y0)) / d
        vx = ((v1 - v0) * (y2 - y0) - (v2 - v0) * (y1 - y0)) / d
        uy = ((u2 - u0) * (x1 - x0) - (u1 - u0) * (x2 - x0)) / d
        vy = ((v2 - v0) * (x1 - x0) - (v1 - v0) * (x2 - x0)) / d
        flat, up = math.hypot(ux, vx), math.hypot(uy, vy)
        if flat > 1e-6 and up > 1e-6:
            return 1 / flat, 1 / up
    return None


def houses(obj):
    boxes = {}
    for material, pts, _ in faces(obj):
        kind, sector, _ = knowledge.split_material(material)
        if kind == "S":
            lo, hi = boxes.setdefault(sector, ([math.inf] * 3, [-math.inf] * 3))
            for p in pts:
                for i in range(3):
                    lo[i], hi[i] = min(lo[i], p[i]), max(hi[i], p[i])
    boxes = {s: b for s, b in boxes.items() if 400 < min(b[1][0] - b[0][0], b[1][2] - b[0][2]) and max(b[1][0] - b[0][0], b[1][2] - b[0][2]) < 2600 and 200 < b[1][1] - b[0][1] < 2200}
    grid = defaultdict(list)
    for s, (lo, hi) in boxes.items():
        for i in range(int((lo[0] - AROUND) // 1000), int((hi[0] + AROUND) // 1000) + 1):
            for k in range(int((lo[2] - AROUND) // 1000), int((hi[2] + AROUND) // 1000) + 1):
                grid[i, k].append(s)
    near = defaultdict(list)
    for material, pts, uvs in faces(obj):
        kind, _, name = knowledge.split_material(material)
        if kind or any(w in name for w in NATURE):
            continue
        m = [sum(p[i] for p in pts) / len(pts) for i in range(3)]
        for s in grid.get((int(m[0] // 1000), int(m[2] // 1000)), ()):
            lo, hi = boxes[s]
            if lo[0] - AROUND < m[0] < hi[0] + AROUND and lo[2] - AROUND < m[2] < hi[2] + AROUND and lo[1] - 150 < m[1] < hi[1] + ABOVE:
                near[s].append((name, pts, uvs))
    return boxes, near


def anatomy(box, around):
    lo, hi = box
    wall, roof, under, low, scale = Counter(), Counter(), Counter(), Counter(), defaultdict(list)
    slopes, narrow, wall_area, roof_points, wall_points = [], 0.0, 0.0, [], []
    for name, pts, uvs in around:
        area, n = shape(pts)
        if not area:
            continue
        ys = [p[1] for p in pts]
        if abs(n[1]) < 0.25:
            wall[name] += area
            wall_area += area
            wall_points += [(p[0], p[2]) for p in pts]
            width = area / max(1.0, max(ys) - min(ys))
            if min(width, max(ys) - min(ys)) < 45:
                narrow += area
            if max(ys) < lo[1] + 130:
                low[name] += area
            r = repeats(pts, uvs, n) if len(uvs) == len(pts) and area > 5000 else None
            if r:
                scale[name].append((*r, area))
        elif 0.25 <= n[1] < 0.96 and max(ys) > lo[1] + 180:
            roof[name] += area
            slopes.append((math.degrees(math.acos(n[1])), area))
            roof_points += pts
        elif n[1] < -0.25 and max(ys) > lo[1] + 150:
            under[name] += area
    if not wall_area or not roof:
        return None
    total = sum(roof.values())
    top = max(p[1] for p in roof_points)
    eave = min(p[1] for p in roof_points)
    return {"size": [round(hi[0] - lo[0]), round(hi[2] - lo[2])], "room_height": round(hi[1] - lo[1]), "eave": round(eave - lo[1]), "ridge": round(top - lo[1]),
            "slope": knowledge.weighted(slopes), "wall": wall.most_common(6), "wall_m2": round(wall_area / 1e4), "low": low.most_common(3), "roof": roof.most_common(4), "roof_m2": round(total / 1e4),
            "under": under.most_common(3), "narrow_share": round(narrow / wall_area, 3), "materials": len(set(wall) | set(roof) | set(under)),
            "scale": {k: [round(sum(r[i] * r[2] for r in v) / sum(r[2] for r in v)) for i in (0, 1)] for k, v in scale.items()}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("zen", type=Path)
    parser.add_argument("--name")
    a = parser.parse_args()
    label = a.name or a.zen.stem.upper()
    with ZenBridge("zenbridge-arch") as zb:
        obj = zb.exports / f"arch-{label.lower()}.obj"
        for p in (obj, obj.with_suffix(".mtl")):
            p.unlink(missing_ok=True)
        try:
            zb.call("open_world", path=str(a.zen))
            zb.call("export_mesh_obj", output=obj.name, normals=False)
            zb.close()  # pamięć backendu potrzebna jest teraz analizie
            boxes, near = houses(obj)
        finally:
            for p in (obj, obj.with_suffix(".mtl")):
                p.unlink(missing_ok=True)
    found = {s: r for s in boxes if (r := anatomy(boxes[s], near.get(s, [])))}
    share = lambda key: Counter(name for r in found.values() for name, _ in r[key][:1]).most_common(14)  # noqa: E731
    scale = defaultdict(list)
    for r in found.values():
        for name, (u, v) in r["scale"].items():
            scale[name].append((u, v))
    pairs = Counter((r["wall"][0][0], r["roof"][0][0]) for r in found.values())
    result = {"world": label, "sectors": len(boxes), "houses": len(found), "main_wall": share("wall"), "base": share("low"), "main_roof": share("roof"), "under": share("under"),
              "wall_and_roof": [[*k, n] for k, n in pairs.most_common(20)],
              "roof_slope": knowledge.percentiles([r["slope"]["p50"] for r in found.values()]), "narrow_share": knowledge.percentiles([r["narrow_share"] for r in found.values()], (5, 25, 50, 75, 95)),
              "materials_per_house": knowledge.percentiles([r["materials"] for r in found.values()]),
              "scale": {k: {"houses": len(v), "u": sorted(q[0] for q in v)[len(v) // 2], "v": sorted(q[1] for q in v)[len(v) // 2]} for k, v in scale.items() if len(v) >= 3}, "each": found}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{label}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "each"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
