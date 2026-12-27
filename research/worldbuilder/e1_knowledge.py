#!/usr/bin/env python3
"""E1: czy z lokalnych światów da się samoczynnie wyciągnąć liczbowe reguły dla generatorów?

  python research/worldbuilder/e1_knowledge.py <katalog z ZEN> [--only OLDWORLD]
Wynik: build/worldbuilder/knowledge/<ŚWIAT>.json (lokalny indeks, poza Git). OBJ jest plikiem tymczasowym i znika po analizie.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from wb import knowledge
from wb.client import ROOT, ZenBridge

OUT = ROOT / "build" / "worldbuilder" / "knowledge"


def label(path):
    return ("G2_" if "Worlds_Addon" not in str(path) else "NK_") + path.stem.upper()


def extract(path):
    seconds, clock = {}, time.perf_counter()

    def lap(name):
        nonlocal clock
        now = time.perf_counter()
        seconds[name], clock = round(now - clock, 1), now

    obj = ROOT / "sandbox/zenbridge/exports" / f"wb-{label(path).lower()}.obj"
    for p in (obj, obj.with_suffix(".mtl")):
        p.unlink(missing_ok=True)
    try:
        with ZenBridge() as zb:
            zb.call("open_world", path=str(path))
            objects, offset = [], 0
            while True:
                page = zb.call("find_objects", limit=1000, offset=offset)
                objects += page["objects"]
                offset += page["returned"]
                if not page["has_more"]:
                    break
            sectors_of = []
            for i in range(0, len(objects), 1000):
                sectors_of += [e.get("sectors") or [] for e in zb.call("bsp_summary", locate=[o["position"] for o in objects[i:i + 1000]])["locate"]]
            net = zb.call("waynet_export")  # get_waypoint eksportuje całą sieć przy każdym punkcie: 1408 wywołań trwało 520 s
            points, edges = net["nodes"], {tuple(sorted((e["a"], e["b"]))) for e in net["edges"]}
            water = {knowledge.split_material(m["name"])[2] for m in zb.call("list_materials")["items"] if m["group"] == 5}
            lap("odczyt świata")
            zb.call("export_mesh_obj", output=obj.name, normals=False)
            lap("eksport siatki")
        rules, ground = knowledge.geometry_rules(obj, water)
    finally:
        for p in (obj, obj.with_suffix(".mtl")):
            p.unlink(missing_ok=True)
    lap("analiza siatki")
    classes = {}
    for o in objects:
        classes[o["type"]] = classes.get(o["type"], 0) + 1
    result = {"world": label(path), "units": "cm", "geometry": rules, "objects": {"count": len(objects), "classes": dict(sorted(classes.items(), key=lambda c: -c[1]))},
              "nature": knowledge.object_rules(objects, ground), "rooms": knowledge.room_rules(objects, sectors_of), "waynet": knowledge.waynet_rules(points, edges)}
    lap("analiza obiektów")
    result["seconds"] = seconds
    return result


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("--only")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    worlds = sorted((p for p in args.source.rglob("*.ZEN") if p.stat().st_size > 5_000_000), key=lambda p: p.stat().st_size)
    for path in worlds:
        if args.only and args.only.upper() not in label(path):
            continue
        result = extract(path)
        target = OUT / f"{label(path)}.json"
        target.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        print(label(path), result["seconds"], f"{target.stat().st_size // 1024} KB", flush=True)


if __name__ == "__main__":
    main()
