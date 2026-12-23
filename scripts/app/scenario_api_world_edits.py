#!/usr/bin/env python3
"""Skutki pozostałych poleceń zmieniających świat potwierdzone w prawdziwym Gothic II (kopia testowa, NEWWORLD).

Uzupełnia scenario_api_engine.py o polecenia, które wcześniej miały tylko test bez gry: array_objects, reparent_object, bulk_reparent,
camera_add_frame, camera_remove_frame, presety świateł (create, set, from_vob, import z pliku silnika, apply), scatter_objects,
populate_region, copy_from_world, changeset_apply, repair_world, suggest_waypoints(apply), waynet_import, set_waypoint,
connect_waypoints, disconnect_waypoints, remove_waypoint, merge_waypoints, rename_waypoints_prefix. Do tego odczyt archiwizatorem silnika:
7 pól zCVob i 7 pól dekalu (FIELDS) oraz zawartość kontenera (container_set_items).

Przebieg: stan A (obiekty wyjściowe) -> edycje -> stan B -> cofnięcie (silnik musi pokazać dokładnie A) -> ponowienie (dokładnie B)
-> zapis, ponowne otwarcie z dysku, pełne wczytanie (nadal B). Stan to odczyty z procesu gry: vob_info (rodzic w drzewie, zasięg i
kolor światła), cscam_state (liczba klatek), engine_find (pozycje), engine_waypoint (pozycja, sąsiedzi), promień silnika w dół
(wysokość gruntu). Oczekiwania są policzone z parametrów polecenia, nie z odpowiedzi programu.

set_polygon_material, set_polygon_uv, transform_uv: program celowo nie przekazuje silnikowi tak zmienionej siatki; scenariusz sprawdza,
że podgląd i zapis są odrzucane, a po cofnięciu podgląd działa. Ich efektu w grze NIE potwierdza.

  python scripts/app/scenario_api_world_edits.py
Wynik: build/app-api-world-edits/<znacznik>/result.json
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diag_light_sectors as dl  # noqa: E402  (raw_call: polecenie wprost do wtyczki)
import scenario_agent as sa  # noqa: E402

ROOT, BARREL = sa.ROOT, sa.BARREL
SAVES = ROOT / "sandbox" / "zenbridge" / "saves"
OTHER = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN"
IGNORE_VOBS = 2 | 32  # zTRACERAY_VOB_IGNORE | zTRACERAY_STAT_POLY
WAYPOINT_RAY = 0x821  # flagi z zCWaypoint::CorrectHeight (Gothic2.exe 0x7B00A0): siatka i obiekty z kolizją, bez postaci


def near(a, b, tol=0.6):
    return bool(a) and bool(b) and len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(a, b))


def short(x):
    return json.dumps(x, ensure_ascii=False)[:400]


def refused(zb, command, **params):
    try:
        zb.call(command, **params)
    except sa.ApiError as e:
        return e.code
    return None


# pole w API, wartość, pole w archiwum silnika, oczekiwane liczby
FIELDS = [("sprite_camera_facing_mode", 1, "visualCamAlign", [1]), ("anim_mode", 1, "visualAniMode", [1]), ("anim_strength", 0.5, "visualAniModeStrength", [0.5]),
          ("far_clip_scale", 1.5, "vobFarClipZScale", [1.5]), ("dynamic_shadows", 1, "dynShadow", [1]), ("bias", 3, "zbias", [3]), ("ambient", True, "isAmbient", [1]),
          ("decal_dimension", [40.0, 60.0], "decalDim", [40.0, 60.0]), ("decal_offset", [5.0, 7.0], "decalOffset", [5.0, 7.0]), ("decal_two_sided", True, "decal2Sided", [1]),
          ("decal_alpha_func", 3, "decalAlphaFunc", [3]), ("decal_tex_ani_fps", 12.0, "decalTexAniFPS", [12.0]), ("decal_alpha_weight", 128, "decalAlphaWeight", [128]),
          ("decal_ignore_daylight", True, "ignoreDayLight", [1])]


class Engine:
    """Odczyty z procesu gry."""

    def __init__(self, zb):
        self.zb = zb

    def info(self, name):
        r = dl.raw_call(f"vob_info {name}")
        return r if r.get("found") else None

    def positions(self, name):
        return sorted([round(c, 1) for c in o["position"]] for o in self.zb.call("engine_find", name=name)["objects"])

    def waypoint(self, name):
        w = self.zb.call("engine_waypoint", name=name)
        return {"position": [round(c, 1) for c in w["position"]], "neighbours": sorted(n.upper() for n in w["neighbours"])} if w["found"] else None

    def camera(self, name):
        r = dl.raw_call(f"cscam_state {name}")
        return [r["pos_keys"], r["target_keys"]] if r.get("found") else None

    def archive(self, name):
        """Obiekt zapisany archiwizatorem silnika (wartości z pamięci gry): {pole: wartość tekstowa}. Cieknie pamięć, więc tylko kilka razy."""
        r = dl.raw_call(f"vob_archive {name}")
        if not r.get("found"):
            return {}
        path = dl.GAME_DLL.parent.parent.parent / r["file"]  # katalog roboczy procesu gry = katalog główny kopii
        text = path.read_text(encoding="cp1250", errors="replace")
        path.unlink()
        return {m[0]: m[1].strip() for m in re.findall(r"^\s*(\w+)=[^:\n]*:(.*)$", text, re.M)}

    def ground(self, x, y, z):
        """Wysokość gruntu według silnika pod punktem (bez VObów)."""
        r = dl.raw_call(f"raycast {x} {y + 60.0} {z} 0 -400 0 {IGNORE_VOBS}")
        return r["point"][1] if r.get("hit") else None


def on_waynet(eng, got, pos):
    """Pozycja waypointu w silniku: X i Z z polecenia, a wysokość silnik sam ustawia na grunt + 50 (docs/HANDOVER_PL.md; tak samo leżą
    oryginalne punkty NEWWORLD). Grunt mierzy promień silnika."""
    ground = eng.ground(*pos)
    return ground is not None and near(got["position"], [pos[0], ground + 50.0, pos[2]])


def snapshot(eng, ctx):
    """Pełny zestaw obserwacji; ten sam dla A, B, po cofnięciu, po ponowieniu i po ponownym otwarciu."""
    state = {"objects": {n: eng.positions(n) for n in ctx["object_names"]}, "waypoints": {n: eng.waypoint(n) for n in ctx["waypoint_names"]}}
    state["parents"] = {n: (eng.info(n) or {}).get("parent") for n in ("ZB_X_C1", "ZB_X_C2", "ZB_X_C3", "ZB_X_OUT")}
    state["lights"] = {}
    for n in ("ZB_X_L1", "ZB_X_L2", "ZB_X_L3", "ZB_X_L4"):
        light = (eng.info(n) or {}).get("light") or {}
        state["lights"][n] = [light.get("range"), light.get("color")]
    # Preset AURA ma listę kolorów, więc chwilowy kolor L4 zmienia się w czasie; porównujemy całą listę zapisaną w obiekcie silnika.
    state["lights"]["ZB_X_L4"][1] = eng.archive("ZB_X_L4").get("colorAniList")
    state["camera_keys"] = eng.camera("ZB_X_CAM")
    return state


def differences(a, b):
    return [f"{part}.{k}: {a[part][k]} != {b[part][k]}" for part in a if isinstance(a[part], dict) for k in a[part] if a[part][k] != b[part][k]] + \
        ([f"camera_keys: {a['camera_keys']} != {b['camera_keys']}"] if a["camera_keys"] != b["camera_keys"] else [])


def rewind(zb):
    n = 0
    while zb.call("changes")["changes"]:
        zb.call("undo")
        n += 1
    return n


def prepare(run, zb, ctx):
    """Bez gry: obiekt źródłowy w drugim świecie i zestaw zmian względem oryginału."""
    run.step("przygotowanie: obiekt z OLDWORLD i zestaw zmian")
    zb.call("open_world", path=str(OTHER))
    named = [o for o in zb.call("find_objects", type="zCVobSpot", limit=1000)["objects"] if o["name"] and " " not in o["name"]]
    ctx["foreign"] = {"id": named[0]["id"], "name": named[0]["name"], "position": named[0]["position"]}
    zb.call("open_world", path=str(sa.WORLD), discard=True)
    site = sa.Site(zb)
    mobs = [o for o in zb.call("find_objects", type="oCMobInter", limit=2000)["objects"] if o["name"] and " " not in o["name"]]
    names = [o["name"] for o in mobs]
    known = next(o for o in mobs if names.count(o["name"]) == 1 and zb.call("find_objects", name_contains=o["name"], limit=10)["total_matches"] == 1)
    ctx["known"] = {"name": known["name"], "position": known["position"]}
    zb.call("add_object", type="zCVob", name="ZB_X_CS", position=[site.x - 200.0, site.ground + 55.0, site.z], visual=BARREL)
    zb.call("move_object", id=known["id"], position=[0.0, 37.0, 0.0], relative=True)
    ctx["changeset"] = zb.call("compare_with", path=str(sa.WORLD))
    ops = ctx["changeset"]["ops"]
    run.measurements["changeset_ops"] = [{k: v for k, v in o.items() if k in ("op", "kind", "key", "field", "name")} for o in ops]
    kinds = [o.get("op") or o.get("kind") for o in ops]
    keys = {o["key"] for o, k in zip(ops, kinds) if k == "set"}
    run.check("changeset_has_only_the_two_edits", kinds.count("add") == 1 and set(kinds) == {"add", "set"} and len(keys) == 1, short(run.measurements["changeset_ops"]))
    rewind(zb)
    return site


def stage_a(zb, site, ctx):
    x, y, z = site.x, site.ground + 55.0, site.z
    ctx["at"] = (x, y, z)

    def add(name, dx, dz, kind="zCVob", **extra):
        ctx["ids"][name] = zb.call("add_object", type=kind, name=name, position=[x + dx, y, z + dz], **extra)["id"]

    add("ZB_X_ARR", 0, 0, visual=BARREL)
    add("ZB_X_PARENT", 0, 200, visual=BARREL)
    for k in (1, 2, 3):
        add(f"ZB_X_C{k}", 60 * k, 200, visual=BARREL)
    add("ZB_X_OUT", -60, 200, visual=BARREL, parent_id=ctx["ids"]["ZB_X_PARENT"])
    for k in (1, 2, 3, 4):
        add(f"ZB_X_L{k}", 60 * k, 300, "zCVobLight")
        zb.call("set_property", id=ctx["ids"][f"ZB_X_L{k}"], field="range", value=300.0)
    add("ZB_X_CAM", 0, 400, "zCCSCamera")
    for t in (0.0, 1.0):
        zb.call("camera_add_frame", id=ctx["ids"]["ZB_X_CAM"], frame={"position": [x + 100 * t, y, z + 400], "time": t})
    zb.call("camera_add_frame", id=ctx["ids"]["ZB_X_CAM"], frame={"position": [x, y, z], "time": 0.0}, target=True)
    spots = {"ZB_XP_1": (0, -100), "ZB_XP_2": (100, -100), "ZB_XM_KEEP": (0, -200), "ZB_XM_DROP": (50, -200), "ZB_XM_FAR": (150, -200),
             "ZB_XD_1": (0, -300), "ZB_XD_2": (100, -300), "ZB_XD_3": (200, -300), "ZB_XV": (300, -300), "ZB_XS": (300, -200),
             "ZB_XC_A": (0, -400), "ZB_XC_B": (0.4, -400), "ZB_XC_C": (150, -400)}
    ctx["spots"] = {n: [x + dx, y, z + dz] for n, (dx, dz) in spots.items()}
    edges = [("ZB_XP_1", "ZB_XP_2"), ("ZB_XM_DROP", "ZB_XM_FAR"), ("ZB_XD_1", "ZB_XD_2"), ("ZB_XD_2", "ZB_XD_3"), ("ZB_XV", "ZB_XD_3"),
             ("ZB_XS", "ZB_XD_3"), ("ZB_XC_B", "ZB_XC_C")]
    zb.call("waynet_import", data={"format": "zenbridge-waynet-1", "nodes": [{"name": n, "position": p} for n, p in ctx["spots"].items()],
                                   "edges": [{"a": a, "b": b} for a, b in edges]})
    ctx["edges"] = edges
    # pola, których audyt 2026-12-20 nie uznał za potwierdzone: 7 pól zCVob, 7 pól dekalu, zawartość kontenera
    add("ZB_X_BOX", -120, 300, "oCMobContainer", visual="CHESTBIG_OCCHESTMEDIUM.MDS")
    zb.call("container_set_items", id=ctx["ids"]["ZB_X_BOX"], items=[{"instance": "ITFO_APPLE", "count": 3}, {"instance": "ITMI_GOLD", "count": 7}])
    add("ZB_X_DECAL", -120, 400, visual="FLAME.TGA")
    for field, value, _, _ in FIELDS:
        zb.call("set_property", id=ctx["ids"]["ZB_X_DECAL"], field=field, value=value)


def check_fields(run, eng, label):
    decal, box = eng.archive("ZB_X_DECAL"), eng.archive("ZB_X_BOX")
    run.measurements[f"engine_archive_{label}"] = {"decal": decal, "box": box}
    for field, _, key, want in FIELDS:
        got = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", decal.get(key, ""))]
        run.check(f"{label}_engine_{field}", near(got, want, 0.01), f"{key}={decal.get(key)}")
    items = sorted(i.strip().upper() for i in re.split(r"[,;]", box.get("contains", "")) if i.strip())
    run.check(f"{label}_engine_container_items", items == ["ITFO_APPLE:3", "ITMI_GOLD:7"], str(box.get("contains")))


def check_a(run, eng, state, ctx):
    x, y, z = ctx["at"]
    for name, pos in ctx["spots"].items():
        want = sorted({b if a == name else a for a, b in ctx["edges"] if name in (a, b)})
        got = state["waypoints"][name]
        run.check(f"waynet_import_{name}", got is not None and on_waynet(eng, got, pos) and got["neighbours"] == want, short(got))
    run.check("A_children_are_not_under_parent", all(state["parents"][f"ZB_X_C{k}"] not in (None, "ZB_X_PARENT") for k in (1, 2, 3)) and state["parents"]["ZB_X_OUT"] == "ZB_X_PARENT", short(state["parents"]))
    run.check("A_light_ranges", all(v[0] == 300.0 for v in state["lights"].values()), short(state["lights"]))
    run.check("A_camera_has_2_position_and_1_target_frames", state["camera_keys"] == [2, 1], short(state["camera_keys"]))
    run.check("A_known_object_at_original_position", near(state["objects"][ctx["known"]["name"]][0], ctx["known"]["position"]), short(state["objects"][ctx["known"]["name"]]))


def stage_b(run, zb, ctx):
    ids, (x, y, z) = ctx["ids"], ctx["at"]
    zb.call("array_objects", targets={"ids": [ids["ZB_X_ARR"]]}, count=3, offset=[-60.0, 0.0, 0.0])
    zb.call("reparent_object", id=ids["ZB_X_C1"], new_parent_id=ids["ZB_X_PARENT"])
    zb.call("bulk_reparent", targets={"ids": [ids["ZB_X_C2"], ids["ZB_X_C3"]]}, new_parent_id=ids["ZB_X_PARENT"])
    zb.call("reparent_object", id=ids["ZB_X_OUT"])
    cam = ids["ZB_X_CAM"]
    for t in (2.0, 3.0):
        zb.call("camera_add_frame", id=cam, frame={"position": [x + 100 * t, y, z + 400], "time": t})
    zb.call("camera_remove_frame", id=cam, index=0)
    zb.call("camera_add_frame", id=cam, frame={"position": [x, y, z + 50], "time": 2.0}, target=True)
    # światła: L1 z presetu po light_preset_set, L2 nietknięte, L3 z presetu pobranego ze światła L1, L4 z pliku presetów silnika
    zb.call("light_preset_create", name="ZB_X_LP", overrides={"range": 777.0, "color": [10, 20, 30, 255]})
    zb.call("light_preset_set", name="ZB_X_LP", field="range", value=900.0)
    zb.call("light_preset_apply", name="ZB_X_LP", ids=[ids["ZB_X_L1"]])
    zb.call("light_preset_create", name="ZB_X_LP2")
    zb.call("light_preset_from_vob", name="ZB_X_LP2", from_id=ids["ZB_X_L1"])
    zb.call("light_preset_apply", name="ZB_X_LP2", ids=[ids["ZB_X_L3"]])
    zb.call("light_presets_import_engine", overwrite=True)
    zb.call("light_preset_apply", name="AURA", ids=[ids["ZB_X_L4"]])
    # rozmieszczanie
    area = {"center": [x, z], "radius": 600.0}
    ctx["scattered"] = [f"ZB_X_SC_{k}" for k in range(5)]
    zb.call("scatter_objects", type="zCVob", name_prefix="ZB_X_SC", count=5, area=area, seed=3, visual=BARREL, min_spacing=100.0)
    ctx["populated"] = [f"ZB_X_POP_{k}" for k in range(5)]
    zb.call("populate_region", area=area, layers=[{"name": "ZB_X_POP", "assets": [{"visual": BARREL}], "count": 5, "min_spacing": 100.0}], seed=9)
    f = ctx["foreign"]
    ctx["copy_target"] = [x + 250.0, y, z + 100.0]
    zb.call("copy_from_world", path=str(OTHER), ids=[f["id"]], offset=[t - p for t, p in zip(ctx["copy_target"], f["position"])])
    zb.call("changeset_apply", changeset=ctx["changeset"])
    # WayNet
    planned = [zb.call("repair_world", codes=["close_waypoints"], include_unsafe=True, dry_run=True)["planned_fixes"]]
    zb.call("repair_world", codes=["close_waypoints"], include_unsafe=True)
    planned.append(zb.call("repair_world", codes=["close_waypoints"], include_unsafe=True, dry_run=True)["planned_fixes"])
    run.measurements["repair_planned_before_after"] = planned
    zb.call("rename_waypoints_prefix", from_prefix="ZB_XP_", to_prefix="ZB_XR_")
    zb.call("merge_waypoints", keep="ZB_XM_KEEP", drop="ZB_XM_DROP")
    zb.call("disconnect_waypoints", a="ZB_XD_1", b="ZB_XD_2")
    zb.call("connect_waypoints", a="ZB_XD_1", b="ZB_XD_3")
    zb.call("remove_waypoint", name="ZB_XV")
    zb.call("set_waypoint", name="ZB_XS", field="position", value=[x + 340.0, y + 10.0, z - 220.0])
    plan = zb.call("suggest_waypoints", area={"min": [x - 1500, z - 1500], "max": [x + 1500, z + 1500]}, spacing=400.0, name_prefix="ZB_XG", apply=True)
    ctx["suggested"] = {"points": {p["name"]: p["position"] for p in plan["proposed_waypoints"]}, "edges": [(e["a"], e["b"]) for e in plan["proposed_edges"]]}


def check_b(run, eng, a, b, ctx):
    x, y, z = ctx["at"]
    objects, wps = b["objects"], b["waypoints"]
    want = [[x - 60.0 * k, y, z] for k in (3, 2, 1, 0)]
    run.check("array_objects_engine_positions", len(objects["ZB_X_ARR"]) == 4 and all(near(p, q) for p, q in zip(objects["ZB_X_ARR"], want)), short(objects["ZB_X_ARR"]))
    run.check("reparent_object_engine_parent", b["parents"]["ZB_X_C1"] == "ZB_X_PARENT", short(b["parents"]))
    run.check("bulk_reparent_engine_parents", b["parents"]["ZB_X_C2"] == b["parents"]["ZB_X_C3"] == "ZB_X_PARENT", short(b["parents"]))
    run.check("reparent_object_to_root_engine_parent", b["parents"]["ZB_X_OUT"] not in (None, "ZB_X_PARENT"), short(b["parents"]))
    run.check("reparent_keeps_world_positions", all(near(objects[n][0], a["objects"][n][0]) for n in ("ZB_X_C1", "ZB_X_C2", "ZB_X_C3", "ZB_X_OUT")))
    run.check("camera_frames_engine_counts", b["camera_keys"] == [3, 2], short(b["camera_keys"]))
    run.check("light_preset_apply_engine_range_and_color", b["lights"]["ZB_X_L1"] == [900.0, [10, 20, 30]], short(b["lights"]["ZB_X_L1"]))
    run.check("light_preset_apply_leaves_other_light", b["lights"]["ZB_X_L2"] == a["lights"]["ZB_X_L2"], short(b["lights"]["ZB_X_L2"]))
    run.check("light_preset_from_vob_engine_range_and_color", b["lights"]["ZB_X_L3"] == [900.0, [10, 20, 30]], short(b["lights"]["ZB_X_L3"]))
    run.check("light_presets_import_engine_applied_range_and_colors", b["lights"]["ZB_X_L4"] == [3000.0, "(0 0 128) (0 128 255) (0 200 100)"] and
              a["lights"]["ZB_X_L4"][1] == "", short([a["lights"]["ZB_X_L4"], b["lights"]["ZB_X_L4"]]))  # wartości AURA z LIGHTPRESETS.ZEN gry
    for label, names in (("scatter_objects", ctx["scattered"]), ("populate_region", ctx["populated"])):
        spots = [objects[n][0] if len(objects[n]) == 1 else None for n in names]
        run.check(f"{label}_engine_has_each_object_once", all(spots) and all(not a["objects"][n] for n in names), short(spots))
        if all(spots):
            heights = [eng.ground(*p) for p in spots]
            run.check(f"{label}_on_engine_ground", all(h is not None and abs(p[1] - h) < 2.0 for p, h in zip(spots, heights)), short(list(zip([p[1] for p in spots], heights))))
            run.check(f"{label}_inside_area_and_spaced", all((p[0] - x) ** 2 + (p[2] - z) ** 2 <= 601.0 ** 2 for p in spots) and
                      all((p[0] - q[0]) ** 2 + (p[2] - q[2]) ** 2 >= 99.0 ** 2 for i, p in enumerate(spots) for q in spots[i + 1:]), short(spots))
    name = ctx["foreign"]["name"]
    run.check("copy_from_world_engine_position", len(objects[name]) == len(a["objects"][name]) + 1 and any(near(p, ctx["copy_target"]) for p in objects[name]), short(objects[name][:5]))
    known, start = ctx["known"]["name"], ctx["known"]["position"]
    run.check("changeset_apply_engine_added_object", len(objects["ZB_X_CS"]) == 1 and not a["objects"]["ZB_X_CS"] and near(objects["ZB_X_CS"][0], [x - 200.0, y, z]), short(objects["ZB_X_CS"]))
    run.check("changeset_apply_engine_moved_object", near(objects[known][0], [start[0], start[1] + 37.0, start[2]]), short(objects[known]))
    before, after = run.measurements["repair_planned_before_after"]
    left = [n for n in ("ZB_XC_A", "ZB_XC_B") if wps[n]]
    run.check("repair_world_engine_one_of_two_close_points_left", before >= 1 and after < before and len(left) == 1 and
              [n for n in wps[left[0]]["neighbours"] if n not in ctx["suggested"]["points"]] == ["ZB_XC_C"], f"{before}->{after} {left}")  # suggest_waypoints może dołączyć nowe punkty
    run.check("rename_waypoints_prefix_engine", wps["ZB_XP_1"] is None and wps["ZB_XP_2"] is None and wps["ZB_XR_1"] is not None and wps["ZB_XR_1"]["neighbours"] == ["ZB_XR_2"] and on_waynet(eng, wps["ZB_XR_1"], ctx["spots"]["ZB_XP_1"]), short(wps["ZB_XR_1"]))
    run.check("merge_waypoints_engine", wps["ZB_XM_DROP"] is None and wps["ZB_XM_KEEP"]["neighbours"] == ["ZB_XM_FAR"], short(wps["ZB_XM_KEEP"]))
    run.check("disconnect_and_connect_waypoints_engine", "ZB_XD_2" not in wps["ZB_XD_1"]["neighbours"] and "ZB_XD_3" in wps["ZB_XD_1"]["neighbours"], short(wps["ZB_XD_1"]))
    run.check("remove_waypoint_engine", wps["ZB_XV"] is None and "ZB_XV" not in wps["ZB_XD_3"]["neighbours"], short(wps["ZB_XD_3"]))
    run.check("set_waypoint_engine_position", on_waynet(eng, wps["ZB_XS"], [x + 340.0, y + 10.0, z - 220.0]) and "ZB_XD_3" in wps["ZB_XS"]["neighbours"], short(wps["ZB_XS"]))
    points, edges = ctx["suggested"]["points"], ctx["suggested"]["edges"]
    heights = {n: eng.ground(*p) for n, p in points.items()}
    run.measurements["suggested"] = {n: {"planned": p, "engine": wps[n], "engine_ground": heights[n]} for n, p in points.items()}
    # Silnik zostawia punkt na zaplanowanej wysokości, chyba że stoi tam niski obiekt z kolizją (pień): wtedy punkt trafia na obiekt + 50.
    moved = {n: [p, wps[n] and wps[n]["position"]] for n, p in points.items() if not wps[n] or not near(wps[n]["position"], p)}
    on_object = {n for n, (p, got) in moved.items() if got and near(got[::2], p[::2]) and 0 < got[1] - p[1] <= 50.0 and
                 near([dl.raw_call(f"raycast {p[0]} {p[1]} {p[2]} 0 -1000 0 {WAYPOINT_RAY}").get("point", [0, 0])[1] + 50.0], [got[1]])}
    run.check("suggest_waypoints_engine_points", len(points) >= 5 and set(moved) == on_object and len(moved) * 5 <= len(points), short({"points": len(points), "on_objects": sorted(on_object), "moved": moved}))
    run.check("suggest_waypoints_engine_edges", len(edges) >= 1 and all((q.upper() in wps[p]["neighbours"]) if p in points else (p.upper() in wps[q]["neighbours"]) for p, q in edges), str(len(edges)))
    run.check("suggest_waypoints_on_engine_ground", len(points) >= 5 and all(h is not None and abs(points[n][1] - 50.0 - h) < 2.0 for n, h in heights.items()), short({n: [round(points[n][1], 1), h] for n, h in heights.items()}))


def low_level_mesh(run, zb):
    run.step("polecenia niskiego poziomu na siatce: odmowa podglądu i zapisu, powrót po cofnięciu")
    poly = zb.call("find_polygons", limit=1)["items"][0]
    index, other = poly["polygon"], 1 if poly["material"] != 1 else 2
    for command, params in (("set_polygon_material", {"polygons": [index], "material": other}), ("transform_uv", {"polygons": [index], "offset": [0.25, 0.0]}),
                            ("set_polygon_uv", {"polygon": index, "uv": [[0.1 * k, 0.2] for k in range(poly["vertex_count"])]})):
        zb.call(command, **params)
        codes = [refused(zb, "refresh_preview"), refused(zb, "save_world", name=f"zb-x-lowlevel-{os.getpid()}")]
        run.check(f"{command}_preview_and_save_refused", codes == ["mesh_reserialization_blocked"] * 2, str(codes))
        zb.call("undo")
        run.check(f"{command}_undo_preview_works", refused(zb, "refresh_preview") is None)


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-api-world-edits" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    hashes, ini_hash = {p: sa.sha256(p) for p in (sa.WORLD, OTHER)}, sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    name = f"api-world-edits-{os.getpid()}"
    ctx = {"ids": {}}
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        eng = Engine(zb)
        site = prepare(run, zb, ctx)
        stage_a(zb, site, ctx)
        ctx["object_names"] = [n for n in ctx["ids"]] + ["ZB_X_CS", ctx["known"]["name"], ctx["foreign"]["name"]] + [f"ZB_X_{p}_{k}" for p in ("SC", "POP") for k in range(5)]
        ctx["waypoint_names"] = list(ctx["spots"]) + ["ZB_XR_1", "ZB_XR_2"]

        run.step("stan A w silniku")
        zb.call("refresh_preview")
        a = snapshot(eng, ctx)
        check_a(run, eng, a, ctx)
        check_fields(run, eng, "A")

        run.step("edycje i stan B w silniku")
        revision = zb.call("status")["world"]["revision"]
        stage_b(run, zb, ctx)
        ctx["waypoint_names"] += list(ctx["suggested"]["points"])
        a["waypoints"].update({n: None for n in ctx["suggested"]["points"]})
        sync = zb.call("refresh_preview")["sync"]
        b = snapshot(eng, ctx)
        check_b(run, eng, a, b, ctx)
        run.measurements.update({"sync_b": sync, "state_a": a, "state_b": b, "revision_before_b": revision})

        run.step("cofnięcie: silnik wraca do A")
        undone = 0
        while zb.call("status")["world"]["revision"] != revision and undone < 60:
            zb.call("undo")
            undone += 1
        zb.call("refresh_preview")
        diff = differences(a, snapshot(eng, ctx))
        run.check("undo_engine_state_equals_A", undone > 15 and not diff, f"cofnięć {undone}; {diff[:4]}")
        run.step("ponowienie: silnik wraca do B")
        for _ in range(undone):
            zb.call("redo")
        zb.call("refresh_preview")
        diff = differences(b, snapshot(eng, ctx))
        run.check("redo_engine_state_equals_B", not diff, str(diff[:4]))

        run.step("zapis, ponowne otwarcie z dysku i pełne wczytanie: nadal B")
        saved = zb.call("save_world", name=name)
        run.check("save_verified", saved["verified"], short(saved.get("verification", {})))
        zb.call("open_world", path=saved["path"], discard=True)
        run.measurements["sync_reopened"] = zb.call("refresh_preview", full=True)["sync"]
        diff = differences(b, snapshot(eng, ctx))
        run.check("reopened_engine_state_equals_B", not diff, str(diff[:4]))
        check_fields(run, eng, "reopened")
        low_level_mesh(run, zb)
        zb.call("shutdown")
        program.wait(timeout=60)
        run.check("program_exited", program.returncode == 0, f"exit={program.returncode}")
    except Exception as e:  # noqa: BLE001  (wynik zapisujemy także przy błędzie)
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        if program.poll() is None:
            try:  # zwykłe zamknięcie, żeby program sam przywrócił Gothic.ini; zabicie zostawia to następnemu startowi
                zb.call("shutdown")
                program.wait(timeout=60)
            except Exception:  # noqa: BLE001
                program.kill()
                program.wait(timeout=15)
        for path in SAVES.glob(f"{name}*"):
            path.unlink()
    run.check("source_worlds_unchanged", all(sa.sha256(p) == h for p, h in hashes.items()))
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {(out_dir / 'result.json').relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
