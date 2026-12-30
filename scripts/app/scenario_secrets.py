#!/usr/bin/env python3
"""Czy gracz może znaleźć i zdobyć każdy sekret wygenerowanej wyspy? (F18, E34)

Buduje wyspę, a potem w Gothic II postać: sprawdza, że ukryta ściana w krypcie zamyka przejście, uruchamia płytkę, wchodzi do komory i otwiera skrzynię;
idzie z rynku pieszo do szczytu i do każdego schowka drogą z raportu i zbiera to, co tam leży.

  python scripts/app/scenario_secrets.py --seed 82 [--walk]   -> build/app-secrets/<znacznik>/result.json
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_worldbuilder import ROOT, ApiError, Program  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=82)
    parser.add_argument("--secrets", type=int, default=5)
    parser.add_argument("--walk", action="store_true", help="także wb_playtest")
    parser.add_argument("--world", help="świat zapisany wcześniej z tego samego ziarna: bez kompilacji")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = ROOT / "build" / "app-secrets" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    result, checks, program = {"seed": args.seed}, [], Program()
    call = program.call

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {str(detail)[:700]}", flush=True)

    hero = lambda: call("engine_hero_state")  # noqa: E731

    def go(points, near=170.0):
        """Marsz przez punkty (x, z); zwraca None albo miejsce, w którym postać utknęła."""
        for x, z in points:
            y = hero()["pos"][1]
            order = {"position": [x, y, z], "turn_first": True}
            call("engine_hero_walk", **order)
            last, since, tries = None, time.time(), 0
            while True:
                time.sleep(0.3)
                p = hero()["pos"]
                if math.hypot(p[0] - x, p[2] - z) < near:
                    break
                if last is None or math.dist(p, last) > 25:
                    last, since = p, time.time()
                elif time.time() - since > 2.5:
                    tries += 1
                    if tries > 3:
                        return [round(v) for v in p], [round(x), round(z)]
                    call("engine_hero_walk", **order)
                    since = time.time()
        return None

    def use(position, presses=1):
        call("engine_hero_use", position=position, state=1)
        end, top, pressed = time.time() + 14, -1, 1
        while time.time() < end:
            mob = hero()["mob"]
            if mob:
                top = max(top, mob["state"])
                if mob["state"] == 0 and pressed < presses:
                    time.sleep(0.8)
                    try:
                        call("engine_hero_use", position=position, state=1)
                        pressed += 1
                    except ApiError as e:  # postać jeszcze podchodzi albo gra animację: gracz też wcisnąłby klawisz ponownie
                        if "refused" not in e.code:
                            raise
            if top >= 1:
                break
            time.sleep(0.25)
        time.sleep(1.0)
        call("engine_hero_use", position=position, state=-1)
        time.sleep(3)
        return top
    try:
        call("new_world", name=f"secrets-{args.seed}-{int(time.time())}", discard=True)
        plan = call("wb_plan", spec={"type": "island", "seed": args.seed, "secrets": args.secrets})
        found = plan["report"]["secrets"]
        result["plan"] = {"problems": plan["problems"], "sha256": plan["sha256"], "secrets": [{k: v for k, v in s.items() if k != "path"} for s in found]}
        print("plan", json.dumps(result["plan"], ensure_ascii=False)[:1500], flush=True)
        check("plan_has_no_problems", not plan["problems"], plan["problems"])
        if args.world:
            call("open_world", path=args.world, discard=True)
            check("world_equals_the_plan", call("wb_check", plan=plan["plan"])["ok"])
        else:
            call("wb_apply", plan=plan["plan"], lighting="low", timeout=3600)
            check("world_equals_the_plan", call("wb_check", plan=plan["plan"])["ok"])
            saved = call("save_world", name=f"secrets-{args.seed}-{int(time.time())}")
            result["world"] = saved["path"]
            check("save_is_verified", saved["verified"])
        call("refresh_preview", full=True)
        call("engine_set_time", hour=12, minute=0)
        call("engine_world_time", frozen=False)
        points = {n["name"]: n["position"] for n in call("waynet_export")["nodes"]}

        chamber = next((s for s in found if s["kind"] == "chamber"), None)
        if chamber:
            hall, side = points["WB_CRYPT_HALL_C"], points["WB_CRYPT_SIDEB"]
            cx, cy, cz = chamber["position"]
            call("engine_hero_teleport", position=hall)
            time.sleep(1)
            blocked = go([(cx, cz)])
            before = hero()["pos"]
            check("hidden_wall_closes_the_way", blocked is not None and math.hypot(before[0] - cx, before[2] - cz) > 380, str(blocked))
            d = math.hypot(cx - hall[0], cz - hall[2])
            back = [hall[0] - (cx - hall[0]) / d * 350, hall[1] + 90, hall[2] - (cz - hall[2]) / d * 350]
            look = [cx, cy + 130, cz]
            call("set_camera", position=back, target=look)
            time.sleep(0.6)
            shot = Path(call("screenshot", name="secret-closed")["path"])
            (out / "zamknieta.png").write_bytes(shot.read_bytes())
            call("engine_hero_teleport", position=side)
            time.sleep(1)
            closed = call("engine_mover_state", name=chamber["wall"])["position"][1]
            state = use(chamber["plate"], presses=2)
            time.sleep(7)
            sunk = closed - call("engine_mover_state", name=chamber["wall"])["position"][1]
            check("plate_sinks_the_wall", sunk > 290, json.dumps({"highest_plate_state_seen": state, "wall_sank": round(sunk, 1)}))
            call("set_camera", position=back, target=look)
            time.sleep(0.6)
            shot = Path(call("screenshot", name="secret-open")["path"])
            (out / "otwarta.png").write_bytes(shot.read_bytes())
            call("engine_hero_teleport", position=hall)
            time.sleep(1)
            stuck = go([(cx + (hall[0] - cx) / d * 150, cz + (hall[2] - cz) / d * 150)], near=90)
            check("hero_walks_into_the_chamber", stuck is None, str(stuck))
            check("chamber_chest_opens", use([cx, cy + 40, cz]) == 1)

        items = []
        while True:
            page = call("find_objects", limit=1000, offset=len(items))
            items += page["objects"]
            if not page["has_more"]:
                break
        for number, secret in enumerate(s for s in found if s["kind"] != "chamber"):
            sx, sy, sz = secret["position"]
            path = secret["path"]
            start = path[0]
            call("engine_hero_teleport", position=[start[0], call("raycast", origin=[start[0], 9000, start[1]], direction=[0, -1, 0])["point"][1] + 100, start[1]])
            time.sleep(1.5)
            stuck = go(path[1:], near=170)
            check(f"{secret['kind']}_{number}_is_reached_on_foot", stuck is None, json.dumps({"walk_m": secret["walk_m"], "stuck": stuck}))
            if stuck:
                continue
            call("set_camera", position=[sx + 330, sy + 260, sz + 330], target=[sx, sy + 20, sz])
            time.sleep(0.6)
            shot = Path(call("screenshot", name=f"secret-{number}")["path"])
            (out / f"{secret['kind']}{number}.png").write_bytes(shot.read_bytes())
            if secret["kind"] == "summit":
                chest = min((o for o in items if o["type"].startswith("oCMobContainer")), key=lambda o: math.dist(o["position"], (sx, sy, sz)))
                locked = call("get_object", id=chest["id"])["properties"].get("locked")
                top = use(chest["position"])
                check("summit_chest_answers_like_a_chest", top == (0 if locked else 1) or locked and top == -1, json.dumps({"locked": locked, "state": top}))
                continue
            near = [o for o in items if o["type"].startswith("oCItem") and math.hypot(o["position"][0] - sx, o["position"][2] - sz) < 90]
            got = 0
            for o in near:
                name = o["name"].upper()
                amount = lambda: sum(i["amount"] for i in hero()["inventory"] if i["instance"].upper() == name)  # noqa: E731, B023
                before = amount()
                call("engine_hero_take", position=o["position"])
                end = time.time() + 8
                while time.time() < end and amount() <= before:
                    time.sleep(0.3)
                got += amount() > before
            check(f"stash_{number}_is_collected", near and got == len(near), json.dumps({"items": len(near), "taken": got, "planned": secret["items"]}))
        if args.walk:
            call("engine_world_time", frozen=True)
            walk = call("wb_playtest", plan=plan["plan"])
            result["walk"] = walk
            check("hero_reaches_every_goal", walk["ok"], json.dumps({"passed": walk["passed"], "routes": walk["routes"], "failed": [r for r in walk["results"] if not r["ok"]]})[:900])
    except Exception as e:  # noqa: BLE001
        check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        program.close()
    bad = [c for c in checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"passed": not bad, **result, "checks": checks}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'PASSED' if not bad else 'FAILED'}: {len(checks) - len(bad)}/{len(checks)} -> {out}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
