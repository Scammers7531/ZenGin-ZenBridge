#!/usr/bin/env python3
"""Weryfikacja podglądu efektów PFX (G-18) w prawdziwym Gothic II na kopii testowej (sandbox/native-regression).

Podmienia wtyczkę natywną w kopii testowej na aktualną z build/integration-native-x86, otwiera świat zewnętrzny
(NEWWORLD), stawia efekt SNOW w pobliżu punktu z WayNetu i sprawdza:
- nadpisanie ppsValue=0 daje zero żywych cząsteczek, a ppsValue=120 je wytwarza (emisja zależy od nadpisania);
- odczyt presetu w silniku zwraca nadpisane wartości (nadpisanie trafia do emitera, nie tylko do odpowiedzi);
- błędne nadpisania (zła nazwa pola, wartość poza zakresem, nieznany efekt) są odrzucane bez zmiany podglądu;
- pfx_preview_stop usuwa obiekt i przywraca wszystkie pola presetu do wartości z pliku gry;
- zrzut ekranu podglądu z nadpisaniami zapisany w build/app-pfx-preview-scenario/...; sam zrzut NIE potwierdza
  wizualnie cząsteczek (kamera trafia w korony drzew), więc wizualne potwierdzenie pozostaje otwarte.
Na końcu przywraca poprzednią wtyczkę w kopii testowej. Oryginalnej instalacji Gothica ani źródłowego świata nie dotyka.

  python scripts/app/scenario_pfx_preview.py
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
import png_stats  # noqa: E402  (liczenie pikseli w zrzutach)

ROOT = sa.ROOT
GAME_DLL = ROOT / "sandbox/native-regression/game/System/Autorun/ZenBridgeNative.dll"
NEW_DLL = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"
EFFECT = "SNOW"


def refused(zb, command, **params):
    """Zwraca tekst błędu, gdy polecenie zostało odrzucone; pusty tekst, gdy przeszło."""
    try:
        zb.call(command, **params)
    except sa.ApiError as e:
        return str(e)
    return ""


def close(a, b, tol=1e-3):
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    return abs(float(a) - float(b)) <= tol


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-pfx-preview-scenario" / time.strftime("%Y%m%d-%H%M%S")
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
        # Stan nieba z poprzednich scenariuszy (noc, deszcz) zmienia kadr: pora dnia i brak deszczu ustawiane na starcie.
        # Wyłączenie deszczu z wygaszaniem 5 s (natychmiastowe wyłączenie nie zeruje wagi, zob. docs/SPACER_PARITY_MATRIX.md).
        day = zb.call("engine_set_time", hour=12, minute=0)
        zb.call("engine_set_rain", weight=0.0, smooth_seconds=5)
        time.sleep(7.0)
        run.measurements["time_at_start"] = day

        # Płaski, otwarty teren wybrany przez raycast (ta sama procedura co scenariusz agenta), a nie las przy waypoincie.
        site = sa.Site(zb)
        run.measurements["site"] = {"x": site.x, "ground": site.ground, "z": site.z}
        effect_pos = [site.x, site.ground + 250.0, site.z]
        eye = [site.x - 110.0, site.ground + 250.0, site.z - 110.0]
        zb.call("set_camera", position=eye, target=effect_pos)
        time.sleep(2.0)
        base_shot = zb.call("screenshot", name="pfx-baseline")  # kadr bez efektu: punkt odniesienia dla czerwieni
        run.keep(base_shot["path"], "pfx_baseline")
        red_baseline = png_stats.count_red(base_shot["path"])
        run.measurements["red_pixels_baseline"] = red_baseline

        before = zb.call("engine_pfx_emitter", name=EFFECT)
        original = before["fields"]
        run.measurements["preset_before"] = original
        run.check("preset_fields_readable", "ppsValue" in original and "visSizeStart" in original and len(original) == 23,
                  f"pól: {len(original)}")

        # 1. Nadpisanie ppsValue=0 wyłącza emisję.
        p0 = zb.call("engine_pfx_preview", name=EFFECT, position=effect_pos, overrides={"ppsValue": 0, "ppsIsLooping": 1})
        run.measurements["preview_zero"] = p0
        run.check("preview_zero_accepted", p0.get("visual_set") is True and p0.get("overrides") == 2, json.dumps(p0)[:200])
        time.sleep(3)
        s0 = zb.call("engine_pfx_preview_state")
        run.measurements["state_zero"] = s0
        run.check("zero_rate_emits_no_particles", s0.get("active") is True and s0.get("particles") == 0, json.dumps(s0))
        readback0 = zb.call("engine_pfx_emitter", name=EFFECT)["fields"]
        run.check("override_written_to_preset_ppsValue_0", close(readback0["ppsValue"], 0.0), str(readback0["ppsValue"]))

        # 2. Nadpisanie ppsValue=120 z dużymi, czerwonymi cząsteczkami: emisja i odczyt wartości.
        over = {"ppsValue": 400, "ppsIsLooping": 1, "lspPartAvg": 15, "visSizeStart": [150, 150],
                "visTexColorRGBAStart": [255, 0, 0], "shpLineBoxDim": [60, 20, 60], "shpOffsetVec": [0, 0, 0], "flyGravity": [0, 0, 0], "velAvg": 0, "velVar": 0}
        p1 = zb.call("engine_pfx_preview", name=EFFECT, position=effect_pos, overrides=over)
        run.measurements["preview_rate"] = p1
        run.check("preview_rate_accepted", p1.get("visual_set") is True and p1.get("overrides") == len(over), json.dumps(p1)[:200])
        zb.call("set_camera", position=eye, target=effect_pos)
        time.sleep(2.0)
        time.sleep(3)
        s1a = zb.call("engine_pfx_preview_state")
        time.sleep(4)
        s1 = zb.call("engine_pfx_preview_state")
        run.measurements["state_rate"] = {"after_3s": s1a, "after_7s": s1}
        run.check("rate_emits_particles", s1.get("particles", 0) > 0, json.dumps(s1))
        run.check("rate_particles_steady", s1a.get("particles", 0) > 0 and s1.get("particles", 0) > 0,
                  f"{s1a.get('particles')} -> {s1.get('particles')}")
        readback1 = zb.call("engine_pfx_emitter", name=EFFECT)["fields"]
        run.check("override_written_to_preset_size_and_color",
                  close(readback1["ppsValue"], 400.0) and close(readback1["visSizeStart"], [float(v) for v in over["visSizeStart"]])
                  and close(readback1["visTexColorRGBAStart"], [255.0, 0.0, 0.0]), json.dumps(readback1)[:200])
        zb.call("screenshot", name="pfx-preview-warmup")  # rozgrzewka kadru przed właściwym zrzutem
        shot = zb.call("screenshot", name="pfx-preview-override")
        run.keep(shot["path"], "pfx_preview_override")
        red_effect = png_stats.count_red(shot["path"])
        run.measurements["red_pixels_with_effect"] = red_effect
        # SNOW jest biały/szary, więc miarą widoczności jest liczba pikseli zmienionych względem kadru bazowego
        # (ta sama kamera). Czerwień zostaje jako informacja: dla SNOW nie jest miarą.
        changed = png_stats.count_different_pixels(base_shot["path"], shot["path"], threshold=24)
        run.measurements["changed_pixels_vs_baseline"] = changed
        run.check("effect_visible_in_screenshot", changed >= 200,
                  f"zmienione piksele względem kadru bazowego: {changed} (czerwone: bez efektu {red_baseline}, z efektem {red_effect})")
        run.measurements["screenshot"] = shot.get("path")

        # Przegląd ppsValue przy pozostałych nadpisaniach: czy liczba żywych cząsteczek rośnie z ppsValue.
        sweep = {}
        for value in (40, 500):
            zb.call("engine_pfx_preview", name=EFFECT, position=effect_pos, overrides={**over, "ppsValue": value})
            time.sleep(12)
            sweep[str(value)] = zb.call("engine_pfx_preview_state")["particles"]
        run.measurements["rate_sweep_particles"] = sweep
        run.check("ppsValue_500_emits_more_than_40", sweep["500"] > sweep["40"], json.dumps(sweep))

        # 3. Błędne nadpisania są odrzucane, a podgląd zostaje (aktywny, te same 5 nadpisań).
        err_field = refused(zb, "engine_pfx_preview", name=EFFECT, position=effect_pos, overrides={"fooBar": 1})
        run.measurements["refuse_unknown_field"] = err_field
        run.check("refuses_unknown_field", "invalid_params" in err_field and "fooBar" in err_field, err_field[:200])
        err_range = refused(zb, "engine_pfx_preview", name=EFFECT, position=effect_pos, overrides={"ppsValue": 900})
        run.measurements["refuse_out_of_range"] = err_range
        run.check("refuses_value_out_of_range", "invalid_params" in err_range, err_range[:200])
        err_shape = refused(zb, "engine_pfx_preview", name=EFFECT, position=effect_pos, overrides={"visSizeStart": 3})
        run.measurements["refuse_wrong_shape"] = err_shape
        run.check("refuses_wrong_vector_size", "invalid_params" in err_shape, err_shape[:200])
        err_name = refused(zb, "engine_pfx_preview", name="NO_SUCH_PFX_EFFECT", position=effect_pos, overrides={})
        run.measurements["refuse_unknown_effect"] = err_name
        run.check("refuses_unknown_effect", "pfx_not_found" in err_name, err_name[:200])
        still = zb.call("engine_pfx_preview_state")
        run.check("refusals_keep_preview_active", still.get("active") is True and still.get("overrides") == len(over), json.dumps(still))

        # 4. Zatrzymanie przywraca cały preset do wartości z pliku gry.
        stopped = zb.call("engine_pfx_preview_stop")
        run.measurements["stop"] = stopped
        run.check("stop_reports_stopped", stopped.get("stopped") is True, json.dumps(stopped))
        after = zb.call("engine_pfx_emitter", name=EFFECT)["fields"]
        mismatched = [k for k in original if not close(original[k], after[k], 1e-3)]
        run.measurements["restored_mismatch"] = mismatched
        run.check("stop_restores_every_preset_field", not mismatched, ", ".join(mismatched)[:200])
        run.check("preview_inactive_after_stop", zb.call("engine_pfx_preview_state").get("active") is False)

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
