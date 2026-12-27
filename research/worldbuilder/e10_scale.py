#!/usr/bin/env python3
"""E10: czas kompilacji samego terenu w silniku w zależności od liczby trójkątów (oświetlenie low, świat bez obiektów)."""
import json
import sys
import time

from e2_island import Run
from wb import island, terrain
from wb.client import ROOT, ApiError, ZenBridge
from wb.mesh import Mesh


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    run = Run("e10")
    exports = ROOT / "sandbox/zenbridge/exports"
    rows = []
    with ZenBridge() as zb:
        for n, cell in ((97, 500.0), (161, 300.0), (225, 215.0)):
            try:
                clock = time.perf_counter()
                t = terrain.island(n, cell, 11, 15500.0, 5200.0)
                m = Mesh()
                for tri in terrain.triangles(t, 11):
                    a, b, c, _ = tri
                    m.poly(terrain.classify(t, tri, 11, island.PALETTE), [a, b, c], (0, 1, 0), 600.0)
                made = time.perf_counter() - clock
                obj = exports / "wb-scale.obj"
                m.write_obj(obj)
                zb.call("new_world", name=f"wbe10-{n}-{int(time.time())}", discard=True)
                zb.call("add_object", type="zCVobStartpoint", name="START", position=[13.0, 3000.0, 17.0])
                zb.call("geometry_open", empty=True)
                zb.call("geometry_import_obj", path=str(obj))
                clock = time.perf_counter()
                report = zb.call("compile_geometry", lighting="low", timeout=7200)
                row = {"triangles": len(m.faces), "generate_s": round(made, 1), "total_s": round(time.perf_counter() - clock, 1), "seconds": report["seconds"],
                       "polygons": report["compiled"]["polygons"], "bsp_nodes": report["compiled"]["bsp_nodes"]}
                rows.append(row)
                run.check(f"compiled_{n}", report["compiled"]["polygons"] >= 0.98 * len(m.faces), json.dumps(row))
                obj.unlink()
                obj.with_suffix(".mtl").unlink()
            except ApiError as e:
                run.check(f"compiled_{n}", False, f"{e} {json.dumps(e.details, ensure_ascii=False)[:800]}")
    run.data["rows"] = rows
    return run.finish()


if __name__ == "__main__":
    sys.exit(main())
