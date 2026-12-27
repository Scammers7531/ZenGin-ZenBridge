#!/usr/bin/env python3
"""Pliki tworzone przez ZenBridge dla gry wczytane w Gothic II: generate_model (MSH), import_obj_model (MSH), asset_create_archive (VDF).

Do czego silnik używa .MSH: zCMesh::Load (0x567600) wywołują tylko emiter cząsteczek (shpMesh_S), kopuła nieba, bariera i cień postaci.
Zwykły obiekt z wizualem NAZWA.3DS czyta wyłącznie NAZWA.MRM; oryginalny SKULL.MSH skopiowany pod nową nazwą też daje pusty obiekt
(sprawdzone 2026-12-24). Dlatego właściwą próbą jest efekt PFX, którego cząsteczki powstają na siatce modelu.

Dwa pudełka o różnych wymiarach: jedno leży luzem w _work/Data/Meshes/_compiled kopii testowej, drugie tylko w archiwum VDF w Data.
script_patch_dat wpisuje ich nazwy w shpMesh_S efektów MAGICGLOW i TREASURE_GLOW w NOWYM PARTICLEFX.DAT (oryginał kopii testowej jest
przywracany z kontrolą SHA-256). Podgląd efektu w grze: każda zmierzona cząsteczka ma pochodzić z trójkąta właściwego pudełka (reguła
losowania silnika: emitted_from), z większości jego trójkątów i nie pasować do drugiego pudełka. Kontrole: te same efekty z oryginalnymi siatkami gry nie pasują do pudełek; obiekt z samym .MSH jest pusty.

  python scripts/app/scenario_generated_assets.py
Wynik: build/app-generated-assets/<znacznik>/result.json
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diag_light_sectors as dl  # noqa: E402  (raw_call: polecenie wprost do wtyczki)
import scenario_agent as sa  # noqa: E402
from scenario_mesh_edits import SOLID_RAY  # noqa: E402

ROOT = sa.ROOT
GAME = ROOT / "sandbox/native-regression/game"
LOOSE = GAME / "_work/Data/Meshes/_compiled/ZBGA_LOOSE.MSH"
VDF = GAME / "Data/ZBGA_TEST.VDF"
DAT_DIR = GAME / "_work/Data/Scripts/_compiled"
GAME_DAT = DAT_DIR / "PARTICLEFX.DAT"
EFFECTS = {"MAGICGLOW": "ZBGA_LOOSE", "TREASURE_GLOW": "ZBGA_VDF"}
SAMPLES = 60


def triangles_of(obj):
    points, out = [], []
    for line in obj.read_text(encoding="utf-8").splitlines():
        if line.startswith("v "):
            points.append([float(v) for v in line.split()[1:4]])
        elif line.startswith("f "):
            ids = [int(v.split("/")[0]) - 1 for v in line.split()[1:]]
            out += [(points[ids[0]], points[a], points[b]) for a, b in zip(ids[1:], ids[2:])]
    return out


def particles(zb, effect, origin):
    """Położenia kolejnych cząsteczek względem punktu efektu (podgląd zwraca pierwszą żywą cząsteczkę)."""
    zb.call("engine_pfx_preview", name=effect, position=origin, overrides={"velAvg": 0.0, "velVar": 0.0, "flyGravity": [0, 0, 0], "ppsIsLooping": 1})
    seen, deadline = {}, time.time() + 90
    while len(seen) < SAMPLES and time.time() < deadline:
        sample = zb.call("engine_pfx_preview_state").get("sample")
        if sample:
            seen[tuple(sample["position"])] = [a - b for a, b in zip(sample["position"], origin)]
        time.sleep(0.05)
    zb.call("engine_pfx_preview_stop")
    return list(seen.values())


def emitted_from(p, triangle, tolerance=0.1):
    """Czy silnik mógł wylosować punkt z tego trójkąta: róg + a*bok + b*drugi bok, a i b od 0 do 1 (Gothic2.exe 0x5B4AF3).

    To równoległobok, więc część cząsteczek leży w płaszczyźnie ściany, ale poza trójkątem; tak samo jest z siatkami gry."""
    for k in range(3):
        o, u, v = triangle[k], [a - b for a, b in zip(triangle[k - 1], triangle[k])], [a - b for a, b in zip(triangle[(k + 1) % 3], triangle[k])]
        w = [a - b for a, b in zip(p, o)]
        uu, uv, vv, wu, wv = (sum(a * b for a, b in zip(x, y)) for x, y in ((u, u), (u, v), (v, v), (w, u), (w, v)))
        area = uu * vv - uv * uv
        if area < 1e-6:
            continue
        a, b = (wu * vv - wv * uv) / area, (wv * uu - wu * uv) / area
        off = sum((w[i] - a * u[i] - b * v[i]) ** 2 for i in range(3)) ** 0.5
        if off < tolerance and -1e-3 <= a <= 1.001 and -1e-3 <= b <= 1.001:
            return True
    return False


def fit(points, triangles):
    """(liczba cząsteczek zgodnych z siatką, liczba trójkątów, z których pochodzi co najmniej jedna)."""
    used = [[emitted_from(p, tri) for tri in triangles] for p in points]
    return sum(any(row) for row in used), sum(any(column) for column in zip(*used))


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-generated-assets" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    ini_hash, world_hash, dat_hash = sa.ini_baseline(), sa.sha256(sa.WORLD), sa.sha256(GAME_DAT)
    if LOOSE.exists() or VDF.exists():
        sys.exit("w kopii testowej są pliki ZBGA_* z przerwanego przebiegu; sprawdź je i usuń")
    dat_backup = out_dir / "PARTICLEFX.DAT.original"
    sa.keep_original(GAME_DAT, dat_backup)
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    prefix, exported = f"zbga-{os.getpid()}", []
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        run.step("modele i archiwum tworzone przez program")
        zb.call("open_world", path=str(sa.WORLD), discard=True)
        texture = "NW_CITY_WOOD_PLANKS_01.TGA"
        made = zb.call("generate_model", spec={"shape": "box", "size": [160, 220, 160], "texture": texture}, output=f"{prefix}-a.obj", enabled=True, msh_output=f"{prefix}-a.msh")
        run.measurements["generate_model"] = made
        folder = ROOT / "sandbox" / "zenbridge" / "exports"
        exported = [folder / f"{prefix}-{n}" for n in ("a.obj", "a.mtl", "a.msh", "b.obj", "b.mtl", "b.msh", "c.vdf")]
        zb.call("generate_model", spec={"shape": "box", "size": [120, 140, 120], "texture": texture}, output=f"{prefix}-b.obj", enabled=True)
        run.measurements["import_obj_model"] = zb.call("import_obj_model", path=str(exported[3]), output=f"{prefix}-b.msh", enabled=True)
        models = {"MAGICGLOW": triangles_of(exported[0]), "TREASURE_GLOW": triangles_of(exported[3])}
        run.measurements["triangles"] = models
        shutil.copyfile(exported[2], LOOSE)
        tree = out_dir / "vdf" / "_WORK" / "DATA" / "MESHES" / "_COMPILED"
        tree.mkdir(parents=True)
        shutil.copyfile(exported[5], tree / "ZBGA_VDF.MSH")
        run.measurements["asset_create_archive"] = zb.call("asset_create_archive", source_dir=str(out_dir / "vdf"), output=f"{prefix}-c.vdf")
        shutil.copyfile(exported[6], VDF)

        site = sa.Site(zb)
        origin = [site.x, site.ground + 300.0, site.z]

        def look():
            zb.call("refresh_preview")
            zb.call("set_camera", position=[site.x - 330.0, site.ground + 500.0, site.z - 330.0], target=origin)

        run.step("kontrola: efekty z oryginalnymi siatkami gry")
        look()
        for effect in EFFECTS:
            points = particles(zb, effect, origin)
            good, _ = fit(points, models[effect])
            run.measurements[f"{effect}_original"] = {"count": len(points), "fit": good, "points": points}
            run.check(f"control_{effect.lower()}_with_game_mesh_does_not_fit_our_model", len(points) == SAMPLES and good < SAMPLES // 4, f"zgodnych {good} z {len(points)}")

        run.step("te same efekty z siatkami programu")
        zb.call("set_resolution", width=1280, height=720)  # zatrzymuje grę: skrypty i siatki są czytane przy starcie
        zb.call("script_load_dir", dir=str(DAT_DIR))
        source = GAME_DAT
        for k, (effect, mesh) in enumerate(EFFECTS.items()):
            patched = zb.call("script_patch_dat", instance=effect, overrides={"shpMesh_S": f"{mesh}.3DS"}, dat=source.name, output=f"{prefix}-{k}.DAT")
            source = Path(patched["output"])
            exported.append(source)
            zb.call("script_load", path=str(source))
        shutil.copyfile(source, GAME_DAT)
        zb.call("add_object", type="zCVob", name="ZBGA_VOB", visual="ZBGA_LOOSE.3DS", position=[site.x + 260.0, site.ground, site.z], properties={"cd_static": True, "cd_dynamic": True, "show_visual": True})
        look()
        for effect in EFFECTS:
            points = particles(zb, effect, origin)
            good, faces = fit(points, models[effect])
            wrong, _ = fit(points, next(m for e, m in models.items() if e != effect))
            run.measurements[effect] = {"count": len(points), "fit": good, "faces": faces, "fit_other_model": wrong, "points": points}
            name = f"{effect.lower()}_particles_come_from_{EFFECTS[effect].lower()}"
            run.check(name, len(points) == SAMPLES and good == SAMPLES, f"zgodnych {good} z {len(points)}")
            run.check(f"{name}_whole_mesh_and_not_the_other_model", faces >= len(models[effect]) * 3 // 4 and wrong < SAMPLES // 2, f"trójkąty {faces}/{len(models[effect])}, z drugim modelem zgodnych {wrong}")
        hit = dl.raw_call(f"raycast {site.x + 260.0} {site.ground + 600.0} {site.z} 0 -1200 0 {SOLID_RAY}")
        run.measurements["vob_with_msh_only"] = {"engine": zb.call("engine_find", name="ZBGA_VOB")["objects"], "ray": hit}
        run.check("known_engine_limit_object_with_msh_only_is_empty", hit.get("vob") != "ZBGA_VOB", str(hit.get("vob")))
    except Exception as e:  # noqa: BLE001  (wynik zapisujemy także przy błędzie)
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        try:  # zwykłe zamknięcie, żeby program sam przywrócił Gothic.ini
            zb.call("shutdown")
            program.wait(timeout=60)
        except Exception:  # noqa: BLE001
            program.kill()
            program.wait(timeout=15)
        deadline = time.time() + 30
        while True:
            try:
                shutil.copy2(dat_backup, GAME_DAT)
                break
            except PermissionError:  # gra jeszcze się zamyka
                if time.time() > deadline:
                    raise
                time.sleep(0.5)
        for path in [LOOSE, VDF, *exported, *LOOSE.parent.glob("ZBGA_*")]:  # silnik mógł dopisać skompilowany ZBGA_*.MRM
            path.unlink(missing_ok=True)
        shutil.rmtree(out_dir / "vdf", ignore_errors=True)
    run.check("program_exited", program.returncode == 0, f"exit={program.returncode}")
    run.check("game_dat_restored", sa.sha256(GAME_DAT) == dat_hash)
    run.check("source_world_unchanged", sa.sha256(sa.WORLD) == world_hash)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {(out_dir / 'result.json').relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
