#!/usr/bin/env python3
"""Pakiet testów grupy editing + objects + waynet_basic + helpers (bez gry).

Zasada: dla KAŻDEJ zmiany sprawdzamy (1) wynik względem wyroczni liczonej niezależnie ze stanu sprzed zmiany, (2) że nic
poza zamierzonym się nie zmieniło (odcisk całego świata), (3) że undo przywraca odcisk sprzed zmiany bajt w bajt (w sensie
listy obiektów, pozycji, nazw, rodziców i WayNetu), a redo odtwarza odcisk po zmianie, (4) przypadek błędny jest odrzucany
i nie zmienia świata. Skutki w silniku potwierdza scenario_api_engine.py (osobny, w grze).

  python scripts/app/suite_editing.py
"""
import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apisuite as asu  # noqa: E402

EPS = 1e-3


def jshort(x):
    return json.dumps(x, ensure_ascii=False)[:400]


def run():
    s = asu.Suite("editing")
    path = s.open_fixture()
    s.measurements["fixture"] = str(path)

    def fingerprint():
        rows = [(o["id"], o["name"], o["type"], o["parent_id"], tuple(round(c, 3) for c in o["position"]), o["visual"], o["show_visual"]) for o in s.all_objects()]
        wn = s.call("waynet_export")
        nodes = sorted((n["name"], tuple(round(c, 3) for c in n["position"])) for n in wn["nodes"])
        edges = sorted(tuple(sorted((e["a"], e["b"]))) for e in wn["edges"])
        return hashlib.sha256(json.dumps([rows, nodes, edges]).encode()).hexdigest()

    def rotation(i):
        return s.call("get_object", id=i)["rotation"]

    def is_rotation(m, eps=1e-4):
        rows = [m[0:3], m[3:6], m[6:9]]
        for i in range(3):
            for j in range(3):
                dot = sum(rows[i][k] * rows[j][k] for k in range(3))
                if abs(dot - (1.0 if i == j else 0.0)) > eps:
                    return False
        return True

    def roundtrip(name, change, expect_changed=True, probe=()):
        """Wykonuje change(), potem undo -> odcisk sprzed, redo -> odcisk po. Zwraca wynik change()."""
        def snap():
            return fingerprint() + "".join(json.dumps(s.call("get_object", id=i), sort_keys=True) for i in probe)
        before = snap()
        result = change()
        after = snap()
        s.check(f"{name}_changes_world", (after != before) == expect_changed, "odcisk" + (" zmieniony" if after != before else " bez zmian"))
        s.call("undo")
        s.check(f"{name}_undo_restores_world", snap() == before)
        s.call("redo")
        s.check(f"{name}_redo_restores_change", snap() == after)
        return result, before, after

    def rejected(label, command, /, **params):
        before = fingerprint()
        code = s.fails(command, **params)
        s.check(f"{label}_refused", code is not None, code)
        s.check(f"{label}_refusal_leaves_world", fingerprint() == before)

    base = fingerprint()
    s.measurements["fingerprint_base"] = base[:16]

    # ------------------------------------------------------------------ add / get / set / list
    def objects_basic():
        classes = s.call("list_classes")
        s.check("list_classes_nonempty_and_contains_core", len(classes["classes"]) > 30 and any(c["name"] == "zCTrigger" for c in classes["classes"]), f"{len(classes['classes'])}")
        trig_props = s.call("list_classes", name="zCTrigger")["properties"]
        s.check("list_classes_class_properties", {"target", "max_activation_count"} <= {p["name"] for p in trig_props})

        res, _, _ = roundtrip("add_object", lambda: s.call("add_object", type="zCTrigger", name="ZB_E_TRIG", position=[11.5, -2.25, 33.0], yaw=90.0,
                                                           properties={"target": "ZB_E_TARGET", "max_activation_count": 3}))
        i = res["id"]
        o = s.call("get_object", id=i)
        s.check("add_object_fields_as_requested", o["type"] == "zCTrigger" and o["name"] == "ZB_E_TRIG" and asu.close(o["position"], [11.5, -2.25, 33.0]) and o["properties"]["target"] == "ZB_E_TARGET" and o["properties"]["max_activation_count"] == 3, jshort(o)[:300])
        yaw90 = [0.0, 0.0, 1.0, 0.0, 1.0, 0.0, -1.0, 0.0, 0.0]
        s.check("add_object_yaw_gives_rotation_about_y", asu.close(o["rotation"], yaw90, 1e-4), str(o["rotation"]))
        props = {p["name"]: p["value"] for p in s.call("list_properties", id=i)["properties"]}
        s.check("list_properties_equals_get_object_properties", all(props[k] == v for k, v in o["properties"].items() if k in props) and "target" in props)
        s.check("add_object_listed_in_find_objects", any(x["id"] == i for x in s.call("find_objects", name_contains="ZB_E_TRIG")["objects"]))
        rejected("add_object_unknown_class", "add_object", type="zCNieMaTakiejKlasy", name="X", position=[0, 0, 0])
        rejected("add_object_bad_position", "add_object", type="zCVob", name="X", position=[0, 0])
        rejected("add_object_unknown_parent", "add_object", type="zCVob", name="X", position=[0, 0, 0], parent_id="vob:9999999")
        rejected("add_object_unknown_property", "add_object", type="zCVob", name="X", position=[0, 0, 0], properties={"nie_ma_takiego_pola": 1})
        rejected("add_object_wrong_property_type", "add_object", type="zCTrigger", name="X", position=[0, 0, 0], properties={"target": 12345})
        rot = [math.cos(0.5), 0, math.sin(0.5), 0, 1, 0, -math.sin(0.5), 0, math.cos(0.5)]
        r2 = s.call("add_object", type="zCVob", name="ZB_E_ROT", position=[1, 1, 1], rotation=rot)
        s.check("add_object_explicit_rotation_matrix", asu.close(rotation(r2["id"]), rot, 1e-5))
        rejected("add_object_non_orthonormal_rotation", "add_object", type="zCVob", name="X", position=[0, 0, 0], rotation=[2, 0, 0, 0, 2, 0, 0, 0, 2])
        s.call("undo")
        # set_property
        t = s.call("add_object", type="zCTrigger", name="ZB_E_SET", position=[0, 0, 0])["id"]
        for field, value in (("name", "ZB_E_SET2"), ("position", [7.0, 8.0, 9.0]), ("show_visual", True), ("visual", "NW_MISC_FIELDGRAVE_01.3DS"),
                             ("cd_static", True), ("vob_static", True), ("target", "ZB_T"), ("preset_name", "ZB_PRESET")):
            roundtrip(f"set_property_{field}", lambda f=field, v=value: s.call("set_property", id=t, field=f, value=v), probe=[t])
            cur = s.call("get_object", id=t)
            got = cur.get(field, cur["properties"].get(field))
            s.check(f"set_property_{field}_value_visible_in_get_object", (asu.close(got, value) if isinstance(value, list) else got == value), f"{got}")
        rejected("set_property_unknown_field", "set_property", id=t, field="nie_ma_pola", value=1)
        rejected("set_property_wrong_type", "set_property", id=t, field="show_visual", value="tak")
        rejected("set_property_unknown_object", "set_property", id="vob:9999999", field="name", value="X")
        # move/rotate
        before_pos = s.call("get_object", id=t)["position"]
        roundtrip("move_object_absolute", lambda: s.call("move_object", id=t, position=[100.0, 200.0, 300.0]))
        s.check("move_object_absolute_position", asu.close(s.call("get_object", id=t)["position"], [100, 200, 300]))
        roundtrip("move_object_relative", lambda: s.call("move_object", id=t, position=[1.0, 2.0, 3.0], relative=True))
        s.check("move_object_relative_position", asu.close(s.call("get_object", id=t)["position"], [101, 202, 303]))
        rejected("move_object_non_finite", "move_object", id=t, position=[float("nan"), 0, 0])
        rejected("rotate_object_zero_axis", "rotate_object", id=t, axis=[0, 0, 0], degrees=10)
        r0 = rotation(t)
        roundtrip("rotate_object", lambda: s.call("rotate_object", id=t, axis=[0, 1, 0], degrees=30), probe=[t])
        r1 = rotation(t)
        s.check("rotate_object_result_is_rotation_matrix", is_rotation(r1))
        want = [math.cos(math.radians(30)), 0, math.sin(math.radians(30)), 0, 1, 0, -math.sin(math.radians(30)), 0, math.cos(math.radians(30))]
        s.check("rotate_object_30_deg_about_y", asu.close(r1, want, 1e-4) or asu.close(r1, [want[0], 0, -want[2], 0, 1, 0, want[2] * 1, 0, want[0]], 1e-4), str(r1))
        s.call("rotate_object", id=t, axis=[0, 1, 0], degrees=-30)
        s.check("rotate_object_inverse_returns_to_start", asu.close(rotation(t), r0, 1e-4))
        s.call("undo")
        # drzewo: with_children, delete
        p = s.call("add_object", type="zCVob", name="ZB_E_P", position=[0, 0, 0])["id"]
        c = s.call("add_object", type="zCVob", name="ZB_E_C", position=[5, 0, 0], parent_id=p)["id"]
        roundtrip("move_with_children", lambda: s.call("move_object", id=p, position=[10, 0, 0], with_children=True))
        s.check("move_with_children_moves_child_by_same_delta", asu.close(s.call("get_object", id=c)["position"], [15, 0, 0]), str(s.call("get_object", id=c)["position"]))
        s.call("move_object", id=p, position=[0, 0, 0], with_children=False)
        s.check("move_without_children_leaves_child", asu.close(s.call("get_object", id=c)["position"], [15, 0, 0]))
        rejected("delete_object_with_children_without_recursive", "delete_object", id=p)
        res, before, after = roundtrip("delete_object_recursive", lambda: s.call("delete_object", id=p, recursive=True))
        s.check("delete_object_recursive_count", res["removed_count"] == 2, str(res))
        s.check("delete_object_removed_from_listing", all(o["id"] not in (p, c) for o in s.all_objects()))
        s.call("undo")
        s.check("delete_undo_restores_original_ids", s.call("get_object", id=c)["parent_id"] == p)
        while s.call("changes")["changes"]:
            s.call("undo")
        s.check("objects_basic_cleanup_equals_base", fingerprint() == base)

    s.guard("obiekty: add/get/list/set/move/rotate/delete", objects_basic)

    # ------------------------------------------------------------------ typy: convert, container, mover
    def typed_objects():
        box = s.call("add_object", type="oCMobContainer", name="ZB_E_BOX", position=[0, 0, 0], properties={"key": "ITKE_X", "locked": True})["id"]
        rejected("convert_object_losing_fields_without_allow_loss", "convert_object", id=box, type="oCMobInter")
        roundtrip("convert_object_allow_loss", lambda: s.call("convert_object", id=box, type="oCMobInter", allow_loss=True))
        o = s.call("get_object", id=box)
        s.check("convert_object_new_class_same_id_name_position", o["type"] == "oCMobInter" and o["name"] == "ZB_E_BOX" and o["id"] == box and asu.close(o["position"], [0, 0, 0]))
        s.check("convert_object_dropped_fields_gone", "locked" not in o["properties"] and "key" not in o["properties"], str(sorted(o["properties"])[:20]))
        s.call("undo")
        s.check("convert_object_undo_restores_class_and_fields", s.call("get_object", id=box)["type"] == "oCMobContainer" and s.call("get_object", id=box)["properties"]["key"] == "ITKE_X")
        rejected("convert_object_unknown_class", "convert_object", id=box, type="zCNie", allow_loss=True)

        items = [{"instance": "ITMI_GOLD", "count": 7}, {"instance": "ITFO_APPLE", "count": 2}]
        roundtrip("container_set_items", lambda: s.call("container_set_items", id=box, items=items), probe=[box])
        contents = s.call("get_object", id=box)["properties"]["contents"]
        s.check("container_set_items_contents_text", "ITMI_GOLD:7" in contents and "ITFO_APPLE:2" in contents, contents)
        rejected("container_set_items_bad_instance_name", "container_set_items", id=box, items=[{"instance": "ITMI GOLD", "count": 1}])
        rejected("container_set_items_not_container", "container_set_items", id=s.call("add_object", type="zCVob", name="ZB_E_V", position=[0, 0, 0])["id"], items=items)

        mv = s.call("add_object", type="zCMover", name="ZB_E_MOVER", position=[0, 0, 0])["id"]
        n0 = len(s.call("get_object", id=mv)["properties"].get("keyframes", []) or [])
        for op, params in (("add", {"position": [1, 0, 0]}), ("add", {"position": [2, 0, 0]}), ("insert", {"index": 1, "position": [9, 9, 9]})):
            s.call("mover_key", id=mv, op=op, **params)
        keys = s.call("get_object", id=mv)["properties"].get("keyframes")
        s.check("mover_key_add_and_insert_order", keys is not None and [k["position"][0] for k in keys][-3:] == [1.0, 9.0, 2.0], jshort(keys))
        s.call("mover_key", id=mv, op="set", index=1, position=[5, 5, 5])
        s.check("mover_key_set", s.call("get_object", id=mv)["properties"]["keyframes"][1]["position"] == [5.0, 5.0, 5.0])
        s.call("mover_key", id=mv, op="remove", index=1)
        keys = s.call("get_object", id=mv)["properties"]["keyframes"]
        s.check("mover_key_remove", [k["position"][0] for k in keys][-2:] == [1.0, 2.0] and len(keys) == n0 + 2)
        rejected("mover_key_index_out_of_range", "mover_key", id=mv, op="remove", index=99)
        rejected("mover_key_unknown_op", "mover_key", id=mv, op="rozwal")
        while s.call("changes")["changes"]:
            s.call("undo")
        s.check("typed_objects_cleanup_equals_base", fingerprint() == base)

    s.guard("typy: convert_object, container_set_items, mover_key", typed_objects)

    # ------------------------------------------------------------------ WayNet edycja
    def waynet():
        wn0 = {n["name"]: n for n in s.call("waynet_export")["nodes"]}
        res, _, _ = roundtrip("add_waypoint_connected", lambda: s.call("add_waypoint", name="ZB_E_WP1", position=[1.0, 2.0, 3.0], connect_nearest=2, max_distance=100000.0))
        names = s.call("get_waypoint", name="ZB_E_WP1")["neighbours"]
        near = sorted(wn0.values(), key=lambda n: asu.dist(n["position"], [1, 2, 3]))[:2]
        s.check("add_waypoint_connect_nearest_picks_nearest", sorted(names) == sorted(n["name"] for n in near), f"{names} vs {[n['name'] for n in near]}")
        rejected("add_waypoint_duplicate_name", "add_waypoint", name="OC_JAN", position=[0, 0, 0])
        auto = s.call("add_waypoint", position=[5, 5, 5], prefix="ZB_AUTO_")
        s.check("add_waypoint_auto_name_has_prefix", auto["name"].startswith("ZB_AUTO_"), auto["name"])
        a, b = "ZB_E_WP1", auto["name"]
        roundtrip("connect_waypoints", lambda: s.call("connect_waypoints", a=a, b=b))
        s.check("connect_waypoints_makes_neighbours", b in s.call("get_waypoint", name=a)["neighbours"] and a in s.call("get_waypoint", name=b)["neighbours"])
        s.check("connect_waypoints_is_idempotent_or_refused", s.fails("connect_waypoints", a=a, b=b) is not None or sum(1 for e in s.call("waynet_export")["edges"] if {e["a"], e["b"]} == {a, b}) == 1)
        rejected("connect_waypoints_self", "connect_waypoints", a=a, b=a)
        rejected("connect_waypoints_unknown", "connect_waypoints", a=a, b="NIE_MA")
        roundtrip("disconnect_waypoints", lambda: s.call("disconnect_waypoints", a=a, b=b))
        s.check("disconnect_waypoints_removes_edge", b not in s.call("get_waypoint", name=a)["neighbours"])
        for field, value in (("name", "ZB_E_WP1B"), ("position", [9.0, 9.0, 9.0]), ("water_depth", 12), ("under_water", True), ("in_main_list", True), ("direction", [1.0, 0.0, 0.0])):
            cur = "ZB_E_WP1B" if field != "name" and s.fails("get_waypoint", name="ZB_E_WP1") else a
            s.call("set_waypoint", name=cur, field=field, value=value)
            cur2 = "ZB_E_WP1B" if field == "name" else cur
            got = s.call("get_waypoint", name=cur2)[field if field != "name" else "name"]
            s.check(f"set_waypoint_{field}", (asu.close(got, value) if isinstance(value, list) else got == value), str(got))
        rejected("set_waypoint_unknown_field", "set_waypoint", name="ZB_E_WP1B", field="nie_ma", value=1)
        rejected("set_waypoint_rename_to_existing", "set_waypoint", name="ZB_E_WP1B", field="name", value="OC_JAN")

        # remove: znika razem z krawędziami
        victim = "OC_JAN"
        deg = len(s.call("get_waypoint", name=victim)["neighbours"])
        edges0 = len(s.call("waynet_export")["edges"])
        roundtrip("remove_waypoint", lambda: s.call("remove_waypoint", name=victim))
        s.check("remove_waypoint_point_and_its_edges_gone", s.fails("get_waypoint", name=victim) is not None and len(s.call("waynet_export")["edges"]) == edges0 - deg and deg >= 1, f"stopień {deg}")
        s.call("undo")
        s.check("remove_waypoint_undo_restores_edges", len(s.call("get_waypoint", name=victim)["neighbours"]) == deg and len(s.call("waynet_export")["edges"]) == edges0)
        rejected("remove_waypoint_unknown", "remove_waypoint", name="NIE_MA_TAKIEGO")

        # rename prefix atomowo, kolizja odrzucona
        s.call("add_waypoint", name="ZB_PFX_1", position=[3, 3, 3])
        s.call("add_waypoint", name="ZB_PFX_2", position=[4, 4, 4])
        r = s.call("rename_waypoints_prefix", from_prefix="ZB_PFX_", to_prefix="ZB_QQQ_")
        s.check("rename_waypoints_prefix_count", r["renamed"] == 2 and s.fails("get_waypoint", name="ZB_PFX_1") is not None and s.fails("get_waypoint", name="ZB_QQQ_2") is None)
        s.call("add_waypoint", name="ZB_PFX_1", position=[3, 3, 3])
        before = fingerprint()
        code = s.fails("rename_waypoints_prefix", from_prefix="ZB_PFX_", to_prefix="ZB_QQQ_")
        s.check("rename_waypoints_prefix_collision_refused_atomically", code is not None and fingerprint() == before, code)

        # merge
        s.call("add_waypoint", name="ZB_M_KEEP", position=[50, 0, 0])
        s.call("add_waypoint", name="ZB_M_DROP", position=[60, 0, 0])
        s.call("add_waypoint", name="ZB_M_FAR", position=[70, 0, 0])
        s.call("connect_waypoints", a="ZB_M_DROP", b="ZB_M_FAR")
        s.call("merge_waypoints", keep="ZB_M_KEEP", drop="ZB_M_DROP")
        s.check("merge_waypoints_edges_moved_and_drop_removed", "ZB_M_FAR" in s.call("get_waypoint", name="ZB_M_KEEP")["neighbours"] and s.fails("get_waypoint", name="ZB_M_DROP") is not None)
        rejected("merge_waypoints_into_itself", "merge_waypoints", keep="ZB_M_KEEP", drop="ZB_M_KEEP")

        # import
        data = {"format": "zenbridge-waynet-1", "nodes": [{"name": "ZB_I_1", "position": [1, 1, 1]}, {"name": "ZB_I_2", "position": [2, 2, 2]}], "edges": [{"a": "ZB_I_1", "b": "ZB_I_2"}]}
        r = s.call("waynet_import", data=data)
        s.check("waynet_import_adds_nodes_and_edges", r["added_waypoints"] == 2 and r["added_edges"] == 1 and "ZB_I_2" in s.call("get_waypoint", name="ZB_I_1")["neighbours"], str(r))
        r2 = s.call("waynet_import", data=data, skip_existing=True)
        s.check("waynet_import_skip_existing_adds_nothing", r2["added_waypoints"] == 0 and r2["skipped_waypoints"] == 2, str(r2))
        rejected("waynet_import_wrong_format", "waynet_import", data={"format": "cos-innego", "nodes": [], "edges": []})
        rejected("waynet_import_edge_to_unknown_node", "waynet_import", data={"format": "zenbridge-waynet-1", "nodes": [], "edges": [{"a": "NIE", "b": "MA"}]})
        # export -> import roundtrip na świeżym punkcie
        while s.call("changes")["changes"]:
            s.call("undo")
        s.check("waynet_cleanup_equals_base", fingerprint() == base)

    s.guard("WayNet: add/set/remove/connect/disconnect/prefix/merge/import", waynet)

    # ------------------------------------------------------------------ masowe
    def bulk():
        ids = []
        for k in range(6):
            ids.append(s.call("add_object", type="zCVob", name=f"ZB_B_{k}", position=[k * 10.0, 0, 0])["id"])
        sel = {"ids": ids}
        roundtrip("bulk_move", lambda: s.call("bulk_move", targets=sel, offset=[0.0, 5.0, 1.0]))
        s.check("bulk_move_each_moved_by_offset", all(asu.close(s.call("get_object", id=i)["position"], [k * 10.0, 5.0, 1.0]) for k, i in enumerate(ids)))
        roundtrip("bulk_set_property", lambda: s.call("bulk_set_property", targets=sel, field="show_visual", value=True), probe=ids)
        s.check("bulk_set_property_all_set", all(s.call("get_object", id=i)["show_visual"] for i in ids))
        before = fingerprint()
        code = s.fails("bulk_set_property", targets={"ids": ids + ["vob:9999999"]}, field="name", value="X")
        s.check("bulk_set_property_atomic_on_error", code is not None and fingerprint() == before, code)
        roundtrip("bulk_rename", lambda: s.call("bulk_rename", targets=sel, pattern="ZB_BR_{n:03}", start=7))
        s.check("bulk_rename_pattern_and_order", [s.call("get_object", id=i)["name"] for i in ids] == [f"ZB_BR_{n:03}" for n in range(7, 13)])
        s.call("bulk_rename", targets=sel, pattern="ZB_B_{n}", start=0)
        parent = s.call("add_object", type="zCVob", name="ZB_B_PARENT", position=[100, 0, 0])["id"]
        roundtrip("bulk_reparent", lambda: s.call("bulk_reparent", targets=sel, new_parent_id=parent))
        s.check("bulk_reparent_children_listed", sorted(o["id"] for o in s.call("list_children", id=parent)["objects"]) == sorted(ids))
        s.check("bulk_reparent_keeps_world_position", all(asu.close(s.call("get_object", id=i)["position"], [k * 10.0, 5.0, 1.0]) for k, i in enumerate(ids)))
        roundtrip("reparent_object_to_root", lambda: s.call("reparent_object", id=ids[0]))
        s.check("reparent_object_to_root_clears_parent", s.call("get_object", id=ids[0])["parent_id"] is None)
        rejected("reparent_object_under_own_descendant", "reparent_object", id=parent, new_parent_id=ids[1])
        rejected("reparent_object_under_itself", "reparent_object", id=parent, new_parent_id=parent)
        roundtrip("bulk_duplicate", lambda: s.call("bulk_duplicate", targets={"ids": ids[:2]}, offset=[0, 0, 50.0]))
        dup = [o for o in s.call("find_objects", name_contains="ZB_B_0", limit=50)["objects"] if o["id"] != ids[0]]
        s.check("bulk_duplicate_creates_copies_with_offset", any(asu.close(d["position"], [0.0, 5.0, 51.0]) for d in dup), jshort(dup))
        c = s.call("group_objects", targets={"ids": ids[2:5]}, name="ZB_B_GROUP")
        centre = [sum(s.call("get_object", id=i)["position"][k] for i in ids[2:5]) / 3 for k in range(3)]
        g = s.call("get_object", id=c["group_id"])
        s.check("group_objects_at_centroid_and_children", asu.close(g["position"], centre, 1e-2) and g["children_count"] == 3, f"{g['position']} vs {centre}")
        s.call("undo")
        pivot = [0.0, 0.0, 0.0]
        before_pos = {i: s.call("get_object", id=i)["position"] for i in ids[3:5]}
        roundtrip("rotate_group", lambda: s.call("rotate_group", targets={"ids": ids[3:5]}, pivot=pivot, axis=[0, 1, 0], degrees=90.0))
        for i in ids[3:5]:
            x, y, z = before_pos[i]
            got = s.call("get_object", id=i)["position"]
            s.check(f"rotate_group_{i}_position_rotated_about_pivot", min(asu.dist(got, [z, y, -x]), asu.dist(got, [-z, y, x])) < 1e-2 and abs(math.hypot(got[0], got[2]) - math.hypot(x, z)) < 1e-2, str(got))
        s.check("rotate_group_orientation_is_rotation", is_rotation(rotation(ids[3])))
        roundtrip("bulk_remove", lambda: s.call("bulk_remove", targets={"ids": ids[:2]}, recursive=True))
        s.check("bulk_remove_objects_gone", s.fails("get_object", id=ids[0]) is not None and s.fails("get_object", id=ids[1]) is not None)

        o = s.call("add_object", type="zCTrigger", name="ZB_R_TRIG_ALPHA", position=[0, 0, 0], properties={"target": "ZB_ALPHA_TARGET"})["id"]
        dry = s.call("replace_in_property", targets={"ids": [o]}, field="name", find="ALPHA", replacement="BETA", dry_run=True)
        s.check("replace_in_property_dry_run_changes_nothing", s.call("get_object", id=o)["name"] == "ZB_R_TRIG_ALPHA" and "ZB_R_TRIG_BETA" in jshort(dry), jshort(dry))
        roundtrip("replace_in_property", lambda: s.call("replace_in_property", targets={"ids": [o]}, field="target", find="ALPHA", replacement="BETA"), probe=[o])
        s.check("replace_in_property_target_text", s.call("get_object", id=o)["properties"]["target"] == "ZB_BETA_TARGET")
        # rename_object z odwołaniami
        tgt = s.call("add_object", type="zCMover", name="ZB_R_MOVER", position=[0, 0, 0])["id"]
        s.call("set_property", id=o, field="target", value="ZB_R_MOVER")
        roundtrip("rename_object_updates_references", lambda: s.call("rename_object", id=tgt, new_name="ZB_R_MOVER_NEW", update_references=True))
        s.check("rename_object_reference_follows", s.call("get_object", id=o)["properties"]["target"] == "ZB_R_MOVER_NEW")
        s.call("undo")
        s.call("rename_object", id=tgt, new_name="ZB_R_MOVER_X", update_references=False)
        s.check("rename_object_without_references_keeps_target", s.call("get_object", id=o)["properties"]["target"] == "ZB_R_MOVER")
        # duplicate_object
        src = s.call("add_object", type="zCVob", name="ZB_D_SRC", position=[0, 0, 0])["id"]
        s.call("add_object", type="zCVob", name="ZB_D_KID", position=[1, 0, 0], parent_id=src)
        res = s.call("duplicate_object", id=src, offset=[0, 100, 0])
        new = res.get("id") or res.get("new_id")
        s.check("duplicate_object_copy_with_subtree_and_offset", new is not None and s.call("get_object", id=new)["children_count"] == 1 and asu.close(s.call("get_object", id=new)["position"], [0, 100, 0]), jshort(res))
        while s.call("changes")["changes"]:
            s.call("undo")
        s.check("bulk_cleanup_equals_base", fingerprint() == base)

    s.guard("masowe: bulk_*, group, rotate_group, replace, rename, duplicate", bulk)

    # ------------------------------------------------------------------ zaznaczenia
    def selections():
        ids = [s.call("add_object", type="zCVob", name=f"ZB_S_{k}", position=[k, 0, 0])["id"] for k in range(3)]
        s.call("select", name="ZB_SEL", targets={"ids": ids})
        listed = s.call("list_selections")
        s.check("select_listed_with_count", listed.get("ZB_SEL", {}).get("count") == 3, jshort(listed))
        s.call("select", name="ZB_SEL2", targets={"query": {"name_contains": "ZB_S_"}})
        s.check("select_by_query_matches_name_filter", s.call("list_selections")["ZB_SEL2"]["count"] == 3)
        s.call("bulk_move", targets={"selection": "ZB_SEL"}, offset=[0, 0, 7.0])
        s.check("selection_usable_as_bulk_target", all(abs(s.call("get_object", id=i)["position"][2] - 7.0) < EPS for i in ids))
        s.call("delete_object", id=ids[0])
        s.check("selection_reports_existing_after_delete", s.call("list_selections")["ZB_SEL"]["existing"] == 2, jshort(s.call("list_selections")))
        s.call("delete_selection", name="ZB_SEL")
        s.check("delete_selection_removes_it", "ZB_SEL" not in s.call("list_selections"))
        rejected("select_unknown_id", "select", name="X", targets={"ids": ["vob:9999999"]})
        rejected("bulk_move_unknown_selection", "bulk_move", targets={"selection": "NIE_MA"}, offset=[1, 0, 0])
        s.call("delete_selection", name="ZB_SEL2")
        while s.call("changes")["changes"]:
            s.call("undo")

    s.guard("zaznaczenia: select, list_selections, delete_selection", selections)

    def changesets():
        """changeset_apply: zestaw z compare_with zastosowany do świata bazowego odtwarza zmieniony świat; atomowo, jedno cofnięcie."""
        # tożsamość w zestawie zmian to typ+nazwa: do testu bierzemy obiekty o nazwie unikalnej w całym świecie
        counts = {}
        for o in s.all_objects():
            counts[(o["type"], o["name"])] = counts.get((o["type"], o["name"]), 0) + 1
        named = [o for o in s.all_objects() if o["name"] and o["name"].isascii() and "@" not in o["name"] and " " not in o["name"] and o["type"] in ("zCVob", "zCVobSpot", "zCVobStartpoint") and counts[(o["type"], o["name"])] == 1][:2]
        s.check("changeset_fixture_has_two_uniquely_named_objects", len(named) == 2, str(len(named)))
        moved_id, removed_id = named[0]["id"], named[1]["id"]
        base_file = s.call("save_world", name="suite-changeset-base", format="binsafe")["path"]
        def content_print():
            """Odcisk bez identyfikatorów (zestaw zmian dodaje obiekty z nowymi id): typ, nazwa, pozycja, wizualizacja, WayNet."""
            rows = sorted((o["type"], o["name"], tuple(round(c, 3) for c in o["position"]), o["visual"] or "") for o in s.all_objects())
            wn = s.call("waynet_export")
            return hashlib.sha256(json.dumps([rows, sorted((n["name"], tuple(round(c, 3) for c in n["position"])) for n in wn["nodes"]),
                                              sorted(tuple(sorted((e["a"], e["b"]))) for e in wn["edges"])]).encode()).hexdigest()

        base_print = content_print()
        moved_name, removed_name = named[0]["name"], named[1]["name"]
        new_id = s.call("add_object", type="zCVob", name="ZB_CS_NEW", position=[11.0, 22.0, 33.0])["id"]
        before_pos = s.call("get_object", id=moved_id)["position"]
        s.call("move_object", id=moved_id, position=[before_pos[0] + 5.0, before_pos[1], before_pos[2]])
        s.call("delete_object", id=removed_id)
        changed_print = content_print()
        cs = s.call("compare_with", path=base_file)
        s.check("changeset_compare_with_counts_the_three_edits", cs["op_count"] >= 3 and cs["format"] == "zenbridge-changeset-1", jshort(cs["counts"]))
        while s.call("changes")["changes"]:
            s.call("undo")
        s.check("changeset_world_back_at_base", content_print() == base_print)
        dry = s.call("changeset_apply", changeset=cs, dry_run=True)
        s.check("changeset_dry_run_changes_nothing", content_print() == base_print and not s.call("changes")["changes"], jshort(dry)[:200])
        applied = s.call("changeset_apply", changeset=cs)
        s.check("changeset_apply_reproduces_the_edited_world", content_print() == changed_print, jshort(applied)[:300])
        s.check("changeset_apply_leaves_a_changed_world", s.call("changes")["changes"] != [])
        names = {o["name"] for o in s.call("find_objects", name_contains="ZB_CS_NEW")["objects"]}
        s.check("changeset_added_object_present", names == {"ZB_CS_NEW"})
        s.call("undo")
        s.check("changeset_one_undo_restores_base", content_print() == base_print and s.call("changes")["changes"] == [])
        only = s.call("changeset_apply", changeset=cs, only={"kinds": ["add"]})
        subset_new = {o["name"] for o in s.call("find_objects", name_contains="ZB_CS_NEW")["objects"]}
        s.check("changeset_only_applies_a_subset", content_print() not in (base_print, changed_print) and subset_new == {"ZB_CS_NEW"} and
                s.call("get_object", id=removed_id)["id"] == removed_id, jshort(only)[:200])
        s.call("undo")
        # konflikt: obiekt do usuniecia zostal juz zmieniony w swiecie docelowym
        s.call("delete_object", id=removed_id)
        before = content_print()
        conflict = s.call("changeset_apply", changeset=cs, on_conflict="skip")
        s.check("changeset_conflict_skip_reports_and_does_not_fail", content_print() != before and "conflict" in json.dumps(conflict).lower(), jshort(conflict)[:300])
        s.call("undo")
        code = s.fails("changeset_apply", changeset=cs, on_conflict="abort")
        s.check("changeset_conflict_abort_refused_and_changes_nothing", code is not None and content_print() == before, str(code))
        s.check("changeset_unknown_policy_refused", s.fails("changeset_apply", changeset=cs, on_conflict="nie_ma") is not None)
        s.check("changeset_wrong_format_refused", s.fails("changeset_apply", changeset={"format": "x", "ops": []}) is not None)
        while s.call("changes")["changes"]:
            s.call("undo")
        s.check("changeset_suite_leaves_base", content_print() == base_print and moved_name and removed_name)

    s.guard("zestawy zmian: compare_with, changeset_apply", changesets)
    return s, fingerprint, roundtrip, rejected, base


if __name__ == "__main__":
    suite = run()[0]
    sys.exit(suite.finish())
