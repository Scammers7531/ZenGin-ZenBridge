#!/usr/bin/env python3
"""Naprawa drzewa BSP w prawdziwym Gothic II (kopia testowa): ta sama kompilacja przed naprawą i po niej.

Program 1.0 kompiluje nierówny teren (syntetyczny albo z pliku --world), a scenariusz zachowuje wynik kompilatora sprzed naprawy. Potem oba
światy wczytuje silnik: postać staje na każdej zgubionej ścianie i na punktach kontrolnych, a zrzuty z góry są porównywane. Osobno sprawdzana
jest integralność pliku: poza listą ścian w liściach BSP nic się nie zmienia. Oryginalnych światów i instalacji gry scenariusz nie dotyka.

  python scripts/app/scenario_bsp_repair.py [--seed 1] [--cells 90] [--world plik.ZEN | --compiled plik.ZEN]
  -> build/app-bsp-repair-scenario/<znacznik>/result.json
"""
import argparse
import json
import math
import random
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402

sys.path.insert(0, str(sa.ROOT / "src" / "app"))
from zenbridge import bsptree, config  # noqa: E402
from zenbridge.__main__ import build_core  # noqa: E402
from zenbridge.api import Dispatcher  # noqa: E402


def terrain(path, seed, cells, step=200.0):
    """Nierówna siatka trójkątów z przesuniętymi wierzchołkami, w całości nad y=0 i bez wody."""
    rng = random.Random(seed)
    waves = [(rng.uniform(300, 900), rng.uniform(1500, 6000), rng.uniform(0, math.tau), rng.uniform(0, math.tau)) for _ in range(5)]
    lines, half = ["usemtl NW_NATURE_GRASS_01"], cells * step / 2
    for i in range(cells + 1):
        for k in range(cells + 1):
            edge = i in (0, cells) or k in (0, cells)
            x = i * step - half + (0 if edge else rng.uniform(-60, 60))
            z = k * step - half + (0 if edge else rng.uniform(-60, 60))
            y = 1500 + sum(a * 0.3 * math.sin((x * math.cos(d) + z * math.sin(d)) / w * math.tau + p) for a, w, p, d in waves) + rng.uniform(-15, 15)
            lines.append(f"v {x:.3f} {y:.3f} {z:.3f}")
    at = lambda i, k: i * (cells + 1) + k + 1  # noqa: E731
    for i in range(cells):
        for k in range(cells):
            a, b, c, d = at(i, k), at(i + 1, k), at(i + 1, k + 1), at(i, k + 1)
            lines += [f"f {a} {d} {c}", f"f {a} {c} {b}"]
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def integrity(before, after, lost):
    """Porównanie plików: zmieniają się tylko lista ścian w liściach, zakresy liści i trzy pola rozmiaru."""
    f, g = bsptree._File(before), bsptree._File(after)
    a, c = f.data, g.data
    part = lambda q, k: q.data[q.chunks[k][0]:sum(q.chunks[k])]  # noqa: E731
    old, new = _leaves(f), _leaves(g)
    n = a.index(b"\nEND\n") + 13
    return {"mesh_materials_lightmaps_sectors_same": all(part(f, k) == part(g, k) for k in f.chunks if k not in (bsptree.INDICES, bsptree.TREE)) and set(f.chunks) == set(g.chunks),
            "planes_and_structure_same": [q[3:] for q in f.tree] == [q[3:] for q in g.tree],
            "leaves_only_grow": len(old) == len(new) and all(m[:len(v)] == v for v, m in zip(old, new)),
            "only_lost_polygons_added": {x for v, m in zip(old, new) for x in m[len(v):]} == set(lost),
            "rest_of_file_same": a[:n] == c[:n] and a[n + 4:f.head + 4] == c[n + 4:g.head + 4] and a[f.end:] == c[g.end:]}


def _leaves(q):
    listed = q.indices()
    return [listed[n[1]:n[1] + n[2]] for n in q.tree if n[3] is None]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--cells", type=int, default=90)
    parser.add_argument("--world", help="świat, którego geometria ma być skompilowana zamiast terenu syntetycznego")
    parser.add_argument("--compiled", help="gotowy wynik kompilatora sprzed naprawy (BinSafe): bez kompilacji, samo porównanie")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = sa.ROOT / "build" / "app-bsp-repair-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    run, core, saved = sa.Run(out), build_core(config.load()), None
    api = Dispatcher(core)

    def call(command, /, **params):
        reply = api.handle({"command": command, "params": params})
        if not reply["ok"]:
            raise sa.ApiError(command, reply["error"])
        return reply["result"]

    raw, original = out / "PRZED.ZEN", bsptree.repair

    def spy(path):
        shutil.copyfile(path, raw)
        return original(path)

    def visit(label, path, spots):
        call("open_world", path=str(path), discard=True)
        call("refresh_preview")
        call("engine_set_time", hour=12, minute=0)
        call("engine_world_time", frozen=False)
        heights = {}
        for name, (x, y, z) in spots.items():
            call("engine_hero_teleport", position=[x, y + 100, z])
            time.sleep(2)
            heights[name] = round(call("engine_hero_position")["pos"][1] - y)
        for name, (x, y, z) in list(spots.items())[:3]:
            call("set_camera", position=[x, y + 700, z], target=[x, y, z + 10])
            time.sleep(2)
            shutil.copyfile(call("screenshot", name="bsp-repair")["path"], out / f"{label}-{name}.png")
        return heights

    try:
        bsptree.repair = spy
        if args.compiled:
            shutil.copyfile(args.compiled, raw)
        else:
            run.step("kompilacja")
            if args.world:
                call("open_world", path=args.world, discard=True)
                call("geometry_open")
            else:
                terrain(out / "teren.obj", args.seed, args.cells)
                call("new_world", name=f"ZBBSP{int(time.time())}", discard=True)
                call("geometry_open", empty=True)
                call("geometry_import_obj", path=str(out / "teren.obj"))
            result = call("compile_geometry", lighting="none")
            report = result["compiled"]["bsp_repair"]
            run.measurements["compile"] = {"bsp_repair": report, "seconds": result["seconds"]}
            run.check("every_lost_polygon_is_repaired", "error" not in report and report["orphans"] == report["repaired"], json.dumps(report))
            saved = Path(call("save_world", name=f"zb_bsp_repair_{int(time.time())}")["path"])
            run.check("saved_world_has_no_lost_polygons", bsptree.orphans(saved) == [])
        lost = bsptree.orphans(raw)
        run.measurements["lost"] = lost
        fixed = out / "PO.ZEN"
        shutil.copyfile(raw, fixed)
        report = original(fixed)
        run.measurements["repair"] = report
        run.check("repair_leaves_no_lost_polygons", report["orphans"] == report["repaired"] and bsptree.orphans(fixed) == [], json.dumps(report))
        for name, ok in integrity(raw, fixed, lost).items():
            run.check(name, ok)
        if lost:
            call("open_world", path=str(raw), discard=True)
            spots = {}
            for index, points in bsptree._File(raw).polygons(set(lost)).items():
                x, y, z = (sum(p[a] for p in points) / len(points) for a in range(3))
                hit = call("raycast", origin=[x, y + 200, z], direction=[0, -1, 0])
                if len(spots) >= 12 or not hit.get("point") or abs(hit["point"][1] - y) > 5 or abs((hit.get("normal") or [0, 1, 0])[1]) < 0.8:
                    continue  # tylko ściany będące gruntem, na którym da się stać
                spots[f"sciana_{index}"] = (x, y, z)
                near = call("raycast", origin=[x + 350, y + 400, z + 420], direction=[0, -1, 0])
                if near.get("point"):
                    spots[f"kontrola_{index}"] = tuple(near["point"])
            run.step(f"zgubione ściany: {len(lost)}, punkty próby: {len(spots)}")
            faces = [k for k in spots if k.startswith("sciana")]
            before, after = (visit("przed", raw, spots), visit("po", fixed, spots)) if faces else ({}, {})
            run.measurements["hero_above_ground"] = {"before": before, "after": after}
            holes = [k for k in faces if abs(before[k] - after[k]) > 20]  # postać spada albo silnik wyrzuca ją na wyższą powierzchnię
            run.measurements["holes_before"] = holes
            if faces:
                run.check("hero_stands_on_every_repaired_polygon", all(80 <= after[k] <= 120 for k in faces), json.dumps(after))
                run.check("control_points_unchanged", all(abs(after[k] - before[k]) <= 5 for k in spots if k not in faces), json.dumps(before))
                print(f"przed naprawą postać nie stała na ścianie w {len(holes)} z {len(faces)} punktów")
            else:
                print("żadna zgubiona ściana nie jest gruntem, na którym da się stać: brak próby w silniku")
        else:
            print("kompilator nie zgubił żadnej ściany: brak porównania w silniku")
    except Exception as e:  # noqa: BLE001 - wynik zapisujemy także po błędzie
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        bsptree.repair = original
        api.handle({"command": "shutdown", "params": {}})
        core.engine.kill() if hasattr(core.engine, "kill") and core.engine.running else None
        for path in filter(None, (saved, saved and Path(str(saved) + ".json"))):
            path.unlink(missing_ok=True)
    failed = [c for c in run.checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"checks": run.checks, "measurements": run.measurements}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(run.checks) - len(failed)}/{len(run.checks)}  {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
