#!/usr/bin/env python3
"""Weryfikacja G-14 w prawdziwym Gothic II na kopii testowej (sandbox/native-regression): tryb rysowania i widoczność klas.

Scena: płaski, otwarty teren wybrany przez raycast (scenario_agent.Site), kadr z drzewami na drodze.
Sprawdza, czy zmiany w podglądzie są widoczne w zrzucie i czy przywrócenie odtwarza kadr:
- engine_render_mode(wire) zmienia dużą część pikseli, a material przywraca kadr z pierwszego zrzutu;
- engine_class_visibility(zCVob, false) ukrywa drzewa i obiekty (zmiana zrzutu), true przywraca;
- błędny tryb i błędna lista klas są odrzucane.
Oryginalnej instalacji Gothica ani świata źródłowego nie dotyka; podmienia wtyczkę w kopii testowej i ją przywraca.

  python scripts/app/scenario_render_view.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402  (Client, Run, sha256, WORLD, INI, ApiError, Site)
import png_stats  # noqa: E402  (porównanie zrzutów)

ROOT = sa.ROOT
GAME_DLL = ROOT / "sandbox/native-regression/game/System/Autorun/ZenBridgeNative.dll"
NEW_DLL = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"


def refused(zb, command, **params):
    """Zwraca tekst błędu, gdy polecenie zostało odrzucone; pusty tekst, gdy przeszło."""
    try:
        zb.call(command, **params)
    except sa.ApiError as e:
        return str(e)
    return ""


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-render-view-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(GAME_DLL, backup)
    shutil.copy2(NEW_DLL, GAME_DLL)
    run.check("dll_swapped_in_test_copy", sa.sha256(GAME_DLL) == sa.sha256(NEW_DLL))
    world_hash = sa.sha256(sa.WORLD)
    ini_hash = sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        zb.call("open_world", path=str(sa.WORLD))
        zb.call("refresh_preview")
        site = sa.Site(zb)
        eye = [site.x - 180.0, site.ground + 160.0, site.z - 180.0]
        target = [site.x, site.ground + 60.0, site.z]
        zb.call("set_camera", position=eye, target=target)
        time.sleep(2.0)

        def shot(name):
            time.sleep(1.5)
            return zb.call("screenshot", name=name)["path"]

        baseline = shot("view-baseline")
        run.keep(baseline, "view_baseline")
        # Szum sceny (trawa, liście, światło) między dwoma zrzutami bez żadnej zmiany: próg dla przywracania.
        twin = shot("view-baseline-twin")
        noise = png_stats.count_different_pixels(baseline, twin)
        run.measurements["pixels_noise_between_unchanged_frames"] = noise

        # Tryb rysowania: wire zmienia kadr, material przywraca pierwszy zrzut.
        wire = zb.call("engine_render_mode", mode="wire")
        run.measurements["render_wire"] = wire
        run.check("render_wire_reports_engine_mode_3", wire.get("engine_mode") == 3, json.dumps(wire))
        wire_shot = shot("view-wire")
        run.keep(wire_shot, "view_wire")
        changed_wire = png_stats.count_different_pixels(baseline, wire_shot)
        run.measurements["pixels_changed_wire"] = changed_wire
        run.check("wire_mode_changes_the_frame", changed_wire > 50000, f"zmienione piksele: {changed_wire}")

        material = zb.call("engine_render_mode", mode="material")
        run.check("render_material_reports_engine_mode_0", material.get("engine_mode") == 0, json.dumps(material))
        restored = shot("view-material-again")
        changed_back = png_stats.count_different_pixels(baseline, restored)
        run.measurements["pixels_changed_after_material"] = changed_back
        run.check("material_mode_restores_the_frame", changed_back <= max(5000, 3 * noise), f"po przywróceniu {changed_back}, szum {noise}")

        # Widoczność klasy zCVob: drzewa i obiekty znikają, true przywraca kadr.
        hidden = zb.call("engine_class_visibility", classes="zCVob", visible=False)
        run.measurements["class_hidden"] = hidden
        run.check("class_visibility_matches_objects", hidden.get("matched", 0) > 100, json.dumps(hidden))
        hidden_shot = shot("view-zcvob-hidden")
        run.keep(hidden_shot, "view_zcvob_hidden")
        changed_hidden = png_stats.count_different_pixels(baseline, hidden_shot)
        run.measurements["pixels_changed_hidden"] = changed_hidden
        run.check("hiding_zcvob_changes_the_frame", changed_hidden > 20000, f"zmienione piksele: {changed_hidden}")

        zb.call("engine_class_visibility", classes="zCVob", visible=True)
        shown = shot("view-zcvob-shown")
        changed_shown = png_stats.count_different_pixels(baseline, shown)
        run.measurements["pixels_changed_shown"] = changed_shown
        run.check("showing_zcvob_restores_the_frame", changed_shown <= max(5000, 3 * noise), f"po przywróceniu {changed_shown}, szum {noise}")

        # Odrzucenia: zły tryb i zła lista klas nie zmieniają silnika.
        err_mode = refused(zb, "engine_render_mode", mode="sketch")
        run.measurements["refuse_mode"] = err_mode
        run.check("refuses_unknown_render_mode", "invalid_render_mode" in err_mode, err_mode[:200])
        err_classes = refused(zb, "engine_class_visibility", classes="zCVob;DROP", visible=False)
        run.measurements["refuse_classes"] = err_classes
        run.check("refuses_bad_class_list", "invalid_params" in err_classes, err_classes[:200])

        zb.call("shutdown")
        program.wait(timeout=60)
    except Exception as e:  # zapis wyniku nawet przy błędzie
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=15)
        shutil.copy2(backup, GAME_DLL)
        run.check("previous_dll_restored", sa.sha256(GAME_DLL) == old_hash)
    run.check("source_world_unchanged", sa.sha256(sa.WORLD) == world_hash)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)

    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, "
          f"{result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
