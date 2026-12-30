#!/usr/bin/env python3
"""Czy gracz może otworzyć i opróżnić każdą skrzynię wygenerowanej wyspy tym, co na niej znajdzie? (F17, F18, E35)

Postać z początkową zręcznością opróżnia otwarte skrzynie, w których leżą wytrychy, a potem otwiera zamknięte, nie znając kombinacji: próbuje w lewo, po pomyłce
w prawo i pamięta znane ruchy. Klawisze są te same co u gracza, a zamki, łamanie wytrychów i okno skrzyni obsługuje kod gry.
Dojście do skrzyń sprawdzają wb_playtest i scenario_secrets; tu postać zaczyna przy skrzyni.

  python scripts/app/scenario_treasure.py --seed 84 [--world PLIK]   -> build/app-treasure/<znacznik>/result.json
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_worldbuilder import ROOT, ApiError, Program  # noqa: E402

PICK = "ITKE_LOCKPICK"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=84)
    parser.add_argument("--world", help="świat zapisany wcześniej z tego samego ziarna: bez kompilacji")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = ROOT / "build" / "app-treasure" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    result, checks, program = {"seed": args.seed}, [], Program()
    call = program.call

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {str(detail)[:900]}", flush=True)

    hero = lambda: call("engine_hero_state")  # noqa: E731

    def bag():
        total = {}
        for i in hero()["inventory"]:
            total[i["instance"].upper()] = total.get(i["instance"].upper(), 0) + i["amount"]
        return total

    def wait(done, seconds):
        end = time.time() + seconds
        while time.time() < end:
            s = hero()
            if done(s):
                return s
            time.sleep(0.25)
        return hero()

    def press(key):
        answer = call("engine_hero_press", key=key)
        time.sleep(0.8)
        return answer

    def start(position):
        spots = call("engine_mob_spots", position=position)["spots"]
        front = next((s for s in spots if "FRONT" in s["name"]), spots[0])["pos"]
        call("engine_hero_teleport", position=[front[0], front[1] + 8, front[2]])
        time.sleep(1.0)
        call("engine_hero_use", position=position, state=1)
        return wait(lambda s: s["mob"], 8)["mob"]

    def leave(position):
        if hero()["mob"]:
            call("engine_hero_use", position=position, state=-1)
        wait(lambda s: not s["mob"] and not s["queue"], 8)

    def crack():
        """Kombinacja po omacku; zwraca (otwarte, pomyłki, znane ruchy)."""
        time.sleep(2.5)
        known, mistakes = [], 0
        for _ in range(160):
            step = hero()["mob"]
            if not step:
                return False, mistakes, known
            if not step["locked"]:
                return True, mistakes, known
            for n, move in enumerate(known):  # znany początek
                answer = press(move)
                if answer["lock_step"] <= answer["lock_step_before"]:  # klawisz pominięty podczas animacji podał wcześniej zły wniosek
                    mistakes += 1
                    known[n:] = ["right" if move == "left" else "left"]
                    break
            else:
                answer = None
            if answer or not (hero()["mob"] or {"locked": False})["locked"]:
                continue
            first = press("left")
            if first["lock_step"] > first["lock_step_before"]:
                known.append("left")
            else:
                mistakes += 1
                known.append("right")
            while hero()["mob"] and hero()["mob"]["locked"] and first["lock_step"] > 0:  # dalej od miejsca, w którym stoi zamek
                first = press("left")
                if first["lock_step"] > first["lock_step_before"]:
                    known.append("left")
                else:
                    mistakes += 1
                    known.append("right")
        return False, mistakes, known

    def empty():
        """Pokrywa w górę i każda rzecz do ekwipunku."""
        mob = hero()["mob"]
        if mob and mob["state"] == 0:
            try:
                call("engine_hero_use", position=mob["pos"], state=1)
            except ApiError:
                pass
        wait(lambda s: s["mob"] and s["mob"]["state"] == 1, 8)
        time.sleep(1.2)
        for _ in range(900):
            mob = hero()["mob"]
            if not mob or not mob["contents"]:
                return bool(mob)
            call("engine_hero_press", key="action")
            time.sleep(0.06)
        return False
    try:
        call("new_world", name=f"treasure-{args.seed}-{int(time.time())}", discard=True)
        plan = call("wb_plan", spec={"type": "island", "seed": args.seed})
        result["loot"] = plan["report"]["loot"]
        print("plan", json.dumps({"problems": plan["problems"], "loot": result["loot"]}, ensure_ascii=False), flush=True)
        if args.world:
            call("open_world", path=args.world, discard=True)
        else:
            call("wb_apply", plan=plan["plan"], lighting="low", timeout=3600)
            saved = call("save_world", name=f"treasure-{args.seed}-{int(time.time())}")
            result["world"] = saved["path"]
        check("world_equals_the_plan", not plan["problems"] and call("wb_check", plan=plan["plan"])["ok"])
        call("refresh_preview", full=True)
        call("engine_set_time", hour=12, minute=0)
        call("engine_world_time", frozen=False)
        call("engine_hero_talent", talent=5, level=1)
        chests, offset = [], 0
        while True:
            page = call("find_objects", type="oCMobContainer", limit=200, offset=offset)
            chests += [call("get_object", id=o["id"]) for o in page["objects"]]
            offset += len(page["objects"])
            if not page["has_more"]:
                break
        rows = []
        for chest in sorted(chests, key=lambda c: bool(c["properties"].get("locked"))):
            locked, wanted, before = bool(chest["properties"].get("locked")), {}, bag()
            for part in filter(None, chest["properties"]["contents"].split(",")):
                name, _, number = part.partition(":")
                wanted[name.upper()] = wanted.get(name.upper(), 0) + int(number or 1)
            row = {"position": [round(v) for v in chest["position"]], "locked": locked, "moves": len(chest["properties"].get("pick_string") or "")}
            rows.append(row)
            if chest["position"] and not start(chest["position"]):
                row["result"] = "postać nie sięga skrzyni" if before.get(PICK) or not locked else "brak wytrychów"
                leave(chest["position"])
                continue
            if locked:
                opened, row["mistakes"], known = crack()
                row["found"] = "".join(m[0].upper() for m in known) == chest["properties"]["pick_string"]
                row["picks_broken"] = before.get(PICK, 0) - bag().get(PICK, 0)
                if not opened:
                    row["result"] = "zamek nie ustąpił"
                    leave(chest["position"])
                    continue
            emptied, after = empty(), bag()
            gained = {k: after.get(k, 0) - before.get(k, 0) + (row.get("picks_broken", 0) if k == PICK else 0) for k in wanted}
            row["result"] = "opróżniona" if emptied and gained == wanted else f"niepełna: {gained} zamiast {wanted}"
            leave(chest["position"])
            print("   ", json.dumps(row, ensure_ascii=False), flush=True)
        result.update(chests=rows, lockpicks_left=bag().get(PICK, 0), inventory=bag())
        bad = [r for r in rows if r["result"] != "opróżniona"]
        check("open_chests_are_emptied", not [r for r in bad if not r["locked"]], json.dumps([r for r in bad if not r["locked"]], ensure_ascii=False))
        check("locked_chests_are_picked_and_emptied", not [r for r in bad if r["locked"]], json.dumps({"count": sum(r["locked"] for r in rows), "bad": [r for r in bad if r["locked"]]}, ensure_ascii=False))
        check("lockpicks_found_on_the_island_were_enough", not any(r["result"] == "brak wytrychów" for r in rows), json.dumps({"placed": result["loot"].get("lockpicks"), "broken": sum(r.get("picks_broken", 0) for r in rows), "left": result["lockpicks_left"]}))
    except Exception as e:  # noqa: BLE001
        check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        program.close()
    failed = [c for c in checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"passed": not failed, **result, "checks": checks}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(checks) - len(failed)}/{len(checks)} -> {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
