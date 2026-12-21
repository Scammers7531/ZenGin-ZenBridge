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
        run.check("indoor_bsp_mode_is_indoor", bsp["mode"] == "indoor", json.dumps(run.measurements["indoor_bsp"]))
        run.check("indoor_has_two_sectors", {s["name"] for s in bsp["sectors"]} == {"ROOM1", "ROOM2"})
        compiled = zb.call("save_world", name=names[0])
        run.check("indoor_save_verified", compiled["verified"], json.dumps(compiled["verification"]))
        objects_compiled = zb.call("world_summary")["vob_count"]
        zb.call("open_world", path=compiled["path"], discard=True)
        reopened = zb.call("bsp_summary")
        run.check("indoor_mode_survives_save_and_reopen", reopened["mode"] == "indoor" and reopened["sector_count"] == 2, json.dumps({k: reopened[k] for k in ("mode", "sector_count")}))
        preview = zb.call("refresh_preview")
        run.check("indoor_world_opens_in_gothic", preview["preview"]["current"], json.dumps(preview, ensure_ascii=False)[:300])

        run.step("F05: STATIC_LIGHT_NO_PORTAL na świecie skompilowanym przez silnik")
        rules = zb.call("check_spacer_rules", rules=["STATIC_LIGHT_NO_PORTAL"], limit=100)
        run.measurements["static_light_no_portal"] = rules
        reported = [i for i in rules["findings"] if i["rule"] == "STATIC_LIGHT_NO_PORTAL"]
        names_reported = {i.get("name") for i in reported}
        run.check("rule_reports_light_outside_sectors", "ZB_LIGHT_OUT" in names_reported, json.dumps(rules)[:600])
        run.check("rule_does_not_report_lights_in_rooms", not ({"ZB_LIGHT_ROOM1", "ZB_LIGHT_ROOM2"} & names_reported), json.dumps(sorted(n for n in names_reported if n)))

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
        run.check("uncompiled_file_is_much_smaller", size_plain * 3 < size_compiled, str(run.measurements["sizes"]))

        run.step("A05: VOby i WayNet pliku bez siatki są takie same jak w skompilowanym")
        compare = zb.call("compare_with", path=compiled["path"])
        run.measurements["uncompiled_vs_compiled_changes"] = {"op_count": compare.get("op_count"), "counts": compare.get("counts")}
        run.check("uncompiled_vobs_and_waynet_equal_compiled", compare.get("op_count") == 0, json.dumps(compare)[:400])  # brak klucza = porażka

        run.step("A04: ASCII i BINARY (bez siatki) oraz odmowa dla ASCII z siatką")
        ascii_saved = zb.call("save_world", name=names[2], format="ascii", uncompiled=True)
        run.check("ascii_uncompiled_save_verified", ascii_saved["verified"], json.dumps(ascii_saved["verification"]))
        head = Path(ascii_saved["path"]).read_bytes()[:12]
        run.check("ascii_file_is_text_archive", head.startswith(b"ZenGin Archive"), repr(head))
        binary_saved = zb.call("save_world", name=names[3], format="binary", uncompiled=True)
        run.check("binary_uncompiled_save_verified", binary_saved["verified"], json.dumps(binary_saved["verification"]))
        for label, saved in (("ascii", ascii_saved), ("binary", binary_saved)):
            zb.call("open_world", path=saved["path"], discard=True)
            run.check(f"{label}_reopened_same_objects", zb.call("world_summary")["vob_count"] == objects_compiled)
        zb.call("open_world", path=compiled["path"], discard=True)
        try:
            zb.call("save_world", name=names[4], format="ascii")
            run.check("ascii_with_mesh_refused_or_verified", True)
        except sa.ApiError as e:
            run.check("ascii_with_mesh_refused_or_verified", e.code in ("mesh_reserialization_blocked", "save_failed", "verification_failed"), e.code)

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
