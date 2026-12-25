"""Narzędzia edycji odpowiadające zakładkom Spacera: kamery, movery, triggery, scalanie światów, lista zasobów, adnotacje na klatce.

Klasa domieszkowa Core: korzysta z jego blokady, backendów i rewizji. Każde polecenie zmieniające świat to jedna rewizja.
"""
import math
import re
import shutil
from pathlib import Path

from . import annotate, campath, geometry, lightnote, mods, spatial, vobcatalog
from .errors import BackendLost, ZbError

# Obiekty, których w świecie może być tylko jeden (reguły STARTPOINT, FOG_ZONES, VOB_ZONES, MUSIC_ZONES ze Spacera).
SINGLETONS = ("zCVobStartpoint", "zCZoneZFogDefault", "zCZoneVobFarPlaneDefault", "oCZoneMusicDefault")
TRIGGER_CLASSES = ("zCTrigger", "oCTouchDamage", "zCTriggerUntouch")
ACTORS = {"pc": "respond_to_pc", "npc": "respond_to_npc", "object": "respond_to_object"}


def _finite(value, label, low=None, high=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or (low is not None and value < low) or (high is not None and value > high):
        raise ZbError("invalid_params", f"{label}: liczba" + (f" od {low}" if low is not None else "") + (f" do {high}" if high is not None else ""), {label: value})
    return float(value)


class EditingTools:
    # ------------------------------------------------------------- pomocnicze

    def _atomic(self, commands):
        """Kilka poleceń backendu jako jedna rewizja i jeden krok undo; błąd któregokolwiek cofa wszystkie."""
        result = self._call_changing("batch", {"commands": commands, "atomic": True, "single_undo": True})
        failed = result.get("failed_index")
        if failed is not None:
            error = result["results"][failed]["error"]
            raise ZbError(error["code"], error["message"], {**error.get("details", {}), "command": commands[failed]["command"]})
        self._log.append(("batch", {"commands": commands, "atomic": True, "single_undo": True}))
        self._advance(None)
        return [r["result"] for r in result["results"]]

    def _find_all(self, **query):
        """Wszystkie obiekty spełniające zapytanie (bez stronicowania)."""
        found, offset = [], 0
        while True:
            page = self._read("query_objects", query=query, limit=1000, offset=offset)
            found.extend(page["objects"])
            offset += page["returned"]
            if not page["has_more"]:
                return found

    # ----------------------------------------------------------------- kamery

    def _camera_object(self, id):
        obj = self._read("get_object", id=id)
        if obj.get("type") != "zCCSCamera":
            raise ZbError("not_a_camera", "obiekt nie jest kamerą fabularną (zCCSCamera)", {"id": id})
        return obj

    def _camera_point(self, obj, time):
        """Kamera w chwili `time`: pozycja, punkt celu, kierunek patrzenia, FOV i przechył."""
        keys, targets = obj["properties"]["position_frames"], obj["properties"]["target_frames"]
        position = campath.sample(keys, time)
        out = {"time": round(time, 4), "position": [round(v, 3) for v in position]}
        if targets:
            target = campath.sample(targets, time)
            out["target"] = [round(v, 3) for v in target]
        else:  # bez klatek celu kamera patrzy tak, jak obrócona jest najbliższa wcześniejsza klatka
            at = [k for k in keys if k["time"] <= time] or keys[:1]
            r = at[-1]["rotation"]
            out["target"] = [round(p + 1000.0 * a, 3) for p, a in zip(position, r[6:9])]
        out["fov_scale"] = round(campath.sample(keys, time, "fov_scale", "motion_type_fov"), 4)
        out["roll_angle"] = round(campath.sample(keys, time, "roll_angle", "motion_type_roll"), 4)
        return out

    def camera_path(self, id, samples=25, check_collisions=True):
        """Tor kamery fabularnej: próbki między klatkami, długość, prędkość i miejsca, w których kamera przechodzi przez geometrię."""
        with self._lock:
            obj = self._camera_object(id)
            keys, targets = obj["properties"]["position_frames"], obj["properties"]["target_frames"]
            if not keys:
                raise ZbError("no_frames", "kamera nie ma klatek pozycji; dodaj je przez camera_add_frame albo camera_frame_from_view", {"id": id})
            samples = int(_finite(samples, "samples", 2, 500))
            warnings = []
            for label, frames in (("position_frames", keys), ("target_frames", targets)):
                if not campath.times_are_ordered(frames):
                    warnings.append(f"{label}: czasy klatek nie rosną; użyj camera_retime")
                if any(int(f.get("motion_type", 0)) in campath.APPROXIMATE for f in frames):
                    warnings.append(f"{label}: typy ruchu slow i fast są liczone jak zwykły splajn, więc prędkość w grze będzie inna")
            start, end = keys[0]["time"], max(keys[-1]["time"], targets[-1]["time"] if targets else keys[-1]["time"])
            points = [self._camera_point(obj, start + (end - start) * i / (samples - 1)) for i in range(samples)] if end > start else [self._camera_point(obj, start)]
            blocked = []
            if check_collisions:
                for a, b in zip(points, points[1:]):
                    distance = math.dist(a["position"], b["position"])
                    if distance < 0.01:
                        continue
                    hit = self._read("raycast", origin=a["position"], direction=[(q - p) / distance for p, q in zip(a["position"], b["position"])], max_distance=distance)
                    if hit.get("hit"):
                        blocked.append({"from_time": a["time"], "to_time": b["time"], "point": hit["point"], "material": hit.get("material")})
            length = campath.length_until(keys)[-1]
            return {"id": id, "name": obj["name"], "position_keys": len(keys), "target_keys": len(targets), "start": start, "end": end,
                    "length": round(length, 1), "average_speed": round(length / (end - start), 1) if end > start else None,
                    "samples": points, "passes_through_geometry": blocked, "warnings": warnings}

    def camera_set_frame(self, id, index, changes, target=False):
        """Zmienia pola jednej klatki kamery (position, time, roll_angle, fov_scale, motion_type, tension, bias, continuity...)."""
        with self._lock:
            field = "target_frames" if target else "position_frames"
            frames = self._camera_object(id)["properties"][field]
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(frames):
                raise ZbError("invalid_params", "index: istniejąca klatka", {"index": index, "count": len(frames)})
            if not isinstance(changes, dict) or not changes or set(changes) - set(frames[index]):
                raise ZbError("invalid_params", "changes: niepusty obiekt z polami klatki", {"unknown": sorted(set(changes or {}) - set(frames[index])), "fields": sorted(frames[index])})
            updated = [dict(f) for f in frames]
            updated[index].update(changes)
            if set(changes) & {"position", "rotation"}:
                updated[index].pop("original_pose", None)  # backend wyznaczy ją z nowej pozycji i obrotu
            if not campath.times_are_ordered(updated):
                raise ZbError("invalid_params", "czasy kolejnych klatek muszą rosnąć", {"times": [f["time"] for f in updated]})
            self._mutate("set_property", id=id, field=field, value=updated)
            return {"id": id, "target": bool(target), "index": index, "frame": self._camera_object(id)["properties"][field][index], "revision": self.revision}

    def camera_retime(self, id, total_time, mode="scale"):
        """Nowe czasy klatek pozycji i celu oraz długość ujęcia (total_time). Jedna rewizja."""
        with self._lock:
            total_time = _finite(total_time, "total_time", 0.01, 36000)
            props = self._camera_object(id)["properties"]
            commands = []
            for field in ("position_frames", "target_frames"):
                frames = props[field]
                if not frames:
                    continue
                try:
                    times = campath.retimed(frames, total_time, mode)
                except ValueError as e:
                    raise ZbError("invalid_params", f"{field}: {e}")
                commands.append((field, [{**f, "time": t} for f, t in zip(frames, times)]))
            if not commands:
                raise ZbError("no_frames", "kamera nie ma klatek", {"id": id})
            commands.append(("total_duration", total_time))
            self._atomic([{"command": "set_property", "params": {"id": id, "field": f, "value": v}} for f, v in commands])
            after = self._camera_object(id)["properties"]
            return {"id": id, "mode": mode, "total_time": after["total_duration"], "position_times": [round(f["time"], 4) for f in after["position_frames"]],
                    "target_times": [round(f["time"], 4) for f in after["target_frames"]], "revision": self.revision}

    def camera_view(self, id, time=None, key=None):
        """Ustawia kamerę podglądu tam, gdzie kamera fabularna jest w danej chwili albo na danej klatce."""
        with self._lock:
            if (time is None) == (key is None):
                raise ZbError("invalid_params", "podaj time (sekundy) albo key (numer klatki)")
            obj = self._camera_object(id)
            keys = obj["properties"]["position_frames"]
            if key is not None:
                if isinstance(key, bool) or not isinstance(key, int) or not 0 <= key < len(keys):
                    raise ZbError("invalid_params", "key: istniejąca klatka", {"key": key, "count": len(keys)})
                time = keys[key]["time"]
            if not keys:
                raise ZbError("no_frames", "kamera nie ma klatek pozycji", {"id": id})
            point = self._camera_point(obj, _finite(time, "time"))
            return {**self.set_camera(point["position"], point["target"]), "shown": point}

    # ----------------------------------------------------------------- movery

    def mover_edit_key(self, id, op, index=None, rotation=None, position=None):
        """Klucze movera z jego bieżącego położenia (przyciski zakładki Triggers w Spacerze): insert_after, insert_before, overwrite, clear."""
        with self._lock:
            obj = self._read("get_object", id=id)
            if obj.get("type") != "zCMover":
                raise ZbError("not_a_mover", "obiekt nie jest moverem (zCMover)", {"id": id})
            keys = [dict(k) for k in obj["properties"]["keyframes"]]
            pose = {"position": [float(v) for v in (position or obj["position"])], "rotation": [float(v) for v in rotation] if rotation else spatial.quaternion(obj["rotation"])}
            if op == "clear":
                removed, keys = len(keys), []
                self._mutate("set_property", id=id, field="keyframes", value=keys)
                return {"id": id, "removed": removed, "keyframes": [], "count": 0, "revision": self.revision}
            if op not in ("insert_after", "insert_before", "overwrite"):
                raise ZbError("invalid_params", "op: insert_after, insert_before, overwrite albo clear", {"op": op})
            if keys and (isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(keys)):
                raise ZbError("invalid_params", "index: istniejąca klatka", {"index": index, "count": len(keys)})
            if not keys:
                keys, at = [pose], 0
            elif op == "overwrite":
                keys[index], at = pose, index
            else:
                at = index + (op == "insert_after")
                keys.insert(at, pose)
            self._mutate("set_property", id=id, field="keyframes", value=keys)
            return {"id": id, "index": at, "keyframes": keys, "count": len(keys), "revision": self.revision}

    # --------------------------------------------------------------- triggery

    def trigger_volume(self, id, center=None, size=None, around=None, margin=0.0):
        """Ustawia bryłę triggera albo strefy: środek i rozmiar, albo otoczenie wskazanych obiektów z marginesem."""
        with self._lock:
            margin = _finite(margin, "margin", 0, 1e6)
            obj = self._read("get_object", id=id)
            if (around is None) == (size is None):
                raise ZbError("invalid_params", "podaj size [x,y,z] (opcjonalnie center) albo around: identyfikatory obiektów")
            if around is not None:
                if not around:
                    raise ZbError("invalid_params", "around nie może być puste")
                boxes = [self._read("get_object", id=i)["bbox"] for i in around]
                lo = [min(b["min"][k] for b in boxes) - margin for k in range(3)]
                hi = [max(b["max"][k] for b in boxes) + margin for k in range(3)]
            else:
                middle = [_finite(v, "center") for v in (center or obj["position"])]
                half = [_finite(v, "size", 0.1, 1e6) / 2 + margin for v in size]
                lo, hi = [c - h for c, h in zip(middle, half)], [c + h for c, h in zip(middle, half)]
            commands = [{"command": "set_property", "params": {"id": id, "field": "bbox", "value": {"min": lo, "max": hi}}}]
            touch = obj["properties"].get("react_to_on_touch") and not obj["cd_dynamic"]
            if touch:  # silnik sprawdza dotyk tylko w obiektach z kolizją dynamiczną; tak ma każdy oryginalny trigger z bryłą
                commands.append({"command": "set_property", "params": {"id": id, "field": "cd_dynamic", "value": True}})
            self._atomic(commands)
            return {"id": id, "bbox": self._read("get_object", id=id)["bbox"], "cd_dynamic_enabled": bool(touch), "revision": self.revision}

    def trigger_test(self, position, actor="pc", radius=40.0, height=180.0):
        """Które triggery zareagują na postać albo obiekt w danym miejscu i dlaczego pozostałe nie (na danych świata, bez gry)."""
        with self._lock:
            if actor not in ACTORS:
                raise ZbError("invalid_params", "actor: pc, npc albo object", {"actor": actor})
            x, y, z = (_finite(v, "position") for v in position)
            radius, height = _finite(radius, "radius", 0, 1e5), _finite(height, "height", 0, 1e5)
            near = self._read("find_in_box", min=[x - radius, y, z - radius], max=[x + radius, y + height, z + radius], intersect=True, limit=1000)["objects"]
            results = []
            for entry in near:
                obj = self._read("get_object", id=entry["id"])
                props = obj["properties"]
                if "target" not in props and obj["type"] not in TRIGGER_CLASSES:
                    continue
                if obj["type"] in ("zCMessageFilter", "zCCodeMaster", "zCMoverController") or obj["type"].startswith("oCMob"):
                    continue  # reagują na komunikaty innych obiektów, a nie na dotyk
                reasons = []
                if props.get("start_enabled") is False:
                    reasons.append("start_enabled=false: trzeba go najpierw włączyć")
                if props.get("react_to_on_touch") is False:
                    reasons.append("react_to_on_touch=false: nie reaguje na dotyk")
                elif not obj["cd_dynamic"]:
                    reasons.append("cd_dynamic=false: silnik nie sprawdza dotyku bez kolizji dynamicznej")
                if props.get(ACTORS[actor]) is False:
                    reasons.append(f"{ACTORS[actor]}=false")
                if props.get("max_activation_count") == 0:
                    reasons.append("max_activation_count=0")
                only = props.get("vob_target")
                if only:
                    reasons.append(f"vob_target={only}: tylko obiekt o tej nazwie")
                target = props.get("target")
                results.append({"id": obj["id"], "name": obj["name"], "type": obj["type"], "reacts": not reasons, "reasons": reasons, "target": target,
                                "target_objects": self._named(target) if target else []})
            return {"position": [x, y, z], "actor": actor, "triggers": results, "reacting": sum(r["reacts"] for r in results)}

    def _named(self, name):
        return [{"id": o["id"], "type": o["type"]} for o in self._find_all(where=[{"field": "name", "op": "==", "value": name}])] if name else []

    def trigger_chain(self, id, limit=100):
        """Kolejność zdarzeń po wyzwoleniu obiektu: cele, opóźnienia, brakujące nazwy i pętle."""
        with self._lock:
            limit = int(_finite(limit, "limit", 1, 1000))
            queue, steps, missing, loops, seen = [(0.0, id, None)], [], [], [], {}
            while queue and len(steps) < limit:
                queue.sort(key=lambda q: q[0])
                time, current, source = queue.pop(0)
                obj = self._read("get_object", id=current)
                step = {"time": round(time, 3), "id": current, "name": obj["name"], "type": obj["type"], "triggered_by": source}
                steps.append(step)
                if current in seen:
                    loops.append({"id": current, "name": obj["name"], "first_time": seen[current], "again_at": round(time, 3)})
                    continue
                seen[current] = round(time, 3)
                props = obj["properties"]
                wait = float(props.get("fire_delay_sec") or 0.0)
                outgoing = [(props.get("target"), 0.0)] if props.get("target") else []
                if obj["type"] == "zCTriggerList":
                    outgoing = [(t["name"], float(t.get("delay", 0.0))) for t in props.get("targets", []) if t.get("name")]
                    step["list_mode"] = props.get("mode")
                    if props.get("mode") not in (0, None):
                        step["note"] = "lista wyzwala po jednym celu na raz; pokazane są wszystkie możliwe"
                for name, delay in outgoing:
                    targets = self._named(name)
                    if not targets:
                        missing.append({"from": current, "from_name": obj["name"], "target": name})
                    queue.extend((time + wait + delay, t["id"], current) for t in targets)
            return {"steps": steps, "missing_targets": missing, "loops": loops, "truncated": bool(queue)}

    # -------------------------------------------------------- scalanie światów

    def merge_world(self, path, offset=None, objects=True, waynet=True, waypoint_prefix=""):
        """Dołącza obiekty i WayNet innego świata (Merge ZEN w Spacerze). Jedna rewizja. Siatkę dołącza geometry_import_world."""
        with self._lock:
            self._require_world()
            if not objects and not waynet:
                raise ZbError("invalid_params", "nic do dołączenia: objects i waynet są wyłączone")
            params = {"path": str(self._source_path(path)), "offset": [_finite(v, "offset") for v in (offset or (0, 0, 0))], "objects": bool(objects),
                      "waynet": bool(waynet), "waypoint_prefix": str(waypoint_prefix)}
            try:
                result = self._merge_world(**params)
            except BackendLost as e:
                self._recover(str(e))
                raise ZbError("backend_recovered", "backend offline uległ awarii i został odtworzony; polecenie nie zostało wykonane", {"command": "merge_world", "revision": self.revision})
            self._log.append(("__merge_world__", params))
            self._advance(None)
            return {**result, "revision": self.revision}

    def _merge_world(self, path, offset, objects, waynet, waypoint_prefix):
        other = self.offline.call("open_world", path=path)["session"]
        try:
            commands, report = [], {"objects": 0, "skipped": [], "waypoints": 0, "edges": 0}
            if objects:
                present = {t for t in SINGLETONS if self.offline.call("find_vobs", session=self._session, type=t, limit=1)["total_matches"]}
                ids = []
                for root in self.offline.call("get_hierarchy", session=other, max_depth=0)["roots"]:
                    if root["type"] == "zCVobLevelCompo" or root["type"] in present:
                        report["skipped"].append({"id": root["id"], "type": root["type"], "name": root["name"],
                                                  "reason": "siatka poziomu" if root["type"] == "zCVobLevelCompo" else "w świecie może być tylko jeden taki obiekt"})
                    else:
                        ids.append(root["id"])
                if ids:
                    report["objects"] = len(ids)
                    commands.append({"command": "copy_objects", "params": {"session": self._session, "source_session": other, "ids": ids, "offset": offset}})
            if waynet:
                data = self.offline.call("waynet_export", session=other)
                for node in data["nodes"]:
                    node["name"] = waypoint_prefix + node["name"]
                    node["position"] = [a + b for a, b in zip(node["position"], offset)]
                loops = [e for e in data["edges"] if e["a"] == e["b"]]  # oryginalny OLDWORLD ma punkt połączony z samym sobą; takiej drogi nie da się dodać
                data["edges"] = [e for e in data["edges"] if e["a"] != e["b"]]
                report["skipped"].extend({"type": "edge", "name": e["a"], "reason": "punkt połączony z samym sobą"} for e in loops)
                for edge in data["edges"]:
                    edge["a"], edge["b"] = waypoint_prefix + edge["a"], waypoint_prefix + edge["b"]
                existing = {n["name"] for n in self.offline.call("waynet_export", session=self._session)["nodes"]}
                clash = sorted(existing & {n["name"] for n in data["nodes"]})
                if clash:
                    raise ZbError("name_conflict", "oba światy mają waypointy o tych samych nazwach; podaj waypoint_prefix", {"count": len(clash), "names": clash[:20]})
                if data["nodes"]:
                    report["waypoints"], report["edges"] = len(data["nodes"]), len(data["edges"])
                    commands.append({"command": "waynet_import", "params": {"session": self._session, "data": data}})
            if not commands:
                raise ZbError("nothing_to_merge", "drugi świat nie ma niczego do dołączenia", report)
            result = self.offline.call("batch", session=self._session, commands=commands, atomic=True, single_undo=True)
            if result.get("failed_index") is not None:
                error = result["results"][result["failed_index"]]["error"]
                raise ZbError(error["code"], error["message"], error.get("details"))
            return report
        finally:
            if self.offline.running:
                self.offline.call("close_world", session=other)

    def geometry_import_world(self, path, offset=None, yaw=0.0, box_min=None, box_max=None):
        """Dołącza siatkę poziomu innego świata do warsztatu (Merge Mesh w Spacerze), razem z właściwościami jej materiałów."""
        with self._lock:
            ws = self._ws()
            source = self._source_path(path)
            obj = self._session_dir / "geometry-merge.obj"
            other = self._read_session_free("open_world", path=str(source))["session"]
            try:
                integrity = self.offline.call("source_integrity", session=other)
                if not integrity["ok"]:
                    raise ZbError("reader_errors_unresolved", "drugi świat nie został odczytany w całości", {"losses": integrity["losses"][:20]})
                obj.unlink(missing_ok=True)
                self.offline.call("export_mesh_obj", session=other, output=str(obj), normals=False, source=True)
                materials = {m["name"].upper(): m for m in self.offline.call("list_materials", session=other)["items"]}
                incoming = geometry.SourceMesh()
                geometry.read_obj(obj, incoming, exact_textures=True)
            finally:
                obj.unlink(missing_ok=True)
                obj.with_suffix(".mtl").unlink(missing_ok=True)
                if self.offline.running:
                    self.offline.call("close_world", session=other)
            faces = incoming.select(None, None, box_min, box_max) if box_min is not None or box_max is not None else list(incoming.faces.values())
            if not faces:
                raise ZbError("empty_mesh", "drugi świat nie ma ścian w podanym obszarze", {"path": str(source)})
            incoming.transform(faces, offset or (0.0, 0.0, 0.0), _finite(yaw, "yaw"), 1.0, (0.0, 0.0, 0.0))
            here = {m["name"].upper(): m for m in self._read("list_materials")["items"]}
            before = ws.summary()

            def change(mesh):
                used, conflicts = set(), []
                for f in faces:
                    moved = incoming.faces[f.id]
                    mesh._new(moved.material, moved.points, moved.uv)
                    used.add(moved.material)
                for name in sorted(used):
                    theirs, ours = materials.get(name.upper()), here.get(name.upper())
                    if theirs is None or name.upper() == "GHOSTOCCLUDER" or name.upper().startswith(("P:", "PN:", "PI:")):
                        continue
                    wanted = {k: theirs[k] for k in geometry.MATERIAL_PROPERTIES if k in theirs}
                    if ours is None and name.upper() not in mesh.properties:
                        mesh.textures[name] = incoming.textures.get(name, theirs["texture"])
                        mesh.set_properties(name, wanted)
                    elif ours is not None:
                        differing = sorted(k for k, v in wanted.items() if ours.get(k) != v) + (["texture"] if ours["texture"].upper() != theirs["texture"].upper() else [])
                        if differing:
                            conflicts.append({"material": name, "fields": differing})
                return {"added": len(faces), "materials": len(used), "materials_kept_from_this_world": conflicts}

            out = self._edit(change)
            shared = sorted(set(before["portal_sectors"]) & set(incoming.summary()["portal_sectors"]))
            if shared:
                out["warning"] = "oba światy mają sektory o tych samych nazwach; po kompilacji staną się jednym sektorem"
                out["shared_sectors"] = shared[:50]
            return out

    # ---------------------------------------------------------------- klatka

    ANNOTATIONS = ("bbox", "waynet", "freepoints", "cameras", "movers", "triggers", "lights", "zones")

    def annotate_view(self, layers=None, ids=None, radius=3000.0, labels=True, name="annotated"):
        """Zrzut z naniesionymi danymi świata: bryły obiektów, WayNet, freepointy, tory kamer i moverów, strefy, zasięgi świateł."""
        with self._lock:
            layers = list(layers or ["bbox", "waynet"])
            unknown = sorted(set(layers) - set(self.ANNOTATIONS))
            if unknown:
                raise ZbError("invalid_params", "nieznana warstwa", {"unknown": unknown, "allowed": list(self.ANNOTATIONS)})
            radius = _finite(radius, "radius", 1, 200000)
            path = self._screens_path(name)
            self._require_preview()
            camera = self._camera_model()
            self._engine(self.engine.settle)
            width, height, pixels = self._engine(self.engine.frame)
            canvas = annotate.Canvas(width, height, pixels, camera)
            eye = list(camera.position)
            counts = {}

            def near(**query):
                return self._find_all(sphere={"center": eye, "radius": radius}, **query)

            def outline(objects, colour):
                boxes = self._boxes(objects)
                return sum(canvas.box(*boxes[o["id"]], colour, f"{o['id']} {o['name']}".strip() if labels else None) for o in objects)

            if ids:
                counts["ids"] = outline([self._read("get_object", id=i) for i in ids], annotate.WHITE)
            for layer, colour, query in (("triggers", annotate.RED, {"filter": "triggers"}), ("zones", annotate.VIOLET, {"filter": "zones"})):
                if layer in layers:
                    counts[layer] = outline(near(**query)[:300], colour)
            if "bbox" in layers and not ids:
                counts["bbox"] = outline(sorted(near(filter="all"), key=lambda o: math.dist(o["position"], eye))[:200], annotate.YELLOW)
            if "freepoints" in layers:
                counts["freepoints"] = sum(canvas.marker(o["position"], annotate.GREEN, o["name"] if labels else None) for o in near(filter="freepoints")[:500])
            if "lights" in layers:
                total = 0
                for o in near(filter="lights")[:200]:
                    reach = float(self._read("get_object", id=o["id"])["properties"].get("range") or 0)
                    total += canvas.sphere(o["position"], reach, annotate.ORANGE) if reach > 0 else canvas.marker(o["position"], annotate.ORANGE, None)
                counts["lights"] = total
            if "waynet" in layers:
                net = self._read("waynet_export")
                nodes = {n["name"]: n["position"] for n in net["nodes"] if math.dist(n["position"], eye) <= radius}
                for e in net["edges"]:
                    if e["a"] in nodes and e["b"] in nodes:
                        canvas.line(nodes[e["a"]], nodes[e["b"]], annotate.CYAN)
                counts["waynet"] = sum(canvas.marker(p, annotate.CYAN, n if labels else None) for n, p in nodes.items())
            if "cameras" in layers:
                total = 0
                for o in self._find_all(type="zCCSCamera"):
                    obj = self._read("get_object", id=o["id"])
                    for field, colour in (("position_frames", annotate.BLUE), ("target_frames", annotate.PINK)):
                        frames = obj["properties"][field]
                        if not frames or min(math.dist(f["position"], eye) for f in frames) > radius:
                            continue
                        points = [campath.sample(frames, frames[0]["time"] + (frames[-1]["time"] - frames[0]["time"]) * k / 60) for k in range(61)]
                        for a, b in zip(points, points[1:]):
                            canvas.line(a, b, colour)
                        for k, f in enumerate(frames):
                            total += canvas.marker(f["position"], colour, f"{o['name']}:{k}" if labels else None)
                counts["cameras"] = total
            if "movers" in layers:
                total = 0
                for o in near(filter="movers")[:200]:
                    keys = self._read("get_object", id=o["id"])["properties"]["keyframes"]
                    for a, b in zip(keys, keys[1:]):
                        canvas.line(a["position"], b["position"], annotate.GREEN)
                    for k, key in enumerate(keys):
                        total += canvas.marker(key["position"], annotate.GREEN, f"{o['name']}:{k}" if labels else None)
                counts["movers"] = total
            png, width, height = canvas.png()
            path.write_bytes(png)
            return {"path": str(path), "width": width, "height": height, "layers": layers, "drawn": counts, "preview": self._preview_state(),
                    "note": "linie są rysowane także przez ściany; widoczność sprawdza object_visibility"}

    # --------------------------------------------------------------- zasoby

    def mod_list(self, game_dir=None):
        """Mody w instalacji gry (domyślnie kopia testowa): pliki .ini, archiwa .mod, świat startowy. Tylko odczyt."""
        folder = Path(game_dir) if game_dir else Path(self.config.game_dir)
        if not (folder / "System").is_dir():
            raise ZbError("file_not_found", "to nie jest katalog gry (brak System)", {"game_dir": str(folder)})
        return mods.installed(folder)

    def mod_build(self, name, world, files=None, title=None, version="1.0", authors="", description="", player="PC_HERO", world_path=None, allow_regional_light=False):
        """Składa mod: archiwum .mod ze światem i dodatkowymi zasobami oraz plik .ini dla GothicStartera. Wynik w exports/mods/<nazwa>."""
        with self._lock:
            if not mods.NAME_RE.match(name or ""):
                raise ZbError("invalid_name", "nazwa moda: litery, cyfry, _ i -, do 32 znaków", {"name": name})
            source = self._source_path(world)
            if source.suffix.upper() != ".ZEN":
                raise ZbError("invalid_params", "world: plik .ZEN (np. path z save_world)", {"world": str(source)})
            regions = lightnote.read(source)
            if regions and not allow_regional_light:
                raise ZbError("light_not_final", "ten zapis ma oświetlenie przeliczone tylko regionalnie; otwórz go, wywołaj compile_lighting bez region i zapisz ponownie", {"regions": regions})
            inside = world_path or f"{source.stem}\\{source.name}"
            if not re.fullmatch(r"[A-Za-z0-9_-]+(\\[A-Za-z0-9_-]+)*\.[Zz][Ee][Nn]", inside):
                raise ZbError("invalid_params", "world_path: ścieżka świata w katalogu Worlds, np. NewWorld\\NewWorld.zen", {"world_path": inside})
            folder = self._export_path(f"mods/{name}")
            if folder.exists():
                raise ZbError("output_exists", "mod o tej nazwie już istnieje w exports; wybierz inną nazwę", {"path": str(folder)})
            ini = mods.ini_text(name, inside, title or name, version, authors, description, player)
            extra = [self._source_path(f) for f in (files or [])]
            work = Path(self.config.work_dir) / "session" / "mod-stage"
            shutil.rmtree(work, ignore_errors=True)
            try:
                placed = mods.stage(work, source, inside.replace("\\", "/"), extra)
                folder.mkdir(parents=True)
                archive = folder / f"{name}.mod"
                self._read_session_free("asset_create_archive", source_dir=str(work), output=str(archive))
                (folder / f"{name}.ini").write_bytes(ini.encode("cp1250", errors="replace"))
            except Exception:
                shutil.rmtree(folder, ignore_errors=True)
                raise
            finally:
                shutil.rmtree(work, ignore_errors=True)
            return {"folder": str(folder), "archive": str(archive), "bytes": archive.stat().st_size, "ini": str(folder / f"{name}.ini"), "world": inside, "files": placed,
                    "install": f"skopiuj {name}.mod do Data\\ModVDF i {name}.ini do System gry, potem wybierz mod w GothicStarter"}

    def vob_catalog(self, path, group=None):
        groups, entries, skipped = vobcatalog.read(self._source_path(path))
        if group is not None and group not in groups:
            raise ZbError("unknown_group", "katalog nie ma takiej grupy", {"group": group, "groups": groups})
        chosen = [e for e in entries if group is None or e["group"] == group]
        return {"groups": groups, "count": len(chosen), "skipped_lines": skipped,
                "entries": [{**e, "add_object": {"type": "zCVob", "visual": e["visual"], "properties": {f: e[f] for f in vobcatalog.FIELDS}}} for e in chosen]}

    def vob_catalog_export(self, output, group, ids):
        with self._lock:
            target = self._export_path(output)
            if target.suffix.lower() != ".txt":
                raise ZbError("invalid_path", "plik wynikowy musi mieć rozszerzenie .txt", {"path": output})
            if target.exists():
                raise ZbError("output_exists", "plik katalogu już istnieje; eksport nie nadpisuje plików", {"path": str(target)})
            if not isinstance(group, str) or not group.strip() or ";" in group or "\n" in group:
                raise ZbError("invalid_params", "group: niepusta nazwa bez średnika", {"group": group})
            entries = {}
            for obj in (self._read("get_object", id=i) for i in ids):
                if obj["visual"]:
                    entries.setdefault(obj["visual"], {"group": group.strip(), "visual": obj["visual"], **{f: obj[f] for f in vobcatalog.FIELDS}})
            if not entries:
                raise ZbError("invalid_params", "żaden z obiektów nie ma modelu", {"ids": list(ids)[:20]})
            target.write_text(vobcatalog.text(list(entries.values())), encoding="utf-8", newline="")
            return {"path": str(target), "entries": len(entries)}

    def world_asset_manifest(self, limit=2000):
        """Wszystkie zasoby, których używa świat: wizualizacje, tekstury, dźwięki, efekty; skąd pochodzą i których brakuje. Podstawa listy plików moda."""
        with self._lock:
            self._require_world()
            if not self._read("asset_mounts")["mounts"]:  # bez archiwów każdy zasób wyglądałby na brakujący
                raise ZbError("assets_not_mounted", "najpierw asset_mount_game (game_dir = katalog gry albo kopii testowej)")
            wanted = {}

            def need(kind, name, user):
                name = str(name or "").strip().upper()
                if name:
                    entry = wanted.setdefault((kind, name), {"kind": kind, "name": name, "users": 0, "example": user})
                    entry["users"] += 1

            for obj in self._find_all(all=True):
                visual = obj.get("visual")
                if visual and not (obj["type"] == "zCVobLevelCompo"):
                    need("effect" if visual.upper().endswith(".PFX") else "texture" if visual.upper().endswith(".TGA") else "model", visual, obj["id"])
            for obj in self._find_all(filter="sounds"):
                props = self._read("get_object", id=obj["id"])["properties"]
                for field in ("sound_name", "sound_name2"):
                    need("sound", props.get(field), obj["id"])
            for obj in self._find_all(filter="movers"):
                props = self._read("get_object", id=obj["id"])["properties"]
                for field, value in props.items():
                    if field.startswith("sfx_"):
                        need("sound", value, obj["id"])
            for material in self._read("list_materials")["items"]:
                need("texture", material["texture"], f"materiał {material['name']}")
                need("model", material["detail_object"], f"materiał {material['name']}")
            entries = []
            for entry in wanted.values():
                if entry["kind"] in ("model", "texture"):
                    found = self._read("asset_resolve", visual=entry["name"])
                    entry["found"], entry["file"], entry["archive"] = found["found"] is not None, found["found"], found.get("archive")
                else:
                    entry["found"] = None  # definicje są w skryptach (SFX.DAT, PARTICLEFX.DAT); sprawdza je check_world_scripts
                entries.append(entry)
            entries.sort(key=lambda e: (e["found"] is not False, e["kind"], e["name"]))
            counts = {}
            for e in entries:
                row = counts.setdefault(e["kind"], {"used": 0, "missing": 0})
                row["used"] += 1
                row["missing"] += e["found"] is False
            limit = int(_finite(limit, "limit", 1, 100000))
            return {"counts": counts, "total": len(entries), "returned": min(limit, len(entries)), "assets": entries[:limit]}
