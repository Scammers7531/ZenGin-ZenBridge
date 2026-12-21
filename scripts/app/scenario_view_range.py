#!/usr/bin/env python3
"""G-14 (zasięg widoku): strefa zCZoneVobFarPlaneDefault (pole vob_far_plane_z) zmienia to, co silnik rysuje w
prawdziwym Gothic II. Kontrola na pustym świecie (bez obiektów OLDWORLD):

  - bliska bryła (ok. 700 cm od kamery) - ma być widoczna przy każdym zasięgu,
  - daleka bryła (ok. 1700 cm) - przy zasięgu 1200 cm ma zniknąć z kadru, przy 12000 cm być widoczna,
  - wartość zasięgu przechodzi zapis, odczyt i ponowne otwarcie zapisanego świata.

Przebieg: new_world -> START -> geometria (dwie bryły, podłoga) -> compile_geometry -> refresh_preview ->
ustawienie kamery -> zrzut przy domyślnym zasięgu -> set_property(vob_far_plane_z=1200) -> refresh_preview ->
zrzut -> save_world -> open_world zapisu i odczyt pola.

  python scripts/app/scenario_view_range.py
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402
import scenario_geometry as sg  # noqa: E402  (changed_fraction)

ROOT = sa.ROOT
STONE = "G14_VIEW_STONE"
TEX_STONE = "OW_SURFACE_GRASSSTONES_06.TGA"
NEAR = {"min": [0.0, 0.0, 0.0], "max": [400.0, 300.0, 400.0]}        # bliska bryła BSP (kontrola: nie zmienia się)
FAR_POS = [1700.0, 0.0, 100.0]   # ok. 2000 cm od kamery: beczka (VOb) poza zasięgiem 1200 cm
NEAR_POS = [600.0, 0.0, -100.0]  # ok. 980 cm od kamery, poza bryłą BSP i w prawej części kadru: beczka w zasięgu
BARREL = "NW_HARBOUR_BARREL_01.3DS"
FLOOR = [[-3000, 0, -3000], [3000, 0, -3000], [3000, 0, 3000], [-3000, 0, 3000]]
CAMERA = ([-300.0, 350.0, -300.0], [900.0, 150.0, 150.0])
NEAR_FAR_PLANE = 1200.0
DEFAULT_FAR_PLANE = 12000.0


def zone_id(zb):
    found = zb.call("find_objects", type="zCZoneVobFarPlaneDefault", limit=10)
    items = found.get("items") or found.get("objects") or found.get("results") or []
    if not items:
        added = zb.call("add_object", type="zCZoneVobFarPlaneDefault", name="ZB_FAR_PLANE", position=[0.0, 0.0, 0.0])
        return added["id"]
    return items[0]["id"]


def box_around(pos, half=120.0, height=200.0):
    return {"min": [pos[0] - half, pos[1], pos[2] - half], "max": [pos[0] + half, pos[1] + height, pos[2] + half]}


def rect_of(zb, box):
    corners = [[x, y, z] for x in (box["min"][0], box["max"][0]) for y in (box["min"][1], box["max"][1])
               for z in (box["min"][2], box["max"][2])]
    pixels = [p["pixel"] for p in zb.call("project_points", points=corners)["points"] if p.get("pixel")]
    if not pixels:
        return None
    xs = [p[0] for p in pixels]
    ys = [p[1] for p in pixels]
    return (max(0, int(min(xs))), max(0, int(min(ys))), min(1599, int(max(xs))), min(899, int(max(ys))))


def settle_shot(zb, out_dir, label, position, target):
    zb.call("set_camera", position=position, target=target)
    time.sleep(3)
    zb.call("screenshot", name=f"view-warm-{label}")
    time.sleep(1)
    path = Path(zb.call("screenshot", name=f"view-{label}")["path"])
    dest = out_dir / f"view-{label}.png"
    dest.write_bytes(path.read_bytes())
    return dest


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-view-range-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    ini_before = sa.ini_baseline()
    run.measurements["gothic_ini_before"] = ini_before

    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    err_log = open(out_dir / "server.err", "w", encoding="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, stderr=err_log, text=True, encoding="utf-8")
    saved_path = None
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        zb.call("new_world", name=f"viewrange{os.getpid()}", discard=True)
        zb.call("add_object", type="zCVobStartpoint", name="START", position=[-500, 120, 300])
        zone = zone_id(zb)
        # beczki są VObami (zasięg widoku strefy dotyczy VObów, nie geometrii BSP)
        zb.call("add_object", type="zCVob", name="ZB_NEAR_BARREL", position=NEAR_POS, visual=BARREL)
        zb.call("add_object", type="zCVob", name="ZB_FAR_BARREL", position=FAR_POS, visual=BARREL)
        run.measurements["zone_id"] = zone
        zb.call("geometry_open", empty=True)
        zb.call("geometry_add_box", min=NEAR["min"], max=NEAR["max"], material=STONE)
        zb.call("geometry_add_faces", faces=[{"material": STONE, "facing": [0, 1, 0], "vertices": FLOOR}])
        zb.call("geometry_set_material", material=STONE, from_material=STONE, texture=TEX_STONE)
        report = zb.call("compile_geometry", lighting="low", timeout=1800)
        run.check("engine_compiled_scene", bool(report), json.dumps(report)[:160])
        zb.call("refresh_preview")

        obj = zb.call("get_object", id=zone)
        current = (obj.get("properties") or obj.get("fields") or {}).get("vob_far_plane_z", obj.get("vob_far_plane_z"))
        run.measurements["default_far_plane"] = current
        run.check("default_far_plane_readable", current is not None, json.dumps(obj)[:200])

        zb.call("set_camera", position=CAMERA[0], target=CAMERA[1])  # prostokąty liczone z kamery, z której robimy zrzuty
        near_rect = rect_of(zb, box_around(NEAR_POS))
        far_rect = rect_of(zb, box_around(FAR_POS))
        run.measurements["rects"] = {"near": near_rect, "far": far_rect}
        run.check("far_box_projected_on_screen", far_rect is not None)
        before = settle_shot(zb, out_dir, "far-default", *CAMERA)

        zb.call("set_property", id=zone, field="vob_far_plane_z", value=NEAR_FAR_PLANE)
        # strefę zasięgu silnik czyta przy wczytaniu świata: pełne wczytanie podglądu (full=True)
        zb.call("refresh_preview", full=True)
        after = settle_shot(zb, out_dir, "far-1200", *CAMERA)

        obj2 = zb.call("get_object", id=zone)
        readback = (obj2.get("properties") or obj2.get("fields") or {}).get("vob_far_plane_z", obj2.get("vob_far_plane_z"))
        run.check("far_plane_reads_back_1200", readback is not None and abs(float(readback) - NEAR_FAR_PLANE) < 0.5, str(readback))

        before_img, after_img = str(before), str(after)
        far_change = sg.changed_fraction(before_img, after_img, rect=far_rect) if far_rect else 0.0
        near_change = sg.changed_fraction(before_img, after_img, rect=near_rect) if near_rect else 1.0
        run.measurements["changed_fraction"] = {"far_box": far_change, "near_box": near_change}
        run.check("far_barrel_disappears_with_short_view_range", far_change > 0.02, f"{far_change:.4f}")
        run.check("near_barrel_stays_with_short_view_range", near_change < 0.02, f"{near_change:.4f}")

        saved = zb.call("save_world", name=f"viewrange-saved-{os.getpid()}")
        run.check("view_range_save_verified", saved.get("verified") is True, json.dumps(saved.get("verification"))[:160])
        saved_path = saved["path"]
        zb.call("shutdown")
        program.wait(timeout=180)
    except Exception as e:  # noqa: BLE001
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}"[:400])
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=60)

    if saved_path:
        program2 = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                                    stdout=subprocess.PIPE, stderr=err_log, text=True, encoding="utf-8")
        try:
            hello2 = json.loads(program2.stdout.readline())
            zb2 = sa.Client(hello2["url"], hello2["token"])
            zb2.call("open_world", path=saved_path, discard=True)
            found = zb2.call("find_objects", type="zCZoneVobFarPlaneDefault", limit=10)
            items = found.get("items") or found.get("objects") or found.get("results") or []
            value = None
            if items:
                detail = zb2.call("get_object", id=items[0]["id"])
                value = (detail.get("properties") or detail.get("fields") or {}).get("vob_far_plane_z", detail.get("vob_far_plane_z"))
            run.measurements["reloaded_far_plane"] = value
            run.check("view_range_survives_save_and_reload", value is not None and abs(float(value) - NEAR_FAR_PLANE) < 0.5, str(value))
            zb2.call("shutdown")
            program2.wait(timeout=60)
        except Exception as e:  # noqa: BLE001
            run.check("scenario_completed_part2", False, f"{type(e).__name__}: {e}"[:300])
        finally:
            if program2.poll() is None:
                program2.kill()
                program2.wait(timeout=60)

    run.check("gothic_ini_restored_to_start_state", sa.sha256(sa.INI) == ini_before, sa.sha256(sa.INI))
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, "
          f"{result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
