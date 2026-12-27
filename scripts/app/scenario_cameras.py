#!/usr/bin/env python3
"""H11 i H13 w prawdziwym Gothic II (kopia testowa): klatka kamery z widoku, wyrównanie do podłoża i plik kamer dialogowych.

1. camera_frame_from_view: klatka powstaje z widoku A, widok przechodzi do B, a po uruchomieniu kamery fabularnej silnik (cscam_state,
   pozycja kamery gry) ma stać w A. Widok B jest kontrolą: przed uruchomieniem kamera gry stoi daleko od A.
2. place_on_ground(align_to_normal): oś góry obiektu odczytana z silnika równa normalnej podłoża z raycast na pochyłym terenie.
3. camera_presets_export: wyeksportowany plik (jedna kamera zmieniona) trafia do kopii gry, gra jest uruchamiana od nowa, a lista kamer
   dialogowych silnika (engine_dialog_cameras) pokazuje zmianę i tylko ją względem listy z oryginalnego pliku.
4. add_object(at): obiekt wskazany pikselem ląduje tam, gdzie promień silnika (pick) trafia w teren; camera_distance: w środku kadru.
   Do tego parametry time/index klatki, azimuth/elevation, max_objects i snap_to_ground, mierzone kamerą i bryłami z silnika.

  python scripts/app/scenario_cameras.py
"""
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diag_light_sectors as dl  # noqa: E402
import scenario_agent as sa  # noqa: E402
import scenario_npc as sn  # noqa: E402

ROOT = sa.ROOT
PRESETS = ROOT / "sandbox/native-regression/game/_work/Data/Presets/DialogCams.zen"


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-camera-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    dll_hash, preset_hash, ini_hash = sa.sha256(sn.GAME_DLL), sa.sha256(PRESETS), sa.ini_baseline()
    sa.keep_original(sn.GAME_DLL, out_dir / "ZenBridgeNative.dll.previous")
    sa.keep_original(PRESETS, out_dir / "DialogCams.original.zen")
    shutil.copy2(sn.NEW_DLL, sn.GAME_DLL)
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb = None
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        zb.call("open_world", path=str(sa.WORLD), discard=True)
        zb.call("refresh_preview")

        run.step("lista kamer dialogowych z oryginalnego pliku")
        before = zb.call("engine_dialog_cameras")
        run.measurements["engine_dialog_cameras_original"] = before
        run.check("engine_loaded_dialog_cameras", before["count"] == 8, json.dumps(before)[:300])

        run.step("klatka kamery z widoku")
        site = sa.Site(zb)
        a = [site.x, site.ground + 700.0, site.z]
        zb.call("set_camera", position=a, target=[a[0] + 300.0, a[1] - 200.0, a[2] + 500.0])
        time.sleep(1)
        camera = zb.call("add_object", type="zCCSCamera", name="ZB_VIEW_CAM", position=[a[0] + 2000.0, a[1], a[2]], properties={"total_duration": 30.0})["id"]
        frame = zb.call("camera_frame_from_view", id=camera)
        run.check("frame_position_is_the_view", math.dist(frame["frame"]["position"], a) < 1.0, json.dumps(frame["frame"]["position"]))
        zb.call("camera_frame_from_view", id=camera, target=True)
        stored = zb.call("get_object", id=camera)["properties"]
        run.check("one_position_and_one_target_frame", len(stored["position_frames"]) == 1 and len(stored["target_frames"]) == 1)

        # przed uruchomieniem kamery fabularnej: grająca kamera przejmuje widok
        run.step("obiekt wskazany w widoku")
        site.look(zb)
        lens = zb.call("project_points", points=[site.target])["camera"]
        eye, hits = lens["position"], []
        run.check("view_is_where_it_was_set", math.dist(eye, site.eye) < 1.0, f"{eye} vs {site.eye}")
        for fx in (0.2, 0.35, 0.5, 0.65, 0.8):
            for fy in (0.55, 0.7, 0.85):
                x, y = int(lens["width"] * fx), int(lens["height"] * fy)
                seen = zb.call("pick", x=x, y=y)
                if seen["kind"] == "world":
                    hits.append((x, y, seen["point"]))
        errors, rows = [], run.measurements.setdefault("at_pixel", [])
        for x, y, point in hits:
            made = zb.call("add_object", type="zCVob", name="ZB_AT", at={"pixel": [x, y]})
            errors.append(math.dist(made["object"]["position"], point))
            back = zb.call("project_points", points=[made["object"]["position"]])["points"][0]["pixel"]
            rows.append({"pixel": [x, y], "engine": point, "placed": made["object"]["position"], "back": back})
            errors[-1] = max(errors[-1], math.dist(back, [x + 0.5, y + 0.5]))
            zb.call("undo")
        run.check("object_at_pixel_is_where_the_engine_ray_hits", len(hits) >= 3 and max(errors) < 2.0, f"{len(hits)} pikseli, maks. różnica {max(errors or [0]):.3f}")
        ahead = zb.call("add_object", type="zCVob", name="ZB_AHEAD", at={"camera_distance": 250})["object"]["position"]
        centre = zb.call("project_points", points=[ahead])["points"][0]["pixel"]
        run.check("object_at_camera_distance_is_in_the_centre", abs(math.dist(ahead, eye) - 250.0) < 0.1 and math.dist(centre, [lens["width"] / 2, lens["height"] / 2]) < 1.0, f"{math.dist(ahead, eye):.2f} {centre}")
        zb.call("undo")

        run.step("parametry time/index, azimuth/elevation, max_objects, snap_to_ground")
        first = zb.call("camera_frame_from_view", id=camera, time=0.25, index=0)
        keys = zb.call("get_object", id=camera)["properties"]["position_frames"]
        run.check("frame_time_and_index_respected", len(keys) == 2 and keys[0]["time"] == 0.25 and math.dist(keys[0]["position"], eye) < 1.0 and math.dist(keys[1]["position"], a) < 1.0 and first["frame"]["time"] == 0.25,
                  json.dumps([[k["time"], k["position"]] for k in keys]))
        zb.call("undo")
        crate = zb.call("add_object", type="zCVob", name="ZB_FOCUS", position=[site.x, site.ground + 60.0, site.z], visual=sa.BARREL)["id"]
        zb.call("refresh_preview")
        box = zb.call("get_object", id=crate)["bbox"]
        # bez zamontowanych zasobów obiekt nie ma bryły w pliku i focus_object celuje w jego pozycję
        middle = [(p + q) / 2 for p, q in zip(box["min"], box["max"])] if math.dist(box["min"], box["max"]) > 1.0 else [site.x, site.ground + 60.0, site.z]
        angles = []
        for azimuth, elevation in ((90.0, 30.0), (200.0, 60.0)):
            zb.call("focus_object", id=crate, distance=400.0, azimuth=azimuth, elevation=elevation)
            time.sleep(1)
            view = zb.call("project_points", points=[middle])["camera"]["position"]
            d = [p - q for p, q in zip(view, middle)]
            angles.append(max(abs(math.degrees(math.atan2(d[0], d[2])) % 360 - azimuth), abs(math.degrees(math.asin(d[1] / math.hypot(*d))) - elevation), abs(math.hypot(*d) - 400.0)))
        run.check("focus_azimuth_and_elevation_match_engine_camera", max(angles) < 0.5, str(angles))
        site.look(zb)
        many, one = zb.call("observe", name="many"), zb.call("observe", name="one", max_objects=1)
        run.check("observe_max_objects_cuts_list_not_count", many["objects_total"] > 1 and len(many["objects"]) > 1 and len(one["objects"]) == 1 and one["objects_total"] == many["objects_total"], f"{many['objects_total']}")
        high = [site.x, site.ground + 500.0, site.z]
        loose, snapped = (zb.call("evaluate_placement", visual=sa.BARREL, position=high, snap_to_ground=flag, ignore_ids=[crate]) for flag in (False, True))
        run.check("snap_to_ground_false_keeps_height", math.dist(loose["position"], high) < 0.02 and abs(snapped["world_bounds"]["min"][1] - site.ground) < 1.0, f"{loose['position']} {snapped['world_bounds']['min']} podłoże {site.ground:.2f}")

        run.step("uruchomienie kamery fabularnej")
        b = [a[0] - 3000.0, a[1] + 800.0, a[2] - 3000.0]
        zb.call("refresh_preview", full=True)
        zb.call("set_camera", position=b, target=a)
        time.sleep(1)
        idle = zb.call("engine_cutscene_state", name="ZB_VIEW_CAM")
        run.check("control_camera_is_away_before_playback", math.dist(idle["cam_pos"], a) > 1000.0, json.dumps(idle)[:300])
        zb.call("engine_world_time", frozen=False)
        zb.call("engine_cutscene_trigger", name="ZB_VIEW_CAM")
        time.sleep(3)
        playing = zb.call("engine_cutscene_state", name="ZB_VIEW_CAM")
        run.measurements["cutscene_playing"] = playing
        run.check("engine_loaded_the_keys", playing["pos_keys"] == 1 and playing["target_keys"] == 1, json.dumps(playing)[:300])
        run.check("engine_camera_stands_where_the_view_was", math.dist(playing["cam_pos"], a) < 60.0, f"{playing['cam_pos']} vs {a}")

        run.step("wyrównanie do podłoża")
        slope = None
        # Liście i trawa nie mają kolizji, więc nie są gruntem; raycast je pokazuje, a place_on_ground ma je pominąć.
        no_collision = {m["name"] for m in zb.call("list_materials")["items"] if m["disable_collision"]}
        leaf = None
        for ring in range(1, 40):
            x, z = site.x + 150.0 * ring, site.z
            hit = zb.call("raycast", origin=[x, site.ground + 1500.0, z], direction=[0, -1, 0])
            if hit.get("hit") and hit["material"] in no_collision:
                leaf = leaf or (x, z, hit["point"][1])
                continue
            if hit.get("hit") and 15.0 < math.degrees(math.acos(min(1.0, abs(hit["normal"][1])))) < 50.0:
                slope = (x, z, hit)
                break
        run.check("sloped_ground_found", slope is not None)
        if slope:
            x, z, hit = slope
            normal = [c * (1 if hit["normal"][1] > 0 else -1) for c in hit["normal"]]
            barrel = zb.call("add_object", type="zCVob", name="ZB_ALIGN", position=[x, hit["point"][1] + 60.0, z], visual=sa.BARREL)["id"]
            placed = zb.call("place_on_ground", id=barrel, align_to_normal=True)
            zb.call("refresh_preview")
            up = zb.call("engine_object", id=barrel)["engine"]["up"]
            run.check("engine_up_axis_equals_ground_normal", max(abs(p - q) for p, q in zip(up, normal)) < 0.01 and placed["aligned_degrees"] > 10.0,
                      f"{up} vs {normal}, obrót {placed['aligned_degrees']:.1f}")
        run.check("tree_crown_found", leaf is not None)
        if leaf:
            x, z, crown = leaf
            barrel = zb.call("add_object", type="zCVob", name="ZB_UNDER_TREE", position=[x, crown + 60.0, z], visual=sa.BARREL)["id"]
            ground = zb.call("place_on_ground", id=barrel)["ground"]["point"][1]
            zb.call("refresh_preview")
            ray = dl.raw_call(f"raycast {x} {crown + 60.0} {z} 0 -3000 0 {2 | 32}")  # siatka świata w silniku, bez obiektów
            box = zb.call("engine_object", id=barrel)["engine"]["position"]
            run.check("object_above_tree_lands_on_engine_ground_not_on_leaves", ray.get("hit") and abs(ray["point"][1] - ground) < 1.0 and
                      abs(box[1] - ground) < 1.0 and crown - ground > 20.0, f"korona {crown:.1f}, grunt programu {ground:.1f}, grunt silnika {(ray.get('point') or [0, 0])[1]:.1f}, obiekt {box[1]:.1f}")

        run.step("zmieniony plik kamer dialogowych w silniku")
        name = f"dialogcams_{os.getpid()}.zen"
        imported = {c["name"]: c["id"] for c in zb.call("camera_presets_import")["cameras"]}
        changed = imported["DIALOGCAM_AL"]
        frames = zb.call("get_object", id=changed)["properties"]["position_frames"]
        frames[0]["position"][1] += 25.0
        frames[0]["original_pose"][13] += 25.0
        zb.call("set_property", id=changed, field="position_frames", value=frames)
        exported = zb.call("camera_presets_export", name=name)
        run.check("export_verified", exported["verified"] is True and exported["count"] == 8)
        # trwałość: kamera z widoku i zaimportowane kamery dialogowe po zapisie i ponownym otwarciu mają te same klatki
        wanted = {n: zb.call("get_object", id=i)["properties"] for n, i in {"ZB_VIEW_CAM": camera, **imported}.items()}
        saved = Path(zb.call("save_world", name=f"zb_cameras_{os.getpid()}")["path"])
        zb.call("open_world", path=str(saved))
        reread = {n: zb.call("get_object", id=next(o["id"] for o in zb.call("find_objects", name_regex=f"^{n}$")["objects"]))["properties"] for n in wanted}
        flat = lambda props: [[f["time"], *f["position"], *f["rotation"]] for k in ("position_frames", "target_frames") for f in props[k]]  # noqa: E731
        same = {n: len(flat(reread[n])) == len(flat(v)) > 0 and all(abs(x - y) < 1e-2 for a, b in zip(flat(reread[n]), flat(v)) for x, y in zip(a, b)) for n, v in wanted.items()}
        run.check("camera_from_view_survives_save_and_reopen", same["ZB_VIEW_CAM"], str(same))
        run.check("imported_cameras_survive_save_and_reopen", len(same) == 9 and all(same.values()), str(same))
        try:
            zb.call("camera_presets_import", path="nie_ma_takiego.zen")
            refused = False
        except sa.ApiError as e:
            refused = e.code == "file_not_found" and zb.call("status")["world"]["unsaved_changes"] is False
        run.check("missing_camera_file_is_refused_without_changes", refused)
        for item in saved.parent.glob(saved.name + "*"):
            item.unlink()
        zb.call("shutdown")
        program.wait(timeout=90)
        shutil.copy2(exported["path"], PRESETS)
        program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        zb.call("open_world", path=str(sa.WORLD), discard=True)
        zb.call("refresh_preview")
        after = zb.call("engine_dialog_cameras")
        run.measurements["engine_dialog_cameras_exported"] = after
        old, new = ({c["name"]: c for c in listing["cameras"]} for listing in (before, after))
        run.check("engine_reads_all_cameras_of_the_exported_file", sorted(old) == sorted(new) and len(new) == 8, json.dumps(sorted(new)))
        moved = new["DIALOGCAM_AL"]["first_pos"][1] - old["DIALOGCAM_AL"]["first_pos"][1]
        run.check("engine_sees_the_edited_key", abs(moved - 25.0) < 0.1, f"różnica {moved}")
        others = [n for n in old if n != "DIALOGCAM_AL" and any(math.dist(old[n][k], new[n][k]) > 0.05 for k in ("first_pos", "first_target"))]
        run.check("other_cameras_unchanged_in_engine", not others and math.dist(old["DIALOGCAM_AL"]["first_target"], new["DIALOGCAM_AL"]["first_target"]) < 0.05, str(others))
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
        time.sleep(1)
        shutil.copy2(out_dir / "ZenBridgeNative.dll.previous", sn.GAME_DLL)
        shutil.copy2(out_dir / "DialogCams.original.zen", PRESETS)
        run.check("previous_dll_restored", sa.sha256(sn.GAME_DLL) == dll_hash)
        run.check("dialog_cameras_file_restored", sa.sha256(PRESETS) == preset_hash)
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} -> {out_dir}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
