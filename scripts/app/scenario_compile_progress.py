#!/usr/bin/env python3
"""N24: postęp i anulowanie kompilacji oświetlenia na NEWWORLD w prawdziwym Gothic II (kopia testowa, sandbox/native-regression).

Część 1 (postęp i anulowanie): compile_lighting na NEWWORLD działa w tle; drugie połączenie HTTP odczytuje compile_progress
  (etap, czas, ogon dziennika silnika), po przynajmniej --min-run sekundach wysyła compile_cancel. Sprawdzamy: kompilacja
  kończy się błędem compile_cancelled, rewizja i geometria sesji są bez zmian, proces gry się zamyka, Gothic.ini wraca.
Część 2 (ponowna kompilacja): po anulowaniu ta sama sesja kompiluje ponownie (quality vertex), co potwierdza odzyskanie.
Część 3 (--complete): pełna kompilacja oświetlenia do końca (quality low), z odpytywaniem postępu co minutę, zapis
  z weryfikacją i ponowne otwarcie zapisanego pliku. Długie (dziesiątki minut); bez tej flagi część 3 jest pomijana.

  python scripts/app/scenario_compile_progress.py                 -> części 1 i 2
  python scripts/app/scenario_compile_progress.py --complete      -> części 1, 2 i 3
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402

ROOT = sa.ROOT
WORLD = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/NEWWORLD/NEWWORLD.ZEN"
GAME_DLL = ROOT / "sandbox/native-regression/game/System/Autorun/ZenBridgeNative.dll"
NEW_DLL = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"


def restore_dll(backup, timeout=60.0):
    deadline = time.time() + timeout
    while True:
        try:
            shutil.copy2(backup, GAME_DLL)
            return
        except PermissionError:
            if time.time() > deadline:
                raise
            time.sleep(0.5)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--min-run", type=float, default=120.0, help="ile sekund kompilacji ma trwać przed anulowaniem")
    parser.add_argument("--quality", default="hi", help="jakość oświetlenia części 1 (długa kompilacja, aby anulowanie trafiło w trakcie)")
    parser.add_argument("--complete", action="store_true", help="dodaj część 3: pełna kompilacja do końca")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    out_dir = ROOT / "build" / "app-compile-progress-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    world_hash, ini_hash = sa.sha256(WORLD), sa.ini_baseline()
    backup = out_dir / "ZenBridgeNative.dll.previous"
    old_hash = sa.sha256(GAME_DLL)
    sa.keep_original(GAME_DLL, backup)
    shutil.copy2(NEW_DLL, GAME_DLL)
    run.check("dll_swapped_in_test_copy", sa.sha256(GAME_DLL) == sa.sha256(NEW_DLL))

    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        watcher = sa.Client(hello["url"], hello["token"])  # drugie połączenie: postęp i anulowanie
        run.step("NEWWORLD: otwarcie kopii")
        opened = zb.call("open_world", path=str(WORLD), discard=True)
        run.measurements["opened"] = {"objects": opened.get("objects")}
        revision = zb.call("status")["world"]["revision"]
        geometry_before = zb.call("geometry_summary")
        objects_before = zb.call("status")["world"].get("objects")
        run.measurements["geometry_before"] = geometry_before
        zb.call("refresh_preview")
        run.step("część 1: kompilacja oświetlenia w tle, postęp, anulowanie")
        failure, result = {}, {}

        def compile_in_background():
            try:
                result["report"] = zb.call("compile_lighting", quality=args.quality, timeout=21600)
            except sa.ApiError as e:
                failure["code"] = e.code
                failure["message"] = str(e)

        worker = threading.Thread(target=compile_in_background)
        started = time.time()
        worker.start()
        progress_samples = []
        deadline = time.time() + 600
        while time.time() < deadline:
            time.sleep(10)
            call_started = time.time()
            prog = watcher.call("compile_progress")
            latency = round(time.time() - call_started, 2)
            progress_samples.append({"latency_s": latency})
            progress_samples[-1] = {"latency_s": latency}
            progress_samples.append({"t": round(time.time() - started), **{k: prog.get(k) for k in ("running", "stage", "elapsed_seconds")}})
            if prog.get("running") and prog.get("elapsed_seconds", 0) >= args.min_run:
                break
            if not worker.is_alive():
                break
        run.measurements["progress_samples"] = progress_samples
        run.check("progress_reports_running_lighting", any(p.get("running") and p.get("stage") == "lighting" for p in progress_samples),
                  json.dumps(progress_samples[-1:])[:300])
        last = progress_samples[-1] if progress_samples else {}
        run.check("progress_before_cancel_is_long_enough", last.get("elapsed_seconds", 0) >= args.min_run, json.dumps(last))
        latencies = [p["latency_s"] for p in progress_samples if "latency_s" in p]
        run.check("progress_answers_during_compile", bool(latencies) and max(latencies) < 5.0, f"czasy odpowiedzi s: {latencies}")
        run.measurements["progress_detail"] = watcher.call("compile_progress")
        run.check("progress_has_engine_log", "engine_log" in run.measurements["progress_detail"], "")
        cancel = watcher.call("compile_cancel")
        run.measurements["cancel"] = cancel
        run.check("cancel_accepted", cancel.get("cancelled") is True, json.dumps(cancel))
        worker.join(timeout=600)
        run.check("compile_call_returns_after_cancel", not worker.is_alive())
        run.check("cancelled_compile_reports_compile_cancelled", failure.get("code") == "compile_cancelled", json.dumps(failure)[:300])
        run.check("cancel_keeps_revision", zb.call("status")["world"]["revision"] == revision)
        run.check("cancel_keeps_geometry", zb.call("geometry_summary") == geometry_before)
        run.check("cancel_clears_progress", watcher.call("compile_progress").get("running") is False)
        run.check("engine_process_stopped_after_cancel", zb.call("status")["backends"].get("engine") == "stopped")
        run.check("gothic_ini_restored_after_cancel", sa.sha256(sa.INI) == ini_hash)

        run.step("część 2: ponowna kompilacja w tej samej sesji (quality vertex)")
        report = zb.call("compile_lighting", quality="vertex", timeout=7200)
        run.measurements["recompile_after_cancel"] = report
        run.check("recompile_after_cancel_ok", report.get("revision", 0) > revision, json.dumps(report)[:300])
        run.check("recompile_keeps_source_world", sa.sha256(WORLD) == world_hash)

        if args.complete:
            run.step("część 3: pełna kompilacja geometrii (siatka, BSP, portale, światło low) do końca, jak w zgłoszeniu N24")
            full_started = time.time()
            full_result, full_failure = {}, {}
            run.measurements["geometry_open"] = zb.call("geometry_open")

            # Osobny klient z limitem 6 h: domyślne 600 s zrywa odbiór odpowiedzi w połowie kompilacji geometrii.
            long_client = sa.Client(hello["url"], hello["token"])
            long_client.timeout = 6 * 3600

            def full_compile():
                try:
                    full_result["report"] = long_client.call("compile_geometry", lighting="low", timeout=21600)
                except sa.ApiError as e:
                    full_failure["code"] = e.code
                    full_failure["message"] = str(e)
                except Exception as e:  # np. zerwane połączenie: zapisz, zamiast gubić w śladzie wątku
                    full_failure["code"] = type(e).__name__
                    full_failure["message"] = str(e)

            worker2 = threading.Thread(target=full_compile)
            worker2.start()
            samples = []
            while worker2.is_alive():
                worker2.join(timeout=60)
                prog = watcher.call("compile_progress")
                samples.append({"t": round(time.time() - full_started), "running": prog.get("running"), "stage": prog.get("stage")})
                run.measurements["full_progress_samples"] = samples[-120:]
                if time.time() - full_started > 6 * 3600:
                    break
            run.check("full_compile_completed", "report" in full_result, json.dumps(full_failure)[:300])
            run.measurements["full_compile_seconds"] = round(time.time() - full_started)
            if "report" in full_result:
                saved = zb.call("save_world", name=f"n24-newworld-{os.getpid()}")
                run.check("full_compile_saved_verified", saved.get("verified") is True, json.dumps(saved.get("verification"))[:300])
                run.measurements["saved_path"] = saved.get("path")
                reopened = zb.call("open_world", path=saved["path"], discard=True)
                run.check("full_compile_reopens", reopened.get("objects") == opened.get("objects"), json.dumps(reopened)[:200])
        zb.call("shutdown")
        program.wait(timeout=120)
    except Exception as e:
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=30)
        restore_dll(backup)
        run.check("previous_dll_restored", sa.sha256(GAME_DLL) == old_hash)
    run.check("source_world_unchanged", sa.sha256(WORLD) == world_hash)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
