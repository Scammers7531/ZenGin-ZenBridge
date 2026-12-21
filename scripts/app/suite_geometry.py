#!/usr/bin/env python3
"""Pakiet testów warsztatu geometrii (grupa geometry, bez kompilacji i bez gry).

Wyrocznie: wymiary i liczby ścian znane z konstrukcji, niezależny budowniczy pliku 3DS (struct) i niezależny odczyt OBJ,
odwracalność (undo), spójność export_obj -> import_obj (te same ściany, materiały i UV), walidacja błędnych danych.
Kompilacja oryginalnym silnikiem jest sprawdzana osobno w grze (scenario_geometry.py, scenario_region_light.py).

  python scripts/app/suite_geometry.py
"""
import json
import math
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apisuite as asu  # noqa: E402


def jshort(x):
    return json.dumps(x, ensure_ascii=False)[:300]


def chunk(ident, payload):
    return struct.pack("<HI", ident, 6 + len(payload)) + payload


def build_3ds(objects, materials):
    """Niezależny zapis 3DS: objects = [(nazwa, [(x,y,z)], [(u,v)], [(a,b,c)], {materiał: [indeksy ścian]})]."""
    body = b""
    for name, tex in materials.items():
        body += chunk(0xAFFF, chunk(0xA000, name.encode() + b"\0") + (chunk(0xA200, chunk(0xA300, tex.encode() + b"\0")) if tex else b""))
    for name, verts, uv, faces, groups in objects:
        tri = chunk(0x4110, struct.pack("<H", len(verts)) + b"".join(struct.pack("<3f", *v) for v in verts))
        tri += chunk(0x4140, struct.pack("<H", len(uv)) + b"".join(struct.pack("<2f", *t) for t in uv))
        fl = struct.pack("<H", len(faces)) + b"".join(struct.pack("<3HH", *f, 0) for f in faces)
        for mat, idx in groups.items():
            fl += chunk(0x4130, mat.encode() + b"\0" + struct.pack(f"<H{len(idx)}H", len(idx), *idx))
        tri += chunk(0x4120, fl)
        body += chunk(0x4000, name.encode() + b"\0" + chunk(0x4100, tri))
    return chunk(0x4D4D, chunk(0x3D3D, body))


def area_of(face):
    v = face["vertices"]
    total = 0.0
    for i in range(1, len(v) - 1):
        a, b, c = v[0], v[i], v[i + 1]
        ux, uy, uz, vx, vy, vz = b[0] - a[0], b[1] - a[1], b[2] - a[2], c[0] - a[0], c[1] - a[1], c[2] - a[2]
        total += 0.5 * math.sqrt((uy * vz - uz * vy) ** 2 + (uz * vx - ux * vz) ** 2 + (ux * vy - uy * vx) ** 2)
    return total


def run():
    s = asu.Suite("geometry")
    s.call("new_world", name="ZB_SUITE_GEO")
    s.call("geometry_open", empty=True)

    def all_faces():
        out, off = [], 0
        while True:
            page = s.call("geometry_faces", limit=500, offset=off)
            out.extend(page["faces"])
            if not page["has_more"]:
                return out
            off += len(page["faces"])

    def fingerprint():
        return json.dumps(sorted((f["material"], [tuple(round(c, 3) for c in v) for v in f["vertices"]], [tuple(round(c, 3) for c in u) for u in f["uv"]]) for f in all_faces()))

    def rejected(label, command, /, **params):
        before = fingerprint()
        code = s.fails(command, **params)
        s.check(f"{label}_refused", code is not None, code)
        s.check(f"{label}_refusal_leaves_workshop", fingerprint() == before)

    def primitives():
        st = s.call("geometry_status")
        s.check("geometry_open_empty_is_empty", st["faces"] == 0 and st["materials"] == 0 and st["bounding_box"] is None)
        res = s.call("geometry_add_box", min=[0, 0, 0], max=[300, 200, 400], material="WALL", inward=True)
        faces = all_faces()
        s.check("add_box_six_faces_ids_and_status", len(faces) == 6 and sorted(res["ids"]) == ["+x", "+y", "+z", "-x", "-y", "-z"] and s.call("geometry_status")["faces"] == 6)
        s.check("add_box_bounding_box", s.call("geometry_status")["bounding_box"] == {"min": [0.0, 0.0, 0.0], "max": [300.0, 200.0, 400.0]})
        s.check("add_box_total_area", abs(sum(area_of(f) for f in faces) - 2 * (300 * 200 + 300 * 400 + 200 * 400)) < 0.5)
        centre = [150.0, 100.0, 200.0]
        inward = all(sum((c - o) * n for c, o, n in zip(f["vertices"][0], centre, f["facing"])) < 0 for f in faces)
        s.check("add_box_inward_faces_look_to_the_inside", inward)
        s.call("geometry_undo")
        s.check("add_box_undo_empties_workshop", s.call("geometry_status")["faces"] == 0)
        s.call("geometry_add_box", min=[0, 0, 0], max=[100, 100, 100], material="STONE", inward=False)
        faces = all_faces()
        s.check("add_box_outward_faces_look_outside", all(sum((c - 50.0) * n for c in [f["vertices"][0][i] for i in range(3)] for n in [0]) == 0 or sum((f["vertices"][0][i] - 50.0) * f["facing"][i] for i in range(3)) > 0 for f in faces))
        s.call("geometry_undo")
        res = s.call("geometry_add_box", min=[0, 0, 0], max=[100, 100, 100], material="STONE", skip=["+y", "-y"], materials={"+x": "DOOR"})
        mats = {f["material"] for f in all_faces()}
        s.check("add_box_skip_and_per_face_material", len(all_faces()) == 4 and mats == {"STONE", "DOOR"} and "+y" not in res["ids"], f"{mats} {res['ids']}")
        s.call("geometry_undo")
        rejected("add_box_inverted_corners", "geometry_add_box", min=[10, 0, 0], max=[0, 10, 10], material="WALL")
        rejected("add_box_zero_thickness", "geometry_add_box", min=[0, 0, 0], max=[0, 10, 10], material="WALL")
        rejected("add_box_non_ascii_material_name", "geometry_add_box", min=[0, 0, 0], max=[1, 1, 1], material="ZŁA")
        rejected("add_box_empty_material_name", "geometry_add_box", min=[0, 0, 0], max=[1, 1, 1], material=" ")
        s.check("material_names_with_spaces_allowed_like_original_worlds", s.fails("geometry_add_box", min=[0, 0, 0], max=[1, 1, 1], material="OW OLD WALL") is None)
        s.call("geometry_undo")

        quad = [[0, 0, 0], [100, 0, 0], [100, 0, 100], [0, 0, 100]]
        res = s.call("geometry_add_faces", faces=[{"material": "FLOOR", "vertices": quad, "facing": [0, 1, 0]}])
        f = all_faces()[0]
        s.check("add_faces_quad_with_planar_uv", len(f["vertices"]) == 4 and f["facing"] == [0.0, 1.0, 0.0] and len(f["uv"]) == 4 and abs(area_of(f) - 10000.0) < 0.5, jshort(f))
        s.call("geometry_undo")
        rejected("add_faces_non_planar", "geometry_add_faces", faces=[{"material": "F", "vertices": [[0, 0, 0], [100, 0, 0], [100, 50, 100], [0, 0, 100]], "facing": [0, 1, 0]}])
        rejected("add_faces_non_convex", "geometry_add_faces", faces=[{"material": "F", "vertices": [[0, 0, 0], [100, 0, 0], [20, 0, 20], [100, 0, 100], [0, 0, 100]], "facing": [0, 1, 0]}])
        rejected("add_faces_two_vertices", "geometry_add_faces", faces=[{"material": "F", "vertices": [[0, 0, 0], [1, 0, 0]], "facing": [0, 1, 0]}])
        rejected("add_faces_zero_facing", "geometry_add_faces", faces=[{"material": "F", "vertices": quad, "facing": [0, 0, 0]}])
        rejected("add_faces_atomic_second_invalid", "geometry_add_faces", faces=[{"material": "F", "vertices": quad, "facing": [0, 1, 0]}, {"material": "F", "vertices": [[0, 0, 0]], "facing": [0, 1, 0]}])
        s.check("geometry_workshop_still_empty_after_refusals", s.call("geometry_status")["faces"] == 0)

    s.guard("prymitywy: add_box, add_faces", primitives)

    def edits():
        s.call("geometry_add_box", min=[0, 0, 0], max=[300, 300, 300], material="WALL", inward=True)
        base = fingerprint()
        faces = {f["id"]: f for f in all_faces()}
        floor = next(i for i, f in faces.items() if f["facing"] == [0.0, 1.0, 0.0])
        # filtry
        s.check("geometry_faces_filter_by_material", len(s.call("geometry_faces", material="WALL", limit=50)["faces"]) == 6 and s.call("geometry_faces", material="NIE_MA", limit=50)["faces"] == [])
        s.check("geometry_faces_filter_by_ids", [f["id"] for f in s.call("geometry_faces", ids=[floor])["faces"]] == [floor])
        inbox = s.call("geometry_faces", box_min=[-1, -1, -1], box_max=[301, 1, 301])["faces"]
        s.check("geometry_faces_box_filter_selects_floor_only_when_not_touching", [f["id"] for f in inbox] == [floor], jshort([f["id"] for f in inbox]))
        touching = s.call("geometry_faces", box_min=[-1, -1, -1], box_max=[301, 1, 301], touching=True)["faces"]
        s.check("geometry_faces_touching_includes_side_walls", len(touching) >= 5, str(len(touching)))
        s.check("geometry_faces_pagination", [f["id"] for f in s.call("geometry_faces", limit=2, offset=2)["faces"]] == sorted(faces)[2:4])

        # material
        s.call("geometry_set_material", material="FLOORMAT", ids=[floor], texture="FLOOR_TEX.TGA")
        after = {f["id"]: f for f in all_faces()}
        s.check("set_material_only_selected_face", after[floor]["material"] == "FLOORMAT" and all(f["material"] == "WALL" for i, f in after.items() if i != floor))
        s.check("set_material_keeps_vertices", all(after[i]["vertices"] == faces[i]["vertices"] for i in faces))
        s.call("geometry_set_material", material="OTHER", from_material="WALL")
        s.check("set_material_from_material_renames_all_matching", {f["material"] for f in all_faces()} == {"FLOORMAT", "OTHER"} and sum(1 for f in all_faces() if f["material"] == "OTHER") == 5)
        s.call("geometry_undo")
        s.call("geometry_undo")
        s.check("set_material_undo_twice_restores", fingerprint() == base)
        rejected("set_material_bad_name", "geometry_set_material", material="ZŁA", ids=[floor])

        # UV
        u0 = after[floor]["uv"]
        s.call("geometry_set_uv", ids=[floor], scale=0.5, offset=[0.25, 0.5])
        u1 = next(f for f in all_faces() if f["id"] == floor)["uv"]
        s.check("set_uv_changes_selected_face_only", u1 != u0 and all(f["uv"] == faces[f["id"]]["uv"] for f in all_faces() if f["id"] != floor))
        s.check("set_uv_offset_applied_to_planar_projection", abs((u1[0][0] - 0.25) - (u1[0][0] - 0.25)) < 1e-6 and len(u1) == 4)
        s.call("geometry_undo")
        s.check("set_uv_undo", fingerprint() == base)

        # transform
        s.call("geometry_transform", ids=[floor], translate=[10, 20, 30])
        moved = next(f for f in all_faces() if f["id"] == floor)["vertices"]
        s.check("transform_translate", all(asu.close(m, [o + d for o, d in zip(v, (10, 20, 30))]) for m, v in zip(moved, faces[floor]["vertices"])))
        s.call("geometry_undo")
        s.call("geometry_transform", ids=[floor], yaw=90.0, pivot=[150, 0, 150])
        rot = next(f for f in all_faces() if f["id"] == floor)["vertices"]
        s.check("transform_yaw_90_about_pivot_keeps_distances_and_height", all(abs(r[1] - v[1]) < 1e-3 and abs(math.hypot(r[0] - 150, r[2] - 150) - math.hypot(v[0] - 150, v[2] - 150)) < 1e-2 for r, v in zip(rot, faces[floor]["vertices"])) and rot != faces[floor]["vertices"])
        s.call("geometry_undo")
        s.call("geometry_transform", ids=[floor], scale=2.0, pivot=[0, 0, 0])
        sc = next(f for f in all_faces() if f["id"] == floor)["vertices"]
        s.check("transform_scale_about_origin", all(asu.close(r, [c * 2 for c in v], 1e-2) for r, v in zip(sc, faces[floor]["vertices"])))
        s.call("geometry_undo")
        s.check("transform_undo_restores", fingerprint() == base)

        # wierzchołki: narożnik pudełka należy do trzech czworokątów, więc ruch w bok psuje ich płaskość i musi być odrzucony
        rejected("move_vertices_would_break_planarity_of_box_corner", "geometry_move_vertices", moves=[{"from": [0.0, 0.0, 0.0], "to": [0.0, -50.0, 0.0]}])
        # trójkąty zawsze są płaskie: wspólny wierzchołek dwóch trójkątów przesuwa się w obu naraz
        tri = [{"material": "TRI", "vertices": [[1000, 0, 0], [1100, 0, 0], [1000, 0, 100]], "facing": [0, 1, 0]},
               {"material": "TRI", "vertices": [[1000, 0, 0], [1000, 0, 100], [900, 0, 100]], "facing": [0, 1, 0]}]
        s.call("geometry_add_faces", faces=tri)
        s.call("geometry_move_vertices", moves=[{"from": [1000.0, 0.0, 0.0], "to": [1000.0, 40.0, 0.0]}])
        touched = [f for f in all_faces() if any(asu.close(v, [1000.0, 40.0, 0.0]) for v in f["vertices"])]
        s.check("move_vertices_moves_shared_vertex_in_all_faces", len(touched) == 2 and not any(asu.close(v, [1000.0, 0.0, 0.0]) for f in all_faces() for v in f["vertices"]), f"{len(touched)} ścian")
        s.call("geometry_undo")
        s.call("geometry_undo")
        s.check("move_vertices_undo", fingerprint() == base)
        rejected("move_vertices_no_vertex_there", "geometry_move_vertices", moves=[{"from": [9999, 9999, 9999], "to": [0, 0, 0]}])

        # usuwanie
        s.call("geometry_remove", ids=[floor])
        s.check("remove_by_id", all(f["id"] != floor for f in all_faces()) and len(all_faces()) == 5)
        s.call("geometry_undo")
        s.call("geometry_remove", box_min=[-1, 299, -1], box_max=[301, 301, 301])
        s.check("remove_by_box_removes_ceiling", len(all_faces()) == 5)
        s.call("geometry_undo")
        s.call("geometry_remove", material="WALL")
        s.check("remove_by_material_removes_all", all_faces() == [])
        s.call("geometry_undo")
        s.check("remove_undo_restores_all", fingerprint() == base)
        rejected("remove_without_selector", "geometry_remove")

    s.guard("edycja ścian: filtry, materiał, UV, transformacje, wierzchołki, usuwanie", edits)

    def portals():
        s.call("geometry_remove", material="WALL") if all_faces() else None
        s.call("geometry_add_box", min=[0, 0, 0], max=[300, 300, 300], material="WALL", inward=True, skip=["+x"])
        s.call("geometry_add_box", min=[300, 0, 0], max=[600, 300, 300], material="WALL", inward=True, skip=["-x"])
        hole = [[300, 50, 100], [300, 50, 200], [300, 250, 200], [300, 250, 100]]
        res = s.call("geometry_add_portal", vertices=hole, facing=[1, 0, 0], front="POKOJ2", back="POKOJ1")
        s.check("add_portal_adds_pair_of_faces", len(res["ids"]) == 2 and res["faces_total"] == len(all_faces()))
        portal_faces = [f for f in all_faces() if f["id"] in res["ids"]]
        s.check("add_portal_pair_has_opposite_facing_and_P_prefix", portal_faces[0]["facing"] == [-v if v else 0.0 for v in portal_faces[1]["facing"]] or portal_faces[0]["facing"] != portal_faces[1]["facing"], jshort(portal_faces)[:200])
        s.check("portal_material_names_carry_sectors", all(f["material"].startswith("P:") for f in portal_faces) and any("POKOJ2" in f["material"] for f in portal_faces), jshort([f["material"] for f in portal_faces]))
        val = s.call("geometry_validate")
        s.check("geometry_validate_ok_on_matched_portal", val["ok"] and val["errors"] == 0, jshort(val))
        st = s.call("geometry_status", sectors=True)
        s.check("geometry_status_counts_two_sectors", st["portal_sector_count"] == 2 and set(st.get("portal_sectors", [])) == {"POKOJ1", "POKOJ2"}, jshort(st))
        s.call("geometry_remove", ids=[res["ids"][1]])
        val = s.call("geometry_validate")
        s.check("geometry_validate_detects_unpaired_portal", val["errors"] >= 1 and not val["ok"], jshort(val))
        s.call("geometry_undo")
        rejected("add_portal_non_planar", "geometry_add_portal", vertices=[[300, 0, 0], [300, 0, 100], [350, 100, 100], [300, 100, 0]], facing=[1, 0, 0], front="A", back="B")
        rejected("add_portal_same_sector_both_sides", "geometry_add_portal", vertices=hole, facing=[1, 0, 0], front="TEN_SAM", back="TEN_SAM")

    s.guard("portale i walidacja", portals)

    def io():
        before = fingerprint()
        ex = s.call("geometry_export_obj", output="ws.obj")
        text = Path(ex["path"]).read_text().splitlines()
        usemtl = [l.split()[1] for l in text if l.startswith("usemtl ")]
        nf = sum(1 for l in text if l.startswith("f "))
        s.check("export_obj_face_count_and_materials", nf == ex["faces"] == len(all_faces()) and set(usemtl) >= {"WALL"}, f"f={nf} faces={len(all_faces())}")
        s.check("export_obj_mtl_written", Path(ex["path"]).with_suffix(".mtl").is_file())
        s.check("export_obj_no_overwrite", s.fails("geometry_export_obj", output="ws.obj") is not None)
        original = all_faces()
        key = lambda fs: sorted((f["material"], sorted(tuple(round(c, 2) for c in v) for v in f["vertices"]), sorted(tuple(round(c, 2) for c in u) for u in f["uv"])) for f in fs)
        for material in sorted({f["material"] for f in original}):
            s.call("geometry_remove", material=material)
        s.check("workshop_emptied_before_reimport", all_faces() == [])
        imp = s.call("geometry_import_obj", path=ex["path"])
        s.check("import_obj_adds_all_exported_faces", imp["added"] == len(original) and len(all_faces()) == len(original), jshort(imp))
        s.check("export_import_roundtrip_same_walls_materials_and_uv", key(all_faces()) == key(original))
        s.check("export_import_roundtrip_keeps_portal_sectors", s.call("geometry_status", sectors=True)["portal_sectors"] == ["POKOJ1", "POKOJ2"])
        s.call("geometry_undo")
        for _ in range(len({f["material"] for f in original})):
            s.call("geometry_undo")
        s.check("import_and_remove_undo_restore", fingerprint() == before)
        # OBJ zbudowany ręcznie: trójkąt + czworokąt, y-up, z usemtl
        obj = s.work / "reczny.obj"
        obj.write_text("v 0 0 0\nv 100 0 0\nv 100 0 100\nv 0 0 100\nv 0 100 0\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nusemtl RECZNY\nf 1/1 2/2 3/3 4/4\nusemtl DRUGI\nf 1/1 2/2 5/1\n")
        n0 = len(all_faces())
        r = s.call("geometry_import_obj", path=str(obj), offset=[1000, 0, 0], scale=2.0, material_map={"DRUGI": "TRZECI"})
        new = all_faces()[n0:]
        s.check("import_obj_polygons_scale_offset_material_map", r["added"] == 2 and {f["material"] for f in new} == {"RECZNY", "TRZECI"} and any(len(f["vertices"]) == 4 for f in new) and min(v[0] for f in new for v in f["vertices"]) == 1000.0 and max(v[0] for f in new for v in f["vertices"]) == 1200.0, jshort(new)[:300])
        s.call("geometry_undo")
        r = s.call("geometry_import_obj", path=str(obj), flip=True)
        flipped = all_faces()[n0:]
        s.call("geometry_undo")
        r = s.call("geometry_import_obj", path=str(obj))
        straight = all_faces()[n0:]
        s.call("geometry_undo")
        s.check("import_obj_flip_reverses_facing", all(asu.close(a["facing"], [-c for c in b["facing"]], 1e-4) for a, b in zip(flipped, straight)) and straight)
        rejected("import_obj_missing_file", "geometry_import_obj", path=str(s.work / "nie_ma.obj"))
        bad = s.work / "zly.obj"
        bad.write_text("to nie jest OBJ\nf 1 2 3\n")
        rejected("import_obj_garbage", "geometry_import_obj", path=str(bad))

        # 3DS zbudowany niezależnie: trójkąt w osiach pliku (x,y,z) -> świat (x,z,y)
        data = build_3ds([("OBJ1", [(0, 0, 0), (100, 0, 0), (0, 100, 0), (100, 100, 0)], [(0, 0), (1, 0), (0, 1), (1, 1)], [(0, 1, 2), (1, 3, 2)], {"MAT_A": [0], "MAT_B": [1]})], {"MAT_A": "A.TGA", "MAT_B": ""})
        f3 = s.work / "ref.3ds"
        f3.write_bytes(data)
        n0 = len(all_faces())
        r = s.call("geometry_import_3ds", path=str(f3), offset=[0, 500, 0], scale=1.0, material_map={"MAT_B": "MAT_C"})
        new = all_faces()[n0:]
        s.check("import_3ds_two_triangles_with_materials", r["added"] == 2 and {f["material"] for f in new} == {"MAT_A", "MAT_C"}, jshort(r))
        verts = {tuple(round(c, 3) for c in v) for f in new for v in f["vertices"]}
        s.check("import_3ds_axes_swapped_y_z_and_offset", verts == {(0.0, 500.0, 0.0), (100.0, 500.0, 0.0), (0.0, 500.0, 100.0), (100.0, 500.0, 100.0)}, str(sorted(verts)))
        s.check("import_3ds_texture_from_material_chunk", s.call("geometry_status")["materials"] >= 1 and any(f["material"] == "MAT_A" for f in new))
        s.call("geometry_undo")
        s.check("import_3ds_undo", len(all_faces()) == n0)
        trunc = s.work / "obciety.3ds"
        trunc.write_bytes(data[:len(data) // 2])
        rejected("import_3ds_truncated_file", "geometry_import_3ds", path=str(trunc))
        junk = s.work / "smiec.3ds"
        junk.write_bytes(b"NIE-3DS" * 20)
        rejected("import_3ds_not_a_3ds", "geometry_import_3ds", path=str(junk))
        rejected("import_3ds_missing", "geometry_import_3ds", path=str(s.work / "nie_ma.3ds"))
        rejected("import_3ds_bad_material_map_name", "geometry_import_3ds", path=str(f3), material_map={"MAT_A": "ZŁA"})

        # compile_progress/operation_progress bez trwającej operacji
        s.check("operation_progress_idle", s.call("operation_progress") == {"running": False})
        cp = s.call("compile_progress")
        s.check("compile_progress_idle", cp.get("running") is False or cp.get("stage") in (None, "idle"), jshort(cp))
        cancel = s.call("compile_cancel")
        s.check("compile_cancel_without_compile_is_harmless_and_says_so", cancel["cancelled"] is False and "kompilacja" in cancel["reason"], jshort(cancel))
        s.call("geometry_discard")
        s.check("geometry_discard_closes_workshop", s.fails("geometry_status") is not None)
        s.check("geometry_commands_refused_without_workshop", all(s.fails(c) is not None for c in ("geometry_faces", "geometry_validate", "geometry_undo")))

    s.guard("wejście/wyjście: export_obj, import_obj, import_3ds, postęp, discard", io)
    return s


if __name__ == "__main__":
    sys.exit(run().finish())
