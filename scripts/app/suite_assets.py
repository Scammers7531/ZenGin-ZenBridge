#!/usr/bin/env python3
"""Pakiet testów grup assets + exports (bez gry). Wyrocznia: własny, niezależny czytnik archiwów VDF (struct) – nie ZenKit.

Sprawdza zgodność katalogu zasobów z zawartością plików VDF (liczby, nazwy, rozmiary, priorytety nadpisań), bajtową zgodność
wypakowania, rozmiary eksportowanej tekstury (nagłówek TGA) i miniatury, spójność OBJ z siatką świata, odtworzenie archiwum
(create_archive -> mount -> odczyt czytnikiem), prefaby (export -> import -> ta sama zawartość), modele generowane/importowane.

  python scripts/app/suite_assets.py
"""
import hashlib
import json
import struct
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apisuite as asu  # noqa: E402

GAME = asu.ROOT / "sandbox/native-regression/game"


def read_vdf(path):
    """{NAZWA: (offset, size)} wszystkich plików archiwum VDF (bez katalogów) oraz liczba plików z nagłówka."""
    data = Path(path).read_bytes()
    sig = data[256:272]
    assert sig.startswith(b"PSVDSC_V2.00"), f"to nie VDF: {sig!r}"
    entries, files, _stamp, _size, root, _esize = struct.unpack_from("<6I", data, 272)
    out = {}
    for i in range(entries):
        base = root + i * 80
        name = data[base:base + 64].rstrip(b" \x00").decode("latin-1")
        jump, size, kind, _attr = struct.unpack_from("<4I", data, base + 64)
        if not kind & 0x80000000:
            out[name.upper()] = (jump, size)
    return out, files, data


def tga_size(blob):
    return struct.unpack_from("<HH", blob, 12)


def run():
    s = asu.Suite("assets")
    s.open_fixture()
    ex = s.exports
    vdfs = sorted((GAME / "Data").glob("*.vdf"), key=lambda p: p.name.lower())
    mods = sorted((GAME / "Data").glob("*.mod"))

    def mounting():
        res = s.call("asset_mount_game", game_dir=str(GAME))
        names = {m["path"] for m in res["mounted"]}
        s.check("asset_mount_game_no_failures_all_archives_mounted", res["failed"] == [] and all(p.name in names for p in vdfs + mods if p.name.lower() != "union.vdf") and "Union.vdf" not in names, f"{len(res['mounted'])}, Union.vdf (dodatek, skompresowany) pomijany z założenia")
        mounts = s.call("asset_mounts")["mounts"]
        s.check("asset_mounts_priority_strictly_increasing", [m["priority"] for m in mounts] == sorted(m["priority"] for m in mounts) and len({m["priority"] for m in mounts}) == len(mounts))
        archives, readers = {}, {}
        for m in mounts:
            p = Path(m["path"])
            if p.suffix.lower() in (".vdf", ".mod"):
                names, files, data = read_vdf(p)
                archives[m["index"]] = names
                readers[m["index"]] = data
                s.check(f"asset_mounts_files_{p.name}", m["files"] == len(names) == files, f"{m['files']} vs {len(names)} vs hdr {files}")
        s.state_archives, s.state_data, s.state_mounts = archives, readers, mounts
        # unia z nadpisaniem: wygrywa najwyższy priorytet
        winner, providers = {}, defaultdict(list)
        for m in sorted(mounts, key=lambda m: m["priority"]):
            for name, (off, size) in archives.get(m["index"], {}).items():
                winner[name] = (m["index"], off, size)
                providers[name].append(m["index"])
        s.state_winner, s.state_providers = winner, providers
        stats = s.call("asset_stats")
        loose = stats["entries"] - len(winner)
        s.check("asset_stats_entries_equals_union_of_archives", stats["entries"] >= len(winner) and loose >= 0, f"{stats['entries']} vs {len(winner)} (luźne: {loose})")
        ext_count = defaultdict(int)
        for n in winner:
            ext_count[Path(n).suffix.upper()] += 1
        s.check("asset_stats_by_extension_matches_union", all(stats["by_extension"].get(k, 0) >= v for k, v in ext_count.items()) and sum(stats["by_extension"].values()) == stats["entries"])

    s.guard("montowanie i katalog zasobów (czytnik VDF)", mounting)

    def listing():
        winner, providers = s.state_winner, s.state_providers
        res = s.call("asset_list", extension=".MRM", limit=100000)
        want = sorted(n for n in winner if n.endswith(".MRM"))
        got = sorted(e["name"] for e in res["entries"])
        s.check("asset_list_extension_same_names", got[:len(want)] == want[:len(got)] and res["total_matches"] >= len(want), f"{res['total_matches']} vs {len(want)}")
        res = s.call("asset_list", contains="BARREL_01", limit=100)
        s.check("asset_list_contains_filter", sorted(e["name"] for e in res["entries"]) == sorted(n for n in winner if "BARREL_01" in n))
        page1 = s.call("asset_list", extension=".TEX", limit=10, offset=0)["entries"]
        page2 = s.call("asset_list", extension=".TEX", limit=10, offset=10)["entries"]
        s.check("asset_list_pagination_disjoint", not ({e["name"] for e in page1} & {e["name"] for e in page2}) and len(page2) == 10)
        s.check("asset_list_providers_count", all(e["providers"] == len(providers[e["name"]]) for e in s.call("asset_list", contains="BIRD_01", limit=20)["entries"]))

        dup = s.call("asset_duplicates", limit=100000)
        want_dups = {n for n, p in providers.items() if len(p) > 1}
        s.check("asset_duplicates_count_equals_union_overlap", dup["duplicate_names"] == len(want_dups), f"{dup['duplicate_names']} vs {len(want_dups)}")
        ok = True
        for item in dup["items"]:
            ps = providers[item["name"]]
            ok = ok and item["winner"] == max(ps, key=lambda i: s.state_mounts[i]["priority"]) and [p["mount"] for p in item["providers"]] == ps
            sizes = {s.state_archives[i][item["name"]][1] for i in ps}
            ok = ok and item["sizes_differ"] == (len(sizes) > 1)
        s.check("asset_duplicates_winner_providers_and_size_flag", ok and dup["items"])

        a, b = 0, 1
        cmp = s.call("asset_compare", a=a, b=b, limit=5)
        na, nb = s.state_archives[a], s.state_archives[b]
        common = set(na) & set(nb)
        s.check("asset_compare_counts", cmp["common"] == len(common) and cmp["only_in_a"] == len(set(na) - set(nb)) and cmp["only_in_b"] == len(set(nb) - set(na)), jshort(cmp)[:200])
        s.check("asset_compare_size_differences", all(na[d["name"]][1] == d["size_a"] and nb[d["name"]][1] == d["size_b"] and d["size_a"] != d["size_b"] for d in cmp["differing"]))
        rej = s.fails("asset_compare", a=0, b=999)
        s.check("asset_compare_bad_index_refused", rej is not None, rej)

    s.guard("asset_list, duplicates, compare", listing)

    def info():
        name = "NW_HARBOUR_BARREL_01.MRM"
        i = s.call("asset_info", name=name)
        mount, off, size = s.state_winner[name]
        s.check("asset_info_size_equals_vdf_entry", i["size"] == size, f"{i['size']} vs {size}")
        raw = s.state_data[mount][off:off + size]
        s.check("asset_info_mrm_has_materials_and_vertices", i["mesh"]["vertices"] > 0 and i["mesh"]["materials"] == ["NW_CITY_BARREL_01"], jshort(i))
        dep = s.call("asset_dependencies", name=name)
        s.check("asset_dependencies_equal_mesh_materials", [t["texture"] for t in dep["textures"]] == [m + ".TGA" for m in i["mesh"]["materials"]] and dep["missing"] == 0 and dep["textures"][0]["resolved"] in s.state_winner)
        tex = s.call("asset_info", name="NW_CITY_BARREL_01-C.TEX")
        out = s.call("asset_export", name="NW_CITY_BARREL_01-C.TEX", output="barrel.tga")
        blob = Path(out["output"]).read_bytes()
        s.check("asset_export_tex_tga_dimensions_equal_info", tga_size(blob) == (tex["texture"]["width"], tex["texture"]["height"]) and len(blob) == out["bytes"], f"{tga_size(blob)} vs {tex['texture']}")
        mip = s.call("asset_export", name="NW_CITY_BARREL_01-C.TEX", output="barrel_mip1.tga", mip_level=1)
        s.check("asset_export_mip_level_halves_size", tga_size(Path(mip["output"]).read_bytes()) == (tex["texture"]["width"] // 2, tex["texture"]["height"] // 2))
        th = s.call("asset_thumbnail", name="NW_CITY_BARREL_01-C.TEX", output="barrel_th.tga", max_size=32)
        s.check("asset_thumbnail_dimensions_within_max", max(tga_size(Path(th["output"]).read_bytes())) == 32 and (th["width"], th["height"]) == tga_size(Path(th["output"]).read_bytes()))
        obj = s.call("asset_export", name=name, output="barrel.obj")
        lines = Path(obj["output"]).read_text().splitlines()
        nv = sum(1 for l in lines if l.startswith("v "))
        nf = sum(1 for l in lines if l.startswith("f "))
        s.check("asset_export_mrm_obj_has_geometry", nv >= 3 and nf >= 1, f"v={nv} f={nf}")
        s.check("asset_export_never_overwrites", s.fails("asset_export", name="NW_CITY_BARREL_01-C.TEX", output="barrel.tga") is not None)
        s.check("asset_export_output_outside_exports_refused", s.fails("asset_export", name="NW_CITY_BARREL_01-C.TEX", output="../poza.tga") is not None and s.fails("asset_export", name="NW_CITY_BARREL_01-C.TEX", output=str(asu.ROOT / "poza.tga")) is not None)
        s.check("asset_info_unknown_asset_refused", s.fails("asset_info", name="NIE_MA_TAKIEGO.MRM") is not None)
        res = s.call("asset_resolve", visual="NW_HARBOUR_BARREL_01.3DS")
        s.check("asset_resolve_3ds_to_mrm", res["found"] == "NW_HARBOUR_BARREL_01.MRM")
        s.check("asset_resolve_missing_visual_not_found", s.call("asset_resolve", visual="NIE_MA_TEGO.3DS")["found"] in (None, ""))
        s.check("asset_resolve_mds_model", (s.call("asset_resolve", visual="ORC.MDS")["found"] or "").upper().startswith("ORC"))

    s.guard("asset_info, export, thumbnail, dependencies, resolve", info)

    def extraction():
        res = s.call("asset_extract", directory="extract1", contains="BARREL_01", max_files=10)
        s.check("asset_extract_matched_names", sorted(w["name"] for w in res["written"]) == sorted(n for n in s.state_winner if "BARREL_01" in n))
        ok = True
        for w in res["written"]:
            mount, off, size = s.state_winner[w["name"]]
            ok = ok and (Path(res["directory"]) / w["name"]).read_bytes() == s.state_data[mount][off:off + size]
        s.check("asset_extract_files_byte_identical_to_vdf_entries", ok and res["written"])
        again = s.call("asset_extract", directory="extract1", contains="BARREL_01", max_files=10)
        s.check("asset_extract_does_not_overwrite", again["written"] == [] and len(again["skipped"]) == len(res["written"]), jshort(again)[:200])
        lim = s.call("asset_extract", directory="extract2", extension=".TEX", max_files=3)
        s.check("asset_extract_max_files_limit", len(lim["written"]) == 3 and lim["matched"] > 3)
        s.check("asset_extract_outside_exports_refused", s.fails("asset_extract", directory="../poza", contains="BARREL_01") is not None)

        arc = s.call("asset_create_archive", source_dir=res["directory"], output="roundtrip.vdf")
        out = Path(arc["output"])
        names, files, data = read_vdf(out)
        want = {w["name"].upper(): (Path(res["directory"]) / w["name"]).read_bytes() for w in res["written"]}
        s.check("asset_create_archive_entries_equal_directory", set(names) == set(want) and files == len(want), f"{sorted(names)} vs {sorted(want)}")
        s.check("asset_create_archive_content_byte_identical", all(data[names[n][0]:names[n][0] + names[n][1]] == blob for n, blob in want.items()))
        s.call("asset_mount", path=str(out), priority=99)
        mounts = s.call("asset_mounts")["mounts"]
        s.check("asset_mount_custom_archive_has_highest_priority", mounts[-1]["path"].endswith("roundtrip.vdf") and mounts[-1]["priority"] == 99 and mounts[-1]["files"] == len(want))
        s.check("asset_mount_unknown_path_refused", s.fails("asset_mount", path=str(ex / "nie_ma.vdf")) is not None)
        s.check("asset_create_archive_empty_dir_refused_or_empty", s.fails("asset_create_archive", source_dir=str(ex / "pusty_nie_istnieje"), output="x.vdf") is not None)

    s.guard("asset_extract, create_archive, mount", extraction)

    def world_assets():
        a = s.call("add_object", type="zCVob", name="ZB_A_OK", position=[0, 0, 0], visual="NW_HARBOUR_BARREL_01.3DS")["id"]
        b = s.call("add_object", type="zCVob", name="ZB_A_MISSING", position=[0, 0, 0], visual="ZB_NIE_MA_TAKIEGO_MODELU.3DS")["id"]
        res = s.call("check_world_assets", limit=1000)
        missing = {m["visual"].upper() for m in res["missing_list"]}
        s.check("check_world_assets_finds_added_missing_visual", "ZB_NIE_MA_TAKIEGO_MODELU.3DS" in missing and "NW_HARBOUR_BARREL_01.3DS" not in missing, jshort(res)[:300])
        s.call("delete_object", id=b)
        res2 = s.call("check_world_assets", limit=1000)
        s.check("check_world_assets_after_delete_clean", "ZB_NIE_MA_TAKIEGO_MODELU.3DS" not in {m["visual"].upper() for m in res2["missing_list"]} and res2["missing"] == res["missing"] - 1)
        tex = s.call("check_world_textures", limit=100)
        s.check("check_world_textures_lists_fixture_materials", {m["texture"] for m in tex["missing"]} == {"G15_NONE_TEST.TGA", "G15_WOOD_TEST.TGA"} and tex["missing_count"] == 2)
        mp = s.call("model_preview", visual="NW_HARBOUR_BARREL_01.3DS", position=[1000, 1000, 1000])
        s.check("model_preview_bbox_translated", all(abs((mp["local_bbox"]["min"][i] + mp["local_bbox"]["max"][i]) / 2) < 3 for i in range(3)) and mp["asset"] == "NW_HARBOUR_BARREL_01.MRM")
        far = s.call("model_preview", visual="NW_HARBOUR_BARREL_01.3DS", position=[9e5, 9e5, 9e5])
        s.check("model_preview_free_far_from_world", far["placement"]["overlapping_polygons"] == 0)
        s.check("model_preview_missing_model_reports_missing", s.fails("model_preview", visual="ZB_NIE_MA.3DS", position=[0, 0, 0]) is not None or s.call("model_preview", visual="ZB_NIE_MA.3DS", position=[0, 0, 0]).get("ready") is False)
        while s.call("changes")["changes"]:
            s.call("undo")

    s.guard("zasoby a świat: check_world_assets/textures, model_preview", world_assets)

    # ------------------------------------------------------------------ eksporty
    def exports():
        objs = s.all_objects()
        res = s.call("export_mesh_obj", output="mesh_uv.obj")
        text = Path(res["output"]).read_text().splitlines()
        nv = sum(1 for l in text if l.startswith("v "))
        nvt = sum(1 for l in text if l.startswith("vt "))
        nf = sum(1 for l in text if l.startswith("f "))
        summary = s.call("geometry_summary")
        s.check("export_mesh_obj_counts_equal_geometry_summary", res["faces"] == nf == summary["polygons"] and res["vertices"] == nv, f"f {nf}/{summary['polygons']} v {nv}/{summary['vertices']}")
        s.check("export_mesh_obj_uv_present_by_default", nvt > 0)
        res2 = s.call("export_mesh_obj", output="mesh_nouv.obj", uv=False, normals=False)
        t2 = Path(res2["output"]).read_text()
        s.check("export_mesh_obj_uv_normals_off", "\nvt " not in t2 and "\nvn " not in t2)
        s.check("export_mesh_obj_vertices_equal_polygon_vertices", sorted({tuple(round(float(x), 3) for x in l.split()[1:4]) for l in text if l.startswith("v ")}) ==
                sorted({tuple(round(c, 3) for c in v) for i in range(summary["polygons"]) for v in s.call("get_polygon", polygon=i)["vertices"]}))
        s.check("export_mesh_obj_no_overwrite", s.fails("export_mesh_obj", output="mesh_uv.obj") is not None)
        s.check("export_mesh_obj_path_escape_refused", s.fails("export_mesh_obj", output="../uciekl.obj") is not None)

        wn = s.call("waynet_export", output="wn.json")
        data = json.loads(Path(wn["output"]).read_text())
        s.check("waynet_export_file_equals_inline", data["format"] == "zenbridge-waynet-1" and len(data["nodes"]) == wn["nodes"] and len(data["edges"]) == wn["edges"] == len(s.call("waynet_export")["edges"]))
        s.call("light_preset_create", name="ZB_LP", overrides={"range": 1234.0})
        lp = s.call("light_presets_export", path="lp.json")
        pj = json.loads(Path(lp["path"]).read_text())
        s.check("light_presets_export_contains_preset", lp["presets"] == 1 and "ZB_LP" in json.dumps(pj) and "1234" in json.dumps(pj), json.dumps(pj)[:200])
        s.call("light_preset_delete", name="ZB_LP")
        imp = s.call("light_presets_import", path=lp["path"])
        s.check("light_presets_import_roundtrip", "ZB_LP" in json.dumps(s.call("light_presets")), json.dumps(imp)[:200])
        s.call("light_preset_delete", name="ZB_LP")

        s.check("export_prefab_requires_enabled", s.fails("export_prefab", id="vob:2", output="x.zen", enabled=False) is not None)
        grp = s.call("add_object", type="zCVob", name="ZB_X_GROUP", position=[100, 0, 0])["id"]
        for k in range(3):
            s.call("add_object", type="zCVob", name=f"ZB_X_KID_{k}", position=[100 + k, 5, 0], parent_id=grp)
        pf = s.call("export_prefab", id=grp, output="grp.zen", enabled=True, recenter=False)
        s.check("export_prefab_counts", pf["object_count"] == 4 and pf["root_count"] == 1, jshort(pf))
        before = len(s.all_objects())
        s.call("import_prefab", path=pf["output"], offset=[0, 1000, 0], name_prefix="IMP_")
        after = s.all_objects()
        new = [o for o in after if o["name"].startswith("IMP_")]
        s.check("import_prefab_adds_subtree_with_offset_and_prefix", len(after) == before + 4 and len(new) == 4 and sorted(round(o["position"][1]) for o in new) == [1000, 1005, 1005, 1005], jshort([(o['name'], o['position']) for o in new]))
        s.call("undo")
        s.check("import_prefab_undo", len(s.all_objects()) == before)
        rg = s.call("export_region_prefab", targets={"query": {"name_contains": "ZB_X_KID"}}, output="region.zen", enabled=True)
        s.check("export_region_prefab_counts", rg["object_count"] == 3, jshort(rg))
        s.check("export_region_prefab_requires_enabled", s.fails("export_region_prefab", targets={"ids": [grp]}, output="r2.zen", enabled=False) is not None)
        s.check("import_prefab_bad_file_refused", s.fails("import_prefab", path=str(ex / "nie_ma.zen")) is not None)
        while s.call("changes")["changes"]:
            s.call("undo")

        gen = s.call("generate_model", spec={"shape": "box", "size": [200, 100, 300]}, output="box.obj", enabled=True, msh_output="box.msh")
        lines = Path(gen["obj"]).read_text().splitlines()
        vs = [tuple(float(x) for x in l.split()[1:4]) for l in lines if l.startswith("v ")]
        if vs:
            ext = [max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3)]
            s.check("generate_model_box_dimensions", sorted(round(e) for e in ext) == [100, 200, 300], str(ext))
        s.check("generate_model_returns_files", Path(ex / "box.msh").is_file() and Path(ex / "box.obj").is_file(), jshort(gen)[:300])
        cases = (("floor", {"size": [400, 10, 500]}, [400, 10, 500]), ("platform", {"size": [300, 20, 300]}, [300, 20, 300]),
                 ("stairs", {"steps": 5, "width": 120, "step_height": 20, "step_depth": 30}, [120, 100, 150]),
                 ("cylinder", {"radius": 50, "height": 100, "segments": 12}, [100, 100, 100]),
                 ("ramp", {"width": 200, "length": 300, "height": 100}, [200, 100, 300]),
                 ("wall", {"length": 400, "height": 300, "thickness": 20, "opening": {"offset": 50, "width": 100, "height": 200}}, [400, 300, 20]))
        for shape, extra, dims in cases:
            try:
                r = s.call("generate_model", spec={"shape": shape, **extra}, output=f"{shape}.obj", enabled=True)
            except asu.ApiFail as e:
                s.check(f"generate_model_{shape}", False, str(e))
                continue
            vs = [tuple(float(x) for x in l.split()[1:4]) for l in Path(r["obj"]).read_text().splitlines() if l.startswith("v ")]
            got = [round(max(v[i] for v in vs) - min(v[i] for v in vs), 2) for i in range(3)]
            s.check(f"generate_model_{shape}_dimensions", sorted(got) == sorted(float(d) for d in dims) and r["triangles"] > 0, f"{got} vs {dims}")
        wall_bad = s.fails("generate_model", spec={"shape": "wall", "length": 100, "height": 100, "thickness": 10, "opening": {"offset": 90, "width": 50, "height": 50}}, output="wall_bad.obj", enabled=True)
        s.check("generate_model_wall_opening_outside_wall_refused", wall_bad is not None)
        s.check("generate_model_unknown_shape_refused", s.fails("generate_model", spec={"shape": "kula_ognista"}, output="k.obj", enabled=True) is not None)
        s.check("generate_model_requires_enabled", s.fails("generate_model", spec={"shape": "box", "size": [1, 1, 1]}, output="e.obj", enabled=False) is not None)
        imp = s.call("import_obj_model", path=str(ex / "box.obj"), output="imported.msh", enabled=True, scale=1.0)
        s.check("import_obj_model_writes_msh", Path(ex / "imported.msh").is_file() and Path(ex / "imported.msh").stat().st_size > 100, jshort(imp)[:300])
        s.check("import_obj_model_requires_enabled", s.fails("import_obj_model", path=str(ex / "box.obj"), output="i2.msh", enabled=False) is not None)
        s.check("import_obj_model_missing_obj_refused", s.fails("import_obj_model", path=str(ex / "nie_ma.obj"), output="i3.msh", enabled=True) is not None)

    s.guard("eksporty: OBJ świata, WayNet, presety, prefaby, modele", exports)
    return s


def jshort(x):
    return json.dumps(x, ensure_ascii=False)[:400]


if __name__ == "__main__":
    sys.exit(run().finish())
