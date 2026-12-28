#!/usr/bin/env python3
"""Drzwi i okno w istniejącym świecie, w miejscach wybranych przez program, sprawdzone przejściem postaci w grze.

  python scripts/app/scenario_rebuild.py <świat.ZEN>      -> build/app-rebuild/<znacznik>/ (wynik i klatki)
Tylko publiczne API i kopia testowa gry; plik źródłowy nie jest zmieniany.
"""
import argparse
import json
import math
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_worldbuilder import ROOT, Program  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("world", type=Path)
    ap.add_argument("--sectors", nargs="*", help="szukaj tylko w tych pomieszczeniach")
    args = ap.parse_args()
    out = ROOT / "build" / "app-rebuild" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    checks, data, started = [], {}, time.time()

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": str(detail)})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {str(detail)[:400]}", flush=True)
    zb = Program()

    def shot(label, eye, target):
        zb.call("set_camera", position=eye, target=target)
        time.sleep(2.5)
        zb.call("screenshot", name="rb-warmup")
        time.sleep(0.6)
        shutil.copyfile(zb.call("screenshot", name="rb-" + label)["path"], out / f"{label}.png")
    try:
        zb.call("open_world", path=str(args.world.resolve()))
        before = {s["name"]: s["portals"] for s in zb.call("bsp_summary")["sectors"]}
        check("search_needs_the_workshop", zb.refused("wb_openings", kind="door", sector="X") == "no_geometry_workspace")
        zb.call("geometry_open")
        chosen = {}
        for kind in ("door", "window"):
            for sector in args.sectors or sorted(before):
                if sector in {p["sector"] for p in chosen.values()}:
                    continue
                places = [p for p in zb.call("wb_openings", kind=kind, sector=sector, limit=5)["places"] if not p["behind"] and not p["blocked_by"]]
                if places:
                    chosen[kind] = places[0]
                    cut = zb.call("wb_cut_opening", place=places[0]["place"])
                    check(f"{kind}_cut", cut["removed"] and len(cut["portals"]) == 2, {**cut, "at": places[0]["centre"]})
                    check(f"{kind}_cannot_be_cut_twice", zb.refused("wb_cut_opening", place=places[0]["place"]) == "wall_changed")
                    break
        data["places"] = chosen
        check("program_found_a_door_and_a_window", set(chosen) == {"door", "window"}, {k: v["sector"] for k, v in chosen.items()})
        valid = zb.call("geometry_validate")
        check("geometry_valid", valid["errors"] == 0, valid["problems"][:2])
        revision = zb.call("status")["world"]["revision"]
        report = zb.call("compile_geometry", lighting="low", timeout=5400)
        after = {s["name"]: s["portals"] for s in report["compiled"]["sectors"]}
        check("one_revision", report["revision"] == revision + 1)
        check("all_rooms_kept", set(after) == set(before), sorted(set(before) ^ set(after)))
        for kind, p in chosen.items():
            check(f"{kind}_has_portals", after.get(p["sector"], 0) > before[p["sector"]], f"{before[p['sector']]} -> {after.get(p['sector'])}")
        zb.call("refresh_preview")
        zb.call("engine_set_time", hour=12, minute=0)
        for kind, p in chosen.items():
            c, n = p["centre"], p["normal"]
            shot(f"{kind}-outside", [c[0] - n[0] * 520 + n[2] * 160, c[1] + 90, c[2] - n[2] * 520 - n[0] * 160], c)
            shot(f"{kind}-inside", [c[0] + n[0] * 260, p["floor"] + 170, c[2] + n[2] * 260], c)
        door = chosen["door"]
        c, n = door["centre"], door["normal"]
        spot = lambda d: [c[0] + n[0] * d, door["floor"] + 95, c[2] + n[2] * d]  # noqa: E731
        zb.call("engine_world_time", frozen=False)
        walks = {}
        for name, a, b in (("out", 150, -260), ("in", -260, 150)):
            zb.call("engine_hero_teleport", position=spot(a))
            time.sleep(2)
            zb.call("engine_hero_walk", position=spot(b), turn_first=True)
            side, end = 0, time.time() + 12
            while time.time() < end:
                time.sleep(0.4)
                pos = zb.call("engine_hero_position")["pos"]
                side = sum((pos[i] - c[i]) * n[i] for i in (0, 2))
                if (side + door["thickness"]) * b > 0 and abs(side) > 90:
                    break
            walks[name] = {"end": round(side), "height": round(pos[1] - door["floor"])}
            check(f"character_walks_{name}_through_the_door", (side < -90 if b < 0 else side > 30) and abs(math.hypot(pos[0] - spot(b)[0], pos[2] - spot(b)[2])) < 260, walks[name])
        data["walks"] = walks
        zb.call("engine_world_time", frozen=True)
        zb.call("undo")
        check("undo_restores_the_building", {s["name"]: s["portals"] for s in zb.call("bsp_summary")["sectors"]} == before)
    finally:
        zb.close()
    failed = [c for c in checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"passed": not failed, "checks": checks, "data": data}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(checks) - len(failed)}/{len(checks)} sprawdzeń, {time.time() - started:.0f} s -> {out.relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
