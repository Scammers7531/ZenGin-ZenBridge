#!/usr/bin/env python3
"""Weryfikacja engine_npc_spawn w prawdziwym Gothic II na kopii testowej (sandbox/native-regression).

Podmienia wtyczkę natywną w kopii testowej na aktualną z build/integration-native-x86, uruchamia serve,
teleportuje bohatera do waypointa, wstawia NPC i sprawdza, czy NPC pojawia się w silniku. Na końcu przywraca
poprzednią wtyczkę w kopii testowej. Oryginalnej instalacji Gothica ani źródłowego świata nie dotyka.

  python scripts/app/scenario_npc.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402  (Client, Run, sha256, WORLD)

ROOT = sa.ROOT
GAME_DLL = ROOT / "sandbox/native-regression/game/System/Autorun/ZenBridgeNative.dll"
NEW_DLL = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"
WAYPOINT = "NW_CITY_TO_FOREST_10"
INSTANCE = "BDT_1000_Bandit_L"


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-npc-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(GAME_DLL, backup)
    shutil.copy2(NEW_DLL, GAME_DLL)
    run.check("dll_swapped_in_test_copy", sa.sha256(GAME_DLL) == sa.sha256(NEW_DLL))
    world_hash = sa.sha256(sa.WORLD)
    ini_hash = sa.ini_baseline()
    shutil.copy2(sa.INI, out_dir / "Gothic.ini.before")  # dowód: stan sprzed przebiegu
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        zb.call("open_world", path=str(sa.WORLD))
        zb.call("refresh_preview")
        try:
            zb.call("engine_world_time", frozen=False)
        except sa.ApiError as e:
            run.check("world_clock_running", False, str(e))
        wp = zb.call("engine_waypoint", name=WAYPOINT)
        run.measurements["waypoint"] = wp
        pos = wp["position"]
        zb.call("engine_hero_teleport", position=[pos[0], pos[1] + 50.0, pos[2]])
        time.sleep(3)
        state_before = zb.call("engine_spawn_state")["spawn"]
        run.measurements["spawn_state_before"] = state_before

        spawn = zb.call("engine_npc_spawn", instance=INSTANCE, waypoint=WAYPOINT)
        run.measurements["spawn_valid"] = spawn
        run.check("spawn_valid_reports_queued", spawn.get("inserted") == 1, json.dumps(spawn)[:300])
        time.sleep(5)
        state_after = zb.call("engine_spawn_state")["spawn"]
        run.measurements["spawn_state_after"] = state_after
        run.check("engine_runs_check_insert_npcs", state_after.get("check_insert_calls", 0) > state_before.get("check_insert_calls", 0),
                  f"{state_before.get('check_insert_calls')} -> {state_after.get('check_insert_calls')}")

        bad = None
        try:
            bad = zb.call("engine_npc_spawn", instance=INSTANCE, waypoint="NW_NO_SUCH_WAYPOINT")
        except sa.ApiError as e:
            bad = {"error": str(e)}
        run.measurements["spawn_bad_waypoint"] = bad
        run.check("npc_in_world_npc_list", state_after.get("world_npcs", -1) > state_before.get("world_npcs", -1),
                  f"world_npcs {state_before.get('world_npcs')} -> {state_after.get('world_npcs')}")
        run.check("spawn_bad_waypoint_is_refused", isinstance(bad, dict) and "waypoint_not_found" in json.dumps(bad), json.dumps(bad)[:300])
        state_bad = zb.call("engine_spawn_state")["spawn"]
        run.check("refused_spawn_creates_no_npc", state_bad.get("world_npcs") == state_after.get("world_npcs"),
                  f"{state_after.get('world_npcs')} -> {state_bad.get('world_npcs')}")

        # NPC może pojawić się po kilku sekundach, gdy silnik przetworzy listę spawnu.
        name = spawn.get("name") or INSTANCE
        time.sleep(10)
        # engine_find i vob_dump nie widzą NPC (czytają drzewo VObów), więc prawdą jest lista NPC świata z spawn_hook.
        state_end = zb.call("engine_spawn_state")["spawn"]
        run.measurements["spawn_state_end"] = state_end
        seen = [1] if state_end.get("world_npcs", 0) > state_before.get("world_npcs", 0) else []
        run.measurements["engine_find_for_npc"] = zb.call("engine_live_find", name=name)
        run.measurements["found"] = seen
        run.check("npc_appears_in_engine", bool(seen), f"world NPC list: {state_before.get("world_npcs")} -> {state_end.get("world_npcs")}")
        found_count = run.measurements["engine_find_for_npc"].get("count", 0)
        run.check("engine_find_sees_npc", found_count > 0, f"engine_live_find count={found_count}")

        # G-11: pełne wczytanie podglądu tworzy nowy proces gry; zespawnowany NPC ma wrócić (odtworzony spawn).
        full = zb.call("refresh_preview", full=True)
        run.measurements["full_refresh"] = full["sync"]
        npc = full["sync"].get("npc") or {}
        run.check("full_refresh_reinserts_spawned_npc", npc.get("expected") == 1 and npc.get("restored") == 1 and not npc.get("failed"),
                  json.dumps(npc))
        time.sleep(10)
        after_full = zb.call("engine_live_find", name=name)
        run.measurements["engine_find_after_full_refresh"] = after_full
        run.check("npc_survives_full_refresh", after_full.get("count", 0) > 0, f"engine_live_find count={after_full.get('count', 0)}")
        zb.call("shutdown")
        program.wait(timeout=60)
    except Exception as e:  # zapis wyniku nawet przy błędzie
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=15)
        shutil.copy2(backup, GAME_DLL)
        run.check("previous_dll_restored", sa.sha256(GAME_DLL) == old_hash)
    run.check("source_world_unchanged", sa.sha256(sa.WORLD) == world_hash)
    shutil.copy2(sa.INI, out_dir / "Gothic.ini.after")
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)

    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, "
          f"{result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
