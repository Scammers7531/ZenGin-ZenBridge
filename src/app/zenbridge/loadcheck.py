"""Sprawdzenie zapisanego pliku ZEN w osobnym uruchomieniu gry z włączonym dziennikiem silnika (polecenie engine_load_check).

Wynik "passed" wymaga dowodów, a nie braku objawów:
  - silnik wczytał świat i widzi w nim co najmniej tyle obiektów, ile jest w pliku (pusty plik gra wczytuje bez błędu, jako świat z 3 własnymi obiektami),
  - wczytany plik ma tę samą sumę SHA-256 co sprawdzany, a sprawdzany nie zmienił się w trakcie,
  - kanał dziennika działał przed wczytaniem i po nim: wrócił jednorazowy znacznik Fault wysłany przez sam silnik (LogLines.probe),
  - dziennik nie zawiera innego Fault ani Fatal, a gra nie pokazała okna błędu.
Gdy brakuje dowodu, wynik to "unverified", nigdy ok=true. Gra dostaje kopię, więc oryginał jest tylko czytany.
"""
import shutil
import time

from .errors import BackendLost, EngineLost, ZbError
from .lightnote import digest as sha256


def _engine_log():
    from .enginelog import EngineLog  # tylko Windows
    return EngineLog()


def _candidate(core, path):
    """(plik, oczekiwana suma albo None). Bez path: dokładnie ten plik, który ostatnio zapisano albo otwarto, a nie nowy eksport sesji."""
    if path is not None:
        return core._source_path(path), None
    core._require_world()
    if core.revision != core._saved_revision:
        raise ZbError("unsaved_changes", "świat ma niezapisane zmiany, a sprawdzany jest zapisany plik; wywołaj save_world i powtórz albo podaj path")
    if core._saved_file is None:
        raise ZbError("invalid_params", "nie wiadomo, który plik sprawdzić; podaj path")
    source, expected = core._saved_file
    if not source.is_file():
        raise ZbError("file_not_found", "zapisany plik świata już nie istnieje; podaj path", {"path": str(source)})
    return source, expected


def _count(core, copy):
    """(liczba obiektów w pliku, powód, gdy nie da się jej ustalić) według backendu offline, niezależnie od silnika."""
    session = None
    try:
        core.offline.start()
        opened = core._read_session_free("open_world", path=str(copy))
        session = opened["session"]
        return opened["vob_count"], None
    except (ZbError, BackendLost, KeyError) as e:
        return None, f"ZenBridge nie odczytał pliku: {e}"
    finally:
        if session is not None:
            core.offline.call("close_world", session=session)


def run(core, path=None, make_log=_engine_log):
    started = time.perf_counter()
    source, expected = _candidate(core, path)
    copy = core._session_dir / "load-check.ZEN"
    core._session_dir.mkdir(parents=True, exist_ok=True)
    copy.unlink(missing_ok=True)
    try:
        before = sha256(source)
        size = source.stat().st_size
        shutil.copyfile(source, copy)
        copied = sha256(copy)
    except OSError as e:
        copy.unlink(missing_ok=True)
        raise ZbError("file_unreadable", "nie udało się odczytać pliku świata", {"path": str(source), "reason": str(e)})
    if expected is not None and before != expected:
        copy.unlink(missing_ok=True)
        raise ZbError("file_changed", "plik na dysku jest inny niż po zapisaniu albo otwarciu w tej sesji; podaj path, żeby sprawdzić jego obecną treść",
                      {"path": str(source), "sha256": before, "expected": expected})
    engine = core.engine
    try:
        check = getattr(engine, "_check_installation", None)
        if check:
            check()  # poza Windows i bez kopii gry: czytelna odmowa, zanim cokolwiek się zmieni
        try:
            log = make_log()
        except (RuntimeError, OSError) as e:
            raise ZbError("engine_log_failed", f"nie udało się uruchomić dziennika silnika: {e}")
    except ZbError:
        copy.unlink(missing_ok=True)
        raise
    expected_objects, unreadable = _count(core, copy)
    engine.stop()
    core._binding = core._preview_revision = None
    engine.log, engine.dialogs, engine.dialogs_closed = log, {}, 0
    failure, loaded, objects = None, None, None
    try:
        engine.start()
        log.probe(engine.log_probe)
        engine.open_world(copy, _retry=False)
        time.sleep(1.0)  # ostatnie wpisy dziennika
        slot = engine.loaded_file()
        try:
            loaded = sha256(slot) if slot else None
        except OSError:
            loaded = None  # plik zajęty: brak dowodu, a nie dowód błędu
        objects = len(engine.vob_dump())
        log.probe(engine.log_probe)
    except (EngineLost, ZbError) as e:
        failure = str(e)
    finally:
        engine.stop()
        engine.log = None
        log.close()
        copy.unlink(missing_ok=True)
    problems = [{"message": m, "count": n} for m, n in log.problems()]
    dialogs = [{"message": m, "count": n} for m, n in engine.dialogs.items()]
    engine.dialogs = {}
    if failure is None and not objects:
        failure = "silnik nie widzi w świecie żadnego obiektu"
    try:
        after = sha256(source)
    except OSError:
        after = None

    probes = [ok for _, ok, _ in log.probes]
    channel = {"verified": len(probes) == 2 and all(probes), "before_load": probes[0] if probes else False, "after_load": len(probes) == 2 and probes[1]}
    missing = []  # dowody, których zabrakło
    if not channel["verified"]:
        why = next((reason for _, ok, reason in log.probes if not ok and reason), "gra zakończyła się przed drugą sondą" if probes else "gra nie przyjęła sondy")
        channel["reason"] = why
        missing.append(f"nie potwierdzono, że dziennik silnika działa: {why}")
    if copied != before or after != before:
        missing.append("plik świata zmienił się w trakcie sprawdzania")
    elif loaded != before:
        missing.append("nie potwierdzono, że silnik wczytał dokładnie ten plik")
    if unreadable:
        missing.append(unreadable)
    elif objects is not None and objects < expected_objects:
        missing.append(f"silnik widzi {objects} obiektów, a w pliku jest {expected_objects}")
    status = "failed" if failure or problems or dialogs else "unverified" if missing else "passed"
    return {"ok": status == "passed", "status": status, "loaded": failure is None, **({"reason": failure} if failure else {}), **({"unverified": missing} if missing else {}),
            "file": {"path": str(source), "sha256": before, "size": size, "unchanged": after == before, "loaded_sha256": loaded}, "objects": objects, "objects_in_file": expected_objects,
            "engine_errors": problems, "dialogs": dialogs, "log_channel": channel, "log_lines": len(log.lines),
            "seconds": round(time.perf_counter() - started, 1), "next": "refresh_preview uruchomi podgląd ponownie"}
