#!/usr/bin/env python3
"""Zmiany skompilowanej siatki (set_polygon_material, set_polygon_uv, transform_uv, set_material) potwierdzone w Gothic II.

Dla OLDWORLD i NEWWORLD, tylko publicznymi poleceniami programu na kopii świata:
stan A -> edycje -> stan B -> cofnięcie (dokładnie A) -> ponowienie (dokładnie B) -> zapis, otwarcie z dysku, pełne wczytanie (nadal B).

Stan to odczyty z procesu gry:
- light_dump: rogi KAŻDEGO wielokąta świata (pozycja, normalna, kolor światła, UV) i mapa światła. Poza edytowanymi wielokątami nic nie
  może się różnić (dwa wczytania bez edycji, z rysowaniem w miejscu testu między nimi, są kontrolą), więc ponowny zapis siatki przez program nie psuje reszty geometrii ani oświetlenia;
- lightmapy niezależnie od programu i ZenKit (lightmap_reader.py): piksele każdej tekstury i mapa każdego wielokąta z pamięci silnika
  (light_dump) oraz format, wymiary i wszystkie mipmapy ze świata zapisanego przez samą grę. Na każdym etapie równe stanowi A. Kontrola
  negatywna: jeden zmieniony bit obrazu w roboczej kopii zapisu, wczytany do gry, musi zostać wykryty w obu odczytach;
- save_world_compiled: gra sama zapisuje świat ze swojej pamięci, z niego odczytujemy materiał wielokątów i pola materiałów;
- promień silnika w dół: kolizja;
- zrzut ekranu: wielokąt z nową teksturą wygląda inaczej, a po cofnięciu tak jak przedtem.
Oczekiwane wartości liczymy z parametrów polecenia, nie z odpowiedzi programu.

  python scripts/app/scenario_mesh_edits.py [--worlds oldworld,newworld]
Wynik: build/app-mesh-edits/<znacznik>/result.json
"""
import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "app"))
import lightmap_reader as lm  # noqa: E402
import diag_light_sectors as dl  # noqa: E402  (raw_call: polecenie wprost do wtyczki)
import scenario_agent as sa  # noqa: E402
from png_stats import read_png  # noqa: E402
from zenbridge.offline_backend import OfflineBackend  # noqa: E402

ROOT = sa.ROOT
SAVES = ROOT / "sandbox" / "zenbridge" / "saves"
SAVE_TIMEOUT = 3 * 3600  # zapis dużego świata przez samą grę bywa bardzo wolny (KNOWN_LIMITATIONS: zCSparseArray::Find), to nie zawieszenie
GAME_WORLDS = ROOT / "sandbox/native-regression/game/_work/Data/Worlds"
EXE = Path(os.environ.get("ZENBRIDGE_OFFLINE_EXE") or ROOT / "build/integration-x64/src/offline/Release/zenbridge-offline.exe")
WORLDS = {"oldworld": sa.WORLD.parents[1] / "OLDWORLD/OLDWORLD.ZEN", "newworld": sa.WORLD}
SOLID_RAY = 0x821  # flagi z zCWaypoint::CorrectHeight: siatka i obiekty z kolizją


def corner_key(vertices):
    return tuple(sorted(tuple(round(c, 1) for c in v) for v in vertices))


def refused(zb, command, **params):
    try:
        zb.call(command, **params)
    except sa.ApiError as e:
        return e.code
    return None


class Engine:
    def __init__(self, run, zb, label, edited_keys):
        self.run, self.zb, self.label, self.keys = run, zb, label, edited_keys
        self.alpha = {}  # etap -> alfa kolorów materiałów
        self.save_seconds = {}  # etap -> czas zapisu świata przez grę
        self.maps_a = {}  # źródło ("memory", "game_save") -> lightmapy stanu A
        self.map_differences = {}  # etap -> źródło -> różnice wobec stanu A

    def lightmaps(self, stage, where, world):
        first = self.maps_a.setdefault(where, world)
        self.map_differences.setdefault(stage, {})[where] = lm.differences(first, world)
        return lm.fingerprint(world)

    def polygons(self, stage):
        """Skrót wszystkich wielokątów poza edytowanymi oraz pełne dane edytowanych."""
        path = self.run.out_dir / f"{self.label}_{stage}.jsonl"
        info = dl.raw_call(f"light_dump {path}")
        if info.get("unreadable_lightmaps") != 0:
            raise RuntimeError(f"silnik nie oddał danych lightmap: {info}")
        digest, edited, corners, count = hashlib.sha256(), {}, [], 0
        maps = {"textures": [], "maps": [], "polygons": array("i")}

        def flush():
            nonlocal count
            if not corners:
                return
            count += 1
            key = corner_key([c[0] for c in corners])
            if key in self.keys:
                edited.setdefault(key, []).append(list(corners))
            else:
                digest.update(json.dumps(corners).encode())

        with open(path, encoding="ascii") as f:
            last = None
            for line in f:
                j = json.loads(line)
                kind = j.get("kind")
                if kind == "tex":
                    pixels = base64.b64decode(j["px"])
                    if j["tex_id"] != len(maps["textures"]) or not j["w"] or len(pixels) != j["bytes"] or j["bytes"] != j["pitch"] * j["h"]:
                        raise RuntimeError(f"niepełny odczyt tekstury lightmap: { {k: v for k, v in j.items() if k != 'px'} }")
                    maps["textures"].append({"width": j["w"], "height": j["h"], "bytes_per_pixel": j["pitch"] / j["w"],
                                             "levels": [{"bytes": len(pixels), "sha256": hashlib.sha256(pixels).hexdigest()}]})
                elif kind == "map":
                    maps["maps"].append({"vectors": [j["origin"], j["up"], j["right"]], "texture": j["tex_id"]})
                elif kind == "poly":
                    maps["polygons"].append(j["map_id"])
                if "corner" not in j:
                    continue
                if j["poly"] != last:
                    flush()
                    corners, last = [], j["poly"]
                corners.append(((j["x"], j["y"], j["z"]), (j["u"], j["v"]), (j["r"], j["g"], j["b"]), (j["nx"], j["ny"], j["nz"])))
            flush()
        path.unlink()
        return {"polygons": count, "reported": info.get("polys"), "others": digest.hexdigest(), "edited": edited, "lightmaps": self.lightmaps(stage, "memory", maps)}

    def saved_by_game(self, stage, polygons, materials):
        """Materiał wielokątów i pola materiałów ze świata, który gra zapisała ze swojej pamięci."""
        name = f"zb-mesh-{os.getpid()}-{stage}.ZEN"
        path = GAME_WORLDS / name
        off = OfflineBackend(EXE)
        try:
            started = time.time()
            answer = dl.raw_call(f"save_world_compiled {name}", timeout=SAVE_TIMEOUT)
            self.save_seconds[stage] = round(time.time() - started, 1)
            if not answer.get("bytes"):
                raise RuntimeError(f"gra nie zapisała świata: {answer}")
            off.start()
            session = off.call("open_world", path=str(path))["session"]
            rows = off.call("list_materials", session=session)["items"]
            alpha = {m["name"]: m["color"][3] for m in rows}
            for m in rows:  # alfę koloru silnik ustawia zależnie od stanu tekstury przy wczytaniu; sprawdza to osobna kontrola bez edycji
                m["color"] = m["color"][:3]
            self.alpha[stage] = alpha
            polys = {i: off.call("get_polygon", session=session, polygon=i) for i in polygons}
            (self.run.out_dir / f"{self.label}_{stage}_materials.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
            for m in rows:  # mieszanie portalu przełącza samo rysowanie, zależnie od odległości kamery; tak samo w scenario_material_state.py
                if m["name"].upper().startswith(("P:", "PN:", "PI:")):
                    m.pop("alpha_func")
            return {"lightmap_count": off.call("geometry_summary", session=session)["lightmaps"], "lightmaps": self.lightmaps(stage, "game_save", lm.canonical(lm.read(path))),
                    "polygons": {i: {"material": rows[p["material"]]["name"], "key": corner_key(p["vertices"]), "lightmap": p["lightmap"]} for i, p in polys.items()},
                    "materials": {m: {k: v for k, v in rows[m].items() if k != "index"} for m in materials},
                    "other_materials": hashlib.sha256(json.dumps([r for r in rows if r["index"] not in materials], sort_keys=True).encode()).hexdigest()}
        finally:
            off.stop()
            try:
                path.unlink(missing_ok=True)
            except PermissionError:  # gra wciąż pisze plik: nie zasłaniaj właściwego błędu, usunie go main()
                pass

    def state(self, stage, plan):
        ray = {k: dl.raw_call(f"raycast {p[0]} {p[1] + 60.0} {p[2]} 0 -2000 0 {SOLID_RAY}") for k, p in plan["rays"].items()}
        return {**self.polygons(stage), "game": self.saved_by_game(stage, plan["polygons"], plan["materials"]),
                "ground": {k: round(r["point"][1], 1) if r.get("hit") else None for k, r in ray.items()}}


def choose(zb):
    """Cztery płaskie wielokąty terenu pod punktami tras, każdy z innego materiału, bez portali i sektorów."""
    rows = {m["index"]: m for m in zb.call("list_materials")["items"]}
    out, used = [], set()
    for wp in zb.call("list_waypoints", limit=1000)["waypoints"]:
        x, y, z = wp["position"]
        hit = zb.call("raycast", origin=[x, y + 20.0, z], direction=[0, -1, 0], max_distance=300)
        if not hit.get("hit") or hit.get("polygon") is None:
            continue
        p = zb.call("get_polygon", polygon=hit["polygon"])
        material = rows[p["material"]]
        name, flags = material["name"].upper(), p["flags"]
        if (material["index"] in used or material["disable_collision"] or name.startswith(("P:", "PN:", "PI:", "S:")) or "GHOST" in name
                or flags["portal"] or flags["sector"] or flags["lod"] or not material["texture"]):
            continue
        used.add(material["index"])
        out.append({"polygon": hit["polygon"], "point": hit["point"], "info": p, "material": material})
        if len(out) == 4:
            return out, rows
    raise RuntimeError("za mało pasujących wielokątów")


def picture(run, zb, point, label):
    zb.call("set_camera", position=[point[0] - 150.0, point[1] + 260.0, point[2] - 150.0], target=point)
    time.sleep(1.5)
    pixel = zb.call("project_points", points=[point])["points"][0]["pixel"]
    shot = Path(zb.call("screenshot")["path"])
    run.keep(shot, label)
    return run.out_dir / f"{label}.png", pixel  # program zapisuje każdy zrzut pod tą samą nazwą


def patch_difference(a, b, pixel, half=12):
    """Średnia różnica składowych w kwadracie wokół środka edytowanego wielokąta."""
    (wa, ha, ba, pa), (wb, hb, bb, pb) = read_png(a), read_png(b)
    assert (wa, ha, ba) == (wb, hb, bb)
    cx, cy = int(pixel[0]), int(pixel[1])
    values = [abs(pa[(y * wa + x) * ba + c] - pb[(y * wa + x) * ba + c]) for y in range(cy - half, cy + half) for x in range(cx - half, cx + half) for c in range(3)]
    return round(sum(values) / len(values), 2)


def damaged_lightmap(run, zb, eng, plan, label, saved, copy, count):
    """Kontrola negatywna: jeden bit jednego piksela, w roboczej kopii zapisu; oryginału świata nie dotyka."""
    run.step(f"{label}: kontrola negatywna, uszkodzony jeden piksel lightmapy")
    shutil.copyfile(saved, copy)
    world = lm.read(copy)
    texture = world["maps"][next(m for m in world["polygons"] if m >= 0)]["texture"]
    flip = lm.flip_one_bit(copy, texture, world["textures"][texture]["levels"][0]["bytes"] // 2)
    in_file = lm.differences(world, lm.read(copy))
    run.check(f"{label}_damaged_pixel_found_in_file", in_file == [{"what": "textures", "index": texture, "field": "pixels, level 0"}], json.dumps(in_file[:3]))
    zb.call("open_world", path=str(copy), discard=True)
    zb.call("refresh_preview", full=True)
    state = eng.state("damaged", plan)
    found = eng.map_differences["damaged"]
    run.measurements[f"{label}_damaged_pixel"] = {"flip": flip, "found": {k: v[:5] for k, v in found.items()}, "lightmap_count": [count, state["game"]["lightmap_count"]]}
    for where in ("memory", "game_save"):
        images = {x["index"] for x in found[where] if x["what"] == "textures" and str(x.get("field")).startswith("pixels")}
        run.check(f"{label}_damaged_pixel_found_in_{where}", len(images) == 1 and all(x["what"] == "textures" and x["index"] in images for x in found[where]), json.dumps(found[where][:3]))
    run.check(f"{label}_damaged_pixel_invisible_to_the_old_count_check", state["game"]["lightmap_count"] == count, str(count))


def scenario(run, zb, label):
    source = WORLDS[label]
    save = f"mesh-edits-{label}-{os.getpid()}"
    digest = sa.sha256(source)
    run.step(f"{label}: stan A")
    zb.call("open_world", path=str(source), discard=True)
    (a, b, c, d), rows = choose(zb)
    other = next(m for m in rows.values() if m["texture"] and m["index"] not in {x["material"]["index"] for x in (a, b, c, d)}
                 and not m["name"].upper().startswith(("P", "S:", "GHOST")) and "WATER" not in m["texture"].upper())
    plan = {"polygons": [x["polygon"] for x in (a, b, c)], "materials": [d["material"]["index"], other["index"]], "rays": {"no_collision": d["point"], "control": b["point"]}}
    keys = {corner_key(x["info"]["vertices"]) for x in (b, c)}
    eng = Engine(run, zb, label, keys)
    zb.call("refresh_preview")
    home = zb.call("status")["camera"]

    def reload(full=False):
        """Wczytanie z kamerą w miejscu startowym. Silnik przy rysowaniu przesuwa wierzchołki falujących roślin i wody, więc odczyt po
        rysowaniu w miejscu testu różniłby się także bez edycji (NEWWORLD: 240 wielokątów)."""
        zb.call("set_camera", position=home["position"], target=home["target"])
        zb.call("refresh_preview", full=full)

    before = eng.state("A", plan)
    shot_a, pixel = picture(run, zb, a["point"], f"{label}_A")
    reload(full=True)
    again = eng.state("A_reloaded", plan)
    run.check(f"{label}_control_reload_without_edits_changes_nothing", again == before, json.dumps([[k for k in again if again[k] != before[k]], {k: v[:3] for k, v in eng.map_differences["A_reloaded"].items()}]))
    original = lm.read(source)
    memory, written = eng.maps_a["memory"], eng.maps_a["game_save"]
    conversions = lm.differences(lm.canonical(original), written)
    run.check(f"{label}_game_save_lightmaps_equal_the_source_file_except_numbering", not conversions, json.dumps([len(conversions), conversions[:3]]))
    run.measurements[f"{label}_lightmaps"] = {"source": lm.summary(original), "game_save": lm.summary(written), "source_vs_game_save": [len(conversions), conversions[:20]],
                                              "memory": {"textures": len(memory["textures"]), "maps": len(memory["maps"]), "bytes_per_pixel": sorted({x["bytes_per_pixel"] for x in memory["textures"]})}}
    run.check(f"{label}_lightmap_pixels_in_engine_memory_equal_the_source_file", len(memory["textures"]) > 0 and lm.used_pixels(memory) == lm.used_pixels(original) == lm.used_pixels(written),
              f"obrazów {len(memory['textures'])}, map {len(memory['maps'])}")
    changed_alpha = {k for k, v in eng.alpha["A"].items() if eng.alpha["A_reloaded"][k] != v}
    base_revision = zb.call("status")["world"]["revision"]

    run.step(f"{label}: edycje i stan B")
    uv_b = [[0.125 * k + 0.5, 0.25 * k - 0.5] for k in range(b["info"]["vertex_count"])]
    zb.call("geometry_open") if label == "oldworld" else None
    zb.call("set_polygon_material", polygons=[a["polygon"]], material=other["index"])
    if label == "oldworld":
        run.check(f"{label}_open_workshop_becomes_stale", zb.call("geometry_status")["stale"] is True and refused(zb, "compile_geometry") is not None)
        zb.call("geometry_discard")
    zb.call("set_polygon_uv", polygon=b["polygon"], uv=uv_b)
    zb.call("transform_uv", polygons=[c["polygon"]], offset=[0.25, 0.5], scale=[2.0, 2.0], rotate_degrees=90, pivot=[0, 0])
    zb.call("set_material", index=d["material"]["index"], field="disable_collision", value=True)
    zb.call("set_material", index=d["material"]["index"], field="texture", value=other["texture"])
    edits = zb.call("status")["world"]["revision"] - base_revision
    portal = next((m["index"] for m in rows.values() if m["name"].upper().startswith(("P:", "PN:", "PI:", "S:"))), None)
    if portal is not None:
        run.check(f"{label}_portal_and_sector_materials_refused", [refused(zb, "set_polygon_material", polygons=[a["polygon"]], material=portal),
                  refused(zb, "set_material", index=portal, field="name", value="ZWYKLY")] == ["structural_material"] * 2)
    # Obrót o 90 stopni wokół (0,0) po skali 2, potem przesunięcie: (u, v) -> (-2v + 0,25; 2u + 0,5).
    uv_c = [[-2.0 * v + 0.25, 2.0 * u + 0.5] for u, v in c["info"]["uv"]]
    want_uv = {corner_key(x["info"]["vertices"]): {tuple(round(q, 1) for q in v): uv for v, uv in zip(x["info"]["vertices"], uvs)} for x, uvs in ((b, uv_b), (c, uv_c))}

    def check_b(state, stage):
        def uv_ok(key):
            copies = state["edited"].get(key, [])
            return bool(copies) and all(all(abs(p - q) < 2e-3 for p, q in zip(uv, want_uv[key][tuple(round(e, 1) for e in v)])) for poly in copies for v, uv, *_ in poly)

        game, start = state["game"], before["game"]
        run.check(f"{label}_{stage}_set_polygon_uv_in_engine", uv_ok(corner_key(b["info"]["vertices"])))
        run.check(f"{label}_{stage}_transform_uv_in_engine", uv_ok(corner_key(c["info"]["vertices"])))
        run.check(f"{label}_{stage}_set_polygon_material_in_engine", game["polygons"][a["polygon"]]["material"] == other["name"] and
                  game["polygons"][a["polygon"]]["key"] == corner_key(a["info"]["vertices"]) and
                  all(game["polygons"][x["polygon"]]["material"] == x["material"]["name"] for x in (b, c)), json.dumps({k: v["material"] for k, v in game["polygons"].items()}))
        got, was = game["materials"][d["material"]["index"]], start["materials"][d["material"]["index"]]
        run.check(f"{label}_{stage}_set_material_in_engine", got == {**was, "disable_collision": True, "texture": other["texture"], "color": game["materials"][other["index"]]["color"]} and
                  game["materials"][other["index"]] == start["materials"][other["index"]], json.dumps({k: v for k, v in got.items() if v != was[k]}))
        run.check(f"{label}_{stage}_collision_off_in_engine", state["ground"]["no_collision"] != before["ground"]["no_collision"] and state["ground"]["control"] == before["ground"]["control"],
                  json.dumps([before["ground"], state["ground"]]))
        run.check(f"{label}_{stage}_all_other_polygons_and_light_unchanged", state["others"] == before["others"] and state["polygons"] == before["polygons"] == state["reported"], str(state["polygons"]))
        run.check(f"{label}_{stage}_lightmap_pixels_and_assignment_in_engine_memory_unchanged", not eng.map_differences[stage]["memory"], json.dumps(eng.map_differences[stage]["memory"][:3]))
        run.check(f"{label}_{stage}_lightmap_format_mipmaps_and_pixels_in_game_save_unchanged", not eng.map_differences[stage]["game_save"], json.dumps(eng.map_differences[stage]["game_save"][:3]))
        run.check(f"{label}_{stage}_lightmap_count_and_other_materials_unchanged", game["lightmap_count"] == start["lightmap_count"] and game["other_materials"] == start["other_materials"] and
                  all(game["polygons"][i]["lightmap"] == start["polygons"][i]["lightmap"] for i in plan["polygons"]), str(game["lightmap_count"]))

    reload()
    state_b = eng.state("B", plan)
    eng.map_differences["edited"] = eng.map_differences["B"]
    check_b(state_b, "edited")
    shot_b, _ = picture(run, zb, a["point"], f"{label}_B")
    changed = patch_difference(shot_a, shot_b, pixel)

    run.step(f"{label}: cofnięcie i ponowienie")
    for _ in range(edits):
        zb.call("undo")
    reload()
    state = eng.state("undo", plan)
    run.check(f"{label}_undo_engine_state_equals_A", edits == 5 and state == before, str([k for k in state if state[k] != before[k]]))
    shot_u, _ = picture(run, zb, a["point"], f"{label}_undo")
    restored = patch_difference(shot_a, shot_u, pixel)
    run.check(f"{label}_new_texture_is_visible_and_undo_removes_it", changed > 4.0 and changed > 3 * restored, f"zmiana {changed}, po cofnięciu {restored}")
    for _ in range(edits):
        zb.call("redo")
    reload()
    state = eng.state("redo", plan)
    run.check(f"{label}_redo_engine_state_equals_B", state == state_b, str([k for k in state if state[k] != state_b[k]]))

    unstable = {k for alpha in eng.alpha.values() for k, v in alpha.items() if v != eng.alpha["A"][k]}
    run.check(f"{label}_material_alpha_differs_only_as_in_control", unstable <= changed_alpha, json.dumps(sorted(unstable)))
    run.step(f"{label}: zapis, otwarcie z dysku, pełne wczytanie")
    try:
        saved = zb.call("save_world", name=save)
        run.check(f"{label}_save_verified", saved["verified"], json.dumps(saved["verification"]))
        stored = lm.differences(lm.canonical(original), lm.canonical(lm.read(saved["path"])))  # ZenKit zapisuje tekstury w dowolnej kolejności
        run.check(f"{label}_saved_file_lightmaps_equal_the_source_except_numbering", not stored, json.dumps(stored[:3]))
        zb.call("open_world", path=saved["path"], discard=True)
        zb.call("refresh_preview", full=True)  # nowo otwarty świat: kamera znów w miejscu startowym
        state = eng.state("reopened", plan)
        check_b(state, "reopened")
        run.check(f"{label}_reopened_engine_state_equals_B", state == state_b, str([k for k in state if state[k] != state_b[k]]))
        damaged_lightmap(run, zb, eng, plan, label, Path(saved["path"]), SAVES / f"{save}-uszkodzony.ZEN", state["game"]["lightmap_count"])
    finally:
        for path in SAVES.glob(f"{save}*"):
            path.unlink()
    run.measurements[label] = {"game_save_seconds": eng.save_seconds, "polygons": plan["polygons"], "materials": {"new": other["name"], "edited": d["material"]["name"]}, "engine_polygons": before["polygons"],
                               "ground": [before["ground"], state_b["ground"]], "pixel_difference": {"edited": changed, "undo": restored}}
    run.check(f"{label}_source_world_unchanged", sa.sha256(source) == digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--worlds", default=",".join(WORLDS))
    args = parser.parse_args()
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-mesh-edits" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    ini_hash = sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        for label in args.worlds.split(","):
            scenario(run, zb, label)
    except Exception as e:  # noqa: BLE001  (wynik zapisujemy także przy błędzie)
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        try:  # zwykłe zamknięcie, żeby program sam przywrócił Gothic.ini
            zb.call("shutdown")
            program.wait(timeout=60)
        except Exception:  # noqa: BLE001
            program.kill()
            program.wait(timeout=15)
        for path in GAME_WORLDS.glob(f"zb-mesh-{os.getpid()}-*"):
            path.unlink()
    run.check("program_exited", program.returncode == 0, f"exit={program.returncode}")
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {(out_dir / 'result.json').relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
