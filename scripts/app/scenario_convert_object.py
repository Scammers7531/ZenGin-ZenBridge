#!/usr/bin/env python3
"""Weryfikacja konwersji klasy (convert_object) w prawdziwym Gothic II na kopii testowej (sandbox/native-regression).

Scena: na płaskim terenie stawiamy zCVobLight z dzieckiem zCVob (przez API programu), konwertujemy światło na zCVob
i sprawdzamy w silniku (engine_find), że:
- bez zgody konwersja jest odrzucona (pola światła by przepadły),
- z zgodą obiekt ma klasę zCVob, zachował nazwę i pozycję, a dziecko zostało w silniku na swoim miejscu,
- cofnięcie (undo) przywraca klasę zCVobLight w silniku, a dziecko nadal jest przypięte.
Oryginalnej instalacji Gothica ani świata źródłowego nie dotyka; podmienia wtyczkę w kopii testowej i ją przywraca.

  python scripts/app/scenario_convert_object.py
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

ROOT = sa.ROOT
GAME_DLL = ROOT / "sandbox/native-regression/game/System/Autorun/ZenBridgeNative.dll"
NEW_DLL = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"
LIGHT = "G17_CONVERT_LIGHT"
CHILD = "G17_CONVERT_CHILD"


def refused(zb, command, **params):
    """Tekst błędu, gdy polecenie odrzucone; pusty tekst, gdy przeszło."""
    try:
        zb.call(command, **params)
    except sa.ApiError as e:
        return str(e)
    return ""


def engine_objects(zb, name):
    """Obiekty o nazwie widziane przez silnik po odświeżeniu podglądu."""
    return zb.call("engine_find", name=name)["objects"]


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-convert-object-scenario" / time.strftime("%Y%m%d-%H%M%S")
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
        pos = [site.x, site.ground + 150.0, site.z]
        child_pos = [site.x + 60.0, site.ground + 150.0, site.z + 40.0]

        run.step("obiekty: światło z dzieckiem postawione przez API")
        light = zb.call("add_object", type="zCVobLight", name=LIGHT, position=pos)
        child = zb.call("add_object", type="zCVob", name=CHILD, position=child_pos, parent_id=light["id"])
        zb.call("refresh_preview")
        before = engine_objects(zb, LIGHT)
        run.check("engine_sees_light_before", len(before) == 1 and before[0]["class"] == "zCVobLight", json.dumps(before)[:200])
        before_child = engine_objects(zb, CHILD)
        run.check("engine_sees_child_before", len(before_child) == 1, json.dumps(before_child)[:200])
        if before_child:
            run.measurements["child_before"] = before_child[0]["position"]

        run.step("konwersja: bez zgody odrzucona, z zgodą przechodzi")
        err = refused(zb, "convert_object", id=light["id"], type="zCVob")
        run.check("convert_without_consent_refused", "conversion_would_lose_fields" in err, err[:200])
        done = zb.call("convert_object", id=light["id"], type="zCVob", allow_loss=True)
        run.check("convert_with_consent_ok", done.get("from") == "zCVobLight" and done.get("to") == "zCVob", json.dumps(done)[:200])
        run.check("convert_reports_lost_fields", len(done.get("lost_fields", [])) >= 1, json.dumps(done.get("lost_fields"))[:200])
        zb.call("refresh_preview")
        after = engine_objects(zb, LIGHT)
        run.check("engine_light_is_now_zCVob", len(after) == 1 and after[0]["class"] == "zCVob", json.dumps(after)[:200])
        if after:
            moved = sum((a - b) ** 2 for a, b in zip(after[0]["position"], pos)) ** 0.5
            run.measurements["converted_position_error"] = round(moved, 3)
            run.check("converted_keeps_position", moved < 1.0, f"{moved:.3f}")
        after_child = engine_objects(zb, CHILD)
        run.check("engine_child_still_present_after_convert", len(after_child) == 1, json.dumps(after_child)[:200])
        if after_child and before_child:
            drift = sum((a - b) ** 2 for a, b in zip(after_child[0]["position"], before_child[0]["position"])) ** 0.5
            run.measurements["child_drift_after_convert"] = round(drift, 3)
            run.check("child_keeps_position_after_convert", drift < 1.0, f"{drift:.3f}")

        run.step("cofnięcie: silnik znowu widzi światło")
        zb.call("undo")
        zb.call("refresh_preview")
        undone = engine_objects(zb, LIGHT)
        run.check("engine_light_is_zCVobLight_after_undo", len(undone) == 1 and undone[0]["class"] == "zCVobLight", json.dumps(undone)[:200])
        still_child = engine_objects(zb, CHILD)
        run.check("engine_child_present_after_undo", len(still_child) == 1, json.dumps(still_child)[:200])
    except Exception as e:  # noqa: BLE001  (wynik zapisujemy nawet przy błędzie)
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        try:
            zb.call("shutdown")
        except Exception:  # noqa: BLE001
            pass
        try:
            program.wait(timeout=60)
        except subprocess.TimeoutExpired:
            program.kill()
        shutil.copy2(backup, GAME_DLL)
        run.check("previous_dll_restored", sa.sha256(GAME_DLL) == old_hash)
    run.check("source_world_unchanged", sa.sha256(sa.WORLD) == world_hash)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)

    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, "
          f"{result['seconds']} s -> {out_dir}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
