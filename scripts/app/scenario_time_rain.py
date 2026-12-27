#!/usr/bin/env python3
"""Weryfikacja engine_set_time i engine_set_rain w prawdziwym Gothic II na kopii testowej (sandbox/native-regression).

Podmienia wtyczkę natywną w kopii testowej na aktualną z build/integration-native-x86, otwiera świat zewnętrzny
(NEWWORLD), ustawia godzinę doby i deszcz, sprawdza odczyt zwrotny z silnika i odrzucanie złych wartości.
Na końcu przywraca poprzednią wtyczkę w kopii testowej. Oryginalnej instalacji Gothica ani źródłowego świata nie dotyka.

  python scripts/app/scenario_time_rain.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402  (Client, Run, sha256, WORLD, INI, ApiError)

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


def raw_rain_state():
    """Odczyt pola deszczu wtyczki (rain_state), bez zmiany stanu."""
    sys.path.insert(0, str(ROOT / "src" / "app"))  # -I ignoruje PYTHONPATH
    from zenbridge.offline_backend import zenbridge_client
    with zenbridge_client.connect("native:" + str(GAME_DLL.parent.parent), timeout=20) as conn:
        return conn.call("rain_state")


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-time-rain-scenario" / time.strftime("%Y%m%d-%H%M%S")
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
        zb.call("engine_world_time", frozen=True)  # zegar stoi, żeby odczyt godziny był stabilny
        time.sleep(2)

        # Godzina doby: odczyt zwrotny z oCWorldTimer::GetTime.
        t1 = zb.call("engine_set_time", hour=7, minute=30)
        run.measurements["set_time_7_30"] = t1
        run.check("set_time_reads_back_07_30", t1.get("hour") == 7 and t1.get("minute") == 30, json.dumps(t1))
        t2 = zb.call("engine_set_time", hour=23, minute=5)
        run.measurements["set_time_23_05"] = t2
        run.check("set_time_reads_back_23_05", t2.get("hour") == 23 and t2.get("minute") == 5, json.dumps(t2))
        err = refused(zb, "engine_set_time", hour=25, minute=0)
        run.measurements["set_time_hour_25"] = err
        run.check("set_time_refuses_hour_25", "invalid_time" in err, err[:200])

        # Deszcz na niebie zewnętrznym: waga po dwóch klatkach (drugie wywołanie czyta stan po przetworzeniu).
        r1 = zb.call("engine_set_rain", weight=0.7, smooth_seconds=0)
        time.sleep(2)
        r2 = zb.call("engine_set_rain", weight=0.7, smooth_seconds=0)
        run.measurements["rain_0_7"] = {"first": r1, "second": r2}
        run.check("set_rain_accepted", abs(r1.get("weight", -1) - 0.7) < 0.001, json.dumps(r1))
        # Silnik natywny przełącza deszcz 0/1: żądanie 0,7 daje wagę 1,0 (udokumentowane, G-14).
        run.check("native_rain_is_on_off", abs(r2.get("weight_now", -1) - 1.0) < 0.01, json.dumps(r2))
        # Pośrednia intensywność: engine_rain_hold utrzymuje wagę 0,7 w każdej klatce (scenario_rain_hold.py szczegółowo).
        hold = zb.call("engine_rain_hold", weight=0.7)
        time.sleep(2)
        hold_now = zb.call("engine_rain_hold", weight=0.7)
        run.measurements["rain_hold_0_7"] = {"first": hold, "second": hold_now}
        run.check("rain_hold_reaches_0_7", abs(hold_now.get("effect_weight", -1) - 0.7) < 0.01, json.dumps(hold_now))
        zb.call("engine_rain_hold_off")
        err = refused(zb, "engine_set_rain", weight=1.5, smooth_seconds=0)
        run.measurements["rain_weight_1_5"] = err
        run.check("set_rain_refuses_weight_1_5", "invalid_rain" in err, err[:200])

        zb.call("engine_set_rain", weight=0.0, smooth_seconds=0)
        time.sleep(2)
        r3 = zb.call("engine_set_rain", weight=0.0, smooth_seconds=0)
        run.measurements["rain_cleared"] = r3
        run.check("rain_cleared_reaches_0", abs(r3.get("weight_now", 1) - 0.0) < 0.01, json.dumps(r3))
        # Wygaszanie od deszczu: najpierw deszcz pełny (bez wygaszania), potem zanik w 5 s. Odczyt stanu
        # wyłącznie przez rain_state, bo każde wywołanie engine_set_rain od nowa ustawia okno zaniku.
        zb.call("engine_set_rain", weight=1.0, smooth_seconds=0)
        time.sleep(3)
        on = raw_rain_state()
        run.measurements["rain_on_before_fade"] = on
        run.check("fade_starts_from_full_rain", on.get("raining") == 1 and on.get("weight_now", 0.0) > 0.9, json.dumps(on)[:200])
        zb.call("engine_world_time", frozen=False)  # zanik liczy się w czasie rzeczywistym: zegar musi chodzić
        time.sleep(0.5)
        zb.call("engine_set_rain", weight=0.0, smooth_seconds=5)
        time.sleep(4.0)
        mid = raw_rain_state()
        run.measurements["rain_fade_out_mid"] = mid
        # smooth_seconds to sekundy rzeczywiste (wtyczka przelicza je przez dobę gry, ok. 6000 s). Pomiar 2026-12-20:
        # zanik 5 s kończy się po 5,09 s; po 4 s deszcz jeszcze trwa. Kształt krzywej nie jest liniowy (silnik
        # trzyma wagę 1 do ok. 70 % okna), więc sprawdzamy tylko czas końca, nie wartość w połowie.
        run.check("fade_still_running_at_4_real_seconds", mid.get("weight_now", -1.0) > 0.01, json.dumps(mid)[:200])
        time.sleep(7)
        end = raw_rain_state()
        run.measurements["rain_fade_out_end"] = end
        run.check("rain_fades_out_in_5s", end.get("raining") == 0 and abs(end.get("weight_now", 1.0)) < 0.01, json.dumps(end)[:200])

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
