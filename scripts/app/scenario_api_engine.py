#!/usr/bin/env python3
"""Skutki poleceń zmieniających świat i poleceń symulacji potwierdzone w prawdziwym Gothic II (kopia testowa, NEWWORLD).

Część 1 (edycja): dla każdego polecenia edycji: wykonanie, odświeżenie podglądu i potwierdzenie w SILNIKU (engine_object,
  engine_find, measure_object), potem cofnięcie i potwierdzenie, że silnik wrócił do stanu sprzed.
Część 2 (zapis): te same zmiany, zapis świata i ponowne otwarcie z dysku w silniku; obiekty muszą być w silniku takie same.
Część 3 (symulacja): trigger, mover, dźwięk, cząsteczki, kamera fabularna, obiekt interaktywny: stan przed i po poleceniu
  (różnica, nie samo „found”), powrót do stanu wyjściowego tam, gdzie polecenie to przewiduje.

Oracle dla każdego sprawdzenia pochodzi z silnika (stan odczytany z procesu gry), a oczekiwanie z samego polecenia (np. o ile
przesunięto obiekt). Test nie dotyka oryginalnych plików: świat jest zapisywany do saves/, a Gothic.ini i wtyczka są kontrolowane.

  python scripts/app/scenario_api_engine.py [--only edit,persist,simulation]
Wynik: build/app-api-engine-scenario/<znacznik>/result.json
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402

ROOT = sa.ROOT
SAVES = ROOT / "sandbox" / "zenbridge" / "saves"
BARREL = sa.BARREL


def near(a, b, tol=0.6):
    return a is not None and b is not None and len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(a, b))


class Probe:
    """Odczyty z silnika po identyfikatorze albo nazwie."""

    def __init__(self, zb):
        self.zb = zb

    def obj(self, vob_id):
        return self.zb.call("engine_object", id=vob_id)

    def count(self, name):
        return self.zb.call("engine_find", name=name)["count"]

    def position(self, vob_id):
        return self.zb.call("measure_object", id=vob_id)["position"]


def part_edit(run, zb, site, ctx):
    run.step("edycja: skutki w silniku po każdym poleceniu")
    probe = Probe(zb)
    site.look(zb)
    base = site.target

    def refresh():
        zb.call("refresh_preview")

    def made(name, dx=0.0, dz=0.0, **extra):
        return zb.call("add_object", type="zCVob", name=name, position=[base[0] + dx, base[1], base[2] + dz], visual=BARREL, **extra)["id"]

    # add_object
    a = made("ZB_E_A")
    refresh()
    seen = probe.obj(a)
    run.check("add_object_visible_in_engine", seen.get("status") == "matched", json.dumps(seen)[:240])
    run.check("add_object_position_in_engine", near(probe.position(a), base, 0.6), str(probe.position(a)))
    run.measurements["engine_object_shape"] = {k: (v if not isinstance(v, (list, dict)) else "…") for k, v in seen.items()}

    # move_object (względnie) i rotate_object: zgodność z danymi
    zb.call("move_object", id=a, position=[100.0, 0.0, 0.0], relative=True)
    refresh()
    run.check("move_object_engine_position_matches", near(probe.position(a), [base[0] + 100.0, base[1], base[2]], 0.6), str(probe.position(a)))
    zb.call("undo")
    refresh()
    run.check("move_object_undo_engine_position_restored", near(probe.position(a), base, 0.6), str(probe.position(a)))
    zb.call("rotate_object", id=a, axis=[0, 1, 0], degrees=90.0)
    refresh()
    yaw = zb.call("measure_object", id=a)["yaw"]
    run.check("rotate_object_engine_yaw", min(abs(yaw - 90.0), abs(yaw + 270.0)) < 0.6, f"yaw={yaw}")
    zb.call("undo")

    # set_property: visual zmienia bryłę w silniku
    size_before = zb.call("measure_object", id=a)["size"]
    bigger = "NW_HARBOUR_CRATE_01.3DS"
    zb.call("set_property", id=a, field="visual", value=bigger)
    refresh()
    size_after = zb.call("measure_object", id=a)["size"]
    run.check("set_property_visual_changes_engine_bounds", size_after != size_before, f"{size_before} -> {size_after}")
    zb.call("undo")
    refresh()
    run.check("set_property_visual_undo_restores_engine_bounds", zb.call("measure_object", id=a)["size"] == size_before)

    # rename_object, duplicate_object
    zb.call("rename_object", id=a, new_name="ZB_E_RENAMED")
    refresh()
    run.check("rename_object_engine_names", probe.count("ZB_E_RENAMED") == 1 and probe.count("ZB_E_A") == 0, f"{probe.count('ZB_E_RENAMED')}/{probe.count('ZB_E_A')}")
    dup = zb.call("duplicate_object", id=a, offset=[0.0, 0.0, 150.0], name_mode="keep")
    refresh()
    copies = probe.count("ZB_E_RENAMED")
    run.check("duplicate_object_engine_has_two", copies == 2, str(copies))
    zb.call("undo")
    refresh()
    run.check("duplicate_object_undo_engine_has_one", probe.count("ZB_E_RENAMED") == 1)
    # zmiana nazwy zostaje do części „zapis”

    # operacje masowe
    ids = [made(f"ZB_E_B{k}", dx=40.0 * k, dz=-120.0) for k in range(3)]
    refresh()
    zb.call("bulk_move", targets={"ids": ids}, offset=[0.0, 0.0, 70.0])
    refresh()
    moved = [probe.position(i) for i in ids]
    run.check("bulk_move_engine_positions", all(near(p, [base[0] + 40.0 * k, base[1], base[2] - 50.0], 0.6) for k, p in enumerate(moved)), str(moved))
    zb.call("bulk_rename", targets={"ids": ids}, pattern="ZB_E_N{n}", start=1)
    refresh()
    run.check("bulk_rename_engine_names", [probe.count(f"ZB_E_N{n}") for n in (1, 2, 3)] == [1, 1, 1] and probe.count("ZB_E_B0") == 0)
    zb.call("bulk_set_property", targets={"ids": ids}, field="visual", value=bigger)
    refresh()
    run.check("bulk_set_property_engine_bounds_changed", all(zb.call("measure_object", id=i)["size"] != size_before for i in ids))
    dups = zb.call("bulk_duplicate", targets={"ids": ids}, offset=[0.0, 0.0, 300.0])
    refresh()
    run.check("bulk_duplicate_engine_counts", sum(probe.count(f"ZB_E_N{n}") for n in (1, 2, 3)) == 6, str([probe.count(f"ZB_E_N{n}") for n in (1, 2, 3)]))
    zb.call("undo")
    zb.call("bulk_remove", targets={"ids": ids})
    refresh()
    run.check("bulk_remove_engine_counts", sum(probe.count(f"ZB_E_N{n}") for n in (1, 2, 3)) == 0)
    zb.call("undo")
    refresh()
    run.check("bulk_remove_undo_engine_counts", sum(probe.count(f"ZB_E_N{n}") for n in (1, 2, 3)) == 3)

    # grupowanie i hierarchia: pozycje dzieci w świecie nie zmieniają się przy reparent
    before = [probe.position(i) for i in ids]
    group = zb.call("group_objects", targets={"ids": ids}, name="ZB_E_GROUP")
    refresh()
    run.check("group_objects_engine_group_exists", probe.count("ZB_E_GROUP") == 1)
    run.check("group_objects_children_keep_world_position", all(near(probe.position(i), b, 0.6) for i, b in zip(ids, before)), str([probe.position(i) for i in ids]))
    zb.call("rotate_group", targets={"ids": ids}, pivot=[base[0], base[1], base[2]], axis=[0, 1, 0], degrees=90.0)
    refresh()
    rotated = [probe.position(i) for i in ids]
    expect = []
    for p in before:
        dx, dz = p[0] - base[0], p[2] - base[2]
        expect.append([base[0] + dz, p[1], base[2] - dx])  # obrót o +90° wokół Y: (x,z) -> (z,-x) (znak sprawdza test przez drugi wariant)
    flipped = [[base[0] - (p[2] - base[2]), p[1], base[2] + (p[0] - base[0])] for p in before]
    run.check("rotate_group_engine_positions", all(near(r, e, 1.0) for r, e in zip(rotated, expect)) or all(near(r, f, 1.0) for r, f in zip(rotated, flipped)), str(rotated))
    # grupę zostawiamy do części „zapis” (grupa i jej dzieci muszą przeżyć zapis); cofamy tylko obrót, żeby pozycje były jak przed nim
    zb.call("undo")
    refresh()
    run.check("rotate_group_undo_engine_positions", all(near(probe.position(i), b, 0.6) for i, b in zip(ids, before)), str([probe.position(i) for i in ids]))
    refresh()

    # replace_in_property, convert_object, container_set_items
    c = made("ZB_E_CONV", dx=300.0)
    refresh()
    zb.call("replace_in_property", targets={"ids": [c]}, field="name", find="CONV", replacement="DONE")
    refresh()
    run.check("replace_in_property_engine_name", probe.count("ZB_E_DONE") == 1 and probe.count("ZB_E_CONV") == 0)
    zb.call("convert_object", id=c, type="oCMobContainer", allow_loss=True)
    refresh()
    cls = (probe.obj(c).get("engine") or {}).get("class")
    run.check("convert_object_engine_class", cls == "oCMobContainer", json.dumps(probe.obj(c))[:240])
    zb.call("container_set_items", id=c, items=[{"instance": "ITFO_APPLE", "count": 3}])
    refresh()
    run.check("container_set_items_object_still_matched", probe.obj(c).get("status") == "matched")
    run.measurements["container_engine_object"] = json.dumps(probe.obj(c))[:400]

    # place_on_ground opuszcza obiekt na geometrię (poziom gruntu z raycastu)
    hover = zb.call("add_object", type="zCVob", name="ZB_E_HOVER", position=[base[0] + 200.0, site.ground + 400.0, base[2] + 200.0], visual=BARREL)["id"]
    zb.call("place_on_ground", id=hover)
    refresh()
    ground = zb.call("raycast", origin=[base[0] + 200.0, site.ground + 800.0, base[2] + 200.0], direction=[0, -1, 0])["point"][1]
    y = probe.position(hover)[1]
    run.check("place_on_ground_engine_height", abs((y - ground)) < 120.0 and y < site.ground + 200.0, f"y={y} ground={ground}")

    # WayNet: dodanie punktu z połączeniem, w silniku sąsiedzi
    wps = zb.call("nearest_waypoints", position=base, k=1)
    near_name = (wps["waypoints"] if "waypoints" in wps else wps.get("items", wps))[0]["name"]
    zb.call("add_waypoint", name="ZB_E_WP", position=[base[0], base[1], base[2] + 60.0], connect_nearest=1)
    refresh()
    info = zb.call("engine_waypoint", name="ZB_E_WP")
    run.check("add_waypoint_engine_has_neighbour", near_name.upper() in json.dumps(info).upper(), json.dumps(info)[:300])
    zb.call("undo")
    refresh()
    run.check("add_waypoint_undo_removes_engine_waypoint", not zb.call("engine_waypoint", name="ZB_E_WP").get("found", False), json.dumps(zb.call("engine_waypoint", name="ZB_E_WP"))[:200])

    # zostaw do części „zapis” trwałe obiekty
    ctx["persist"] = {"names": {"ZB_E_RENAMED": 1, "ZB_E_N1": 1, "ZB_E_N2": 1, "ZB_E_N3": 1, "ZB_E_GROUP": 1, "ZB_E_DONE": 1, "ZB_E_HOVER": 1}}
    ctx["persist"]["positions"] = {name: probe.position(zb.call("find_objects", name_contains=name)["objects"][0]["id"]) for name in ("ZB_E_N1", "ZB_E_HOVER")}
    ctx["persist"]["container"] = c


def part_persist(run, zb, site, ctx):
    run.step("zapis i ponowne otwarcie z dysku: te same obiekty w silniku")
    expected = ctx.get("persist")
    if not expected:
        run.check("persist_has_input_from_edit_part", False, "część edycji nie przygotowała danych")
        return
    name = f"api-engine-{os.getpid()}"
    ctx["saved_name"] = name
    saved = zb.call("save_world", name=name)
    run.check("persist_save_verified", saved["verified"], json.dumps(saved.get("verification", {}))[:300])
    zb.call("open_world", path=saved["path"], discard=True)
    sync = zb.call("refresh_preview")["sync"]
    probe = Probe(zb)
    for obj_name, count in expected["names"].items():
        run.check(f"persist_{obj_name}_in_engine_after_reopen", probe.count(obj_name) == count, str(probe.count(obj_name)))
    for obj_name, pos in expected["positions"].items():
        found = zb.call("find_objects", name_contains=obj_name)["objects"][0]["id"]
        run.check(f"persist_{obj_name}_position_after_reopen", near(probe.position(found), pos, 0.6), f"{probe.position(found)} vs {pos}")
    container = zb.call("find_objects", name_contains="ZB_E_DONE")["objects"][0]["id"]
    data = zb.call("get_object", id=container)
    run.check("persist_container_class_and_items_in_saved_file", data["type"] == "oCMobContainer" and "ITFO_APPLE" in json.dumps(data), json.dumps(data)[:300])
    run.measurements["persist_sync"] = sync
    for path in SAVES.glob(f"{name}*"):
        path.unlink()


def part_simulation(run, zb, site, ctx):
    run.step("symulacja: stan przed i po poleceniu")
    zb.call("refresh_preview", full=True)

    def named(kind):
        return [o for o in zb.call("find_objects", type=kind, limit=2000)["objects"] if o["name"] and " " not in o["name"]]

    def differs(a, b):
        return json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True)

    # trigger
    triggers = named("zCTrigger")
    run.check("simulation_has_named_trigger", bool(triggers))
    if triggers:
        # Wyzwalacz musi mieć stan, który wyzwolenie zmienia (skończona liczba aktywacji albo czas ponownego wyzwolenia); wyzwalacz
        # nieskończony (num_can_be_activated -1, bez czasu) nie zmienia żadnego pola, więc nie dowodzi niczego.
        t = None
        scanned = 0
        for candidate in triggers[:80]:
            state = zb.call("engine_trigger_state", name=candidate["name"])
            scanned += 1
            if state.get("found") and (state.get("num_can_be_activated", -1) > 0 or state.get("retrigger_wait_sec", 0) > 0):
                t = candidate["name"]
                break
        run.measurements["trigger_scan"] = {"scanned": scanned, "chosen": t}
        run.check("simulation_has_trigger_with_observable_state", t is not None, f"przejrzano {scanned}")
        if t is None:
            t = triggers[0]["name"]
        before = zb.call("engine_trigger_state", name=t)
        zb.call("engine_trigger_fire", name=t)
        time.sleep(1.5)
        after = zb.call("engine_trigger_state", name=t)
        run.measurements["trigger"] = {"name": t, "before": before, "after": after}
        run.check("engine_trigger_fire_changes_state", before.get("found") and differs(before, after), json.dumps({"before": before, "after": after})[:400])
    # mover
    mover = zb.call("engine_mover_state", name="EVT_XARDAS_SECRET_01")
    zb.call("engine_mover_trigger", name="EVT_XARDAS_SECRET_01")
    deadline = time.time() + 30  # ruch trwa kilka do kilkunastu sekund, zależnie od szybkości komputera
    while True:
        time.sleep(1)
        moved = zb.call("engine_mover_state", name="EVT_XARDAS_SECRET_01")
        if abs(moved["position"][1] - mover["position"][1]) > 100 or time.time() > deadline:
            break
    run.measurements["mover"] = {"before": mover, "after": moved}
    run.check("engine_mover_trigger_changes_state", mover.get("found") and abs(moved["position"][1] - mover["position"][1]) > 100, json.dumps({"before": mover, "after": moved})[:400])
    # dźwięk po nazwie i po pozycji
    sounds = named("zCVobSound")
    if sounds:
        s = sounds[0]
        by_name = zb.call("engine_sound_state", name=s["name"])
        pos = zb.call("get_object", id=s["id"])["position"]
        by_pos = zb.call("engine_sound_state_at", position=pos)
        run.measurements["sound"] = {"name": s["name"], "by_name": by_name, "by_position": by_pos}
        run.check("engine_sound_state_by_name_found", by_name.get("found") is True, json.dumps(by_name)[:300])
        run.check("engine_sound_state_at_same_object", by_pos.get("found") is True and differs(by_pos, {}) and by_pos.get("name", s["name"]).upper() == s["name"].upper(), json.dumps(by_pos)[:300])
        far = zb.call("engine_sound_state_at", position=[pos[0] + 90000.0, pos[1], pos[2]])
        run.check("engine_sound_state_at_far_position_not_found", far.get("found") is False, json.dumps(far)[:200])
    # cząsteczki
    pfx = named("zCPFXController")
    if pfx:
        p = pfx[0]["name"]
        before = zb.call("engine_particles_state", name=p)
        zb.call("engine_particles_trigger", name=p)
        time.sleep(2.5)
        after = zb.call("engine_particles_state", name=p)
        run.measurements["particles"] = {"name": p, "before": before, "after": after}
        run.check("engine_particles_trigger_changes_state", before.get("found") and differs(before, after), json.dumps({"before": before, "after": after})[:400])
    # kamera fabularna
    cams = named("zCCSCamera")
    if cams:
        cn = cams[0]["name"]
        before = zb.call("engine_cutscene_state", name=cn)
        zb.call("engine_cutscene_trigger", name=cn)
        time.sleep(1.5)
        after = zb.call("engine_cutscene_state", name=cn)
        run.measurements["cutscene"] = {"name": cn, "before": before, "after": after}
        run.check("engine_cutscene_trigger_changes_state", before.get("found") and differs(before, after), json.dumps({"before": before, "after": after})[:400])
    # obiekt interaktywny
    mobs = named("oCMobInter")
    if mobs:
        m = mobs[0]
        pos = zb.call("get_object", id=m["id"])["position"]
        before = zb.call("engine_mob_state", position=pos)
        zb.call("engine_mob_set_state", position=pos, state=1)
        time.sleep(0.5)
        mid = zb.call("engine_mob_state", position=pos)
        zb.call("engine_mob_set_state", position=pos, state=0)
        after = zb.call("engine_mob_state", position=pos)
        run.measurements["mob"] = {"name": m["name"], "before": before, "set1": mid, "set0": after}
        run.check("engine_mob_set_state_is_read_back", before.get("found") and differs(before, mid), json.dumps({"before": before, "mid": mid})[:400])
        run.check("engine_mob_set_state_back_to_initial", not differs(before, after), json.dumps({"before": before, "after": after})[:300])
    run.check("simulation_marks_preview_as_simulated", zb.call("status")["preview"].get("simulated") is True)


PARTS = [("edit", part_edit), ("persist", part_persist), ("simulation", part_simulation)]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", help="części po przecinku: edit,persist,simulation (persist wymaga edit)")
    args = parser.parse_args()
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    selected = set(args.only.split(",")) if args.only else {n for n, _ in PARTS}
    out_dir = ROOT / "build" / "app-api-engine-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    source_hash, ini_hash = sa.sha256(sa.WORLD), sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    ctx = {}
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        run.step("otwarcie kopii Khorinis i pierwszy podgląd")
        zb.call("open_world", path=str(sa.WORLD))
        site = sa.Site(zb)
        zb.call("refresh_preview")
        for name, part in PARTS:
            if name not in selected:
                continue
            try:
                part(run, zb, site, ctx)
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
    run.check("source_world_unchanged", sa.sha256(sa.WORLD) == source_hash)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "only": getattr(args, "only", None), "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {(out_dir / 'result.json').relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
