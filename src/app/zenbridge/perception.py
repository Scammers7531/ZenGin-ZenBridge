"""Percepcja świata dla agenta: klatka z opisem, mapowanie pikseli, widoczność, kadrowanie, podgląd modeli, ocena miejsca.

Metody są domieszką klasy Core. Obraz i trafienia promieni pochodzą z silnika, geometria świata i zapytania przestrzenne
z backendu offline, a identyfikatory z powiązania obu (Binding). Żadne z tych poleceń nie zmienia danych świata.
"""
import math
from pathlib import Path

from . import spatial
from .errors import ZbError
from .imaging import tga_to_png

# VOby bez bryły, z którą mebel mógłby kolidować.
_NO_COLLISION_PREFIXES = ("zCVobLight", "zCVobSound", "zCVobSpot", "zCVobStartpoint", "zCVobLevelCompo", "zCTrigger",
                          "zCZone", "oCZone", "zCCSCamera", "zCCamTrj", "zCPFXControler", "zCMessageFilter",
                          "zCCodeMaster", "zCMoverController", "oCTouchDamage", "oCTriggerScript", "oCTriggerChangeLevel")
_PROBE_NAME = "ZB_MODEL_PROBE"


def pixel_difference(frame_a, frame_b, threshold=48, step=2):
    """Zbiór próbkowanych pikseli (x, y), w których dwie klatki BGRA różnią się o więcej niż `threshold`."""
    width, height, a = frame_a
    _, _, b = frame_b
    out = set()
    for y in range(0, height, step):
        row = y * width * 4
        ra, rb = a[row:row + width * 4], b[row:row + width * 4]
        if ra == rb:
            continue
        for x in range(0, width, step):
            i = x * 4
            if abs(ra[i] - rb[i]) + abs(ra[i + 1] - rb[i + 1]) + abs(ra[i + 2] - rb[i + 2]) > threshold:
                out.add((x, y))
    return out


class Perception:
    # Oczekuje od klasy Core: engine, _lock, _binding, _camera, _require_preview, _engine, _read, set_camera, config,
    # _preview_state, revision.

    def _camera_model(self):
        return self._engine(self.engine.camera)

    def _screens_path(self, name):
        from .core import _NAME_RE
        if not _NAME_RE.match(name or ""):
            raise ZbError("invalid_name", "nazwa obrazu: litery, cyfry, _ i -, bez rozszerzenia i ścieżki", {"name": name})
        folder = Path(self.config.work_dir) / "screens"
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f"{name}.png"

    def _settle(self):
        self._engine(self.engine.settle)

    # ------------------------------------------------------------- klatka z opisem

    def observe(self, name="observe", columns=96, rows=54, max_objects=60):
        with self._lock:
            self._require_preview()
            if not (1 <= columns <= 320 and 1 <= rows <= 180):
                raise ZbError("invalid_params", "siatka: columns 1..320, rows 1..180")
            path = self._screens_path(name)
            png, width, height = self._engine(self.engine.screenshot)
            path.write_bytes(png)
            camera = self._camera_model()
            samples = self._engine(self.engine.scan, columns, rows)

            objects, unresolved, world, sky = {}, 0, 0, 0
            for s in samples:
                if not s["hit"]:
                    sky += 1
                    continue
                if not s["class"]:
                    world += 1
                    continue
                key = (s["class"], s["name"], tuple(s["vob_position"]))
                entry = objects.get(key)
                if entry is None:
                    entry = objects[key] = {"samples": 0, "x": [s["px"], s["px"]], "y": [s["py"], s["py"]], "distance": s["distance"]}
                entry["samples"] += 1
                entry["x"] = [min(entry["x"][0], s["px"]), max(entry["x"][1], s["px"])]
                entry["y"] = [min(entry["y"][0], s["py"]), max(entry["y"][1], s["py"])]
                entry["distance"] = min(entry["distance"], s["distance"])

            total = max(len(samples), 1)
            listed = []
            for (cls, vob_name, position), e in objects.items():
                obj_id = self._binding.resolve_hit(cls, vob_name, position) if self._binding else None
                if obj_id is None:
                    unresolved += 1
                listed.append({"id": obj_id, "class": cls, "name": vob_name, "position": list(position),
                               "coverage": round(e["samples"] / total, 4), "samples": e["samples"],
                               "bbox_px": [e["x"][0], e["y"][0], e["x"][1], e["y"][1]], "distance": round(e["distance"], 1)})
            listed.sort(key=lambda o: -o["samples"])
            state = self._preview_state()
            return {"image": {"path": str(path), "width": width, "height": height}, "camera": camera.to_json(),
                    "world_revision": self.revision, "preview_revision": state["revision"], "current": state["current"],
                    **({} if state["current"] else {"warning": "obraz pochodzi z podglądu starszego niż świat (current=false): wywołaj refresh_preview, żeby zobaczyć ostatnie zmiany"}),
                    "grid": [columns, rows],
                    "share": {"objects": round(sum(e["samples"] for e in objects.values()) / total, 4),
                              "world_geometry": round(world / total, 4), "no_hit": round(sky / total, 4)},
                    "objects_total": len(listed), "objects_without_id": unresolved, "objects": listed[:max_objects]}

    # ------------------------------------------------- piksel -> obiekt i geometria

    def pick(self, x, y, filter=None):
        with self._lock:
            self._require_preview()
            camera = self._camera_model()
            if not (0 <= x < camera.width and 0 <= y < camera.height):
                raise ZbError("invalid_params", "piksel leży poza klatką", {"width": camera.width, "height": camera.height})
            if filter is not None:
                return self._pick_filtered(camera, x, y, filter)
            hit = self._engine(self.engine.pick, x, y)
            out = {"kind": "none", "hit": bool(hit.get("hit")), "point": None, "distance": None, "id": None,
                   "engine": None, "surface": None, "current": self._preview_state()["current"]}
            if not out["hit"]:
                return out
            out["point"] = hit.get("point")
            out["distance"] = hit.get("distance")
            if hit.get("vob_class"):
                out["kind"] = "object"
                out["engine"] = {"class": hit["vob_class"], "name": hit.get("vob", ""), "position": hit.get("vob_pos")}
                if self._binding is not None:
                    out["id"] = self._binding.resolve_hit(hit["vob_class"], hit.get("vob", ""), hit.get("vob_pos") or (0, 0, 0))
            else:
                out["kind"] = "world"
                ray = self._read("raycast", origin=list(camera.position), direction=camera.ray(x + 0.5, y + 0.5))
                if ray.get("hit"):
                    out["surface"] = {k: v for k, v in ray.items() if k != "hit"}
            return out

    def _pick_filtered(self, camera, x, y, filter):
        """Obiekty wybranego rodzaju pod pikselem, od najbliższego, także niewidoczne (światła, triggery) i zasłonięte. Trafienie liczone w bryłę obiektu."""
        origin, direction = list(camera.position), camera.ray(x + 0.5, y + 0.5)
        hits, found = [], self._find_all(filter=filter)
        boxes = self._boxes(found)
        for o in found:
            entry = spatial.ray_box(origin, direction, *boxes[o["id"]])
            if entry is not None:
                hits.append((entry, o))
        hits.sort(key=lambda h: h[0])
        wall = self._read("raycast", origin=origin, direction=direction)
        limit = wall["distance"] if wall.get("hit") else math.inf
        objects = [{"id": o["id"], "type": o["type"], "name": o["name"], "distance": round(d, 2), "point": [round(p + d * v, 3) for p, v in zip(origin, direction)],
                    "behind_world": d > limit} for d, o in hits[:20]]
        first = objects[0] if objects else None
        return {"kind": "object" if first else "none", "hit": bool(first), "id": first and first["id"], "point": first and first["point"], "distance": first and first["distance"],
                "filter": filter, "objects": objects, "current": self._preview_state()["current"]}

    def project_points(self, points):
        with self._lock:
            self._require_preview()
            if len(points) > 10000:
                raise ZbError("invalid_params", "najwyżej 10000 punktów naraz")
            camera = self._camera_model()
            out = []
            for p in points:
                if not (isinstance(p, (list, tuple)) and len(p) == 3 and all(isinstance(c, (int, float)) for c in p)):
                    raise ZbError("invalid_params", "każdy punkt to trzy liczby [x,y,z]", {"point": p})
                projected = camera.project(p)
                if projected is None:
                    out.append({"point": list(p), "in_front": False, "in_frame": False})
                    continue
                px, py, depth = projected
                out.append({"point": list(p), "in_front": True, "pixel": [round(px, 2), round(py, 2)], "depth": round(depth, 2),
                            "in_frame": 0 <= px < camera.width and 0 <= py < camera.height})
            return {"camera": camera.to_json(), "points": out}

    # ----------------------------------------------- rozmiary i faktyczna widoczność

    def _engine_entry(self, id):
        if self._binding is None:
            raise ZbError("no_preview", "brak danych z silnika; wywołaj refresh_preview")
        entry = self._binding.lookup(id)
        if entry["status"] != "matched":
            raise ZbError("not_addressable", "obiektu nie da się jednoznacznie wskazać w silniku", {"id": id, "status": entry["status"]})
        return entry["engine"]

    def _boxes(self, objects):
        """{id: (min, max)} w świecie. Nowy obiekt ma w danych pustą bryłę (liczy ją dopiero silnik), więc bierzemy ją wtedy z silnika."""
        out, ask = {}, []
        for o in objects:
            lo, hi = o["bbox"]["min"], o["bbox"]["max"]
            if any(b - a > 1e-3 for a, b in zip(lo, hi)):
                out[o["id"]] = (lo, hi)
                continue
            found = self._binding.lookup(o["id"]) if self._binding is not None else {"status": None}
            if found["status"] == "matched":
                ask.append((o["id"], found["engine"]))
            else:
                out[o["id"]] = tuple([v + d for v in o["position"]] for d in (-10.0, 10.0))
        if ask:
            for (id, _), q in zip(ask, self._engine(self.engine.sync, [["Q", v["class"], v["name"], *v["position"]] for _, v in ask])):
                out[id] = spatial.bounds(spatial.box_corners(q["position"], q["right"], q["up"], q["at"], q["local_min"], q["local_max"]))
        return out

    def _query(self, id):
        vob = self._engine_entry(id)
        return self._engine(self.engine.sync, [["Q", vob["class"], vob["name"], *vob["position"]]])[0]

    def measure_object(self, id):
        with self._lock:
            self._require_preview()
            q = self._query(id)
            corners = spatial.box_corners(q["position"], q["right"], q["up"], q["at"], q["local_min"], q["local_max"])
            lo, hi = spatial.bounds(corners)
            return {"id": id, "position": q["position"], "yaw": round(spatial.yaw_of(q["at"]), 2),
                    "axes": {"right": q["right"], "up": q["up"], "at": q["at"]},
                    "local_bounds": {"min": q["local_min"], "max": q["local_max"]},
                    "size": [round(b - a, 2) for a, b in zip(q["local_min"], q["local_max"])],
                    "world_bounds": {"min": [round(v, 2) for v in lo], "max": [round(v, 2) for v in hi]},
                    "current": self._preview_state()["current"]}

    def object_visibility(self, id):
        """Czy obiekt jest faktycznie widoczny z bieżącej kamery: porównanie klatek z nim i bez niego."""
        with self._lock:
            self._require_preview()
            vob = self._engine_entry(id)
            where = [vob["class"], vob["name"], *vob["position"]]
            camera = self._camera_model()
            q = self._query(id)
            corners = spatial.box_corners(q["position"], q["right"], q["up"], q["at"], q["local_min"], q["local_max"])
            projected = [camera.project(c) for c in corners]
            front = [p for p in projected if p is not None]
            frustum = None
            if front:
                x0, x1 = min(p[0] for p in front), max(p[0] for p in front)
                y0, y1 = min(p[1] for p in front), max(p[1] for p in front)
                if x1 >= 0 and y1 >= 0 and x0 < camera.width and y0 < camera.height:
                    frustum = [round(max(x0, 0)), round(max(y0, 0)), round(min(x1, camera.width - 1)), round(min(y1, camera.height - 1))]
            base = {"id": id, "projected_bbox_px": frustum, "current": self._preview_state()["current"]}
            if frustum is None:
                return {**base, "state": "out_of_view", "visible_pixels": 0, "visible_fraction": 0.0, "bbox_px": None}

            self._settle()
            first = self._engine(self.engine.frame)
            second = self._engine(self.engine.frame)
            noise = pixel_difference(first, second, threshold=24)
            self._engine(self.engine.sync, [["V", *where, 0]])
            try:
                self._settle()
                hidden = self._engine(self.engine.frame)
            finally:
                self._engine(self.engine.sync, [["V", *where, 1]])
            step = 2
            changed = pixel_difference(first, hidden, step=step) - noise
            margin = 12
            changed = {(x, y) for x, y in changed
                       if frustum[0] - margin <= x <= frustum[2] + margin and frustum[1] - margin <= y <= frustum[3] + margin}
            pixels = len(changed) * step * step
            area = max((frustum[2] - frustum[0]) * (frustum[3] - frustum[1]), 1)
            if pixels < 48:
                return {**base, "state": "occluded", "visible_pixels": pixels, "visible_fraction": 0.0, "bbox_px": None}
            xs, ys = [p[0] for p in changed], [p[1] for p in changed]
            return {**base, "state": "visible", "visible_pixels": pixels, "visible_fraction": round(min(pixels / area, 1.0), 3),
                    "bbox_px": [min(xs), min(ys), max(xs), max(ys)]}

    # --------------------------------------------------------------- kadrowanie

    def frame_view(self, ids=None, box_min=None, box_max=None, azimuths=8):
        """Ustawia kamerę tak, aby obiekty albo obszar mieściły się w kadrze i były jak najmniej zasłonięte."""
        with self._lock:
            self._require_preview()
            if bool(ids) == (box_min is not None or box_max is not None):
                raise ZbError("invalid_params", "podaj ids albo parę box_min i box_max")
            targets = []
            if ids:
                points = []
                for obj_id in ids:
                    q = self._query(obj_id)
                    points += spatial.box_corners(q["position"], q["right"], q["up"], q["at"], q["local_min"], q["local_max"])
                    targets.append(obj_id)
                lo, hi = spatial.bounds(points)
            else:
                if box_min is None or box_max is None or any(a > b for a, b in zip(box_min, box_max)):
                    raise ZbError("invalid_params", "box_min i box_max: oba wymagane, min <= max")
                lo, hi = list(box_min), list(box_max)
            if not 1 <= azimuths <= 36:
                raise ZbError("invalid_params", "azimuths: 1..36")
            center = [(a + b) / 2 for a, b in zip(lo, hi)]
            radius = max(math.dist(lo, hi) / 2, 30.0)
            lens = self._camera_model()
            distance = spatial.framing_distance(radius, lens.fov_x, lens.fov_y)
            pad = 25.0
            best, tried = None, []
            for elevation in (20.0, 50.0):
                for k in range(azimuths):
                    azimuth = k * 360.0 / azimuths
                    position = spatial.orbit(center, distance, azimuth, elevation)
                    self._engine(self.engine.set_camera, position, center)
                    samples = self._engine(self.engine.scan, 48, 27)
                    on_target = 0
                    for s in samples:
                        if not s["hit"]:
                            continue
                        if targets:
                            if s["class"] and self._binding.resolve_hit(s["class"], s["name"], s["vob_position"]) in targets:
                                on_target += 1
                        elif all(lo[i] - pad <= s["point"][i] <= hi[i] + pad for i in range(3)):
                            on_target += 1
                    score = on_target / len(samples)
                    tried.append({"azimuth": azimuth, "elevation": elevation, "score": round(score, 4)})
                    if best is None or score > best[0]:
                        best = (score, position, azimuth, elevation)
                if best[0] > 0.04:
                    break
            score, position, azimuth, elevation = best
            camera = self.set_camera(position, center)["camera"]
            return {"camera": camera, "azimuth": azimuth, "elevation": elevation, "distance": round(distance, 1),
                    "score": round(score, 4), "target_bounds": {"min": [round(v, 2) for v in lo], "max": [round(v, 2) for v in hi]},
                    "unobstructed": score > 0.04, "candidates": tried,
                    "note": "score to ułamek promieni skanu, które trafiły w cel; poniżej 0.04 cel jest zasłonięty (np. koroną drzewa, ścianą) albo za mały w kadrze. "
                            "Sprawdź kadr: observe albo screenshot, object_visibility dla jednego obiektu."}

    # ---------------------------------------------------- modele i ocena miejsca

    def _probe_position(self):
        x, y, z = self._camera["position"] if self._camera else (0.0, 0.0, 0.0)
        return [round(x, 2), round(y + 6000.0, 2), round(z, 2)]

    def _model_bounds(self, visual):
        key = visual.upper()
        cache = self.__dict__.setdefault("_model_bounds_cache", {})
        if key not in cache:
            p = self._probe_position()
            added = self._engine(self.engine.sync, [["A", _PROBE_NAME, visual, *spatial.yaw_matrix(0), *p]])[0]
            self._engine(self.engine.sync, [["D", "zCVob", _PROBE_NAME, *p]])
            lo, hi = added["local_min"], added["local_max"]
            if math.dist(lo, hi) < 0.5:
                raise ZbError("model_not_found", "silnik nie zbudował bryły dla tej nazwy modelu; sprawdź nazwę (asset_list)", {"visual": visual})
            cache[key] = (lo, hi)
        return cache[key]

    def preview_model(self, visual, yaw=0.0, name="model"):
        """Renderuje model w silniku bez dodawania go do świata i podaje jego rozmiary."""
        with self._lock:
            self._require_preview()
            path = self._screens_path(name)
            lo, hi = self._model_bounds(visual)
            saved = dict(self._camera)
            matrix = spatial.yaw_matrix(yaw)
            right, up, at = matrix[0::3], matrix[1::3], matrix[2::3]
            lens = self._camera_model()
            # Silnik rysuje tylko to, co leży w drzewie BSP świata, więc model staje nad bieżącą kamerą; jeśli tam
            # coś go zasłania (sufit, korona drzewa), próbujemy innych wysokości.
            best = None
            # Najpierw model staje na powierzchni, w którą patrzy kamera (promień z kamery), cofnięty o promień modelu
            # w stronę kamery, żeby stał przed ścianą, a nie w niej. Dopiero potem próby nad kamerą (rezerwa).
            candidates = []
            cx, cy, cz = saved["position"]
            tx, ty, tz = saved["target"]
            length = math.dist((cx, cy, cz), (tx, ty, tz)) or 1.0
            view = [(tx - cx) / length, (ty - cy) / length, (tz - cz) / length]
            hit = self._read("raycast", origin=[cx, cy, cz], direction=view, max_distance=5000.0)
            if hit.get("hit") and hit.get("point"):
                radius = max(b - a for a, b in zip(lo, hi)) / 2
                px, py, pz = hit["point"]
                candidates.append([round(px - view[0] * radius, 2), round(py - lo[1], 2), round(pz - view[2] * radius, 2)])
            for lift in (700.0, 350.0, 1500.0, 120.0):
                candidates.append([round(cx, 2), round(cy + lift, 2), round(cz, 2)])
            try:
                for p in candidates:
                    wlo, whi = spatial.bounds(spatial.box_corners(p, right, up, at, lo, hi))
                    center = [(a + b) / 2 for a, b in zip(wlo, whi)]
                    distance = spatial.framing_distance(math.dist(wlo, whi) / 2, lens.fov_x, lens.fov_y, fill=0.75)
                    self._engine(self.engine.set_camera, spatial.orbit(center, distance, 215.0, 8.0), center)
                    self._settle()
                    empty = self._engine(self.engine.frame)
                    self._engine(self.engine.sync, [["A", _PROBE_NAME, visual, *matrix, *p]])
                    try:
                        self._settle()
                        shown = self._engine(self.engine.frame)
                    finally:
                        self._engine(self.engine.sync, [["D", "zCVob", _PROBE_NAME, *p]])
                    pixels = len(pixel_difference(empty, shown)) * 4
                    if best is None or pixels > best[0]:
                        best = (pixels, shown)
                    if pixels >= 0.02 * shown[0] * shown[1]:
                        break
            finally:
                self._engine(self.engine.set_camera, saved["position"], saved["target"])
            pixels, shown = best
            png, width, height = tga_to_png(self._engine(self.engine.frame_as_tga, shown))
            path.write_bytes(png)
            return {"visual": visual, "image": {"path": str(path), "width": width, "height": height},
                    "rendered_pixels": pixels, "yaw": yaw,
                    "local_bounds": {"min": lo, "max": hi}, "size": [round(b - a, 2) for a, b in zip(lo, hi)],
                    "origin_above_bottom": round(-lo[1], 2)}

    def evaluate_placement(self, visual, position, yaw=0.0, snap_to_ground=True, ignore_ids=None):
        """Ocena, czy model zmieści się w danym miejscu: podłoże, bryła, kolizje z obiektami, odstępy od geometrii."""
        with self._lock:
            self._require_preview()
            synced = None
            if self._preview_state()["state"] == "stale":
                # Podgląd w silniku pokazuje starszą rewizję: bez synchronizacji ocena dotyczyłaby dawnych pozycji (N13).
                synced = self.refresh_preview()["sync"]
            lo, hi = self._model_bounds(visual)
            x, y, z = (float(v) for v in position)
            matrix = spatial.yaw_matrix(yaw)
            right, up, at = matrix[0::3], matrix[1::3], matrix[2::3]
            issues = []

            ground = None
            ray = self._read("raycast", origin=[x, y + 60.0, z], direction=[0.0, -1.0, 0.0], max_distance=5000.0)
            if ray.get("hit"):
                normal = ray.get("normal") or [0.0, 1.0, 0.0]
                slope = math.degrees(math.acos(min(abs(normal[1]), 1.0)))
                ground = {"height": round(ray["point"][1], 2), "slope_deg": round(slope, 1), "material": ray.get("material"),
                          "texture": ray.get("texture")}
            placed = [x, y, z]
            if snap_to_ground:
                if ground is None:
                    issues.append({"code": "no_ground", "message": "pod punktem nie ma geometrii świata"})
                else:
                    placed = [x, round(ground["height"] - lo[1], 2), z]

            corners = spatial.box_corners(placed, right, up, at, lo, hi)
            wlo, whi = spatial.bounds(corners)
            support = []
            if ground is not None:
                for c in (corners[0], corners[1], corners[4], corners[5]):
                    down = self._read("raycast", origin=[c[0], wlo[1] + 60.0, c[2]], direction=[0.0, -1.0, 0.0], max_distance=1000.0)
                    support.append(round(down["point"][1], 2) if down.get("hit") else None)
                found = [h for h in support if h is not None]
                if len(found) < 4:
                    issues.append({"code": "partial_support", "message": "pod częścią podstawy nie ma podłoża"})
                elif max(found) - min(found) > 15.0:
                    issues.append({"code": "uneven_ground", "message": f"różnica wysokości podłoża pod narożnikami: {max(found) - min(found):.0f}"})
            if ground is not None and ground["slope_deg"] > 20.0:
                issues.append({"code": "steep_ground", "message": f"nachylenie podłoża {ground['slope_deg']:.0f} stopni"})

            center = [(a + b) / 2 for a, b in zip(wlo, whi)]
            reach = math.dist(wlo, whi) / 2 + 600.0
            ignored = set(ignore_ids or ())
            collisions, unchecked = [], 0
            near = self._read("find_near", center=center, radius=reach, limit=400)
            for candidate in near["objects"]:
                if candidate["id"] in ignored or not candidate.get("visual") or not candidate.get("show_visual", True):
                    continue
                if candidate["type"].startswith(_NO_COLLISION_PREFIXES):
                    continue
                visual_name = candidate["visual"].upper()
                if visual_name.endswith((".TGA", ".PFX")):
                    continue
                if self._binding is None or self._binding.lookup(candidate["id"])["status"] != "matched":
                    unchecked += 1
                    continue
                q = self._query(candidate["id"])
                other = spatial.box_corners(q["position"], q["right"], q["up"], q["at"], q["local_min"], q["local_max"])
                olo, ohi = spatial.bounds(other)
                depth = spatial.footprint_overlap(corners, olo, ohi)
                if depth > 2.0:
                    collisions.append({"id": candidate["id"], "type": candidate["type"], "name": candidate.get("name", ""),
                                       "visual": candidate["visual"], "penetration": round(depth, 1)})
            collisions.sort(key=lambda c: -c["penetration"])
            if collisions:
                issues.append({"code": "object_overlap", "message": f"bryła przecina {len(collisions)} obiekt(y)"})

            clearance = {}
            probe_y = wlo[1] + max((whi[1] - wlo[1]) * 0.5, 10.0)
            for label, direction in (("+x", [1, 0, 0]), ("-x", [-1, 0, 0]), ("+z", [0, 0, 1]), ("-z", [0, 0, -1])):
                wall = self._read("raycast", origin=[center[0], probe_y, center[2]], direction=direction, max_distance=2000.0)
                if wall.get("hit"):
                    axis = 0 if direction[0] else 2
                    clearance[label] = round(wall["distance"] - (whi[axis] - wlo[axis]) / 2, 1)
                    if clearance[label] < -2.0:
                        issues.append({"code": "geometry_overlap", "message": f"bryła przecina geometrię świata w kierunku {label}"})
                else:
                    clearance[label] = None
            ceiling = self._read("raycast", origin=[center[0], wlo[1] + 5.0, center[2]], direction=[0.0, 1.0, 0.0], max_distance=3000.0)
            headroom = None
            if ceiling.get("hit"):
                headroom = round(ceiling["distance"] + 5.0 - (whi[1] - wlo[1]), 1)
                if headroom < -2.0:
                    issues.append({"code": "ceiling_overlap", "message": "bryła wystaje ponad geometrię nad nią"})

            return {"ok": not issues, "visual": visual, "yaw": yaw, "position": [round(v, 2) for v in placed],
                    "size": [round(b - a, 2) for a, b in zip(lo, hi)],
                    "world_bounds": {"min": [round(v, 2) for v in wlo], "max": [round(v, 2) for v in whi]},
                    "ground": ground, "support_heights": support, "clearance": clearance, "headroom": headroom,
                    "collisions": collisions[:30], "objects_not_checked": unchecked, "issues": issues,
                    "current": self._preview_state()["current"], "preview_sync": synced}
