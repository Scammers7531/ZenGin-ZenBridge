#!/usr/bin/env python3
"""Czy na wygenerowanej wyspie gracz może zbierać przedmioty, otwierać skrzynie i używać mebli? (F5, F16, F17)

Buduje wyspę publicznymi poleceniami, a potem steruje postacią w Gothic II: podnosi przedmioty z terenu i ze stołów, używa każdego obiektu interaktywnego
i sprawdza, czy zamknięte skrzynie odmawiają. Wszystko czytane jest z silnika.

  python scripts/app/scenario_loot.py --seed 81 [--world zapis.ZEN] [--items 1 --value 1 --locked 0.68] [--take 40]   -> build/app-loot/<znacznik>/result.json
"""
import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_worldbuilder import ROOT, Program  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=81)
    parser.add_argument("--world")
    parser.add_argument("--items", type=float, default=1.0)
    parser.add_argument("--value", type=float, default=1.0)
    parser.add_argument("--locked", type=float, default=0.68)
    parser.add_argument("--take", type=int, default=40)
    parser.add_argument("--furnishing", type=float, default=1.0)
    parser.add_argument("--only", default="", help="używa tylko obiektów, których model zawiera jeden z podanych tekstów (po przecinku); bez podnoszenia przedmiotów")
    parser.add_argument("--walk", action="store_true", help="na koniec wb_playtest: przejście do każdego pomieszczenia")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = ROOT / "build" / "app-loot" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    result, checks, program = {"seed": args.seed}, [], Program()
    call = program.call

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {str(detail)[:600]}", flush=True)

    def watch(seconds, done):
        end = time.time() + seconds
        while True:
            seen = call("engine_hero_state")
            if done(seen) or time.time() > end:
                return seen
            time.sleep(0.25)
    def close_menu():
        """Wybiera ostatnią pozycję otwartego menu gry (KONIEC). Łóżko otwiera je dopiero po chwili, a otwarte menu blokuje następny obiekt."""
        for _ in range(20):
            menu = call("engine_hero_state")["menu"]
            if not menu:
                return
            call("engine_hero_press", key="down" if menu["selected"] < menu["choices"] - 1 else "action")
            time.sleep(0.7)

    def pull(o):
        """Klawisz „do przodu” przy dźwigni i płytce; w trakcie animacji silnik odmawia, więc próbujemy, aż postać skończy chwyt."""
        for _ in range(10):
            try:
                return call("engine_hero_use", position=o["position"], state=1)
            except Exception as e:  # noqa: BLE001
                if "state_change_refused" not in str(e):
                    raise
                time.sleep(0.5)
        raise RuntimeError("silnik stale odmawia zmiany stanu")
    only = [w for w in args.only.upper().split(",") if w]
    try:
        if args.world:
            call("open_world", path=args.world, discard=True)
        else:
            call("new_world", name=f"loot-{args.seed}-{int(time.time())}", discard=True)
            plan = call("wb_plan", spec={"type": "island", "seed": args.seed, "items": args.items, "loot_value": args.value, "locked_chests": args.locked, "furnishing": args.furnishing})
            result["plan"] = {k: plan[k] for k in ("problems", "objects", "sha256", "seconds")} | {"loot": plan["report"].get("loot"), "doors": plan["report"].get("doors"), "skipped": plan["report"].get("furniture_skipped"), "land_m2": plan["report"]["terrain"]["land_m2"]}
            print("plan", json.dumps(result["plan"], ensure_ascii=False), flush=True)
            check("plan_has_no_problems", not plan["problems"], plan["problems"])
            call("wb_apply", plan=plan["plan"], lighting="low", timeout=3600)
            check("world_equals_the_plan", call("wb_check", plan=plan["plan"])["ok"])
            saved = call("save_world", name=f"loot-{args.seed}-{int(time.time())}")
            result["world"] = saved["path"]
            check("save_is_verified", saved["verified"])
        call("refresh_preview", full=True)
        call("engine_world_time", frozen=False)
        found = []
        while True:
            page = call("find_objects", limit=1000, offset=len(found))
            found += page["objects"]
            if not page["has_more"]:
                break
        items = [o for o in found if o["type"].startswith("oCItem")]
        mobs = [o for o in found if o["type"].startswith("oCMob") and (not only or any(w in (o.get("visual") or "").upper() for w in only))]
        items = [] if only else items
        result["counts"] = {"items": len(items), "interactive": dict(Counter(o["type"].split(":")[0] for o in mobs))}

        step = max(1, len(items) // args.take)
        chosen, taken, failed = items[::step], Counter(), []
        for o in chosen:
            x, y, z = o["position"]
            instance = call("get_object", id=o["id"])["properties"]["instance"].upper()
            before = sum(i["amount"] for i in call("engine_hero_state")["inventory"] if i["instance"].upper() == instance)
            got = False
            for dx, dz in ((90, 0), (-90, 0), (0, 90), (0, -90)):  # z którejś strony da się podejść, stół stoi czasem przy ścianie
                floor = call("raycast", origin=[x + dx, y + 60, z + dz], direction=[0, -1, 0])
                if not floor.get("hit") or not -170 < floor["point"][1] - y < 60:
                    continue
                call("engine_hero_teleport", position=[x + dx, floor["point"][1] + 100, z + dz])
                time.sleep(0.4)
                call("engine_hero_take", position=[x, y, z])
                amount = lambda s: sum(i["amount"] for i in s["inventory"] if i["instance"].upper() == instance)  # noqa: E731, B023
                got = amount(watch(5, lambda s: amount(s) > before)) > before  # noqa: B023
                if got:
                    break
            taken[got] += 1
            if not got:
                failed.append([instance, [round(v) for v in o["position"]]])
        result["taken"] = {"tried": len(chosen), "ok": taken[True], "failed": failed}
        check("every_sampled_item_can_be_picked_up", not failed, json.dumps(result["taken"]))

        table = []
        mobs.sort(key=lambda o: "BSANVIL" in (o.get("visual") or ""))  # kowadło po palenisku: rozgrzaną stal robi z surowej sama gra
        queue, again = list(mobs), set()
        while queue:
            o = queue.pop(0)
            fields = call("get_object", id=o["id"])["properties"]
            x, y, z = o["position"]
            row = {"visual": o.get("visual"), "at": [round(v) for v in o["position"]], "locked": bool(fields.get("locked")), "needs": fields.get("item") or ""}
            try:
                close_menu()
                for spot in call("engine_mob_spots", position=o["position"])["spots"]:  # łóżko ma dwie strony, a przy ścianie stoi tylko jedna wolna
                    sx, sy, sz = spot["pos"]
                    call("engine_hero_teleport", position=[sx, sy + 10, sz])  # przy samym miejscu użycia; dojście sprawdza wb_playtest
                    time.sleep(0.7)
                    if call("engine_mob_spots", position=o["position"])["usable_from_here"]:
                        break
                call("engine_hero_use", position=o["position"], state=1)
                if (o.get("visual") or "").upper().startswith("DOOR"):  # drzwi postać otwiera i puszcza, liczy się stan samych drzwi
                    watch(6, lambda s: not s["queue"])
                    time.sleep(1.5)
                    row["state"], seen = call("engine_mob_state", position=o["position"])["state"], call("engine_hero_state")
                else:
                    if (o.get("visual") or "").upper().startswith("LADDER"):  # po drabinie prowadzi trzymany klawisz (E38)
                        low = watch(8, lambda s: s["mob"])["pos"][1]
                        time.sleep(1.5)
                        call("engine_hero_press", key="up", hold=16)
                        top = watch(16, lambda s: not s["mob"])
                        call("engine_hero_press", key="up", hold=0.01)
                        row["climbed"] = round(top["pos"][1] - low)
                    if any(w in (o.get("visual") or "").upper() for w in ("TOUCHPLATE", "LEVER")):  # płytka i dźwignia czekają na klawisz „do przodu”
                        height = lambda: call("engine_mover_state", name=fields["mob_target"])["position"][1]  # noqa: E731, B023
                        watch(6, lambda s: s["mob"])
                        time.sleep(1)
                        closed = height()
                        pull(o)
                        time.sleep(13 if "LEVER" in o["visual"].upper() else 8)
                        row["wall_moved"] = round(abs(height() - closed))
                    seen = watch(8, lambda s: s["mob"] and s["mob"]["state"] >= 1)
                    row["state"] = seen["mob"]["state"] if seen["mob"] else 0
                if row.get("wall_moved", 0) > 200 or row.get("climbed", 0) > 150:  # postać puszcza płytkę od razu, więc liczy się skutek
                    row["state"] = 1
                hero = seen["pos"]
                if "BSFIRE" in (o.get("visual") or "").upper() and row["state"] == 1:  # gra oddaje rozgrzaną stal dopiero, gdy postać cofnie się od ognia (E40)
                    time.sleep(2.5)
                    call("engine_hero_use", position=o["position"], state=0)
                    watch(12, lambda s: not s["mob"] or s["mob"]["state"] == 0)
                    time.sleep(1.5)
                if row["needs"] in ("ITMI_FLASK", "ITMISWORDRAWHOT"):  # stół alchemiczny i kowadło otwierają menu gry; ostatnia pozycja to KONIEC
                    menu = watch(12, lambda s: s["menu"])["menu"]
                    row["menu"] = menu and menu["choices"]
                    if row["menu"]:  # kowadło po otwarciu menu wraca do stanu 0
                        row["state"] = 1
                    close_menu()
                    watch(8, lambda s: not s["menu"])
                if "BEDHIGH" in (o.get("visual") or "").upper():  # menu snu otwiera się po chwili i zablokowałoby następne łóżko
                    row["menu"] = bool(watch(8, lambda s: s["menu"])["menu"])
                    close_menu()
                row["off"] = round(((hero[0] - sx) ** 2 + (hero[2] - sz) ** 2) ** 0.5)
                call("engine_hero_use", position=o["position"], state=-1)
                watch(6, lambda s: not s["mob"] and not s["queue"])
            except Exception as e:  # noqa: BLE001
                row["error"] = str(e)[:160]
            # po łóżku postać jeszcze wstaje, gdy próba przenosi ją dalej; jedna powtórka w spokoju, policzona w wyniku
            if row.get("state") != 1 and not row["locked"] and row["needs"].upper() != "ITMISWORDBLADEHOT" and o["id"] not in again:
                again.add(o["id"])
                close_menu()
                watch(8, lambda s: not s["mob"] and not s["queue"])
                time.sleep(3)
                queue.insert(0, o)
                continue
            row["repeated"] = o["id"] in again
            table.append(row)
        result["use"] = table
        # wiadro do hartowania chce rozgrzanej klingi, którą ma w ręku tylko kowal przy pracy; gracz spotka się z odmową także w Khorinis
        bucket = [r for r in table if r["needs"].upper() == "ITMISWORDBLADEHOT"]
        check("bucket_refuses_without_a_hot_blade", all(r.get("state") == 0 for r in bucket), json.dumps(bucket))
        benches = [r for r in table if r["needs"] in ("ITMI_FLASK", "ITMISWORDRAWHOT")]
        check("alchemy_table_and_anvil_open_the_game_menu", all((r.get("menu") or 0) > 1 for r in benches), json.dumps(benches))
        open_ = [r for r in table if not r["locked"] and r not in bucket]
        check("every_unlocked_object_can_be_used", all(r.get("state") == 1 for r in open_), json.dumps([r for r in open_ if r.get("state") != 1])[:900])
        check("locked_chests_refuse", all(r.get("state") == 0 for r in table if r["locked"]), json.dumps([r for r in table if r["locked"] and r.get("state") != 0])[:600])
        result["use_summary"] = {"tried": len(table), "locked": sum(r["locked"] for r in table), "used": sum(r.get("state") == 1 for r in table), "used_on_second_try": [r["visual"] for r in table if r.get("repeated") and r.get("state") == 1]}
        print(json.dumps(result["use_summary"]), flush=True)
        for visual, tag in (("BSFIRE_OC.MDS", "kuznia"), ("LAB_PSI.ASC", "alchemia")):
            for o in [o for o in mobs if o.get("visual") == visual][:1]:
                r = call("get_object", id=o["id"])["rotation"]
                front = (-r[2], -r[8])  # oś -z obiektu: strona, z której się go używa
                x, y, z = o["position"]
                far, up = (900, 330) if tag == "kuznia" else (230, 170)
                call("engine_set_time", hour=12, minute=0)
                call("set_camera", position=[x + front[0] * far + front[1] * 250, y + up, z + front[1] * far - front[0] * 250], target=[x, y + 90, z])
                time.sleep(0.6)
                (out / f"{tag}.png").write_bytes(Path(call("screenshot", name=f"loot-{tag}")["path"]).read_bytes())
        if args.walk and not args.world:
            call("refresh_preview", full=True)  # po kowadle i stole alchemicznym postać miewa przerwy w marszu; trasy sprawdza świeża gra (E36)
            call("engine_set_time", hour=12, minute=0)
            call("engine_world_time", frozen=True)
            walk = call("wb_playtest", plan=plan["plan"])
            result["walk"] = walk
            check("hero_walks_through_doors_to_every_room", walk["ok"], json.dumps({"passed": walk["passed"], "routes": walk["routes"], "failed": [r for r in walk["results"] if not r["ok"]]})[:900])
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
