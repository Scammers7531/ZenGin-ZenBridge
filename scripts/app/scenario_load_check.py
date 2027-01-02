#!/usr/bin/env python3
"""Czy engine_load_check odróżnia dobry świat od wadliwego i od braku dowodu? Prawdziwy Gothic II, bez atrap (audyt 2027-01-01, P2).

  positive  zapisany świat z nowym obiektem 3DS: status passed, suma SHA-256 wczytanego pliku równa sumie zapisu
  negative  plik zapisany przez 1.0.0-rc.2 (--rc2-world) z modelem 3DS w klasie zCMesh: status failed z błędem klasy; po repair_world i zapisie passed
  silent    dobry świat, ale dziennik nic nie dostaje (gra bez -zlog; drugi program zSpy): status unverified
  broken    plik pusty, losowy, ucięty, zablokowany i nieistniejący: nigdy ok
Po wszystkim: sprawdzane pliki, oryginał, zapisy gry i Gothic.ini bez zmian.

  python scripts/app/scenario_load_check.py [--rc2-world plik.ZEN] [--only positive,negative,silent,broken]
Bez --rc2-world plik powstaje przez zamianę klasy na tę, którą zapisywał rc.2. Wynik: build/app-load-check/<znacznik>/result.json.
"""
import argparse
import ctypes
import json
import os
import random
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "src/app")]
from scenario_agent import Run, sha256  # noqa: E402
from scenario_modder import GAME, INI, WORLD  # noqa: E402
from scenario_visual_class import TABLE, older  # noqa: E402
from zenbridge import config, engine_backend, loadcheck  # noqa: E402
from zenbridge.core import Core  # noqa: E402
from zenbridge.engine_backend import EngineBackend  # noqa: E402
from zenbridge.enginelog import EngineLog  # noqa: E402
from zenbridge.errors import ZbError  # noqa: E402
from zenbridge.offline_backend import OfflineBackend  # noqa: E402

PARTS = ("positive", "negative", "silent", "broken")


def saves():
    """{plik: (rozmiar, czas, suma)} wszystkich zapisów gry."""
    return {str(f.relative_to(GAME)): (f.stat().st_size, f.stat().st_mtime_ns, sha256(f)) for d in GAME.glob("[sS]aves*") for f in sorted(d.rglob("*")) if f.is_file()}


def short(result):
    return json.dumps({k: v for k, v in result.items() if k not in ("next", "file")}, ensure_ascii=False)[:900]


def room(core, name):
    core.new_world(name, discard=True)
    core.add_object("zCVobStartpoint", "START", [300, 120, 300])
    core.add_object("zCVob", "NEW_3DS", [900, 60, 900], visual=TABLE)
    return core.save_world(name)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", default=",".join(PARTS))
    parser.add_argument("--rc2-world", type=Path)
    args = parser.parse_args()
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    os.environ.pop("ZENBRIDGE_ENGINE_LOG", None)  # dziennik czyta tu samo polecenie, a część uruchomień celowo go nie ma
    wanted, stamp = args.only.split(","), time.strftime("%Y%m%d-%H%M%S")
    out = ROOT / "build/app-load-check" / stamp
    out.mkdir(parents=True)
    run = Run(out)
    settings = config.load(ROOT, work_dir=out / "work")
    engine = EngineBackend(settings.game_dir, settings.plugin_dll, settings.original_game_dir)
    core = Core(settings, OfflineBackend(settings.offline_exe), engine)
    watched, ini = {WORLD: sha256(WORLD)}, sha256(INI)
    results = run.measurements
    slot = GAME / "saves/savegame20"  # bez żadnego zapisu w kopii testowej kontrola byłaby pusta
    planted = not slot.exists()
    real = GAME.parent / "_archive_engine-test/Saves/savegame1"
    if planted and real.is_dir():
        shutil.copytree(real, slot)
    elif planted:  # bez prawdziwego zapisu: plik, którego gra nie czyta, bo fałszywy SAVEINFO.SAV silnik zgłasza przy starcie jako błąd
        slot.mkdir(parents=True)
        (slot / "zenbridge-kontrola.bin").write_bytes(b"zapis kontrolny")
    before = saves()
    try:
        saved = room(core, "candidate")
        good = Path(saved["path"])
        watched[good] = sha256(good)
        run.check("save_returns_the_hash_of_the_file", saved["sha256"] == watched[good], saved["sha256"])
        if "positive" in wanted:
            run.step("dobry zapis")
            r = results["positive"] = core.engine_load_check()
            run.check("saved_world_passes", r["ok"] and r["status"] == "passed" and r["log_channel"]["verified"] and r["objects"] >= r["objects_in_file"] == 2, short(r))
            run.check("engine_loaded_exactly_the_saved_file", r["file"]["path"] == str(good) and r["file"]["sha256"] == r["file"]["loaded_sha256"] == saved["sha256"] and r["file"]["unchanged"], json.dumps(r["file"]))
            core.add_object("zCVob", "UNSAVED", [1200, 60, 900])
            try:
                core.engine_load_check()
                run.check("unsaved_changes_are_refused", False)
            except ZbError as e:
                run.check("unsaved_changes_are_refused", e.code == "unsaved_changes", e.code)
            r = results["original"] = core.engine_load_check(str(WORLD))
            run.check("original_world_passes", r["ok"] and r["objects"] > 1000, short(r))
        if "negative" in wanted:
            run.step("świat z 1.0.0-rc.2")
            bad = args.rc2_world
            if bad is None:
                bad = out / "rc2-class.ZEN"
                run.check("old_class_written", older(good, bad) == 1)
            watched[bad] = sha256(bad)
            r = results["negative"] = core.engine_load_check(str(bad))
            run.check("rc2_world_fails_with_the_class_error", not r["ok"] and r["status"] == "failed" and r["log_channel"]["before_load"] and
                      any("zCMesh" in e["message"] and "zCProgMeshProto" in e["message"] for e in r["engine_errors"]), short(r))
            core.open_world(str(bad), discard=True)
            core.backend_command("repair_world", {"codes": ["visual_class_mismatch"]})
            fixed = core.save_world("repaired")
            watched[Path(fixed["path"])] = fixed["sha256"]
            r = results["repaired"] = core.engine_load_check()
            run.check("the_same_world_repaired_and_saved_passes", r["ok"] and r["file"]["loaded_sha256"] == fixed["sha256"], short(r))
        if "silent" in wanted:
            run.step("dziennik, który nic nie dostaje")
            argument, engine_backend.LOG_ARGUMENT = engine_backend.LOG_ARGUMENT, "-zbnolog"
            try:
                r = results["without_zlog"] = core.engine_load_check(str(good))
            finally:
                engine_backend.LOG_ARGUMENT = argument
            run.check("game_without_a_log_is_unverified", r["loaded"] and r["log_lines"] == 0 and not r["ok"] and r["status"] == "unverified", short(r))
            others = []

            def hijacked():
                log = EngineLog()
                others.append(EngineLog())  # okno innego zSpy utworzone później: silnik znajduje je pierwsze
                return log
            r = results["other_zspy"] = loadcheck.run(core, str(good), make_log=hijacked)
            run.measurements["other_zspy_lines"] = len(others[0].lines)
            others[0].close()
            run.check("another_zspy_taking_the_log_is_unverified", len(others[0].lines) > 0 and not r["ok"] and r["status"] == "unverified", short(r))
        if "broken" in wanted:
            run.step("pliki, których nie da się wczytać")
            data = good.read_bytes()
            for name, content in (("empty", b""), ("random", random.Random(1).randbytes(20000)), ("truncated", data[:len(data) * 2 // 3]), ("header_only", data[:data.index(b"END\n") + 4])):
                path = out / f"{name}.ZEN"
                path.write_bytes(content)
                watched[path] = sha256(path)
                r = results[name] = core.engine_load_check(str(path))
                run.check(f"{name}_file_never_passes", not r["ok"] and r["status"] in ("failed", "unverified"), short(r))
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CreateFileW.restype = ctypes.c_void_p
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            locked = out / "locked.ZEN"
            shutil.copyfile(good, locked)
            handle = kernel32.CreateFileW(str(locked), 0x80000000, 0, None, 3, 0, None)  # bez współdzielenia
            starts = engine.starts
            for name, path, code in (("locked", locked, "file_unreadable"), ("missing", out / "nie_ma.ZEN", "file_not_found")):
                try:
                    core.engine_load_check(str(path))
                    run.check(f"{name}_file_is_refused", False)
                except ZbError as e:
                    run.check(f"{name}_file_is_refused", e.code == code and engine.starts == starts, e.code)
            kernel32.CloseHandle(handle)
            r = results["after_failures"] = core.engine_load_check(str(good))
            run.check("good_world_still_passes_after_failures", r["ok"], short(r))
    except Exception as e:  # noqa: BLE001
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}"[:600])
    finally:
        core.close_world(discard=True) if core._session else None
        core.shutdown()
    run.check("checked_files_unchanged", all(sha256(p) == h for p, h in watched.items()), f"{len(watched)} plików")
    run.check("game_saves_unchanged", before and saves() == before, f"{len(before)} plików, prawdziwy zapis: {real.is_dir()}")
    if planted:
        shutil.rmtree(slot)
    run.check("gothic_ini_restored", sha256(INI) == ini)
    failed = [c for c in run.checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"passed": not failed, "measurements": run.measurements, "checks": run.checks}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń -> {out.relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
