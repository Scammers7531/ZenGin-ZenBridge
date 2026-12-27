#!/usr/bin/env python3
"""Współbieżne żądania i awarie w trakcie długich operacji, w prawdziwym Gothic II (kopia testowa).

Każdy klient to osobny wątek z własnymi połączeniami HTTP do jednego programu, tak jak GUI i kilku agentów naraz.
  clients   czterech klientów edytuje i odświeża podgląd, piąty czyta z silnika, szósty rusza kamerą i robi zrzuty
  refresh   trzy pełne wczytania zlecone jednocześnie, w trakcie edycji
  load      gra zabita w połowie wczytywania świata, w trzech różnych chwilach; w tym czasie inny klient edytuje
  compile   dwie kompilacje światła i edycja zlecone jednocześnie; gra zabita w połowie kompilacji; klient, który się rozłącza
  crash     serwer zabity, gdy trzech klientów zapisuje zmiany; nowy proces odzyskuje sesję
Wyrocznią jest pamięć silnika i to, co każdy klient sam zlecił i co mu potwierdzono, a nie wewnętrzny stan programu.

  python scripts/app/scenario_concurrency.py
Wynik: build/app-concurrency-scenario/<znacznik>/result.json
"""
import argparse
import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diag_region_polygons as dp  # noqa: E402
import scenario_agent as sa  # noqa: E402
import scenario_stability as st  # noqa: E402

BASE = (-700.0, 60.0, -700.0)
LONG = {"timeout": 5400}
ENGINE_LOG = dp.GAME_DLL.parents[1] / "zenbridge-native.log"


def close(a, b, tolerance=0.5):
    return len(a) == len(b) and all(abs(x - y) <= tolerance for x, y in zip(a, b))


class Crew:
    """Uruchamia klientów naraz i zbiera ich wyjątki; żaden błąd nie może zginąć w wątku."""

    def __init__(self, zb):
        self.zb, self.threads, self.errors = zb, [], []

    def client(self, timeout=None):
        c = sa.Client(f"http://{self.zb.host}:{self.zb.port}/", self.zb.token)
        c.timeout = timeout or 5400
        return c

    def add(self, work, *args):
        def guarded():
            try:
                work(self.client(), *args)
            except Exception as e:  # noqa: BLE001
                self.errors.append(f"{work.__name__}{args}: {type(e).__name__}: {e}"[:300])
        self.threads.append(threading.Thread(target=guarded))
        return self.threads[-1]

    def run(self):
        for t in self.threads:
            t.start()
        self.join()

    def join(self):
        for t in self.threads:
            t.join(5400)
        if any(t.is_alive() for t in self.threads):
            self.errors.append("wątek nie skończył pracy")


def engine_pid(zb):
    return zb.call("status")["backends"].get("engine_pid")


def in_engine(zb, name):
    return [o["position"] for o in zb.call("engine_find", name=name)["objects"] if o["name"] == name]


def journal(zb, since):
    return zb.call("history_log", since=since, limit=500)["entries"]


def changes(entries):
    return [e for e in entries if e["changed"]]


def part_clients(run, zb):
    seq, start = zb.call("history_log")["last_seq"], zb.call("status")["world"]["revision"]
    pid = engine_pid(zb)
    final, revisions, seen, shots = {}, [], [], []
    writers_done = threading.Event()

    def writer(c, n):
        name = f"ZB_CC_{n}"
        added = c.call("add_object", type="zCVob", name=name, position=[BASE[0] + n * 100, BASE[1], BASE[2]], visual=sa.BARREL)
        revisions.append(added["revision"])
        for i in range(1, 9):
            position = [BASE[0] + n * 100, BASE[1] + 10.0 * i, BASE[2] + 50.0 * i]
            revisions.append(c.call("move_object", id=added["id"], position=position)["revision"])
            if not close(c.call("get_object", id=added["id"])["position"], position):
                raise AssertionError(f"klient {n} nie widzi własnej zmiany {i}")
            if i % 3 == n % 3:
                c.call("refresh_preview")
            final[name] = position

    def reader(c):
        while not writers_done.is_set():
            for n in range(4):
                seen.append((n, in_engine(c, f"ZB_CC_{n}")))

    def photographer(c):
        while not writers_done.is_set():
            c.call("set_camera", position=[BASE[0] - 600, BASE[1] + 400, BASE[2] - 600], target=list(BASE))
            shots.append(Path(c.call("screenshot", name="concurrency")["path"]).stat().st_size)

    crew = Crew(zb)
    writers = [crew.add(writer, n) for n in range(4)]
    crew.add(reader)
    crew.add(photographer)
    for t in crew.threads:
        t.start()
    for t in writers:
        t.join(1800)
    writers_done.set()
    crew.join()
    run.check("clients_no_errors", not crew.errors, json.dumps(crew.errors, ensure_ascii=False)[:600])
    run.check("clients_every_change_has_its_own_revision", len(revisions) == 36 and len(set(revisions)) == 36 and max(revisions) - start == 36, f"{len(set(revisions))} rewizji, od {start} do {max(revisions)}")
    run.check("clients_reads_and_screenshots_ran_meanwhile", len(seen) >= 8 and len(shots) >= 2 and min(shots) > 10000, f"odczyty {len(seen)}, zrzuty {len(shots)}")
    allowed = {n: [[BASE[0] + n * 100, BASE[1] + 10.0 * i, BASE[2] + 50.0 * i] for i in range(9)] for n in range(4)}
    strange = [(n, p) for n, positions in seen for p in positions if not any(close(p, a) for a in allowed[n])] + [(n, p) for n, p in seen if len(p) > 1]
    run.check("clients_engine_never_showed_a_position_nobody_asked_for", not strange, json.dumps(strange[:3]))
    zb.call("refresh_preview")
    engine = {name: in_engine(zb, name) for name in final}
    run.check("clients_engine_equals_the_last_request_of_each_client", len(final) == 4 and all(len(engine[n]) == 1 and close(engine[n][0], p) for n, p in final.items()), json.dumps(engine))
    entries = changes(journal(zb, seq))
    run.check("clients_journal_credits_the_right_commands", sorted(e["revision"] for e in entries) == sorted(revisions) and {e["command"] for e in entries} == {"add_object", "move_object"},
              f"{len(entries)} wpisów, {sorted({e['command'] for e in entries})}")
    run.check("clients_same_game_process", engine_pid(zb) == pid, f"{pid} -> {engine_pid(zb)}")
    for _ in range(36):
        zb.call("undo")
    zb.call("refresh_preview")
    run.check("clients_undo_of_everything_reaches_the_engine", not any(in_engine(zb, n) for n in final) and zb.call("find_objects", name_contains="ZB_CC_")["total_matches"] == 0)


def part_refresh(run, zb):
    modes, added = [], []

    def refresher(c):
        modes.append(c.call("refresh_preview", full=True)["sync"]["mode"])

    def editor(c):
        for i in range(6):
            added.append(c.call("add_object", type="zCVob", name=f"ZB_CR_{i}", position=[BASE[0], BASE[1] + 30 * i, BASE[2]], visual=sa.BARREL)["id"])
    crew = Crew(zb)
    for _ in range(3):
        crew.add(refresher)
    crew.add(editor)
    crew.run()
    run.check("refresh_three_at_once_all_succeed", not crew.errors and modes == ["full"] * 3 and len(added) == 6, json.dumps([crew.errors, modes], ensure_ascii=False)[:500])
    state = zb.call("refresh_preview")["preview"]["state"]
    run.check("refresh_engine_has_every_object_once", state == "current" and all(len(in_engine(zb, f"ZB_CR_{i}")) == 1 for i in range(6)), state)
    run.check("refresh_one_game_process", st.count_processes("Gothic2.exe") == 1, st.count_processes("Gothic2.exe"))


def part_load(run, zb):
    for number, delay in enumerate((0.3, 1.5, 3.5)):
        pid, outcome, edited = engine_pid(zb), {}, []

        def refresher(c):
            try:
                outcome["state"] = c.call("refresh_preview", full=True)["preview"]["state"]
            except sa.ApiError as e:
                outcome["error"] = e.code

        def editor(c):
            time.sleep(delay / 2)
            edited.append(c.call("add_object", type="zCVob", name=f"ZB_CL_{number}", position=[BASE[0], BASE[1], BASE[2] + 60 * number], visual=sa.BARREL)["id"])
        crew = Crew(zb)
        loading = crew.add(refresher)
        crew.add(editor)
        for t in crew.threads:
            t.start()
        time.sleep(delay)
        during = loading.is_alive()
        st.kill_pid(pid)
        crew.join()
        run.check(f"load_{delay}_killed_during_the_load", during and pid, f"pid {pid}")
        run.check(f"load_{delay}_clear_outcome", not crew.errors and (outcome.get("state") in ("current", "stale") or outcome.get("error") == "engine_failed"), json.dumps([outcome, crew.errors], ensure_ascii=False)[:400])
        after = zb.call("refresh_preview")["preview"]["state"]
        run.check(f"load_{delay}_new_game_shows_the_concurrent_edit", after == "current" and engine_pid(zb) != pid and len(edited) == 1 and len(in_engine(zb, f"ZB_CL_{number}")) == 1, f"{after}, pid {engine_pid(zb)}")
        run.check(f"load_{delay}_one_game_process", st.count_processes("Gothic2.exe") == 1, st.count_processes("Gothic2.exe"))


def part_compile(run, zb):
    reports, edits, answers = [], [], []

    def compiler(c):
        reports.append(c.call("compile_lighting", quality="low", **LONG))

    def editor(c):
        time.sleep(3)
        edits.append(c.call("add_object", type="zCVob", name="ZB_CK_EDIT", position=list(BASE), visual=sa.BARREL))
    seq = zb.call("history_log")["last_seq"]
    crew = Crew(zb)
    workers = [crew.add(compiler), crew.add(compiler), crew.add(editor)]
    for t in crew.threads:
        t.start()
    watcher = crew.client(30)
    while any(t.is_alive() for t in workers):
        started = time.time()
        progress = watcher.call("compile_progress")
        answers.append((round(time.time() - started, 2), progress.get("running")))
        time.sleep(2)
    crew.join()
    run.check("compile_two_at_once_and_an_edit_all_succeed", not crew.errors and len(reports) == 2 and len(edits) == 1, json.dumps(crew.errors, ensure_ascii=False)[:500])
    numbers = [r["revision"] for r in reports] + [e["revision"] for e in edits]
    entries = changes(journal(zb, seq))
    run.check("compile_each_result_is_its_own_revision", len(set(numbers)) == 3 and sorted(e["revision"] for e in entries) == sorted(numbers) and sorted(e["command"] for e in entries) == ["add_object", "compile_lighting", "compile_lighting"], json.dumps(numbers))
    run.check("compile_progress_answers_meanwhile", any(r for _, r in answers) and max(t for t, _ in answers) < 5, f"{len(answers)} odpowiedzi, najwolniejsza {max(t for t, _ in answers)} s")
    zb.call("refresh_preview")
    run.check("compile_did_not_lose_the_edit", len(in_engine(zb, "ZB_CK_EDIT")) == 1 and zb.call("find_objects", name_contains="ZB_CK_EDIT")["total_matches"] == 1)

    # gra ginie w połowie liczenia światła: raz (program ma sam dokończyć w nowym procesie) i dwa razy pod rząd (czytelny błąd, świat bez zmian)
    before, geometry = zb.call("status")["world"], zb.call("geometry_summary")
    for kills in (1, 2):
        outcome, killed = {}, []

        def doomed(c):
            try:
                outcome["revision"] = c.call("compile_lighting", quality="low", **LONG)["revision"]
            except sa.ApiError as e:
                outcome["error"] = e.code
        seq = zb.call("history_log")["last_seq"]
        crew = Crew(zb)
        crew.add(doomed).start()
        since = time.time()
        for _ in range(kills):
            deadline = time.time() + 300
            while time.time() < deadline and crew.threads[0].is_alive():
                now = st_pids()
                if now and now[0] not in killed and lighting_since(since):
                    time.sleep(1)
                    killed.append(now[0])
                    st.kill_pid(now[0])
                    since = time.time()
                    break
                time.sleep(0.2)
        crew.join()
        run.measurements[f"compile_killed_{kills}"] = {"pids": killed, "outcome": outcome}
        after, entries = zb.call("status")["world"], changes(journal(zb, seq))
        hit = len(set(killed)) == kills and not crew.errors
        if kills == 1:
            run.check("compile_survives_one_game_crash", hit and [e["revision"] for e in entries] == [outcome.get("revision")] == [after["revision"]] and after["revision"] != before["revision"], json.dumps([killed, outcome, crew.errors], ensure_ascii=False)[:400])
            zb.call("refresh_preview")
            run.check("compile_after_a_crash_opens_with_the_edit", len(in_engine(zb, "ZB_CK_EDIT")) == 1 and zb.call("geometry_summary")["lightmaps"] > 0)
            zb.call("undo")
        else:
            run.check("compile_two_crashes_give_a_clear_error", hit and outcome == {"error": "compile_failed"}, json.dumps([killed, outcome, crew.errors], ensure_ascii=False)[:400])
            run.check("compile_two_crashes_change_nothing", not entries and after["revision"] == before["revision"] and zb.call("geometry_summary") == geometry, f"{before['revision']} -> {after['revision']}")

    # klient z krótkim limitem rozłącza się; praca kończy się raz, bez ponowienia
    seq = zb.call("history_log")["last_seq"]
    hasty = crew.client(4)
    try:
        hasty.call("compile_lighting", quality="vertex", **LONG)
        gave_up = False
    except (TimeoutError, OSError):
        gave_up = True
    status = zb.call("status")["world"]  # czeka na koniec trwającej kompilacji
    deadline = time.time() + 60
    while time.time() < deadline and not changes(journal(zb, seq)):
        time.sleep(0.5)
    entries = changes(journal(zb, seq))
    run.check("compile_of_a_client_that_left_is_done_exactly_once", gave_up and [e["command"] for e in entries] == ["compile_lighting"] and status["revision"] == entries[0]["revision"], json.dumps([gave_up, entries], ensure_ascii=False)[:400])
    zb.call("undo")
    run.check("compile_of_a_client_that_left_can_be_undone", zb.call("geometry_summary") == geometry and zb.call("status")["world"]["revision"] == before["revision"])


def lighting_since(moment):
    """Czy gra właśnie liczy światło: ostatni wpis dziennika wtyczki to wejście do przeliczenia, zapisane po podanej chwili."""
    if not ENGINE_LOG.is_file() or ENGINE_LOG.stat().st_mtime <= moment:
        return False
    with open(ENGINE_LOG, "rb") as f:
        f.seek(max(0, ENGINE_LOG.stat().st_size - 4096))
        lines = [line for line in f.read().decode("latin-1").splitlines() if "zenbridge-native: compile_light" in line]
    return bool(lines) and "before GenerateStaticWorldLighting" in lines[-1]


def st_pids():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Gothic2.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
    return [int(line.split('","')[1]) for line in out.splitlines() if line.startswith('"Gothic2.exe"')]


def part_save(run, zb):
    """Dwa zapisy i edycja masowa naraz: każdy plik jest całym stanem sprzed albo po niej."""
    names = [f"ZB_CS_{i}" for i in range(20)]
    ids = [zb.call("add_object", type="zCVob", name=n, position=[BASE[0] + 20 * i, BASE[1], BASE[2]], visual=sa.BARREL)["id"] for i, n in enumerate(names)]
    saved = []

    def saver(c, label):
        saved.append(c.call("save_world", name=f"CONCURRENT_{label}")["path"])

    def mover(c):
        c.call("bulk_move", targets={"ids": ids}, offset=[0, 500, 0])
    crew = Crew(zb)
    crew.add(saver, "A")
    crew.add(mover)
    crew.add(saver, "B")
    crew.run()
    heights = []
    for path in saved:
        zb.call("open_world", path=path, discard=True)
        heights.append(sorted({round(o["position"][1]) for o in zb.call("find_objects", name_contains="ZB_CS_", limit=100)["objects"]}))
    run.check("save_during_a_bulk_edit_is_whole", not crew.errors and len(saved) == 2 and all(h in ([round(BASE[1])], [round(BASE[1] + 500)]) for h in heights), json.dumps([crew.errors, heights], ensure_ascii=False)[:400])
    zb.call("refresh_preview", full=True)
    run.check("save_opens_in_the_game", all(len(in_engine(zb, n)) == 1 for n in names))
    return saved


def part_crash(run, zb, program):
    """Serwer ginie w trakcie zapisu zmian trzech klientów. Każda POTWIERDZONA zmiana musi wrócić po odzyskaniu."""
    zb.call("open_world", path=str(st.OLDWORLD), discard=True)
    confirmed, asked = [], []

    def writer(c, n):
        for i in range(500):
            name = f"ZB_CX_{n}_{i}"
            asked.append(name)
            c.call("add_object", type="zCVob", name=name, position=[BASE[0] + i, BASE[1], BASE[2] + n])
            confirmed.append(name)
    crew = Crew(zb)
    for n in range(3):
        crew.add(writer, n)
    for t in crew.threads:
        t.start()
    while len(confirmed) < 60 and any(t.is_alive() for t in crew.threads):
        time.sleep(0.02)
    program.kill()
    program.wait(timeout=60)
    crew.join()
    done, sent = set(confirmed), set(asked)
    fresh, zb = st.start_server()
    offer = zb.call("status")["recoverable"]
    result = zb.call("recover_session", discard=True)
    found = {o["name"] for o in zb.call("find_objects", name_contains="ZB_CX_", limit=1000)["objects"]}
    run.check("crash_happened_while_clients_were_writing", len(crew.errors) == 3 and len(done) >= 60, f"potwierdzone {len(done)}, przerwani klienci {len(crew.errors)}")
    run.check("crash_no_confirmed_change_is_lost", done <= found, f"brakuje {sorted(done - found)[:5]}")
    run.check("crash_nothing_nobody_asked_for", found <= sent and len(found - done) <= 3, f"nadmiar {sorted(found - done)}")
    run.check("crash_recovery_reports_the_truth", offer and offer["changes"] == len(found) == result["restored_changes"], json.dumps([offer, result.get("restored_changes"), len(found)])[:300])
    for _ in range(len(found)):
        zb.call("undo")
    run.check("crash_history_survives", zb.call("find_objects", name_contains="ZB_CX_")["total_matches"] == 0 and not zb.call("status")["world"]["can_undo"])
    zb.call("refresh_preview")
    run.check("crash_recovered_world_opens_in_the_game", zb.call("status")["preview"]["state"] == "current")
    return fresh, zb


def main():
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = dp.ROOT / "build" / "app-concurrency-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    dll_hash, world_hash, ini_hash = sa.sha256(dp.GAME_DLL), sa.sha256(st.OLDWORLD), sa.ini_baseline()
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(dp.GAME_DLL, backup)
    shutil.copy2(dp.NEW_DLL, dp.GAME_DLL)
    program = zb = None
    saved = []
    try:
        run.check("preconditions_no_game_running", st.count_processes("Gothic2.exe") == 0)
        program, zb = st.start_server()
        zb.timeout = 5400
        zb.call("open_world", path=str(st.OLDWORLD), discard=True)
        zb.call("refresh_preview")
        for part in (part_clients, part_refresh, part_load, part_compile):
            run.step(part.__name__)
            part(run, zb)
        run.step("part_save")
        saved = part_save(run, zb)
        run.step("part_crash")
        program, zb = part_crash(run, zb, program)
    except Exception as e:  # noqa: BLE001  zapis wyniku nawet przy błędzie
        import traceback
        traceback.print_exc()
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}"[:600])
    finally:
        try:
            zb.call("shutdown")
        except Exception:  # noqa: BLE001
            pass
        if program:
            try:
                program.wait(timeout=180)
            except subprocess.TimeoutExpired:
                program.kill()
        deadline = time.time() + 20
        while time.time() < deadline and (st.count_processes("Gothic2.exe") or st.count_processes("zenbridge-offline.exe")):
            time.sleep(0.5)
        run.check("no_process_left", st.count_processes("Gothic2.exe") == 0 and st.count_processes("zenbridge-offline.exe") == 0)
        shutil.copy2(backup, dp.GAME_DLL)
    for path in saved:
        for extra in ("", ".zbids.json", ".light.json"):
            Path(path + extra).unlink(missing_ok=True)
    run.check("previous_dll_restored", sa.sha256(dp.GAME_DLL) == dll_hash)
    run.check("source_world_unchanged", sa.sha256(st.OLDWORLD) == world_hash)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    (out_dir / "result.json").write_text(json.dumps({"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} -> {out_dir}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
