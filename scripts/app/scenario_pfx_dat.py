#!/usr/bin/env python3
"""script_patch_dat potwierdzone w prawdziwym Gothic II: silnik czyta zmienione pola efektu PFX z NOWEGO PARTICLEFX.DAT.

1. Offline: wczytanie skryptów kopii testowej, odczyt instancji FIRE i kilku innych efektów (oryginał), script_patch_dat dla FIRE
   (ppsValue, lspPartAvg, velAvg, visSizeStart_S) do nowego pliku w exports.
2. Kopia testowa: PARTICLEFX.DAT zastąpiony wynikiem (oryginał zachowany z sumą SHA-256 i przywrócony w finally).
3. Gra: start, odczyt presetu `engine_pfx_emitter` dla FIRE: pola zmienione mają nowe wartości, WSZYSTKIE pozostałe pola FIRE
   oraz pola kilku innych efektów równe wartościom oryginalnego skryptu (nic więcej się nie zmieniło). Wartość ppsValue różni się
   od oryginalnej, więc test nie przejdzie na niepodmienionym pliku.
Oryginalnej instalacji Gothica nie dotyka; zmienia tylko kopię testową i przywraca ją (suma SHA-256 sprawdzana na końcu).

  python scripts/app/scenario_pfx_dat.py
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
import scenario_pfx_preview as pp  # noqa: E402

ROOT = sa.ROOT
GAME_DLL, NEW_DLL = pp.GAME_DLL, pp.NEW_DLL
DAT_DIR = ROOT / "sandbox/native-regression/game/_work/Data/Scripts/_compiled"
GAME_DAT = DAT_DIR / "PARTICLEFX.DAT"
OVERRIDES = {"ppsValue": 77.5, "lspPartAvg": 2500.0, "velAvg": 0.5, "visSizeStart_S": "55 66"}
NEW_EFFECT = {"ppsValue": 400.0, "ppsIsLooping": 1, "lspPartAvg": 1500.0, "visSizeStart_S": "150 150", "visTexColorStart_S": "255 0 0", "velAvg": 0.0, "velVar": 0.0, "flyGravity_S": "0 0 0"}
OTHERS = ("SNOW", "FIRE_BIG", "HUMANBURN")  # inne efekty: nic nie może się zmienić (brakujący w grze pomijamy z odnotowaniem)


def numbers(value):
    if isinstance(value, str):
        parts = value.split()
        try:
            nums = [float(p) for p in parts]
        except ValueError:
            return None
        return nums
    if isinstance(value, (int, float)):
        return [float(value)]
    if isinstance(value, list):
        return [float(x) for x in value]
    return None


def compare(engine_fields, script_fields, skip=()):
    """Pola silnika (camelCase) kontra pola skryptu (WIELKIE, ze znacznikiem _S dla tekstów): różnice liczbowe powyżej 1e-3."""
    by_lower = {k.lower(): v for k, v in script_fields.items()}
    diffs, compared = [], 0
    for key, value in engine_fields.items():
        if key in skip:
            continue
        script = by_lower.get(key.lower(), by_lower.get(key.lower() + "_s"))
        a, b = numbers(value), numbers(script)
        if a is None or b is None:
            continue
        compared += 1
        if len(a) != len(b) or any(abs(x - y) > 1e-3 for x, y in zip(a, b)):
            diffs.append({"field": key, "engine": value, "script": script})
    return diffs, compared


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-pfx-dat-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_dll_hash, dat_hash = sa.sha256(GAME_DLL), sa.sha256(GAME_DAT)
    dll_backup, dat_backup = out_dir / "ZenBridgeNative.dll.previous", out_dir / "PARTICLEFX.DAT.original"
    sa.keep_original(GAME_DLL, dll_backup)
    sa.keep_original(GAME_DAT, dat_backup)
    shutil.copy2(NEW_DLL, GAME_DLL)
    ini_hash = sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb = None
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        zb.call("open_world", path=str(sa.WORLD), discard=True)
        zb.call("script_load_dir", dir=str(DAT_DIR))
        original = {}
        for n in ("FIRE",) + OTHERS:
            try:
                original[n] = zb.call("script_instance", name=n, dat="PARTICLEFX.DAT")["fields"]
            except sa.ApiError:
                run.measurements.setdefault("skipped_effects", []).append(n)
        run.check("original_fire_readable", "FIRE" in original and original["FIRE"]["PPSVALUE"] != OVERRIDES["ppsValue"], json.dumps(original.get("FIRE", {}))[:120])
        patched = zb.call("script_patch_dat", instance="FIRE", overrides=OVERRIDES, output=f"fire_ingame_{os.getpid()}.DAT")
        run.check("patch_verified_offline", patched["verified"] is True and len(patched["changes"]) == len(OVERRIDES), json.dumps(patched["changes"])[:300])
        # nowy efekt dopisany do tego samego pliku, wzorowany na SNOW
        zb.call("script_load", path=patched["output"])
        created = zb.call("script_patch_dat", instance="SNOW", new_instance="ZB_NEWFX", overrides=NEW_EFFECT, dat=Path(patched["output"]).name, output=f"fire_new_{os.getpid()}.DAT")
        run.check("new_effect_verified_offline", created["verified"] is True and len(created["changes"]) >= 5, json.dumps(created["changes"])[:300])
        patched = {"output": created["output"]}
        shutil.copy2(patched["output"], GAME_DAT)
        run.check("game_dat_replaced_by_patched_file", sa.sha256(GAME_DAT) == sa.sha256(patched["output"]) and sa.sha256(GAME_DAT) != dat_hash)

        zb.call("refresh_preview")  # start gry: skrypty wczytywane z podmienionego pliku
        fire = zb.call("engine_pfx_emitter", name="FIRE")["fields"]
        run.measurements["engine_fire"] = fire
        run.check("engine_reads_new_ppsValue", abs(float(fire["ppsValue"]) - 77.5) < 1e-3, str(fire.get("ppsValue")))
        run.check("engine_reads_new_lspPartAvg", abs(float(fire["lspPartAvg"]) - 2500.0) < 1e-3, str(fire.get("lspPartAvg")))
        run.check("engine_reads_new_velAvg", abs(float(fire["velAvg"]) - 0.5) < 1e-3, str(fire.get("velAvg")))
        run.check("engine_reads_new_visSizeStart", numbers(fire["visSizeStart"]) == [55.0, 66.0], str(fire.get("visSizeStart")))
        expected = dict(original["FIRE"])
        expected.update({"PPSVALUE": 77.5, "LSPPARTAVG": 2500.0, "VELAVG": 0.5, "VISSIZESTART_S": "55 66"})
        diffs, compared = compare(fire, expected)
        run.measurements["fire_fields_compared"] = compared
        run.check("engine_fire_every_other_field_equals_original_script", not diffs and compared >= 15, f"{compared} pól; różnice: {json.dumps(diffs)[:300]}")
        made = zb.call("engine_pfx_emitter", name="ZB_NEWFX")["fields"]
        diffs, compared = compare(made, created["fields"])
        run.check("engine_knows_the_new_effect_with_all_fields", not diffs and compared >= 15 and numbers(made["visSizeStart"]) == [150.0, 150.0] and abs(float(made["ppsValue"]) - 400.0) < 1e-3, f"{compared} pól; różnice: {json.dumps(diffs)[:300]}")
        place = sa.Site(zb)
        site = [place.x, place.ground + 250.0, place.z]
        zb.call("engine_pfx_preview", name="ZB_NEWFX", position=site)
        zb.call("set_camera", position=[site[0] - 110.0, site[1], site[2] - 110.0], target=site)  # emiter poza kadrem nie działa
        time.sleep(4)
        time.sleep(3)
        alive = zb.call("engine_pfx_preview_state")
        zb.call("engine_pfx_preview_stop")
        run.check("new_effect_emits_particles", any(isinstance(v, (int, float)) and not isinstance(v, bool) and v > 5 for k, v in alive.items() if "particle" in k.lower() or "alive" in k.lower()), json.dumps(alive)[:300])
        try:
            zb.call("engine_pfx_emitter", name="ZB_NO_SUCH_EFFECT")
            known = True
        except sa.ApiError:
            known = False
        run.check("control_unknown_effect_is_not_found", not known)
        for name in OTHERS:
            if name not in original:
                continue
            try:
                other = zb.call("engine_pfx_emitter", name=name)["fields"]
            except sa.ApiError:
                run.measurements.setdefault("not_in_engine", []).append(name)
                continue
            diffs, compared = compare(other, original[name])
            run.check(f"engine_{name}_unchanged_equals_original_script", not diffs and compared >= 15, f"{compared} pól; różnice: {json.dumps(diffs)[:300]}")
        zb.call("shutdown")
    except Exception as e:
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        try:
            program.wait(timeout=120)
        except subprocess.TimeoutExpired:
            program.kill()
        deadline = time.time() + 30
        while True:
            try:
                shutil.copy2(dat_backup, GAME_DAT)
                shutil.copy2(dll_backup, GAME_DLL)
                break
            except PermissionError:
                if time.time() > deadline:
                    raise
                time.sleep(0.5)
        run.check("game_dat_restored", sa.sha256(GAME_DAT) == dat_hash)
        run.check("previous_dll_restored", sa.sha256(GAME_DLL) == old_dll_hash)
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)}  -> {out_dir}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
