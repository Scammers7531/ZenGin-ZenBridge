#!/usr/bin/env python3
"""Zadanie odbiorcze agenta w Gothic II (pkt 8 wymaganych testów audytu RC): jedno ciągłe zadanie na kopii Khorinis.

Zadanie: przy drodze postaw obozowisko, czyli trzy beczki i światło obok siebie, tak by było widoczne z drogi, i podłącz do WayNetu.
Kolejność: obraz i dane -> plan -> edycja -> błąd i jego poprawienie według odpowiedzi -> weryfikacja w grze -> undo/redo ->
zabicie programu i gry -> odzyskanie sesji -> zapis -> nowy proces programu i gry -> raport różnic wobec oryginału.
Każda wartość w poleceniach pochodzi z wcześniejszej odpowiedzi programu albo z treści zadania; niczego nie dopisuje się do plików ręcznie.

  python scripts/app/scenario_acceptance.py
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
import scenario_agent as sa  # noqa: E402
import scenario_geometry as sg  # noqa: E402
import scenario_npc as sn  # noqa: E402

ROOT = sa.ROOT
NAMES = [f"ZB_CAMP_BARREL_{i}" for i in range(3)]


class Agent:
    """Uruchomiony program ZenBridge; kill() zabija go tak jak awaria systemu, razem z grą (obiekt zadania Windows)."""

    def __init__(self):
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
        self.process = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        hello = json.loads(self.process.stdout.readline())
        self.call = sa.Client(hello["url"], hello["token"]).call

    def refused(self, command, **params):
        try:
            self.call(command, **params)
        except sa.ApiError as e:
            return e
        return None

    def stop(self):
        if self.process.poll() is None:
            try:
                self.call("shutdown")
                self.process.wait(timeout=90)
            except Exception:  # noqa: BLE001
                self.process.kill()

    def kill(self):
        self.process.kill()
        self.process.wait(timeout=30)


def camp(agent):
    """Stan obozowiska w danych: obiekty po nazwie i sąsiedzi waypointu."""
    objects = {o["name"]: [round(v, 1) for v in o["position"]] for o in agent.call("find_objects", name_contains="ZB_CAMP_")["objects"]}
    points = agent.call("list_waypoints", name_contains="ZB_CAMP_WP")["waypoints"]
    return objects, sorted(agent.call("get_waypoint", name=points[0]["name"])["neighbours"]) if points else None


def task(run, agents):
    agent = Agent()
    agents.append(agent)
    run.step("obserwacja: dane i obraz")
    opened = agent.call("open_world", path=str(sa.WORLD), discard=True)
    baseline = agent.call("validate_world")
    agent.call("refresh_preview")
    site = sa.Site(agent)
    site.look(agent)
    road = agent.call("list_waypoints", name_contains="NW_CITY_CONNECT_FOREST", limit=5)["waypoints"][0]
    seen = agent.call("observe", name="acceptance-before")
    run.keep(seen["image"]["path"], "1-przed")
    run.check("image_and_data_describe_the_same_revision", seen["current"] and seen["world_revision"] == opened["revision"], f"{len(seen['objects'])} obiektów w kadrze")
    w, h = seen["image"]["width"], seen["image"]["height"]
    ground = agent.call("pick", x=w // 2, y=int(h * 0.6))
    run.check("point_on_the_image_gives_a_point_in_the_world", ground["hit"] and ground["kind"] != "object", json.dumps(ground)[:200])
    centre = ground["point"]

    run.step("plan: miejsca, w których obiekt się mieści")
    spots, rejected = [], []
    for radius in (0, 130, 200, 270, 340):
        for k in range(1 if radius == 0 else 8):
            a = math.radians(45 * k)
            wanted = [centre[0] + radius * math.sin(a), centre[1] + 160.0, centre[2] + radius * math.cos(a)]
            verdict = agent.call("evaluate_placement", visual=sa.BARREL, position=wanted, yaw=20.0 * k)
            apart = all(math.dist(verdict["position"], p) > 125 for p, _ in spots) if verdict["ok"] else False
            if apart and len(spots) < 3:
                spots.append((verdict["position"], 20.0 * k))
            elif not verdict["ok"]:
                rejected += [i["code"] for i in verdict["issues"]]
    run.check("plan_has_three_free_spots", len(spots) == 3, json.dumps({"spots": spots, "odrzucone": sorted(set(rejected))}))

    run.step("edycja z błędem i poprawką według odpowiedzi")
    before = agent.call("status")["world"]["revision"]
    e = agent.refused("add_object", type="zCVobLigth", name="ZB_CAMP_LIGHT", position=centre)
    run.check("typo_in_the_class_is_refused_without_a_change", e and e.code != "internal_error" and agent.call("status")["world"]["revision"] == before, str(e))
    light_class = next(c["name"] for c in agent.call("list_classes")["classes"] if c["name"].lower().startswith("zcvoblight"))
    ids = [agent.call("add_object", type="zCVob", name=n, position=p, visual=sa.BARREL, yaw=yaw)["id"] for n, (p, yaw) in zip(NAMES, spots)]
    light = agent.call("add_object", type=light_class, name="ZB_CAMP_LIGHT", position=[centre[0], centre[1] + 180.0, centre[2]], properties={"range": 600.0})["id"]
    point = agent.call("add_waypoint", name="ZB_CAMP_WP", position=[centre[0], centre[1] + 20.0, centre[2]])["name"]
    agent.call("connect_waypoints", a=road["name"], b=point)
    e = agent.refused("connect_waypoints", a=road["name"], b="ZB_CAMP_WP_NIE_MA")
    run.check("missing_waypoint_is_refused", e and e.code != "internal_error", str(e))

    run.step("limity operacji masowych")
    revision = agent.call("status")["world"]["revision"]
    huge = agent.refused("array_objects", targets={"ids": ids}, count=1000000, offset=[10.0, 0.0, 0.0])
    plan = agent.call("scatter_objects", type="zCVob", name_prefix="ZB_CAMP_GRASS_", count=20, area={"center": [centre[0], centre[2]], "radius": 400}, dry_run=True)
    run.check("oversized_bulk_operation_is_refused_and_dry_run_changes_nothing", huge and huge.code == "invalid_params" and agent.call("status")["world"]["revision"] == revision, f"{huge}; plan: {json.dumps(plan)[:120]}")
    agent.call("bulk_move", targets={"ids": ids}, offset=[0.0, 0.0, 0.0])

    run.step("weryfikacja w grze")
    agent.call("refresh_preview")
    site.look(agent)
    after = agent.call("observe", name="acceptance-after")
    run.keep(after["image"]["path"], "2-po")
    visible = [agent.call("object_visibility", id=i)["state"] for i in ids]
    run.check("camp_is_visible_from_the_road", visible.count("visible") >= 2, str(visible))
    listed = [o for o in after["objects"] if o["id"] in ids]
    hit = agent.call("pick", x=(listed[0]["bbox_px"][0] + listed[0]["bbox_px"][2]) // 2, y=(listed[0]["bbox_px"][1] + listed[0]["bbox_px"][3]) // 2) if listed else {}
    run.check("picking_on_the_image_returns_the_new_object", hit.get("id") in ids, json.dumps(hit)[:160])
    path = agent.call("waypoint_path", **{"from": road["name"], "to": point})
    run.check("path_from_the_road_exists", point in json.dumps(path), json.dumps(path)[:160])
    far = max((agent.call("get_waypoint", name=n) for n in agent.call("get_waypoint", name=road["name"])["neighbours"] if n != point), key=lambda p: math.dist(p["position"], centre))
    start = [far["position"][0], far["position"][1] + 20.0, far["position"][2]]
    distance = math.hypot(start[0] - centre[0], start[2] - centre[2])
    track = sg.walk(agent, start, [road["position"], centre], 25)
    first, closest = (f(math.hypot(p[0] - centre[0], p[2] - centre[2]) for p in track) for f in (next, min))
    run.check("hero_can_walk_to_the_camp", distance > 500 and first > 300 and closest < 120.0, f"start {far['name']}: {distance:.0f}, pierwszy odczyt {first:.0f}, najbliżej {closest:.0f} jednostek od środka, {len(track)} odczytów")
    valid = agent.call("validate_world")
    run.check("no_new_problems_in_the_world", valid["checked_objects"] == baseline["checked_objects"] + 4 and valid["counts"] == baseline["counts"], json.dumps([baseline["counts"], valid["counts"]]))

    run.step("cofnięcie i ponowienie")
    full = camp(agent)
    agent.call("undo")
    agent.call("undo")
    less = camp(agent)
    agent.call("redo")
    agent.call("redo")
    run.check("undo_changes_and_redo_restores_exactly", less != full and camp(agent) == full, json.dumps({"po_undo": less[1], "pełny": full[1]}))

    run.step("awaria: program i gra zabite przed zapisem")
    agent.kill()
    agent = Agent()
    agents.append(agent)
    offer = agent.call("status")["recoverable"]
    run.check("program_offers_the_interrupted_work", bool(offer) and offer["source"] == str(sa.WORLD), json.dumps(offer))
    recovered = agent.call("recover_session")
    run.check("recovered_world_equals_the_state_before_the_crash", camp(agent) == full and recovered["unsaved_changes"], json.dumps(camp(agent)[0]))
    agent.call("undo")
    agent.call("redo")
    run.check("history_survives_the_crash", camp(agent) == full)
    saved = agent.call("save_world", name=f"zb_acceptance_{os.getpid()}")
    run.check("save_is_verified", saved["verified"] is True, saved["path"])
    agent.stop()

    run.step("nowy proces programu i gry, zapisany plik")
    agent = Agent()
    agents.append(agent)
    agent.call("open_world", path=saved["path"], discard=True)
    run.check("saved_file_has_the_camp", camp(agent) == full)
    agent.call("refresh_preview")
    engine = {n: agent.call("engine_find", name=n)["objects"] for n in [*NAMES, "ZB_CAMP_LIGHT"]}
    run.check("engine_sees_the_camp_in_the_saved_world", all(len(v) == 1 and sa.close(v[0]["position"], full[0][n], 1.0) for n, v in engine.items()), json.dumps({n: [o["position"] for o in v] for n, v in engine.items()}))
    site.look(agent)
    run.keep(agent.call("observe", name="acceptance-saved")["image"]["path"], "3-po-restarcie")

    run.step("raport różnic")
    report = agent.call("compare_with", path=str(sa.WORLD))
    run.measurements["changes"] = report["counts"]
    names = sorted(op.get("name", "") for op in report["ops"] if op["op"] in ("add", "wp_add"))
    run.check("report_lists_exactly_the_requested_changes", names == sorted([*NAMES, "ZB_CAMP_LIGHT", "ZB_CAMP_WP"]) and not any(op["op"] in ("remove", "set", "move") for op in report["ops"]), json.dumps(report["counts"]))
    run.measurements["ids"] = {"light": light, "barrels": ids}
    agent.stop()
    for item in Path(saved["path"]).parent.glob(Path(saved["path"]).name + "*"):
        item.unlink()


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-acceptance" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    source, dll, ini = sa.sha256(sa.WORLD), sa.sha256(sn.GAME_DLL), sa.ini_baseline()
    sa.keep_original(sn.GAME_DLL, out_dir / "ZenBridgeNative.dll.previous")
    shutil.copy2(sn.NEW_DLL, sn.GAME_DLL)
    agents = []
    try:
        task(run, agents)
    except Exception as e:  # noqa: BLE001
        run.check("task_completed", False, f"{type(e).__name__}: {e}")
    finally:
        for agent in agents:
            agent.stop()
        time.sleep(1)
        shutil.copy2(out_dir / "ZenBridgeNative.dll.previous", sn.GAME_DLL)
        run.check("original_world_unchanged", sa.sha256(sa.WORLD) == source)
        run.check("previous_dll_restored", sa.sha256(sn.GAME_DLL) == dll)
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} -> {out_dir}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
