#!/usr/bin/env python3
"""E31: czy library_remake liczy dobrze na prawdziwym świecie? Kontrola ze znaną odpowiedzią.

Z siatki świata powstaje kopia, w której każda ściana jest losowo pocięta na nowo, a znane części są przemapowane, przemalowane, powiększone
i usunięte. Porównanie musi zwrócić dokładnie te pola. Druga kontrola: świat z samym sobą.

  python research/worldbuilder/e31_remake.py <plik ZEN>      (plik jest tylko czytany; OBJ są tymczasowe)
"""
import json
import random
import sys
import time
from collections import Counter

from wb import remake
from wb.architecture import shape
from wb.client import ZenBridge
from wb.knowledge import split_material, stream


class Out:
    def __init__(self, path):
        self.f, self.v = open(path, "w", encoding="latin-1", newline="\n"), 0

    def face(self, material, points, uv):
        self.f.write(f"usemtl {material}\n" + "".join(f"v {a:.4f} {b:.4f} {c:.4f}\n" for a, b, c in points) + "".join(f"vt {u:.6f} {w:.6f}\n" for u, w in uv))
        self.f.write("f " + " ".join(f"{self.v + n + 1}/{self.v + n + 1}" for n in range(len(points))) + "\n")
        self.v += len(points)


def spoil(source, target, seed=5):
    """Zapisuje zmienioną kopię i zwraca prawdziwe pola zmian w m²."""
    rng, truth, out = random.Random(seed), Counter(), Out(target)
    for material, _, points, uv in stream(source):
        area, normal = shape(points)
        if split_material(material)[0] == "P" or not area or len(uv) != len(points):
            out.face(material, points, uv if len(uv) == len(points) else [(0, 0)] * len(points))
            if area and split_material(material)[0] != "P":
                truth["base"] += area
                truth["unknown"] += area
            continue
        truth["base"] += area
        draw = rng.random()
        kind = "removed" if draw < 0.04 else "remapped" if draw < 0.10 else "repainted" if draw < 0.15 else "kept"
        truth[kind] += area
        if kind == "removed":
            continue
        if kind == "remapped":
            uv = [(v + 0.31, u) for u, v in uv]
        middle = [sum(p[a] for p in points) / len(points) for a in range(3)]
        centre = [sum(t[a] for t in uv) / len(uv) for a in (0, 1)]
        name = "ZB_INNY_MATERIAL" if kind == "repainted" else material
        if rng.random() < 0.6:  # inne cięcie: wachlarz ze środka
            for n in range(len(points)):
                m = (n + 1) % len(points)
                out.face(name, [middle, points[n], points[m]], [centre, uv[n], uv[m]])
        else:
            turn = rng.randrange(len(points))
            out.face(name, points[turn:] + points[:turn], uv[turn:] + uv[:turn])
    out.f.close()
    return {k: round(v / 1e4, 1) for k, v in truth.items()}


def main():
    with ZenBridge("zenbridge-arch") as zb:
        a, b = zb.exports / "remake-a.obj", zb.exports / "remake-b.obj"
        for p in (a, b, a.with_suffix(".mtl")):
            p.unlink(missing_ok=True)
        try:
            zb.call("open_world", path=sys.argv[1], discard=True)
            zb.call("export_mesh_obj", output=a.name, normals=False)
            zb.close()
            for label, target in (("ten sam świat", a), ("znane zmiany", b)):
                truth = spoil(a, b) if target is b else None
                started = time.perf_counter()
                out = remake.compare(a, target)
                print(json.dumps({"kontrola": label, "prawda_m2": truth, "świat_m2": out["world_areas_m2"], "pierwowzór_m2": out["base_areas_m2"], "s": round(time.perf_counter() - started, 1)}, ensure_ascii=False), flush=True)
        finally:
            for p in (a, b, a.with_suffix(".mtl")):
                p.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
