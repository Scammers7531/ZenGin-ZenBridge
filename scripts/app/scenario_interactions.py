#!/usr/bin/env python3
"""Czy postać w prawdziwym Gothic II używa obiektów z katalogu WorldBuildera? (F16, F17, eksperyment E32)

Na pustej podłodze stoją: łóżko, krzesło, ławka, piec, kuźnia, kowadło, kocioł, skrzynie z zamkiem i bez, drzwi, dźwignia z ruchomą bramą oraz przedmioty.
Postać dostaje rozkazy takie jak w skryptach (AI_UseMob, AI_TakeItem), a wynik czytany jest z silnika.

  python scripts/app/scenario_interactions.py   -> build/app-interactions/<znacznik>/result.json
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402

ROOT = sa.ROOT
sys.path.insert(0, str(ROOT / "src" / "app"))
from zenbridge import config  # noqa: E402
from zenbridge.worldbuilder import interactive  # noqa: E402

sa.INI = Path(config.load().game_dir) / "System" / "Gothic.ini"  # kopia gry z konfiguracji, wspólna dla obu linii programu
sa.INI_BACKUP = sa.INI.with_name("Gothic.ini.zenbridge-backup")

ALL = ["BEDHIGH_NW_NORMAL_01.ASC", "CHAIR_NW_NORMAL_01.ASC", "BENCH_NW_CITY_01.ASC", "THRONE_NW_CITY_01.ASC", "STOVE_NW_CITY_01.ASC", "CAULDRON_OC.ASC", "BSFIRE_OC.MDS",
       "BSANVIL_OC.MDS", "BSSHARP_OC.MDS", "LAB_PSI.ASC", "BAUMSAEGE_1.ASC", "SMOKE_WATERPIPE.MDS", "INNOS_NW_MISC_01.ASC", "DOOR_NW_NORMAL_01.MDS"]

USE = [v for v in ALL if not sys.argv[1:] or any(a.upper() in v for a in sys.argv[1:])]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = ROOT / "build" / "app-interactions" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    run, ini = sa.Run(out), sa.ini_baseline()
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8"),
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        run.step("świat próbny")
        zb.call("new_world", name=f"interact{int(time.time())}", discard=True)
        zb.call("add_object", type="zCVobStartpoint", name="START", position=[130, 120, 130])
        zb.call("geometry_open", empty=True)
        size = 5200
        zb.call("geometry_add_faces", faces=[{"material": "FLOOR", "facing": [0, 1, 0], "vertices": [[0, 0, 0], [size, 0, 0], [size, 0, size], [0, 0, size]]}])
        for x in (0, size):  # niskie mury, żeby drzewo BSP miało więcej niż jeden liść
            zb.call("geometry_add_box", min=[x - 40, 0, 0], max=[x + 40, 300, size], material="FLOOR")
        zb.call("compile_geometry", lighting="none", timeout=1200)

        def add(cls, name, x, z, visual=None, lift=0, **fields):
            made = zb.call("add_object", type=cls, name=name, position=[x, 0, z], visual=visual, properties=fields)["id"]
            box = zb.call("get_object", id=made)["bbox"]
            zb.call("move_object", id=made, position=[x, -box["min"][1] + 1 + lift, z])
            return made

        spots, needs = {}, []
        for i, visual in enumerate(USE):
            x, z = 700 + 900 * (i % 5), 900 + 1000 * (i // 5)
            cls, fields = interactive.recipe(visual)
            add(cls, f"ZB_USE_{i}", x, z, visual, **fields)
            spots[visual] = [x, 60, z]
            if fields.get("item"):
                needs.append(fields["item"])
        chests = {"open": interactive.chest("normal", [("ItMi_Gold", 25), ("ItFo_Bread", 1)]), "locked": interactive.chest("large", [("ItMi_GoldNecklace", 1)], "LRLRRR")}
        for i, (label, (cls, visual, fields)) in enumerate(chests.items()):
            add(cls, f"ZB_CHEST_{label}", 700 + 900 * i, 3900, visual, **fields)
            spots[label] = [700 + 900 * i, 40, 3900]
        items = sorted(set(needs)) + ["ITKE_LOCKPICK", "ITMW_1H_VLK_MACE", "ITPO_HEALTH_01", "ITPL_HEALTH_HERB_01"]
        for i, item in enumerate(items):
            zb.call("add_object", type="oCItem", name=item, position=[400 + 140 * i, 15, 300], properties={"instance": item})
        switches = {("LEVER_1_OC.MDS", "oCMobSwitch", True): (2500, 124), ("LEVER_1_OC.MDS", "oCMobSwitch", False): (3100, 124), ("LEVER_1_OC.MDS", "oCMobInter", False): (3700, 124),
                    ("TOUCHPLATE_STONE.MDS", "oCMobSwitch", False): (4300, 0)}
        for n, ((visual, cls, rewind), (x, lift)) in enumerate(switches.items()):
            fields = {**interactive.recipe(visual)[1], "rewind": rewind}
            add(cls, f"ZB_SWITCH_{n}", x, 3900, visual, lift=lift, **{**fields, "mob_target": f"ZB_GATE_{n}"})
            zb.call("add_object", type="zCMover", name=f"ZB_GATE_{n}", position=[x, 160, 4700], visual="OC_LOB_GATE_SMALL2.3DS",
                    properties={"speed": 0.1, "keyframes": [{"position": [x, 160 + rise, 4700], "rotation": [0, 0, 0, 1]} for rise in (0, 300)]})
        zb.call("refresh_preview", full=True)
        zb.call("engine_world_time", frozen=False)
        time.sleep(1)

        def state():
            return zb.call("engine_hero_state")

        def watch(seconds, done):
            end, seen = time.time() + seconds, []
            while time.time() < end:
                seen.append(state())
                if done(seen[-1]):
                    break
                time.sleep(0.3)
            return seen

        have = lambda s, item: any(i["instance"].upper() == item.upper() for i in s["inventory"])  # noqa: E731
        run.step(f"podnoszenie: {len(items)} przedmiotów")
        taken = {}
        for i, item in enumerate(items):
            zb.call("engine_hero_teleport", position=[400 + 140 * i, 110, 450])
            zb.call("engine_hero_take", position=[400 + 140 * i, 15, 300])
            taken[item] = have(watch(12, lambda s, item=item: have(s, item))[-1], item)
        run.measurements["taken"] = taken
        run.check("hero_picks_up_every_item", all(taken.values()), json.dumps(taken))

        run.step("używanie obiektów")
        table = {}
        for visual in USE:
            x, _, z = spots[visual]
            zb.call("engine_hero_teleport", position=[x, 110, z - 260])
            time.sleep(0.6)
            order = zb.call("engine_hero_use", position=spots[visual], state=1)
            seen = watch(14, lambda s: s["mob"] and s["mob"]["state"] >= 1)
            used = [s["mob"] for s in seen if s["mob"]]
            table[visual] = {"scheme": order["mob"]["scheme"], "stand": order.get("stand"), "spots": order.get("free_spots"), "used": bool(used), "state": max((m["state"] for m in used), default=None)}
            if visual == USE[0]:
                zb.call("set_camera", position=[x + 350, 260, z - 350], target=[x, 60, z])
                run.keep(zb.call("screenshot", name="interactions-bed")["path"], "lozko")
            if visual.startswith("DOOR"):  # drzwi postać otwiera i zaraz puszcza, więc liczy się stan samych drzwi
                door = zb.call("engine_mob_state", position=spots[visual])
                table[visual].update({"door": door, "state": door.get("state")})
            zb.call("engine_hero_use", position=spots[visual], state=-1)
            left = watch(8, lambda s: not s["mob"] and not s["queue"])
            brief = lambda rows: [(round(s["pos"][0]), round(s["pos"][1]), round(s["pos"][2]), s["queue"], s["body_state"], s["mob"] and s["mob"]["state"], s["health"]) for s in rows]  # noqa: E731
            table[visual]["trace"] = {"use": brief(seen)[::4], "leave": brief(left)[::4]}
            run.check(f"uses_{visual.split('.')[0].lower()}", table[visual]["state"] == 1, json.dumps(table[visual])[:900])
        run.measurements["use"] = table

        run.step("skrzynie, dźwignia i brama")
        for label, expected in (("open", 1), ("locked", 0)):
            x, _, z = spots[label]
            zb.call("engine_hero_teleport", position=[x, 110, z - 260])
            time.sleep(0.6)
            order = zb.call("engine_hero_use", position=spots[label], state=1)
            seen = watch(10, lambda s: s["mob"] and s["mob"]["state"] >= 1)
            top = max((s["mob"]["state"] for s in seen if s["mob"]), default=0)
            run.check(f"chest_{label}_state_{expected}", top == expected, json.dumps({"order": order["mob"], "state": top}))
            zb.call("engine_hero_use", position=spots[label], state=-1)
            watch(6, lambda s: not s["mob"] and not s["queue"])
        for n, ((visual, cls, rewind), (x, lift)) in enumerate(switches.items()):
            zb.call("engine_hero_teleport", position=[x, 110, 3640])
            time.sleep(0.6)
            before = zb.call("engine_mover_state", name=f"ZB_GATE_{n}")
            order = zb.call("engine_hero_use", position=[x, 1 + lift, 3900], state=1)
            track, end, pressed = [], time.time() + 14, False
            while time.time() < end:
                if not pressed and track and track[-1][2] == 0:  # postać trzyma dźwignię i czeka na klawisz „do przodu”
                    zb.call("engine_hero_use", position=[x, 1 + lift, 3900], state=1)
                    pressed = True
                hero, gate = state(), zb.call("engine_mover_state", name=f"ZB_GATE_{n}")
                track.append([hero["queue"], hero["body_state"], hero["mob"] and hero["mob"]["state"], gate["act_keyframe_f"], gate["num_trigger_events"], gate["state"], *(zb.call("engine_mob_state", position=[x, 1 + lift, 3900])[k] for k in ("state", "state_target", "tmp_state"))])
            kept = [row for k, row in enumerate(track) if not k or row != track[k - 1]]
            after = zb.call("engine_mover_state", name=f"ZB_GATE_{n}")
            run.measurements[f"switch_{n}"] = {"order": order, "track": kept, "before": before, "after": after}
            moved = abs(after["position"][1] - before["position"][1]) > 150  # klatka ruchu rośnie także wtedy, gdy kolizja trzyma movera (E34)
            run.check(f"{visual.split('_')[0].lower()}_{cls}_{'rewind_' if rewind else ''}moves_the_gate", moved, json.dumps({"stand": order.get("stand"), "track": kept[:14]})[:700])
            zb.call("engine_hero_use", position=[x, 1 + lift, 3900], state=-1)
            watch(6, lambda s: not s["mob"] and not s["queue"])
    except Exception as e:  # noqa: BLE001
        run.check("scenario_completed", False, f"{type(e).__name__}: {e} {json.dumps(getattr(e, 'details', None), ensure_ascii=False)[:300]}")
    finally:
        try:
            zb.call("shutdown")
            program.wait(timeout=60)
        except Exception:  # noqa: BLE001
            program.kill()
            program.wait(timeout=15)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini)
    failed = [c for c in run.checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} -> {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
