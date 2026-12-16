"""Sesja ZenBridge: jeden otwarty świat, historia rewizji i podgląd w silniku.

To jedyne miejsce, które wie o dwóch backendach. Świat jest edytowany w zenbridge-offline, a silnik pokazuje wyeksportowaną
kopię bieżącej rewizji. Każda zmiana danych ma numer rewizji; cofnięcie wraca do numeru sprzed zmiany, dzięki czemu
`preview.current` mówi prawdę także po undo.
"""
import math
import os
import re
import shutil
import threading
from pathlib import Path

from .binding import Binding
from .errors import BackendLost, EngineLost, ZbError

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_PAGE = 1000


class Core:
    def __init__(self, config, offline, engine):
        self.config = config
        self.offline = offline
        self.engine = engine
        self._lock = threading.RLock()
        self._session_dir = Path(config.work_dir) / "session"
        self._saves_dir = Path(config.work_dir) / "saves"
        self._reset_world()
        self._next_revision = 1
        self.recoveries = 0

    def _reset_world(self):
        self._session = None          # identyfikator sesji backendu offline
        self._source = None           # plik wskazany przez agenta
        self._base = None             # kopia, z której backend odtwarza sesję
        self._log = []                # polecenia od wczytania _base, do odtworzenia po awarii
        self._revisions = []          # historia numerów rewizji; _revisions[_cursor] jest bieżąca
        self._cursor = 0
        self._saved_revision = None
        self._preview_revision = None
        self._preview_error = None
        self._binding = None
        self._camera = None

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
        return out

    def status(self):
        with self._lock:
            world = None
            if self._session is not None:
                world = {"source": str(self._source), "revision": self.revision,
                         "unsaved_changes": self.revision != self._saved_revision,
                         "can_undo": self._cursor > 0, "can_redo": self._cursor < len(self._revisions) - 1}
            return {"world": world, "preview": self._preview_state(), "camera": self._camera,
                    "backends": {"offline": "running" if self.offline.running else "stopped",
                                 "engine": "running" if self.engine.running else "stopped",
                                 "offline_pid": self.offline.pid, "engine_pid": self.engine.pid,
                                 "engine_starts": self.engine.starts},
                    "recoveries": self.recoveries}

    # ------------------------------------------- wywołania backendu offline

    def _read(self, command, **params):
        """Zapytanie bez skutków ubocznych: po awarii backendu sesja jest odtwarzana i zapytanie powtarzane raz."""
        self._require_world()
        try:
            return self.offline.call(command, session=self._session, **params)
        except BackendLost as e:
            self._recover(str(e))
            return self.offline.call(command, session=self._session, **params)

    def _mutate(self, command, **params):
        self._require_world()
        try:
            result = self.offline.call(command, session=self._session, **params)
        except BackendLost as e:
            self._recover(str(e))
            raise ZbError("backend_recovered",
                          "backend offline uległ awarii i został odtworzony do stanu sprzed tego polecenia; polecenie nie zostało wykonane",
                          {"command": command, "revision": self.revision})
        self._log.append((command, params))
        del self._revisions[self._cursor + 1:]
        self._revisions.append(self._new_revision())
        self._cursor += 1
        return result

    def _new_revision(self):
        value = self._next_revision
        self._next_revision += 1
        return value

    def _recover(self, reason):
        self.offline.kill()
        self.offline.start()
        try:
            self._session = self.offline.call("open_world", path=str(self._base))["session"]
            self.offline.call("begin_edit", session=self._session)
            for command, params in self._log:
                self.offline.call(command, session=self._session, **params)
        except (BackendLost, ZbError) as e:
            self._session = None
            raise ZbError("recovery_failed", "backend offline uległ awarii, a sesji nie udało się odtworzyć; otwórz świat ponownie",
                          {"reason": reason, "recovery_error": str(e)})
        self.recoveries += 1

    # ------------------------------------------------------- świat i historia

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
                summary = self.offline.call("open_world", path=str(base))
            except BackendLost as e:
                raise ZbError("open_failed", "backend offline nie otworzył świata", {"reason": str(e)})
            self._session = summary["session"]
            self.offline.call("begin_edit", session=self._session)
            self._source, self._base = source, base
            self._revisions = [self._new_revision()]
            self._cursor = 0
            self._saved_revision = self.revision
            return {"revision": self.revision, "objects": summary.get("vob_count"), "waypoints": summary.get("waypoints"),
                    "source": str(source)}

    def _close_session(self):
        session = self._session
        self._reset_world()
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
            return {"revision": self.revision}

    def redo(self):
        with self._lock:
            self._require_world()
            if self._cursor >= len(self._revisions) - 1:
                raise ZbError("nothing_to_redo", "nie ma czego ponowić")
            self._history("redo")
            self._cursor += 1
            return {"revision": self.revision}

    def _history(self, command):
        try:
            self.offline.call(command, session=self._session)
        except BackendLost as e:
            self._recover(str(e))
            raise ZbError("backend_recovered", "backend offline uległ awarii i został odtworzony; polecenie nie zostało wykonane",
                          {"command": command, "revision": self.revision})
        self._log.append((command, {}))

    def save_world(self, name):
        with self._lock:
            self._require_world()
            if not _NAME_RE.match(name or ""):
                raise ZbError("invalid_name", "nazwa zapisu: litery, cyfry, _ i -, bez rozszerzenia i ścieżki", {"name": name})
            self._saves_dir.mkdir(parents=True, exist_ok=True)
            output = self._saves_dir / f"{name}.ZEN"
            if output.exists():
                raise ZbError("output_exists", "zapis o tej nazwie już istnieje; wybierz inną nazwę", {"path": str(output)})
            try:
                self.offline.call("commit_edit", session=self._session)
            except BackendLost as e:
                self._recover(str(e))
                raise ZbError("backend_recovered", "backend offline uległ awarii przed zapisem i został odtworzony; powtórz zapis")
            # Od tego miejsca historia undo backendu jest pusta, niezależnie od wyniku zapisu.
            self._revisions = [self.revision]
            self._cursor = 0
            self._log.append(("commit_edit", {}))
            try:
                result = self.offline.call("save_experimental", session=self._session, output=str(output), enabled=True,
                                           format="binsafe", backup_dir=str(Path(self.config.work_dir) / "backups"))
            except BackendLost as e:
                self.offline.kill()
                self.offline.start()
                self._log.pop()
                self._recover(str(e))
                raise ZbError("save_failed", "backend offline uległ awarii podczas zapisu; stan świata został odtworzony, plik nie jest zapisany")
            except ZbError:
                self.offline.call("begin_edit", session=self._session)
                self._log.append(("begin_edit", {}))
                raise
            self.offline.call("begin_edit", session=self._session)
            self._log.append(("begin_edit", {}))
            self._saved_revision = self.revision
            verification = result.get("verification", {})
            return {"path": str(output), "revision": self.revision, "verified": verification.get("differences") == 0,
                    "verification": verification}

    # ---------------------------------------------------------------- obiekty

    def find_objects(self, name_contains=None, type=None, visual_contains=None, limit=100, offset=0):
        with self._lock:
            params = {"limit": limit, "offset": offset}
            for key, value in (("name_contains", name_contains), ("type", type), ("visual_contains", visual_contains)):
                if value:
                    params[key] = value
            return self._read("find_vobs", **params)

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

    def add_object(self, type, name, position, visual=None, parent_id=None, properties=None):
        with self._lock:
            params = {"type": type, "name": name, "position": position}
            for key, value in (("visual", visual), ("parent_id", parent_id), ("properties", properties)):
                if value:
                    params[key] = value
            result = self._mutate("add_object", **params)
            return {"id": result["id"], "object": result.get("object"), "revision": self.revision,
                    "warnings": result.get("warnings", [])}

    def move_object(self, id, position, relative=False, with_children=False):
        with self._lock:
            result = self._mutate("move_object", id=id, position=position, relative=bool(relative), with_children=bool(with_children))
            return {**result, "revision": self.revision}

    def rotate_object(self, id, axis, degrees):
        with self._lock:
            result = self._mutate("rotate_object", id=id, axis=axis, degrees=degrees)
            return {**result, "revision": self.revision}

    def delete_object(self, id, recursive=False):
        with self._lock:
            result = self._mutate("remove_object", id=id, recursive=bool(recursive))
            return {**result, "revision": self.revision}

    def set_property(self, id, field, value):
        with self._lock:
            result = self._mutate("set_property", id=id, field=field, value=value)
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

    def add_waypoint(self, name, position, direction=None):
        with self._lock:
            params = {"name": name, "position": position}
            if direction:
                params["direction"] = direction
            self._mutate("add_waypoint", **params)
            return {"name": name, "revision": self.revision}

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

    def refresh_preview(self):
        with self._lock:
            self._require_world()
            exported = self._session_dir / "preview.ZEN"
            self._binding = None
            self._preview_revision = None
            self._preview_error = None
            last = None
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
            return {"revision": self.revision, "preview": self._preview_state()}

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

    def pick(self, x, y):
        with self._lock:
            self._require_preview()
            hit = self._engine(self.engine.pick, x, y)
            out = {"hit": bool(hit.get("hit")), "point": hit.get("point"), "id": None,
                   "engine": None, "current": self._preview_state()["current"]}
            if hit.get("vob_class"):
                out["engine"] = {"class": hit["vob_class"], "name": hit.get("vob", ""), "position": hit.get("vob_pos")}
                if self._binding is not None:
                    out["id"] = self._binding.resolve_hit(hit["vob_class"], hit.get("vob", ""), hit.get("vob_pos") or (0, 0, 0))
            return out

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
            found = [v.to_json() for v in self._binding.vobs if v.name.upper() == name.upper()]
            return {"count": len(found), "objects": found[:100], "current": self._preview_state()["current"]}

    def engine_waypoint(self, name):
        with self._lock:
            self._require_preview()
            info = self._engine(self.engine.waypoint_info, name)
            return {"found": bool(info.get("found")), "position": info.get("pos"), "neighbours": sorted(info.get("neighbors", [])),
                    "current": self._preview_state()["current"]}

    # --------------------------------------------------------------- zamknięcie

    def shutdown(self):
        with self._lock:
            self._close_session()
            self.offline.stop()
            self.engine.stop()
            _remove(self._session_dir / "preview.ZEN")
            return {"stopped": True}


def _remove(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
