#!/usr/bin/env python3
"""Narzędzia edycji (kamery, movery, triggery, scalanie, UV, materiały, mgła, rośliny, adnotacje, mody) potwierdzone w Gothicu II.

Świat testowy to dom z scenario_region_light.py, a rośliny, mgła i oryginalne movery są sprawdzane na OLDWORLD. Każda część porównuje to, co
policzył program, z tym, co zrobił silnik, i ma przypadek, który musi się nie udać. Używane pliki to wyłącznie kopie testowe.

  python scripts/app/scenario_editing_tools.py [--only camera,mover,...]
Wynik: build/app-editing-tools/<znacznik>/result.json i zrzuty
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diag_region_polygons as dp  # noqa: E402
import png_stats  # noqa: E402
import scenario_agent as sa  # noqa: E402
import scenario_geometry as sg  # noqa: E402
import scenario_region_light as rl  # noqa: E402

GAME = dp.GAME_DLL.parents[2]
raw = dp.raw_call


def close(a, b, tolerance=1.0):
    return len(a) == len(b) and all(abs(x - y) <= tolerance for x, y in zip(a, b))


def changed(a, b, threshold=12):
    """Udział pikseli różniących się o więcej niż próg."""
    (w, h, na, x), (w2, h2, nb, y) = png_stats.read_png(a), png_stats.read_png(b)
    assert (w, h) == (w2, h2)
    points = range(0, w * h, 3)
    return sum(max(abs(x[p * na + k] - y[p * nb + k]) for k in range(3)) > threshold for p in points) / len(points)


class Scene:
    def __init__(self, run, zb):
        self.run, self.zb = run, zb

    def refused(self, code, command, **params):
        try:
            self.zb.call(command, **params)
        except sa.ApiError as e:
            return e.code == code or code is None
        return False

    def shot(self, label):
        time.sleep(0.7)
        path = self.zb.call("screenshot", name=f"tools-{label}")["path"]
        self.run.keep(path, label)
        return self.run.out_dir / f"{label}.png"

    def house(self):
        rl.build_house(self.run, self.zb, lighting="low")
        self.path = self.zb.call("save_world", name=f"ZB_TOOLS_{os.getpid()}_{int(time.time())}")["path"]
        return self.path

    def fresh(self):
        self.zb.call("open_world", path=self.path, discard=True)


def part_camera(s):
    zb, run = s.zb, s.run
    s.fresh()
    cam = zb.call("add_object", type="zCCSCamera", name="ZB_SHOT", position=[-800, 400, -800])["id"]
    for t, p in ((0, [-800, 400, -800]), (3, [0, 600, -1000]), (6, [900, 400, -700])):
        zb.call("camera_add_frame", id=cam, frame={"position": p, "time": t, "motion_type": 1})
    zb.call("camera_add_frame", id=cam, frame={"position": [500, 150, 1000], "time": 0, "motion_type": 1}, target=True)
    zb.call("camera_retime", id=cam, total_time=6, mode="distance")
    path = zb.call("camera_path", id=cam, samples=200, check_collisions=True)
    zb.call("refresh_preview", full=True)
    shown = zb.call("camera_view", id=cam, time=2.5)["shown"]
    view = raw("cam_info")
    look = [b - a for a, b in zip(shown["position"], shown["target"])]
    norm = math.hypot(*look)
    run.check("camera_view_engine_camera_stands_on_the_path", close(view["pos"], shown["position"], 1.0) and close(view["at"], [v / norm for v in look], 0.01), f"{view['pos']} {shown['position']}")
    away = raw("cam_info")["pos"]
    zb.call("set_camera", position=[0, 5000, 0], target=[1, 0, 1])
    zb.call("engine_world_time", frozen=False)
    zb.call("engine_cutscene_trigger", name="ZB_SHOT")
    seen, end = [], time.time() + 7
    while time.time() < end:
        seen.append(zb.call("engine_cutscene_state", name="ZB_SHOT")["cam_pos"])
        time.sleep(0.1)
    track = [p["position"] for p in path["samples"]]
    distance = lambda p: min(math.dist(p, q) for q in track)  # noqa: E731
    playing = [p for p in seen if distance(p) < 200]
    off = sorted(distance(p) for p in playing)
    spread = max((math.dist(a, b) for a in playing for b in playing[::5]), default=0)
    run.measurements["camera"] = {"frames": len(seen), "on_path": len(playing), "p90_distance": off[int(len(off) * 0.9)] if off else None, "spread": spread, "before": away}
    run.check("camera_path_equals_the_path_flown_by_the_engine", len(playing) > 12 and off[int(len(off) * 0.9)] < 15 and spread > 1000, json.dumps(run.measurements["camera"]))
    run.check("camera_control_other_place_is_not_on_the_path", distance([0, 5000, 0]) > 1000)


def part_mover(s):
    zb, run = s.zb, s.run
    s.fresh()
    gate = zb.call("add_object", type="zCMover", name="ZB_GATE", position=[-500, 100, -500], visual="NW_HARBOUR_BARREL_01.3DS")["id"]
    zb.call("mover_edit_key", id=gate, op="clear")
    zb.call("mover_edit_key", id=gate, op="insert_after")
    zb.call("move_object", id=gate, position=[-500, 400, -500], keep_keyframes=True)
    zb.call("rotate_object", id=gate, axis=[0, 1, 0], degrees=90, keep_keyframes=True)
    zb.call("mover_edit_key", id=gate, op="insert_after", index=0)
    keys = zb.call("get_object", id=gate)["properties"]["keyframes"]
    zb.call("refresh_preview", full=True)

    def pose():
        o = zb.call("engine_live_find", name="ZB_GATE")["objects"][0]
        return o.get("pos") or o.get("position"), o
    got = {}
    for key in (0, 1, 0):
        answer = zb.call("engine_mover_goto", name="ZB_GATE", key=key)
        got[key] = pose()[0]
        run.measurements[f"mover_goto_{key}"] = answer
    run.check("mover_goto_puts_the_engine_mover_on_each_key", close(got[0], keys[0]["position"]) and close(got[1], keys[1]["position"]), f"{got} {[k['position'] for k in keys]}")
    run.check("mover_goto_unknown_name_finds_nothing", zb.call("engine_mover_goto", name="ZB_NOPE", key=0)["found"] is False and s.refused(None, "engine_mover_goto", name="ZB_GATE", key=5))
    # obrót: na kluczu 1 oś "w prawo" w silniku ma być taka jak w macierzy obiektu z chwili nagrania klucza
    matrix = zb.call("get_object", id=gate)["rotation"]
    recorded = [matrix[0], matrix[3], matrix[6]]
    axis = {}
    for key in (1, 0):
        zb.call("engine_mover_goto", name="ZB_GATE", key=key)
        axis[key] = zb.call("engine_live_find", name="ZB_GATE")["objects"][0]["right"]
    run.check("mover_key_keeps_the_recorded_rotation", close(axis[1], recorded, 0.02) and not close(axis[0], recorded, 0.02), f"{axis} {recorded}")


def part_original_movers(s):
    """Konwersja obrotu sprawdzona na moverach autorów gry: kluczem 0 jest zwykle położenie, w którym mover stoi w pliku."""
    from zenbridge import spatial
    zb, run = s.zb, s.run
    zb.call("open_world", path=str(sg.WORLD), discard=True)
    same = other = total = 0
    for o in zb.call("find_objects", type="zCMover", limit=1000)["objects"]:
        obj = zb.call("get_object", id=o["id"])
        keys = obj["properties"]["keyframes"]
        if not keys or math.dist(keys[0]["position"], obj["position"]) > 1:
            continue
        total += 1
        q, k = spatial.quaternion(obj["rotation"]), keys[0]["rotation"]
        same += abs(sum(a * b for a, b in zip(q, k))) > 0.9995
        flipped = [-q[0], -q[1], -q[2], q[3]]
        other += abs(sum(a * b for a, b in zip(flipped, k))) > 0.9995
    run.check("quaternion_equals_the_original_movers", total >= 5 and same >= total * 0.95, f"{same} z {total}; w odwrotnej konwencji {other}")


def part_trigger(s):
    zb, run = s.zb, s.run

    def prepare(**props):
        s.fresh()
        ids = {"mover": zb.call("add_object", type="zCMover", name="ZB_DOOR", position=[1500, 100, -500], visual="NW_HARBOUR_BARREL_01.3DS")["id"]}
        zb.call("mover_key", id=ids["mover"], op="add", position=[1500, 100, -500])
        zb.call("mover_key", id=ids["mover"], op="add", position=[1500, 400, -500])
        zb.call("set_property", id=ids["mover"], field="behavior", value=0)
        ids["trigger"] = zb.call("add_object", type="zCTrigger", name="ZB_TOUCH", position=[-300, 100, -300], properties={"target": "ZB_DOOR", "react_to_on_touch": True, "respond_to_pc": True, **{k: v for k, v in props.items() if k != "cd_dynamic"}})["id"]
        zb.call("trigger_volume", id=ids["trigger"], center=[-300, 100, -300], size=[200, 300, 200])
        if "cd_dynamic" in props:  # trigger_volume włącza kolizję dynamiczną; ten przypadek sprawdza, co się dzieje bez niej
            zb.call("set_property", id=ids["trigger"], field="cd_dynamic", value=props["cd_dynamic"])
        return ids

    results = {}
    # Bohater przechodzi obok albo przez środek bryły: silnik zgłasza dotyk przy ruchu, a nie przy teleporcie.
    for label, props, where in (("inside", {}, [-300, 60, -300]), ("outside", {}, [-300, 60, -900]), ("pc_ignored", {"respond_to_pc": False}, [-300, 60, -300]), ("no_collision", {"cd_dynamic": False}, [-300, 60, -300])):
        prepare(**props)
        predicted = {t["name"]: t["reacts"] for t in zb.call("trigger_test", position=[where[0], 0, where[2]])["triggers"]}.get("ZB_TOUCH", False)
        zb.call("refresh_preview", full=True)
        zb.call("engine_world_time", frozen=False)
        before = zb.call("engine_live_find", name="ZB_DOOR")["objects"][0]
        zb.call("engine_hero_teleport", position=[where[0] - 500, where[1], where[2]])
        time.sleep(1.5)
        zb.call("engine_hero_walk", position=[where[0] + 300, where[1], where[2]])
        path, seen, end = [], [], time.time() + 12  # po wyjściu z bryły brama wraca, więc liczy się całe przejście
        while time.time() < end:
            hero = zb.call("engine_hero_position")
            path.append((hero.get("position") or hero.get("pos"))[0])
            seen.append(zb.call("engine_live_find", name="ZB_DOOR")["objects"][0]["position"][1])
            time.sleep(0.3)
        run.measurements[f"trigger_walk_{label}"] = [round(min(path)), round(max(path))]
        run.check(f"hero_walked_past_{label}", max(path) > where[0] + 120, str(run.measurements[f"trigger_walk_{label}"]))
        results[label] = {"predicted": predicted, "engine_moved": max(abs(y - before["position"][1]) for y in seen) > 5, "highest": round(max(seen), 1)}
    run.measurements["trigger"] = results
    run.check("trigger_prediction_equals_the_engine", all(r["predicted"] == r["engine_moved"] for r in results.values()), json.dumps(results))
    run.check("trigger_both_outcomes_were_seen", results["inside"]["engine_moved"] and not any(results[k]["engine_moved"] for k in ("outside", "pc_ignored", "no_collision")), json.dumps(results))


def part_merge(s):
    zb, run = s.zb, s.run
    s.fresh()
    offset = [5000.0, 0.0, 0.0]
    control = zb.call("raycast", origin=[5500, 200, 1400], direction=[0, -1, 0])
    run.check("merge_control_nothing_there_before", not control.get("hit"), json.dumps(control)[:200])
    marker = zb.call("add_object", type="zCVob", name="ZB_GUEST", position=[500, 60, 1400], visual="NW_HARBOUR_BARREL_01.3DS")["id"]
    zb.call("add_waypoint", name="ZB_WP", position=[500, 30, 1400])
    guest = zb.call("save_world", name=f"ZB_GUEST_{os.getpid()}_{int(time.time())}")["path"]
    zb.call("delete_object", id=marker)
    zb.call("remove_waypoint", name="ZB_WP")
    lights = zb.call("find_objects", filter="lights")["total_matches"]
    run.check("merge_refuses_repeated_waypoint_names", s.refused("name_conflict", "merge_world", path=guest, offset=offset))
    merged = zb.call("merge_world", path=guest, offset=offset, waypoint_prefix="G_")
    run.check("merge_adds_objects_once", zb.call("find_objects", filter="lights")["total_matches"] == 2 * lights and any(k["type"] == "zCVobStartpoint" for k in merged["skipped"]), json.dumps(merged)[:400])
    zb.call("geometry_open")
    before = zb.call("geometry_status")["faces"]
    added = zb.call("geometry_import_world", path=guest, offset=offset)
    run.check("merge_mesh_adds_all_faces", added["added"] == before == zb.call("geometry_status")["faces"] - before, f"{added['added']} {before}")
    report = zb.call("compile_geometry", lighting="low", timeout=3600)
    zb.call("refresh_preview", full=True)
    found = zb.call("engine_live_find", name="ZB_GUEST")["objects"]
    place = (found[0].get("pos") or found[0].get("position")) if found else None
    run.check("merged_object_is_in_the_engine_at_the_offset", len(found) == 1 and close(place, [5500, 60, 1400]), json.dumps(found)[:300])
    run.check("merged_waypoint_is_in_the_engine", (zb.call("engine_waypoint", name="G_ZB_WP") or {}).get("found", True) is not False)
    zb.call("engine_world_time", frozen=False)
    zb.call("engine_hero_teleport", position=[5500, 150, 1400])
    time.sleep(2.5)
    hero = zb.call("engine_hero_position")
    height = (hero.get("position") or hero.get("pos"))[1]
    zb.call("engine_hero_teleport", position=[3500, 5000, 1400])
    time.sleep(2.0)
    falling = (lambda h: (h.get("position") or h.get("pos"))[1])(zb.call("engine_hero_position"))
    run.check("hero_stands_on_the_merged_floor", 0 < height < 200, f"{height}")
    run.check("hero_control_falls_outside_both_meshes", falling < 4500, f"{falling}")
    run.measurements["merge"] = {"compiled": report["compiled"]["polygons"], "hero": height}


MATERIAL = {"alpha_func": 3, "texture_scale": [128.0, 64.0], "texture_anim_map_mode": 1, "texture_anim_map_dir": [0.5, -0.25], "environment_mapping": True, "environment_mapping_strength": 0.75,
            "wave_mode": 2, "wave_speed": 3, "wave_max_amplitude": 12.0, "wave_grid_size": 40.0, "detail_object_scale": 1.5}


def part_materials(s):
    """Nowe właściwości materiału i UV: wartości odczytane ze świata, który zapisał sam silnik po kompilacji."""
    zb, run = s.zb, s.run
    s.fresh()
    zb.call("geometry_open")
    wall = zb.call("geometry_faces", limit=1)["faces"][0]
    name = wall["material"]
    others = {m["name"]: m for m in zb.call("list_materials")["items"] if m["name"].upper() != name.upper()}
    zb.call("geometry_set_material", material=name, from_material=name, properties=MATERIAL)
    zb.call("geometry_map_uv", mode="fit", material=name, repeat=[3, 2])
    wanted = {}
    for p, uv in ((tuple(round(v, 1) for v in p), uv) for f in zb.call("geometry_faces", material=name, limit=1000)["faces"] for p, uv in zip(f["vertices"], f["uv"])):
        wanted.setdefault(p, []).append(uv)  # w jednym wierzchołku spotykają się ściany o różnych UV
    zb.call("compile_geometry", lighting="low", timeout=3600)
    after = {m["name"]: m for m in zb.call("list_materials")["items"]}
    got = next(m for n, m in after.items() if n.upper() == name.upper())
    wrong = {k: (got.get(k), v) for k, v in MATERIAL.items() if got.get(k) != v}
    run.check("engine_saved_every_new_material_property", not wrong, json.dumps(wrong))
    run.check("other_materials_keep_their_properties", all(after[n][k] == m[k] for n, m in others.items() if n in after for k in MATERIAL), str(len(others)))
    zb.call("geometry_open")
    corners = [(tuple(round(v, 1) for v in p), uv) for f in zb.call("geometry_faces", material=name, limit=1000)["faces"] for p, uv in zip(f["vertices"], f["uv"])]
    fits = [any(close(uv, w, 0.02) for w in wanted[p]) for p, uv in corners if p in wanted]
    us, vs = [uv[0] for _, uv in corners], [uv[1] for _, uv in corners]
    run.check("mapped_uv_survives_the_engine_compiler", len(fits) > 3 and all(fits) and close([max(us) - min(us), max(vs) - min(vs)], [3, 2], 0.05), f"{sum(fits)}/{len(fits)} zakres {max(us) - min(us):.3f} x {max(vs) - min(vs):.3f}")
    zb.call("geometry_discard")
    zb.call("refresh_preview", full=True)
    answer = raw(f"material_dump {run.out_dir / 'materials.jsonl'}")
    run.check("engine_loads_the_world_with_new_properties", answer.get("ok", True) and answer["dangling"] == 0, json.dumps(answer)[:200])


def part_annotate(s):
    zb, run = s.zb, s.run
    s.fresh()
    barrel = zb.call("add_object", type="zCVob", name="ZB_BARREL", position=[-600, 60, -600], visual="NW_HARBOUR_BARREL_01.3DS")["id"]
    zb.call("refresh_preview", full=True)
    zb.call("set_camera", position=[-1100, 300, -1100], target=[-600, 60, -600])
    s.shot("annotate_warmup")  # pierwsza klatka po wczytaniu świata bywa jeszcze ciemniejsza
    time.sleep(2)
    plain = s.shot("annotate_plain")
    note = zb.call("annotate_view", ids=[barrel], layers=["bbox"], name="tools-annotated")
    shutil.copyfile(note["path"], run.out_dir / "annotated.png")
    run.check("annotated_frame_differs", 0.0005 < changed(plain, run.out_dir / "annotated.png") < 0.2, str(changed(plain, run.out_dir / "annotated.png")))
    box = zb.call("measure_object", id=barrel)["world_bounds"]
    corners = [[x, y, z] for x in (box["min"][0], box["max"][0]) for y in (box["min"][1], box["max"][1]) for z in (box["min"][2], box["max"][2])]
    pixels = [(p.get("pixel") or [p.get("x"), p.get("y")]) for p in zb.call("project_points", points=corners)["points"]]
    (w, h, n, a), (_, _, m, b) = png_stats.read_png(plain), png_stats.read_png(run.out_dir / "annotated.png")

    def marked(x, y):
        return any(max(abs(a[(yy * w + xx) * n + k] - b[(yy * w + xx) * m + k]) for k in range(3)) > 40 for yy in range(int(y) - 2, int(y) + 3) for xx in range(int(x) - 2, int(x) + 3) if 0 <= xx < w and 0 <= yy < h)
    run.check("annotation_is_drawn_where_the_engine_projects_the_box", all(marked(*p) for p in pixels), str(pixels))
    run.check("annotation_control_elsewhere_is_empty", not marked(5, h - 5) and not marked(w - 5, 5))
    zb.call("set_camera", position=[-1100, 300, -1100], target=[-1600, 300, -1600])
    behind = zb.call("annotate_view", ids=[barrel], layers=["bbox"], name="tools-annotated")
    run.check("object_behind_the_camera_is_not_drawn", not json.dumps(behind.get("drawn", behind.get("objects", []))).count(barrel), json.dumps(behind)[:300])


def part_light_switch(s):
    """Pole on światła dynamicznego: co silnik z nim robi po wczytaniu świata."""
    zb, run = s.zb, s.run
    frames = {}
    for label in ("none", "on", "off", "none_again"):
        s.fresh()
        zb.call("add_object", type="zCVob", name="ZB_TARGET", position=[-600, 60, -600], visual="NW_HARBOUR_BARREL_01.3DS")
        if label in ("on", "off"):
            zb.call("add_object", type="zCVobLight", name="ZB_SWITCH", position=[-600, 220, -700], properties={"range": 900, "is_static": False, "on": label == "on", "color": [255, 255, 255, 255], "quality": 0})
        zb.call("refresh_preview", full=True)
        zb.call("engine_set_time", hour=0, minute=0)
        zb.call("set_camera", position=[-900, 260, -1000], target=[-600, 60, -600])
        # Niebo miewa krótkie błyski (jedna klatka jaśniejsza albo czerwona), więc z czterech klatek zostaje najciemniejsza.
        shots = [s.shot(f"light_{label}_{number}") for number in range(4)]
        frames[label] = min(shots, key=lambda f: sum(png_stats.read_png(f)[3][::101]))
    on, off = changed(frames["none"], frames["on"], 6), changed(frames["none"], frames["off"], 6)
    noise = changed(frames["none"], frames["none_again"], 6)
    run.measurements["light_switch"] = {"on_vs_none": on, "off_vs_none": off, "on_vs_off": changed(frames["on"], frames["off"], 6), "noise": noise}
    run.check("light_frames_without_light_are_the_same", noise < 0.05, json.dumps(run.measurements["light_switch"]))
    run.check("light_switch_on_lights_the_scene", on > noise + 0.05, json.dumps(run.measurements["light_switch"]))
    # Ustalone w grze: silnik wczytuje on=false (scenario_engine_fields), ale światło z pliku i tak świeci. Dlaczego, nie ustalono.
    run.check("engine_ignores_the_switch_of_a_loaded_light", off > noise + 0.05 and run.measurements["light_switch"]["on_vs_off"] <= noise + 0.02, json.dumps(run.measurements["light_switch"]))


def part_pick(s):
    """pick z filtrem: niewidoczne światło i trigger za obiektem, a kontrolny piksel obok nie trafia w nic."""
    zb, run = s.zb, s.run
    s.fresh()
    light = zb.call("add_object", type="zCVobLight", name="ZB_PICK_LIGHT", position=[-600, 100, -600], properties={"range": 100})["id"]
    trigger = zb.call("add_object", type="zCTrigger", name="ZB_PICK_TRIGGER", position=[-600, 100, -300])["id"]
    for i in (light, trigger):
        zb.call("trigger_volume", id=i, center=zb.call("get_object", id=i)["position"], size=[60, 60, 60])
    zb.call("refresh_preview", full=True)
    zb.call("set_camera", position=[-600, 100, -1200], target=[-600, 100, -600])
    lens = zb.call("project_points", points=[])["camera"]  # rozmiar obrazu; widok silnika bywa inny, gdy ekran nie ma tej rozdzielczości
    x, y = lens["width"] // 2, lens["height"] // 2
    got = {kind: zb.call("pick", x=x, y=y, filter=kind) for kind in ("lights", "triggers", "items")}
    run.check("pick_filter_finds_invisible_objects", got["lights"]["id"] == light and got["triggers"]["id"] == trigger and abs(got["lights"]["distance"] - 570) < 2, json.dumps(got)[:400])
    run.check("pick_filter_control_other_kind_and_other_pixel", not got["items"]["hit"] and not zb.call("pick", x=5, y=5, filter="lights")["hit"])


def part_view(s):
    zb, run = s.zb, s.run
    zb.call("open_world", path=str(sg.WORLD), discard=True)
    zb.call("refresh_preview", full=True)
    plants = zb.call("find_objects", visual_regex="BUSH|GRASS|FARN|WEED", limit=1000)
    best, crowd = None, 0
    for o in plants["objects"][::max(1, plants["returned"] // 60)]:
        near = sum(math.dist(o["position"], p["position"]) < 1500 for p in plants["objects"])
        best, crowd = (o["position"], near) if near > crowd else (best, crowd)
    run.check("place_with_plants_found", crowd >= 3, f"{plants['total_matches']} roślin, w pobliżu {crowd}")
    zb.call("set_camera", position=[best[0] - 900, best[1] + 700, best[2] - 900], target=best)
    # rośliny poruszają się na wietrze, więc szum to największa różnica między klatkami tego samego stanu w kilku odstępach
    a, b = s.shot("plants_a"), s.shot("plants_b")
    noise = changed(a, b)
    for number in range(3):
        time.sleep(2)
        noise = max(noise, changed(a, s.shot(f"plants_noise_{number}")))
    hidden = zb.call("engine_vegetation", visible=False)
    c = s.shot("plants_hidden")
    shown = zb.call("engine_vegetation", visible=True)
    d = s.shot("plants_back")
    run.measurements["vegetation"] = {"noise": noise, "hidden": changed(a, c), "back": changed(a, d), "answer": hidden, "answer_back": shown}
    run.check("vegetation_disappears_from_the_frame", hidden["matched"] > 0 and changed(a, c) > noise + 0.01, json.dumps(run.measurements["vegetation"])[:400])
    run.check("vegetation_comes_back", changed(a, d) <= noise + 0.005)
    none = zb.call("engine_vegetation", visible=False, visuals=["ZB_NO_SUCH_MODEL"])
    run.check("vegetation_control_unknown_model_hides_nothing", none["matched"] == 0)
    zb.call("engine_vegetation", visible=True)
    zb.call("set_camera", position=[best[0], best[1] + 2500, best[2]], target=[best[0] + 8000, best[1] + 500, best[2] + 8000])
    a, noise = s.shot("fog_on"), 0
    for number in range(4):  # chmury się przesuwają, więc szum mierzymy przez kilka sekund, tak jak trwa sam test
        time.sleep(2)
        noise = max(noise, changed(a, s.shot(f"fog_noise_{number}")))
    off = zb.call("engine_fog", enabled=False)
    c = s.shot("fog_off")
    on = zb.call("engine_fog", enabled=True)
    d = s.shot("fog_back")
    run.measurements["fog"] = {"noise": noise, "off": changed(a, c), "back": changed(a, d), "answer_off": off, "answer_on": on}
    run.check("fog_off_changes_the_far_view", changed(a, c) > noise + 0.1, json.dumps(run.measurements["fog"])[:400])
    run.check("fog_comes_back", changed(a, d) <= noise + 0.01, json.dumps(run.measurements["fog"])[:400])
    status = zb.call("status")["world"]
    run.check("view_switches_change_no_data", not status["unsaved_changes"], json.dumps(status)[:200])


def part_mod(s):
    """Świat z archiwum .mod naprawdę wczytuje silnik: archiwum trafia tylko do kopii testowej gry, a luźnego pliku tam nie ma."""
    zb, run = s.zb, s.run
    s.fresh()
    zb.call("add_object", type="zCVob", name="ZB_FROM_MOD", position=[-700, 60, -700], visual="NW_HARBOUR_BARREL_01.3DS")
    world = zb.call("save_world", name=f"ZBMOD{os.getpid()}", final=True)["path"]
    mod = zb.call("mod_build", name=f"ZBMod{os.getpid()}", world=world, title="Test", authors="ZenBridge")
    inside = Path(mod["world"].replace("\\", "/"))
    loose = GAME / "_work/Data/Worlds" / inside
    target = GAME / "Data" / f"ZBMOD{os.getpid()}.vdf"
    zb.call("close_world", discard=True)
    zb.call("shutdown")
    s.stopped = True
    time.sleep(4)
    shutil.copyfile(mod["archive"], target)
    s.cleanup = [target, Path(mod["folder"])]
    s.restart()
    zb = s.zb
    s.fresh()
    zb.call("refresh_preview", full=True)
    before = zb.call("engine_live_find", name="ZB_FROM_MOD")
    raw(f"open {mod['world']}")
    after = zb.call("engine_live_find", name="ZB_FROM_MOD")
    run.measurements["mod"] = {"loose_file": loose.exists(), "before": before, "after": after, "files": mod["files"]}
    run.check("engine_loads_the_world_from_the_mod_archive", not loose.exists() and json.dumps(after).count("ZB_FROM_MOD") >= 1 and not json.dumps(before.get("objects", [])).count("ZB_FROM_MOD"), json.dumps(run.measurements["mod"])[:500])


def engine_dump():
    """Obiekty świata w pamięci silnika: klasa, nazwa, wizualizacja, pozycja."""
    from zenbridge.binding import parse_dump
    raw("vob_dump")
    return parse_dump((GAME / "System" / "zenbridge-vobdump.tsv").read_bytes())


# Klasa -> (pola do ustawienia, te same pola tak, jak podaje je archiwizator silnika). Klasy bez pól własnych: puste.
ENGINE_CLASSES = {
    "zCZoneReverb": ({"reverbPreset": 5, "reverbWeight": 0.5, "innerRangePerc": 0.25}, {"reverbWeight": 0.5, "innerRangePerc": 0.25}),
    "zCZoneReverbDefault": ({"reverbWeight": 0.75}, {"reverbWeight": 0.75}),
    "zCZoneMusic": ({}, {}),
    "zCTriggerTeleport": ({"triggerTarget": "ZB_DEST", "numCanBeActivated": 3, "sfxTeleport": "MFX_TELEPORT_CAST"}, {"numCanBeActivated": 3}),
    "zCTouchDamage": ({"damage": 7.0, "damageRepeatDelaySec": 2.0}, {"damage": 7, "damageRepeatDelaySec": 2}),
    "zCTouchAnimate": ({}, {}),
    "zCTouchAnimateSound": ({"sfxTouch": "MFX_TELEPORT_CAST"}, {}),
    "zCMusicControler": ({}, {}),
    "oCMobItemSlot": ({"focusName": "MOBNAME_CHEST", "hitpoints": 33, "itemRemoveable": True}, {"hitpoints": 33, "itemRemoveable": 1}),
    "oCDummyVobGenerator": ({}, {}),
    "zCVobWaypoint": ({}, {}),
}


def part_engine_classes(s):
    """Klasy, które zna silnik, a nie zna ZenKit: silnik wczytuje obiekty utworzone przez ZenBridge jako właściwe klasy z właściwymi polami."""
    import scenario_engine_fields as ef
    zb, run = s.zb, s.run
    s.fresh()
    zb.call("refresh_preview")
    raw("class_list")
    listing = GAME / "System" / "zenbridge-class.txt"
    rows = [line.split("\t") for line in listing.read_text(encoding="cp1250").split("\n") if line.strip()]
    listing.unlink()
    creatable = {r[0].split(":")[0] for r in rows if r[3].strip() == "1"}
    spelled = {"zCMoverController": "zCMoverControler", "zCPFXController": "zCPFXControler"}  # ZenKit pisze te nazwy inaczej niż silnik
    ours = {spelled.get(c["name"], c["name"]) for c in zb.call("list_classes")["classes"]}
    runtime = {"oCVisualFX", "oCVisFX_MultiTarget"}  # efekty czasu gry: archiwum nie ma nazwy efektu
    run.check("every_engine_class_can_be_created", creatable == ours | set(ENGINE_CLASSES) | runtime and not ours & set(ENGINE_CLASSES), json.dumps(sorted(creatable ^ (ours | set(ENGINE_CLASSES) | runtime))))

    spots = {}
    for n, (cls, (fields, _)) in enumerate(ENGINE_CLASSES.items()):
        spots[cls] = [-1500.0 + 200 * n, 900.0, -3000.0]
        extra = {"visual": "NW_HARBOUR_BARREL_01.3DS"} if cls == "oCMobItemSlot" else {"half_extents": [40, 40, 40]}
        zb.call("add_engine_object", type=cls, name=f"ZB_E{n}", position=spots[cls], fields=fields, **extra)
    names = {f"ZB_E{n}": cls for n, cls in enumerate(ENGINE_CLASSES)}

    def verify(label):
        seen = {v.name: v for v in engine_dump() if v.name in names}
        run.check(f"engine_has_the_right_classes_{label}", {k: v.cls for k, v in seen.items()} == names, json.dumps({k: v.cls for k, v in seen.items()}))
        run.check(f"engine_has_the_right_positions_{label}", all(close(seen[k].position, spots[c], 0.1) for k, c in names.items() if k in seen) and len(seen) == len(names))
        wrong = {}
        for k, cls in names.items():
            rows = dict(ef.archive(k) or [])
            fields, expected = ENGINE_CLASSES[cls]
            for f, v in {**{f: v for f, v in fields.items() if isinstance(v, str)}, **expected}.items():
                got = rows.get(f)
                if got is None or (got != v if isinstance(v, str) else abs(float(got) - v) > 1e-4):
                    wrong[f"{cls}.{f}"] = (v, got)
        run.check(f"engine_has_the_right_fields_{label}", not wrong, json.dumps(wrong))

    zb.call("refresh_preview", full=True)
    verify("preview")
    run.check("slot_has_its_model", next(v.visual for v in engine_dump() if names.get(v.name) == "oCMobItemSlot").upper().startswith("NW_HARBOUR_BARREL_01"))
    saved = zb.call("save_world", name=f"ZB_ECLS_{os.getpid()}_{int(time.time())}")["path"]
    zb.call("open_world", path=saved)
    zb.call("refresh_preview", full=True)
    verify("saved")
    gone = next(o["object"] for o in zb.call("unknown_objects")["objects"] if o["name"] == "ZB_E0")
    zb.call("remove_unknown_object", object=gone)
    zb.call("refresh_preview", full=True)
    left = {v.name for v in engine_dump()}
    run.check("removed_object_is_gone_from_the_engine", "ZB_E0" not in left and set(names) - {"ZB_E0"} <= left)
    zb.call("undo")
    zb.call("refresh_preview", full=True)
    run.check("undo_brings_it_back_to_the_engine", set(names) <= {v.name for v in engine_dump()})

    # Działanie: zCTriggerTeleport przenosi bohatera do obiektu docelowego; bez niego bohater dochodzi do końca drogi.
    results = {}
    for label in ("without", "with"):
        s.fresh()
        zb.call("add_object", type="zCVobSpot", name="ZB_DEST", position=[-300, 60, -2600])
        if label == "with":
            zb.call("add_engine_object", type="zCTriggerTeleport", name="ZB_TELE", position=[-300, 100, -300], half_extents=[100, 150, 100], fields={"triggerTarget": "ZB_DEST"})
        zb.call("refresh_preview", full=True)
        zb.call("engine_world_time", frozen=False)
        zb.call("engine_hero_teleport", position=[-800, 60, -300])
        time.sleep(1.5)
        zb.call("engine_hero_walk", position=[0, 60, -300])
        path, end = [], time.time() + 8
        while time.time() < end:
            hero = zb.call("engine_hero_position")
            path.append(hero.get("position") or hero.get("pos"))
            time.sleep(0.2)
        results[label] = {"max_x": round(max(p[0] for p in path)), "closest_to_target": round(min(math.dist((p[0], p[2]), (-300, -2600)) for p in path))}
    run.measurements["teleport"] = results
    run.check("teleport_trigger_moves_the_hero", results["with"]["closest_to_target"] < 300 and results["without"]["closest_to_target"] > 1500 and results["without"]["max_x"] > -150, json.dumps(results))


def part_areas(s):
    """Obszary macierzy bez własnego efektu w silniku (8 wyszukiwanie, 12 zasoby, 23 porównanie): wyniki programu równe temu, co silnik ma w pamięci."""
    from collections import Counter
    zb, run = s.zb, s.run
    zb.call("open_world", path=str(sg.WORLD), discard=True)
    zb.call("asset_mount_game", game_dir=str(GAME))
    zb.call("refresh_preview", full=True)
    spelled = {"zCMoverController": "zCMoverControler", "zCPFXController": "zCPFXControler"}

    def objects(**where):
        out = []
        while True:
            page = zb.call("find_objects", limit=1000, offset=len(out), **where)
            out += page["objects"]
            if not page["has_more"]:
                return out

    engine, mine = engine_dump(), objects()
    a, b = Counter((v.cls, v.name.upper()) for v in engine), Counter((spelled.get(o["type"], o["type"]), o["name"].upper()) for o in mine)
    run.measurements["areas"] = {"engine": len(engine), "program": len(mine), "only_engine": dict(Counter(k[0] + " " + (k[1] if k[0] != "oCVisualFX" else "*") for k in (a - b).elements())), "only_program": dict(Counter(" ".join(k) for k in (b - a).elements()))}
    # Silnik sam dokłada w trakcie gry efekty przedmiotów, bohatera i kamery, a znaczniki LEVEL-VOB (geometria poziomu) usuwa po wczytaniu.
    added = {k for k in (a - b) if k[0] != "oCVisualFX" and k not in (("oCNpc", "PC_HERO"), ("zCVob", "ZCAICAMERA"), ("zCVob", "ZB_CAMERA_VOB"))}
    run.check("search_lists_every_engine_object_by_class_and_name", not added and {k[0] for k in (b - a)} <= {"zCVobLevelCompo"} and len(mine) > 7000, json.dumps(run.measurements["areas"])[:600])
    for label, where, test in (("class", {"type": "oCMobContainer"}, lambda v: v.cls == "oCMobContainer"), ("name", {"name_contains": "FP_ROAM"}, lambda v: "FP_ROAM" in v.name.upper())):
        found = Counter((o["name"].upper(), *(round(x) for x in o["position"])) for o in objects(**where))
        wanted = Counter((v.name.upper(), *(round(x) for x in v.position)) for v in engine if test(v))
        run.check(f"search_by_{label}_equals_the_engine", len(wanted) > 10 and sum((found - wanted).values()) + sum((wanted - found).values()) <= len(wanted) // 100, f"{sum(found.values())} / {sum(wanted.values())}")
    centre = next(o["position"] for o in mine if o["type"] == "oCMobContainer")
    near = Counter(o["name"].upper() for o in zb.call("find_near", center=centre, radius=1500, limit=1000)["objects"])
    run.check("search_by_radius_equals_the_engine", near == Counter(v.name.upper() for v in engine if math.dist(v.position, centre) <= 1500) and sum(near.values()) > 20, str(sum(near.values())))

    # Zasoby: silnik trzyma nazwę modelu także wtedy, gdy pliku nie ma, więc rozstrzyga obraz: obiekt bez modelu nie zajmuje ani piksela.
    spot = [centre[0], centre[1] + 2500.0, centre[2]]
    ids = {n: zb.call("add_object", type="zCVob", name=n, position=[spot[0] + dx, spot[1], spot[2]], visual=v)["id"] for n, dx, v in (("ZB_NOMODEL", -150, "ZB_NIE_MA_TAKIEGO.3DS"), ("ZB_MODEL", 150, "NW_HARBOUR_BARREL_01.3DS"))}
    report = zb.call("check_world_assets", limit=5000)
    missing = {str(m.get("visual", m) if isinstance(m, dict) else m).upper() for m in report["missing_list"]}
    zb.call("refresh_preview", full=True)
    engine = engine_dump()
    zb.call("set_camera", position=[spot[0], spot[1] + 100, spot[2] - 500], target=[spot[0], spot[1] + 50, spot[2]])
    time.sleep(1)
    pixels = {n: zb.call("object_visibility", id=i)["visible_pixels"] for n, i in ids.items()}
    run.check("missing_model_is_reported_and_draws_nothing_in_the_game", missing == {"ZB_NIE_MA_TAKIEGO.3DS"} and pixels["ZB_MODEL"] > 2000 and pixels["ZB_NOMODEL"] < pixels["ZB_MODEL"] // 20, json.dumps({"brak": sorted(missing)[:8], "piksele": pixels}))

    # Porównanie: raport różnic równy różnicy dwóch stanów pamięci silnika.
    moved = next(o for o in mine if o["type"] == "zCVobSpot" and o["name"])
    deleted = next(o for o in mine if o["type"] == "oCItem" and o["children_count"] == 0 and sum(x["name"] == o["name"] for x in mine) > 1)  # nazwa się powtarza
    zb.call("move_object", id=moved["id"], position=[0.0, 300.0, 0.0], relative=True)
    zb.call("delete_object", id=deleted["id"])
    zb.call("refresh_preview", full=True)
    state = lambda dump: Counter((v.cls, v.name.upper(), *(round(x) for x in v.position)) for v in dump if v.cls != "oCVisualFX" and v.name != "ZB_CAMERA_VOB")  # noqa: E731
    before, after = state(engine), state(engine_dump())
    place = lambda o, p: (o["type"], o["name"].upper(), *(round(x) for x in p))  # noqa: E731
    target = [moved["position"][0], moved["position"][1] + 300.0, moved["position"][2]]
    delta = [op for op in zb.call("compare_with", path=str(sg.WORLD))["ops"] if not str(op.get("name", "")).startswith("ZB_")]
    told = {(op["op"], op["key"].split("#")[0], op.get("field")) for op in delta}
    where = next((op["old"]["position"] for op in delta if op["op"] == "remove"), [0, 0, 0])
    run.measurements["compare"] = {"report": sorted(map(str, told)), "engine_gone": [list(k) for k in before - after], "engine_new": [list(k) for k in after - before]}
    run.check("difference_report_equals_the_difference_in_the_engine",
              before - after == Counter([place(moved, moved["position"]), place(deleted, deleted["position"])]) and after - before == Counter([place(moved, target)]) and close(where, deleted["position"], 0.1)
              and told - {("set", f"zCVobSpot|{moved['name']}", "bbox")} == {("set", f"zCVobSpot|{moved['name']}", "position"), ("remove", f"oCItem|{deleted['name']}", None)}, json.dumps(run.measurements["compare"]))


PARTS = {"engine_classes": part_engine_classes, "areas": part_areas, "camera": part_camera, "mover": part_mover, "trigger": part_trigger, "materials": part_materials, "merge": part_merge, "annotate": part_annotate, "light_switch": part_light_switch, "pick": part_pick, "original_movers": part_original_movers, "view": part_view, "mod": part_mod}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", help="części po przecinku: " + ",".join(PARTS))
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = dp.ROOT / "build" / "app-editing-tools" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    s = Scene(run, None)
    old_hash, world_hash, ini_hash = sa.sha256(dp.GAME_DLL), sa.sha256(sg.WORLD), sa.ini_baseline()
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(dp.GAME_DLL, backup)
    shutil.copy2(dp.NEW_DLL, dp.GAME_DLL)
    env = dict(os.environ, PYTHONPATH=str(dp.ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    sys.path.insert(0, str(dp.ROOT / "src" / "app"))
    s.cleanup, s.stopped = [], False

    def restart():
        s.program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=dp.ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        hello = json.loads(s.program.stdout.readline())
        s.zb, s.stopped = sa.Client(hello["url"], hello["token"]), False
        s.zb.timeout = 3600
    s.restart = restart
    try:
        restart()
        s.house()
        for name, part in PARTS.items():
            if args.only and name not in args.only.split(","):
                continue
            run.step(name)
            try:
                part(s)
            except Exception as e:  # noqa: BLE001  jedna część nie przerywa pozostałych
                import traceback
                traceback.print_exc()
                run.check(f"{name}_completed", False, f"{type(e).__name__}: {e}"[:600])
    finally:
        try:
            if not s.stopped:
                s.zb.call("shutdown")
        except Exception:  # noqa: BLE001
            pass
        try:
            s.program.wait(timeout=120)
        except subprocess.TimeoutExpired:
            s.program.kill()
        time.sleep(2)
        for item in s.cleanup:
            shutil.rmtree(item, ignore_errors=True) if item.is_dir() else item.unlink(missing_ok=True)
        for item in (dp.ROOT / "sandbox/zenbridge/saves").glob("ZB*"):
            if f"{os.getpid()}" in item.name:
                item.unlink()
        rl.restore_dll(backup, old_hash)
        run.check("previous_dll_restored", sa.sha256(dp.GAME_DLL) == old_hash)
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
        run.check("source_world_unchanged", sa.sha256(sg.WORLD) == world_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "only": args.only, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} -> {out_dir}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
