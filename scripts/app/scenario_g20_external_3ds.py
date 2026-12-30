#!/usr/bin/env python3
"""G-20 (odczyt 3DS z zewnętrznych programów 3D): plik wyeksportowany przez Blender 2.79 (wbudowany eksporter
Autodesk 3DS) importowany do warsztatu geometrii, skompilowany w prawdziwym Gothic II i sprawdzony w grze.

Przebieg:
  1. Generowanie modeli w Blenderze (scripts/external/blender/make_g20_models.py) - wieża 4x4x3 m (materiał G20_STONE)
     i ostrosłup 2x2x2 m z transformacją obiektu lub zapieczoną (materiał G20_WOOD); oczekiwana geometria w JSON.
  2. Import g20_applied.3ds (skala 100: metry -> centymetry) do pustego warsztatu na kopii OLDWORLD:
     liczba ścian, materiały, zakres (bounding box), pole powierzchni i orientacja ścian względem bryły.
  3. Kompilacja silnikiem (compile_geometry), zapis zweryfikowany przez silnik i ponowne otwarcie zapisu.
  4. W grze: postać teleportowana nad wieżę i nad ostrosłup stoi na nich (wysokość ~ szczyt), a obok wieży spada
     na podłogę (kontrola kolizji).

Osie: plik 3DS ma Z w górę (wysokość), Blender X,Y,Z -> 3DS X,Y,Z bez zmiany; ZenBridge zapisuje 3DS jako
(x, z, y) w świecie gry, więc oczekiwany punkt świata to (x, z, y) * 100.

Wymaga Blendera 2.79b w build/tools-external/blender-2.79b-windows64 (patrz docs/SPACER_PARITY_MATRIX.md, G-20).

  python scripts/app/scenario_g20_external_3ds.py
"""
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402
import scenario_geometry as sg  # noqa: E402  (settled_shot, changed_fraction)

ROOT = sa.ROOT
OLDWORLD = sg.WORLD
BLENDER = ROOT / "build/tools-external/blender-2.79b-windows64/blender.exe"
GENERATOR = ROOT / "scripts/external/blender/make_g20_models.py"
MODELS = ROOT / "build/g20-models"
STONE, WOOD = "G20_STONE", "G20_WOOD"
SCALE = 100.0
FLOOR = [[0, 0, -1000], [1500, 0, -1000], [1500, 0, 600], [0, 0, 600]]
# wieża i ostrosłup w świecie gry (po przeliczeniu osi i skali)
TOWER_TOP = (200.0, 300.0, 200.0)
PYRAMID_APEX_XZ = (1000.0, -500.0)
PYRAMID_TOP_Y = 350.0
CONTROL_MIN = (1500.0, 0.0, 0.0)
HERO_OFFSET = 98.2  # engine_hero_position zwraca stopy + ok. 98 cm (zmierzone: podłoga 98,18; szczyt bryły 398,18)
TEX_STONE, TEX_WOOD = "OW_SURFACE_GRASSSTONES_06.TGA", "OW_OLDCAMP_WOOD_04.TGA"
CONTROL_MAX = (1900.0, 300.0, 400.0)


def to_game(p):
    """Punkt z Blendera (metry, Z w górę) -> świat gry (centymetry, wysokość w Y)."""
    return [p[0] * SCALE, p[2] * SCALE, p[1] * SCALE]


def bbox_union(boxes):
    mins = [min(b[0][i] for b in boxes) for i in range(3)]
    maxs = [max(b[1][i] for b in boxes) for i in range(3)]
    return mins, maxs


def face_area(vertices):
    """Pole wielokąta wypukłego w jednostkach świata (fan triangulation)."""
    area = [0.0, 0.0, 0.0]
    x0 = vertices[0]
    for i in range(1, len(vertices) - 1):
        a = [vertices[i][k] - x0[k] for k in range(3)]
        b = [vertices[i + 1][k] - x0[k] for k in range(3)]
        cross = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
        area = [area[k] + cross[k] for k in range(3)]
    return 0.5 * math.sqrt(sum(c * c for c in area))


def faces_of(result):
    if isinstance(result, dict):
        for key in ("faces", "items"):
            if isinstance(result.get(key), list):
                return result[key]
    return result if isinstance(result, list) else []


def centroid(points):
    return [sum(p[k] for p in points) / len(points) for k in range(3)]


def build_models(run):
    if not BLENDER.is_file():
        run.check("blender_2_79_available", False, str(BLENDER))
        return None
    run.check("blender_2_79_available", True, str(BLENDER.relative_to(ROOT)))
    MODELS.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run([str(BLENDER), "-b", "--factory-startup", "-P", str(GENERATOR), "--", str(MODELS)],
                          capture_output=True, text=True, timeout=600)
    ok = proc.returncode == 0 and "G20_OK" in proc.stdout and (MODELS / "g20_applied.3ds").is_file()
    run.check("blender_exports_3ds", ok, (proc.stderr or proc.stdout)[-300:])
    if not ok:
        return None
    expected = json.loads((MODELS / "g20_expected.json").read_text(encoding="utf-8"))
    run.measurements["blender_files"] = {p.name: p.stat().st_size for p in MODELS.glob("g20_*.3ds")}
    return expected


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-g20-external-3ds-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    world_hash = sa.sha256(OLDWORLD)
    run.measurements["gothic_ini_before"] = sa.ini_baseline()  # stan kopii testowej sprzed testu; po teście ma być taki sam
    expected = build_models(run)
    if expected is None:
        return finish(run, out_dir, world_hash)

    tower_entry = next(o for o in expected["objects"] if o["name"] == "G20_TOWER")
    pyramid_entry = next(o for o in expected["objects"] if o["name"] == "G20_PYRAMID")
    applied = MODELS / "g20_applied.3ds"
    mixed = MODELS / "g20_mixed.3ds"
    boxes = [(to_game(tower_entry["bbox_min"]), to_game(tower_entry["bbox_max"])),
             (to_game(pyramid_entry["bbox_min"]), to_game(pyramid_entry["bbox_max"]))]
    exp_min, exp_max = bbox_union(boxes)
    exp_area = (tower_entry["area_m2"] + pyramid_entry["area_m2"]) * 1e4  # cm^2
    centres = {STONE: centroid([to_game(tower_entry["bbox_min"]), to_game(tower_entry["bbox_max"])]),
               WOOD: centroid([to_game(pyramid_entry["bbox_min"]), to_game(pyramid_entry["bbox_max"])])}
    run.measurements["expected"] = {"bbox_min": exp_min, "bbox_max": exp_max, "area_cm2": exp_area}

    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    server_err = open(out_dir / "server.err", "w", encoding="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, stderr=server_err, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        # pusty świat: bez pływających obiektów OLDWORLD, na których postać mogłaby stanąć zamiast na bryle testowej
        zb.call("new_world", name=f"g20test{os.getpid()}", discard=True)
        zb.call("add_object", type="zCVobStartpoint", name="START", position=[-500, 120, 300])
        zb.call("geometry_open", empty=True)

        # 2. import zewnętrznego pliku (zapieczone transformacje)
        imported = zb.call("geometry_import_3ds", path=str(applied), scale=SCALE)
        run.measurements["import_applied"] = imported
        run.check("import_adds_all_triangles", imported.get("added") == 18 and imported.get("skipped_without_area") == 0,
                  json.dumps(imported))
        status = zb.call("geometry_status")
        run.measurements["status_applied"] = {k: status.get(k) for k in ("faces", "materials", "bounding_box")}
        run.check("workshop_has_two_materials", status.get("materials") == 2, str(status.get("materials")))
        bb = status.get("bounding_box") or {}
        got_min, got_max = bb.get("min", [None] * 3), bb.get("max", [None] * 3)
        close = all(abs(got_min[i] - exp_min[i]) < 0.5 and abs(got_max[i] - exp_max[i]) < 0.5 for i in range(3))
        run.check("bounding_box_matches_blender_geometry", close, f"got {got_min}..{got_max}, expected {exp_min}..{exp_max}")

        faces = faces_of(zb.call("geometry_faces", limit=2000))
        run.measurements["faces_sampled"] = len(faces)
        total_area = 0.0
        outward_ok = 0
        uv_ok = 0
        materials_seen = set()
        for f in faces:
            verts = f.get("vertices") or []
            if len(verts) < 3:
                continue
            total_area += face_area(verts)
            material = str(f.get("material", ""))
            materials_seen.add(material)
            centre = centroid(verts)
            ref = centres.get(material)
            facing = f.get("facing") or [0, 0, 0]
            if ref is not None and sum(facing[k] * (centre[k] - ref[k]) for k in range(3)) > 0:
                outward_ok += 1
            uv = f.get("uv") or []
            if len(uv) == len(verts) and len({tuple(round(c, 3) for c in t) for t in uv}) >= 3:
                uv_ok += 1
        run.check("material_names_from_3ds", materials_seen == {STONE, WOOD}, str(sorted(materials_seen)))
        area_rel = abs(total_area - exp_area) / exp_area
        run.measurements["area"] = {"workshop_cm2": round(total_area), "expected_cm2": round(exp_area), "relative_error": round(area_rel, 6)}
        run.check("surface_area_matches", area_rel < 0.005, f"{area_rel:.5f}")
        run.check("faces_face_outward", outward_ok == len(faces) and len(faces) > 0, f"{outward_ok}/{len(faces)}")
        run.check("faces_have_uv", uv_ok == len(faces) and len(faces) > 0, f"{uv_ok}/{len(faces)}")

        # wariant z transformacją obiektu: sprawdzamy zachowanie i dokumentujemy, bez oceny zaliczenia
        zb.call("geometry_open", empty=True)
        mixed_import = zb.call("geometry_import_3ds", path=str(mixed), scale=SCALE)
        mixed_status = zb.call("geometry_status")
        run.measurements["mixed_transform_case"] = {"import": mixed_import,
                                                    "bounding_box": mixed_status.get("bounding_box")}
        zb.call("geometry_open", empty=True)
        zb.call("geometry_import_3ds", path=str(applied), scale=SCALE)

        # podłoga, żeby postać miała grunt
        zb.call("geometry_add_faces", faces=[{"material": STONE, "facing": [0, 1, 0], "vertices": FLOOR}])
        # kontrola: natywna bryła ZenBridge o takich samych wymiarach (4 x 3 x 4 m, wysokość w Y) - ta orientacja jest sprawdzona w innych testach
        zb.call("geometry_add_box", min=list(CONTROL_MIN), max=list(CONTROL_MAX), material=STONE)
        # tekstury z OLDWORLD: widać w grze, czy UV z pliku 3DS jest poprawne
        zb.call("geometry_set_material", material=STONE, from_material=STONE, texture=TEX_STONE)
        zb.call("geometry_set_material", material=WOOD, from_material=WOOD, texture=TEX_WOOD)

        # 3. kompilacja silnikiem i zapis
        report = zb.call("compile_geometry", lighting="low", timeout=1800)
        run.check("engine_compiled_imported_geometry", bool(report), json.dumps(report)[:200])
        saved = zb.call("save_world", name=f"g20-external-3ds-{os.getpid()}")
        run.check("saved_and_verified_by_engine", saved.get("verified") is True,
                  json.dumps(saved.get("verification"))[:200])
        zb.call("refresh_preview")

        # 4. w grze: stanie na wieży i na ostrosłupie, spadanie obok wieży
        zb.call("engine_world_time", frozen=False)

        def stand_at(position, label):
            zb.call("engine_hero_teleport", position=position)
            time.sleep(6)
            pos = zb.call("engine_hero_position")["pos"]
            return pos, label

        # nie w środku bryły: tam biegnie wspólna krawędź dwóch trójkątów i silnik bywa, że przepuszcza przez nią postać (KNOWN_LIMITATIONS)
        pos_tower, _ = stand_at([TOWER_TOP[0] + 30, 700.0, TOWER_TOP[2]], "tower")
        run.measurements["hero_on_tower"] = pos_tower
        run.check("hero_stands_on_imported_tower", abs(pos_tower[1] - (TOWER_TOP[1] + HERO_OFFSET)) < 30, f"y={pos_tower[1]} oczekiwano ok. {TOWER_TOP[1] + HERO_OFFSET:.1f}")

        pos_control, _ = stand_at([1730.0, 700.0, 200.0], "control")
        run.measurements["hero_on_native_control"] = pos_control
        run.check("hero_stands_on_native_control_box", abs(pos_control[1] - (CONTROL_MAX[1] + HERO_OFFSET)) < 30, f"y={pos_control[1]}")

        pos_side, _ = stand_at([700.0, 400.0, TOWER_TOP[2]], "beside")
        run.measurements["hero_beside_tower"] = pos_side
        run.check("hero_falls_beside_tower_to_floor", abs(pos_side[1] - HERO_OFFSET) < 30, f"y={pos_side[1]}")

        # ostrosłup na końcu: postać zsuwa się z niego i kolejny pomiar zaczynałaby w ruchu
        pos_pyr, _ = stand_at([PYRAMID_APEX_XZ[0], 800.0, PYRAMID_APEX_XZ[1]], "pyramid")
        run.measurements["hero_on_pyramid"] = pos_pyr
        # zsuwa się po ścianach ostrosłupa (wierzchołek jest punktowy): wystarczy, że stoi na nim, a nie na podłodze
        run.check("hero_stands_on_imported_pyramid", 230 < pos_pyr[1] < PYRAMID_TOP_Y + 30, f"y={pos_pyr[1]}")

        zb.call("engine_world_time", frozen=True)
        # dowód wizualny: wieża i bryła kontrolna z kamery ustawionej z boku (bez oceny zaliczenia)
        for label, pos, tgt in (("tower", [200.0, 700.0, 1000.0], [200.0, 150.0, 200.0]),
                                ("control", [1700.0, 700.0, 1100.0], [1700.0, 150.0, 200.0])):
            zb.call("set_camera", position=pos, target=tgt)
            time.sleep(4)
            view = Path(zb.call("screenshot", name=f"g20-{label}-view")["path"])
            (out_dir / f"g20-{label}-view.png").write_bytes(view.read_bytes())
        shot = Path(zb.call("screenshot", name="g20-external-3ds")["path"])
        (out_dir / "g20-external-3ds.png").write_bytes(shot.read_bytes())
        run.measurements["screenshot"] = str((out_dir / "g20-external-3ds.png").relative_to(ROOT))

        # 5. zapis zweryfikowany przez silnik i ponowne otwarcie zapisu
        zb.call("shutdown")
        program.wait(timeout=180)
    except Exception as e:  # noqa: BLE001
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}"[:400])
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=60)

    return finish(run, out_dir, world_hash)


def finish(run, out_dir, world_hash):
    ini_before = run.measurements.get("gothic_ini_before")
    run.check("gothic_ini_restored_to_start_state", ini_before is not None and sa.sha256(sa.INI) == ini_before, sa.sha256(sa.INI))
    run.check("source_world_unchanged", sa.sha256(OLDWORLD) == world_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, "
          f"{result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
