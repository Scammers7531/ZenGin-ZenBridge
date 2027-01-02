#!/usr/bin/env python3
"""Stabilność silnika w prawdziwym Gothic II (kopia testowa, sandbox/native-regression): N cykli start/odświeżenie/zamknięcie.

Każdy cykl uruchamia nowy proces `python -m zenbridge serve` (restart), otwiera OLDWORLD (kopia z sandboksa),
wczytuje podgląd (naprzemiennie zwykły i pełny), a potem kończy go jednym z trybów awaryjnych:
  0 - zwykłe `shutdown`
  1 - zabicie procesu serwera w trakcie pracy (gra ma zginąć razem z nim; następny cykl ma się odzyskać)
  2 - zabicie procesu gry poza ZenBridge, a potem `refresh_preview` (ma się odzyskać albo zwrócić czytelny błąd) i `shutdown`
  3 - `refresh_preview full` i od razu `shutdown`
  4 - zabicie gry i od razu `shutdown` (bez odświeżania)

Po każdym zatrzymaniu mierzymy skrót Gothic.ini w 0, 2, 5, 10 i 20 s (ma być jak przed przebiegiem), a także liczbę
procesów Gothic2.exe i zenbridge-offline.exe, które zostały po zamknięciu.

  python scripts/app/scenario_stability.py               -> 20 cykli
  python scripts/app/scenario_stability.py --cycles 5    -> krótszy przebieg
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402

ROOT = sa.ROOT
OLDWORLD = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN"
PROBE_TIMES = (0, 2, 5, 10, 20)


def count_processes(image):
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {image}", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True).stdout
    return sum(1 for line in out.splitlines() if line.lower().startswith(f'"{image.lower()}"'))


def kill_pid(pid):
    """Zabija grę. W regresji zapisuje, które to uruchomienie (numer wiersza audytu), bo zabita gra nie może już potwierdzić dziennika."""
    audit = Path(os.environ["ZENBRIDGE_ENGINE_LOG"]) if os.environ.get("ZENBRIDGE_ENGINE_LOG") else None
    run = len(audit.read_text(encoding="utf-8").splitlines()) if audit and audit.is_file() else 0
    killed = subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, text=True).returncode == 0
    if audit and killed:
        with open(audit.with_suffix(".killed"), "a", encoding="utf-8") as f:
            f.write(f"{run}\n")


def start_server():
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        return program, sa.Client(hello["url"], hello["token"])
    except BaseException:  # nieudany start nie może zostawić procesu, który trzyma wtyczkę
        program.kill()
        program.wait(timeout=60)
        raise


def probe_ini(expected):
    """Skrót Gothic.ini w kilku momentach po zatrzymaniu; zwraca listę (czas, zgodny)."""
    result, started = [], time.time()
    for t in PROBE_TIMES:
        delay = t - (time.time() - started)
        if delay > 0:
            time.sleep(delay)
        result.append({"t": t, "same": sa.sha256(sa.INI) == expected})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cycles", type=int, default=20)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    out_dir = ROOT / "build" / "app-stability-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    ini_before = sa.ini_baseline()
    run.measurements["gothic_ini_before"] = ini_before
    run.measurements["cycles"] = []
    run.check("preconditions_no_game_running", count_processes("Gothic2.exe") == 0)

    for cycle in range(1, args.cycles + 1):
        mode = (cycle - 1) % 5
        record = {"cycle": cycle, "mode": mode}
        program, zb = start_server()
        # Backend przywraca zostawiony Gothic.ini już przy tworzeniu (start serwera), więc sprawdzamy to tutaj.
        record["ini_at_server_start_pristine"] = sa.sha256(sa.INI) == ini_before
        run.check(f"cycle{cycle}_ini_pristine_at_server_start", record["ini_at_server_start_pristine"],
                  "poprzedni cykl zabity w trakcie pracy: plik powinien wrócić przy starcie serwera")
        try:
            opened = zb.call("open_world", path=str(OLDWORLD), discard=True)
            record["objects"] = opened.get("objects")
            preview = zb.call("refresh_preview", full=(cycle % 3 == 0))
            record["preview_state"] = preview.get("preview", {}).get("state")
            status = zb.call("status")
            engine_pid = status["backends"].get("engine_pid")
            record["engine_running_after_refresh"] = status["backends"].get("engine") == "running"
            run.check(f"cycle{cycle}_engine_runs_after_refresh", record["engine_running_after_refresh"] and bool(engine_pid),
                      json.dumps(status["backends"])[:200])

            if mode == 1:
                program.kill()
                program.wait(timeout=60)
                record["stop"] = "server_killed"
            elif mode == 2:
                kill_pid(engine_pid)
                time.sleep(2)
                try:
                    again = zb.call("refresh_preview")
                    record["after_engine_kill_refresh"] = "ok:" + str(again.get("preview", {}).get("state"))
                except sa.ApiError as e:
                    record["after_engine_kill_refresh"] = "error:" + e.code
                zb.call("shutdown")
                program.wait(timeout=180)
                record["stop"] = "engine_killed_then_refresh_then_shutdown"
            elif mode == 3:
                zb.call("refresh_preview", full=True)
                zb.call("shutdown")
                program.wait(timeout=180)
                record["stop"] = "full_refresh_then_shutdown"
            elif mode == 4:
                kill_pid(engine_pid)
                time.sleep(1)
                zb.call("shutdown")
                program.wait(timeout=180)
                record["stop"] = "engine_killed_then_shutdown"
            else:
                zb.call("shutdown")
                program.wait(timeout=180)
                record["stop"] = "shutdown"
        except Exception as e:
            record["error"] = f"{type(e).__name__}: {e}"[:300]
            run.check(f"cycle{cycle}_no_exception", False, record["error"])
        finally:
            if program.poll() is None:
                program.kill()
                program.wait(timeout=60)

        if mode == 1:
            record["ini_probe"] = "odroczony: sprawdzany przy starcie następnego serwera"
        else:
            record["ini_probe"] = probe_ini(ini_before)
            run.check(f"cycle{cycle}_gothic_ini_restored", all(p["same"] for p in record["ini_probe"]),
                      json.dumps(record["ini_probe"]))
        # Procesy po zabiciu znikają asynchronicznie (job object): czekamy do 20 s i zapisujemy czas zniknięcia.
        started = time.time()
        while time.time() - started < 20 and (count_processes("Gothic2.exe") or count_processes("zenbridge-offline.exe")):
            time.sleep(0.5)
        record["processes_gone_after_s"] = round(time.time() - started, 1)
        record["gothic2_left"] = count_processes("Gothic2.exe")
        record["offline_left"] = count_processes("zenbridge-offline.exe")
        run.check(f"cycle{cycle}_no_game_left", record["gothic2_left"] == 0, f"Gothic2.exe: {record['gothic2_left']}")
        run.check(f"cycle{cycle}_no_offline_left", record["offline_left"] == 0, f"zenbridge-offline.exe: {record['offline_left']}")
        run.measurements["cycles"].append(record)
        print(json.dumps(record, ensure_ascii=False), flush=True)

    # Po ostatnim cyklu może zostać plik po zabiciu serwera: jeden start i zamknięcie serwera go przywraca.
    program, zb = start_server()
    zb.call("shutdown")
    program.wait(timeout=120)
    run.check("gothic_ini_unchanged_at_end", sa.sha256(sa.INI) == ini_before)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, "
          f"{result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
