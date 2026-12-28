#!/usr/bin/env python3
"""Czy wygenerowany świat "żyje" w silniku: potwór sam korzysta z freepointów, a świat przeżywa zapis i wczytanie gry.

  python scripts/app/scenario_world_life.py --seed 43      -> build/app-world-life/<znacznik>/result.json
Tylko publiczne API i kopia testowa gry. Zapis gry trafia do wolnego slotu i jest po próbie usuwany.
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

sys.path.insert(0, str(ROOT / "src" / "app"))
from zenbridge import config  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=43)
    ap.add_argument("--world", type=Path, help="gotowy zapis zamiast nowej wyspy")
    ap.add_argument("--monster", default="WOLF")
    args = ap.parse_args()
    out = ROOT / "build" / "app-world-life" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    checks, data, started = [], {}, time.time()

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": str(detail)})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {str(detail)[:500]}", flush=True)
    saves = Path(config.load().game_dir) / "saves"
    slot = next(s for s in range(20, 0, -1) if not (saves / f"savegame{s}").exists())
    zb = Program()
    try:
        if args.world:
            zb.call("open_world", path=str(args.world.resolve()))
        else:
            zb.call("new_world", name=f"life-{int(time.time())}")
            plan = zb.call("wb_plan", spec={"type": "island", "seed": args.seed})
            data["plan"] = {k: v for k, v in plan.items() if k != "goals"}
            check("plan_has_no_problems", not plan["problems"], plan["problems"])
            zb.call("wb_apply", plan=plan["plan"])
            matched = zb.call("wb_check", plan=plan["plan"])
            check("world_matches_plan", matched["ok"], matched["problems"][:3])
            data["saved"] = zb.call("save_world", name=f"LIFE_{args.seed}_{int(time.time())}")["path"]
        zb.call("refresh_preview")
        nodes = {n["name"]: n["position"] for n in zb.call("waynet_export")["nodes"]}
        roam = [o["position"] for o in zb.call("find_objects", type="zCVobSpot", limit=1000)["objects"] if o["name"].startswith("FP_ROAM")]
        camps = sorted(n for n in nodes if n.startswith("WB_CAMP_"))
        check("world_has_camps_with_freepoints", camps and len(roam) == 4 * len(camps), f"{len(camps)} obozowisk, {len(roam)} FP_ROAM")
        zb.call("engine_set_time", hour=12, minute=0)
        zb.call("engine_world_time", frozen=False)
        tracks = {}
        for camp in camps[:3]:
            centre = nodes[camp]
            away = min((p for n, p in nodes.items() if n.startswith("WB_ROAD") and math.dist(p, centre) > 1700), key=lambda p: math.dist(p, centre))
            zb.call("engine_hero_teleport", position=away)  # w zasięgu wstawiania NPC (4500), ale poza zasięgiem ataku
            time.sleep(2)
            zb.call("engine_npc_spawn", instance=args.monster, waypoint=camp)
            track = []
            for _ in range(45):
                time.sleep(2)
                seen = zb.call("engine_npc_list")["npcs"]
                data["last_seen"] = seen[:4]
                mine = [n for n in seen if n["instance"].upper() == args.monster and math.dist(n["pos"], centre) < 2500]
                if mine:
                    track.append(min(mine, key=lambda n: math.dist(n["pos"], centre)))  # sąsiednie obozowisko też bywa w zasięgu
            path = [t["pos"] for t in track]
            walked = sum(math.dist(a, b) for a, b in zip(path, path[1:]))
            used = {i for i, f in enumerate(roam) for p in path if math.hypot(p[0] - f[0], p[2] - f[2]) < 110}
            tracks[camp] = {"samples": len(track), "walked": round(walked), "freepoints_used": len(used), "states": sorted({t["state"] for t in track}),
                            "farthest": round(max((math.dist(p, centre) for p in path), default=-1)), "hp": track[-1]["hp"] if track else None}
            check(f"monster_uses_freepoints_{camp}", len(track) > 30 and used and tracks[camp]["farthest"] < 1200 and track[-1]["hp"] > 0, tracks[camp])
        data["monsters"] = tracks
        zb.call("engine_world_time", frozen=True)
        before = zb.call("engine_game_save", slot=slot)
        files = sorted(p.name for p in (saves / f"savegame{slot}").glob("*"))
        check("game_saved", any(f.upper().endswith(".SAV") for f in files), files)
        check("occupied_slot_is_refused", zb.refused("engine_game_save", slot=slot) == "savegame_exists")
        zb.call("engine_hero_teleport", position=nodes["WB_TOWN"])
        moved = zb.call("engine_hero_position")["pos"]
        after = zb.call("engine_game_load", slot=slot)
        data["game"] = {"before": before, "after": after}
        same = all(before[k] == after[k] for k in ("world", "vobs", "npcs", "polygons")) and abs(before["hours"] - after["hours"]) < 0.05 and 12 <= before["hours"] < 18
        check("loaded_game_matches_the_saved_one", same and math.dist(before["hero"], after["hero"]) < 60 and math.dist(moved, after["hero"]) > 500, data["game"])
        check("preview_is_marked_stale_after_loading", zb.refused("engine_hero_position") is not None)
        zb.call("refresh_preview")
        check("editor_works_after_loading_a_game", zb.call("status")["preview"]["state"] == "current")
    finally:
        zb.close()
        shutil.rmtree(saves / f"savegame{slot}", ignore_errors=True)
    failed = [c for c in checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"passed": not failed, "checks": checks, "data": data}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(checks) - len(failed)}/{len(checks)} sprawdzeń, {time.time() - started:.0f} s -> {out.relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
