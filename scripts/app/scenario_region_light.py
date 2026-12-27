#!/usr/bin/env python3
"""G-10: przeliczenie oświetlenia w regionie w prawdziwym Gothic II na kopii testowej (sandbox/native-regression).

Buduje dom (dwa pokoje, jak scenariusz "dom" w scenario_geometry.py), a potem porównuje trzy stany z tych samych kamer:
  S0 - pełne przeliczenie z czerwonym i niebieskim światłem (punkt wyjścia),
  S1 - pokój 1: światło zmienione na białe, przeliczenie TYLKO w pudle pokoju 1 (region),
  S2 - to samo białe światło, pełne przeliczenie całego świata (wzorzec dla wnętrza pudła).
Kryteria:
  - wnętrze pudła po regionie równa się pełnemu przeliczeniu (S1 ~ S2 w pokoju 1);
  - pokój 2 poza pudłem po regionie nie zmienia się (S1 ~ S0 w pokoju 2);
  - silnik nie zgłasza zmian kolorów wierzchołków ani danych map świateł poza pudłem.
Wtyczka natywna z build/integration-native-x86 jest na czas przebiegu kopiowana do kopii testowej i przywracana.

  python scripts/app/scenario_region_light.py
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
import scenario_geometry as sg  # noqa: E402

ROOT = sa.ROOT
GAME_DLL = ROOT / "sandbox/native-regression/game/System/Autorun/ZenBridgeNative.dll"
NEW_DLL = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"
# Region obejmuje cały pokój 1 (ściany x = 30 i z = 1770, sufit y = 420); pokój 2 i zewnętrzne ściany są poza regionem.
# Poprzedni region (x 100..980, z 1100..1760) zostawiał ściany pokoju 1 poza pudłem, więc porównanie całego
# obrazu mierzyło stare, przywrócone oświetlenie tych ścian, a nie błąd wnętrza (pomiar 2026-12-20).
REGION = {"min": [0, 0, 1000], "max": [1014, 430, 1800]}  # 1014: ściana działowa po stronie pokoju 1; pokój 2 zaczyna się od x 1015
QUALITY = "mid"  # ta sama rozdzielczość map co przy kompilacji domu (lighting="mid"); inaczej mapy poza regionem zmieniają rozmiar
ROOM1_SHOT = ([900, 300, 1720], [200, 80, 1100])
ROOM2_SHOT = ([1900, 300, 1720], [1150, 80, 1100])
DIFF_INSIDE_TOLERANCE = 4.0   # średnia różnica składowych (0..255) wnętrza pudła względem pełnego przeliczenia
DIFF_OUTSIDE_TOLERANCE = 3.0  # średnia różnica składowych pokoju 2 względem stanu wyjściowego


def build_house(run, zb, material_properties=None, mode=None, lighting="mid"):
    """material_properties: {material: {pole: wartosc}} nadawane przed kompilacja (np. disable_lightmap: wielokaty oswietlane wierzcholkami)."""
    zb.call("open_world", path=str(sg.WORLD), discard=True)
    roots = [o["id"] for o in zb.call("list_children")["objects"]]
    zb.call("bulk_remove", targets={"ids": roots}, recursive=True)
    zb.call("add_object", type="zCVobStartpoint", name="START", position=[500, 120, 300])

    def light(name, position, colour, light_range):
        obj = zb.call("add_object", type="zCVobLight", name=name, position=position)["id"]
        for field, value in (("range", light_range), ("color", colour)):
            zb.call("set_property", id=obj, field=field, value=value)
        return obj

    light("ZB_LIGHT_ROOM1", [500, 330, 1400], [255, 30, 30, 255], 1100)
    light("ZB_LIGHT_ROOM2", [1500, 330, 1400], [30, 60, 255, 255], 1100)
    light("ZB_LIGHT_OUT", [-600, 1200, -200], [240, 240, 240, 255], 6000)
    zb.call("geometry_open", empty=True)
    zb.call("geometry_add_faces", faces=sg.house_faces())
    for material, properties in (material_properties or {}).items():
        zb.call("geometry_set_material", material=material, from_material=material, properties=properties)
    door = [[400, 10, 1015], [600, 10, 1015], [600, 300, 1015], [400, 300, 1015]]
    inner = [[1000, 10, 1300], [1000, 10, 1500], [1000, 300, 1500], [1000, 300, 1300]]
    zb.call("geometry_add_portal", vertices=door, facing=[0, 0, 1], front="ROOM1", back="")
    zb.call("geometry_add_portal", vertices=inner, facing=[1, 0, 0], front="ROOM2", back="ROOM1")
    report = zb.call("compile_geometry", lighting=lighting, **({"mode": mode} if mode else {}))
    run.measurements["house_compile"] = {"lightmaps": report["compiled"]["lightmaps"], "bsp_nodes": report["compiled"]["bsp_nodes"]}
    run.check("house_has_lightmaps", report["compiled"]["lightmaps"] > 0, str(report["compiled"]["lightmaps"]))
    return report


def restore_dll(backup, old_hash, timeout=30.0):
    """Gra może jeszcze chwilę trzymać plik po zakończeniu procesu; ponawiamy przywracanie."""
    deadline = time.time() + timeout
    while True:
        try:
            shutil.copy2(backup, GAME_DLL)
            return
        except PermissionError:
            if time.time() > deadline:
                raise
            time.sleep(0.5)


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-region-light-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(GAME_DLL, backup)
    shutil.copy2(NEW_DLL, GAME_DLL)
    run.check("dll_swapped_in_test_copy", sa.sha256(GAME_DLL) == sa.sha256(NEW_DLL))
    world_hash, ini_hash = sa.sha256(sg.WORLD), sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        build_house(run, zb)
        zb.call("refresh_preview")
        white_id = zb.call("find_objects", name_contains="ZB_LIGHT_ROOM1")["objects"][0]["id"]

        s0_r1 = sg.shot(run, zb, "s0_room1_full_colored", *ROOM1_SHOT)
        s0_r2 = sg.shot(run, zb, "s0_room2_full_colored", *ROOM2_SHOT)

        zb.call("set_property", id=white_id, field="color", value=[255, 255, 255, 255])
        region = zb.call("compile_lighting", quality=QUALITY, region=REGION, feather=0)  # ostra granica; pas przejściowy sprawdza scenario_region_seam.py
        zb.call("refresh_preview")
        run.measurements["region_compile"] = region
        engine = region.get("engine", {})
        run.check("region_outside_vertices_unchanged_after_restore", engine.get("remaining_changed_corners") == 0,
                  json.dumps(engine)[:500])
        run.check("region_outside_lightmaps_unchanged_after_restore", engine.get("remaining_changed_lightmaps") == 0,
                  json.dumps(engine)[:500])
        run.check("region_outside_map_data_restored", engine.get("remaining_changed_lightmaps") == 0 and engine.get("unrestorable_refs") == 0,
                  json.dumps(engine)[:500])
        s1_r1 = sg.shot(run, zb, "s1_room1_region_white", *ROOM1_SHOT)
        s1_r2 = sg.shot(run, zb, "s1_room2_region_white", *ROOM2_SHOT)

        full = zb.call("compile_lighting", quality=QUALITY)
        zb.call("refresh_preview")
        run.measurements["full_compile"] = full
        s2_r1 = sg.shot(run, zb, "s2_room1_full_white", *ROOM1_SHOT)
        s2_r2 = sg.shot(run, zb, "s2_room2_full_white", *ROOM2_SHOT)

        d_in_region = sg.difference(s1_r1, s2_r1)
        d_in_before = sg.difference(s0_r1, s2_r1)
        d_out_region = sg.difference(s0_r2, s1_r2)
        d_out_full = sg.difference(s0_r2, s2_r2)
        run.measurements["differences"] = {"inside_region_vs_full": d_in_region, "inside_before_vs_full": d_in_before,
                                           "outside_region_vs_before": d_out_region, "outside_full_vs_before": d_out_full}
        run.check("inside_region_matches_full_compile", d_in_region <= DIFF_INSIDE_TOLERANCE,
                  f"region vs full {d_in_region} (przed regionem {d_in_before}), tolerancja {DIFF_INSIDE_TOLERANCE}")
        run.check("outside_room2_unchanged_by_region", d_out_region <= DIFF_OUTSIDE_TOLERANCE,
                  f"pokój 2 region vs wyjście {d_out_region} (pełne {d_out_full}), tolerancja {DIFF_OUTSIDE_TOLERANCE}")
        zb.call("shutdown")
        program.wait(timeout=60)
    except Exception as e:  # zapis wyniku nawet przy błędzie
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=15)
        restore_dll(backup, old_hash)
        run.check("previous_dll_restored", sa.sha256(GAME_DLL) == old_hash)
    run.check("source_world_unchanged", sa.sha256(sg.WORLD) == world_hash)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, "
          f"{result['seconds']} s -> {(out_dir / 'result.json').relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
