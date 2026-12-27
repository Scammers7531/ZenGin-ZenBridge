#!/usr/bin/env python3
"""I06 / oCNpc: czy świat zapisany przez SAM silnik (oCGame::SaveWorld) niesie pełny oCNpc, który da się wczytać offline i użyć jako wzorca?

Sonda, nie test: wstawia NPC (engine_npc_spawn), zapisuje świat wtyczką (save_world: uncompiled ZEN z kopii testowej), otwiera zapis
backendem offline i raportuje, jakie obiekty oCNpc są w pliku, jakie mają pola i czy ZenKit odczytuje je w całości. Wynik:
build/app-npc-scenario/<znacznik>-template/result.json oraz surowe bloki oCNpc z pliku (jeśli plik jest ASCII).

  python scripts/app/diag_npc_template.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402
import scenario_npc as sn  # noqa: E402
import diag_region_polygons as dp  # noqa: E402

ROOT = sa.ROOT
WORLDS = ROOT / "sandbox/native-regression/game/_work/Data/Worlds"


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-npc-scenario" / (time.strftime("%Y%m%d-%H%M%S") + "-template")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(sn.GAME_DLL)
    sa.keep_original(sn.GAME_DLL, out_dir / "ZenBridgeNative.dll.previous")
    shutil.copy2(sn.NEW_DLL, sn.GAME_DLL)
    ini_hash = sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb = None
    saved = None
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        zb.call("open_world", path=str(sa.WORLD))
        zb.call("refresh_preview")
        zb.call("engine_world_time", frozen=False)
        wp = zb.call("engine_waypoint", name=sn.WAYPOINT)["position"]
        zb.call("engine_hero_teleport", position=[wp[0], wp[1] + 50.0, wp[2]])
        time.sleep(3)
        before = zb.call("engine_spawn_state")["spawn"]
        spawn = zb.call("engine_npc_spawn", instance=sn.INSTANCE, waypoint=sn.WAYPOINT)
        time.sleep(8)
        after = zb.call("engine_spawn_state")["spawn"]
        run.check("npc_in_engine_world", after.get("world_npcs", 0) > before.get("world_npcs", 0), f"{before.get('world_npcs')} -> {after.get('world_npcs')}")
        name = f"zb_npc_probe_{time.strftime('%H%M%S')}.ZEN"
        response = dp.raw_call(f"save_world {name}")
        run.measurements["save_world_response"] = response
        saved = WORLDS / name
        run.check("engine_wrote_world_file", saved.is_file() and saved.stat().st_size > 1000, str(response)[:200])
        if saved.is_file():
            head = saved.read_bytes()[:200]
            run.measurements["file_head"] = head.decode("latin-1", "replace")[:160]
            run.measurements["bytes"] = saved.stat().st_size
            text = saved.read_bytes()
            ascii_file = text[:20].startswith(b"ZenGin Archive") and b"ASCII" in text[:200]
            run.measurements["ascii"] = ascii_file
            if ascii_file:
                body = text.decode("latin-1")
                blocks = re.findall(r"\[% oCNpc[^\n]*\n(?:.*\n){0,400}?(?=\[% |\Z)", body)
                run.measurements["npc_blocks"] = len(blocks)
                if blocks:
                    (out_dir / "npc_first_block.txt").write_text(blocks[0][:20000], encoding="utf-8")
            offline_copy = out_dir / "engine_saved_npc_world.ZEN"
            shutil.move(str(saved), offline_copy)  # świat probe nie zostaje w katalogu światów kopii testowej
            probe = zb.call("open_world", path=str(offline_copy), discard=True)
            run.measurements["offline_open"] = probe
            summary = zb.call("world_summary")
            run.measurements["unknown_classes"] = summary["unknown_classes"]
            run.measurements["partial_classes"] = summary["partial_classes"]
            npcs = zb.call("find_objects", type="oCNpc", limit=50)
            run.measurements["npcs_offline"] = [{"id": o["id"], "name": o["name"], "position": o["position"]} for o in npcs["objects"]]
            run.check("offline_reads_engine_written_npcs", len(npcs["objects"]) >= 1, json.dumps(run.measurements["npcs_offline"])[:300])
            if npcs["objects"]:
                full = zb.call("get_object", id=npcs["objects"][-1]["id"])
                run.measurements["npc_fields"] = sorted(full["properties"])
                (out_dir / "npc_object.json").write_text(json.dumps(full, ensure_ascii=False, indent=1), encoding="utf-8")
    finally:
        try:
            if zb:
                zb.call("shutdown")
        except Exception:  # noqa: BLE001
            pass
        try:
            program.wait(timeout=60)
        except subprocess.TimeoutExpired:
            program.kill()
        shutil.copy2(out_dir / "ZenBridgeNative.dll.previous", sn.GAME_DLL)
        run.check("previous_dll_restored", sa.sha256(sn.GAME_DLL) == old_hash)
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
        run.check("no_leftover_ini_backup", not sa.INI_BACKUP.exists())
    result = {"passed": all(c["passed"] for c in run.checks), "checks": run.checks, "measurements": run.measurements, "saved_world": str(saved) if saved else None}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print("PASSED" if result["passed"] else "FAILED", out_dir)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
