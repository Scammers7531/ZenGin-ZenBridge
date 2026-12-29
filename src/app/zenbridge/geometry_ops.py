"""Polecenia geometrii poziomu: edycja postaci źródłowej i kompilacja w oryginalnym silniku.

Przebieg: geometry_open daje warsztat (listę ścian), polecenia geometry_* go zmieniają, a compile_geometry
  1. zapisuje ściany jako 3DS i każe silnikowi skompilować z nich siatkę i BSP (z portalami i sektorami),
  2. wkłada wynik do kopii bieżącego świata i każe silnikowi policzyć oświetlenie ze świateł tego świata,
  3. podmienia w sesji wyłącznie sekcję MeshAndBsp; VOby i WayNet zostają takie, jakie były.
Całość jest jedną rewizją (jeden undo). Dopóki krok 3 się nie wykona, świat w sesji się nie zmienia.
"""
import math
import os
import struct
import time
from pathlib import Path

from . import bsptree, geometry, lightpatch
from .errors import BackendLost, EngineLost, ZbError

LIGHTING = ("none", "vertex", "low", "mid", "hi")


def _patch_light(world):
    """Mapy światła dla ścian pominiętych przez silnik (E29). Nieznany zapis zostaje bez zmian, ale raport to mówi."""
    try:
        return lightpatch.repair(world)
    except (lightpatch.LightPatchError, struct.error, IndexError, OSError) as e:
        return {"error": str(e)}


def _light_box(region):
    """Pudło przeliczenia światła: {center: [x, y, z], radius: r} albo {min: [...], max: [...]}; None = cały świat."""
    if region is None:
        return None
    if not isinstance(region, dict):
        raise ZbError("invalid_params", "region musi być obiektem {center, radius} albo {min, max}")

    def vec(value, name):
        if not isinstance(value, (list, tuple)) or len(value) != 3 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value):
            raise ZbError("invalid_params", f"{name}: wymagane trzy liczby [x, y, z]")
        return tuple(float(v) for v in value)

    if "center" in region and "radius" in region:
        center, radius = vec(region["center"], "center"), region["radius"]
        if not isinstance(radius, (int, float)) or isinstance(radius, bool) or not 0 < radius <= 100000:
            raise ZbError("invalid_params", "radius: liczba większa od zera i nie większa niż 100000")
        lo = tuple(c - radius for c in center)
        hi = tuple(c + radius for c in center)
    elif "min" in region and "max" in region:
        lo, hi = vec(region["min"], "min"), vec(region["max"], "max")
    else:
        raise ZbError("invalid_params", "region musi mieć {center, radius} albo {min, max}")
    if not all(a <= b for a, b in zip(lo, hi)):
        raise ZbError("invalid_params", "region: min musi być nie większe niż max w każdej osi")
    return lo, hi
MODES = ("outdoor", "indoor")


class GeometryCommands:
    def _reset_geometry(self):
        self._workspace = None
        self._workspace_base = None   # identyfikator geometrii świata, z którą zgodny jest warsztat
        self._opened_light_regions = []
        self._light_regions_of = {}   # rewizja -> regiony przeliczone od ostatniego pełnego oświetlenia (pusta lista = pełne)
        self._geometry_of = {}        # rewizja -> identyfikator geometrii świata (brak wpisu = geometria z pliku)
        for path in getattr(self, "_geometry_files", []):
            _remove(path)
        self._geometry_files = []

    # ---- postęp i anulowanie kompilacji (bez blokady sesji: działa równolegle z trwającym compile_*, przez HTTP/GUI)

    def compile_progress(self):
        """Stan trwającej kompilacji: etap, czas, pliki pośrednie i ogon dziennika silnika. Nie czeka na zakończenie kompilacji."""
        state = getattr(self, "_compile_state", None)
        if state is None:
            return {"running": False}
        out = {"running": True, "stage": state["stage"], "elapsed_seconds": round(time.time() - state["started"], 1),
               "cancel_requested": bool(getattr(self, "_compile_cancelled", False)),
               "note": "polecenie można wywołać z drugiego połączenia HTTP; compile_cancel przerywa kompilację bez zmiany świata"}
        try:
            out["engine_log"] = self.engine.log_tail(4)
            out["intermediate_files"] = sorted(p.name for p in self._session_dir.glob("geometry-*.ZEN")) if self._session_dir.exists() else []
        except Exception:  # diagnostyka nie może przeszkadzać
            pass
        return out

    # ---- ogólny postęp długich operacji (geometry_open, zapis, kompilacje): bez blokady sesji, jak compile_progress

    def _op_begin(self, name):
        self._operation = {"operation": name, "stage": "start", "started": time.time(), "stage_started": time.time(), "stages": []}

    def _op_stage(self, stage, detail=None):
        op = getattr(self, "_operation", None)
        if op is None:
            return
        now = time.time()
        if op["stages"] is not None and op["stage"] != "start":
            op["stages"].append({"stage": op["stage"], "seconds": round(now - op["stage_started"], 2)})
        op["stage"], op["stage_started"], op["detail"] = stage, now, detail

    def _op_end(self):
        op = getattr(self, "_operation", None)
        self._operation = None
        if op is None:
            return []
        op["stages"].append({"stage": op["stage"], "seconds": round(time.time() - op["stage_started"], 2)})
        return [s for s in op["stages"] if s["stage"] != "start"]

    def operation_progress(self):
        """Postęp trwającej długiej operacji (operacja, etap, czas całości i etapu, zakończone etapy). Nie czeka i nie blokuje sesji:
        wywołaj z drugiego połączenia HTTP. Kompilacja w silniku: stage i engine_log z compile_progress."""
        op = getattr(self, "_operation", None)
        state = getattr(self, "_compile_state", None)
        out = {"running": op is not None or state is not None}
        if op is not None:
            now = time.time()
            out.update({"operation": op["operation"], "stage": op["stage"], "detail": op.get("detail"),
                        "elapsed_seconds": round(now - op["started"], 1), "stage_seconds": round(now - op["stage_started"], 1),
                        "done_stages": list(op["stages"])})
        if state is not None:
            out["compile"] = {"stage": state["stage"], "elapsed_seconds": round(time.time() - state["started"], 1)}
        return out

    def compile_cancel(self):
        """Przerywa trwającą kompilację (zamyka proces silnika). Świat w sesji zostaje bez zmian, a kompilujące polecenie kończy się błędem compile_cancelled."""
        state = getattr(self, "_compile_state", None)
        if state is None:
            return {"cancelled": False, "reason": "żadna kompilacja nie trwa"}
        self._compile_cancelled = True
        self.engine.stop()
        return {"cancelled": True, "stage": state["stage"], "elapsed_seconds": round(time.time() - state["started"], 1)}

    def _geometry_id(self):
        for revision in reversed(self._revisions[:self._cursor + 1]):
            if revision in self._geometry_of:
                return self._geometry_of[revision]
        return 0

    def _light_regions(self):
        for revision in reversed(self._revisions[:self._cursor + 1]):
            if revision in self._light_regions_of:
                return self._light_regions_of[revision]
        return self._opened_light_regions

    def _light_note(self):
        """Oświetlenie regionalne jest robocze: światło spoza regionów pochodzi sprzed zmian."""
        regions = self._light_regions()
        if not regions:
            return {"final": True}
        return {"final": False, "regions": regions, "hint": "oświetlenie przeliczono tylko regionalnie; przed wydaniem świata wywołaj compile_lighting bez region"}

    def _ws(self):
        self._require_world()
        if self._workspace is None:
            raise ZbError("no_geometry_workspace", "warsztat geometrii nie jest otwarty; wywołaj geometry_open")
        return self._workspace

    def _edit(self, change):
        ws = self._ws()
        ws.checkpoint()
        try:
            out = change(ws)
        except Exception:
            ws.undo()
            raise
        return {**(out or {}), "faces_total": len(ws.faces)}

    # ------------------------------------------------------- warsztat

    @staticmethod
    def _summary_view(summary, sectors):
        """Lista sektorów portalowych ma w dużych światach ok. 150 nazw; domyślnie podajemy liczbę, a nazwy na żądanie."""
        out = dict(summary)
        names = out.pop("portal_sectors", [])
        out["portal_sector_count"] = len(names)
        if sectors:
            out["portal_sectors"] = names
        return out

    def geometry_open(self, empty=False, sectors=False):
        with self._lock:
            self._require_world()
            mesh = geometry.SourceMesh()
            timing = []
            if not empty:
                obj = self._session_dir / "geometry-source.obj"
                _remove(obj)
                _remove(obj.with_suffix(".mtl"))
                self._op_begin("geometry_open")
                try:
                    self._op_stage("eksport siatki świata do OBJ (backend offline)")
                    self._read("export_mesh_obj", output=str(obj), normals=False, source=True)
                    self._op_stage("odczyt OBJ do warsztatu", {"bytes": obj.stat().st_size if obj.exists() else 0})
                    geometry.read_obj(obj, mesh, exact_textures=True)
                finally:
                    timing = self._op_end()
                    _remove(obj)
                    _remove(obj.with_suffix(".mtl"))
            self._workspace = mesh
            self._workspace_base = self._geometry_id()
            return {**self._summary_view(mesh.summary(), sectors), "from": "empty" if empty else "world", "revision": self.revision,
                    "timing": timing}

    def geometry_status(self, sectors=False):
        with self._lock:
            ws = self._ws()
            return {**self._summary_view(ws.summary(), sectors), "stale": self._workspace_base != self._geometry_id(), "revision": self.revision}

    def geometry_discard(self):
        with self._lock:
            self._ws()
            self._workspace = None
            return {"discarded": True}

    def geometry_undo(self):
        with self._lock:
            ws = self._ws()
            ws.undo()
            return {"faces_total": len(ws.faces)}

    def geometry_faces(self, ids=None, material=None, box_min=None, box_max=None, limit=100, offset=0, touching=False):
        with self._lock:
            ws = self._ws()
            if ids is None and material is None and box_min is None and box_max is None:
                faces = list(ws.faces.values())
            else:
                faces = ws.select(ids, material, box_min, box_max, touching=bool(touching))
            limit = max(1, min(int(limit), 2000))
            page = faces[offset:offset + limit]
            return {"total_matches": len(faces), "has_more": offset + len(page) < len(faces), "faces": [f.to_json() for f in page]}

    def geometry_validate(self):
        with self._lock:
            problems = self._ws().validate()
            errors = sum(1 for p in problems if p["severity"] == "error")
            return {"ok": errors == 0, "errors": errors, "warnings": len(problems) - errors, "problems": problems[:200]}

    # --------------------------------------------------------- edycja

    def geometry_add_faces(self, faces):
        def change(ws):
            ids = []
            for spec in faces:
                if not isinstance(spec, dict) or not {"material", "vertices"} <= set(spec) or set(spec) - {"material", "vertices", "facing", "uv", "uv_scale"}:
                    raise ZbError("invalid_params", "ściana: {material, vertices, facing?, uv?, uv_scale?}", {"face": spec})
                ids.append(ws.add_face(spec["material"], spec["vertices"], spec.get("facing"), spec.get("uv"), spec.get("uv_scale", geometry.DEFAULT_UV_SCALE)))
            return {"ids": ids}
        with self._lock:
            return self._edit(change)

    def geometry_add_box(self, min, max, material, inward=False, skip=None, materials=None, uv_scale=geometry.DEFAULT_UV_SCALE):
        with self._lock:
            return self._edit(lambda ws: {"ids": ws.add_box(min, max, material, bool(inward), skip or (), materials, uv_scale)})

    def geometry_add_portal(self, vertices, facing, front="", back=""):
        with self._lock:
            return self._edit(lambda ws: {"ids": ws.add_portal(vertices, facing, front, back)})

    def geometry_remove(self, ids=None, material=None, box_min=None, box_max=None):
        def change(ws):
            selected = ws.select(ids, material, box_min, box_max)
            ws.remove(selected)
            return {"removed": len(selected)}
        with self._lock:
            return self._edit(change)

    def geometry_set_material(self, material, ids=None, from_material=None, box_min=None, box_max=None, texture=None, properties=None):
        def change(ws):
            if properties is not None:
                ws.set_properties(material, properties)
            selected = ws.select(ids, from_material, box_min, box_max)
            ws.set_material(selected, material)
            if texture is not None:
                ws.textures[material] = texture
            return {"changed": len(selected)}
        with self._lock:
            return self._edit(change)

    def geometry_set_uv(self, ids=None, material=None, box_min=None, box_max=None, scale=None, offset=None):
        def change(ws):
            if scale is None and offset is None:
                raise ZbError("invalid_params", "podaj scale (rzut płaski o tej skali) albo offset (przesunięcie UV)")
            if scale is not None and scale <= 0:
                raise ZbError("invalid_params", "scale musi być dodatnie")
            selected = ws.select(ids, material, box_min, box_max)
            ws.set_uv(selected, scale, tuple(offset or (0.0, 0.0)))
            return {"changed": len(selected)}
        with self._lock:
            return self._edit(change)

    def geometry_map_uv(self, mode, ids=None, material=None, box_min=None, box_max=None, group="selection", axis=None, scale=None, repeat=None,
                        degrees=0.0, factor=None, flip=None, source=None):
        def change(ws):
            selected = ws.select(ids, material, box_min, box_max)
            return {"changed": ws.map_uv(selected, mode, group, axis, scale, repeat, degrees, factor, flip, source)}
        with self._lock:
            return self._edit(change)

    def geometry_transform(self, ids=None, material=None, box_min=None, box_max=None, translate=None, yaw=0.0, scale=1.0, pivot=None):
        def change(ws):
            selected = ws.select(ids, material, box_min, box_max)
            ws.transform(selected, translate or (0.0, 0.0, 0.0), yaw, scale, pivot)
            return {"changed": len(selected)}
        with self._lock:
            return self._edit(change)

    def geometry_move_vertices(self, moves, tolerance=0.5):
        def change(ws):
            if not moves or any(not isinstance(m, dict) or set(m) != {"from", "to"} for m in moves):
                raise ZbError("invalid_params", "moves: lista {from: [x,y,z], to: [x,y,z]}")
            return {"changed": ws.move_vertices(moves, tolerance)}
        with self._lock:
            return self._edit(change)

    def geometry_import_obj(self, path, offset=None, scale=1.0, flip=False, material_map=None, default_material=None):
        def change(ws):
            source = self._source_path(path)
            try:
                added, skipped = geometry.read_obj(source, ws, offset or (0.0, 0.0, 0.0), float(scale), bool(flip), material_map, default_material)
            except (ValueError, IndexError) as e:
                raise ZbError("invalid_geometry", "nie można odczytać pliku OBJ", {"path": str(source), "error": f"{type(e).__name__}: {e}"})
            return {"added": added, "skipped_without_area": skipped}
        with self._lock:
            return self._edit(change)

    def geometry_import_3ds(self, path, offset=None, scale=1.0, flip=False, material_map=None):
        def change(ws):
            source = self._source_path(path)
            try:
                added, skipped = geometry.read_3ds(source, ws, offset or (0.0, 0.0, 0.0), float(scale), bool(flip), material_map)
            except ValueError as e:
                raise ZbError("invalid_geometry", "nie można odczytać pliku 3DS", {"path": str(source), "error": str(e)})
            return {"added": added, "skipped_without_area": skipped}
        with self._lock:
            return self._edit(change)

    def geometry_export_obj(self, output):
        with self._lock:
            ws = self._ws()
            target = self._export_path(output)
            if target.suffix.lower() != ".obj":
                raise ZbError("invalid_path", "plik wynikowy musi mieć rozszerzenie .obj", {"path": output})
            if target.exists() or target.with_suffix(".mtl").exists():
                raise ZbError("output_exists", "plik OBJ albo MTL już istnieje; eksport nie nadpisuje plików", {"path": str(target)})
            geometry.write_obj(target, ws)
            return {"path": str(target), "faces": len(ws.faces)}

    def geometry_export_3ds(self, output):
        with self._lock:
            ws = self._ws()
            target = self._export_path(output)
            if target.suffix.lower() != ".3ds":
                raise ZbError("invalid_path", "plik wynikowy musi mieć rozszerzenie .3ds", {"path": output})
            if target.exists():
                raise ZbError("output_exists", "plik 3DS już istnieje; eksport nie nadpisuje plików", {"path": str(target)})
            if not ws.faces:
                raise ZbError("empty_mesh", "warsztat nie ma ścian")
            return {"path": str(target), "faces": len(ws.faces), "triangles": geometry.write_3ds(target, [(f.material, f.points, f.uv) for f in ws.faces.values()], ws.textures)}

    # ----------------------------------------------------- kompilacja

    def compile_geometry(self, lighting="low", mode="outdoor", timeout=None):
        with self._lock:
            ws = self._ws()
            _check_choice("lighting", lighting, LIGHTING)
            _check_choice("mode", mode, MODES)
            if self._workspace_base != self._geometry_id():
                raise ZbError("stale_geometry", "geometria świata zmieniła się od otwarcia warsztatu (undo albo inna kompilacja); otwórz warsztat ponownie przez geometry_open")
            problems = ws.validate()
            errors = [p for p in problems if p["severity"] == "error"]
            if errors:
                raise ZbError("invalid_geometry", "geometria ma błędy, które zepsułyby kompilację; świat nie został zmieniony", {"problems": errors[:50]})
            seconds = {}
            result_file, triangles, inserted, engine_report = self._compile_source(ws, lighting, mode, timeout, seconds)
            clock = time.perf_counter()
            report = self._install_geometry(result_file)
            self._geometry_of[self.revision] = self.revision
            self._workspace_base = self.revision
            seconds["install"] = round(time.perf_counter() - clock, 1)
            return self._compile_report(ws, problems, report, engine_report, mode, lighting, triangles, inserted, seconds)

    def _compile_source(self, ws, lighting, mode, timeout, seconds, changeset=None):
        """Kompiluje warsztat do pliku roboczego; świat w sesji się nie zmienia. changeset: plik zmian obiektów, których światła mają już świecić.
        Zwraca (plik, trójkąty, wstawione wierzchołki, raport silnika)."""
        timeout = self._stage_timeout(timeout, len(ws.faces))
        clock = time.perf_counter()

        def lap(name):
            nonlocal clock
            now = time.perf_counter()
            seconds[name] = round(now - clock, 1)
            clock = now

        prepared, inserted = geometry.close_t_junctions(list(ws.faces.values()))
        mesh_file = self._session_dir / "compile.3DS"
        triangles = geometry.write_3ds(mesh_file, prepared, ws.textures)
        lap("prepare")

        compiled = self._geometry_file("compiled")
        host = self._session_dir / "compile-host.ZEN"
        _remove(host)
        try:
            self._read("export_preview", output=str(host))
        except ZbError as e:
            _remove(mesh_file)
            if e.code != "mesh_reserialization_blocked":
                raise
            raise ZbError(e.code, "stan skompilowanej siatki jest nieznany, więc kompilator nie może jej wczytać; "
                          "otwórz świat ponownie, a zmiany materiałów i UV wykonaj jeszcze raz", e.details) from None
        used = {f.material.upper() for f in ws.faces.values()}
        properties = {name: dict(fields) for name, fields in ws.properties.items() if name in used}
        for name, texture in ws.textures.items():
            # 3DS bez tekstury nic silnikowi nie mówi: materiał świata o tej nazwie zachowałby starą teksturę mimo jej usunięcia w warsztacie.
            if not texture and name.upper() in used and geometry.texture_for(name):
                properties.setdefault(name.upper(), {})["remove_texture"] = True
        self._invalidate_preview()
        try:
            engine_report = self._compile_stage("geometry", lambda: self.engine.compile_mesh(host, mesh_file, mode, compiled, timeout, properties))
        finally:
            _remove(mesh_file)
            _remove(host)
        lap("compile")
        if engine_report.get("bsp_nodes") is not None and int(engine_report["bsp_nodes"]) <= 1:
            # Drzewo BSP z jednym liściem: silnik kończy się naruszeniem dostępu (0x0052DFF0) przy wczytaniu takiego świata,
            # więc oświetlenie i podgląd nie mogą się udać. Odmowa od razu zamiast kilku minut prób z restartem gry.
            self._drop_geometry_file(compiled)
            raise ZbError("geometry_too_simple", "geometria jest zbyt prosta: drzewo BSP ma jeden liść, a Gothic nie potrafi wczytać takiego świata; dodaj więcej ścian "
                          "(np. podłogę i budynek); świat nie został zmieniony", {"polygons": engine_report.get("polygons"), "bsp_nodes": engine_report.get("bsp_nodes")})
        try:  # przed światłem: silnik wczytuje już pełne drzewo
            engine_report["bsp_repair"] = bsptree.repair(compiled)
        except (bsptree.BspError, struct.error, IndexError, OSError) as e:  # nieznany zapis: wynik kompilatora zostaje bez zmian, ale raport to mówi
            engine_report["bsp_repair"] = {"error": str(e)}
        lap("bsp")

        result_file = compiled
        if lighting != "none":
            combined = self._session_dir / "compile-combined.ZEN"
            _remove(combined)
            self._combine(compiled, combined, changeset)
            result_file = self._geometry_file("lit")
            try:
                self._light_stage(combined, lambda: self._combine(compiled, combined, changeset), lighting, result_file, timeout)
            finally:
                _remove(combined)
                self._drop_geometry_file(compiled)
            engine_report["light_repair"] = _patch_light(result_file)
            lap("lighting")
        return result_file, triangles, inserted, engine_report

    def _compile_report(self, ws, problems, report, engine_report, mode, lighting, triangles, inserted, seconds):
        expected = set(ws.summary()["portal_sectors"])
        found = {s["name"].upper() for s in report["bsp"]["sectors"]}
        warnings = [p for p in problems if p["severity"] == "warning"][:50]
        for name in sorted(expected - found):
            warnings.append({"severity": "warning", "problem": "sector_not_created", "sector": name,
                             "hint": "portal nazywa ten sektor, ale kompilator go nie utworzył; sprawdź orientację portalu i czy ściany pomieszczenia łączą się krawędziami"})
        repair = engine_report.get("bsp_repair") or {}
        if repair.get("error") or repair.get("orphans", 0) != repair.get("repaired", 0):
            warnings.append({"severity": "warning", "problem": "bsp_orphans", "detail": repair,
                             "hint": "kompilator silnika mógł zgubić ściany (nie należą do żadnego liścia BSP), a naprawa się nie udała; w terenie może być dziura"})
        return {"revision": self.revision, "mode": mode, "lighting": lighting,
                "source": {"faces": len(ws.faces), "triangles": triangles, "t_junction_vertices": inserted},
                "compiled": {"polygons": report["geometry"]["polygons"], "vertices": report["geometry"]["vertices"],
                             "lightmaps": report["geometry"]["lightmaps"], "materials": report["geometry"]["materials"],
                             "bsp_nodes": report["bsp"]["nodes"], "bsp_leaves": report["bsp"]["leaves"],
                             "sectors": [{"name": s["name"], "portals": s["portals"]} for s in report["bsp"]["sectors"]],
                             "materials_kept": engine_report.get("materials_kept"), "bsp_repair": engine_report.get("bsp_repair"), "light_repair": engine_report.get("light_repair")},
                "warnings": warnings, "seconds": seconds}

    FEATHER = 400.0

    def compile_lighting(self, quality="low", timeout=None, region=None, feather=None):
        """region: tylko wskazane miejsce, z pasem przejściowym feather na zewnątrz niego, bez szwu. Taki wynik jest roboczy (lighting.final=false)."""
        with self._lock:
            self._require_world()
            _check_choice("quality", quality, LIGHTING[1:])
            box = asked = _light_box(region)
            if feather is not None and (box is None or isinstance(feather, bool) or not isinstance(feather, (int, float)) or not 0 <= feather <= 10000):
                raise ZbError("invalid_params", "feather: szerokość pasa przejściowego 0..10000, tylko razem z region", {"feather": feather})
            feather = self.FEATHER if feather is None else float(feather)
            if box is not None:  # region dostaje w całości nowe światło, a przejście w stare leży na zewnątrz niego
                box = tuple(v - feather for v in box[0]), tuple(v + feather for v in box[1])
            polygons = self._read("geometry_summary")["polygons"]
            if not polygons:
                raise ZbError("no_compiled_geometry", "świat nie ma skompilowanej geometrii; najpierw compile_geometry")
            timeout = self._stage_timeout(timeout, polygons)
            started = time.perf_counter()
            host = self._session_dir / "compile-combined.ZEN"
            _remove(host)
            self._read("export_preview", output=str(host))
            self._invalidate_preview()
            lit = self._geometry_file("lit")
            try:
                engine_report = self._light_stage(host, lambda: self._read("export_preview", output=str(host)), quality, lit, timeout, box, feather if box is not None else 0)
            finally:
                _remove(host)
            light_repair = _patch_light(lit) if box is None else None  # poza regionem nic nie może się zmienić
            geometry_id = self._geometry_id()
            regions = [] if box is None else [*self._light_regions(), {"min": [round(v, 3) for v in asked[0]], "max": [round(v, 3) for v in asked[1]], "quality": quality}]
            report = self._install_geometry(lit, regions)
            self._geometry_of[self.revision] = geometry_id  # postać źródłowa się nie zmienia, warsztat zostaje aktualny
            result = {"revision": self.revision, "quality": quality, "lightmaps": report["geometry"]["lightmaps"],
                      "seconds": round(time.perf_counter() - started, 1), "lighting": self._light_note(), "light_repair": light_repair}
            if box is not None:
                result["region"] = {"min": [round(v, 3) for v in asked[0]], "max": [round(v, 3) for v in asked[1]], "feather": feather}
                # Raport wtyczki: ile rogów poza pudłem zapamiętano i przywrócono (G-10).
                src = engine_report or {}
                src = src.get("result", src) if isinstance(src, dict) else {}
                result["engine"] = {k: v for k, v in src.items() if k not in ("ok", "command")}
            return result

    # ------------------------------------------------------- pomocnicze

    @staticmethod
    def _stage_timeout(timeout, polygons):
        """Limit czasu jednego etapu. Bez podanej wartości rośnie z wielkością świata.

        Zmierzone na wolnym komputerze (2 rdzenie 1,65 GHz): NEWWORLD, 461 tys. wielokątów, siatka 40-50 minut, oświetlenie z zapisem do 86 minut.
        0,03 s na wielokąt daje mu ok. 3 h 50 min, a małemu światu zostawia 15 minut."""
        if timeout is None:
            return max(900, math.ceil(polygons * 0.03))
        if timeout < 1:
            raise ZbError("invalid_params", "timeout musi być dodatni (sekundy)", {"timeout": timeout})
        return timeout

    def _geometry_file(self, kind):
        self._session_dir.mkdir(parents=True, exist_ok=True)
        path = self._session_dir / f"geometry-{kind}-{self._next_revision}.ZEN"
        _remove(path)
        self._geometry_files.append(path)
        return path

    def _drop_geometry_file(self, path):
        _remove(path)
        if path in self._geometry_files:
            self._geometry_files.remove(path)

    def _invalidate_preview(self):
        self._binding = None
        self._preview_revision = None
        self._preview_error = None

    def _compile_stage(self, stage, action):
        self._compile_state = {"stage": stage, "started": time.time()}
        self._compile_cancelled = False
        try:
            return self._compile_stage_run(stage, action)
        finally:
            self._compile_state = None
            self._compile_cancelled = False

    def _light_stage(self, world, make_again, *arguments):
        """Oświetlenie z jednym ponowieniem po awarii gry. Gra zabiera (przenosi) plik świata przy pierwszej próbie, więc druga potrzebuje nowego."""
        def light():
            if not world.is_file():
                make_again()
            return self.engine.compile_lighting(world, *arguments)
        return self._compile_stage("lighting", light)

    def _compile_stage_run(self, stage, action):
        try:
            try:
                return action()
            except EngineLost as e:
                if stage != "lighting" or self._compile_cancelled or e.timed_out:
                    raise  # po przekroczeniu limitu ponowienie trwałoby tyle samo i skończyło się tak samo
                # Obserwacja z testu na NEWWORLD: silnik zakończył się awarią po 400 s, a identyczne ponowienie przeszło (przyczyna niepotwierdzona,
                # prawdopodobnie brak pamięci przy równoległym obciążeniu). Oświetlenie nie zmienia sesji, więc jedno automatyczne ponowienie jest bezpieczne.
                self._compile_retry_reason = str(e)
                self.engine.stop()
                return action()
        except EngineLost as e:
            self.engine.stop()
            if self._compile_cancelled:
                raise ZbError("compile_cancelled", "kompilację przerwano poleceniem compile_cancel; świat w sesji nie został zmieniony", {"stage": stage}) from None
            if e.timed_out:
                raise ZbError("compile_timeout", "etap kompilacji przekroczył limit czasu, a silnik nadal liczył; świat w sesji nie został zmieniony. Powtórz z większym timeout",
                              {"stage": stage, "reason": str(e)}) from None
            raise ZbError("compile_failed", "silnik przerwał pracę podczas kompilacji; świat w sesji nie został zmieniony, a gra uruchomi się ponownie przy następnym poleceniu",
                          {"stage": stage, "reason": str(e), "engine_log": self.engine.log_tail()})
        except ZbError as e:
            self.engine.stop()
            raise ZbError("compile_failed", "kompilacja nie powiodła się; świat w sesji nie został zmieniony",
                          {"stage": stage, "reason": e.message, "cause": e.code, "engine_log": self.engine.log_tail()})

    def _combine(self, compiled, output, changeset=None):
        """Kopia bieżącego świata z podmienioną geometrią, w osobnej sesji backendu: sesja agenta zostaje nietknięta."""
        base = self._session_dir / "compile-base.ZEN"
        _remove(base)
        self._read("export_preview", output=str(base))
        other = None
        try:
            other = self.offline.call("open_world", path=str(base))["session"]
            self.offline.call("begin_edit", session=other)
            self.offline.call("replace_world_geometry", session=other, source=str(compiled))
            if changeset:
                self.offline.call("changeset_apply", session=other, path=str(changeset), on_conflict="abort")
            self.offline.call("export_preview", session=other, output=str(output))
        except BackendLost as e:
            other = None
            self._recover(str(e))
            raise ZbError("backend_recovered", "backend offline uległ awarii podczas składania świata do oświetlenia i został odtworzony; świat nie został zmieniony")
        finally:
            if other is not None:
                self.offline.call("rollback_edit", session=other)
                self.offline.call("close_world", session=other)
            _remove(base)

    def _install_geometry(self, path, light=None):
        try:
            result = self._call_changing("replace_world_geometry", {"source": str(path)})
        except ZbError:
            self._drop_geometry_file(path)
            raise
        self._log.append(("replace_world_geometry", {"source": str(path)}), light=light)
        self._advance(None)
        self._light_regions_of[self.revision] = light or []
        return result


def _check_choice(name, value, allowed):
    if value not in allowed:
        raise ZbError("invalid_params", f"{name}: jedna z wartości {', '.join(allowed)}", {"param": name, "allowed": list(allowed)})


def _remove(path):
    try:
        os.remove(Path(path))
    except FileNotFoundError:
        pass
