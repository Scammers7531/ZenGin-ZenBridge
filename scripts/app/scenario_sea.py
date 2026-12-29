#!/usr/bin/env python3
"""Woda tylko tam, gdzie grunt schodzi do jej poziomu (E24), w prawdziwym Gothic II na kopii testowej.

Tworzy wyspę z podanego ziarna, zapisuje ją i stawia postać na gruncie w wielu punktach brzegu i wyżej. Z --compare robi to samo na wcześniejszym
świecie (plik jest tylko kopiowany), żeby było widać różnicę. Zapisuje też te same ujęcia brzegu z obu światów.

  python scripts/app/scenario_sea.py --seed 11 --compare demo-island/demo-1/WYSPA11.ZEN   -> build/app-sea/<znacznik>/result.json + klatki PNG
"""
import argparse
import json
import math
import random
import shutil
import sys
import time
from pathlib import Path

from scenario_worldbuilder import ROOT, ApiError, Program

SHORE_BAND, HILLS = (15.0, 300.0), (300.0, 4000.0)
STANDS = (80, 125)  # wysokość środka postaci nad gruntem, na którym stoi


def is_water(material):
    return (material or "").upper().endswith(("ZB_SEA", "ZB_RIVER"))


def ground(zb, x, z):
    hit = zb.call("raycast", origin=[x, 20000.0, z], direction=[0, -1, 0])
    if not hit.get("hit") or is_water(hit["material"]) or abs((hit.get("normal") or [0, 0, 0])[1]) < 0.85:
        return None
    return hit["point"][1]


def spots(zb, count, seed):
    """Losowe, ale powtarzalne punkty gruntu: połowa tuż nad morzem, połowa wyżej."""
    rng, out = random.Random(seed), {"shore": [], "hills": []}
    for _ in range(12000):
        if all(len(v) >= count // 2 for v in out.values()):
            break
        a, r = rng.uniform(0, math.tau), 19000 * math.sqrt(rng.random())
        x, z = r * math.cos(a), r * math.sin(a)
        y = ground(zb, x, z)
        for name, (lo, hi) in (("shore", SHORE_BAND), ("hills", HILLS)):
            if y is not None and lo <= y < hi and len(out[name]) < count // 2:
                out[name].append((x, y, z))
    return out


def stand(zb, points):
    wrong, clear = [], []
    for x, y, z in points:
        zb.call("engine_hero_teleport", position=[x, y + 100, z])
        time.sleep(1.2)
        p = zb.call("engine_hero_position")["pos"]
        above = p[1] - y
        # drzewo albo głaz w punkcie wypycha postać w bok lub w górę; to nie jest wada wody, więc liczy się osobno
        if math.hypot(p[0] - x, p[2] - z) > 60 or above > STANDS[1]:
            clear.append([round(v) for v in (x, y, z)] + [round(above)])
        elif above < STANDS[0]:
            wrong.append([round(v) for v in (x, y, z)] + [round(above)])
    return {"points": len(points), "below_ground": wrong, "pushed_by_objects": clear}


def shots(zb, points, out, label):
    """Ujęcia z brzegu w stronę morza; te same punkty dla obu światów."""
    for n, (x, y, z) in enumerate(points):
        d = math.hypot(x, z) or 1.0
        zb.call("set_camera", position=[x - x / d * 900, y + 500, z - z / d * 900], target=[x + x / d * 3000, 0, z + z / d * 3000])
        time.sleep(2.5)
        shutil.copyfile(zb.call("screenshot", name="sea")["path"], out / f"{label}-{n}.png")


def visit(zb, path, count, seed, views, out, label):
    zb.call("open_world", path=str(path), discard=True)
    materials = [m["name"].upper() for m in zb.call("list_materials")["items"] if is_water(m["name"])]
    chosen = spots(zb, count, seed)
    zb.call("refresh_preview")
    zb.call("engine_set_time", hour=12, minute=0)
    zb.call("engine_world_time", frozen=False)
    result = {"water_materials": materials, **{name: stand(zb, points) for name, points in chosen.items()}}
    shots(zb, views or chosen["shore"][:4], out, label)
    return result, chosen


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--compare", type=Path)
    ap.add_argument("--points", type=int, default=150)
    args = ap.parse_args()
    out = ROOT / "build" / "app-sea" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    checks, data, started = [], {}, time.time()

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": str(detail)})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {str(detail)[:400]}", flush=True)

    def step(text):
        print(f"[{time.time() - started:6.0f}s] {text}", flush=True)
    zb = Program()
    try:
        views = None
        if args.compare:
            step(f"świat porównawczy {args.compare.name}")
            copy = out / "przed.ZEN"
            shutil.copyfile(args.compare, copy)
            data["before"], chosen = visit(zb, copy, args.points, args.seed, None, out, "przed")
            views = chosen["shore"][:4]
            step(json.dumps({k: len(data["before"][k]["below_ground"]) for k in ("shore", "hills")}))
        step("plan i budowa")
        zb.call("new_world", name=f"sea-{int(time.time())}", discard=True)
        plan = zb.call("wb_plan", spec={"type": "island", "seed": args.seed})
        data["plan"] = {k: plan[k] for k in ("sha256", "problems", "faces", "objects", "generator_version", "report")}
        check("plan_has_no_problems", not plan["problems"], plan["problems"])
        data["seconds"] = zb.call("wb_apply", plan=plan["plan"])["seconds"]
        matched = zb.call("wb_check", plan=plan["plan"])
        check("world_matches_plan_and_no_water_in_rooms", matched["ok"], matched["problems"][:3])
        saved = zb.call("save_world", name=f"SEA_{args.seed}")
        data["saved"] = saved["path"]
        step("postać na gruncie")
        data["after"], _ = visit(zb, saved["path"], args.points, args.seed, views, out, "po")
        check("water_belongs_to_the_outside", not [m for m in data["after"]["water_materials"] if m.startswith("S:")], data["after"]["water_materials"])
        for name in ("shore", "hills"):
            r = data["after"][name]
            check(f"hero_stands_on_the_ground_{name}", r["points"] >= args.points // 3 and not r["below_ground"], f"{r['points']} punktów, pod gruntem: {r['below_ground'][:5]}, przy obiektach: {len(r['pushed_by_objects'])}")
    except (ApiError, RuntimeError) as e:
        check("scenario_completed", False, e)
    finally:
        zb.close()
    failed = [c for c in checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"passed": not failed, "seconds": round(time.time() - started, 1), "checks": checks, "data": data}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(checks) - len(failed)}/{len(checks)} sprawdzeń, {time.time() - started:.0f} s -> {(out / 'result.json').relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
