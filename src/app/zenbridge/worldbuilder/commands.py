"""Polecenia wb_* i library_*: plan powstaje bez zmiany świata, a zastosowanie go jest jedną rewizją (siatka, obiekty i WayNet razem)."""
import hashlib
import json
import math
import os
import re
import time
from collections import Counter, defaultdict, deque
from pathlib import Path

from .. import bsptree, geometry, lightnote
from ..errors import BackendLost, ZbError
from ..imaging import rgb_to_png
from . import architecture, furnish, island, knowledge, loot, mine, openings, playtest, rebuild, remake, rules, secrets, transplant
from .assets import Models
from .mesh import Mesh, newell

VERSION = 23  # zmiana wyniku przy tym samym ziarnie = nowa wersja; trafia do pochodzenia planu
KEPT_PLANS = 3
SPECS = {
    "island": {
        "description": "Cała wyspa: teren z górami, rzeką i plażą, osada z umeblowanymi domami, drogi, roślinność, WayNet oraz port, krypta i jaskinia.",
        "params": {
            "seed": {"type": "integer", "min": 0, "max": 2 ** 31 - 1, "required": True, "description": "ziarno; to samo ziarno i parametry dają ten sam plan"},
            "radius": {"type": "number", "min": 13000, "max": 18000, "default": 15500, "description": "promień wyspy w centymetrach"},
            "peak": {"type": "number", "min": 1500, "max": 9000, "default": 5200, "description": "wysokość gór ponad wzgórza"},
            "houses": {"type": "integer", "min": 1, "max": 9, "default": 7, "description": "ile domów próbować postawić wokół placu; domy kolidujące z drogą odpadają"},
            "features": {"type": "array", "values": ["port", "crypt", "cave", "ruin", "smithy", "alchemy", "tower", "castle", "mine"], "default": ["port", "crypt", "cave", "ruin", "smithy", "alchemy", "tower", "castle", "mine"], "description": "dodatkowe miejsca; smithy to kuźnia, alchemy to stół alchemiczny w jednym z domów, tower to wieża strażnicza z drabiną na skraju osady, castle to zamek z bramą na dźwignię, murami i donżonem, mine to kopalnia z rudą"},
            "furnishing": {"type": "number", "min": 0, "max": 2, "default": 1, "description": "zagęszczenie wyposażenia domów i piwnic; 1 = połowa listy dodatków, 2 = wszystkie, na które jest miejsce"},
            "doors": {"type": "number", "min": 0, "max": 1, "default": 0.6, "description": "udział domów z drzwiami; pozostałe stoją otworem jak większość domów w NEWWORLD. Chaty drzwi nie mają"},
            "secrets": {"type": "integer", "min": 0, "max": 9, "default": 5, "description": "ile sekretów: komora za ruchomą ścianą w krypcie, skrzynia na najwyższym dostępnym miejscu i schowki niewidoczne z drogi; raport podaje pozycje i drogę do każdego"},
            "items": {"type": "number", "min": 0, "max": 3, "default": 1, "description": "zagęszczenie przedmiotów do podniesienia: zioła i grzyby w terenie, jedzenie i naczynia w domach. 1 = jak w OLDWORLD, 0 = bez przedmiotów"},
            "loot_value": {"type": "number", "min": 0.2, "max": 5, "default": 1, "description": "wartość zawartości skrzyń względem oryginału; najcenniejsze są krypta i ruina"},
            "locked_chests": {"type": "number", "min": 0, "max": 1, "default": 0.68, "description": "udział skrzyń zamkniętych na wytrych; wytrychy leżą w otwartych skrzyniach"},
        }}}


def check_spec(spec):
    """Specyfikacja z wartościami domyślnymi albo błąd ze wskazaniem pola."""
    if not isinstance(spec, dict) or spec.get("type") not in SPECS:
        raise ZbError("invalid_spec", "specyfikacja wymaga pola type", {"field": "type", "allowed": sorted(SPECS)})
    params = SPECS[spec["type"]]["params"]
    unknown = sorted(set(spec) - set(params) - {"type"})
    if unknown:
        raise ZbError("invalid_spec", "nieznane pola specyfikacji: " + ", ".join(unknown), {"unknown": unknown, "allowed": sorted(params)})
    out = {"type": spec["type"]}
    for name, rule in params.items():
        value = spec.get(name)
        if value is None:
            if rule.get("required"):
                raise ZbError("invalid_spec", f"brak pola {name}", {"field": name})
            out[name] = rule["default"]
            continue
        if rule["type"] == "array":
            valid = isinstance(value, list) and all(isinstance(v, str) and v in rule["values"] for v in value) and len(set(value)) == len(value)
        else:
            valid = isinstance(value, int if rule["type"] == "integer" else (int, float)) and not isinstance(value, bool) and rule["min"] <= value <= rule["max"]
        if not valid:
            raise ZbError("invalid_spec", f"niepoprawna wartość pola {name}", {"field": name, "value": value, **{k: rule[k] for k in ("min", "max", "values") if k in rule}})
        out[name] = value
    return out


def components(names, edges):
    near, left, sizes = defaultdict(set), set(names), []
    for a, b in edges:
        near[a].add(b)
        near[b].add(a)
    while left:
        queue, size = deque([left.pop()]), 1
        while queue:
            for q in near[queue.popleft()] & left:
                left.discard(q)
                queue.append(q)
                size += 1
        sizes.append(size)
    return sorted(sizes, reverse=True)


class _Assets:
    """Odczyt zasobów przez backend w postaci, której oczekuje Models."""

    def __init__(self, core, folder):
        self.core, self.folder = core, folder

    def call(self, command, **params):
        if "output" in params:
            params["output"] = str(self.folder / params["output"])
        return self.core._read(command, **params)


class WorldBuilderCommands:
    def _wb_reset(self):
        self._wb_plans = {}
        self._wb_models = self._wb_items = None
        self._wb_applied = {}  # rewizja -> pochodzenie planu

    def _wb_plan(self, plan):
        entry = self._wb_plans.get(plan)
        if entry is None:
            made = next((self._wb_applied[r] for r in reversed(self._revisions[:self._cursor + 1]) if r in self._wb_applied), None) if self._wb_applied else None
            hint = {} if not made else {"spec": made["spec"], "same_generator": made["generator_version"] == VERSION}
            raise ZbError("plan_not_found", "nie ma planu o tym identyfikatorze; plany znikają po zamknięciu programu, więc powtórz wb_plan z tą samą specyfikacją"
                          + (" (podana w spec)" if made else ""), {"plan": plan, "available": list(self._wb_plans), **hint})
        return entry

    def _wb_load_models(self):
        """Wymiary wszystkich modeli generatora. Brak modelu to błąd przed generowaniem, a nie w jego połowie."""
        if self._wb_models is None:
            folder = Path(self.config.work_dir) / "exports"
            folder.mkdir(parents=True, exist_ok=True)
            if not self._read("asset_list", limit=1)["entries"]:
                self.backend_command("asset_mount_game", {"game_dir": str(self.config.game_dir)})
            models = Models(_Assets(self, folder), folder)
            missing = []
            for visual in island.visuals():
                try:
                    models.get(visual)
                except KeyError:
                    missing.append(visual)
            if missing:
                raise ZbError("assets_missing", "w zasobach gry brakuje modeli używanych przez generator", {"visuals": missing})
            self._wb_models = models
        return self._wb_models

    def _wb_load_items(self, models):
        """{instancja: {value, visual}} przedmiotów, których może użyć generator, ze skryptów gry użytkownika. Czytanie trwa ok. minuty, więc wynik zostaje na dysku."""
        if self._wb_items is not None:
            return self._wb_items
        scripts = Path(self.config.game_dir) / "_work" / "Data" / "Scripts" / "_compiled" / "GOTHIC.DAT"
        if not scripts.is_file():
            raise ZbError("scripts_missing", "brak skryptów gry; łupy wymagają pliku GOTHIC.DAT", {"path": str(scripts)})
        names = sorted({*loot.instances(), *secrets.instances(), *mine.instances()})
        key = hashlib.sha256(scripts.read_bytes() + json.dumps(names).encode()).hexdigest()
        store = Path(self.config.work_dir) / "library" / "items.json"
        try:
            saved = json.loads(store.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        if saved.get("key") != key:
            self.backend_command("script_load", {"path": str(scripts)})
            found = {}
            for name in names:
                try:
                    fields = self._read("script_instance", name=name, dat=str(scripts))["fields"]
                except ZbError as e:
                    if e.code != "script_instance_not_found":
                        raise
                    continue
                if fields.get("VISUAL"):
                    found[name] = {"value": int(fields.get("VALUE") or 0), "visual": fields["VISUAL"].upper()}
            saved = {"key": key, "items": found}
            store.parent.mkdir(parents=True, exist_ok=True)
            store.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
        usable = {}
        for name, item in saved["items"].items():
            try:
                models.get(item["visual"])
                usable[name] = item
            except KeyError:
                pass
        self._wb_items = usable
        return usable

    # ------------------------------------------------------------- plan

    def wb_types(self):
        return {"types": [{"type": name, **entry} for name, entry in SPECS.items()], "generator_version": VERSION}

    def wb_plan(self, spec):
        """Świat się nie zmienia. Wyliczenie trwa ok. 2 minut i nie blokuje innych poleceń; postęp pokazuje operation_progress."""
        spec = check_spec(spec)
        with self._lock:
            self._require_world()
            if getattr(self, "_operation", None) is not None:
                raise ZbError("busy", "trwa inna długa operacja", {"operation": self._operation["operation"]})
            models = self._wb_load_models()
            info = self._wb_load_items(models)
            self._op_begin("wb_plan")
        started = time.perf_counter()
        try:
            arguments = {k: v for k, v in spec.items() if k not in ("type", "seed", "secrets")}
            arguments["secret_places"] = spec["secrets"]
            plan = island.generate(spec["seed"], models, item_info=info, progress=self._op_stage, **{**arguments, "features": tuple(arguments["features"])})
            self._op_stage("reguły silnika")
            broken = rules.check(plan)
            plan.report["rules"] = {"checked": len(rules.RULES), "broken": broken}
            plan.report["problems"] += [f"{b['code']} ({b['count']}): {b['why']}; np. {b['examples'][0]['what']}" for b in broken]
        finally:
            timing = self._op_end()
        changes = plan.changeset()
        identity = hashlib.sha256(json.dumps([VERSION, spec], sort_keys=True).encode()).hexdigest()[:10]
        content = hashlib.sha256()
        for face in plan.mesh.faces:
            content.update(repr(face).encode())
        content.update(json.dumps(changes["ops"], sort_keys=True).encode())
        entry = {"id": identity, "spec": spec, "plan": plan, "changes": changes, "sha256": content.hexdigest(),
                 "sectors": sorted({s for f in plan.mesh.faces if f[0].startswith("P:") for s in f[0][2:].split("_") if s})}
        with self._lock:
            self._wb_plans.pop(identity, None)
            self._wb_plans[identity] = entry
            while len(self._wb_plans) > KEPT_PLANS:
                self._wb_plans.pop(next(iter(self._wb_plans)))
        return {**self._wb_summary(entry), "seconds": round(time.perf_counter() - started, 1), "timing": timing}

    @staticmethod
    def _wb_summary(entry):
        plan = entry["plan"]
        report = {k: (dict(v) if isinstance(v, Counter) else v) for k, v in plan.report.items() if k not in ("problems", "seed", "interaction_points")}
        return {"plan": entry["id"], "spec": entry["spec"], "generator_version": VERSION, "sha256": entry["sha256"], "problems": plan.report["problems"],
                "faces": len(plan.mesh.faces), "objects": len(plan.ops), "waypoints": len(plan.points), "edges": len(plan.edges), "sectors": entry["sectors"],
                "goals": playtest.goals(plan), "report": report}

    def wb_plan_view(self, plan, name="wb-plan", size=640):
        """Mapa planu z góry: rzeźba, woda, drogi (WayNet), budowle i pozycje celów."""
        entry = self._wb_plan(plan)
        if not 128 <= size <= 1600:
            raise ZbError("invalid_params", "size: 128..1600", {"size": size})
        path = self._screens_path(name)
        path.write_bytes(rgb_to_png(size, size, island.map_image(entry["plan"], size)))
        half = entry["plan"].terrain.half
        return {"path": str(path), "width": size, "height": size, "world_min": [-half, -half], "world_max": [half, half],
                "legend": "góra obrazu to +Z, prawo to +X; niebieska linia na lądzie: rzeka, żółte linie: WayNet, czerwone koła: budowle"}

    # ----------------------------------------------------- zastosowanie

    def wb_apply(self, plan, lighting="low", timeout=None):
        """Siatka, obiekty i WayNet planu jako JEDNA rewizja. Do ostatniego kroku świat się nie zmienia, także po awarii gry."""
        with self._lock:
            entry = self._wb_plan(plan)
            self._require_world()
            if lighting not in ("none", "vertex", "low", "mid", "hi"):
                raise ZbError("invalid_params", "lighting: none, vertex, low, mid albo hi", {"lighting": lighting})
            problems = entry["plan"].report["problems"]
            if problems:
                raise ZbError("plan_has_problems", "plan ma problemy, których kompilacja nie naprawi; zmień specyfikację", {"problems": problems})
            polygons, objects = self._read("geometry_summary")["polygons"], self._read("find_vobs", limit=1)["total_matches"]
            if polygons or objects or self._read("waynet_export")["nodes"]:
                raise ZbError("world_not_empty", "plan wyspy tworzy cały świat i wymaga pustego; utwórz go przez new_world", {"polygons": polygons, "objects": objects})
            mesh = geometry.SourceMesh()
            obj = self._session_dir / "wb-plan.obj"
            generated = entry["plan"]
            try:
                generated.mesh.write_obj(obj, {f[0]: island.TEXTURES.get(f[0], "" if f[0].startswith("P:") else f[0] + ".TGA") for f in generated.mesh.faces})
                geometry.read_obj(obj, mesh)
            finally:
                for leftover in (obj, obj.with_suffix(".mtl")):
                    leftover.unlink(missing_ok=True)
            used = {f[0] for f in generated.mesh.faces}
            for material, properties in island.PROPERTIES.items():
                if material in used:
                    mesh.set_properties(material, properties)
            faults = mesh.validate()
            if any(p["severity"] == "error" for p in faults):
                raise ZbError("invalid_geometry", "siatka planu ma błędy (błąd generatora); świat nie został zmieniony", {"problems": faults[:50]})
            changeset = self._geometry_file("changeset")
            changeset.write_text(json.dumps(entry["changes"]), encoding="utf-8")
            seconds, lit = {}, None
            try:
                lit, triangles, inserted, engine_report = self._compile_source(mesh, lighting, "outdoor", timeout, seconds, changeset)
                clock = time.perf_counter()
                result = self._wb_commit_once(changeset, lit)
            except (ZbError, BackendLost):
                self._drop_geometry_file(changeset)
                if lit is not None:
                    self._drop_geometry_file(lit)
                raise
            origin = {"spec": entry["spec"], "generator_version": VERSION, "plan_sha256": entry["sha256"]}
            self._log.append(("__wb_apply__", {"changeset": str(changeset), "source": str(lit), "origin": origin}))
            self._advance(None)
            self._geometry_of[self.revision] = self.revision
            self._light_regions_of[self.revision] = []
            self._workspace, self._workspace_base = mesh, self.revision
            self._wb_applied[self.revision] = origin
            seconds["install"] = round(time.perf_counter() - clock, 1)
            report = self._compile_report(mesh, faults, result["geometry"], engine_report, "outdoor", lighting, triangles, inserted, seconds)
            return {**report, "plan": entry["id"], "objects": len(generated.ops), "waypoints": len(generated.points), "edges": len(generated.edges),
                    "undo_steps": 1, "next": "wb_check, refresh_preview, wb_playtest, save_world"}

    def _wb_commit_once(self, changeset, source):
        try:
            return self._wb_commit(str(changeset), str(source))
        except BackendLost as e:
            self._recover(str(e))
            raise ZbError("backend_recovered", "backend offline uległ awarii i został odtworzony do stanu sprzed wb_apply; plan nie został zastosowany", {"revision": self.revision})

    def _wb_commit(self, changeset, source, origin=None):
        """Obiekty, WayNet i siatka w jednym atomowym kroku undo backendu. Używane też przy odtwarzaniu sesji; origin jest tylko w dzienniku."""
        reply = self._backend_call("batch", {"atomic": True, "single_undo": True, "commands": [
            {"command": "changeset_apply", "params": {"path": changeset, "on_conflict": "abort"}},
            {"command": "replace_world_geometry", "params": {"source": source}}]})
        failed = next((r for r in reply["results"] if not r.get("ok")), None)
        if failed is not None:
            error = failed.get("error", {})
            raise ZbError(error.get("code", "apply_failed"), "nie udało się zastosować planu; świat nie został zmieniony: " + str(error.get("message")), error.get("details"))
        return {"geometry": reply["results"][1]["result"]}

    # -------------------------------------------------------- kontrola

    def wb_check(self, plan):
        """Czy otwarty świat odpowiada planowi: sektory, liczby obiektów i punktów, spójność WayNetu, bryły obiektów."""
        with self._lock:
            entry = self._wb_plan(plan)
            self._require_world()
            generated, problems = entry["plan"], []

            def expect(code, wanted, found):
                if wanted != found:
                    problems.append({"code": code, "expected": wanted, "found": found})
            expect("sectors", entry["sectors"], sorted(s["name"].upper() for s in self._read("bsp_summary")["sectors"]))
            expect("objects", len(generated.ops), self._read("find_vobs", limit=1)["total_matches"])
            net = self._read("waynet_export")
            expect("waypoints", len(generated.points), len(net["nodes"]))
            expect("edges", len(generated.edges), len(net["edges"]))
            parts = components([n["name"] for n in net["nodes"]], [(e["a"], e["b"]) for e in net["edges"]])
            expect("waynet_components", 1, len(parts))
            # woda przecinająca pomieszczenie: kompilator przypisuje wtedy całą taflę do jego sektora, więc widać ją tylko przez drzwi
            for name in sorted(m["name"] for m in self._read("list_materials")["items"] if m["name"].upper().startswith("S:") and m["name"].upper().endswith(("_ZB_SEA", "_ZB_RIVER"))):
                problems.append({"code": "water_in_room", "material": name})
            copy = self._session_dir / "check-bsp.ZEN"  # ściany spoza drzewa BSP są niewidoczne w grze, choć siatka jest kompletna
            copy.unlink(missing_ok=True)
            try:
                self._read("export_preview", output=str(copy))
                expect("polygons_outside_bsp", 0, len(bsptree.orphans(copy)))
            finally:
                copy.unlink(missing_ok=True)
            findings = self._read("diagnose_world", limit=50)
            problems += [{"code": "diagnose_world", "finding": f} for f in findings["findings"] if f.get("severity") == "error"]
            return {"ok": not problems, "problems": problems, "sectors": len(entry["sectors"]), "waynet_components": parts, "diagnose_findings": findings["total"],
                    "diagnose_codes": dict(Counter(f["code"] for f in findings["findings"]))}

    def wb_playtest(self, plan, goals=None):
        """Postać idzie w silniku z osady do każdego celu, po WayNecie i z kolizjami. Wymaga refresh_preview na zapisanym lub bieżącym świecie."""
        entry = self._wb_plan(plan)
        known = playtest.goals(entry["plan"])
        wanted = known if goals is None else list(goals)
        unknown = [g for g in wanted if g not in known]
        if unknown:
            raise ZbError("invalid_params", "nieznane cele; lista jest w wyniku wb_plan (goals)", {"unknown": unknown[:20], "available": known})
        with self._lock:
            self._require_preview()
            if self._preview_state()["state"] != "current":
                raise ZbError("preview_stale", "podgląd nie pokazuje bieżącej rewizji; wywołaj refresh_preview")
        return playtest.run(self.engine_command, entry["plan"], wanted)

    # ------------------------------------------------- przebudowa istniejących budynków

    def _wb_index(self, ws):
        """Indeks ścian warsztatu; liczony ponownie dopiero po zmianie zestawu ścian."""
        key = (id(ws), len(ws.faces), max(ws.faces, default=0))
        if getattr(self, "_wb_index_key", None) != key:
            self._wb_index_key, self._wb_index_value = key, rebuild.Index([f.to_json() for f in ws.faces.values()])
        return self._wb_index_value

    def wb_openings(self, kind="window", sector=None, near=None, radius=2000.0, limit=10):
        """Świat i warsztat się nie zmieniają. Promienie pochodzą ze skompilowanego świata, więc warsztat musi mu odpowiadać."""
        with self._lock:
            ws = self._ws()
            if kind not in openings.KINDS:
                raise ZbError("invalid_params", "kind: window albo door", {"kind": kind, "allowed": sorted(openings.KINDS)})
            if sector is None and near is None:
                raise ZbError("invalid_params", "podaj sector (nazwa pomieszczenia) albo near (punkt [x,y,z])")
            if near is not None and (len(near) != 3 or not 100 <= radius <= 10000):
                raise ZbError("invalid_params", "near: [x,y,z], radius: 100..10000", {"near": near, "radius": radius})
            if self._workspace_base != self._geometry_id():
                raise ZbError("stale_workspace", "warsztat nie odpowiada geometrii świata; wywołaj ponownie geometry_open")
            index = self._wb_index(ws)

            def ray(origin, direction):
                hit = self._read("raycast", origin=list(origin), direction=list(direction))
                return (hit["distance"], hit["material"], not hit["front_face"]) if hit["hit"] else None  # front_face: trafienie od strony niewidocznej (E22)
            def objects(lo, hi):
                hits = self._read("find_in_box", min=list(lo), max=list(hi), intersect=True, limit=200)["objects"]
                solid = [(o["id"], (o.get("visual") or "").upper()) for o in hits if o["type"] != "zCVobLevelCompo"]
                return [(i, v, lo, hi) for i, v in solid if v.endswith((".3DS", ".ASC", ".MDS", ".MMS")) and "PLANT" not in v and "GRASS" not in v]
            walls = openings.candidates(index.faces, near, radius)
            places = openings.find(index, walls, kind, ray, sector, max(1, min(int(limit), 50)), objects)
            self._wb_places = {f"place:{n}": p for n, p in enumerate(places)}
            return {"kind": kind, "walls_checked": len(walls), "places": [{"place": k, **p} for k, p in self._wb_places.items()],
                    "hint": "wb_cut_opening wycina otwór w warsztacie, a compile_geometry zapisuje zmiany w świecie jako jedną rewizję"}

    def wb_cut_opening(self, place):
        """Zmienia tylko warsztat; geometry_undo cofa całe wycięcie."""
        with self._lock:
            ws = self._ws()
            wanted = getattr(self, "_wb_places", {}).get(place)
            if wanted is None:
                raise ZbError("place_not_found", "nie ma takiego miejsca; identyfikatory podaje ostatnie wb_openings", {"place": place})
            made = openings.cut(self._wb_index(ws), wanted)
            if made is None:
                raise ZbError("wall_changed", "mur w tym miejscu zmienił się od wyszukania; wywołaj ponownie wb_openings", {"place": place})
            removed, faces = made

            def change(ws):
                ws.remove([ws.faces[i] for i in removed])
                ids = [ws.add_face(m, [list(p) for p in points], None, [list(t) for t in uv]) for m, points, uv in faces]
                return {"place": place, "removed": len(removed), "added": len(ids), "portals": [m for m, _, _ in faces if m.startswith("P:")]}
            return self._edit(change)

    # ------------------------------------------------- fragmenty innych światów

    def wb_fragment(self, path, sector, include=None, margin=140.0):
        """Otwarty świat się nie zmienia. Fragment żyje w pamięci programu do zamknięcia świata."""
        with self._lock:
            self._require_world()
            source = self._source_path(path)
            if not 40 <= margin <= 600:
                raise ZbError("invalid_params", "margin: 40..600", {"margin": margin})
            self._session_dir.mkdir(parents=True, exist_ok=True)
            blank, sessions = self._session_dir / "fragment-empty.ZEN", []
            named, plain = self._session_dir / "fragment-named.obj", self._session_dir / "fragment-plain.obj"
            blank.write_text(self.EMPTY_WORLD, encoding="ascii", newline="\n")
            try:
                for p in (blank, source):
                    sessions.append(self._read_session_free("open_world", path=str(p))["session"])
                integrity = self.offline.call("source_integrity", session=sessions[1])
                if not integrity["ok"]:
                    raise ZbError("reader_errors_unresolved", "świat źródłowy nie został odczytany w całości", {"losses": integrity["losses"][:20]})
                meshes = []
                for obj, stripped in ((named, False), (plain, True)):
                    for f in (obj, obj.with_suffix(".mtl")):
                        f.unlink(missing_ok=True)
                    self.offline.call("export_mesh_obj", session=sessions[1], output=str(obj), normals=False, source=stripped)
                    mesh = geometry.SourceMesh()
                    geometry.read_obj(obj, mesh, exact_textures=True)
                    meshes.append(mesh)
                changes = self.offline.call("changeset_create", base_session=sessions[0], target_session=sessions[1], include_waynet=True)["ops"]
                materials = {m["name"].upper(): m for m in self.offline.call("list_materials", session=sessions[1])["items"]}
            finally:
                if self.offline.running:
                    for s in sessions:
                        self.offline.call("close_world", session=s)
                for f in (blank, named, plain, named.with_suffix(".mtl"), plain.with_suffix(".mtl")):
                    f.unlink(missing_ok=True)
            inside = [f for f in meshes[0].faces.values() if (openings.room_of(f.material) or "").upper() == sector.upper()]
            if not inside:
                rooms = sorted({openings.room_of(f.material) for f in meshes[0].faces.values()} - {None})
                raise ZbError("sector_not_found", "świat źródłowy nie ma takiego pomieszczenia", {"sector": sector, "available": rooms[:200]})
            lo = [min(p[a] for f in inside for p in f.points) for a in range(3)]
            hi = [max(p[a] for f in inside for p in f.points) for a in range(3)]
            if max(hi[0] - lo[0], hi[2] - lo[2]) > 6000:
                raise ZbError("fragment_too_large", "pomieszczenie jest większe niż 60 m; taki fragment przenieś przez geometry_import_world i merge_world", {"size": [round(b - a) for a, b in zip(lo, hi)]})
            low, high = [lo[0] - margin, lo[1] - 60, lo[2] - margin], [hi[0] + margin, hi[1] + 700, hi[2] + margin]
            near = meshes[1].select(None, None, low, high, touching=True)
            house, ground = transplant.cut_out([(f.material, f.points, f.uv) for f in near], low, high, lo, hi, {transplant.centre_key(f.points) for f in inside})
            level = transplant.ground_level(ground, lo, hi)
            house += transplant.skirts(house, level, {transplant.centre_key(f.points) for f in inside})
            chosen = transplant.objects_inside(changes, [v - 25 for v in lo], [v + 25 for v in hi], include or ())
            points = {o["name"] for o in changes if o["op"] == "wp_add" and all(low[a] - 150 <= o["position"][a] <= high[a] + 150 for a in range(3))}
            net = [o for o in changes if o["op"] == "wp_add" and o["name"] in points] + [o for o in changes if o["op"] == "edge_add" and {o["a"], o["b"]} <= points]
            open_ends = sorted({(o["a"] if o["a"] in points else o["b"]) for o in changes if o["op"] == "edge_add" and len({o["a"], o["b"]} & points) == 1})
            sectors = sorted({s for m, _, _ in house if m.upper().startswith("P:") for s in m[2:].split("_") if s})
            outside = [s for s in sectors if s.upper() != sector.upper()]
            entry = {"id": f"fragment:{sector.upper()}", "sector": sector.upper(), "anchor": [(lo[0] + hi[0]) / 2, level, (lo[2] + hi[2]) / 2], "faces": house, "ops": chosen + net,
                     "floors": [list(f.points) for f in inside if transplant.facing(f.points)[1] > 0.7], "materials": materials, "half": [(hi[0] - lo[0]) / 2, (hi[2] - lo[2]) / 2],
                     "textures": {m: meshes[1].textures.get(m, "") for m, _, _ in house}}
            self._wb_fragments = {**getattr(self, "_wb_fragments", {}), entry["id"]: entry}
            links = transplant.dependencies(changes, chosen)
            warnings = [f"fragment ma portal do pomieszczenia {s}, które nie jest przenoszone" for s in outside]
            return {"fragment": entry["id"], "size": [round(b - a) for a, b in zip(lo, hi)], "faces": len(house), "objects": dict(Counter(o["type"] for o in chosen)), "waypoints": len(points),
                    "waypoints_to_connect": open_ends, "dependencies": links, "warnings": warnings,
                    "hint": "dependencies.needs to obiekty, bez których coś przestanie działać; dołącz je przez include=[nazwy]"}

    def wb_transplant(self, fragment, position, yaw=0.0, waypoint_prefix="", lighting="low", timeout=None):
        """Siatka, obiekty i WayNet fragmentu jako jedna rewizja. position: [x, z] albo [x, y, z]; bez y budynek staje na gruncie."""
        with self._lock:
            self._require_world()
            entry = getattr(self, "_wb_fragments", {}).get(fragment)
            if entry is None:
                raise ZbError("fragment_not_found", "nie ma takiego fragmentu; utwórz go przez wb_fragment", {"fragment": fragment})
            if len(position) not in (2, 3) or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in [*position, yaw]):
                raise ZbError("invalid_params", "position: [x, z] albo [x, y, z], yaw: stopnie")
            if lighting not in ("none", "vertex", "low", "mid", "hi"):
                raise ZbError("invalid_params", "lighting: none, vertex, low, mid albo hi", {"lighting": lighting})
            rooms = {s["name"].upper() for s in self._read("bsp_summary")["sectors"]}
            if entry["sector"] in rooms:
                raise ZbError("sector_exists", "świat ma już pomieszczenie o tej nazwie; dwa takie same stałyby się jednym sektorem", {"sector": entry["sector"]})
            names = {n["name"].upper() for n in self._read("waynet_export")["nodes"]}
            taken = sorted(o["name"] for o in entry["ops"] if o["op"] == "wp_add" and (waypoint_prefix + o["name"]).upper() in names)
            if taken:
                raise ZbError("waypoint_exists", "świat ma już waypointy o tych nazwach; podaj waypoint_prefix", {"names": taken[:20]})
            x, z = position[0], position[-1]
            hit = self._read("raycast", origin=[x, 100000.0, z], direction=[0, -1, 0])
            if not hit["hit"]:
                raise ZbError("no_ground", "w tym miejscu nie ma gruntu", {"position": list(position)})
            target = [x, position[1] if len(position) == 3 else hit["point"][1], z]
            if self._workspace is None or self._workspace_base != self._geometry_id():
                self.geometry_open()
            ws = self._workspace

            def distance(px, pz):
                """Odległość XZ od obróconego prostokąta pomieszczenia."""
                a, b = furnish.turn(px - x, pz - z, -yaw)
                return math.hypot(max(0.0, abs(a) - entry["half"][0]), max(0.0, abs(b) - entry["half"][1]))
            reach = 920.0
            zone = max(entry["half"]) * 1.5 + reach
            region = ws.select(None, None, [x - zone, target[1] - 1500, z - zone], [x + zone, target[1] + 1500, z + zone], touching=True)
            ground, walls = [], Counter()
            for f in region:
                up = transplant.facing(f.points)[1]
                close = min(distance(p[0], p[2]) for p in f.points)
                if up > 0.5 and not f.material.upper().startswith(("P:", "ZB_SEA", "ZB_RIVER")):
                    ground.append(f)
                elif abs(up) < 0.35 and close < 150 and max(p[1] for p in f.points) > target[1] + 30 and not f.material.upper().startswith("P:"):
                    walls[f.material] += 1
            if walls:
                raise ZbError("place_occupied", "w tym miejscu stoi już inna budowla albo ściana skalna", {"materials": dict(walls.most_common(5))})
            objects = [o for o in self._read("find_in_box", min=[x - zone, target[1] - 200, z - zone], max=[x + zone, target[1] + 600, z + zone], limit=1000)["objects"]
                       if o.get("visual") and distance(o["position"][0], o["position"][2]) < 130]
            move = lambda p: tuple(transplant.placed(p, entry["anchor"], target, yaw))  # noqa: E731
            floors = [[move(p) for p in points] for points in entry["floors"]]
            under, deep = transplant.under_floors(floors, target[1])
            levelled, moved = transplant.level_ground([(f.material, list(f.points), list(f.uv)) for f in ground], distance, under)
            part = Mesh()
            part.faces = levelled
            transplant.cut_under_floors(part, deep)
            house = [(m, [move(p) for p in points], uv) for m, points, uv in entry["faces"]]
            changes = transplant.move_ops(entry["ops"], entry["anchor"], target, yaw, f"wb{self.revision}", waypoint_prefix)
            here = {m["name"].upper() for m in self._read("list_materials")["items"]}
            ws.checkpoint()
            seconds, lit, changeset = {}, None, self._geometry_file("changeset")
            try:
                ws.remove(ground)
                for material, points, uv in part.faces + house:
                    if sum(c * c for c in newell(points)) > 1.0:
                        ws._new(material, points, uv)
                for material in {m for m, _, _ in house} - {"GHOSTOCCLUDER"}:
                    theirs = entry["materials"].get(material.upper())
                    if theirs and material.upper() not in here and not material.upper().startswith(("P:", "PN:", "PI:")):
                        ws.textures[material] = entry["textures"].get(material) or theirs["texture"]
                        ws.set_properties(material, {k: theirs[k] for k in geometry.MATERIAL_PROPERTIES if k in theirs})
                faults = ws.validate()
                if any(p["severity"] == "error" for p in faults):
                    raise ZbError("invalid_geometry", "siatka po dołączeniu fragmentu ma błędy; świat nie został zmieniony", {"problems": [p for p in faults if p["severity"] == "error"][:20]})
                changeset.write_text(json.dumps({"format": "zenbridge-changeset-1", "base": "fragment", "target": entry["id"], "op_count": len(changes), "ops": changes}), encoding="utf-8")
                lit, triangles, inserted, engine_report = self._compile_source(ws, lighting, "outdoor", timeout, seconds, changeset)
                result = self._wb_commit_once(changeset, lit)
            except (ZbError, BackendLost):
                ws.undo()
                self._drop_geometry_file(changeset)
                if lit is not None:
                    self._drop_geometry_file(lit)
                raise
            self._log.append(("__wb_apply__", {"changeset": str(changeset), "source": str(lit), "origin": None}))
            self._advance(None)
            self._geometry_of[self.revision] = self.revision
            self._light_regions_of[self.revision] = []
            self._workspace_base = self.revision
            report = self._compile_report(ws, faults, result["geometry"], engine_report, "outdoor", lighting, triangles, inserted, seconds)
            return {**report, "fragment": fragment, "position": target, "yaw": yaw, "ground_moved_up_to": round(moved, 1), "undo_steps": 1,
                    "objects_added": sum(1 for o in changes if o["op"] == "add"), "waypoints_added": [o["name"] for o in changes if o["op"] == "wp_add"],
                    "in_the_way": [{"id": o["id"], "visual": o["visual"]} for o in objects][:50]}

    # ------------------------------------------------- biblioteka wiedzy

    def _library(self):
        folder = Path(self.config.work_dir) / "library"
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def library_build(self, path, label=None):
        """Reguły liczbowe z jednego świata ZEN: same statystyki, bez geometrii. Świat w sesji się nie zmienia."""
        with self._lock:
            source = self._source_path(path)
            title = (label or source.stem).strip().upper()
            if not re.fullmatch(r"[\w][\w .-]{0,59}", title):
                raise ZbError("invalid_params", "label: litery, cyfry, spacje, kropki i myślniki, najwyżej 60 znaków", {"label": label})
            obj = self._session_dir / "library.obj"
            self._session_dir.mkdir(parents=True, exist_ok=True)
            started = time.perf_counter()
            self.offline.start()  # otwarty świat nie jest potrzebny
            other = self._read_session_free("open_world", path=str(source))["session"]
            try:
                call = lambda command, **p: self.offline.call(command, session=other, **p)  # noqa: E731
                integrity = call("source_integrity")
                objects = []
                while True:
                    page = call("find_vobs", limit=1000, offset=len(objects))
                    objects += page["objects"]
                    if not page["has_more"]:
                        break
                sectors = []
                for i in range(0, len(objects), 1000):
                    sectors += [e.get("sectors") or [] for e in call("bsp_summary", locate=[o["position"] for o in objects[i:i + 1000]])["locate"]]
                net = call("waynet_export")
                water = {knowledge.split_material(m["name"])[2] for m in call("list_materials")["items"] if m["group"] == 5}
                obj.unlink(missing_ok=True)
                call("export_mesh_obj", output=str(obj), normals=False)
                self.offline.call("close_world", session=other)  # dalej wystarczy OBJ, a duży świat zajmuje setki MB
                other = None
                built = architecture.summary(architecture.survey(obj), objects, sectors)
                rules, ground = knowledge.geometry_rules(obj, water)
            except BackendLost as e:
                self._recover(str(e))
                raise ZbError("backend_recovered", "backend offline uległ awarii podczas analizy; otwarty świat został odtworzony")
            finally:
                obj.unlink(missing_ok=True)
                obj.with_suffix(".mtl").unlink(missing_ok=True)
                if other is not None and self.offline.running:
                    try:
                        self.offline.call("close_world", session=other)
                    except (BackendLost, ZbError):
                        pass
            result = {"format": "zenbridge-library-1", "world": title, "units": "cm", "geometry": rules, "architecture": built,
                      "source": {"complete": integrity["ok"], "unknown_classes": integrity.get("unknown_classes", []), "losses": len(integrity.get("losses", []))},
                      "nature": knowledge.object_rules(objects, ground), "rooms": knowledge.room_rules(objects, sectors),
                      "waynet": knowledge.waynet_rules(net["nodes"], {(e["a"], e["b"]) for e in net["edges"]})}
            digest = lightnote.digest(source)[:8]  # NEWWORLD z G2 i z Nocy Kruka mają tę samą nazwę
            entry = f"{title.replace(' ', '_')}-{digest}"
            target = self._library() / f"{entry}.json"
            temporary = target.with_suffix(".tmp")
            temporary.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
            os.replace(temporary, target)
            return {"entry": entry, "polygons": rules["polygons"], "objects": len(objects), "houses": built["houses"], "source_complete": integrity["ok"], "bytes": target.stat().st_size, "seconds": round(time.perf_counter() - started, 1)}

    def library_query(self, entry=None, section=None, material=None):
        files = {p.stem: p for p in sorted(self._library().glob("*.json"))}
        if entry is None:
            return {"entries": list(files), "sections": list(self.LIBRARY)}
        if entry not in files:
            raise ZbError("library_entry_not_found", "nie ma takiego wpisu; utwórz go przez library_build", {"entry": entry, "available": list(files)})
        data = json.loads(files[entry].read_text(encoding="utf-8"))
        if material is not None:
            found = next((m for m in data["geometry"]["materials_top"] if m["name"].upper() == material.upper()), None)
            if found is None:
                raise ZbError("material_not_in_library", "materiału nie ma wśród największych powierzchni tego świata", {"material": material})
            return {"entry": entry, "material": found}
        if section is None:
            return {"entry": entry, **{k: data[k] for k in ("rooms", "waynet")}, "ground": data["geometry"]["ground"], "openings": data["geometry"]["openings"]}
        if section not in self.LIBRARY:
            raise ZbError("invalid_params", "section: " + ", ".join(self.LIBRARY), {"section": section})
        if section not in data:
            raise ZbError("section_not_in_entry", "wpis pochodzi ze starszej wersji programu; powtórz library_build", {"entry": entry, "section": section})
        return {"entry": entry, section: data[section]}

    LIBRARY = ("geometry", "architecture", "nature", "rooms", "waynet")
    # miara -> (sekcja, droga do wartości); percentyle zwracają medianę i liczność
    MEASURES = {
        "polygons": ("geometry", "polygons"), "ground_edge": ("geometry", "ground", "edge_length"), "ground_slope": ("geometry", "ground", "slope_all"),
        "sectors": ("architecture", "sectors"), "houses": ("architecture", "houses"), "eave": ("architecture", "eave"), "ridge": ("architecture", "ridge"),
        "roof_slope": ("architecture", "roof_slope"), "materials_per_house": ("architecture", "materials_per_house"), "beam_share_percent": ("architecture", "beam_share"),
        "things_outside_house": ("architecture", "details", "per_house_outside"), "things_per_10m2_inside": ("architecture", "details", "per_10m2_inside"),
        "lights_per_room": ("architecture", "details", "lights_per_room"), "dark_rooms_share": ("architecture", "details", "dark_rooms_share"),
        "ground_materials": ("architecture", "land", "materials"), "transition_share": ("architecture", "land", "transition_share"),
        "room_height": ("geometry", "rooms", "height"), "room_floor_m2": ("geometry", "rooms", "floor_m2"), "door_width": ("geometry", "openings", "door_like_width"), "door_height": ("geometry", "openings", "door_like_height"),
        "tree_spacing": ("nature", "tree", "nearest_neighbour"), "bush_spacing": ("nature", "bush", "nearest_neighbour"), "plant_spacing": ("nature", "plant", "nearest_neighbour"), "stone_spacing": ("nature", "stone", "nearest_neighbour"),
        "tree_models": ("nature", "tree", "distinct_models"), "trees": ("nature", "tree", "count"), "waypoints": ("waynet", "points"), "waypoint_spacing": ("waynet", "edge_length"), "waynet_slope": ("waynet", "edge_slope"),
    }

    def library_remake(self, base, path):
        """Czym świat path różni się od pierwowzoru base: co zostało, co przemalowano, doszyto i dodano. Same statystyki; żaden z plików się nie zmienia."""
        with self._lock:
            sources = [self._source_path(base), self._source_path(path)]
            self._session_dir.mkdir(parents=True, exist_ok=True)
            self.offline.start()
            started, meshes, things = time.perf_counter(), [], []
            try:
                for number, source in enumerate(sources):  # po kolei: dwa duże światy naraz nie mieszczą się w pamięci słabego komputera
                    session = self._read_session_free("open_world", path=str(source))["session"]
                    try:
                        found = []
                        while True:
                            page = self.offline.call("find_vobs", session=session, limit=1000, offset=len(found))
                            found += page["objects"]
                            if not page["has_more"]:
                                break
                        things.append([{k: o.get(k) for k in ("type", "name", "visual", "position")} for o in found])
                        obj = self._session_dir / f"remake-{number}.obj"
                        obj.unlink(missing_ok=True)
                        meshes.append(obj)
                        self.offline.call("export_mesh_obj", session=session, output=str(obj), normals=False)
                    finally:
                        if self.offline.running:
                            self.offline.call("close_world", session=session)
                return {"mesh": remake.compare(*meshes), "objects": remake.objects(*things), "seconds": round(time.perf_counter() - started, 1)}
            except BackendLost as e:
                self._recover(str(e))
                raise ZbError("backend_recovered", "backend offline uległ awarii podczas porównania; otwarty świat został odtworzony")
            finally:
                for obj in meshes:
                    obj.unlink(missing_ok=True)
                    obj.with_suffix(".mtl").unlink(missing_ok=True)

    def library_compare(self, entries):
        """Te same miary kilku światów obok siebie: {miara: {wpis: wartość}}. Dla rozkładów mediana z przedziałem p25-p75."""
        if not isinstance(entries, list) or not 2 <= len(entries) <= 12 or not all(isinstance(e, str) for e in entries) or len(set(entries)) != len(entries):
            raise ZbError("invalid_params", "entries: od 2 do 12 różnych wpisów biblioteki", {"entries": entries})
        files = {p.stem: p for p in self._library().glob("*.json")}
        missing = [e for e in entries if e not in files]
        if missing:
            raise ZbError("library_entry_not_found", "nie ma takiego wpisu; utwórz go przez library_build", {"missing": missing, "available": sorted(files)})
        worlds = {e: json.loads(files[e].read_text(encoding="utf-8")) for e in entries}
        table = {}
        for name, path in self.MEASURES.items():
            row = {}
            for entry, value in worlds.items():
                for key in path:
                    value = value.get(key) if isinstance(value, dict) else None
                row[entry] = [value.get("p25"), value["p50"], value.get("p75")] if isinstance(value, dict) and "p50" in value else value
            table[name] = row
        return {"entries": entries, "format": "liczba albo [p25, mediana, p75]; null: brak danych we wpisie", "measures": table}


