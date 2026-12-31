"""Sesja ZenBridge: jeden otwarty świat, historia rewizji i podgląd w silniku.

To jedyne miejsce, które wie o dwóch backendach. Świat jest edytowany w zenbridge-offline, a silnik pokazuje wyeksportowaną
kopię bieżącej rewizji. Każda zmiana danych ma numer rewizji; cofnięcie wraca do numeru sprzed zmiany, dzięki czemu
`preview.current` mówi prawdę także po undo.
"""
import json
import math
import os
import re
import shutil
import threading
import time
from pathlib import Path

from . import catalog, datpatch, dialogcams, lightnote, lightpresets, livesync, sessionlog, spatial
from . import defaults as engine_defaults
from .binding import Binding, EngineVob
from .errors import BackendLost, EngineLost, ZbError
from .editing_tools import EditingTools
from .geometry_ops import GeometryCommands
from .perception import Perception
from .worldbuilder import origin as wb_origin
from .worldbuilder.commands import WorldBuilderCommands

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_PAGE = 1000


class Core(GeometryCommands, EditingTools, Perception, WorldBuilderCommands):
    def __init__(self, config, offline, engine):
        self.config = config
        self.offline = offline
        self.engine = engine
        self._lock = threading.RLock()
        self._mine = threading.local()  # rewizja, do której doprowadziło polecenie bieżącego wątku (dziennik zmian)
        self._journal = []            # dziennik poleceń zmieniających świat (współdzielony przez GUI i agentów)
        self._journal_seq = 0
        self._session_dir = Path(config.work_dir) / "session"
        self._previous_dir = Path(config.work_dir) / "session-previous"
        self._saves_dir = Path(config.work_dir) / "saves"
        self._wb_reset()
        self._reset_world()
        self._next_revision = 1
        self.recoveries = 0
        interrupted = sessionlog.read(self._session_dir)
        if interrupted and interrupted[2]:  # poprzedni program zostawił niezapisany świat: nowa sesja nie może nadpisać jego plików
            sessionlog.set_aside(self._session_dir, self._previous_dir)

    def _reset_world(self):
        self._npc_spawns = []   # NPC należą do wczytanego świata gry
        self._session = None          # identyfikator sesji backendu offline
        self._source = None           # plik wskazany przez agenta
        self._base = None             # kopia, z której backend odtwarza sesję
        self._log = sessionlog.SessionLog()  # polecenia od wczytania _base, do odtworzenia po awarii backendu albo programu
        self._revisions = []          # historia numerów rewizji; _revisions[_cursor] jest bieżąca
        self._cursor = 0
        self._saved_revision = None
        self._accepted_losses = None  # straty odczytu, na które agent się zgodził (accept_source_losses)
        self._preview_revision = None
        self._preview_error = None
        self._binding = None
        self._camera = None
        self._npc_spawns = []   # G-11: NPC wstawione w grze (odtwarzane po pełnym wczytaniu podglądu)
        self._npc_last = None
        self._history_tree = livesync.History()
        self._engine_dirty = False    # symulacja w silniku odeszła od wczytanej rewizji
        self._reset_geometry()
        self._wb_applied = {}

    # ------------------------------------------------------- dziennik zmian

    JOURNAL_LIMIT = 500
    JOURNAL_ALWAYS = frozenset({"open_world", "close_world", "save_world", "undo", "redo", "refresh_preview"})

    def begin_command(self):
        """Początek obsługi polecenia w tym wątku. Rewizji sprzed polecenia nie można odczytać tutaj: inny klient zmieniłby ją przed wykonaniem."""
        self._mine.moved = None

    def _moved(self):
        self._mine.moved = (self.revision,)

    def record_journal(self, command, params, client, ok, error=None):
        """Wpis o poleceniu, które zmieniło rewizję (albo jest zdarzeniem sesji). Wspólny dla GUI i agentów."""
        moved = getattr(self._mine, "moved", None)
        with self._lock:
            revision = moved[0] if moved else self.revision
            if ok and not moved and command not in self.JOURNAL_ALWAYS:
                return
            if not ok and command not in self.JOURNAL_ALWAYS and not self._journal_failure_matters(command):
                return
            compact = json.dumps(params, ensure_ascii=False, default=str)
            self._journal_seq += 1
            self._journal.append({"seq": self._journal_seq, "time": time.strftime("%H:%M:%S"), "client": client, "command": command,
                                  "summary": compact if len(compact) <= 140 else compact[:137] + "...", "ok": ok, "revision": revision,
                                  "changed": moved is not None, "error": error})
            del self._journal[:-self.JOURNAL_LIMIT]

    @staticmethod
    def _journal_failure_matters(command):
        # Nieudane polecenia zmieniające stan są ważne dla obserwatora; zapytania i diagnostyka nie.
        reads = ("get_", "list_", "find_", "world_", "waynet_", "nearest_", "observe", "pick", "raycast", "project_", "surroundings", "asset_", "script_",
                 "check_", "validate_", "evaluate_", "preview_", "engine_object", "engine_find", "engine_waypoint", "object_visibility", "frame_view")
        return command not in catalog.READ and not command.startswith(reads)

    def history_log(self, limit=50, since=0):
        """Dziennik poleceń zmieniających świat: kto (gui/stdio/api), co, kiedy i w jakiej rewizji. since: tylko wpisy o większym seq."""
        with self._lock:
            entries = [e for e in self._journal if e["seq"] > since]
            return {"entries": entries[-max(1, min(int(limit), self.JOURNAL_LIMIT)):], "last_seq": self._journal_seq, "revision": self.revision}

    # ------------------------------------------------------------------ stan

    @property
    def revision(self):
        return self._revisions[self._cursor] if self._revisions else None

    def _require_world(self):
        if self._session is None:
            raise ZbError("no_world", "żaden świat nie jest otwarty; wywołaj open_world")

    def _preview_state(self):
        if self._session is None or (self._preview_revision is None and self._preview_error is None):
            state = "none"
        elif self._preview_error is not None:
            state = "failed"
        elif not self.engine.running:
            state = "engine_down"
        elif self._preview_revision == self.revision:
            state = "current"
        else:
            state = "stale"
        out = {"state": state, "current": state == "current", "revision": self._preview_revision}
        if self._preview_error is not None:
            out["error"] = self._preview_error
        if self._binding is not None and state in ("current", "stale"):
            out["binding"] = self._binding.summary()
        if self._engine_dirty and state in ("current", "stale"):
            out["simulated"] = True
        return out

    def status(self):
        with self._lock:
            world = None
            if self._session is not None:
                world = {"source": str(self._source), "revision": self.revision,
                         "unsaved_changes": self.revision != self._saved_revision,
                         "can_undo": self._cursor > 0, "can_redo": self._cursor < len(self._revisions) - 1}
            return {"world": world, "preview": self._preview_state(), "camera": self._camera, "game_dir": str(self.config.game_dir),
                    "backends": {"offline": "running" if self.offline.running else "stopped",
                                 "engine": "running" if self.engine.running else "stopped",
                                 "offline_pid": self.offline.pid, "engine_pid": self.engine.pid,
                                 "engine_starts": self.engine.starts,
                                 "engine_memory_mb": getattr(self.engine, "memory_mb", None),
                                 "engine_memory_restarts": getattr(self.engine, "memory_restarts", 0)},
                    "recoveries": self.recoveries, "recoverable": self._recoverable()}

    # ------------------------------------------- wywołania backendu offline

    def _backend_call(self, command, params):
        # Część poleceń backendu (zasoby, skrypty) działa poza sesją świata i nie przyjmuje parametru session.
        if command in self.offline.sessionless():
            return self.offline.call(command, **params)
        if command == "batch":  # identyfikator sesji zmienia się po odtworzeniu, więc w dzienniku go nie ma
            commands = [{**c, "params": {"session": self._session, **c["params"]}} for c in params["commands"]]
            return self.offline.call(command, session=self._session, **{**params, "commands": commands})
        return self.offline.call(command, session=self._session, **params)

    def _read(self, command, **params):
        """Zapytanie bez skutków ubocznych: po awarii backendu sesja jest odtwarzana i zapytanie powtarzane raz."""
        self._require_world()
        try:
            return self._backend_call(command, params)
        except BackendLost as e:
            self._recover(str(e))
            return self._backend_call(command, params)

    def _call_changing(self, command, params):
        """Polecenie, którego nie wolno powtarzać automatycznie: po awarii sesja jest odtwarzana, a agent dostaje błąd."""
        self._require_world()
        try:
            return self._backend_call(command, params)
        except BackendLost as e:
            self._recover(str(e))
            raise ZbError("backend_recovered",
                          "backend offline uległ awarii i został odtworzony do stanu sprzed tego polecenia; polecenie nie zostało wykonane",
                          {"command": command, "revision": self.revision})

    def _advance(self, touched):
        parent = self.revision
        del self._revisions[self._cursor + 1:]
        self._revisions.append(self._new_revision())
        self._cursor += 1
        self._moved()
        self._history_tree.record(self.revision, parent, touched)

    def _mutate(self, command, **params):
        result = self._call_changing(command, params)
        self._log.append((command, params))
        self._advance(livesync.touched_by(command, params, result))
        return result

    def _new_revision(self):
        value = self._next_revision
        self._next_revision += 1
        return value

    def _recover(self, reason):
        self._rebuild_session(reason)
        self.recoveries += 1

    def _rebuild_session(self, reason):
        """Odtwarza sesję backendu z _base i dziennika _log: stan świata, sesja edycji i stos Undo/Redo."""
        self.offline.kill()
        self.offline.start()
        try:
            self._session = self.offline.call("open_world", path=str(self._base))["session"]
            self.offline.call("begin_edit", session=self._session)
            for command, params in self._log:
                self._replay(command, params)
        except (BackendLost, ZbError) as e:
            self._session = None
            raise ZbError("recovery_failed", "backend offline uległ awarii, a sesji nie udało się odtworzyć; otwórz świat ponownie",
                          {"reason": reason, "recovery_error": str(e)})

    # ------------------------------------------------------- świat i historia

    EMPTY_WORLD = ("ZenGin Archive\nver 1\nzCArchiverGeneric\nASCII\nsaveGame 0\ndate 1.1.2000 0:00:00\nuser ZenBridge\nEND\nobjects 2        \nEND\n\n"
                   "[% oCWorld:zCWorld 64513 0]\n\t[VobTree % 0 0]\n\t\tchilds0=int:0\n\t[]\n\t[WayNet % 0 0]\n\t\t[% zCWayNet 0 1]\n"
                   "\t\t\twaynetVersion=int:1\n\t\t\tnumWaypoints=int:0\n\t\t\tnumWays=int:0\n\t\t[]\n\t[]\n\t[EndMarker % 0 0]\n\t[]\n[]\n")

    def new_world(self, name, discard=False):
        """Pusty świat bez siatki i obiektów (jak nowy świat w Spacerze). Dalej: geometry_open {"empty": true}, geometry_*, compile_geometry."""
        if not _NAME_RE.match(name or ""):
            raise ZbError("invalid_name", "nazwa świata: litery, cyfry, _ i -, bez rozszerzenia i ścieżki", {"name": name})
        directory = Path(self.config.work_dir) / "new_worlds"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{name}.ZEN"
        if path.exists():
            raise ZbError("output_exists", "świat o tej nazwie już istnieje; wybierz inną nazwę albo otwórz go open_world", {"path": str(path)})
        path.write_text(self.EMPTY_WORLD, encoding="ascii", newline="\n")
        try:
            return {**self.open_world(str(path), discard=discard), "created": str(path)}
        except ZbError:
            path.unlink(missing_ok=True)
            raise

    def open_world(self, path, discard=False):
        with self._lock:
            if self._session is not None and self.revision != self._saved_revision and not discard:
                raise ZbError("unsaved_changes", "otwarty świat ma niezapisane zmiany; zapisz go albo wywołaj open_world z discard=true")
            source = Path(path)
            if not source.is_absolute():
                source = self.config.root / source
            if not source.is_file():
                raise ZbError("file_not_found", "plik świata nie istnieje", {"path": str(source)})
            self._session_dir.mkdir(parents=True, exist_ok=True)
            incoming = self._session_dir / "incoming.ZEN"
            shutil.copyfile(source, incoming)
            table = Path(str(source) + ".zbids.json")
            incoming_table = Path(str(incoming) + ".zbids.json")
            _remove(incoming_table)
            if table.is_file():
                shutil.copyfile(table, incoming_table)

            self._close_session()
            base = self._session_dir / "base.ZEN"
            os.replace(incoming, base)
            _remove(Path(str(base) + ".zbids.json"))
            if incoming_table.is_file():
                os.replace(incoming_table, Path(str(base) + ".zbids.json"))

            self.offline.start()
            try:
                try:
                    summary = self.offline.call("open_world", path=str(base))
                except ZbError as e:
                    if e.code != "verifier_unavailable":
                        raise
                    # Tuż po restarcie programu proces weryfikujący potrafił się nie uruchomić (obserwacja testera, przyczyna niepotwierdzona): jedna ponowna próba.
                    time.sleep(3.0)
                    summary = self.offline.call("open_world", path=str(base))
            except BackendLost as e:
                raise ZbError("open_failed", "backend offline nie otworzył świata", {"reason": str(e)})
            self._session = summary["session"]
            self.offline.call("begin_edit", session=self._session)
            self._source, self._base = source, base
            self._revisions = [self._new_revision()]
            self._cursor = 0
            self._moved()
            self._opened_light_regions = lightnote.read(source)
            self._saved_revision = self.revision
            self._log = sessionlog.SessionLog(self._session_dir, {"source": str(source), "light": self._opened_light_regions, "opened": time.strftime("%Y-%m-%d %H:%M:%S")})
            made = wb_origin.read(source)
            if made:  # następny zapis i wb_check znają wtedy plan, z którego powstał świat
                self._wb_applied[self.revision] = made
            return {"revision": self.revision, "objects": summary.get("vob_count"), "waypoints": summary.get("waypoints"),
                    "source": str(source), "source_integrity": self._integrity_note(), "lighting": self._light_note(), **({"worldbuilder": made} if made else {})}

    def _integrity_note(self):
        """Krótka informacja przy otwarciu: agent ma wiedzieć o stratach odczytu od razu, a nie dopiero przy zapisie."""
        report = self.offline.call("source_integrity", session=self._session)
        note = {"ok": report["ok"], "unknown_classes": report.get("unknown_classes", [])}
        if not report["ok"]:
            note.update(losses=report["losses"][:20], loss_count=len(report["losses"]), accept_loss=report["accept_loss"],
                        hint="zapis, podgląd i kompilacja są zablokowane, żeby nie zgubić tych danych; napraw plik albo wywołaj accept_source_losses z tym skrótem")
        return note

    def _recoverable(self):
        found = sessionlog.read(self._previous_dir)
        if not found or not found[2]:
            return None
        header, entries, _ = found
        return {"source": header.get("source"), "opened": header.get("opened"), "changes": sum(e.get("revision", True) for e in entries)}

    def recover_session(self, discard=False):
        """Odtwarza niezapisaną sesję przerwaną razem z programem: kopię świata, zmiany i historię cofania."""
        with self._lock:
            found = sessionlog.read(self._previous_dir)
            if not found or not found[2]:
                raise ZbError("nothing_to_recover", "nie ma przerwanej sesji z niezapisanymi zmianami")
            header, entries, _ = found
            opened = self.open_world(str(self._previous_dir / "base.ZEN"), discard=discard)
            self._opened_light_regions = header.get("light") or []
            restored = 0
            try:
                for entry in entries:
                    command, params = entry["command"], dict(entry["params"])
                    for key, value in params.items():  # pliki robocze (wynik kompilacji, kamery dialogowe) zostały odłożone razem z sesją
                        if isinstance(value, str) and Path(value).parent == self._session_dir:
                            moved = self._geometry_file(f"recovered-{key}")  # wb_apply ma dwa pliki w jednym wpisie
                            shutil.copyfile(self._previous_dir / Path(value).name, moved)
                            params[key] = str(moved)
                    if command in ("undo", "redo"):
                        getattr(self, command)()
                        continue
                    self._replay(command, params)
                    self._log.append((command, params), revision=entry.get("revision", True), light=entry.get("light"))
                    if entry.get("revision", True):
                        self._advance(None)
                        restored += 1
                        if command in ("replace_world_geometry", "__wb_apply__"):
                            self._geometry_of[self.revision] = self.revision
                            self._light_regions_of[self.revision] = entry.get("light") or []
                            if params.get("origin"):
                                self._wb_applied[self.revision] = params["origin"]
            except (BackendLost, ZbError, OSError) as e:
                raise ZbError("recovery_incomplete", "odtworzono tylko część zmian; otwarty świat zawiera to, co się udało", {"restored": restored, "of": len(entries), "error": str(e)})
            self._source = Path(header.get("source") or self._source)
            shutil.rmtree(self._previous_dir, ignore_errors=True)
            return {**opened, "source": str(self._source), "restored_changes": restored, "revision": self.revision, "unsaved_changes": self.revision != self._saved_revision}

    def _replay(self, command, params):
        if command == "__copy_from_world__":
            return self._copy_from(**params)
        if command == "__merge_world__":
            return self._merge_world(**params)
        if command == "__wb_apply__":
            return self._wb_commit(**params)
        return self._backend_call(command, params)

    def _close_session(self):
        session = self._session
        self._log.close()
        self._reset_world()
        self._moved()
        if session is not None and self.offline.running:
            try:
                self.offline.call("rollback_edit", session=session)
                self.offline.call("close_world", session=session)
            except (BackendLost, ZbError):
                self.offline.kill()

    def close_world(self, discard=False):
        with self._lock:
            self._require_world()
            if self.revision != self._saved_revision and not discard:
                raise ZbError("unsaved_changes", "otwarty świat ma niezapisane zmiany; zapisz go albo wywołaj close_world z discard=true")
            self._close_session()
            return {"closed": True}

    def undo(self):
        with self._lock:
            self._require_world()
            if self._cursor == 0:
                raise ZbError("nothing_to_undo", "nie ma czego cofnąć")
            self._history("undo")
            self._cursor -= 1
            self._moved()
            return {"revision": self.revision}

    def redo(self):
        with self._lock:
            self._require_world()
            if self._cursor >= len(self._revisions) - 1:
                raise ZbError("nothing_to_redo", "nie ma czego ponowić")
            self._history("redo")
            self._cursor += 1
            self._moved()
            return {"revision": self.revision}

    def _history(self, command):
        try:
            self.offline.call(command, session=self._session)
        except BackendLost as e:
            self._recover(str(e))
            raise ZbError("backend_recovered", "backend offline uległ awarii i został odtworzony; polecenie nie zostało wykonane",
                          {"command": command, "revision": self.revision})
        self._log.append((command, {}))

    def save_world(self, name, format="binsafe", allow_class_loss=False, uncompiled=False, final=False):
        with self._lock:
            self._require_world()
            lighting = self._light_note()
            if final and not lighting["final"]:
                raise ZbError("light_not_final", "świat ma oświetlenie przeliczone tylko regionalnie; wywołaj compile_lighting bez region i zapisz ponownie", {"regions": lighting["regions"]})
            if format not in ("binsafe", "binary", "ascii"):
                raise ZbError("invalid_params", "format: binsafe (jak oryginalne światy), binary albo ascii", {"format": format})
            if not _NAME_RE.match(name or ""):
                raise ZbError("invalid_name", "nazwa zapisu: litery, cyfry, _ i -, bez rozszerzenia i ścieżki", {"name": name})
            self._saves_dir.mkdir(parents=True, exist_ok=True)
            output = self._saves_dir / f"{name}.ZEN"
            if output.exists():
                raise ZbError("output_exists", "zapis o tej nazwie już istnieje; wybierz inną nazwę", {"path": str(output)})
            # Zapis nie zatwierdza sesji edycji backendu, więc historia Undo/Redo zostaje, a nieudany zapis niczego nie zmienia.
            try:
                result = self.offline.call("save_experimental", session=self._session, output=str(output), enabled=True, during_edit=True,
                                           format=format, allow_class_loss=bool(allow_class_loss), uncompiled=bool(uncompiled),
                                           backup_dir=str(Path(self.config.work_dir) / "backups"))
            except BackendLost as e:
                self._recover(str(e))
                raise ZbError("save_failed", "backend offline uległ awarii podczas zapisu; stan świata został odtworzony wraz z historią Undo, plik nie jest zapisany")
            self._saved_revision = self.revision
            self._log.mark_saved()
            if not lighting["final"]:
                lightnote.write(output, lighting["regions"])
            origin = next((self._wb_applied[r] for r in reversed(self._revisions[:self._cursor + 1]) if r in self._wb_applied), None)
            if origin:  # skompilowany ZEN nie zawiera parametrów, z których powstał
                wb_origin.write(output, origin, self._revisions[self._cursor] not in self._wb_applied)
            verification = result.get("verification", {})
            return {"path": str(output), "revision": self.revision, "verified": verification.get("differences") == 0, "lighting": lighting,
                    "verification": verification, **({"accepted_losses": self._accepted_losses} if self._accepted_losses else {})}

    def source_integrity(self):
        """Czy plik świata odczytano bez strat (błędy parsera, klasy częściowe, porównanie surowych pól)."""
        with self._lock:
            return self._read("source_integrity")

    def accept_source_losses(self, accept_loss):
        """Zgoda na utratę dokładnie tych danych, które wymienia source_integrity."""
        with self._lock:
            result = self._call_changing("accept_source_losses", {"accept_loss": accept_loss})
            self._log.append(("accept_source_losses", {"accept_loss": accept_loss}), revision=False)
            self._accepted_losses = result["losses"]
            return result

    # ---------------------------------------------------------------- obiekty

    # Kategorie jak filtry Spacera: nazwa -> klasy VOb.
    CATEGORIES = {
        "lights": ["zCVobLight"], "sounds": ["zCVobSound", "zCVobSoundDaytime"], "particles": ["zCPFXController"], "items": ["oCItem"],
        "mobs": ["oCMOB", "oCMobInter", "oCMobContainer", "oCMobDoor", "oCMobFire", "oCMobBed", "oCMobLadder", "oCMobSwitch", "oCMobWheel", "oCMobItemSlot"],
        "triggers": ["zCTrigger", "zCTriggerList", "oCTriggerScript", "oCTriggerChangeLevel", "zCTriggerWorldStart", "zCTriggerUntouch", "oCCSTrigger",
                     "zCMessageFilter", "zCCodeMaster", "zCTriggerTeleport"],
        "movers": ["zCMover"],
        "zones": ["zCZoneZFog", "zCZoneZFogDefault", "zCZoneVobFarPlane", "zCZoneVobFarPlaneDefault", "oCZoneMusic", "oCZoneMusicDefault", "zCZoneReverb"],
        "markers": ["zCVobStartpoint", "zCVobSpot", "zCVobWaypoint"], "cameras": ["zCCSCamera", "zCCamTrj_KeyFrame"],
    }
    WHERE_LIMIT = 3000

    def find_objects(self, name_contains=None, type=None, visual_contains=None, limit=100, offset=0, types=None, category=None, where=None, **advanced):
        with self._lock:
            if any(v is not None for v in advanced.values()):
                if category is not None:
                    raise ZbError("invalid_params", "category nie łączy się z filter, wyrażeniami regularnymi ani obszarem; użyj filter", {"category": category})
                query = {"name_contains": name_contains, "type": type, "types": types, "visual_contains": visual_contains, "where": where, **advanced}
                return self._read("query_objects", query={k: v for k, v in query.items() if v is not None}, limit=max(1, min(int(limit), 1000)), offset=int(offset))
            base = {}
            for key, value in (("name_contains", name_contains), ("visual_contains", visual_contains)):
                if value:
                    base[key] = value
            if category is not None and category not in self.CATEGORIES:
                raise ZbError("invalid_params", "nieznana kategoria", {"category": category, "allowed": sorted(self.CATEGORIES)})
            from_category = set(self.CATEGORIES[category]) if category else set()
            wanted = list(types or []) + (self.CATEGORIES[category] if category else []) + ([type] if type else [])
            if not wanted and not where:
                return self._read("find_vobs", limit=limit, offset=offset, **base)
            found = []
            for vob_type in (dict.fromkeys(wanted) if wanted else [None]):
                page = 0
                while True:
                    params = dict(base, limit=1000, offset=page)
                    if vob_type:
                        params["type"] = vob_type
                    try:
                        chunk = self._read("find_vobs", **params)
                    except ZbError as e:
                        if vob_type in from_category and vob_type not in (types or []) and vob_type != type and e.code == "invalid_params":
                            break  # klasa z kategorii nieznana ZenKit: nie ma takich obiektów w świecie
                        raise
                    found.extend(chunk["objects"])
                    page += chunk["returned"]
                    if not chunk.get("has_more") or not chunk["returned"] or (where and len(found) > self.WHERE_LIMIT):
                        break
            if where:
                if len(found) > self.WHERE_LIMIT:
                    raise ZbError("too_many_candidates", f"where sprawdza najwyżej {self.WHERE_LIMIT} obiektów; zawęź types/category/name_contains",
                                  {"candidates_at_least": len(found), "limit": self.WHERE_LIMIT})
                found = [o for o in found if self._matches_where(o["id"], o, where)]
            found.sort(key=lambda o: int(str(o["id"]).split(":")[-1]) if str(o["id"]).split(":")[-1].isdigit() else 0)
            window = found[offset:offset + limit]
            return {"objects": window, "total_matches": len(found), "returned": len(window), "offset": offset, "has_more": offset + len(window) < len(found)}

    @staticmethod
    def _compare(actual, op, expected):
        try:
            if op == "==":
                return actual == expected
            if op == "!=":
                return actual != expected
            if op == "contains":
                return str(expected).upper() in str(actual).upper()
            if op == "regex":
                return re.search(str(expected), str(actual), re.I) is not None
            if op == ">":
                return actual > expected
            if op == "<":
                return actual < expected
            if op == ">=":
                return actual >= expected
            if op == "<=":
                return actual <= expected
        except TypeError:
            return False
        raise ZbError("invalid_params", "operator where: ==, !=, contains, regex, >, <, >=, <=", {"op": op})

    def _matches_where(self, object_id, summary, conditions):
        full = self.get_object(object_id)
        merged = {**full.get("properties", {}), **{k: v for k, v in full.items() if k != "properties"}, **summary}
        for cond in conditions:
            if not isinstance(cond, dict) or "field" not in cond or "op" not in cond:
                raise ZbError("invalid_params", 'where: lista {"field", "op", "value"}', {"condition": cond})
            if cond["field"] not in merged:
                return False
            if not self._compare(merged[cond["field"]], cond["op"], cond.get("value")):
                return False
        return True

    def list_children(self, id=None):
        with self._lock:
            if id is None:
                roots = self._read("get_hierarchy", max_depth=0)["roots"]
            else:
                roots = self._read("get_hierarchy", root_id=id, max_depth=1)["roots"][0]["children"]
            for node in roots:
                node.pop("children", None)
            return {"objects": roots}

    def get_object(self, id):
        with self._lock:
            return self._read("get_object", id=id)

    def list_properties(self, id):
        with self._lock:
            return self._read("list_properties", id=id)

    def _model_bbox(self, visual, position, rotation):
        """Pudełko obiektu w świecie z wizualizacji (siatka 3DS/MRM albo model MDS/MDL); None, gdy zasobu nie ma w katalogu zasobów."""
        try:
            params = {"visual": visual, "position": position}
            if rotation is not None:
                params["rotation"] = rotation
            box = self._read("model_preview", **params)["world_bbox"]
            return {"min": box["min"], "max": box["max"]}
        except ZbError:
            return None

    def _position_at(self, at):
        """Pozycja ze wskazania w widoku: {"pixel": [x, y]} (punkt powierzchni pod pikselem) albo {"camera_distance": d} (przed kamerą)."""
        if not isinstance(at, dict) or len(at) != 1 or next(iter(at)) not in ("pixel", "camera_distance"):
            raise ZbError("invalid_params", 'at: {"pixel": [x, y]} albo {"camera_distance": odległość}', {"at": at})
        self._require_preview()
        camera = self._camera_model()
        origin = [float(v) for v in camera.position]

        def number(value):
            return isinstance(value, (int, float)) and not isinstance(value, bool)
        if "pixel" in at:
            pixel = at["pixel"]
            if not (isinstance(pixel, (list, tuple)) and len(pixel) == 2 and all(map(number, pixel)) and 0 <= pixel[0] < camera.width and 0 <= pixel[1] < camera.height):
                raise ZbError("invalid_params", "pixel: [x, y] wewnątrz klatki", {"width": camera.width, "height": camera.height})
            hit = self._read("raycast", origin=origin, direction=camera.ray(pixel[0] + 0.5, pixel[1] + 0.5))
            if not hit.get("hit"):
                raise ZbError("no_surface", "pod tym pikselem nie ma powierzchni świata (niebo albo poza siatką)", {"pixel": pixel})
            return [round(float(v), 2) for v in hit["point"]]
        distance = at["camera_distance"]
        if not (number(distance) and 1.0 <= distance <= 100000.0):
            raise ZbError("invalid_params", "camera_distance: 1..100000")
        ray = camera.ray(camera.width / 2, camera.height / 2)
        return [round(origin[i] + ray[i] * distance, 2) for i in range(3)]

    def add_object(self, type, name="", position=None, visual=None, parent_id=None, properties=None, yaw=None, rotation=None, defaults=True, at=None):
        with self._lock:
            if yaw is not None and rotation is not None:
                raise ZbError("invalid_params", "podaj yaw albo rotation, nie oba")
            if at is not None:
                if position is not None:
                    raise ZbError("invalid_params", "podaj position albo at, nie oba")
                position = self._position_at(at)
            if position is None:
                raise ZbError("invalid_params", "brak position [x,y,z] (albo at)")
            applied = []
            if yaw is not None:
                rotation = spatial.yaw_matrix(yaw)
            if defaults:
                properties, applied = engine_defaults.with_defaults(type, properties)
                if visual and "bbox" not in properties:
                    box = self._model_bbox(visual, position, rotation)
                    if box:
                        properties["bbox"] = box
                        applied.append("bbox")
            params = {"type": type, "name": name, "position": position}
            if rotation is not None:
                params["rotation"] = rotation
            for key, value in (("visual", visual), ("parent_id", parent_id), ("properties", properties)):
                if value:
                    params[key] = value
            result = self._mutate("add_object", **params)
            return {"id": result["id"], "object": result.get("object"), "revision": self.revision,
                    "warnings": result.get("warnings", []) + engine_defaults.hints(type, properties), "defaults_applied": applied}

    def _keep_keyframes(self, id, command, params):
        """Przesuwa albo obraca sam mover: jego klatki zostają na miejscu, więc nowe położenie można zapisać jako kolejny klucz."""
        mover = self._read("get_object", id=id)
        if mover.get("type") != "zCMover":
            raise ZbError("not_a_mover", "keep_keyframes dotyczy tylko moverów (zCMover)", {"id": id})
        result = self._atomic([{"command": command, "params": {"id": id, **params}},
                               {"command": "set_property", "params": {"id": id, "field": "keyframes", "value": mover["properties"]["keyframes"]}}])[0]
        return {**result, "keyframes_kept": len(mover["properties"]["keyframes"]), "revision": self.revision}

    def move_object(self, id, position, relative=False, with_children=False, keep_keyframes=False):
        with self._lock:
            if keep_keyframes:
                return self._keep_keyframes(id, "move_object", {"position": position, "relative": bool(relative), "with_children": bool(with_children)})
            result = self._mutate("move_object", id=id, position=position, relative=bool(relative), with_children=bool(with_children))
            return {**result, "revision": self.revision}

    def rotate_object(self, id, axis, degrees, keep_keyframes=False):
        with self._lock:
            if keep_keyframes:
                return self._keep_keyframes(id, "rotate_object", {"axis": axis, "degrees": degrees})
            mover = False
            try:
                mover = self._read("get_object", id=id).get("type") == "zCMover"
            except ZbError:
                pass
            result = self._mutate("rotate_object", id=id, axis=axis, degrees=degrees)
            out = {**result, "revision": self.revision}
            if mover:
                out["warnings"] = list(out.get("warnings", [])) + [
                    "zCMover: obrót obraca też klatki kluczowe (keyframes) wokół pozycji movera; ustaw keyframes (set_property albo mover_key) dopiero po ostatnim obrocie i sprawdź get_object po zapisie"]
            return out

    @staticmethod
    def format_container_items(items):
        """Lista {instance, count} -> napis contents w formacie Spacera: INSTANCJA:ILOŚĆ,INSTANCJA (bez spacji i bez kropek)."""
        if not isinstance(items, list) or len(items) > 200:
            raise ZbError("invalid_params", "items: lista do 200 pozycji {instance, count}")
        parts = []
        for item in items:
            if isinstance(item, str):
                item = {"instance": item}
            if not isinstance(item, dict) or not re.fullmatch(r"[A-Za-z0-9_]{1,64}", str(item.get("instance", ""))):
                raise ZbError("invalid_params", "instance: nazwa instancji C_ITEM (litery, cyfry i _, bez spacji)", {"item": item})
            extra = sorted(set(item) - {"instance", "count"})
            if extra:  # np. "amount" zamiast "count" dawało po cichu ilość 1
                raise ZbError("invalid_params", "pozycja przedmiotu ma tylko pola instance i count", {"item": item, "unknown": extra})
            count = item.get("count", 1)
            if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 9999:
                raise ZbError("invalid_params", "count: liczba całkowita 1..9999", {"item": item})
            parts.append(item["instance"].upper() if count == 1 else f"{item['instance'].upper()}:{count}")
        return ",".join(parts)

    @staticmethod
    def edit_keyframes(keys, op, index=None, position=None, rotation=None):
        """Nowa lista klatek kluczowych movera po operacji add | insert | remove | set (czysta funkcja, bez dostępu do świata)."""
        def vec(value, n, label):
            if not (isinstance(value, (list, tuple)) and len(value) == n and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)):
                raise ZbError("invalid_params", f"{label}: {n} liczb", {label: value})
            return [float(v) for v in value]
        keys = [dict(k) for k in keys]
        if op in ("add", "insert"):
            if position is None:
                raise ZbError("invalid_params", f"{op} wymaga position [x,y,z]")
            key = {"position": vec(position, 3, "position"), "rotation": vec(rotation, 4, "rotation") if rotation is not None else [0.0, 0.0, 0.0, 1.0]}
            if op == "add":
                keys.append(key)
            else:
                if not isinstance(index, int) or not 0 <= index <= len(keys):
                    raise ZbError("invalid_params", "index: 0..liczba klatek", {"index": index, "count": len(keys)})
                keys.insert(index, key)
        elif op in ("remove", "set"):
            if not isinstance(index, int) or not 0 <= index < len(keys):
                raise ZbError("invalid_params", "index: istniejąca klatka", {"index": index, "count": len(keys)})
            if op == "remove":
                del keys[index]
            else:
                if position is None and rotation is None:
                    raise ZbError("invalid_params", "set wymaga position i/lub rotation")
                if position is not None:
                    keys[index]["position"] = vec(position, 3, "position")
                if rotation is not None:
                    keys[index]["rotation"] = vec(rotation, 4, "rotation")
        else:
            raise ZbError("invalid_params", "op: add | insert | remove | set", {"op": op})
        return keys

    def mover_key(self, id, op, index=None, position=None, rotation=None):
        """Edycja klatek kluczowych movera (pozycje bezwzględne, rotacja jako kwaternion [x,y,z,w]); jedna rewizja."""
        with self._lock:
            current = next((p["value"] for p in self._read("list_properties", id=id)["properties"] if p["name"] == "keyframes"), None)
            if current is None:
                raise ZbError("not_a_mover", "obiekt nie ma klatek kluczowych (to nie zCMover)", {"id": id})
            keys = self.edit_keyframes(current, op, index, position, rotation)
            self._mutate("set_property", id=id, field="keyframes", value=keys)
            return {"id": id, "keyframes": keys, "count": len(keys), "revision": self.revision}

    # ---------------------------------------------------------------- Spawn (I04): grupy funkcji spawnu jak w zakładce Spawn Spacera

    def _spawnlist_path(self, path=None):
        if path:
            target = Path(path)
            return target if target.is_absolute() else Path(self.config.root) / target
        return Path(self.config.work_dir) / "spawnlist_spacernet.txt"

    @staticmethod
    def parse_spawnlist(text):
        """Format pliku spawnlist_spacernet.txt (ObjectsWin.cs LoadSpawnFile/SaveSpawnFile w SpacerNET_Interface): pierwsza linia to nazwy
        grup rozdzielone ';', kolejne linie to 'grupa;funkcja'. Zwraca {grupa: [funkcje]} w kolejności pliku."""
        lines = text.splitlines()
        groups = {}
        if lines:
            for name in lines[0].strip().split(";"):
                if name.strip():
                    groups[name.strip()] = []
        for line in lines[1:]:
            parts = line.strip().split(";")
            if len(parts) == 2 and parts[0] in groups and parts[1]:
                groups[parts[0]].append(parts[1])
        return groups

    @staticmethod
    def format_spawnlist(groups):
        lines = [";".join(groups) + ";"]
        for name, funcs in groups.items():
            lines.extend(f"{name};{func}" for func in funcs)
        return "\n".join(lines) + "\n"

    def _read_spawnlist(self, path):
        target = self._spawnlist_path(path)
        if not target.is_file():
            return target, {}
        return target, self.parse_spawnlist(target.read_text(encoding="utf-8-sig"))

    def _write_spawnlist(self, target, groups):
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + ".tmp")
        tmp.write_text(self.format_spawnlist(groups), encoding="utf-8", newline="\n")
        tmp.replace(target)

    def spawn_groups(self, path=None):
        """Grupy funkcji spawnu (zakładka Spawn). Domyślny plik: work/spawnlist_spacernet.txt; path wskazuje np. plik Spacera _work/tools/spawnlist_spacernet.txt."""
        with self._lock:
            target, groups = self._read_spawnlist(path)
            return {"path": str(target), "exists": target.is_file(), "groups": groups}

    def spawn_group_set(self, group, functions, path=None):
        with self._lock:
            name = (group or "").strip()
            if not name or ";" in name or "\n" in name or "\r" in name:
                raise ZbError("invalid_name", "nazwa grupy: niepusty tekst bez ';' i końców linii", {"group": group})
            if not isinstance(functions, list) or any(not isinstance(f, str) or not f.strip() or ";" in f or "\n" in f or "\r" in f for f in functions):
                raise ZbError("invalid_params", "functions: lista nazw funkcji (niepuste teksty bez ';')")
            target, groups = self._read_spawnlist(path)
            groups[name] = [f.strip() for f in functions]
            self._write_spawnlist(target, groups)
            return {"path": str(target), "group": name, "functions": groups[name], "groups": list(groups)}

    def spawn_group_delete(self, group, path=None):
        with self._lock:
            target, groups = self._read_spawnlist(path)
            if group not in groups:
                raise ZbError("group_not_found", "nie ma takiej grupy spawnu", {"group": group, "groups": list(groups)})
            del groups[group]
            self._write_spawnlist(target, groups)
            return {"path": str(target), "deleted": group, "groups": list(groups)}

    def spawn_collect(self, group=None, functions=None, dat=None, path=None):
        """Uruchamia funkcje spawnu grupy (albo podane w functions) w VM skryptów i zwraca punkty świata z NPC/przedmiotami, które skrypt tam wstawia.
        Wymaga otwartego świata i script_load GOTHIC.DAT. Nic nie zmienia w świecie ani w grze; do wstawienia NPC w grze służy engine_npc_spawn."""
        with self._lock:
            self._require_world()
            if (group is None) == (functions is None):
                raise ZbError("invalid_params", "podaj dokładnie jedno z: group, functions")
            if group is not None:
                _, groups = self._read_spawnlist(path)
                if group not in groups:
                    raise ZbError("group_not_found", "nie ma takiej grupy spawnu", {"group": group, "groups": list(groups)})
                functions = groups[group]
            if not isinstance(functions, list) or not functions or any(not isinstance(f, str) or not f for f in functions):
                raise ZbError("invalid_params", "functions: niepusta lista nazw funkcji")
            params = {"functions": list(functions)}
            if dat:
                params["dat"] = dat
            result = self._read("script_collect_spawns", **params)
            return {"group": group, **result}

    def script_patch_dat(self, instance, overrides=None, output=None, dat="PARTICLEFX.DAT", new_instance=None):
        """Zapisuje zmienione pola instancji skryptu (np. efektu C_PARTICLEFX) do NOWEGO pliku .DAT w katalogu exports.

        Bez kompilatora Daedalus: podmienia operandy liczb i teksty stałych w konstruktorze instancji (zob. datpatch.py). Wynik jest
        weryfikowany maszyną wirtualną ZenKit: nowy plik jest wczytywany, instancja odczytana ponownie, a każde pole musi być równe
        oryginałowi, z wyjątkiem pól zmienionych, które muszą mieć nowe wartości; inaczej plik jest usuwany, a polecenie zawodzi.
        Plików gry nie zmienia: skopiuj wynik do _work/Data/Scripts/_compiled kopii testowej (nazwa pliku jak oryginału)."""
        with self._lock:
            self._require_world()
            wanted = str(dat or "").strip()
            loaded = self._read("script_list")["files"]
            match = [f for f in loaded if Path(f["path"]).name.upper() == Path(wanted).name.upper()]
            if not match:
                raise ZbError("script_not_loaded", "skrypt nie jest wczytany; najpierw script_load albo script_load_dir", {"dat": wanted, "loaded": [Path(f["path"]).name for f in loaded]})
            source = Path(match[0]["path"])
            if output is None:
                output = f"{source.stem}_{new_instance or instance}_patched.DAT"
            target = self._export_path(output)
            if target.name.upper() == source.name.upper():
                raise ZbError("invalid_params", "nazwa pliku wyjściowego musi różnić się od nazwy skryptu źródłowego (weryfikacja wczytuje oba)", {"output": str(output)})
            if target.exists():
                raise ZbError("output_exists", "plik wyjściowy już istnieje; nie nadpisujemy", {"output": str(target)})
            parsed = datpatch.DatScript(source.read_bytes())
            if new_instance is not None:
                return self._new_dat_instance(parsed, source, target, instance, new_instance, overrides or {})
            data, report = parsed.patched(instance, overrides)
            target.write_bytes(data)
            try:
                before = self._read("script_instance", name=instance, dat=source.name)["fields"]
                self.backend_command("script_load", {"path": str(target)})
                try:
                    after = self._read("script_instance", name=instance, dat=target.name)["fields"]
                finally:
                    self.backend_command("script_unload", {"path": str(target)})
                problems, side_effects = datpatch.compare_fields(before, after, report["changes"])
            except Exception:
                target.unlink(missing_ok=True)
                raise
            if problems:
                target.unlink(missing_ok=True)
                raise ZbError("verification_failed", "nowy skrypt czyta się inaczej, niż zapisano; plik usunięty", {"problems": problems[:20]})
            return {"output": str(target), "bytes": len(data), "source": str(source), "instance": instance, "verified": True,
                    "changes": report["changes"], "side_effects": side_effects, "unsupported_instructions": report["unsupported_instructions"],
                    "note": "zweryfikowano maszyną wirtualną ZenKit; zgodność w grze: skopiuj plik do kopii testowej pod nazwą oryginału i sprawdź engine_pfx_emitter"}

    def _new_dat_instance(self, parsed, source, target, base, name, overrides):
        """Nowa instancja wzorowana na istniejącej. Sprawdzian: maszyna skryptów czyta z nowego pliku wzorzec bez zmian, a nową instancję z żądanymi polami."""
        if not isinstance(overrides, dict):
            raise ZbError("invalid_params", "overrides: obiekt {pole: wartość}")
        before = self._read("script_instance", name=base, dat=source.name)["fields"]
        spelling = {k.upper(): k for k in before}
        unknown = sorted(k for k in overrides if str(k).upper() not in spelling)
        if unknown:
            raise ZbError("invalid_params", "klasa nie ma takich pól", {"unknown": unknown, "fields": sorted(before)})
        wanted = {**before, **{spelling[str(k).upper()]: v for k, v in overrides.items()}}
        data = parsed.with_instance(name, base, wanted)
        target.write_bytes(data)
        try:
            self.backend_command("script_load", {"path": str(target)})
            try:
                same = self._read("script_instance", name=base, dat=target.name)["fields"]
                made = self._read("script_instance", name=name.upper(), dat=target.name)["fields"]
            finally:
                self.backend_command("script_unload", {"path": str(target)})
            wrong = [{"field": k, "expected": v, "got": made.get(k)} for k, v in wanted.items()
                     if not (made.get(k) == v or (isinstance(v, (int, float)) and isinstance(made.get(k), (int, float)) and math.isclose(made[k], v, rel_tol=1e-6, abs_tol=1e-6)))]
            if same != before or wrong or set(made) != set(before):
                raise ZbError("verification_failed", "nowy skrypt czyta się inaczej, niż zapisano; plik usunięty", {"base_unchanged": same == before, "problems": wrong[:20]})
        except Exception:
            target.unlink(missing_ok=True)
            raise
        return {"output": str(target), "bytes": len(data), "source": str(source), "instance": name.upper(), "based_on": base, "verified": True, "fields": made,
                "changes": [{"field": k, "before": before[k], "after": made[k]} for k in before if made[k] != before[k]],
                "note": "zweryfikowano maszyną wirtualną ZenKit; w grze: skopiuj plik do kopii testowej pod nazwą oryginału i użyj wizualizacji " + name.upper() + ".PFX"}

    def light_presets_import_engine(self, path=None, overwrite=False):
        """Wczytuje presety świateł z LIGHTPRESETS.ZEN silnika (domyślnie z kopii gry w config.game_dir) do biblioteki presetów sesji."""
        with self._lock:
            self._require_world()
            source = Path(path) if path else Path(self.config.game_dir) / "_work" / "Data" / "Presets" / "LIGHTPRESETS.ZEN"
            if not source.is_file():
                raise ZbError("file_not_found", "nie ma pliku presetów świateł", {"path": str(source)})
            presets = lightpresets.parse(source.read_text(encoding="latin-1"))
            result = self.backend_command("light_presets_import", {"data": {"format": "zenbridge-light-presets-1", "presets": presets}, "overwrite": bool(overwrite)})
            return {"source": str(source), "found": len(presets), "names": sorted(presets), **(result if isinstance(result, dict) else {})}

    def light_presets_export_engine(self, name="LIGHTPRESETS.ZEN"):
        """Zapisuje bibliotekę presetów sesji jako archiwum ASCII w formacie silnika (w katalogu exports); do ręcznego wstawienia do _work/Data/Presets."""
        with self._lock:
            self._require_world()
            library = self.backend_command("light_presets_export", {})["presets"]
            if not library:
                raise ZbError("no_presets", "biblioteka presetów jest pusta; light_preset_create albo light_presets_import_engine")
            target = self._export_path(name)
            target.write_text(lightpresets.write(library), encoding="latin-1", newline="\n")
            return {"path": str(target), "presets": len(library),
                    "note": "ZenBridge nie zmienia plików gry; skopiuj plik do _work/Data/Presets kopii testowej, jeśli silnik ma użyć tych presetów"}

    def camera_presets_import(self, path=None):
        """Kamery dialogowe silnika (DialogCams.zen) jako obiekty bieżącego świata. Jedna rewizja."""
        with self._lock:
            self._require_world()
            source = Path(path) if path else Path(self.config.game_dir) / "_work" / "Data" / "Presets" / dialogcams.FILE_NAME
            if not source.is_file():
                raise ZbError("file_not_found", "nie ma pliku kamer dialogowych", {"path": str(source)})
            text, count = dialogcams.wrap(source.read_text(encoding="latin-1"))
            # plik zostaje w katalogu sesji: po awarii backendu dziennik poleceń wczytuje go ponownie
            wrapped = self._session_dir / f"dialogcams-{self._next_revision}.ZEN"
            wrapped.write_text(text, encoding="latin-1", newline="\n")
            before = {o["id"] for o in self._cameras()}
            self._mutate("import_prefab", path=str(wrapped))
            added = [o for o in self._cameras() if o["id"] not in before]
            return {"source": str(source), "cameras": [{"id": o["id"], "name": o["name"]} for o in added], "count": count, "revision": self.revision}

    def _cameras(self):
        found, offset = [], 0
        while True:
            page = self._read("find_vobs", type="zCCSCamera", limit=1000, offset=offset)
            found += page["objects"]
            offset += len(page["objects"])
            if not page.get("has_more") or not page["objects"]:
                return found

    def camera_presets_export(self, ids=None, name=dialogcams.FILE_NAME):
        """Kamery świata w formacie DialogCams.zen (exports). Wynik jest czytany ponownie i porównywany ze światem."""
        with self._lock:
            self._require_world()
            if ids is None:
                chosen = [o for o in self._cameras() if o["name"].upper().startswith("DIALOGCAM")]
            else:
                known = {o["id"]: o for o in self._cameras()}
                wrong = [i for i in ids if i not in known]
                if wrong:
                    raise ZbError("not_a_camera", "to nie są kamery zCCSCamera tego świata", {"ids": wrong[:10]})
                chosen = [known[i] for i in dict.fromkeys(ids)]
            if not chosen:
                raise ZbError("no_cameras", "brak kamer do zapisania; camera_presets_import albo podaj ids")
            chosen.sort(key=lambda o: o["name"])
            target = self._export_path(name)
            if target.exists():
                raise ZbError("output_exists", "plik wyjściowy już istnieje; nie nadpisujemy", {"output": str(target)})
            expected = [self._camera_fields(self._session, o["id"]) for o in chosen]
            empty, saved, check = (self._session_dir / f"dialogcams-{part}.ZEN" for part in ("empty", "saved", "check"))
            for temporary in (empty, saved, check):
                _remove(temporary)
            session = None
            try:
                empty.write_text(self.EMPTY_WORLD, encoding="ascii", newline="\n")
                session = self.offline.call("open_world", path=str(empty))["session"]
                self.offline.call("begin_edit", session=session)
                self.offline.call("copy_objects", session=session, source_session=self._session, ids=[o["id"] for o in chosen])
                self.offline.call("commit_edit", session=session)
                self.offline.call("save_experimental", session=session, output=str(saved), enabled=True, format="ascii", backup_dir=str(self._session_dir / "dialogcams-backup"))
                self.offline.call("close_world", session=session)
                session = None
                text, count = dialogcams.unwrap(saved.read_text(encoding="latin-1"))
                check.write_text(dialogcams.wrap(text)[0], encoding="latin-1", newline="\n")
                session = self.offline.call("open_world", path=str(check))["session"]
                back = self.offline.call("find_vobs", session=session, type="zCCSCamera", limit=1000)["objects"]
                actual = [self._camera_fields(session, o["id"]) for o in back]
                key = lambda fields: fields["name"]  # noqa: E731
                if len(actual) != len(expected) or not all(_same_fields(a, b) for a, b in zip(sorted(expected, key=key), sorted(actual, key=key))):
                    raise ZbError("verification_failed", "kamery odczytane z zapisanego pliku różnią się od świata; plik nie został utworzony")
                target.write_text(text, encoding="latin-1", newline="\n")
            finally:
                if session is not None:
                    self.offline.call("close_world", session=session)
                for temporary in (empty, saved, check):
                    _remove(temporary)
            return {"path": str(target), "cameras": [o["name"] for o in chosen], "count": count, "verified": True,
                    "note": "ZenBridge nie zmienia plików gry; skopiuj plik do _work/Data/Presets kopii testowej jako DialogCams.zen"}

    def _camera_fields(self, session, vob_id):
        obj = self.offline.call("get_object", session=session, id=vob_id)
        return {"name": obj["name"], "position": obj["position"], "rotation": obj["rotation"], "properties": obj["properties"]}

    def camera_frame_from_view(self, id, target=False, time=None, index=None):
        """Klatka kamery fabularnej z bieżącego widoku (Spacer: nowy klucz z położenia kamery)."""
        with self._lock:
            self._require_preview()
            obj = self._read("get_object", id=id)
            if obj.get("type") != "zCCSCamera":
                raise ZbError("not_a_camera", "obiekt nie jest kamerą fabularną (zCCSCamera)", {"id": id})
            view = self._engine(self.engine.camera)
            frames = obj["properties"]["target_frames" if target else "position_frames"]
            if time is None:
                earlier = frames if index is None else frames[:int(index)]
                time = earlier[-1]["time"] + 1.0 if earlier else 0.0
            position = list(self._camera["target"]) if target else list(view.position)
            # obrót klatki kolumnami (prawo, góra, przód), jak zwraca get_object; klatka celu nie ma obrotu
            rotation = [1, 0, 0, 0, 1, 0, 0, 0, 1] if target else [*view.right, *view.up, *view.forward]
            frame = {"position": [float(v) for v in position], "rotation": [float(v) for v in rotation], "time": float(time),
                     **{field: 1 for field in ("motion_type", "motion_type_fov", "motion_type_roll", "motion_type_time_scale")}}
            params = {"id": id, "frame": frame, "target": bool(target)}
            if index is not None:
                params["index"] = int(index)
            result = self._mutate("camera_add_frame", **params)
            return {"id": id, "target": bool(target), "frames": result["frames"], "frame": frame, "revision": self.revision}

    def check_world_textures(self, limit=100):
        """Czy tekstury materiałów skompilowanej siatki świata (i detale) istnieją w zamontowanym katalogu zasobów (-C.TEX)."""
        with self._lock:
            self._require_world()
            known, offset = set(), 0
            while True:
                page = self._read("asset_list", extension="TEX", limit=1000, offset=offset)
                known.update(e["name"].upper() for e in page["entries"])
                if not page.get("has_more") or not page["entries"]:
                    break
                offset += len(page["entries"])
            if not known:
                raise ZbError("assets_not_mounted", "katalog zasobów jest pusty; najpierw asset_mount_game (game_dir = katalog gry albo kopii testowej)")
            used = {}
            for material in self._read("list_materials")["items"]:
                for field in ("texture", "detail_object"):
                    texture = (material.get(field) or "").strip()
                    if texture:
                        used.setdefault(texture.upper(), []).append(material["name"])
            missing = []
            for texture, materials in sorted(used.items()):
                stem = texture.rsplit(".", 1)[0]
                if stem + "-C.TEX" not in known and stem + ".TEX" not in known:
                    missing.append({"texture": texture, "materials": sorted(set(materials))[:5], "materials_count": len(set(materials))})
            return {"textures": len(used), "missing": missing[:max(1, int(limit))], "missing_count": len(missing),
                    "note": "sprawdzane tylko wśród zamontowanych archiwów i luźnych plików; tekstura dodana jako własny plik TGA/TEX musi być zamontowana (asset_mount)"}

    def container_set_items(self, id, items):
        """Ustawia zawartość skrzyni (oCMobContainer): lista {instance, count}. Pusta lista czyści skrzynię."""
        with self._lock:
            contents = self.format_container_items(items)
            result = self._mutate("set_property", id=id, field="contents", value=contents)
            return {"id": id, "contents": contents, "revision": self.revision, "warnings": result.get("warnings", [])}

    def delete_object(self, id, recursive=False):
        with self._lock:
            result = self._mutate("remove_object", id=id, recursive=bool(recursive))
            return {**result, "revision": self.revision}

    def set_property(self, id, field, value):
        with self._lock:
            result = self._mutate("set_property", id=id, field=field, value=value)
            return {**result, "revision": self.revision}

    def convert_object(self, id, type, allow_loss=False):
        with self._lock:
            result = self._mutate("convert_object", id=id, type=type, allow_loss=bool(allow_loss))
            return {**result, "revision": self.revision}

    # ----------------------------------------------------------------- WayNet

    def list_waypoints(self, name_contains=None, limit=200):
        with self._lock:
            net = self._read("waynet_export")
            needle = (name_contains or "").upper()
            nodes = [n for n in net["nodes"] if not needle or needle in n["name"].upper()]
            return {"total_matches": len(nodes), "waypoints": nodes[:limit]}

    def get_waypoint(self, name):
        with self._lock:
            net = self._read("waynet_export")
            node = next((n for n in net["nodes"] if n["name"] == name), None)
            if node is None:
                raise ZbError("waypoint_not_found", "waypoint o tej nazwie nie istnieje", {"name": name})
            neighbours = sorted({e["b"] if e["a"] == name else e["a"] for e in net["edges"] if name in (e["a"], e["b"])})
            return {**node, "neighbours": neighbours}

    def add_waypoint(self, name=None, position=None, direction=None, prefix="WP_ZB", connect_nearest=0, max_distance=None):
        """Dodaje punkt WayNet. Bez name nazwa powstaje z prefix i pierwszego wolnego numeru; connect_nearest=k łączy go z k najbliższymi."""
        with self._lock:
            if position is None:
                raise ZbError("invalid_params", "brak position [x,y,z]")
            if not 0 <= int(connect_nearest) <= 8:
                raise ZbError("invalid_params", "connect_nearest: 0..8")
            neighbours = []
            if connect_nearest:
                found = self._read("nearest_waypoints", position=position, k=int(connect_nearest),
                                   **({"max_distance": max_distance} if max_distance else {}))
                neighbours = [n["name"] for n in found.get("items", [])]
            if not name:
                if not _NAME_RE.match(prefix or "") and not re.match(r"^[A-Za-z0-9_]+$", prefix or ""):
                    raise ZbError("invalid_params", "prefix: litery, cyfry i _", {"prefix": prefix})
                taken = {n["name"] for n in self._read("waynet_export")["nodes"]}
                number = 1
                while f"{prefix}_{number:03d}" in taken:
                    number += 1
                name = f"{prefix}_{number:03d}"
            params = {"name": name, "position": position}
            if direction:
                params["direction"] = direction
            if neighbours:
                # punkt i jego krawędzie w JEDNEJ rewizji: jedno undo cofa całość (wcześniej add + k × connect = k+1 kroków,
                # a undo zostawiało punkt z częścią krawędzi; wykryte testem suite_editing 2026-12-21)
                node = {"name": name, "position": position}
                if direction:
                    node["direction"] = direction
                self._mutate("waynet_import", data={"format": "zenbridge-waynet-1", "nodes": [node],
                                                    "edges": [{"a": name, "b": other} for other in neighbours]})
            else:
                self._mutate("add_waypoint", **params)
            return {"name": name, "connected_to": neighbours, "revision": self.revision}

    def set_waypoint(self, name, field, value):
        with self._lock:
            self._mutate("set_waypoint", name=name, field=field, value=value)
            return {"name": value if field == "name" else name, "revision": self.revision}

    def remove_waypoint(self, name):
        with self._lock:
            self._mutate("remove_waypoint", name=name, remove_edges=True)
            return {"name": name, "revision": self.revision}

    def connect_waypoints(self, a, b):
        with self._lock:
            self._mutate("connect_waypoints", a=a, b=b)
            return {"a": a, "b": b, "revision": self.revision}

    def disconnect_waypoints(self, a, b):
        with self._lock:
            self._mutate("disconnect_waypoints", a=a, b=b)
            return {"a": a, "b": b, "revision": self.revision}

    # ---------------------------------------------------------------- podgląd

    def _all_objects(self):
        out, offset = [], 0
        while True:
            page = self._read("find_vobs", limit=_PAGE, offset=offset)
            out.extend(page["objects"])
            if not page.get("has_more"):
                return out
            offset += _PAGE

    def refresh_preview(self, full=False):
        """Doprowadza podgląd do bieżącej rewizji: łatką w działającej grze, a gdy się nie da, pełnym wczytaniem."""
        with self._lock:
            self._require_world()
            started = time.perf_counter()
            sync = None
            reason = "zażądano pełnego wczytania" if full else None
            if not full:
                try:
                    sync = self._live_refresh()
                except livesync.NeedsReload as e:
                    reason = str(e)
            if sync is None:
                self._full_refresh()
                sync = {"mode": "full", "reason": reason, "npc": self._npc_last}
            sync["seconds"] = round(time.perf_counter() - started, 2)
            shown = {"engine_dialogs": [{"message": m, "count": n} for m, n in self.engine.dialogs.items()]} if getattr(self.engine, "dialogs", None) else {}
            return {"revision": self.revision, "sync": sync, "preview": self._preview_state(), **shown}

    def engine_load_check(self, path=None):
        """Wczytuje świat w osobnym uruchomieniu gry z włączonym dziennikiem silnika i zwraca jego błędy; zwykły podgląd ich nie widzi (E37)."""
        with self._lock:
            started, exported = time.perf_counter(), self._session_dir / "load-check.ZEN"
            self._session_dir.mkdir(parents=True, exist_ok=True)
            _remove(exported)
            if path is None:
                self._require_world()
                self._read("export_preview", output=str(exported))
            else:
                shutil.copyfile(self._source_path(path), exported)
            check = getattr(self.engine, "_check_installation", None)
            if check:
                check()  # poza Windows i bez kopii gry: czytelna odmowa, zanim cokolwiek się zmieni
            from .enginelog import EngineLog
            self.engine.stop()
            self._binding = self._preview_revision = None
            log, reason = EngineLog(), None
            self.engine.log, self.engine.dialogs, self.engine.dialogs_closed = log, {}, 0
            try:
                self.engine.open_world(exported, _retry=False)
                time.sleep(1.0)  # ostatnie wpisy dziennika
            except (EngineLost, ZbError) as e:
                reason = str(e)
            finally:
                self.engine.stop()
                self.engine.log = None
                log.close()
                _remove(exported)
            problems = [{"message": m, "count": n} for m, n in log.problems()]
            dialogs = [{"message": m, "count": n} for m, n in self.engine.dialogs.items()]
            self.engine.dialogs = {}
            return {"ok": reason is None and not problems and not dialogs, "loaded": reason is None, **({"reason": reason} if reason else {}), "engine_errors": problems, "dialogs": dialogs,
                    "log_lines": len(log.lines), "seconds": round(time.perf_counter() - started, 1), "next": "refresh_preview uruchomi podgląd ponownie"}

    def _live_refresh(self):
        if self._preview_revision is None or self._binding is None or self._preview_error is not None:
            raise livesync.NeedsReload("w silniku nie ma wczytanego podglądu tego świata")
        if not self.engine.running:
            raise livesync.NeedsReload("proces gry nie działa")
        if self._engine_dirty:
            raise livesync.NeedsReload("symulacja w silniku zmieniła stan świata")
        ids = self._history_tree.touched_between(self._preview_revision, self.revision)
        ops = livesync.plan(ids, self._binding, lambda i: self._read("get_object", id=i))
        if ops:
            try:
                results = self.engine.sync([op for _, op in ops])
            except EngineLost as e:
                self.engine.stop()
                raise livesync.NeedsReload(f"silnik przestał odpowiadać: {e}")
            except ZbError as e:
                raise livesync.NeedsReload(f"silnik odmówił łatki: {e.message}")
            for (obj_id, op), state in zip(ops, results):
                if op[0] == "D":
                    self._binding.remove(obj_id)
                    continue
                rotation, position = (op[6:15], op[15:18]) if op[0] == "M" else (op[3:12], op[12:15])
                expected_right = [rotation[0], rotation[3], rotation[6]]
                if not _close(state["position"], position, 0.5) or not _close(state["right"], expected_right, 0.01):
                    raise livesync.NeedsReload(f"silnik po łatce pokazuje obiekt {obj_id} inaczej niż dane świata")
                if op[0] == "M":
                    cls, name, visual = op[1], op[2], self._binding.lookup(obj_id)["engine"]["visual"]
                else:
                    cls, name, visual = "zCVob", op[1], op[2]
                self._binding.put(obj_id, EngineVob(cls, name, visual, tuple(state["position"]), tuple(state["right"]), tuple(state["up"])))
        self._preview_revision = self.revision
        return {"mode": "live" if ops else "none", "operations": len(ops)}

    def _full_refresh(self):
        exported = self._session_dir / "preview.ZEN"
        self._binding = None
        self._preview_revision = None
        self._preview_error = None
        last = None
        self.engine.dialogs = {}
        for _ in range(2):  # jedna ponowna próba z nowym procesem gry
            _remove(exported)
            self._read("export_preview", output=str(exported))
            try:
                self.engine.open_world(exported)
                if self._camera is None:
                    self._camera = self._default_camera()
                self.engine.set_camera(self._camera["position"], self._camera["target"])
                vobs = self.engine.vob_dump()
                break
            except EngineLost as e:
                last = str(e)
                self.engine.stop()
            except ZbError as e:
                self._preview_error = e.to_json()
                raise
        else:
            error = ZbError("engine_failed", "silnik nie wczytał podglądu, także po ponownym uruchomieniu gry", {"reason": last})
            self._preview_error = error.to_json()
            raise error
        _remove(exported)
        self._binding = Binding(self._all_objects(), vobs)
        self._preview_revision = self.revision
        self._engine_dirty = False
        self._npc_last = self._respawn_npcs()

    def _respawn_npcs(self):
        """G-11: NPC wstawione w grze znikają z nowo wczytanego świata; wstawiamy je ponownie w kolejności spawnu."""
        if not self._npc_spawns:
            return None
        restored, failed = [], []
        for spawn in self._npc_spawns:
            try:
                result = self._engine(self.engine.runtime, "npc_spawn", [spawn["instance"], spawn["waypoint"]])
                restored.append({"instance": spawn["instance"], "waypoint": spawn["waypoint"], "inserted": result.get("inserted") if isinstance(result, dict) else None})
            except ZbError as e:
                failed.append({"instance": spawn["instance"], "waypoint": spawn["waypoint"], "code": e.code})
        return {"expected": len(self._npc_spawns), "restored": len(restored), "failed": failed}

    def _default_camera(self):
        net = self._read("waynet_export")
        if net["nodes"]:
            # Węzeł o największej liczbie połączeń leży zwykle w gęsto zabudowanej części świata, a nie pod wodą.
            degree = {}
            for edge in net["edges"]:
                for end in (edge["a"], edge["b"]):
                    degree[end] = degree.get(end, 0) + 1
            hub = max(net["nodes"], key=lambda n: degree.get(n["name"], 0))
            x, y, z = hub["position"]
        else:
            first = self._read("find_vobs", limit=1)["objects"]
            x, y, z = first[0]["position"] if first else (0.0, 0.0, 0.0)
        return {"position": [x - 600.0, y + 450.0, z - 600.0], "target": [x, y, z]}

    def _require_preview(self):
        self._require_world()
        state = self._preview_state()["state"]
        if state in ("none", "failed"):
            raise ZbError("no_preview", "podgląd nie jest wczytany; wywołaj refresh_preview")
        if state == "engine_down":
            raise ZbError("engine_down", "proces gry nie działa; wywołaj refresh_preview, aby uruchomić go ponownie")

    def _engine(self, action, *args):
        try:
            return action(*args)
        except EngineLost as e:
            self.engine.stop()
            raise ZbError("engine_down", "silnik przestał odpowiadać; wywołaj refresh_preview, aby uruchomić go ponownie", {"reason": str(e)})

    def set_camera(self, position, target):
        with self._lock:
            self._require_preview()
            if math.dist(position, target) < 1e-3:
                raise ZbError("invalid_params", "punkt patrzenia musi różnić się od pozycji kamery")
            self._engine(self.engine.set_camera, position, target)
            self._camera = {"position": [float(v) for v in position], "target": [float(v) for v in target]}
            return {"camera": self._camera}

    def move_camera(self, forward=0.0, right=0.0, up=0.0, turn=0.0, tilt=0.0):
        """Ruch względem bieżącego widoku: najpierw obrót i pochylenie (stopnie), potem przesunięcie w nowym kierunku."""
        with self._lock:
            self._require_preview()
            px, py, pz = self._camera["position"]
            tx, ty, tz = self._camera["target"]
            dx, dy, dz = tx - px, ty - py, tz - pz
            flat = math.hypot(dx, dz)
            length = math.hypot(flat, dy)
            heading = math.atan2(dx, dz) + math.radians(turn)
            pitch = math.atan2(dy, flat) + math.radians(tilt)
            limit = math.radians(83.0)  # kamera patrząca pionowo nie ma określonego kierunku "naprzód"
            pitch = max(-limit, min(limit, pitch))
            fx, fz = math.sin(heading), math.cos(heading)
            px, py, pz = px + fx * forward + fz * right, py + up, pz + fz * forward - fx * right
            target = [px + fx * length * math.cos(pitch), py + length * math.sin(pitch), pz + fz * length * math.cos(pitch)]
            return self.set_camera([px, py, pz], target)

    def focus_object(self, id, distance=None, azimuth=45.0, elevation=25.0):
        with self._lock:
            obj = self.get_object(id)
            box = obj.get("bbox") or {}
            lo, hi = box.get("min"), box.get("max")
            if lo and hi and all(a <= b for a, b in zip(lo, hi)) and math.dist(lo, hi) > 1.0:
                target = [(a + b) / 2 for a, b in zip(lo, hi)]
                size = math.dist(lo, hi)
            else:
                target, size = list(obj["position"]), 200.0
            d = float(distance) if distance else max(300.0, size * 1.6)
            az, el = math.radians(azimuth), math.radians(elevation)
            position = [target[0] + d * math.cos(el) * math.sin(az), target[1] + d * math.sin(el), target[2] + d * math.cos(el) * math.cos(az)]
            return self.set_camera(position, target)

    def screenshot(self, name="view"):
        with self._lock:
            if not _NAME_RE.match(name or ""):
                raise ZbError("invalid_name", "nazwa zrzutu: litery, cyfry, _ i -, bez rozszerzenia i ścieżki", {"name": name})
            self._require_preview()
            png, width, height = self._engine(self.engine.screenshot)
            folder = Path(self.config.work_dir) / "screens"
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{name}.png"
            path.write_bytes(png)
            state = self._preview_state()
            return {"path": str(path), "width": width, "height": height, "world_revision": self.revision,
                    "preview_revision": state["revision"], "current": state["current"]}

    def engine_object(self, id):
        with self._lock:
            self._require_preview()
            if self._binding is None:
                raise ZbError("no_preview", "brak powiązania obiektów; wywołaj refresh_preview")
            return {**self._binding.lookup(id), "current": self._preview_state()["current"]}

    def engine_find(self, name):
        with self._lock:
            self._require_preview()
            if self._binding is None:
                raise ZbError("no_preview", "brak danych z silnika; wywołaj refresh_preview")
            found = [v.to_json() for v in self._binding.vobs if v is not None and v.name.upper() == name.upper()]
            return {"count": len(found), "objects": found[:100], "current": self._preview_state()["current"]}

    def engine_spawn_state(self):
        with self._lock:
            self._require_preview()
            state = self._engine(self.engine.spawn_state)
            return {"spawn": state, "current": self._preview_state()["current"]}

    def engine_live_find(self, name):
        # Odczyt żywego silnika (vob_dump na działającym świecie); nie odświeża podglądu i nie wczytuje świata.
        # Widzi też NPC zespawnowane w trakcie gry, których nie ma w migawce z refresh_preview.
        with self._lock:
            self._require_world()
            rows = self._engine(self.engine.vob_dump)
            found = [v.to_json() for v in rows if v is not None and v.name.upper() == name.upper()]
            return {"count": len(found), "objects": found[:100]}

    def engine_waypoint(self, name):
        with self._lock:
            self._require_preview()
            info = self._engine(self.engine.waypoint_info, name)
            return {"found": bool(info.get("found")), "position": info.get("pos"), "neighbours": sorted(info.get("neighbors", [])),
                    "current": self._preview_state()["current"]}

    # ------------------------------------- polecenia backendów w jednolitym API

    def backend_command(self, command, params):
        """Polecenie katalogu zenbridge-offline udostępnione pod własną nazwą; klasyfikacja w catalog.py."""
        with self._lock:
            self._require_world()
            params = dict(params)
            if command in catalog.EXPORT:
                for key in catalog.EXPORT[command]:
                    if params.get(key) is not None:
                        params[key] = str(self._export_path(params[key]))
                return self._read(command, **params)
            for key in ("game_dir", "path"):  # ścieżki względne liczą się od katalogu programu, tak samo jak w open_world
                if command in ("asset_mount_game", "asset_mount") and isinstance(params.get(key), str) and not Path(params[key]).is_absolute():
                    params[key] = str(self.config.root / params[key])
            if command == "list_classes":
                return self._list_classes(params)
            if command in catalog.READ or (command == "suggest_waypoints" and not params.get("apply")):
                return self._read(command, **params)
            if command in catalog.STATE:
                result = self._call_changing(command, params)
                self._log.append((command, params), revision=False)
                return result
            assert command in catalog.MUTATE, command
            before = self._change_count()
            result = self._call_changing(command, params)
            if params.get("dry_run") or self._change_count() == before:
                return {**result, "revision": self.revision, "changed": False}
            self._log.append((command, params))
            self._advance(livesync.touched_by(command, params, result))
            if command in catalog.MESH_EDITS:
                self._geometry_of[self.revision] = self.revision
            return {**result, "revision": self.revision, "changed": True}

    def list_classes(self, name=None):
        """Klasy VOb możliwe do utworzenia (bez name) albo właściwości jednej klasy."""
        with self._lock:
            return self._list_classes({} if name is None else {"name": name})

    def _list_classes(self, params):
        """list_classes backendu z wartościami początkowymi, jakie nada add_object (domyślne wartości silnika zamiast zer)."""
        result = self._read("list_classes", **params)
        name = result.get("name")
        if name:
            defaults, _ = engine_defaults.with_defaults(name, {})
            for prop in result["properties"]:
                labels = engine_defaults.ENUM_LABELS.get((prop.get("declared_in"), prop["name"]))
                if labels:
                    prop["values"] = {str(k): v for k, v in labels.items()}
                if prop["name"] in defaults:
                    prop["initial"] = defaults[prop["name"]]
                    prop["engine_default"] = True
        return result

    def _change_count(self):
        return len(self._read("changes")["changes"])

    def _export_path(self, name):
        root = (Path(self.config.work_dir) / "exports").resolve()
        path = Path(str(name))
        if path.is_absolute() or path.drive or ".." in path.parts or ":" in str(name):
            raise ZbError("invalid_path", "pliki wyjściowe powstają w katalogu exports; podaj ścieżkę względną bez ..", {"path": str(name)})
        target = (root / path).resolve()
        if target != root and root not in target.parents:
            raise ZbError("invalid_path", "ścieżka wyjściowa wychodzi poza katalog exports", {"path": str(name)})
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    def _source_path(self, path):
        source = Path(path)
        if not source.is_absolute():
            source = self.config.root / source
        if not source.is_file():
            raise ZbError("file_not_found", "plik świata nie istnieje", {"path": str(source)})
        return source

    def compare_with(self, path, include_waynet=True):
        """Zestaw zmian między podanym światem (baza) a bieżącą rewizją."""
        with self._lock:
            self._require_world()
            source = self._source_path(path)
            other = self._read_session_free("open_world", path=str(source))["session"]
            try:
                return self.offline.call("changeset_create", base_session=other, target_session=self._session, include_waynet=bool(include_waynet))
            finally:
                self.offline.call("close_world", session=other)

    def _read_session_free(self, command, **params):
        try:
            return self.offline.call(command, **params)
        except BackendLost as e:
            self._recover(str(e))
            return self.offline.call(command, **params)

    def _copy_from(self, path, ids, offset, parent_id):
        other = self.offline.call("open_world", path=path)["session"]
        try:
            params = {"source_session": other, "ids": ids}
            if offset is not None:
                params["offset"] = offset
            if parent_id is not None:
                params["parent_id"] = parent_id
            return self.offline.call("copy_objects", session=self._session, **params)
        finally:
            self.offline.call("close_world", session=other)

    def copy_from_world(self, path, ids, offset=None, parent_id=None):
        """Kopiuje obiekty (z poddrzewami) z innego pliku świata do bieżącego. Jedna rewizja."""
        with self._lock:
            self._require_world()
            params = {"path": str(self._source_path(path)), "ids": list(ids), "offset": offset, "parent_id": parent_id}
            try:
                result = self._copy_from(**params)
            except BackendLost as e:
                self._recover(str(e))
                raise ZbError("backend_recovered", "backend offline uległ awarii i został odtworzony; polecenie nie zostało wykonane",
                              {"command": "copy_from_world", "revision": self.revision})
            self._log.append(("__copy_from_world__", params))
            self._advance(None)
            return {**result, "revision": self.revision}

    def engine_command(self, command, params):
        """Polecenie symulacji w silniku (catalog.ENGINE)."""
        with self._lock:
            self._require_preview()
            plugin_command, _, spec, simulates = catalog.ENGINE[command]
            if command == "engine_world_time":
                args = ["on" if params["frozen"] else "off"]
            elif command == "engine_fog":
                args = ["on" if params["enabled"] else "off"]
            elif command == "engine_vegetation":
                percent = params.get("percent", 100)
                if not 0 <= percent <= 100:
                    raise ZbError("invalid_params", "percent: 0..100", {"percent": percent})
                patterns = params.get("visuals") or list(catalog.VEGETATION)
                if any(not isinstance(p, str) or len(p.strip()) < 3 or not p.isprintable() for p in patterns):
                    raise ZbError("invalid_params", "visuals: teksty o długości co najmniej 3 znaków", {"visuals": patterns})
                args = [1] if params["visible"] else [0, int(percent), self.engine.write_list("zenbridge-visuals.txt", patterns)]
            elif command == "engine_class_visibility":
                classes = str(params["classes"])
                if not re.fullmatch(r"[A-Za-z0-9_]+(,[A-Za-z0-9_]+)*", classes) or len(classes) > 400:
                    raise ZbError("invalid_params", "classes: nazwy klas silnika (litery, cyfry, _) po przecinku")
                args = [classes, 1 if params["visible"] else 0]
            elif command == "engine_rain_hold":
                weight = float(params["weight"])
                if not 0.0 <= weight <= 1.0:
                    raise ZbError("invalid_params", "weight: intensywność deszczu 0..1")
                args = [round(weight, 3)]
            elif command == "engine_hero_walk":
                args = [*(round(float(v), 2) for v in params["position"]), *(["turn"] if params.get("turn_first") else [])]
            elif command == "engine_hero_use":
                state = params.get("state", 1)
                if not -1 <= state <= 20:
                    raise ZbError("invalid_params", "state: -1..20", {"state": state})
                args = [*(round(float(v), 2) for v in params["position"]), state]
            elif command == "engine_hero_press":
                if params["key"] not in ("left", "right", "up", "down", "action"):
                    raise ZbError("invalid_params", "key: left, right, up, down albo action", {"key": params["key"]})
                args = [params["key"]]
            elif command == "engine_hero_talent":
                if not (1 <= params["talent"] <= 21 and 0 <= params["level"] <= 3):
                    raise ZbError("invalid_params", "talent: 1..21, level: 0..3")
                args = [params["talent"], params["level"]]
            elif command in ("engine_game_save", "engine_game_load"):
                slot = params["slot"]
                if not 1 <= slot <= 20:
                    raise ZbError("invalid_params", "slot: 1..20", {"slot": slot})
                exists = (Path(self.config.game_dir) / "saves" / f"savegame{slot}").exists()
                if command == "engine_game_load" and not exists:
                    raise ZbError("savegame_not_found", "w tym slocie nie ma zapisu", {"slot": slot})
                if command == "engine_game_save" and exists and not params.get("overwrite"):
                    raise ZbError("savegame_exists", "slot jest zajęty; wybierz inny albo podaj overwrite=true", {"slot": slot})
                args = [slot]
            elif command == "engine_rain_hold_off":
                args = ["off"]
            elif command == "engine_pfx_preview":
                name = params["name"]
                if not name or any(ch.isspace() for ch in name):
                    raise ZbError("invalid_params", "name: nazwa instancji PFX bez spacji")
                args = [name, *(round(float(v), 2) for v in params["position"]), catalog.pfx_override_text(params.get("overrides"))]
            else:
                args = []
                for key in spec:
                    value = params[key]
                    args.extend(round(float(v), 2) for v in value) if key == "position" else args.append(value)
            result = self._engine(self.engine.runtime, plugin_command, args)
            if simulates:
                self._engine_dirty = True
            if command == "engine_game_load":  # silnik utworzył wszystkie obiekty od nowa, więc powiązania z podglądem są nieważne
                self._npc_spawns = []
                self._invalidate_preview()
            if command == "engine_npc_spawn" and isinstance(result, dict) and result.get("inserted") == 1:
                self._npc_spawns.append({"instance": params["instance"], "waypoint": params["waypoint"], "name": result.get("name")})
            if command == "engine_world_time" and isinstance(result, dict):
                result = {**result, "frozen": bool(params["frozen"])}  # pole "on" wtyczki znaczy "zegar zatrzymany"; to samo mówi frozen
            return result

    def set_resolution(self, width, height):
        """Zmienia rozdzielczość klatek z silnika. Wymaga ponownego uruchomienia gry przy następnym refresh_preview."""
        with self._lock:
            if not (320 <= width <= 4096 and 240 <= height <= 4096):
                raise ZbError("invalid_params", "rozdzielczość: szerokość 320..4096, wysokość 240..4096")
            self.engine.stop()
            self.engine.resolution = (int(width), int(height))
            self._preview_revision = None
            self._preview_error = None
            self._binding = None
            self.__dict__.pop("_model_bounds_cache", None)
            return {"width": int(width), "height": int(height), "next": "wywołaj refresh_preview"}

    # --------------------------------------------------------------- zamknięcie

    def shutdown(self):
        with self._lock:
            if self._session is not None and self.revision != self._saved_revision:
                self._log.path = None  # niezapisane zmiany: dziennik zostaje na dysku, a następny program zaproponuje recover_session
                self._geometry_files = []  # razem z siatkami i zestawami zmian, na które dziennik wskazuje
            self._close_session()
            self.offline.stop()
            self.engine.stop()
            _remove(self._session_dir / "preview.ZEN")
            return {"stopped": True}


def _close(a, b, tolerance):
    return all(abs(x - y) <= tolerance for x, y in zip(a, b))


def _same_fields(a, b):
    """Równość drzewa JSON z tolerancją zapisu ASCII (liczby mają tam ok. 6 cyfr znaczących)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same_fields(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same_fields(x, y) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return a == b
    return math.isclose(a, b, rel_tol=1e-5, abs_tol=1e-3)


def _remove(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
