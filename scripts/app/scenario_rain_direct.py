#!/usr/bin/env python3
"""G-14 (deszcz pośredni): czy silnik zachowuje wagę deszczu między 0 a 1, i jak wygląda klatka dla kolejnych wag.

Silnik przy `SetRainFXWeight(0,7; 0)` zgłasza `weight_now` 1,0. Ten scenariusz sprawdza, czy to ograniczenie samej
funkcji, czy pola `rainFX.outdoorRainFXWeight`, które da się ustawić bezpośrednio (polecenie `set_rain_direct`
w wtyczce, bez przejścia silnika). Wtyczka jest podmieniana w kopii testowej na czas przebiegu.

Pomiary:
  - waga po zapisie bezpośrednim (0; 0,3; 0,7; 1) odczytana w 0, 1, 3 i 6 s: czy silnik ją utrzymuje;
  - zrzut klatki dla każdej wagi i różnica pikseli względem wagi 0 (czy deszcz się zmienia, a nie tylko flaga).

  python scripts/app/scenario_rain_direct.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "app"))
import scenario_agent as sa  # noqa: E402
from scenario_geometry import changed_fraction, mean_rgb  # noqa: E402

ROOT = sa.ROOT
OLDWORLD = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN"
GAME_SYSTEM = ROOT / "sandbox/native-regression/game/System"
GAME_DLL = GAME_SYSTEM / "Autorun/ZenBridgeNative.dll"
NEW_DLL = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"
WEIGHTS = (0.0, 0.3, 0.7, 1.0)
SAMPLE_TIMES = (0, 1, 3, 6)


def raw(command):
    """Polecenie surowe do wtyczki (ten sam kanał plików co w EngineBackend.start)."""
    from zenbridge.offline_backend import zenbridge_client
    with zenbridge_client.connect("native:" + str(GAME_SYSTEM), timeout=20) as conn:
        return conn.call(command)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-rain-direct-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(GAME_DLL, backup)
    shutil.copy2(NEW_DLL, GAME_DLL)
    run.check("dll_swapped_in_test_copy", sa.sha256(GAME_DLL) == sa.sha256(NEW_DLL))
    ini_hash = sa.ini_baseline()

    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        zb.call("open_world", path=str(OLDWORLD), discard=True)
        zb.call("refresh_preview")
        time.sleep(3)

        baseline = raw("rain_state")
        run.measurements["baseline"] = baseline
        run.check("rain_state_readable", "weight_now" in baseline, json.dumps(baseline)[:200])

        series, shots = {}, {}
        for weight in WEIGHTS:
            written = raw(f"set_rain_direct {weight}")
            samples = []
            started = time.time()
            for t in SAMPLE_TIMES:
                delay = t - (time.time() - started)
                if delay > 0:
                    time.sleep(delay)
                state = raw("rain_state")
                samples.append({"t": t, "weight_now": state.get("weight_now"), "raining": state.get("raining")})
            series[str(weight)] = {"written": written, "samples": samples}
            time.sleep(1)
            shot = zb.call("screenshot", name=f"rain-{str(weight).replace('.', '_')}")["path"]
            shots[weight] = shot
            run.keep(shot, f"rain_{str(weight).replace('.', '_')}")
            held = all(abs((s["weight_now"] or -1) - weight) < 0.01 for s in samples)
            run.check(f"weight_{str(weight).replace('.', '_')}_held_by_engine", held,
                      json.dumps(samples))
        run.measurements["series"] = series

        dry = shots[0.0]
        for weight in WEIGHTS[1:]:
            fraction = changed_fraction(dry, shots[weight], threshold=15)
            brightness = mean_rgb(shots[weight])
            run.measurements[f"changed_vs_dry_{str(weight).replace('.', '_')}"] = {
                "changed_fraction": fraction, "mean_rgb": brightness}
        run.measurements["mean_rgb_dry"] = mean_rgb(dry)

        zb.call("shutdown")
        program.wait(timeout=180)
    except Exception as e:
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}"[:300])
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=60)
        shutil.copy2(backup, GAME_DLL)
        run.check("previous_dll_restored", sa.sha256(GAME_DLL) == old_hash)
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)

    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, "
          f"{result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
