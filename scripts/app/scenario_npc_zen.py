#!/usr/bin/env python3
"""I06: oCNpc zapisany w ZEN przez ZenBridge, wczytany przez prawdziwy Gothic II (kopia testowa).

Silnik zapisuje w świecie (poza zapisem gry) tylko pola VOba i npcInstance; wcześniejsza postać ZenBridge (pełne pola jak w zapisie gry)
kończyła działanie silnika. Scenariusz:
1. NEWWORLD: dodanie dwóch oCNpc (różne instancje) i zwykłego obiektu po nich; odmowy (pole spoza świata, brak instancji).
2. Podgląd w silniku: gra nie kończy pracy, na liście NPC świata przybywa dokładnie dwóch, engine_live_find znajduje ich po nazwie
   w podanej pozycji, a obiekt dodany po NPC jest na swoim miejscu (plik nie rozjechał się za NPC).
3. Zapis z weryfikacją, ponowne otwarcie, podgląd: to samo. Bez NPC (undo wszystkiego) przybywa zero (kontrola negatywna: liczba bazowa).

  python scripts/app/scenario_npc_zen.py
Wynik: build/app-npc-zen-scenario/<znacznik>/result.json
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402
import scenario_npc as sn  # noqa: E402

ROOT = sa.ROOT
NPCS = (("ZB_ZEN_NPC_A", "BDT_1000_BANDIT_L", 0.0), ("ZB_ZEN_NPC_B", "VLK_400_LARIUS", 200.0))


def refusal(zb, command, **params):
    try:
        zb.call(command, **params)
    except sa.ApiError as e:
        return str(e)
    return ""


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-npc-zen-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(sn.GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(sn.GAME_DLL, backup)
    shutil.copy2(sn.NEW_DLL, sn.GAME_DLL)
    ini_hash, world_hash = sa.ini_baseline(), sa.sha256(sa.WORLD)
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb, saved = None, None
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])

        def world_npcs():
            return zb.call("engine_spawn_state")["spawn"]["world_npcs"]

        def check_engine(label, baseline):
            count = world_npcs()
            run.check(f"{label}_engine_has_exactly_two_more_npcs", count == baseline + 2, f"{baseline} -> {count}")
            for name, instance, dx in NPCS:
                # po wczytaniu silnik nadaje NPC nazwę instancji (skrypt), więc nazwa VOba z pliku nie jest już widoczna w grze
                found = zb.call("engine_live_find", name=instance)
                run.measurements[f"{label}_{name}"] = found
                text = json.dumps(found).upper()
                near = [o for o in found.get("objects", []) if o["class"] == "oCNpc" and abs(o["position"][0] - spot(dx)[0]) < 60.0 and abs(o["position"][2] - spot(dx)[2]) < 60.0]
                run.check(f"{label}_{name}_found_as_npc_at_position", found.get("count", 0) == 1 and len(near) == 1, text[:300])
                run.check(f"{label}_{name}_has_body_from_script", len(near) == 1 and near[0]["visual"].upper().endswith(".MDS"), str([o["visual"] for o in near]))
            marker = zb.call("engine_find", name="ZB_ZEN_AFTER")
            position = zb.call("measure_object", id=marker_id())["position"]
            run.check(f"{label}_object_after_npcs_is_intact", marker["count"] == 1 and all(abs(a - b) < 0.6 for a, b in zip(position, spot(400.0))), f"{position}")

        def marker_id():
            return zb.call("find_objects", name_contains="ZB_ZEN_AFTER")["objects"][0]["id"]

        def spot(dx):
            return [base[0] + dx, base[1] + 100.0, base[2]]

        zb.call("open_world", path=str(sa.WORLD), discard=True)
        zb.call("refresh_preview")
        base = zb.call("engine_waypoint", name=sn.WAYPOINT)["position"]
        baseline = world_npcs()
        run.measurements["baseline_npcs"] = baseline

        run.step("odmowy")
        run.check("missing_instance_refused", "npc_instance_required" in refusal(zb, "add_object", type="oCNpc", name="ZB_BAD", position=spot(0.0)))
        run.check("savegame_only_field_refused", "field_not_saved_in_world" in refusal(zb, "add_object", type="oCNpc", name="ZB_BAD", position=spot(0.0),
                                                                                       properties={"npc_instance": "BDT_1000_BANDIT_L", "level": 5}))
        run.check("refusals_add_nothing", zb.call("find_objects", name_contains="ZB_BAD")["total_matches"] == 0)

        run.step("dwa oCNpc w ZEN, podgląd w silniku")
        for name, instance, dx in NPCS:
            zb.call("add_object", type="oCNpc", name=name, position=spot(dx), properties={"npc_instance": instance})
        zb.call("add_object", type="zCVob", name="ZB_ZEN_AFTER", position=spot(400.0), visual=sa.BARREL)
        zb.call("refresh_preview", full=True)
        check_engine("preview", baseline)

        run.step("zapis, ponowne otwarcie, podgląd")
        result = zb.call("save_world", name=f"npc-zen-{os.getpid()}")
        saved = Path(result["path"])
        run.check("save_verified", result["verified"] is True, json.dumps(result.get("verification", {}))[:200])
        zb.call("open_world", path=str(saved), discard=True)
        offline = zb.call("find_objects", type="oCNpc", limit=10)
        instances = sorted(zb.call("get_object", id=o["id"])["properties"]["npc_instance"] for o in offline["objects"])
        run.check("reopened_file_has_both_instances", instances == sorted(i for _, i, _ in NPCS), str(instances))
        zb.call("refresh_preview", full=True)
        check_engine("reopened", baseline)

        run.step("kontrola negatywna: świat bez NPC")
        zb.call("open_world", path=str(sa.WORLD), discard=True)
        zb.call("refresh_preview", full=True)
        run.check("without_npcs_engine_count_returns_to_baseline", world_npcs() == baseline, str(world_npcs()))
    except Exception as e:  # zapis wyniku nawet przy błędzie
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}"[:600])
    finally:
        try:
            if zb:
                zb.call("shutdown")
        except Exception:  # noqa: BLE001
            pass
        try:
            program.wait(timeout=90)
        except subprocess.TimeoutExpired:
            program.kill()
        if saved:
            for p in saved.parent.glob(saved.name + "*"):
                p.unlink()
        time.sleep(1)
        shutil.copy2(backup, sn.GAME_DLL)
        run.check("previous_dll_restored", sa.sha256(sn.GAME_DLL) == old_hash)
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
        run.check("source_world_unchanged", sa.sha256(sa.WORLD) == world_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} -> {out_dir}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
