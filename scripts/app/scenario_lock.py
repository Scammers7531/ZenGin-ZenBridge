#!/usr/bin/env python3
"""Czy gracz może otworzyć skrzynię wytrychem i wyjąć z niej rzeczy? (F17, E35)

Na pustej podłodze stoi zamknięta skrzynia z kombinacją i leżą wytrychy. Postać dostaje te same klawisze co gracz; zamek, wytrychy i okno skrzyni obsługuje kod gry.
Kolejno: bez wytrycha i bez umiejętności skrzynia odmawia, zła kolejność cofa zamek i zużywa wytrychy, właściwa go otwiera, a każda rzecz trafia do ekwipunku.

  python scripts/app/scenario_lock.py   -> build/app-lock/<znacznik>/result.json
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_worldbuilder import ROOT, ApiError, Program  # noqa: E402

sys.path.insert(0, str(ROOT / "src" / "app"))
from zenbridge.worldbuilder import interactive  # noqa: E402

COMBINATION, PICKS = "LRLRRR", 4
CONTENTS = [("ItMi_Gold", 25), ("ItFo_Bread", 1), ("ItPo_Health_01", 2)]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = ROOT / "build" / "app-lock" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    checks, log, program = [], [], Program()
    call = program.call

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {str(detail)[:700]}", flush=True)

    hero = lambda: call("engine_hero_state")  # noqa: E731
    amount = lambda item: sum(i["amount"] for i in hero()["inventory"] if i["instance"].upper() == item.upper())  # noqa: E731

    def wait(done, seconds=10):
        end = time.time() + seconds
        while time.time() < end:
            s = hero()
            if done(s):
                return s
            time.sleep(0.3)
        return hero()

    def press(key):
        answer = call("engine_hero_press", key=key)
        log.append([key, answer["lock_step_before"], answer["lock_step"], (answer["mob"] or {}).get("locked")])
        time.sleep(0.9)
        return answer
    chest, spot = [1300, 40, 1300], [1300, 110, 1040]

    def start():
        call("engine_hero_teleport", position=spot)
        time.sleep(0.8)
        call("engine_hero_use", position=chest, state=1)
        return wait(lambda s: s["mob"], 7)

    def leave():
        call("engine_hero_use", position=chest, state=-1)
        wait(lambda s: not s["mob"] and not s["queue"], 8)
    try:
        call("new_world", name=f"lock{int(time.time())}", discard=True)
        call("add_object", type="zCVobStartpoint", name="START", position=[400, 120, 400])
        call("geometry_open", empty=True)
        call("geometry_add_faces", faces=[{"material": "FLOOR", "facing": [0, 1, 0], "vertices": [[0, 0, 0], [2600, 0, 0], [2600, 0, 2600], [0, 0, 2600]]}])
        for x in (0, 2600):
            call("geometry_add_box", min=[x - 40, 0, 0], max=[x + 40, 300, 2600], material="FLOOR")
        call("compile_geometry", lighting="none", timeout=1200)
        cls, visual, fields = interactive.chest("large", CONTENTS, COMBINATION)
        made = call("add_object", type=cls, name="ZB_CHEST", position=[1300, 0, 1300], visual=visual, properties=fields)["id"]
        low = call("get_object", id=made)["bbox"]["min"][1]
        call("move_object", id=made, position=[1300, 1 - low, 1300])
        for n in range(PICKS):
            call("add_object", type="oCItem", name="ITKE_LOCKPICK", position=[500 + 200 * n, 15, 600], properties={"instance": "ITKE_LOCKPICK"})
        call("refresh_preview", full=True)
        call("engine_world_time", frozen=False)
        time.sleep(1)

        check("chest_refuses_without_lockpick", not start()["mob"])
        leave()
        for n in range(PICKS):
            call("engine_hero_teleport", position=[500 + 200 * n, 110, 760])
            time.sleep(0.6)
            call("engine_hero_take", position=[500 + 200 * n, 15, 600])
            wait(lambda s, n=n: sum(i["amount"] for i in s["inventory"] if i["instance"].upper() == "ITKE_LOCKPICK") > n, 12)
        picks = amount("ITKE_LOCKPICK")
        check("lockpicks_are_picked_up", picks == PICKS, picks)
        check("chest_refuses_without_the_skill", not start()["mob"])
        leave()
        check("skill_is_set", call("engine_hero_talent", talent=5, level=1)["has"])
        s = start()
        check("chest_can_be_picked", s["mob"] and s["mob"]["locked"] and s["mob"]["state"] == 0, json.dumps(s["mob"])[:400])

        time.sleep(2.5)  # postać najpierw klęka; klawisz wciśnięty wcześniej gra pomija
        press("left" if COMBINATION[0] == "L" else "right")
        wrong = press("left" if COMBINATION[1] == "R" else "right")
        check("wrong_move_resets_the_lock", wrong["lock_step_before"] == 1 and wrong["lock_step"] == 0 and wrong["mob"]["locked"], json.dumps(log))
        for move in COMBINATION:
            last = press("left" if move == "L" else "right")
        s = wait(lambda s: s["mob"] and not s["mob"]["locked"], 5)
        check("combination_opens_the_lock", s["mob"] and not s["mob"]["locked"], json.dumps(log + [last["mob"]])[:900])
        left = amount("ITKE_LOCKPICK")
        check("lockpicks_only_break_on_mistakes", picks - 1 <= left <= picks, {"before": picks, "after": left})

        if not (hero()["mob"] or {}).get("state"):
            try:
                call("engine_hero_use", position=chest, state=1)
            except ApiError as e:
                log.append(["use", str(e)[:200]])
        s = wait(lambda s: s["mob"] and s["mob"]["state"] == 1, 10)
        check("lid_opens", s["mob"] and s["mob"]["state"] == 1, json.dumps(s["mob"])[:500])
        time.sleep(1.5)
        shot = Path(call("screenshot", name="lock-open")["path"])
        (out / "otwarta.png").write_bytes(shot.read_bytes())
        before = {item: amount(item) for item, _ in CONTENTS}
        presses = 0
        while presses < 60 and ((hero()["mob"] or {}).get("contents")):
            press("action")
            presses += 1
        got = {item: amount(item) - before[item] for item, _ in CONTENTS}
        check("everything_from_the_chest_is_in_the_inventory", got == dict(CONTENTS), json.dumps({"got": got, "presses": presses, "left": (hero()["mob"] or {}).get("contents")}))
        leave()
        check("hero_can_leave", not hero()["mob"])
    except Exception as e:  # noqa: BLE001
        check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        program.close()
    bad = [c for c in checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"passed": not bad, "checks": checks, "presses": log}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'PASSED' if not bad else 'FAILED'}: {len(checks) - len(bad)}/{len(checks)} -> {out}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
