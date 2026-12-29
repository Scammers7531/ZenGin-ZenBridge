#!/usr/bin/env python3
"""Weryfikacja API dla agentów w prawdziwym Gothic II, na kopii Khorinis, wyłącznie przez publiczne HTTP.

Sprawdza: kompletność describe, synchronizację podglądu na żywo (i jej zgodność z pełnym wczytaniem), klatkę z opisem,
mapowanie pikseli przy kilku kamerach i rozdzielczościach, widoczność i zasłonięcie, automatyczne kadrowanie, podgląd
modeli, ocenę miejsca, automatyczne rozmieszczenie obiektów, polecenia symulacji oraz wybrane polecenia backendu.

  python scripts/app/scenario_agent.py            -> build/app-agent-scenario/<znacznik>/result.json + klatki PNG
  python scripts/app/scenario_agent.py --only mapping,placement
"""
import argparse
import atexit
import hashlib
import http.client
import ctypes
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
WORLD = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/NEWWORLD/NEWWORLD.ZEN"
INI = ROOT / "sandbox/native-regression/game/System/Gothic.ini"
INI_BACKUP = INI.with_name("Gothic.ini.zenbridge-backup")


def keep_original(path, backup, timeout=30.0):
    """Kopiuje plik kopii testowej przed podmianą i gwarantuje jego przywrócenie przy końcu procesu.

    Zwykle scenariusz sam przywraca plik w `finally`. Ta funkcja działa także wtedy, gdy tam nie dotarł: serwer nie wystartował
    przed `try` albo wyjątek przerwał sprzątanie. Gra może chwilę trzymać plik po zakończeniu, dlatego ponawiamy."""
    shutil.copy2(path, backup)

    def restore():
        deadline = time.time() + timeout
        while True:
            try:
                if not os.path.exists(path) or sha256(path) != sha256(backup):
                    shutil.copy2(backup, path)
                return
            except OSError as e:
                if time.time() > deadline:
                    print(f"UWAGA: nie przywrócono {path} ({e}); oryginał jest w {backup}", file=sys.stderr, flush=True)
                    return
                time.sleep(0.5)

    atexit.register(restore)


def ini_baseline():
    """Skrót Gothic.ini kopii testowej, od którego scenariusz liczy „przywrócony”.

    Program (EngineBackend) kopiuje Gothic.ini przed uruchomieniem gry i przywraca go po jej zakończeniu; po zabiciu serwera
    zostaje plik Gothic.ini.zenbridge-backup, który następny start serwera przywraca. Skrót policzony PRZED tym startem opisywał
    więc stan, który serwer zaraz nadpisywał, i test „gothic_ini_restored” padał mimo poprawnego przywracania (przyczyna porażki
    58/59 z 2026-12-21: pozostałość po moim zabiciu poprzedniego przebiegu). Tutaj pozostałość jest przywracana tym samym
    krokiem (os.replace) przed policzeniem skrótu, a jej wystąpienie wypisywane."""
    if INI_BACKUP.is_file():
        print(f"uwaga: pozostałość {INI_BACKUP.name} po przerwanym przebiegu; przywracam ją przed pomiarem bazowym", flush=True)
        os.replace(INI_BACKUP, INI)
    return sha256(INI)
BARREL = "NW_HARBOUR_BARREL_01.3DS"


class ApiError(Exception):
    def __init__(self, command, error):
        super().__init__(f"{command}: {error.get('code')}: {error.get('message')}")
        self.code = error.get("code")
        self.details = error.get("details") or {}


class Client:
    timeout = 600  # sekund na jedno polecenie; kompilacja dużego świata wymaga więcej

    def __init__(self, url, token):
        parts = urlsplit(url)
        self.host, self.port, self.token = parts.hostname, parts.port, token

    def call(self, command, /, **params):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
        try:
            conn.request("POST", "/api", body=json.dumps({"command": command, "params": params}),
                         headers={"Content-Type": "application/json", "X-ZenBridge-Token": self.token})
            payload = json.loads(conn.getresponse().read())
        finally:
            conn.close()
        if not payload.get("ok"):
            raise ApiError(command, payload.get("error", {}))
        return payload["result"]


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def close(a, b, tolerance):
    return len(a) == len(b) and all(abs(x - y) <= tolerance for x, y in zip(a, b))


class Run:
    def __init__(self, out_dir):
        self.out_dir = out_dir
        self.checks = []
        self.measurements = {}
        self.started = time.time()

    def check(self, name, passed, detail=""):
        self.checks.append({"name": name, "passed": bool(passed), "detail": detail})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {detail}", flush=True)

    def step(self, title):
        print(f"[{time.time() - self.started:6.1f}s] {title}", flush=True)

    def keep(self, path, label):
        shutil.copyfile(path, self.out_dir / f"{label}.png")


class Site:
    """Płaskie, otwarte miejsce w Khorinis, na którym scenariusz stawia obiekty."""

    def __init__(self, zb):
        wp = zb.call("list_waypoints", name_contains="NW_CITY_CONNECT_FOREST", limit=5)["waypoints"][0]
        x, y, z = wp["position"]
        self.x, self.z = x + 120.0, z
        hit = zb.call("raycast", origin=[self.x, y + 300.0, self.z], direction=[0, -1, 0])
        self.ground = hit["point"][1]
        self.target = [self.x, self.ground + 55.0, self.z]
        self.eye = [self.x - 330.0, self.ground + 270.0, self.z - 330.0]

    def look(self, zb):
        zb.call("set_camera", position=self.eye, target=self.target)
        time.sleep(1.0)


# ------------------------------------------------------------------ części scenariusza

def part_describe(run, zb, site):
    run.step("describe: katalog poleceń")
    described = zb.call("describe")
    groups = {g["group"]: set(g["commands"]) for g in described["groups"]}
    run.measurements["command_count"] = described["command_count"]
    run.check("describe_has_all_groups", {"session", "objects", "preview", "perception", "simulation", "queries", "editing",
                                          "assets", "scripts", "exports", "helpers"} <= set(groups), f"{described['command_count']} poleceń")
    wanted = {"import_prefab", "bulk_move", "reparent_object", "find_near", "placement_check", "asset_list", "set_material",
              "light_preset_apply", "script_find", "engine_trigger_fire", "engine_mover_trigger", "engine_cutscene_trigger",
              "engine_sound_state"}
    listed = set().union(*groups.values())
    run.check("describe_covers_required_areas", wanted <= listed, str(sorted(wanted - listed)))
    one = zb.call("describe", command="evaluate_placement")
    run.check("describe_gives_parameter_schemas", one["params"]["position"]["type"] == "vec3")


def part_live_sync(run, zb, site):
    run.step("synchronizacja na żywo a pełne wczytanie")
    site.look(zb)
    timings = {}

    def refresh(label):
        sync = zb.call("refresh_preview")["sync"]
        timings[label] = sync["seconds"]
        run.check(f"live_{label}", sync["mode"] == "live", json.dumps(sync, ensure_ascii=False))

    obj = zb.call("add_object", type="zCVob", name="ZB_SYNC_BARREL", position=site.target, visual=BARREL)["id"]
    refresh("add")
    run.check("live_add_visible_to_engine", zb.call("engine_object", id=obj)["status"] == "matched")
    zb.call("move_object", id=obj, position=[60.0, 0.0, -40.0], relative=True)
    refresh("move")
    zb.call("rotate_object", id=obj, axis=[0, 1, 0], degrees=35.0)
    refresh("rotate")
    live = zb.call("measure_object", id=obj)
    data = zb.call("get_object", id=obj)
    run.check("live_position_matches_data", close(live["position"], data["position"], 0.5), str(live["position"]))
    run.check("live_rotation_matches_data", abs(live["yaw"] - 35.0) < 0.5, f"yaw={live['yaw']}")

    sync = zb.call("refresh_preview", full=True)["sync"]
    timings["full"] = sync["seconds"]
    full = zb.call("measure_object", id=obj)
    run.check("live_equals_full_reload", close(live["position"], full["position"], 0.5)
              and close(live["axes"]["right"], full["axes"]["right"], 0.01)
              and close(live["world_bounds"]["min"], full["world_bounds"]["min"], 1.0)
              and close(live["world_bounds"]["max"], full["world_bounds"]["max"], 1.0),
              f"live={live['world_bounds']} full={full['world_bounds']}")

    zb.call("delete_object", id=obj)
    refresh("delete")
    run.check("live_delete_removed_from_engine", zb.call("engine_find", name="ZB_SYNC_BARREL")["count"] == 0)
    zb.call("undo")
    refresh("undo_delete")
    run.check("live_undo_restored_in_engine", zb.call("engine_find", name="ZB_SYNC_BARREL")["count"] == 1)
    zb.call("delete_object", id=obj)
    refresh("cleanup")

    zb.call("add_waypoint", name="ZB_SYNC_WP", position=site.target)
    sync = zb.call("refresh_preview")["sync"]
    run.check("waynet_change_falls_back_to_full_reload", sync["mode"] == "full" and bool(sync.get("reason")), json.dumps(sync, ensure_ascii=False))
    zb.call("undo")
    zb.call("refresh_preview")
    run.measurements["refresh_seconds"] = timings


def part_observe(run, zb, site):
    run.step("klatka z opisem i identyfikatorami")
    obj = zb.call("add_object", type="zCVob", name="ZB_SEEN_BARREL", position=site.target, visual=BARREL, yaw=20.0)["id"]
    zb.call("refresh_preview")
    site.look(zb)
    seen = zb.call("observe", name="agent-observe")
    run.keep(seen["image"]["path"], "observe")
    run.check("observe_has_camera_and_resolution", seen["camera"]["width"] == seen["image"]["width"] and seen["camera"]["fov_x"] > 30,
              f"{seen['image']['width']}x{seen['image']['height']} fov={seen['camera']['fov_x']:.1f}")
    run.check("observe_is_tied_to_revision", seen["current"] and seen["world_revision"] == seen["preview_revision"])
    mine = [o for o in seen["objects"] if o["id"] == obj]
    run.check("observe_lists_the_object_with_its_id", len(mine) == 1, json.dumps(mine)[:220])
    if mine:
        x0, y0, x1, y1 = mine[0]["bbox_px"]
        w, h = seen["image"]["width"], seen["image"]["height"]
        run.check("observe_bbox_is_in_the_frame_centre", x0 < w / 2 < x1 and y0 < h * 0.6 and y1 > h * 0.4, str(mine[0]["bbox_px"]))
        hit = zb.call("pick", x=(x0 + x1) // 2, y=(y0 + y1) // 2)
        run.check("pick_inside_bbox_returns_the_same_id", hit["kind"] == "object" and hit["id"] == obj, json.dumps(hit)[:220])
    measured = zb.call("measure_object", id=obj)
    run.check("measure_object_size", 60 < measured["size"][0] < 110 and 90 < measured["size"][1] < 140, str(measured["size"]))
    zb.call("delete_object", id=obj)
    zb.call("refresh_preview")


def mapping_accuracy(zb, poses):
    """Dla siatki pikseli: pick -> punkt trafienia -> project_points. Zwraca (liczba punktów, błędy w pikselach, zgodność z siatką świata)."""
    errors, surface_gaps = [], []
    for position, target in poses:
        zb.call("set_camera", position=position, target=target)
        time.sleep(0.8)
        frame = zb.call("observe", name="agent-mapping", columns=4, rows=4)
        w, h = frame["image"]["width"], frame["image"]["height"]
        for fx in (0.15, 0.38, 0.62, 0.85):
            for fy in (0.55, 0.72, 0.9):
                px, py = int(w * fx), int(h * fy)
                hit = zb.call("pick", x=px, y=py)
                if not hit["hit"]:
                    continue
                back = zb.call("project_points", points=[hit["point"]])["points"][0]
                if not back["in_front"]:
                    errors.append(1e9)
                    continue
                errors.append(math.hypot(back["pixel"][0] - px, back["pixel"][1] - py))
                if hit["kind"] == "world" and hit.get("surface"):
                    surface_gaps.append(math.dist(hit["surface"]["point"], hit["point"]))
    return errors, surface_gaps


def poses_around(site):
    x, z, g = site.x, site.z, site.ground
    return [([x - 330, g + 270, z - 330], [x, g, z]), ([x + 420, g + 380, z + 60], [x, g, z]),
            ([x + 30, g + 700, z - 120], [x, g, z]), ([x - 80, g + 190, z + 460], [x, g, z])]


def display_has_mode(width, height):
    """Czy ekran obsługuje ten tryb. Bez niego gra wybiera inny i klatka ma inny rozmiar niż zamówiony."""
    mode = (ctypes.c_ubyte * 220)()  # DEVMODEW: dmSize pod 68, dmPelsWidth pod 172, dmPelsHeight pod 176
    ctypes.c_ushort.from_buffer(mode, 68).value = 220
    size, index = lambda at: ctypes.c_uint.from_buffer(mode, at).value, 0
    while ctypes.windll.user32.EnumDisplaySettingsW(None, index, ctypes.byref(mode)):
        if (size(172), size(176)) == (width, height):
            return True
        index += 1
    return False


def part_mapping(run, zb, site):
    run.step("mapowanie pikseli: cztery kamery, trzy rozdzielczości")
    results = {}
    for width, height in ((1600, 900), (1280, 720), (1024, 768)):
        if (width, height) != (1600, 900):
            zb.call("set_resolution", width=width, height=height)
            zb.call("refresh_preview")
        poses = poses_around(site) if (width, height) == (1600, 900) else poses_around(site)[:2]
        frame = zb.call("screenshot", name="agent-resolution")
        lens, supported = zb.call("project_points", points=[])["camera"], display_has_mode(width, height)
        run.check(f"resolution_{width}x{height}_is_applied", (lens["width"], lens["height"]) == (frame["width"], frame["height"])
                  and ((frame["width"], frame["height"]) == (width, height) or not supported), f"{frame['width']}x{frame['height']}, tryb ekranu: {'jest' if supported else 'brak'}")
        errors, gaps = mapping_accuracy(zb, poses)
        errors.sort()
        median = errors[len(errors) // 2] if errors else None
        worst = errors[int(len(errors) * 0.95)] if errors else None
        results[f"{width}x{height}"] = {"points": len(errors), "median_px": round(median, 2) if errors else None, "p95_px": round(worst, 2) if errors else None}
        run.check(f"mapping_{width}x{height}", len(errors) >= 12 and median < 2.0 and worst < 6.0,
                  f"punktów={len(errors)} mediana={median:.2f}px p95={worst:.2f}px" if errors else "brak trafień")
        if gaps:
            gaps.sort()
            results[f"{width}x{height}"]["surface_gap_median"] = round(gaps[len(gaps) // 2], 2)
            run.check(f"surface_agrees_with_world_mesh_{width}x{height}", gaps[len(gaps) // 2] < 15.0, f"mediana={gaps[len(gaps) // 2]:.1f} j. z {len(gaps)} punktów")
    run.measurements["mapping"] = results
    zb.call("set_resolution", width=1600, height=900)
    zb.call("refresh_preview")


def part_visibility(run, zb, site):
    run.step("widoczność i zasłonięcie")
    obj = zb.call("add_object", type="zCVob", name="ZB_VIS_BARREL", position=site.target, visual=BARREL)["id"]
    zb.call("refresh_preview")
    site.look(zb)
    before = zb.call("object_visibility", id=obj)
    run.check("unobstructed_object_is_visible", before["state"] == "visible" and before["visible_pixels"] > 2000, json.dumps(before))

    zb.call("move_camera", turn=180.0)
    away = zb.call("object_visibility", id=obj)
    run.check("object_behind_the_camera_is_out_of_view", away["state"] == "out_of_view", json.dumps(away))
    site.look(zb)

    mid = [(e + t) / 2 for e, t in zip(site.eye, site.target)]
    blockers, row = [], []
    for dx, dz in ((-70, 70), (0, 0), (70, -70)):
        for dy in (-60, 40):
            row.append([mid[0] + dx * 0.8, mid[1] + dy, mid[2] + dz * 0.8])
    for n, position in enumerate(row):
        blockers.append(zb.call("add_object", type="zCVob", name=f"ZB_VIS_WALL_{n}", position=position, visual=BARREL)["id"])
    sync = zb.call("refresh_preview")["sync"]
    run.check("blockers_synced_live", sync["mode"] == "live" and sync["operations"] == 6, json.dumps(sync))
    time.sleep(0.8)
    hidden = zb.call("object_visibility", id=obj)
    shot = zb.call("screenshot", name="agent-occluded")
    run.keep(shot["path"], "occluded")
    run.check("object_behind_others_is_occluded_or_much_less_visible",
              hidden["state"] == "occluded" or hidden["visible_pixels"] < before["visible_pixels"] * 0.25,
              f"przed={before['visible_pixels']} px, za przeszkodą={hidden['visible_pixels']} px ({hidden['state']})")
    for _ in blockers:
        zb.call("undo")
    zb.call("refresh_preview")
    time.sleep(0.8)
    again = zb.call("object_visibility", id=obj)
    run.check("object_is_visible_again_without_the_blockers", again["state"] == "visible" and again["visible_pixels"] > before["visible_pixels"] * 0.6, json.dumps(again))
    zb.call("delete_object", id=obj)
    zb.call("refresh_preview")


def part_framing(run, zb, site):
    run.step("automatyczne kadrowanie obiektu i obszaru")
    obj = zb.call("add_object", type="zCVob", name="ZB_FRAME_BARREL", position=site.target, visual=BARREL)["id"]
    zb.call("refresh_preview")
    zb.call("set_camera", position=[site.x + 5000, site.ground + 3000, site.z + 5000], target=[site.x + 9000, site.ground, site.z + 9000])
    framed = zb.call("frame_view", ids=[obj])
    time.sleep(0.8)
    seen = zb.call("observe", name="agent-framed")
    run.keep(seen["image"]["path"], "framed")
    mine = [o for o in seen["objects"] if o["id"] == obj]
    run.check("frame_view_shows_the_object", framed["unobstructed"] and mine and mine[0]["coverage"] > 0.01,
              f"azymut={framed['azimuth']:.0f} elewacja={framed['elevation']:.0f} udział={mine[0]['coverage'] if mine else 0:.3f}")
    area = zb.call("frame_view", box_min=[site.x - 400, site.ground - 50, site.z - 400], box_max=[site.x + 400, site.ground + 300, site.z + 400])
    proj = zb.call("project_points", points=[[site.x, site.ground + 100, site.z]])["points"][0]
    run.check("frame_view_centres_the_area", proj["in_frame"] and abs(proj["pixel"][0] - 800) < 240 and abs(proj["pixel"][1] - 450) < 220, json.dumps(proj))
    run.check("frame_view_area_has_score", area["score"] > 0.05, str(area["score"]))
    zb.call("delete_object", id=obj)
    zb.call("refresh_preview")


def part_models(run, zb, site):
    run.step("katalog zasobów i podgląd modeli")
    zb.call("asset_mount_game", game_dir=str(ROOT / "sandbox/native-regression/game"))
    found = zb.call("asset_list", contains="NW_HARBOUR_BARREL", limit=20)
    run.check("asset_catalog_finds_models", "NW_HARBOUR_BARREL" in json.dumps(found).upper(), json.dumps(found)[:240])
    site.look(zb)
    revision = zb.call("status")["world"]["revision"]
    model = zb.call("preview_model", visual=BARREL, yaw=30.0, name="agent-model-barrel")
    run.keep(model["image"]["path"], "model-barrel")
    run.check("preview_model_renders", model["rendered_pixels"] > 5000, f"{model['rendered_pixels']} px")
    run.check("preview_model_reports_size", close(model["size"], [80, 111, 80], 15), str(model["size"]))
    status = zb.call("status")
    run.check("preview_model_changes_nothing", status["world"]["revision"] == revision and status["preview"]["current"]
              and zb.call("engine_find", name="ZB_MODEL_PROBE")["count"] == 0)
    try:
        zb.call("preview_model", visual="ZB_THIS_MODEL_DOES_NOT_EXIST.3DS")
        code = None
    except ApiError as e:
        code = e.code
    run.check("preview_model_rejects_unknown_model", code == "model_not_found", str(code))


def part_placement(run, zb, site):
    run.step("automatyczne rozmieszczenie na podstawie danych przestrzennych i obrazu")
    first = zb.call("evaluate_placement", visual=BARREL, position=[site.x, site.ground + 100, site.z])
    run.check("evaluate_finds_ground", first["ground"] is not None and abs(first["ground"]["height"] - site.ground) < 5, json.dumps(first["ground"]))
    placed, rejected, tried = [], {}, 0
    for radius in (0, 130, 260, 390, 520, 650):
        for k in range(1 if radius == 0 else 8):
            if len(placed) >= 5:
                break
            a = math.radians(k * 45)
            spot = [site.x + radius * math.sin(a), site.ground + 160, site.z + radius * math.cos(a)]
            tried += 1
            verdict = zb.call("evaluate_placement", visual=BARREL, position=spot, yaw=k * 25.0)
            if not verdict["ok"]:
                for issue in verdict["issues"]:
                    rejected[issue["code"]] = rejected.get(issue["code"], 0) + 1
                continue
            obj = zb.call("add_object", type="zCVob", name=f"ZB_AUTO_{len(placed)}", position=verdict["position"], visual=BARREL, yaw=k * 25.0)["id"]
            placed.append(obj)
            sync = zb.call("refresh_preview")["sync"]
            if sync["mode"] != "live":
                run.check("placement_uses_live_sync", False, json.dumps(sync, ensure_ascii=False))
    run.measurements["placement"] = {"placed": len(placed), "candidates_tried": tried, "rejected_because": rejected}
    run.check("placed_five_objects", len(placed) == 5, f"prób={tried} odrzucono={rejected}")

    boxes = [zb.call("measure_object", id=i)["world_bounds"] for i in placed]
    overlapping = [(i, j) for i in range(len(boxes)) for j in range(i + 1, len(boxes))
                   if all(min(boxes[i]["max"][k], boxes[j]["max"][k]) - max(boxes[i]["min"][k], boxes[j]["min"][k]) > 25 for k in range(3))]
    run.check("placed_objects_do_not_interpenetrate", not overlapping, str(overlapping))
    gaps = []
    for box in boxes:
        cx, cz = (box["min"][0] + box["max"][0]) / 2, (box["min"][2] + box["max"][2]) / 2
        hit = zb.call("raycast", origin=[cx, box["min"][1] + 80, cz], direction=[0, -1, 0])
        gaps.append(round(box["min"][1] - hit["point"][1], 1))
    run.check("placed_objects_stand_on_the_ground", all(abs(g) < 15 for g in gaps), f"odstęp spodu od podłoża: {gaps}")
    again = zb.call("evaluate_placement", visual=BARREL, position=zb.call("get_object", id=placed[0])["position"])
    run.check("occupied_spot_is_reported", not again["ok"] and placed[0] in [c["id"] for c in again["collisions"]], json.dumps(again["issues"], ensure_ascii=False))

    visible = []
    for obj in placed:
        zb.call("frame_view", ids=[obj])
        time.sleep(0.6)
        visible.append(zb.call("object_visibility", id=obj)["state"])
    run.check("placed_objects_are_visible_in_the_render", visible.count("visible") >= 4, str(visible))
    zb.call("set_camera", position=[site.x - 900, site.ground + 750, site.z - 900], target=[site.x, site.ground, site.z])
    time.sleep(1.0)
    shot = zb.call("screenshot", name="agent-placement")
    run.keep(shot["path"], "placement")
    for _ in placed:
        zb.call("undo")
    zb.call("refresh_preview")


def part_simulation(run, zb, site):
    run.step("symulacja: movery, triggery, dźwięki, kamery fabularne")
    mover = zb.call("engine_mover_state", name="EVT_XARDAS_SECRET_01")
    run.check("mover_state", mover.get("found"), json.dumps(mover)[:200])
    for label, kind, command in (("trigger", "zCTrigger", "engine_trigger_state"), ("sound", "zCVobSound", "engine_sound_state"),
                                 ("cutscene", "zCCSCamera", "engine_cutscene_state"), ("particles", "zCPFXController", "engine_particles_state")):
        named = [o for o in zb.call("find_objects", type=kind, limit=1000)["objects"] if o["name"] and " " not in o["name"]]
        state = zb.call(command, name=named[0]["name"]) if named else {}
        run.check(f"{label}_state", state.get("found"), json.dumps(state)[:200] if named else f"brak nazwanych obiektów {kind}")
    run.check("reading_state_keeps_preview_clean", "simulated" not in zb.call("status")["preview"])
    fired = zb.call("engine_mover_trigger", name="EVT_XARDAS_SECRET_01")
    time.sleep(2.0)
    run.check("mover_trigger", fired.get("found"), json.dumps(fired)[:200])
    run.check("simulation_is_flagged", zb.call("status")["preview"].get("simulated") is True)
    sync = zb.call("refresh_preview")["sync"]
    run.check("simulation_forces_full_reload", sync["mode"] == "full", json.dumps(sync, ensure_ascii=False))


def part_backend(run, zb, site):
    run.step("polecenia backendu na prawdziwym świecie")
    near = zb.call("find_near", center=site.target, radius=600.0, limit=20)
    run.check("find_near", near["total_matches"] > 0, str(near["total_matches"]))
    wps = zb.call("nearest_waypoints", position=site.target, k=2)
    run.check("nearest_waypoints", "name" in json.dumps(wps), json.dumps(wps)[:200])
    bush = [o for o in zb.call("find_objects", name_contains="NW_NATURE_BUSH_300P")["objects"]][0]
    before = zb.call("get_object", id=bush["id"])["position"]
    moved = zb.call("bulk_move", targets={"ids": [bush["id"]]}, offset=[0.0, 75.0, 0.0])
    run.check("bulk_move_creates_revision", moved["changed"])
    zb.call("undo")
    run.check("bulk_move_is_one_undo_step", close(zb.call("get_object", id=bush["id"])["position"], before, 0.01))
    prefab = zb.call("export_prefab", id=bush["id"], output=f"scenario/{run.out_dir.name}.ZEN", enabled=True, recenter=False)
    imported = zb.call("import_prefab", path=prefab["output"], offset=[0.0, 0.0, 300.0], name_prefix="ZB_PREFAB_")
    run.check("prefab_round_trip", imported["changed"] and zb.call("find_objects", name_contains="ZB_PREFAB_")["total_matches"] == 1)
    zb.call("undo")
    os.remove(prefab["output"])
    zb.call("select", name="scenario", targets={"ids": [bush["id"]]})
    run.check("selection", "scenario" in json.dumps(zb.call("list_selections")))


PARTS = [("describe", part_describe), ("live_sync", part_live_sync), ("observe", part_observe), ("visibility", part_visibility),
         ("framing", part_framing), ("models", part_models), ("placement", part_placement), ("backend", part_backend),
         ("simulation", part_simulation), ("mapping", part_mapping)]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", help="lista części po przecinku: " + ",".join(n for n, _ in PARTS))
    args = parser.parse_args()
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    selected = set(args.only.split(",")) if args.only else {n for n, _ in PARTS}

    out_dir = ROOT / "build" / "app-agent-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = Run(out_dir)
    source_hash, ini_hash = sha256(WORLD), sha256(INI)
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = Client(hello["url"], hello["token"])
        run.step("otwarcie kopii Khorinis i pierwszy podgląd")
        zb.call("open_world", path=str(WORLD))
        site = Site(zb)
        zb.call("refresh_preview")
        for name, part in PARTS:
            if name not in selected:
                continue
            try:
                part(run, zb, site)
            except Exception as e:  # jedna część nie zatrzymuje pozostałych
                run.check(f"{name}_completed", False, f"{type(e).__name__}: {e}")
        zb.call("shutdown")
        program.wait(timeout=60)
        run.check("program_exited", program.returncode == 0, f"exit={program.returncode}")
    except Exception as e:
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=15)
    run.check("source_world_unchanged", sha256(WORLD) == source_hash)
    run.check("gothic_ini_restored", sha256(INI) == ini_hash)

    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "only": getattr(args, "only", None), "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
