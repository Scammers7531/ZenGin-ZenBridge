#!/usr/bin/env python3
"""Pakiet testów: opcjonalne parametry poleceń, których nie używa żaden inny pakiet ani scenariusz (bez gry).

command_coverage.py liczy pokrycie po nazwie polecenia, więc nie widzi parametru, którego nikt nie podał. Ten pakiet dotyczy właśnie
takich parametrów. Wyrocznie: ręczny filtr surowych danych, wartości znane z konstrukcji oraz porównanie z wywołaniem bez parametru
(parametr musi coś zmienić, inaczej sprawdzenie jest puste). Teren pochyły: oryginalny OLDWORLD z sandbox/worlds (tylko odczyt).
Parametry wymagające podglądu (add_object at, camera_frame_from_view time/index) sprawdzają tests/app i scenario_cameras.py.

  python scripts/app/suite_params.py
"""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apisuite as asu  # noqa: E402
import suite_geometry as sg  # noqa: E402  (niezależny zapis 3DS)

GAME = asu.ROOT / "sandbox/native-regression/game"
DATS = GAME / "_work/Data/Scripts/_compiled"
TERRAIN = asu.ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN"
IDENTITY = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
ALL = 1000000


def short(x):
    return json.dumps(x, ensure_ascii=False)[:300]


def intersects(a, b):
    return all(a["min"][i] <= b["max"][i] and a["max"][i] >= b["min"][i] for i in range(3))


def extent(box, axis):
    return box["max"][axis] - box["min"][axis]


def up_axis(obj):
    return [obj["rotation"][k] for k in (1, 4, 7)]


def run():
    s = asu.Suite("params")
    path = s.open_fixture()
    ex = s.exports
    ex.mkdir(parents=True, exist_ok=True)

    def undo_all():
        while s.call("changes")["changes"]:
            s.call("undo")

    def get(i):
        return s.call("get_object", id=i)

    # ------------------------------------------------------------------ zapytania
    def queries():
        everything = s.all_objects()
        two = {o["id"] for o in s.all_objects(types=["zCVobLight", "oCItem"])}
        by_type = {t: {o["id"] for o in everything if o["type"] == t} for t in ("zCVobLight", "oCItem")}
        s.check("find_objects_types_is_union_of_both_classes", two == by_type["zCVobLight"] | by_type["oCItem"] and all(by_type.values()), len(two))
        mobs = {o["id"] for o in s.all_objects(category="mobs")}
        s.check("find_objects_category_mobs_equals_manual_filter", mobs and mobs == {o["id"] for o in everything if o["type"].lower().startswith("ocmob")}, len(mobs))
        s.check("find_objects_unknown_category_refused", s.fails("find_objects", category="nie_ma") == "invalid_params")
        ranges = {i: get(i)["properties"]["range"] for i in by_type["zCVobLight"]}
        for label, op, test in (("gt", ">", lambda v: v > 1000), ("le", "<=", lambda v: v <= 1000)):
            hit = {o["id"] for o in s.all_objects(category="lights", where=[{"field": "range", "op": op, "value": 1000}])}
            want = {i for i, v in ranges.items() if test(v)}
            s.check(f"find_objects_where_range_{label}_equals_manual_filter", hit == want and 0 < len(want) < len(ranges), f"{len(hit)} z {len(ranges)}")
        named = {o["id"] for o in s.all_objects(category="lights", where=[{"field": "name", "op": "regex", "value": "^FIRE"}])}
        want = {o["id"] for o in everything if o["type"] == "zCVobLight" and re.search("^FIRE", o["name"])}
        s.check("find_objects_where_regex_equals_manual_filter", named == want and 0 < len(want) < len(ranges), len(named))
        s.check("find_objects_where_bad_operator_refused", s.fails("find_objects", category="lights", where=[{"field": "range", "op": "~~", "value": 1}]) is not None)

        boxes = {o["id"]: get(o["id"])["bbox"] for o in everything}
        area = {"min": [-8000.0, -8000.0, -8000.0], "max": [0.0, 8000.0, 8000.0]}

        def pairs(result):
            return {tuple(sorted((p["a"], p["b"]))) for p in result["pairs"]}
        full = s.call("find_overlaps", type="oCItem", limit=ALL)  # jedna klasa, bo lista par jest ograniczona do 5000
        part = s.call("find_overlaps", type="oCItem", area_min=area["min"], area_max=area["max"], limit=ALL)
        want = {p for p in pairs(full) if any(intersects(boxes[i], area) for i in p)}
        s.check("find_overlaps_area_equals_manual_filter", full["returned"] == full["total_pairs"] and pairs(part) == want and 0 < len(want) < len(pairs(full)),
                f"{len(pairs(part))} vs {len(want)} z {len(pairs(full))}")
        s.check("find_overlaps_area_min_without_max_refused", s.fails("find_overlaps", area_min=[0, 0, 0]) is not None)

        polys = [s.call("get_polygon", polygon=i) for i in range(s.call("geometry_summary")["polygons"])]
        for limit in (0.5, 1.0):
            count = sum(any(abs(c) > limit for uv in p["uv"] for c in uv) for p in polys)
            got = s.call("uv_analysis", extreme_limit=limit, limit=1)
            s.check(f"uv_analysis_extreme_limit_{limit}_equals_manual_count", got["extreme_uv"] == count and len(got["samples"]) == min(1, count), f"{got['extreme_uv']} vs {count}")

        whole, one = s.call("dependency_graph", limit=100000), s.call("dependency_graph", limit=1)
        s.check("dependency_graph_limit_cuts_edges", whole["edge_count"] > 1 and len(one["edges"]) == 1 and one["edges"][0] in whole["edges"], whole["edge_count"])

        def codes(**p):
            return Counter(f["code"] for f in s.call("diagnose_world", limit=100000, **p)["findings"])
        close = s.call("find_close_waypoints", tolerance=150.0, limit=1)["total"]
        s.check("diagnose_world_waypoint_tolerance_equals_close_pairs", codes(waypoint_tolerance=150.0)["close_waypoints"] == close > codes()["close_waypoints"], close)
        cut = s.call("diagnose_world", limit=2)
        s.check("diagnose_world_limit_truncates", len(cut["findings"]) == 2 and cut["truncated"] and cut["total"] > 2)
        outside = s.call("add_object", type="zCVob", name="ZB_OUT", position=[9000, 500, -9000])["id"]
        inside = s.call("add_object", type="zCVob", name="ZB_IN", position=[150, 350, 150])["id"]
        flagged = {f["id"] for f in s.call("diagnose_world", check_ground=True, limit=100000)["findings"] if f["code"] == "no_ground"}
        s.check("diagnose_world_check_ground_flags_only_object_without_ground", outside in flagged and inside not in flagged and codes()["no_ground"] == 0)
        undo_all()

        def planned(**p):
            return s.call("repair_world", codes=["close_waypoints"], include_unsafe=True, dry_run=True, **p)["planned_fixes"]
        s.check("repair_world_waypoint_tolerance_plans_more_merges", planned(waypoint_tolerance=150.0) > planned(), f"{planned(waypoint_tolerance=150.0)} vs {planned()}")

        s.call("add_object", type="zCVob", name="ZB_CMP", position=[0, 0, 0])
        s.call("add_waypoint", name="ZB_CMP_WP", position=[0, 0, 0])
        both = Counter(o["op"] for o in s.call("compare_with", path=str(path))["ops"])
        vobs = Counter(o["op"] for o in s.call("compare_with", path=str(path), include_waynet=False)["ops"])
        s.check("compare_with_include_waynet_false_drops_only_waynet", vobs == Counter({"add": 1}) and both["add"] == 1 and sum(both.values()) == 2, f"{dict(both)} vs {dict(vobs)}")
        undo_all()

    s.guard("zapytania: types, category, where, area, limity, tolerancje", queries)

    # ------------------------------------------------------------------ obiekty, prefaby, presety, WayNet
    def objects():
        lit = s.call("add_object", type="zCVobLight", name="ZB_D1", position=[0, 0, 0])
        raw = s.call("add_object", type="zCVobLight", name="ZB_D0", position=[0, 0, 0], defaults=False)
        colours = [get(o["id"])["properties"]["color"] for o in (lit, raw)]
        s.check("add_object_defaults_false_leaves_zero_values", colours[0][:3] == [255, 255, 255] and colours[1] == [0, 0, 0, 0] and raw["defaults_applied"] == [], colours)
        mover = s.call("add_object", type="zCMover", name="ZB_MV", position=[0, 0, 0])["id"]
        half = math.sqrt(0.5)
        s.call("mover_key", id=mover, op="add", position=[1, 1, 1], rotation=[0, half, 0, half])
        s.call("mover_key", id=mover, op="add", position=[2, 2, 2])
        keys = [k["rotation"] for k in get(mover)["properties"]["keyframes"]]
        s.check("mover_key_rotation_stored_only_in_that_key", asu.close(keys[0], [0, half, 0, half]) and asu.close(keys[1], [0, 0, 0, 1]), short(keys))
        s.call("add_waypoint", name="ZB_DIR", position=[1, 2, 3], direction=[1, 0, 0])
        s.check("add_waypoint_direction_stored", asu.close(s.call("get_waypoint", name="ZB_DIR")["direction"], [1, 0, 0]))

        parent = s.call("add_object", type="zCVob", name="ZB_PARENT", position=[500, 0, 0])["id"]
        copy = get(s.call("copy_from_world", path=str(path), ids=["vob:2"], parent_id=parent)["new_ids"][0])
        s.check("copy_from_world_parent_id_sets_parent_and_keeps_position", copy["parent_id"] == parent and asu.close(copy["position"], get("vob:2")["position"], 1e-2), short(copy["position"]))
        s.check("copy_from_world_unknown_parent_refused", s.fails("copy_from_world", path=str(path), ids=["vob:2"], parent_id="vob:99999999") is not None)

        src = s.call("add_object", type="zCVob", name="ZB_PREF", position=[100, 50, 200])["id"]
        s.call("export_region_prefab", targets={"ids": [src]}, output="centered.zen", enabled=True)
        s.call("export_region_prefab", targets={"ids": [src]}, output="absolute.zen", enabled=True, recenter=False)
        centered, absolute = str(ex / "centered.zen"), str(ex / "absolute.zen")

        def imported(file, **p):
            return get(s.call("import_prefab", path=file, **p)["root_ids"][0])
        s.check("export_region_prefab_recenter_moves_to_origin", asu.close(imported(centered)["position"], [0, 0, 0]))
        kept = imported(absolute)
        s.check("export_region_prefab_recenter_false_keeps_position", asu.close(kept["position"], [100, 50, 200]), kept["position"])
        s.check("import_prefab_name_conflict_keep_is_default", kept["name"] == "ZB_PREF")
        renamed = imported(absolute, name_conflict="rename")["name"]
        s.check("import_prefab_name_conflict_rename_gives_unique_name", renamed != "ZB_PREF" and sum(o["name"] == renamed for o in s.all_objects()) == 1, renamed)
        before = len(s.all_objects())
        s.check("import_prefab_name_conflict_error_refuses_and_adds_nothing", s.fails("import_prefab", path=absolute, name_conflict="error") == "name_conflict" and len(s.all_objects()) == before)
        s.check("import_prefab_parent_id_sets_parent", imported(absolute, parent_id=parent)["parent_id"] == parent and kept["parent_id"] != parent)

        light = s.call("add_object", type="zCVobLight", name="ZB_SRC", position=[0, 0, 0], properties={"range": 1234.0, "color": [9, 8, 7, 255]})["id"]
        preset = s.call("light_preset_create", name="ZB_FROM", from_id=light)["data"]
        s.check("light_preset_create_from_id_copies_light", preset["range"] == 1234.0 and preset["color"] == [9, 8, 7, 255], short(preset))
        data = json.loads(Path(s.call("light_presets_export", path="zb_presets.json")["path"]).read_text(encoding="utf-8"))
        data["presets"]["ZB_FROM"]["range"] = 4321.0

        def stored():
            return next((i["data"]["range"] for i in s.call("light_presets")["items"] if i["name"] == "ZB_FROM"), None)
        s.check("light_presets_import_data_without_overwrite_keeps_existing", s.fails("light_presets_import", data=data) is not None and stored() == 1234.0, stored())
        s.call("light_presets_import", data=data, overwrite=True)
        s.check("light_presets_import_data_with_overwrite_replaces", stored() == 4321.0, stored())
        engine_file = s.call("light_presets_export_engine", name="ZB_ENGINE")["path"]
        s.call("light_preset_delete", name="ZB_FROM")
        gone = stored()
        s.call("light_presets_import_engine", path=engine_file)
        s.check("light_presets_import_engine_path_reads_that_file", gone is None and stored() == 4321.0, stored())
        s.call("light_preset_delete", name="ZB_FROM")

        nodes = [{"name": n, "position": [x, 0, 0], "direction": [0, 0, 1], "water_depth": 0, "under_water": False, "in_main_list": True} for n, x in (("ZB_F1", 0), ("ZB_F2", 100))]
        (ex / "net.json").write_text(json.dumps({"format": "zenbridge-waynet-1", "nodes": nodes, "edges": [{"a": "ZB_F1", "b": "ZB_F2"}]}), encoding="utf-8")
        s.call("waynet_import", path=str(ex / "net.json"))
        s.check("waynet_import_path_adds_nodes_and_edge", s.call("get_waypoint", name="ZB_F1")["neighbours"] == ["ZB_F2"] and s.call("get_waypoint", name="ZB_F2")["position"][0] == 100.0)
        undo_all()

    s.guard("obiekty: defaults, rotation, parent_id, recenter, name_conflict, presety, pliki", objects)

    # ------------------------------------------------------------------ rozmieszczanie i nawigacja na płaskich dachach
    def flat():
        base = {"type": "zCVob", "name_prefix": "ZB_S", "count": 6, "area": {"min": [0, 0], "max": [300, 300]}, "seed": 11}
        plan = [p["position"] for p in s.call("scatter_objects", **base, dry_run=True)["planned"]]
        plan = [[x, y + 5.0, z] for x, y, z in plan] if all(abs(p[1] - 300.0) < 0.01 for p in plan) else []
        parent = s.call("add_object", type="zCVob", name="ZB_SP", position=[0, 0, 0])["id"]
        made = [get(i) for i in s.call("scatter_objects", **base, offset_y=5.0, visual="NW_HARBOUR_BARREL_01.3DS", parent_id=parent, properties={"far_clip_scale": 0.5})["ids"]]
        s.check("scatter_real_positions_equal_plan_plus_offset", len(made) == len(plan) == 6 and all(min(asu.dist(o["position"], p) for o in made) < 0.01 for p in plan), short([o["position"] for o in made]))
        s.check("scatter_visual_parent_and_properties_applied", made and all(o["visual"] == "NW_HARBOUR_BARREL_01.3DS" and o["parent_id"] == parent and abs(o["properties"]["far_clip_scale"] - 0.5) < 1e-6 for o in made))
        s.check("scatter_random_yaw_default_rotates_about_vertical", any(not asu.close(o["rotation"], IDENTITY) for o in made) and all(asu.close(up_axis(o), [0, 1, 0]) for o in made))
        still = [get(i) for i in s.call("scatter_objects", **base, random_yaw=False)["ids"]]
        s.check("scatter_random_yaw_false_keeps_identity", len(still) == 6 and all(asu.close(o["rotation"], IDENTITY) for o in still))
        undo_all()

        roofs = {"min": [0, 0], "max": [700, 300]}

        def nav(**p):
            return s.call("navigation_analysis", area=roofs, cell=50, **p)
        one, two = nav(), nav(levels=2)
        s.check("navigation_levels_2_adds_floors_under_roofs", two["surfaces"] == 2 * one["surfaces"] and (one["component_count"], two["component_count"]) == (2, 4), f"{one['surfaces']} -> {two['surfaces']}")
        low = nav(levels=2, clearance=350.0)
        s.check("navigation_clearance_above_room_height_drops_floors_only", low["low_clearance"] == one["surfaces"] and low["walkable_cells"] == one["walkable_cells"], f"{low['low_clearance']} {low['walkable_cells']}")
        s.check("navigation_max_step_above_wall_height_joins_floor_and_roof", nav(levels=2, max_step=400.0)["component_count"] == 2)
        cut = nav(limit=1)
        s.check("navigation_limit_cuts_component_list_not_count", len(cut["components"]) == 1 and cut["component_count"] == 2)

        def suggest(**p):
            return s.call("suggest_waypoints", area=roofs, spacing=100.0, cell=50.0, name_prefix="ZB_Q", **p)

        def on_floor(result):
            return [p for p in result["proposed_waypoints"] if abs(p["position"][1] - 50.0) < 1.0]  # podłoga y=0, punkt jak w grze: podłoże + 50
        plain, near = suggest(), suggest(link_distance=120.0)
        s.check("suggest_link_distance_limits_edge_length", max(e["length"] for e in plain["proposed_edges"]) > 120.0 >= max(e["length"] for e in near["proposed_edges"]))
        single = suggest(max_links=1)["proposed_edges"]
        s.check("suggest_max_links_limits_edges_of_new_point", 0 < len(single) < len(plain["proposed_edges"]) and max(Counter(e["a"] for e in single).values()) == 1, f"{len(single)} z {len(plain['proposed_edges'])}")
        capped = suggest(max_points=3)
        s.check("suggest_max_points_caps", len(capped["proposed_waypoints"]) == 3 and capped["capped"] is True and plain["capped"] is False)
        s.check("suggest_min_component_cells_skips_small_areas", suggest(min_component_cells=50)["proposed_waypoints"] == [] and
                len(suggest(min_component_cells=49)["proposed_waypoints"]) == len(plain["proposed_waypoints"]) > 0)
        s.check("suggest_levels_2_adds_points_on_floors", on_floor(suggest(levels=2)) and not on_floor(plain), len(on_floor(suggest(levels=2))))
        s.check("suggest_clearance_above_room_height_drops_floors", not on_floor(suggest(levels=2, clearance=350.0)))

    s.guard("rozmieszczanie i nawigacja na dachach", flat)

    # ------------------------------------------------------------------ warsztat geometrii
    def geometry():
        s.call("new_world", name="ZB_PARAMS_GEO", discard=True)
        s.call("geometry_open", empty=True)

        def faces():
            return s.call("geometry_faces", limit=500)["faces"]

        def repeats(face):
            return max(u[0] for u in face["uv"]) - min(u[0] for u in face["uv"])
        s.call("geometry_add_box", min=[0, 0, 0], max=[256, 256, 256], material="MA")
        s.call("geometry_add_box", min=[1000, 0, 0], max=[1256, 256, 256], material="MB", uv_scale=128)
        first = {f["id"] for f in faces() if f["material"] == "MA"}
        inside = {"box_min": [-1, -1, -1], "box_max": [257, 257, 257]}

        def all_repeats(first_value, second_value):
            return all(abs(repeats(f) - (first_value if f["id"] in first else second_value)) < 1e-3 for f in faces())

        def low(selected):
            return min(v[1] for f in faces() if (f["id"] in first) == selected for v in f["vertices"])
        s.check("geometry_add_box_uv_scale_sets_repeats", len(first) * 2 == len(faces()) > 0 and all_repeats(1.0, 2.0))
        s.call("geometry_set_material", material="MC", **inside)
        s.check("geometry_set_material_box_changes_only_faces_inside", {f["id"] for f in faces() if f["material"] == "MC"} == first)
        s.call("geometry_set_uv", material="MC", scale=64)
        s.check("geometry_set_uv_material_changes_only_that_material", all_repeats(4.0, 2.0))
        s.call("geometry_set_uv", scale=256, **inside)
        s.check("geometry_set_uv_box_changes_only_faces_inside", all_repeats(1.0, 2.0))
        s.call("geometry_transform", material="MC", translate=[0, 10, 0])
        s.check("geometry_transform_material_moves_only_that_material", (low(True), low(False)) == (10.0, 0.0))
        s.call("geometry_transform", box_min=[-1, 0, -1], box_max=[257, 300, 257], translate=[0, -30, 0])
        s.check("geometry_transform_box_moves_only_faces_inside", (low(True), low(False)) == (-20.0, 0.0))

        (ex / "bare.obj").write_text("v 0 0 0\nv 10 0 0\nv 10 0 10\nvt 0 0\nvt 1 0\nvt 1 1\nf 1/1 2/2 3/3\n", encoding="utf-8")
        s.check("geometry_import_obj_without_material_refused", s.fails("geometry_import_obj", path=str(ex / "bare.obj")) is not None)
        s.call("geometry_import_obj", path=str(ex / "bare.obj"), default_material="MDEF")
        s.check("geometry_import_obj_default_material_used", sum(f["material"] == "MDEF" for f in faces()) == 1)

        def bare():  # trójkąt: przesunięcie wierzchołka nie psuje płaskości ściany
            return next(f for f in faces() if f["material"] == "MDEF")["vertices"]
        move = [{"from": [2, 0, 0], "to": [-50, 0, 0]}]
        refused = s.fails("geometry_move_vertices", moves=move)
        s.check("geometry_move_vertices_default_tolerance_does_not_reach_2_units", refused is not None and any(asu.close(v, [0, 0, 0]) for v in bare()), refused)
        s.call("geometry_move_vertices", moves=move, tolerance=3.0)
        s.check("geometry_move_vertices_tolerance_reaches_vertex", not any(asu.close(v, [0, 0, 0]) for v in bare()) and min(v[0] for v in bare()) < -47.0, short(bare()))
        triangle = ("O", [(0, 0, 0), (10, 0, 0), (10, 0, 10)], [(0, 0), (1, 0), (1, 1)], [(0, 1, 2)], {"M3": [0]})
        (ex / "tri.3ds").write_bytes(sg.build_3ds([triangle], {"M3": ""}))
        s.call("geometry_import_3ds", path=str(ex / "tri.3ds"), material_map={"M3": "M3_A"})
        s.call("geometry_import_3ds", path=str(ex / "tri.3ds"), material_map={"M3": "M3_B"}, flip=True)

        def normal(material):
            p, q, r = next(f for f in faces() if f["material"] == material)["vertices"]
            u, w = [q[i] - p[i] for i in range(3)], [r[i] - p[i] for i in range(3)]
            return [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
        one, two = normal("M3_A"), normal("M3_B")
        s.check("geometry_import_3ds_flip_reverses_facing", math.hypot(*one) > 1.0 and asu.close(one, [-c for c in two]), f"{one} {two}")

    s.guard("geometria: uv_scale, wybór po materiale i bryle, tolerance, default_material, flip", geometry)

    # ------------------------------------------------------------------ zasoby
    def assets():
        def loose(result):
            return [m for m in result["mounted"] if not m["path"].lower().endswith((".vdf", ".mod"))]
        every = s.call("asset_mount_game", game_dir=str(GAME))
        archives = s.call("asset_mount_game", game_dir=str(GAME), include_loose=False)
        s.check("asset_mount_game_include_loose_false_mounts_only_archives", loose(every) and not loose(archives) and len(archives["mounted"]) == len(every["mounted"]) - len(loose(every)), len(loose(every)))
        folder = ex / "arc"
        folder.mkdir()
        (folder / "A.TXT").write_bytes(b"abc")
        s.call("asset_create_archive", source_dir=str(folder), output="g2.vdf")
        s.call("asset_create_archive", source_dir=str(folder), output="g1.vdf", gothic1=True)
        head = {n: (ex / f"{n}.vdf").read_bytes()[256:272] for n in ("g1", "g2")}
        s.check("asset_create_archive_gothic1_signature", head == {"g2": b"PSVDSC_V2.00\n\r\n\r", "g1": b"PSVDSC_V2.00\r\n\r\n"}, head)

        table = {"visual": "NW_CITY_TABLE_PEASANT_01.3DS", "position": [0, 0, 0]}
        straight = s.call("model_preview", **table)["world_bbox"]
        turned = s.call("model_preview", **table, rotation=[0, 0, 1, 0, 1, 0, -1, 0, 0])["world_bbox"]
        s.check("model_preview_rotation_90_swaps_x_and_z_extent", abs(extent(straight, 0) - extent(turned, 2)) < 0.01 and abs(extent(straight, 2) - extent(turned, 0)) < 0.01 and
                extent(straight, 0) - extent(straight, 2) > 50, f"{extent(straight, 0)} x {extent(straight, 2)}")

        (ex / "m.obj").write_text("o A\nv 0 0 0\nv 10 0 0\nv 10 0 20\nv 0 5 20\nvt 0 0\nvt 1 0\nvt 1 0.25\nusemtl MM\nf 1/1 2/2 3/3\nf 1/1 3/3 4/2\n", encoding="utf-8")
        reports, files = {}, {}
        for name, flags in (("plain", {}), ("again", {}), ("zup", {"z_up": True}), ("center", {"center_xz": True}), ("nov", {"flip_v": False}), ("wind", {"flip_winding": True}),
                            ("tex", {"default_texture": "TT.TGA"}), ("nam", {"mesh_name": "ZB_NAZWA"})):
            reports[name] = s.call("import_obj_model", path=str(ex / "m.obj"), output=f"{name}.msh", enabled=True, **{"mesh_name": "ZB_STALA", **flags})
            files[name] = (ex / f"{name}.msh").read_bytes()
        box = {n: r["bbox"] for n, r in reports.items()}
        s.check("import_obj_model_plain_bbox", box["plain"] == {"min": [0.0, 0.0, 0.0], "max": [10.0, 5.0, 20.0]})
        s.check("import_obj_model_z_up_makes_z_the_height", (extent(box["zup"], 1), extent(box["zup"], 2)) == (20.0, 5.0), short(box["zup"]))
        s.check("import_obj_model_center_xz", box["center"] == {"min": [-5.0, 0.0, -10.0], "max": [5.0, 5.0, 10.0]}, short(box["center"]))
        s.check("import_obj_model_default_texture", {t["texture"] for t in reports["tex"]["texture_sources"]} == {"TT.TGA"} and b"TT.TGA" in files["tex"] and b"TT.TGA" not in files["plain"])
        s.check("import_obj_model_mesh_name_in_file", b"ZB_NAZWA" in files["nam"] and b"ZB_NAZWA" not in files["plain"])
        same = files["again"] == files["plain"]  # bez tego różnica plików mogłaby nie pochodzić od parametru
        s.check("import_obj_model_flip_v_and_winding_change_file_not_bbox", same and all(files[n] != files["plain"] and len(files[n]) == len(files["plain"]) and box[n] == box["plain"] for n in ("nov", "wind")), f"powtarzalny: {same}")

    s.guard("zasoby: include_loose, gothic1, rotation, opcje importu OBJ", assets)

    # ------------------------------------------------------------------ Spawn
    def spawn():
        custom, default = str(s.work / "moje_spawny.txt"), Path(s.call("spawn_groups")["path"])
        func = "STARTUP_NEWWORLD_PART_DRAGON_ISLAND_01"
        s.call("spawn_group_set", group="ZB_G", functions=[func], path=custom)
        s.check("spawn_group_set_path_writes_only_that_file", s.call("spawn_groups", path=custom)["groups"] == {"ZB_G": [func]} and not default.exists())
        s.call("script_load_dir", dir=str(DATS))
        by_group, by_name = s.call("spawn_collect", group="ZB_G", path=custom), s.call("spawn_collect", functions=[func])
        s.check("spawn_collect_path_reads_group_from_that_file", by_group["points"] == by_name["points"] and by_group["total_npcs"] > 0, by_group["total_npcs"])
        s.check("spawn_collect_dat_selects_script", s.call("spawn_collect", functions=[func], dat="GOTHIC.DAT")["points"] == by_name["points"] and s.call("spawn_collect", functions=[func], dat="PARTICLEFX.DAT")["functions"][0]["ok"] is False)
        s.check("script_collect_spawns_dat_selects_script", s.call("script_collect_spawns", functions=[func], dat="GOTHIC.DAT")["total_npcs"] == by_name["total_npcs"] and
                s.fails("script_collect_spawns", functions=[func], dat="NIE_MA.DAT") == "script_function_not_found")
        s.call("spawn_group_delete", group="ZB_G", path=custom)
        s.check("spawn_group_delete_path", s.call("spawn_groups", path=custom)["groups"] == {})

    s.guard("Spawn: path i dat", spawn)

    # ------------------------------------------------------------------ teren pochyły (oryginalny OLDWORLD, bez zapisu)
    def terrain():
        s.call("open_world", path=str(TERRAIN), discard=True)
        base = {"type": "zCVob", "name_prefix": "ZB_T", "count": 30, "area": {"center": [0, 0], "radius": 6000}, "seed": 3, "max_slope_deg": 45.0, "random_yaw": False}
        plain = [get(i) for i in s.call("scatter_objects", **base)["ids"]]
        s.call("undo")
        aligned = [get(i) for i in s.call("scatter_objects", **base, align_to_normal=True)["ids"]]
        errors, slopes = [], []
        for o in aligned:
            x, y, z = o["position"]
            hit = s.call("raycast", origin=[x, y + 20.0, z], direction=[0, -1, 0])
            n = hit.get("polygon_normal", hit["normal"])
            n = [c * (1 if n[1] > 0 else -1) for c in n]
            errors.append(max(abs(p - q) for p, q in zip(up_axis(o), n)))
            slopes.append(math.degrees(math.acos(min(1.0, n[1]))))
        s.check("scatter_align_to_normal_up_axis_equals_ground_normal", len(aligned) == 30 and max(errors) < 0.01 and max(slopes) > 10.0, f"maks. błąd {max(errors):.4f}, nachylenie do {max(slopes):.1f}")
        s.check("scatter_without_align_stays_upright", len(plain) == 30 and all(asu.close(up_axis(o), [0, 1, 0]) for o in plain))
        s.call("undo")

        half = [40.0, 40.0, 40.0]
        placed = s.call("scatter_objects", **base, half_extents=half, offset_y=45.0)
        clash = []

        def takes_space(o):
            full = get(o["id"])
            return o["type"] == "oCItem" or o["type"] != "zCVobLevelCompo" and (full["cd_dynamic"] or full["cd_static"])
        for i in placed["ids"]:
            p = get(i)["position"]
            near = s.call("find_in_box", min=[c - h for c, h in zip(p, half)], max=[c + h for c, h in zip(p, half)], intersect=True, limit=200)["objects"]
            clash += [o["name"] or o["type"] for o in near if o["id"] not in placed["ids"] and takes_space(o)]
        s.check("scatter_half_extents_avoids_colliding_objects", placed["ids"] and placed["stats"]["rejected_collision"] > 0 and not clash, f"{len(placed['ids'])} postawionych, {short(placed['stats'])}, kolizje {clash[:3]}")
        s.call("undo")
        spots = [s.call("placement_check", center=p["position"], half_extents=half) for p in s.call("scatter_objects", **base, half_extents=half, offset_y=45.0, dry_run=True)["planned"][:5]]
        s.check("placement_check_free_on_real_map_despite_level_object", any(c["free"] for c in spots) and all(c["overlapping_vobs"] >= 1 and c["colliding_vobs"] == 0 for c in spots), short([[c["free"], c["overlapping_vobs"], c["colliding_vobs"], c["overlapping_polygons"]] for c in spots]))
        undo_all()

        square, counts = {"min": [-2000, -2000], "max": [2000, 2000]}, {}
        for slope in (5.0, 45.0):
            nav = s.call("navigation_analysis", area=square, cell=200, max_slope_deg=slope)
            sug = s.call("suggest_waypoints", area=square, spacing=400.0, cell=200, max_slope_deg=slope)
            counts[slope] = (nav["walkable_cells"], nav["too_steep"], nav["surfaces"], len(sug["proposed_waypoints"]))
        s.check("navigation_max_slope_moves_cells_from_walkable_to_too_steep", counts[5.0][1] > counts[45.0][1] and counts[5.0][0] < counts[45.0][0] and counts[5.0][2] == counts[45.0][2], counts)
        s.check("suggest_max_slope_limits_points", 0 < counts[5.0][3] < counts[45.0][3], counts)

        def steps(value):
            grid = s.call("navigation_analysis", area=square, cell=200, max_step=value)["component_count"]
            return grid, len(s.call("suggest_waypoints", area=square, spacing=400.0, cell=200, max_step=value, min_component_cells=1)["proposed_edges"])
        fine, coarse = steps(10.0), steps(150.0)
        s.check("max_step_small_splits_terrain_and_drops_edges", fine[0] > coarse[0] and fine[1] < coarse[1], f"max_step 10: {fine}, 150: {coarse}")

        def materials(name):
            return {line.split(None, 1)[1].strip().upper() for line in (ex / name).read_text(encoding="latin-1").splitlines() if line.startswith("usemtl ")}
        world_form = s.call("export_mesh_obj", output="all.obj")
        source = s.call("export_mesh_obj", output="source.obj", source=True)
        s.check("export_mesh_obj_source_strips_sector_prefix", any(n.startswith("S:") for n in materials("all.obj")) and not any(n.startswith("S:") for n in materials("source.obj")) and
                0 < source["faces"] <= world_form["faces"], f"{world_form['faces']} -> {source['faces']}")
        opened = s.call("geometry_open", sectors=True)
        s.check("geometry_open_sectors_lists_names", len(opened["portal_sectors"]) == opened["portal_sector_count"] == 38 and "portal_sectors" not in s.call("geometry_open"), opened["portal_sector_count"])

    s.guard("teren OLDWORLD: align_to_normal, half_extents, max_slope_deg, source, sectors", terrain)
    return s


if __name__ == "__main__":
    sys.exit(run().finish())
