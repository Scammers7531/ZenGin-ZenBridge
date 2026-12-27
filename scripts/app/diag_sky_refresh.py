#!/usr/bin/env python3
"""Diagnostyka G-18 (ciemna scena po ustawieniu pory dnia) na kopii testowej Gothic II (sandbox/native-regression).

Porównuje jasność kadru podglądu: po samym engine_set_time 12:00 oraz po wywołaniu sky_refresh
(UpdateWorldDependencies na kontrolerze nieba). Jeśli drugi kadr jest wyraźnie jaśniejszy, przeliczenie zależności
nieba (CLUT kolorów wielokątów) jest brakującym krokiem po zmianie pory dnia.

Wynik to dane diagnostyczne; nie jest sprawdzianem zaliczenia. Oryginału ani źródłowego świata nie dotyka.

  python scripts/app/diag_sky_refresh.py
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
import png_stats  # noqa: E402
from scenario_agent import ROOT  # noqa: E402

GAME_DLL = ROOT / "sandbox/native-regression/game/System/Autorun/ZenBridgeNative.dll"
NEW_DLL = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"


def raw_call(command):
    sys.path.insert(0, str(ROOT / "src" / "app"))  # -I ignoruje PYTHONPATH
    from zenbridge.offline_backend import zenbridge_client
    with zenbridge_client.connect("native:" + str(GAME_DLL.parent.parent), timeout=20) as conn:
        return conn.call(command)


def mean_rgb(path):
    width, height, bpp, buf = png_stats.read_png(path)
    total = [0, 0, 0]
    count = 0
    for i in range(0, len(buf), bpp):
        total[0] += buf[i]
        total[1] += buf[i + 1]
        total[2] += buf[i + 2]
        count += 1
    return [round(t / count, 2) for t in total]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-diag-sky-refresh" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    result = {}
    old_hash = sa.sha256(GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(GAME_DLL, backup)
    shutil.copy2(NEW_DLL, GAME_DLL)
    ini_hash = sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        zb.call("open_world", path=str(sa.WORLD))
        zb.call("refresh_preview")
        zb.call("engine_set_time", hour=12, minute=0)
        zb.call("engine_set_rain", weight=0.0, smooth_seconds=5)
        time.sleep(7.0)
        # Plenerowy kadr jak w scenariuszu PFX: płaski teren z raycastu, kamera na zewnątrz.
        site = sa.Site(zb)
        result["site"] = {"x": site.x, "ground": site.ground, "z": site.z}
        eye = [site.x - 110.0, site.ground + 250.0, site.z - 110.0]
        target = [site.x, site.ground + 250.0, site.z]
        zb.call("set_camera", position=eye, target=target)
        time.sleep(3.0)
        result["noon_before_refresh"] = mean_rgb(zb.call("screenshot", name="diag-noon")["path"])
        result["sky_refresh_noon"] = raw_call("sky_refresh")
        time.sleep(3.0)
        result["noon_after_refresh"] = mean_rgb(zb.call("screenshot", name="diag-noon-refresh")["path"])
        zb.call("engine_set_time", hour=0, minute=0)
        time.sleep(3.0)
        result["midnight_before_refresh"] = mean_rgb(zb.call("screenshot", name="diag-midnight")["path"])
        result["sky_refresh_midnight"] = raw_call("sky_refresh")
        time.sleep(3.0)
        result["midnight_after_refresh"] = mean_rgb(zb.call("screenshot", name="diag-midnight-refresh")["path"])
        result["sky_after"] = raw_call("rain_state")
        zb.call("shutdown")
        program.wait(timeout=60)
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=15)
        shutil.copy2(backup, GAME_DLL)
        result["previous_dll_restored"] = sa.sha256(GAME_DLL) == old_hash
        result["gothic_ini_restored"] = sa.sha256(sa.INI) == ini_hash
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("noon_before_refresh", "noon_after_refresh",
                                                 "midnight_before_refresh", "midnight_after_refresh",
                                                 "previous_dll_restored", "gothic_ini_restored")}, ensure_ascii=False))
    print("->", (out_dir / "result.json").relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
