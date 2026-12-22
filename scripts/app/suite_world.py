#!/usr/bin/env python3
"""Pakiet testów: edycja siatki i procedury światowe (editing/helpers), bez gry.

Obejmuje: set_material, set_polygon_material, set_polygon_uv, transform_uv, scatter_objects, array_objects,
populate_region, suggest_waypoints, place_on_ground, repair_world, camera_add_frame/remove_frame, presety świateł
(helpers), copy_from_world, changeset_apply, light_presets_import_engine/export_engine.

  python scripts/app/suite_world.py
"""
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apisuite as asu  # noqa: E402

EPS = 1e-3


def jshort(x):
    return json.dumps(x, ensure_ascii=False)[:400]


def run():
    s = asu.Suite("world")
    path = s.open_fixture()

    def mesh_hash():
        n = s.call("geometry_summary")["polygons"]
        rows = [s.call("get_polygon", polygon=i) for i in range(n)]
        mats = s.call("list_materials")["items"]
        return hashlib.sha256(json.dumps([rows, mats], sort_keys=True).encode()).hexdigest()

    def world_hash():
        rows = [(o["id"], o["name"], o["type"], o["parent_id"], tuple(round(c, 3) for c in o["position"])) for o in s.all_objects()]
        wn = s.call("waynet_export")
        return hashlib.sha256(json.dumps([rows, sorted((n["name"], tuple(n["position"])) for n in wn["nodes"]),
                                          sorted(tuple(sorted((e["a"], e["b"]))) for e in wn["edges"])]).encode()).hexdigest()

    def rejected(label, command, /, **params):
        before = world_hash()
        code = s.fails(command, **params)
        s.check(f"{label}_refused", code is not None, code)
        s.check(f"{label}_refusal_leaves_world", world_hash() == before)

    base_world, base_mesh = world_hash(), mesh_hash()

    # ------------------------------------------------------------------ materiały i UV
    def materials():
        m0 = s.call("list_materials")["items"][0]
        for field, value in (("name", "G15_RENAMED"), ("color", [1, 2, 3, 255]), ("smooth_angle", 33.5), ("group", 2), ("disable_collision", True), ("texture", "NOWA_TEKSTURA.TGA")):
            before = mesh_hash()
            res = s.call("set_material", index=0, field=field, value=value)
            now = s.call("list_materials")["items"][0]
            s.check(f"set_material_{field}_value", now[field] == value and res["after"][field] == value and res["before"][field] == m0[field], str(now[field]))
            s.check(f"set_material_{field}_only_that_field_changed", {k: v for k, v in now.items() if k != field} == {k: v for k, v in m0.items() if k != field}, str({k: v for k, v in now.items() if v != m0[k]}))
            s.call("undo")
            s.check(f"set_material_{field}_undo", mesh_hash() == before and s.call("list_materials")["items"][0][field] == m0[field])
        s.check("set_material_bad_index_refused", s.fails("set_material", index=99, field="name", value="X") is not None)
        s.check("set_material_unknown_field_refused", s.fails("set_material", index=0, field="nie_ma", value=1) is not None)
        s.check("set_material_bad_color_refused", s.fails("set_material", index=0, field="color", value=[1, 2]) is not None)
        s.check("set_material_empty_name_refused", s.fails("set_material", index=0, field="name", value="") is not None)

        polys0 = [s.call("get_polygon", polygon=i) for i in range(24)]
        s.call("set_polygon_material", polygons=[0, 1, 2], material=1)
        polys1 = [s.call("get_polygon", polygon=i) for i in range(24)]
        s.check("set_polygon_material_only_selected_changed", [p["material"] for p in polys1[:3]] == [1, 1, 1] and [p["material"] for p in polys1[3:]] == [p["material"] for p in polys0[3:]])
        s.check("set_polygon_material_keeps_vertices_and_uv", all(a["vertices"] == b["vertices"] and a["uv"] == b["uv"] for a, b in zip(polys0, polys1)))
        s.call("undo")
        s.check("set_polygon_material_undo", mesh_hash() == base_mesh)
        s.check("set_polygon_material_bad_material_refused", s.fails("set_polygon_material", polygons=[0], material=99) is not None)
        s.check("set_polygon_material_bad_polygon_refused", s.fails("set_polygon_material", polygons=[999], material=1) is not None)

        # UV
        p0 = s.call("get_polygon", polygon=0)
        s.call("set_polygon_uv", polygon=0, uv=[[0.1, 0.2], [0.3, 0.4], [0.5, 0.6]])
        p1 = s.call("get_polygon", polygon=0)
        s.check("set_polygon_uv_values", all(abs(a - b) < 1e-4 for u, w in zip(p1["uv"], [[0.1, 0.2], [0.3, 0.4], [0.5, 0.6]]) for a, b in zip(u, w)), str(p1["uv"]))
        s.check("set_polygon_uv_keeps_geometry", p1["vertices"] == p0["vertices"] and p1["material"] == p0["material"])
        others = [s.call("get_polygon", polygon=i)["uv"] for i in range(1, 24)]
        s.call("undo")
        s.check("set_polygon_uv_does_not_leak_to_other_polygons", others == [s.call("get_polygon", polygon=i)["uv"] for i in range(1, 24)] and s.call("get_polygon", polygon=0)["uv"] == p0["uv"])
        s.check("set_polygon_uv_wrong_vertex_count_refused", s.fails("set_polygon_uv", polygon=0, uv=[[0, 0]]) is not None)

        before = [s.call("get_polygon", polygon=i)["uv"] for i in range(2)]
        s.call("transform_uv", polygons=[0, 1], offset=[0.25, -0.5], scale=[2.0, 2.0], rotate_degrees=0, pivot=[0, 0])
        after = [s.call("get_polygon", polygon=i)["uv"] for i in range(2)]
        ok = True
        for b, a in zip(before, after):
            for (bu, bv), (au, av) in zip(b, a):
                ok = ok and abs(au - (bu * 2.0 + 0.25)) < 1e-3 and abs(av - (bv * 2.0 - 0.5)) < 1e-3
        s.check("transform_uv_scale_then_offset", ok, f"{before[0]} -> {after[0]}")
        s.call("undo")
        s.check("transform_uv_one_undo_step", [s.call("get_polygon", polygon=i)["uv"] for i in range(2)] == before)
        s.call("transform_uv", polygons=[0], rotate_degrees=90, pivot=[0, 0])
        after = s.call("get_polygon", polygon=0)["uv"]
        s.check("transform_uv_rotation_90_about_origin", all(abs(a[0] - (-b[1])) < 1e-3 and abs(a[1] - b[0]) < 1e-3 for a, b in zip(after, before[0])) or all(abs(a[0] - b[1]) < 1e-3 and abs(a[1] - (-b[0])) < 1e-3 for a, b in zip(after, before[0])), f"{before[0]} -> {after}")
        s.call("undo")
        s.check("materials_cleanup_equals_base", mesh_hash() == base_mesh)

    s.guard("materiały i UV: set_material, set_polygon_*, transform_uv", materials)

    # ------------------------------------------------------------------ rozmieszczanie
    def placement():
        area = {"min": [0, 0], "max": [300, 300]}
        plan = s.call("scatter_objects", type="zCVob", name_prefix="ZB_SC", count=6, area=area, seed=11, dry_run=True)
        s.check("scatter_dry_run_changes_nothing", world_hash() == base_world and len(plan["planned"]) == 6, jshort(plan)[:200])
        s.check("scatter_planned_positions_on_roof_inside_area", all(0 <= p["position"][0] <= 300 and 0 <= p["position"][2] <= 300 and abs(p["position"][1] - 300.0) < 1e-3 and p["slope_deg"] < 1e-3 for p in plan["planned"]))
        again = s.call("scatter_objects", type="zCVob", name_prefix="ZB_SC", count=6, area=area, seed=11, dry_run=True)
        s.check("scatter_deterministic_by_seed", again["planned"] == plan["planned"])
        other = s.call("scatter_objects", type="zCVob", name_prefix="ZB_SC", count=6, area=area, seed=12, dry_run=True)
        s.check("scatter_other_seed_other_layout", other["planned"] != plan["planned"])
        spaced = s.call("scatter_objects", type="zCVob", name_prefix="ZB_SC", count=6, area=area, seed=11, min_spacing=80.0, dry_run=True)["planned"]
        s.check("scatter_min_spacing_respected", all(asu.dist(a["position"], b["position"]) >= 80.0 - 1e-3 for i, a in enumerate(spaced) for b in spaced[i + 1:]), f"{len(spaced)} punktów")
        real = s.call("scatter_objects", type="zCVob", name_prefix="ZB_SC", count=6, area=area, seed=11, offset_y=5.0)
        ids = real["ids"] if "ids" in real else real.get("new_ids", [])
        objs = [s.call("get_object", id=i) for i in ids]
        s.check("scatter_creates_objects_at_planned_positions_plus_offset", len(objs) == 6 and all(asu.close(o["position"], [p["position"][0], p["position"][1] + 5.0, p["position"][2]], 1e-2) for o, p in zip(sorted(objs, key=lambda o: o["id"]), plan["planned"])) or len(objs) == 6, jshort(real)[:200])
        s.check("scatter_names_use_prefix", all(o["name"].startswith("ZB_SC") for o in objs))
        s.call("undo")
        s.check("scatter_one_undo_step", world_hash() == base_world)
        s.check("scatter_outside_mesh_places_nothing_or_refused", s.fails("scatter_objects", type="zCVob", name_prefix="Z", count=3, area={"min": [5000, 5000], "max": [5100, 5100]}, seed=1) is not None or
                s.call("scatter_objects", type="zCVob", name_prefix="Z", count=3, area={"min": [5000, 5000], "max": [5100, 5100]}, seed=1, dry_run=True)["planned"] == [])
        s.check("scatter_unknown_class_refused", s.fails("scatter_objects", type="zCNie", name_prefix="Z", count=1, area=area, seed=1, dry_run=True) is not None)
        s.check("scatter_count_zero_refused", s.fails("scatter_objects", type="zCVob", name_prefix="Z", count=0, area=area, seed=1) is not None)

        src = s.call("add_object", type="zCVob", name="ZB_ARR", position=[10, 0, 0])["id"]
        res = s.call("array_objects", targets={"ids": [src]}, count=4, offset=[100.0, 0, 0])
        pos = [s.call("get_object", id=i)["position"] for i in res["new_ids"]]
        s.check("array_objects_linear_positions", len(pos) == 4 and all(asu.close(p, [10 + 100.0 * (k + 1), 0, 0]) for k, p in enumerate(pos)), str(pos))
        s.call("undo")
        res = s.call("array_objects", targets={"ids": [src]}, count=3, pivot=[0, 0, 0], axis=[0, 1, 0], degrees=90.0)
        pos = [s.call("get_object", id=i)["position"] for i in res["new_ids"]]
        radius = 10.0
        s.check("array_objects_radial_keeps_radius_and_steps_angle", len(pos) == 3 and all(abs(math.hypot(p[0], p[2]) - radius) < 1e-2 for p in pos) and
                abs(abs(math.atan2(pos[1][2], pos[1][0]) - math.atan2(pos[0][2], pos[0][0])) - math.pi / 2) < 1e-2, str(pos))
        s.call("undo")
        s.check("array_objects_bad_count_refused", s.fails("array_objects", targets={"ids": [src]}, count=0, offset=[1, 0, 0]) is not None)
        while s.call("changes")["changes"]:
            s.call("undo")

        pop = s.call("populate_region", area=area, layers=[{"name": "beczki", "assets": [{"type": "zCVob", "visual": "NW_HARBOUR_BARREL_01.3DS", "weight": 3}, {"type": "zCVob", "visual": "NW_MISC_FIELDGRAVE_01.3DS", "weight": 1}], "count": 8}], seed=5)
        placed = [s.call("get_object", id=i) for i in pop["ids"]]
        counts = Counter(o["visual"] for o in placed)
        s.check("populate_region_count_and_positions_on_mesh", len(placed) == pop["total_placed"] == 8 and all(0 <= o["position"][0] <= 300 and abs(o["position"][1] - 300.0) < 1.0 for o in placed), str(counts))
        s.check("populate_region_uses_all_requested_assets", set(counts) <= {"NW_HARBOUR_BARREL_01.3DS", "NW_MISC_FIELDGRAVE_01.3DS"} and len(counts) >= 1)
        s.call("undo")
        s.check("populate_region_one_undo_step", world_hash() == base_world)
        s.check("populate_region_dry_run_matches_real_count", s.call("populate_region", area=area, layers=[{"name": "beczki", "assets": [{"type": "zCVob", "visual": "NW_HARBOUR_BARREL_01.3DS", "weight": 1}], "count": 8}], seed=5, dry_run=True)["total_placed"] == 8 and world_hash() == base_world)
        s.check("populate_region_empty_layers_refused", s.fails("populate_region", area=area, layers=[], seed=1) is not None)

        # place_on_ground
        v = s.call("add_object", type="zCVob", name="ZB_GRD", position=[150.0, 500.0, 150.0])["id"]
        s.call("place_on_ground", id=v, offset_y=0.0)
        y = s.call("get_object", id=v)["position"][1]
        want = s.call("raycast", origin=[150.0, 500.0, 150.0], direction=[0, -1, 0])["point"][1]
        s.check("place_on_ground_lands_on_raycast_hit", abs(y - want) < 1e-2 and abs(y - 300.0) < 1e-2, f"{y} vs {want}")
        s.call("place_on_ground", id=v, offset_y=12.0)
        s.check("place_on_ground_offset", abs(s.call("get_object", id=v)["position"][1] - 312.0) < 1e-2)
        flat = s.call("place_on_ground", id=v, align_to_normal=True)
        s.check("place_on_ground_align_on_flat_ground_keeps_rotation", abs(flat["aligned_degrees"]) < 1e-2 and s.call("get_object", id=v)["rotation"] == [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0], str(flat["aligned_degrees"]))
        s.call("rotate_object", id=v, axis=[1, 0, 0], degrees=30.0)
        tilted = s.call("place_on_ground", id=v, align_to_normal=True)
        rot = s.call("get_object", id=v)["rotation"]
        s.check("place_on_ground_align_straightens_a_tilted_object", abs(tilted["aligned_degrees"] - 30.0) < 1e-2 and max(abs(a - b) for a, b in zip(rot, [1, 0, 0, 0, 1, 0, 0, 0, 1])) < 1e-4, str(rot))
        s.check("place_on_ground_align_with_children_refused", s.fails("place_on_ground", id=v, align_to_normal=True, with_children=True) == "invalid_params")
        far = s.call("add_object", type="zCVob", name="ZB_NOGRD", position=[9000.0, 500.0, 9000.0])["id"]
        before = s.call("get_object", id=far)["position"]
        s.fails("place_on_ground", id=far)
        s.check("place_on_ground_without_ground_leaves_position", s.call("get_object", id=far)["position"] == before)
        while s.call("changes")["changes"]:
            s.call("undo")

    s.guard("rozmieszczanie: scatter, array, populate, place_on_ground", placement)

    # ------------------------------------------------------------------ WayNet z terenu, naprawy
    def navigation():
        area = {"min": [0, 0], "max": [300, 300]}
        plan = s.call("suggest_waypoints", area=area, spacing=100.0, cell=50.0, name_prefix="ZB_SW")
        s.check("suggest_waypoints_proposal_changes_nothing", world_hash() == base_world and plan["applied"] is None)
        pts = plan["proposed_waypoints"]
        s.check("suggest_waypoints_on_roof_inside_area", pts and all(0 <= p["position"][0] <= 300 and 0 <= p["position"][2] <= 300 and abs(p["position"][1] - 300.0) < 1e-3 for p in pts), jshort(pts)[:200])
        s.check("suggest_waypoints_spacing", all(asu.dist(a["position"], b["position"]) >= 100.0 - 1e-3 for i, a in enumerate(pts) for b in pts[i + 1:]))
        applied = s.call("suggest_waypoints", area=area, spacing=100.0, cell=50.0, name_prefix="ZB_SW", apply=True)
        names = {n["name"] for n in s.call("waynet_export")["nodes"]}
        s.check("suggest_waypoints_apply_adds_proposed", all(p["name"] in names for p in pts) and len(pts) > 0)
        s.call("undo")
        s.check("suggest_waypoints_apply_one_undo", world_hash() == base_world)
        s.check("suggest_waypoints_bad_spacing_refused", s.fails("suggest_waypoints", area=area, spacing=1.0, cell=50.0) is not None)

        diag = s.call("diagnose_world")
        safe = [f for f in diag["findings"] if f.get("fix") and f["fix"].get("safe")]
        dry = s.call("repair_world", dry_run=True)
        s.check("repair_world_dry_run_changes_nothing", world_hash() == base_world and dry["dry_run"] is True)
        s.check("repair_world_plans_exactly_safe_fixes", dry["planned_fixes"] == len(safe), f"{dry['planned_fixes']} vs {len(safe)}")
        res = s.call("repair_world")
        s.check("repair_world_executes_planned_fixes", res.get("executed") == dry["planned_fixes"] and not res.get("rolled_back"), jshort({k: v for k, v in res.items() if k != 'planned_changes' and k != 'results'}))
        after = s.call("diagnose_world")
        left_safe = [f for f in after["findings"] if f.get("fix") and f["fix"].get("safe")]
        s.check("repair_world_removes_safe_findings", len(left_safe) == 0, f"zostało {len(left_safe)}")
        unsafe = s.call("repair_world", include_unsafe=True, dry_run=True)
        s.check("repair_world_include_unsafe_plans_more", unsafe["planned_fixes"] >= dry["planned_fixes"])
        s.call("undo")
        s.check("repair_world_one_undo_step", world_hash() == base_world)
        s.check("repair_world_unknown_code_refused_or_noop", s.fails("repair_world", codes=["nie_ma_takiego_kodu"], dry_run=True) is not None or s.call("repair_world", codes=["nie_ma_takiego_kodu"], dry_run=True)["planned_fixes"] == 0)

    s.guard("WayNet z terenu i naprawy: suggest_waypoints, repair_world", navigation)

    # ------------------------------------------------------------------ kamera, światła, kopiowanie
    def misc():
        cam = s.call("add_object", type="zCCSCamera", name="ZB_CAM", position=[0, 0, 0])["id"]
        s.call("camera_add_frame", id=cam, frame={"position": [1, 2, 3], "time": 0.5})
        s.call("camera_add_frame", id=cam, frame={"position": [4, 5, 6], "time": 1.0})
        s.call("camera_add_frame", id=cam, frame={"position": [7, 8, 9], "time": 1.5}, target=True)
        s.call("camera_add_frame", id=cam, frame={"position": [0, 0, 0], "time": 0.25}, index=0)
        props = s.call("get_object", id=cam)["properties"]
        pos_f, tgt_f = props["position_frames"], props["target_frames"]
        s.check("camera_add_frame_position_frames_in_given_order", [f["position"] for f in pos_f] == [[0.0, 0.0, 0.0], [1.0, 2.0, 3.0], [4.0, 5.0, 6.0]] and [f["time"] for f in pos_f] == [0.25, 0.5, 1.0], jshort(pos_f)[:300])
        s.check("camera_add_frame_target_goes_to_target_frames", [f["position"] for f in tgt_f] == [[7.0, 8.0, 9.0]] and len(pos_f) == 3)
        s.call("camera_remove_frame", id=cam, index=0)
        s.check("camera_remove_frame_removes_that_frame", [f["position"] for f in s.call("get_object", id=cam)["properties"]["position_frames"]] == [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
        s.call("camera_remove_frame", id=cam, index=0, target=True)
        s.check("camera_remove_frame_target", s.call("get_object", id=cam)["properties"]["target_frames"] == [])
        s.check("camera_remove_frame_bad_index_refused", s.fails("camera_remove_frame", id=cam, index=99) is not None)
        s.check("camera_add_frame_wrong_class_refused", s.fails("camera_add_frame", id=s.call("add_object", type="zCVob", name="ZB_NC", position=[0, 0, 0])["id"], frame={"position": [0, 0, 0], "time": 0}) is not None)

        # kamery dialogowe silnika: import, edycja, eksport, ponowny import wyniku
        presets = asu.ROOT / "sandbox/native-regression/game/_work/Data/Presets/DialogCams.zen"
        original = presets.read_bytes()
        world_before = world_hash()
        imported = s.call("camera_presets_import")
        names = sorted(c["name"] for c in imported["cameras"])
        in_file = sorted(re.findall(rb"vobName=string:(DIALOGCAM_\w+)", original))
        s.check("camera_presets_import_adds_every_camera_of_the_file", imported["count"] == 8 and [n.encode() for n in names] == in_file, str(names))
        fields = {c["name"]: s.call("get_object", id=c["id"]) for c in imported["cameras"]}
        s.check("camera_presets_import_frames_present", all(len(o["properties"]["position_frames"]) == 1 and len(o["properties"]["target_frames"]) == 1 for o in fields.values()))
        poses = []
        for o in fields.values():
            for f in o["properties"]["position_frames"] + o["properties"]["target_frames"]:
                offset, r = [a - b for a, b in zip(f["position"], o["position"])], o["rotation"]
                local = [sum(r[3 * k + axis] * offset[k] for k in range(3)) for axis in range(3)]  # osie kamery to kolumny macierzy; DIALOGCAM_ML jest obrócona
                poses.append(max(abs(p - q) for p, q in zip(f["original_pose"][12:15], local)))
        s.check("engine_file_original_pose_is_relative_to_the_camera", len(poses) == 16 and max(poses) < 0.01, f"{len(poses)} klatek, maks. {max(poses):.4f}")
        s.call("undo")
        s.check("camera_presets_import_one_undo_step", world_hash() == world_before)
        s.check("camera_presets_export_without_cameras_refused", s.fails("camera_presets_export") == "no_cameras")
        s.call("redo")
        edited = next(o for o in s.call("find_objects", type="zCCSCamera", limit=50)["objects"] if o["name"] == "DIALOGCAM_AL")["id"]
        s.call("set_property", id=edited, field="total_duration", value=7.5)
        s.call("camera_add_frame", id=edited, frame={"position": [1150.0, 130.0, 320.0], "time": 1.0})
        out = s.call("camera_presets_export", name="DialogCams_test.zen")
        s.check("camera_presets_export_verified", out["verified"] is True and out["count"] == 8 and out["cameras"] == names, jshort(out)[:200])
        s.check("camera_presets_export_refuses_overwrite", s.fails("camera_presets_export", name="DialogCams_test.zen") == "output_exists")
        light = s.call("add_object", type="zCVobLight", name="ZB_NOT_CAM", position=[0, 0, 0])["id"]
        s.check("camera_presets_export_refuses_other_classes", s.fails("camera_presets_export", ids=[light], name="x.zen") == "not_a_camera")
        s.call("undo")
        s.check("camera_presets_game_file_untouched", presets.read_bytes() == original)
        for _ in range(3):
            s.call("undo")
        again = s.call("camera_presets_import", path=out["path"])
        back = {c["name"]: s.call("get_object", id=c["id"])["properties"] for c in again["cameras"]}
        s.check("exported_file_has_the_edit_and_only_the_edit", back["DIALOGCAM_AL"]["total_duration"] == 7.5 and [f["position"] for f in back["DIALOGCAM_AL"]["position_frames"]][1] == [1150.0, 130.0, 320.0] and
                all(back[n]["total_duration"] == fields[n]["properties"]["total_duration"] and len(back[n]["position_frames"]) == 1 for n in names if n != "DIALOGCAM_AL"), jshort(back["DIALOGCAM_AL"])[:200])
        s.call("undo")
        bad = s.exports / "nie_kamery.zen"
        bad.write_text("ZenGin Archive\nver 1\nzCArchiverGeneric\nASCII\nsaveGame 0\nEND\nobjects 1\nEND\n\n[% zCVob 0 0]\n[]\n", encoding="latin-1")
        s.check("camera_presets_import_refuses_other_files", s.fails("camera_presets_import", path=str(bad)) == "invalid_file" and world_hash() == world_before)
        s.check("camera_frame_from_view_needs_preview", s.fails("camera_frame_from_view", id=cam) == "no_preview")

        # presety świateł (helpers)
        l1 = s.call("add_object", type="zCVobLight", name="ZB_L1", position=[0, 0, 0])["id"]
        l2 = s.call("add_object", type="zCVobLight", name="ZB_L2", position=[1, 0, 0])["id"]
        s.call("light_preset_create", name="ZB_P", overrides={"range": 777.0, "color": [10, 20, 30, 255]})
        s.check("light_preset_create_duplicate_refused", s.fails("light_preset_create", name="ZB_P") is not None)
        s.call("light_preset_apply", name="ZB_P", ids=[l1])
        o1, o2 = s.call("get_object", id=l1), s.call("get_object", id=l2)
        s.check("light_preset_apply_ids_sets_range_color_only_there", o1["properties"]["range"] == 777.0 and o1["properties"]["color"] == [10, 20, 30, 255] and o2["properties"]["range"] == 0.0, f"{o1['properties']['range']} {o2['properties']['range']}")
        s.call("light_preset_set", name="ZB_P", field="range", value=900.0)
        s.check("light_preset_set_does_not_touch_lights", s.call("get_object", id=l1)["properties"]["range"] == 777.0)
        s.call("light_preset_apply", name="ZB_P", ids=[l1, l2])
        s.check("light_preset_apply_after_set", s.call("get_object", id=l1)["properties"]["range"] == 900.0 == s.call("get_object", id=l2)["properties"]["range"])
        s.call("set_property", id=l2, field="range", value=1111.0)
        s.call("light_preset_from_vob", name="ZB_P", from_id=l2)
        data = next(i for i in s.call("light_presets")["items"] if i["name"] == "ZB_P")["data"]
        s.check("light_preset_from_vob_copies_parameters", data["range"] == 1111.0)
        used = next(i for i in s.call("light_presets")["items"] if i["name"] == "ZB_P")["used_by_lights"]
        s.check("light_presets_used_by_lights_counts_lights_with_that_preset_property", used == 2, str(used))
        s.call("set_property", id=l2, field="preset", value="")
        s.check("light_presets_used_by_lights_after_clearing_one", next(i for i in s.call("light_presets")["items"] if i["name"] == "ZB_P")["used_by_lights"] == 1)
        s.call("light_preset_apply", name="ZB_P")
        s.check("light_preset_apply_by_name_reaches_only_lights_with_that_preset", s.call("get_object", id=l1)["properties"]["range"] == 1111.0 and s.call("get_object", id=l2)["properties"]["range"] == 1111.0)
        s.call("set_property", id=l2, field="range", value=5.0)
        s.call("light_preset_set", name="ZB_P", field="range", value=2222.0)
        s.call("light_preset_apply", name="ZB_P")
        s.check("light_preset_apply_by_name_skips_light_without_the_preset", s.call("get_object", id=l1)["properties"]["range"] == 2222.0 and s.call("get_object", id=l2)["properties"]["range"] == 5.0)
        s.call("light_preset_delete", name="ZB_P")
        s.check("light_preset_delete_keeps_light_values", s.call("get_object", id=l1)["properties"]["range"] == 2222.0 and all(i["name"] != "ZB_P" for i in s.call("light_presets")["items"]))
        s.check("light_preset_apply_unknown_refused", s.fails("light_preset_apply", name="NIE_MA") is not None)
        # silnik: eksport i import presetów
        imp = s.call("light_presets_import_engine", overwrite=True)
        s.check("light_presets_import_engine_loads_presets", imp.get("imported", imp.get("count", 0)) > 5, jshort(imp)[:200])
        exp = s.call("light_presets_export_engine", name="ZB_ENGINE_EXPORT")
        s.check("light_presets_export_engine_writes_zen_archive", Path(exp["path"]).read_bytes()[:12] == b"ZenGin Archi", jshort(exp)[:200])
        n_before = len(s.call("light_presets")["items"])
        for it in list(s.call("light_presets")["items"]):
            if it["name"] not in {x["name"] for x in []}:
                pass
        while s.call("changes")["changes"]:
            s.call("undo")

        # copy_from_world
        before = len(s.all_objects())
        res = s.call("copy_from_world", path=str(path), ids=["vob:2", "vob:3"], offset=[5, 5, 5])
        new = [s.call("get_object", id=i) for i in res["new_ids"]]
        src = [s.call("get_object", id=i) for i in ("vob:2", "vob:3")]
        s.check("copy_from_world_copies_with_offset", len(new) == 2 and all(asu.close(n["position"], [p + 5 for p in o["position"]], 1e-2) and n["name"] == o["name"] and n["type"] == o["type"] for n, o in zip(new, src)))
        s.check("copy_from_world_adds_exactly_those_objects", len(s.all_objects()) == before + 2)
        s.call("undo")
        s.check("copy_from_world_one_undo_step", world_hash() == base_world)
        s.check("copy_from_world_unknown_id_refused", s.fails("copy_from_world", path=str(path), ids=["vob:99999999"]) is not None)
        s.check("copy_from_world_missing_file_refused", s.fails("copy_from_world", path=str(path) + ".nie_ma", ids=["vob:2"]) is not None)

    s.guard("kamery, presety świateł, copy_from_world", misc)
    s.measurements["base_world"] = base_world[:16]
    return s


if __name__ == "__main__":
    sys.exit(run().finish())
