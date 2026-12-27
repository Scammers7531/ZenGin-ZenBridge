#!/usr/bin/env python3
"""Pomiar jednostek deszczu w prawdziwym Gothic II (kopia testowa): tempo masterTime względem czasu rzeczywistego
oraz rzeczywisty czas zaniku deszczu dla różnych wartości smooth. Dane potrzebne do przeliczenia smooth_seconds
na jednostki silnika.

  python scripts/app/scenario_rain_units.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402
from scenario_agent import ROOT  # noqa: E402

GAME_DLL = ROOT / "sandbox/native-regression/game/System/Autorun/ZenBridgeNative.dll"
NEW_DLL = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"


def raw_rain_state():
    sys.path.insert(0, str(ROOT / "src" / "app"))  # -I ignoruje PYTHONPATH
    from zenbridge.offline_backend import zenbridge_client
    with zenbridge_client.connect("native:" + str(GAME_DLL.parent.parent), timeout=20) as conn:
        return conn.call("rain_state")


def wait_for(predicate, limit_s):
    t0 = time.time()
    while time.time() - t0 < limit_s:
        st = raw_rain_state()
        if predicate(st):
            return True, round(time.time() - t0, 2), st
        time.sleep(0.25)
    return False, round(time.time() - t0, 2), raw_rain_state()


def fade_measure(zb, smooth_seconds):
    """Wyłączenie deszczu, pełny deszcz (jak w scenario_time_rain), potem zanik z podanym smooth_seconds.
    Mierzy rzeczywisty czas, w którym waga spada poniżej 0,01."""
    # Włączenie przy zatrzymanym zegarze (okno smooth 0 jest zerowe; przy biegnącym zegarze deszcz gaśnie od razu).
    zb.call("engine_world_time", frozen=True)
    time.sleep(1)
    zb.call("engine_set_rain", weight=0.0, smooth_seconds=0)
    time.sleep(2)
    zb.call("engine_set_rain", weight=1.0, smooth_seconds=0)
    time.sleep(3)
    on_state = raw_rain_state()
    on_ok = on_state.get("raining") == 1 and on_state.get("weight_now", 0.0) > 0.9
    # Zanik: zegar rusza, okno zaniku ma długość smooth_seconds rzeczywistych sekund.
    zb.call("engine_world_time", frozen=False)
    time.sleep(0.5)
    zb.call("engine_set_rain", weight=0.0, smooth_seconds=smooth_seconds)
    t0 = time.time()
    samples = []
    while time.time() - t0 < smooth_seconds * 3 + 30:
        st = raw_rain_state()
        samples.append((round(time.time() - t0, 2), st["weight_now"], st["master_time"]))
        if st["weight_now"] < 0.01:
            break
        time.sleep(0.2)
    end_real = samples[-1][0] if samples else None
    return {"smooth_seconds": smooth_seconds, "rain_on_ok": on_ok, "rain_on_state": on_state,
            "end_real_s": end_real, "samples_count": len(samples), "curve": samples}


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-rain-units-scenario" / time.strftime("%Y%m%d-%H%M%S")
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
        zb.call("open_world", path=str(sa.WORLD))
        zb.call("refresh_preview")
        zb.call("engine_world_time", frozen=False)  # zegar działa: tempo masterTime mierzymy w czasie rzeczywistym
        zb.call("engine_set_time", hour=12, minute=0)
        time.sleep(2)
        a = raw_rain_state()
        t_a = time.time()
        time.sleep(10)
        b = raw_rain_state()
        dt = time.time() - t_a
        rate = (b["master_time"] - a["master_time"]) / dt
        run.measurements["master_time_rate"] = {"start": a["master_time"], "end": b["master_time"], "real_s": round(dt, 3),
                                                "units_per_real_second": rate}
        for smooth_seconds in (5.0, 20.0):
            m = fade_measure(zb, smooth_seconds)
            run.measurements[f"fade_{smooth_seconds:g}_s"] = m
            run.check(f"fade_{smooth_seconds:g}s_takes_{smooth_seconds:g}_real_seconds",
                      m["rain_on_ok"] and m["end_real_s"] is not None and abs(m["end_real_s"] - smooth_seconds) <= 1.5,
                      json.dumps({k: m[k] for k in ("rain_on_ok", "end_real_s")}))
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
