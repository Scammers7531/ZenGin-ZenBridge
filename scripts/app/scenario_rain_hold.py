#!/usr/bin/env python3
"""G-14 (pośrednia intensywność deszczu): polecenie `rain_hold <waga>` w wtyczce utrzymuje żądaną wagę efektu
deszczu w każdej klatce, mimo że silnik sam przełącza deszcz między 0 a 1.

Pomiary w prawdziwym Gothic II (kopia testowa, wtyczka podmieniana na czas przebiegu):
  - deszcz włączony (engine_set_rain 1), potem dla wag 0; 0,3; 0,7; 1 polecenie rain_hold:
      * effect_weight odczytany z wtyczki po ustawieniu = żądana waga (silnik jej nie nadpisuje po ostatniej klatce),
      * dwie klatki w odstępie 0,5 s: odsetek zmienionych pikseli (ruch cząsteczek deszczu) rośnie z wagą.
  - zrzuty klatek dla wag 0,3 i 1 jako dowód wizualny.

Wtyczka: src/native/plugin/zenbridge_plugin.cc (ApplyRainHold, rain_hold). Podmiana DLL i przywrócenie poprzedniej:
jak w scenario_rain_direct.py.

  python scripts/app/scenario_rain_hold.py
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
from scenario_geometry import changed_fraction, read_png  # noqa: E402

ROOT = sa.ROOT
OLDWORLD = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN"
GAME_SYSTEM = ROOT / "sandbox/native-regression/game/System"
GAME_DLL = GAME_SYSTEM / "Autorun/ZenBridgeNative.dll"
NEW_DLL = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"
WEIGHTS = (0.0, 0.3, 0.7, 1.0)
SKY_ROWS = 150  # pas nieba u góry kadru


def sky_band(path):
    """Jasność średnia i różnica niebieski-czerwony w paśmie nieba (co 4. piksel): deszcz szarzy niebo."""
    width, _, pixels = read_png(path)
    luma, blue_red = [], []
    for y in range(SKY_ROWS):
        for x in range(0, width, 4):
            i = (y * width + x) * 3
            r, g, b = pixels[i], pixels[i + 1], pixels[i + 2]
            luma.append((r + g + b) / 3)
            blue_red.append(b - r)
    return round(sum(luma) / len(luma), 2), round(sum(blue_red) / len(blue_red), 2)


def raw(command):
    """Polecenie surowe do wtyczki (ten sam kanał plików co w EngineBackend.start)."""
    from zenbridge.offline_backend import zenbridge_client
    with zenbridge_client.connect("native:" + str(GAME_SYSTEM), timeout=20) as conn:
        return conn.call(command)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-rain-hold-scenario" / time.strftime("%Y%m%d-%H%M%S")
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
        zb.call("engine_set_rain", weight=1.0, smooth_seconds=0)
        time.sleep(2)

        results = {}
        for weight in WEIGHTS:
            key = str(weight).replace(".", "_")
            state = raw(f"rain_hold {weight}")
            run.check(f"rain_hold_{key}_accepted", "hold" in state and state.get("error") is None, json.dumps(state)[:200])
            time.sleep(1.5)
            samples = []
            for t in (0, 1):
                state = raw(f"rain_hold {weight}")  # ponowne zastosowanie i odczyt wagi efektu
                samples.append({"effect_weight": state.get("effect_weight"), "weight_now": state.get("weight_now"),
                                "raining": state.get("raining")})
                time.sleep(1)
            run.check(f"effect_weight_{key}_held", all(s.get("effect_weight") is not None and abs(s["effect_weight"] - weight) < 0.01
                                                    for s in samples), json.dumps(samples))
            first = Path(zb.call("screenshot", name=f"rain-hold-{key}-a")["path"])
            time.sleep(0.5)
            second = Path(zb.call("screenshot", name=f"rain-hold-{key}-b")["path"])
            dest_a, dest_b = out_dir / f"rain-hold-{key}-a.png", out_dir / f"rain-hold-{key}-b.png"
            dest_a.write_bytes(first.read_bytes())
            dest_b.write_bytes(second.read_bytes())
            motion = changed_fraction(str(dest_a), str(dest_b), threshold=15)
            luma, blue_red = sky_band(str(dest_a))
            results[weight] = {"samples": samples, "motion": motion, "sky_luma": luma, "sky_blue_minus_red": blue_red,
                               "shot": str(dest_a.relative_to(ROOT))}
        run.measurements["rain_hold"] = {str(w): results[w] for w in WEIGHTS}

        # Wyłączenie utrzymywania: silnik wraca do własnej wagi (pełny deszcz = 1), a bez wyłączenia trzyma 0,3 przez ten sam czas.
        zb.call("engine_rain_hold", weight=0.3)
        time.sleep(3)
        held = raw("rain_state")
        zb.call("engine_rain_hold_off")
        time.sleep(3)
        free = raw("rain_state")
        run.check("hold_keeps_the_weight_until_switched_off", abs(held["weight_now"] - 0.3) < 0.01, json.dumps(held))
        run.check("hold_off_returns_the_rain_to_the_engine", free["raining"] == 1 and free["weight_now"] > 0.95, json.dumps(free))

        # Pośrednia waga widoczna w klatce: niebo szarzeje stopniowo (błękit minus czerwień w paśmie nieba maleje z wagą).
        # Odsetek zmienionych pikseli między klatkami (ruch cząsteczek) jest tylko pomiarem: emisja cząsteczek silnika
        # jest nieliniowa (przy 0,3 prawie brak kropli, przy 1,0 pełny deszcz) i nie jest kryterium zaliczenia.
        tint = {w: results[w]["sky_blue_minus_red"] for w in WEIGHTS}
        run.measurements["sky_blue_minus_red"] = {str(w): tint[w] for w in WEIGHTS}
        run.check("sky_greys_0_to_0_3", tint[0.0] - tint[0.3] > 3.0, f"{tint[0.0]} -> {tint[0.3]}")
        run.check("sky_greys_0_3_to_0_7", tint[0.3] - tint[0.7] > 3.0, f"{tint[0.3]} -> {tint[0.7]}")
        run.check("sky_greys_0_7_to_1", tint[0.7] - tint[1.0] > 3.0, f"{tint[0.7]} -> {tint[1.0]}")

        raw("rain_hold off")
        zb.call("shutdown")
        program.wait(timeout=180)
    except Exception as e:  # noqa: BLE001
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
