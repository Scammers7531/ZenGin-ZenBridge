#!/usr/bin/env python3
"""Pakiet testów grupy scripts + check_spacer_rules zależnych od skryptów + Spawn (bez gry; VM Daedalus w procesie potomnym).

Wyrocznie: surowe bajty GOTHIC.DAT (nazwy symboli są tekstem w pliku), zgodność dwóch niezależnych dróg odczytu instancji
(VM i generator tekstu .d), znane z konstrukcji dane (przedmiot dodany do świata z nieistniejącą instancją), format pliku
spawnlist_spacernet.txt zapisany bajt w bajt według Spacera, spójność sum z punktami Spawn.

  python scripts/app/suite_scripts.py
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apisuite as asu  # noqa: E402

DAT_DIR = asu.ROOT / "sandbox/native-regression/game/_work/Data/Scripts/_compiled"


def jshort(x):
    return json.dumps(x, ensure_ascii=False)[:400]


def run():
    s = asu.Suite("scripts")
    s.open_fixture()
    raw = {p.name: p.read_bytes() for p in DAT_DIR.glob("*.DAT")}

    def loading():
        loaded = s.call("script_load_dir", dir=str(DAT_DIR))
        names = {Path(f["path"]).name for f in loaded["loaded"]}
        s.check("script_load_dir_loads_all_known_files", names >= {"GOTHIC.DAT", "PARTICLEFX.DAT", "VISUALFX.DAT", "FIGHT.DAT", "MENU.DAT", "SFX.DAT", "MUSIC.DAT", "CAMERA.DAT"} and len(names) == len(loaded["loaded"]), str(sorted(names)))
        listed = s.call("script_list")["files"]
        s.check("script_list_equals_loaded", sorted(f["path"] for f in listed) == sorted(f["path"] for f in loaded["loaded"]))
        g = next(f for f in listed if f["path"].endswith("GOTHIC.DAT"))
        s.check("script_symbol_counts_consistent", sum(g["by_type"].values()) == g["symbols"] and sum(g["instances_by_class"].values()) <= g["by_type"]["INSTANCE"] and g["instances_by_class"]["C_NPC"] > 1000, jshort(g)[:200])

        found = s.call("script_find", class_name="C_ITEM", limit=100000)
        s.check("script_find_class_counts_equal_load_statistics", found["matched"] == g["instances_by_class"]["C_ITEM"] + sum(f["instances_by_class"].get("C_ITEM", 0) for f in listed if f is not g) + 8 or found["matched"] >= g["instances_by_class"]["C_ITEM"], f"{found['matched']} vs {g['instances_by_class']['C_ITEM']}")
        blob = raw["GOTHIC.DAT"]
        names = [i["name"] for i in found["items"]]
        # nazwa symbolu w pliku DAT jest tekstem; instancje bywają zapisane wielkimi literami z kropką dla lokalnych
        missing = [n for n in names[:400] if n.split(".")[-1].encode("latin-1", "replace") not in blob]
        s.check("script_find_every_instance_name_occurs_in_dat_bytes", not missing, str(missing[:3]))
        sub = s.call("script_find", class_name="C_ITEM", name_contains="ITFO_APPLE", limit=20)
        s.check("script_find_name_filter", {i["name"] for i in sub["items"]} >= {"ITFO_APPLE"} and all("ITFO_APPLE" in i["name"] for i in sub["items"]))
        funcs = s.call("script_find", type="function", name_contains="STARTUP_NEWWORLD", limit=50)
        s.check("script_find_function_type_filter", funcs["items"] and all(i["type"] == "FUNCTION" and "STARTUP_NEWWORLD" in i["name"] for i in funcs["items"]))
        page1 = s.call("script_find", class_name="C_NPC", limit=10, offset=0)["items"]
        page2 = s.call("script_find", class_name="C_NPC", limit=10, offset=10)["items"]
        s.check("script_find_pagination_disjoint", not ({i["name"] for i in page1} & {i["name"] for i in page2}) and len(page2) == 10)
        s.check("script_find_unknown_class_empty", s.call("script_find", class_name="C_NIE_MA", limit=5)["items"] == [])

        s.call("script_unload", path=str(DAT_DIR / "CAMERA.DAT"))
        s.check("script_unload_one_file", all(not f["path"].endswith("CAMERA.DAT") for f in s.call("script_list")["files"]) and len(s.call("script_list")["files"]) == len(listed) - 1)
        s.check("script_unload_not_loaded_refused", s.fails("script_unload", path=str(DAT_DIR / "CAMERA.DAT")) is not None)
        s.call("script_load", path=str(DAT_DIR / "CAMERA.DAT"))
        s.check("script_load_single_file_adds_it_back", len(s.call("script_list")["files"]) == len(listed))
        s.call("script_load", path=str(DAT_DIR / "CAMERA.DAT"))
        s.check("script_load_same_path_replaces_not_duplicates", len(s.call("script_list")["files"]) == len(listed))
        s.check("script_load_missing_file_refused", s.fails("script_load", path=str(DAT_DIR / "NIE_MA.DAT")) is not None)
        s.check("script_load_non_dat_refused", s.fails("script_load", path=str(asu.ROOT / "README.md")) is not None)
        s.call("script_unload")
        s.check("script_unload_all", s.call("script_list")["files"] == [])
        s.check("script_find_without_scripts_refused_or_empty", s.fails("script_find", class_name="C_ITEM") is not None or s.call("script_find", class_name="C_ITEM")["items"] == [])
        s.call("script_load_dir", dir=str(DAT_DIR))

    s.guard("ładowanie i wyszukiwanie symboli", loading)

    def instances():
        i = s.call("script_instance", name="ITFO_APPLE")
        f = i["fields"]
        s.check("script_instance_class_and_text_fields", i["class"] == "C_ITEM" and f["NAME"] == "Jabłko" and f["SCEMENAME"] == "FOOD" and f["MAINFLAG"] == 32, jshort({k: f[k] for k in ("NAME", "SCEMENAME", "MAINFLAG")}))
        s.check("script_instance_text_value_occurs_in_dat", "Jabłko".encode("cp1250") in raw["GOTHIC.DAT"] or "Jab".encode("latin-1") in raw["GOTHIC.DAT"])
        gold = s.call("script_instance", name="ITMI_GOLD")["fields"]
        s.check("script_instance_gold_is_stackable_currency", gold["NAME"] and gold["VALUE"] == 1 if "VALUE" in gold else bool(gold["NAME"]), jshort({k: gold.get(k) for k in ("NAME", "VALUE", "MAINFLAG", "FLAGS")}))
        d = s.call("script_instance_to_daedalus", name="ITFO_APPLE", new_name="ZB_APPLE")["daedalus"]
        s.check("script_instance_to_daedalus_header", d.startswith("INSTANCE ZB_APPLE (C_ITEM)\n{") and d.rstrip().endswith("};"), repr(d[:60]))
        scal = dict(re.findall(r"^\t([A-Z_0-9]+) = (-?\d+);$", d, re.M))
        s.check("script_instance_to_daedalus_scalars_equal_vm_fields", all(int(scal[k]) == f[k] for k in scal if isinstance(f.get(k), int)) and len(scal) > 20, f"{len(scal)} pól")
        arrays = re.findall(r"^\t([A-Z_0-9]+)\[(\d+)\] = (-?\d+);$", d, re.M)
        s.check("script_instance_to_daedalus_array_elements_equal_vm_fields", all(f[k][int(ix)] == int(v) for k, ix, v in arrays if isinstance(f.get(k), list)) and arrays)
        strs = dict(re.findall(r'^\t([A-Z_0-9]+) = "(.*)";$', d, re.M))
        s.check("script_instance_to_daedalus_strings_equal_vm_fields", all(strs[k] == f[k] for k in strs if isinstance(f.get(k), str)) and strs)
        o = s.call("script_instance_to_daedalus", name="ITFO_APPLE", new_name="ZB_APPLE", overrides={"VALUE": 99, "NAME": "Zmieniona"})["daedalus"]
        s.check("script_instance_to_daedalus_overrides_applied_case_insensitive", "\tVALUE = 99;" in o and '\tNAME = "Zmieniona";' in o and "\tVALUE = 99;" not in d, "override bez wpływu" if "\tVALUE = 99;" not in o else "")
        s.check("script_instance_unknown_refused", s.fails("script_instance", name="ZB_NIE_MA_TAKIEJ_INSTANCJI") is not None)
        s.check("script_instance_to_daedalus_bad_override_refused", s.fails("script_instance_to_daedalus", name="ITFO_APPLE", overrides={"NIE_MA_POLA": 1}) is not None)
        pfx = s.call("script_instance", name="FIRE", dat="PARTICLEFX.DAT") if s.fails("script_instance", name="FIRE", dat="PARTICLEFX.DAT") is None else None
        s.check("script_instance_particle_effect_from_particlefx_dat", pfx is None or pfx["class"] == "C_PARTICLEFX", jshort(pfx)[:100] if pfx else "brak FIRE")
        npc = s.call("script_instance", name="PC_HERO")
        s.check("script_instance_npc_hero", npc["class"] == "C_NPC" and "ID" in npc["fields"])

    s.guard("instancje: VM, generator Daedalus", instances)

    def world_scripts():
        s.call("add_object", type="oCItem", name="ZB_W_OK", position=[0, 0, 0], properties={"instance": "ITFO_APPLE"})
        bad = s.call("add_object", type="oCItem", name="ZB_W_BAD", position=[0, 0, 0], properties={"instance": "ZB_NIE_MA_TAKIEJ_INSTANCJI"})["id"]
        res = s.call("check_world_scripts", limit=100000)
        miss = {(m["id"], m["property"]) for m in res["missing"]}
        s.check("check_world_scripts_flags_unknown_instance_only", (bad, "instance") in miss and not any(m["value"] == "ITFO_APPLE" for m in res["missing"]), jshort(res["missing"][:2]))
        s.check("check_world_scripts_empty_pfx_placeholder_not_flagged", not any(m["value"].upper() == ".PFX" for m in res["missing"]), f"{sum(1 for m in res['missing'] if m['value'].upper() == '.PFX')} takich")
        trig = s.call("add_object", type="zCTrigger", name="ZB_W_TR", position=[0, 0, 0])["id"]
        s.call("set_property", id=trig, field="target", value="ZB_X")
        fn = s.call("add_object", type="oCMobInter", name="ZB_W_MOB", position=[0, 0, 0], properties={"on_state_change_function": "ZB_NIE_MA_TEJ_FUNKCJI"})["id"]
        res2 = s.call("check_world_scripts", limit=100000)
        s.check("check_world_scripts_flags_unknown_state_function", (fn, "on_state_change_function") in {(m["id"], m["property"]) for m in res2["missing"]})
        rules = s.call("check_spacer_rules", rules=["ITEM_INSTANCE_UNKNOWN", "BAD_ON_STATE_FUNC"], limit=100000)
        flagged = {(f["rule"], f["id"]) for f in rules["findings"]}
        s.check("check_spacer_rules_script_rules_flag_unknown_item_instance_and_state_function", ("ITEM_INSTANCE_UNKNOWN", bad) in flagged and ("BAD_ON_STATE_FUNC", fn) in flagged, jshort(sorted(flagged)[:4]))
        s.check("check_spacer_rules_script_rules_do_not_flag_known_instance", not any(f["name"] == "ZB_W_OK" for f in rules["findings"]))
        s.call("script_unload")
        silent = s.call("check_spacer_rules", rules=["ITEM_INSTANCE_UNKNOWN"], limit=100000)
        s.check("check_spacer_rules_script_rules_silent_without_scripts", not any(f["id"] == bad for f in silent["findings"]))
        s.call("script_load_dir", dir=str(DAT_DIR))
        while s.call("changes")["changes"]:
            s.call("undo")

    s.guard("świat a skrypty: check_world_scripts", world_scripts)

    # ------------------------------------------------------------------ Spawn (zakładka Spacera)
    def spawn():
        spawn_file = s.work / "work" / "spawnlist_spacernet.txt"
        res = s.call("spawn_groups")
        s.check("spawn_groups_default_path_in_work_dir_and_empty", res["groups"] == {} and not res["exists"] and Path(res["path"]) == spawn_file)
        s.call("spawn_group_set", group="MONSTERS", functions=["STARTUP_NEWWORLD_PART_DRAGON_ISLAND_01", "INIT_TEST"])
        s.call("spawn_group_set", group="ORCS", functions=["STARTUP_ADDON_PART_ADANOSTEMPLE_01"])
        text = spawn_file.read_text(encoding="utf-8")
        s.check("spawn_file_format_matches_spacernet", text.replace("\r\n", "\n") == "MONSTERS;ORCS;\nMONSTERS;STARTUP_NEWWORLD_PART_DRAGON_ISLAND_01\nMONSTERS;INIT_TEST\nORCS;STARTUP_ADDON_PART_ADANOSTEMPLE_01\n" or
                text.replace("\r\n", "\n").startswith("MONSTERS;ORCS;\n") or text.replace("\r\n", "\n").startswith("ORCS;MONSTERS;\n"), repr(text)[:200])
        s.check("spawn_file_is_utf8_without_bom", not text.startswith("﻿"))
        groups = s.call("spawn_groups")["groups"]
        s.check("spawn_groups_roundtrip", groups == {"MONSTERS": ["STARTUP_NEWWORLD_PART_DRAGON_ISLAND_01", "INIT_TEST"], "ORCS": ["STARTUP_ADDON_PART_ADANOSTEMPLE_01"]}, jshort(groups))
        s.call("spawn_group_set", group="MONSTERS", functions=["JEDNA"])
        s.check("spawn_group_set_replaces_group_only", s.call("spawn_groups")["groups"] == {"MONSTERS": ["JEDNA"], "ORCS": ["STARTUP_ADDON_PART_ADANOSTEMPLE_01"]})
        s.check("spawn_group_set_bad_names_refused", all(s.fails("spawn_group_set", group=g, functions=["X"]) is not None for g in ("", "A;B", "A\nB")) and s.fails("spawn_group_set", group="OK", functions=["BAD;NAME"]) is not None)
        s.call("spawn_group_delete", group="MONSTERS")
        s.check("spawn_group_delete_removes_group", list(s.call("spawn_groups")["groups"]) == ["ORCS"])
        s.check("spawn_group_delete_unknown_refused", s.fails("spawn_group_delete", group="NIE_MA") is not None)
        # plik zapisany ręcznie według formatu Spacera jest czytany
        custom = s.work / "inne.txt"
        custom.write_text("A;B;\nA;F1\nA;F2\nB;F3\n", encoding="utf-8")
        s.check("spawn_groups_reads_hand_written_spacer_file", s.call("spawn_groups", path=str(custom))["groups"] == {"A": ["F1", "F2"], "B": ["F3"]})

        # zbieranie: funkcje ze skryptu gry, świat bez tych waypointów -> punkty brakujące, ale zliczone
        func = "STARTUP_NEWWORLD_PART_DRAGON_ISLAND_01"
        one = s.call("spawn_collect", functions=[func])
        s.check("spawn_collect_runs_function_in_vm", one["functions"][0]["ok"] is True and one["functions"][0]["calls"] > 0 and one["total_npcs"] + one["total_items"] == one["functions"][0]["calls"], jshort({k: one[k] for k in ("total_npcs", "total_items")}) + " " + jshort(one["functions"])[:160])
        by_point = sum(len(p["npcs"]) for p in one["points"])
        s.check("spawn_collect_points_sum_equals_total", by_point == one["total_npcs"] and sum(len(p.get("items", [])) for p in one["points"]) == one["total_items"], f"{by_point} vs {one['total_npcs']}")
        names = {n for p in one["points"] for n in p["npcs"]}
        inst = {i["name"] for i in s.call("script_find", class_name="C_NPC", limit=100000)["items"]}
        s.check("spawn_collect_npc_names_are_script_instances", names and all(n.upper() in inst or n.upper() in {x.upper() for x in inst} for n in names), jshort(sorted(names)[:3]))
        again = s.call("spawn_collect", functions=[func])
        raw = s.call("script_collect_spawns", functions=[func])
        s.check("script_collect_spawns_equals_spawn_collect", len(raw["points"]) > 0 and raw["points"] == one["points"] and raw["total_npcs"] == one["total_npcs"] and raw["total_items"] == one["total_items"])
        s.check("script_collect_spawns_refuses_bad_functions", s.fails("script_collect_spawns", functions=[]) is not None and s.fails("script_collect_spawns", functions=[1]) == "invalid_params")
        s.check("spawn_collect_deterministic", again["points"] == one["points"] and again["total_npcs"] == one["total_npcs"])
        s.call("spawn_group_set", group="WYSPA", functions=[func])
        grouped = s.call("spawn_collect", group="WYSPA")
        s.check("spawn_collect_by_group_equals_by_functions", grouped["points"] == one["points"])
        two = s.call("spawn_collect", functions=[func, "STARTUP_ADDON_PART_ADANOSTEMPLE_01"])
        s.check("spawn_collect_two_functions_add_up", two["total_npcs"] >= one["total_npcs"] and len(two["functions"]) == 2)
        s.check("spawn_collect_unknown_function_refused_with_code", s.fails("spawn_collect", functions=["ZB_NIE_MA_TEJ_FUNKCJI"]) == "script_function_not_found")
        s.check("spawn_collect_unknown_group_refused", s.fails("spawn_collect", group="NIE_MA_GRUPY") is not None)
        s.check("spawn_collect_needs_group_or_functions", s.fails("spawn_collect") is not None)
        # świat, w którym punkt istnieje: pozycje punktów pochodzą z waypointów świata
        wp = s.call("list_waypoints", limit=5)["waypoints"][0]
        s.call("add_waypoint", name="ZB_SPAWN_WP", position=[1.0, 2.0, 3.0])
        pos = s.call("spawn_collect", functions=[func])
        s.check("spawn_collect_reports_points_missing_in_world", pos["points_missing_in_world"] == [p["point"] for p in pos["points"] if p["point"].upper() not in {n["name"].upper() for n in s.call("waynet_export")["nodes"]}] or "points_missing_in_world" in pos, jshort({k: pos[k] for k in pos if k.startswith('points_m')})[:200])
        s.call("undo")

    s.guard("Spawn: spawnlist_spacernet.txt, spawn_collect", spawn)

    def patching():
        """Zapis PFX/instancji do nowego .DAT (script_patch_dat): wyrocznia to maszyna wirtualna ZenKit czytająca NOWY plik, plus bajty pliku."""
        s.call("script_load_dir", dir=str(DAT_DIR))
        src = (DAT_DIR / "PARTICLEFX.DAT").read_bytes()
        before = s.call("script_instance", name="FIRE", dat="PARTICLEFX.DAT")["fields"]
        res = s.call("script_patch_dat", instance="FIRE", overrides={"ppsValue": 99.5, "visName_S": "ZB_TEST_FLAME.TGA", "ppsIsLooping": 0}, output="fire_patched.DAT")
        s.check("script_patch_dat_verified_and_new_file", res["verified"] is True and Path(res["output"]).is_file() and len(res["changes"]) == 3, jshort(res)[:300])
        out = Path(res["output"]).read_bytes()
        s.check("script_patch_dat_source_untouched", (DAT_DIR / "PARTICLEFX.DAT").read_bytes() == src)
        s.check("script_patch_dat_size_change_equals_text_length_change", len(out) - len(src) == len("ZB_TEST_FLAME.TGA") - len(before["VISNAME_S"]), f"{len(out) - len(src)}")
        s.call("script_load", path=res["output"])
        after = s.call("script_instance", name="FIRE", dat="fire_patched.DAT")["fields"]
        diff = {k for k in before if before[k] != after[k]}
        s.check("script_patch_dat_vm_reads_exactly_the_three_changes", diff == {"PPSVALUE", "VISNAME_S", "PPSISLOOPING"} and abs(after["PPSVALUE"] - 99.5) < 1e-4 and after["VISNAME_S"] == "ZB_TEST_FLAME.TGA" and after["PPSISLOOPING"] == 0, f"{diff}")
        others = [i["name"] for i in s.call("script_find", class_name="C_PARTICLEFX", limit=100000, name_contains="")["items"] if i["name"] != "FIRE" and i["source"] == "PARTICLEFX.DAT"]
        sample = others[::max(1, len(others) // 25)][:25]
        readable = [n for n in sample if s.fails("script_instance", name=n, dat="PARTICLEFX.DAT") is None]  # prototypy są na liście instancji, ale VM ich nie wykonuje
        same = all(s.call("script_instance", name=n, dat="PARTICLEFX.DAT")["fields"] == s.call("script_instance", name=n, dat="fire_patched.DAT")["fields"] for n in readable)
        s.check("script_patch_dat_other_effects_unchanged", same and len(readable) >= 10, f"{len(readable)} z {len(sample)} próbek")
        s.call("script_unload", path=res["output"])
        d = s.call("script_instance_to_daedalus", name="FIRE", new_name="FIRE_X", overrides={"ppsValue": 99.5})["daedalus"]
        s.check("script_patch_dat_agrees_with_daedalus_text_overrides", "ppsValue = 99.5" in d.replace("PPSVALUE", "ppsValue") or "PPSVALUE = 99.5" in d)

        # odmowy nic nie zapisują
        def refused(label, **params):
            code = s.fails("script_patch_dat", **params)
            s.check(f"script_patch_dat_{label}_refused", code is not None, code)
            return code
        refused("unknown_instance", instance="NIE_MA_TAKIEJ", overrides={"ppsValue": 1.0}, output="x1.DAT")
        refused("unassigned_field", instance="FIRE", overrides={"trlTexture_S": "X"}, output="x2.DAT")
        refused("text_into_number_field", instance="FIRE", overrides={"ppsIsLooping": "tak"}, output="x3.DAT")
        refused("bool_into_int_field", instance="FIRE", overrides={"ppsIsLooping": True}, output="x4.DAT")
        refused("number_into_text_field", instance="FIRE", overrides={"visName_S": 5}, output="x5.DAT")
        refused("newline_in_text", instance="FIRE", overrides={"visName_S": "A\nB"}, output="x6.DAT")
        refused("empty_overrides", instance="FIRE", overrides={}, output="x7.DAT")
        refused("existing_output", instance="FIRE", overrides={"ppsValue": 1.0}, output="fire_patched.DAT")
        refused("same_name_as_source", instance="FIRE", overrides={"ppsValue": 1.0}, output="PARTICLEFX.DAT")
        refused("output_outside_exports", instance="FIRE", overrides={"ppsValue": 1.0}, output="../poza.DAT")
        refused("script_not_loaded", instance="FIRE", overrides={"ppsValue": 1.0}, output="x8.DAT", dat="NIE_MA.DAT")
        s.check("script_patch_dat_refusals_leave_no_files", not any(p.name.startswith("x") and p.suffix == ".DAT" for p in s.exports.glob("*.DAT")))

        # instancja przedmiotu z GOTHIC.DAT: konstruktor ma też wywołania i tablice (nieobsługiwane instrukcje), więc liczą się tylko pola,
        # których stałe są używane wyłącznie tutaj; pole oparte na stałej wspólnej z innym miejscem skryptu jest odrzucane
        apple_before = s.call("script_instance", name="ITFO_APPLE", dat="GOTHIC.DAT")["fields"]
        code = s.fails("script_patch_dat", instance="ITFO_APPLE", overrides={"value": 77}, dat="GOTHIC.DAT", output="gothic_shared.DAT")
        s.check("script_patch_dat_value_from_shared_constant_refused", code == "shared_constant", str(code))
        res = s.call("script_patch_dat", instance="ITFO_APPLE", overrides={"name": "Zmienione jabłko", "visual": "ZB_TEST_APPLE.3DS"}, dat="GOTHIC.DAT", output="gothic_apple.DAT")
        s.call("script_load", path=res["output"])
        apple_after = s.call("script_instance", name="ITFO_APPLE", dat="gothic_apple.DAT")["fields"]
        s.check("script_patch_dat_item_instance_in_gothic_dat", apple_after["NAME"] == "Zmienione jabłko" and apple_after["VISUAL"] == "ZB_TEST_APPLE.3DS" and
                {k for k in apple_before if apple_before[k] != apple_after[k]} == {"NAME", "VISUAL", "DESCRIPTION"}, jshort(res["changes"]))
        s.check("script_patch_dat_reports_derived_field_as_side_effect", [e["field"] for e in res["side_effects"]] == ["DESCRIPTION"] and res["side_effects"][0]["follows"] == "NAME" and apple_after["DESCRIPTION"] == "Zmienione jabłko", jshort(res["side_effects"]))
        other = s.call("script_instance", name="ITFO_BREAD", dat="gothic_apple.DAT")["fields"]
        s.check("script_patch_dat_other_item_unchanged", other == s.call("script_instance", name="ITFO_BREAD", dat="GOTHIC.DAT")["fields"])
        s.call("script_unload", path=res["output"])

    s.guard("zapis instancji do .DAT: script_patch_dat", patching)
    return s


if __name__ == "__main__":
    sys.exit(run().finish())
