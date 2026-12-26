#!/usr/bin/env python3
"""A05, A13, F05, A04 w prawdziwym Gothic II (kopia testowa sandbox/native-regression), jeden dom z dwoma pokojami.

  A13  compile_geometry(mode="indoor"): silnik buduje BSP w trybie indoor, tryb przechodzi do zapisanego pliku, świat otwiera się w grze.
  A05  save_world(uncompiled=true): plik z samymi VObami (bez MeshAndBsp), weryfikowany; po otwarciu bez siatki i BSP, z tymi samymi
       obiektami i WayNetem, otwierany przez silnik; geometria z zapisu skompilowanego wraca przez replace_world_geometry i daje
       świat równy skompilowanemu.
  A04  save_world(format=ascii|binary): zapis weryfikowany i ponownie wczytywalny (świat bez siatki; z siatką ZenKit nie zapisze
       ASCII bez zgody, co też sprawdzamy).
  F05  check_spacer_rules: STATIC_LIGHT_NO_PORTAL dla światła statycznego poza sektorami (ZB_LIGHT_OUT), nie dla świateł w pokojach.

  python scripts/app/scenario_uncompiled_indoor.py
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402
import scenario_geometry as sg  # noqa: E402
import scenario_region_light as rl  # noqa: E402

ROOT = sa.ROOT
SAVES = sg.SAVES


def cleanup(name):
    for path in SAVES.glob(f"{name}*"):
        path.unlink()


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-uncompiled-indoor-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    world_hash, ini_hash = sa.sha256(sg.WORLD), sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    pid = os.getpid()
    names = [f"uc-compiled-{pid}", f"uc-plain-{pid}", f"uc-ascii-{pid}", f"uc-binary-{pid}", f"uc-ascii-mesh-{pid}"]
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])

        run.step("A13: dom skompilowany w trybie indoor")
        rl.build_house(run, zb, mode="indoor", lighting="low")
        bsp = zb.call("bsp_summary")
        run.measurements["indoor_bsp"] = {k: bsp[k] for k in ("mode", "nodes", "leaves", "sector_count")}
        run.measurements["indoor_sector_names"] = sorted(sec["name"] for sec in bsp["sectors"])
        run.check("indoor_bsp_mode_is_indoor", bsp["mode"] == "indoor", json.dumps(run.measurements["indoor_bsp"]))
        # Tryb indoor: BSP dzieli świat na sektory sam (z portali), nazwy sektorów nie przechodzą (zmierzone: puste); nazwy pokoi dają tryb outdoor.
        run.check("indoor_has_engine_built_sectors", bsp["sector_count"] > 0 and bsp["leaves"] > 1, json.dumps(run.measurements["indoor_bsp"]))
        compiled = zb.call("save_world", name=names[0])
        run.check("indoor_save_verified", compiled["verified"], json.dumps(compiled["verification"]))
        objects_compiled = zb.call("world_summary")["vob_count"]
        zb.call("open_world", path=compiled["path"], discard=True)
        reopened = zb.call("bsp_summary")
        run.check("indoor_mode_survives_save_and_reopen", reopened["mode"] == "indoor" and reopened["sector_count"] == bsp["sector_count"] and reopened["nodes"] == bsp["nodes"] and
              reopened["leaves"] == bsp["leaves"], json.dumps({k: reopened[k] for k in ("mode", "sector_count", "nodes", "leaves")}))
        preview = zb.call("refresh_preview")
        run.check("indoor_world_opens_in_gothic", preview["preview"]["current"], json.dumps(preview, ensure_ascii=False)[:300])

        run.step("F05: STATIC_LIGHT_NO_PORTAL w świecie indoor (pomiar)")
        rules = zb.call("check_spacer_rules", rules=["STATIC_LIGHT_NO_PORTAL"], limit=100)
        run.measurements["static_light_no_portal_indoor"] = {"by_rule": rules["by_rule"], "names": sorted(i.get("name") or "" for i in rules["findings"])}

        run.step("A05: zapis samych VObów (uncompiled) i wczytanie")
        plain = zb.call("save_world", name=names[1], uncompiled=True)
        run.check("uncompiled_save_verified", plain["verified"], json.dumps(plain["verification"]))
        zb.call("open_world", path=plain["path"], discard=True)
        empty = zb.call("bsp_summary")
        run.check("uncompiled_file_has_no_mesh_and_bsp", empty["nodes"] == 0 and zb.call("geometry_summary")["polygons"] == 0, json.dumps(empty)[:200])
        run.check("uncompiled_file_has_same_objects", zb.call("world_summary")["vob_count"] == objects_compiled, str(objects_compiled))
        zb.call("refresh_preview")
        # Silnik otwiera taki plik (świat nieskompilowany) i dalsza kompilacja daje świat jak w Spacerze po wczytaniu UC.
        run.check("uncompiled_world_opens_in_gothic", zb.call("status")["preview"]["state"] in ("current", "stale"), json.dumps(zb.call("status")["preview"]))
        size_plain = Path(plain["path"]).stat().st_size
        size_compiled = Path(compiled["path"]).stat().st_size
        run.measurements["sizes"] = {"compiled": size_compiled, "uncompiled": size_plain}
        compiled_bytes, plain_bytes = Path(compiled["path"]).read_bytes(), Path(plain["path"]).read_bytes()
        run.check("uncompiled_file_is_smaller_and_has_no_mesh_chunk", size_plain < size_compiled and b"MeshAndBsp" in compiled_bytes and b"MeshAndBsp" not in plain_bytes
                  and b"VobTree" in plain_bytes and b"WayNet" in plain_bytes, str(run.measurements["sizes"]))

        run.step("A05: VOby i WayNet pliku bez siatki są takie same jak w skompilowanym")
        compare = zb.call("compare_with", path=compiled["path"])
        run.measurements["uncompiled_vs_compiled_changes"] = {"op_count": compare.get("op_count"), "counts": compare.get("counts")}
        run.check("uncompiled_vobs_and_waynet_equal_compiled", compare.get("op_count") == 0, json.dumps(compare)[:400])  # brak klucza = porażka

        run.step("A04: ASCII i BINARY (bez siatki) oraz odmowa dla ASCII z siatką")
        ascii_saved = zb.call("save_world", name=names[2], format="ascii", uncompiled=True)
        run.check("ascii_uncompiled_save_verified", ascii_saved["verified"], json.dumps(ascii_saved["verification"]))
        head = Path(ascii_saved["path"]).read_bytes()[:80]
        run.check("ascii_file_is_text_archive", head.startswith(b"ZenGin Archive") and b"ASCII" in head, repr(head))
        binary_saved = zb.call("save_world", name=names[3], format="binary", uncompiled=True)
        run.check("binary_uncompiled_save_verified", binary_saved["verified"], json.dumps(binary_saved["verification"]))
        for label, saved in (("ascii", ascii_saved), ("binary", binary_saved)):
            zb.call("open_world", path=saved["path"], discard=True)
            run.check(f"{label}_reopened_same_objects", zb.call("world_summary")["vob_count"] == objects_compiled)
        zb.call("open_world", path=compiled["path"], discard=True)
        polygons = zb.call("geometry_summary")["polygons"]
        try:
            whole = zb.call("save_world", name=names[4], format="ascii")
            zb.call("open_world", path=whole["path"], discard=True)
            got = (zb.call("world_summary")["vob_count"], zb.call("geometry_summary")["polygons"])
            run.check("ascii_with_mesh_refused_or_verified", whole["verified"] and polygons > 0 and got == (objects_compiled, polygons), f"{got} / {(objects_compiled, polygons)}")
            zb.call("open_world", path=compiled["path"], discard=True)
        except sa.ApiError as e:
            run.check("ascii_with_mesh_refused_or_verified", e.code in ("mesh_reserialization_blocked", "save_failed", "verification_failed"), e.code)

        run.step("F05: STATIC_LIGHT_NO_PORTAL w świecie outdoor z sektorami pokoi")
        rl.build_house(run, zb, mode="outdoor", lighting="low")
        outdoor = zb.call("bsp_summary")
        run.check("outdoor_world_is_outdoor_with_room_sectors", outdoor["mode"] == "outdoor" and {"ROOM1", "ROOM2"} <= {sec["name"].upper() for sec in outdoor["sectors"]}, json.dumps({k: outdoor[k] for k in ("mode", "sector_count")}))
        rules = zb.call("check_spacer_rules", rules=["STATIC_LIGHT_NO_PORTAL"], limit=100)
        run.measurements["static_light_no_portal_outdoor"] = rules
        names_reported = {i.get("name") for i in rules["findings"] if i["rule"] == "STATIC_LIGHT_NO_PORTAL"}
        lights = {o["name"] for o in zb.call("find_objects", type="zCVobLight", limit=100)["objects"]}
        run.check("rule_reports_exactly_the_light_outside_the_rooms", names_reported == {"ZB_LIGHT_OUT"} and {"ZB_LIGHT_OUT", "ZB_LIGHT_ROOM1", "ZB_LIGHT_ROOM2"} <= lights,
                  json.dumps({"reported": sorted(n for n in names_reported if n), "lights": sorted(lights)}))
        run.check("rule_severity_is_info", all(i["severity"] == "info" for i in rules["findings"] if i["rule"] == "STATIC_LIGHT_NO_PORTAL"))
        moved = zb.call("find_objects", name_contains="ZB_LIGHT_OUT")["objects"][0]["id"]
        room_pos = zb.call("get_object", id=zb.call("find_objects", name_contains="ZB_LIGHT_ROOM1")["objects"][0]["id"])["position"]
        zb.call("move_object", id=moved, position=room_pos)
        after = zb.call("check_spacer_rules", rules=["STATIC_LIGHT_NO_PORTAL"], limit=100)
        run.check("rule_stops_reporting_a_light_moved_into_a_room", not [i for i in after["findings"] if i["rule"] == "STATIC_LIGHT_NO_PORTAL"], json.dumps(after["findings"])[:300])
        zb.call("undo")

        zb.call("shutdown")
        program.wait(timeout=60)
    except Exception as e:  # zapis wyniku nawet przy błędzie
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=15)
        for name in names:
            cleanup(name)
    run.check("source_world_unchanged", sa.sha256(sg.WORLD) == world_hash)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {(out_dir / 'result.json').relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
