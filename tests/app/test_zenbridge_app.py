"""Testy programu ZenBridge na atrapach backendów (bez gry i bez zbudowanego zenbridge-offline).

Uruchomienie: python tests/app/test_zenbridge_app.py
"""
import contextlib
import copy
import http.client
import io
import json
import os
import math
import re
import shutil
import struct
import sys
import tempfile
import threading
import time
import unittest
import zlib
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "app"))

from zenbridge import __main__ as entry  # noqa: E402
from zenbridge import catalog, config, defaults, geometry, lightpresets, livesync, spatial  # noqa: E402
from zenbridge.api import ZENBRIDGE, Dispatcher, Registry  # noqa: E402
from zenbridge.binding import Binding, EngineVob, parse_dump  # noqa: E402
from zenbridge.config import Config  # noqa: E402
from zenbridge.core import Core  # noqa: E402
from zenbridge.errors import BackendLost, EngineLost, ZbError  # noqa: E402
from zenbridge.imaging import tga_to_png  # noqa: E402
from zenbridge.server import AppServer  # noqa: E402
from zenbridge.spatial import Camera  # noqa: E402


def world_document():
    return {"next": 3,
            "objects": {"vob:1": {"type": "zCVob", "name": "BUSH", "position": [10.0, 0.0, 10.0]},
                        "vob:2": {"type": "zCVobLight", "name": "", "position": [50.0, 5.0, 50.0]}},
            "waypoints": {"WP_A": [0.0, 0.0, 0.0], "WP_B": [100.0, 0.0, 0.0]},
            "edges": [["WP_A", "WP_B"]]}


class FakeOffline:
    """Atrapa zenbridge-offline: świat jest dokumentem JSON, historia to migawki."""

    def __init__(self):
        self.running = False
        self.doc = None
        self.undo_stack, self.redo_stack = [], []
        self.editing = False
        self.session = None
        self.counter = 0
        self.crash_on = None
        self.calls = []
        self.pid = None
        self.losses, self.accepted = [], None  # straty odczytu pliku źródłowego

    def sessionless(self):
        return frozenset({"open_world"})

    def start(self):
        self.running = True

    def stop(self):
        self.running = False
        self.session = None

    kill = stop

    def _view(self, oid):
        o = self.doc["objects"][oid]
        return {"id": oid, "rotation": [1, 0, 0, 0, 1, 0, 0, 0, 1], **copy.deepcopy(o)}

    def _change(self):
        if not self.editing:
            raise ZbError("no_edit_session", "brak sesji edycji")
        self.undo_stack.append(copy.deepcopy(self.doc))
        self.redo_stack.clear()

    def call(self, command, **p):
        self.calls.append(command)
        self.last_params = {**getattr(self, 'last_params', {}), command: dict(p)}
        if not self.running:
            raise BackendLost("not running")
        if self.crash_on == command:
            self.crash_on = None
            self.stop()
            raise BackendLost("worker_crashed: injected")
        if command == "model_preview":
            raise ZbError("asset_not_found", "brak zasobu dla wizualizacji")
        if command == "open_world":
            self.doc = json.loads(Path(p["path"]).read_text(encoding="utf-8"))
            self.counter += 1
            self.session = f"ses_{self.counter}"
            self.accepted = None
            self.editing = False
            self.undo_stack, self.redo_stack = [], []
            return {"session": self.session, "vob_count": len(self.doc["objects"]), "waypoints": len(self.doc["waypoints"])}
        if p.get("session") != self.session:
            raise BackendLost("unknown_session")
        if command in ("source_integrity", "accept_source_losses"):
            if command == "accept_source_losses":
                if p["accept_loss"] != "token":
                    raise ZbError("loss_token_mismatch", "inna lista strat")
                self.accepted = p["accept_loss"]
            report = {"ok": not self.losses, "losses": self.losses, "unknown_classes": []}
            return {**report, "accept_loss": "token", "accepted": self.accepted == "token"} if self.losses else report
        if command == "begin_edit":
            self.editing = True
            self.undo_stack, self.redo_stack = [], []
            return {}
        if command in ("commit_edit", "rollback_edit"):
            if command == "rollback_edit" and self.undo_stack:
                self.doc = self.undo_stack[0]
            self.editing = False
            self.undo_stack, self.redo_stack = [], []
            return {}
        if command == "close_world":
            self.session = None
            return {}
        if command == "undo":
            self.redo_stack.append(self.doc)
            self.doc = self.undo_stack.pop()
            return {}
        if command == "redo":
            self.undo_stack.append(self.doc)
            self.doc = self.redo_stack.pop()
            return {}
        if command == "add_object":
            self._change()
            oid = f"vob:{self.doc['next']}"
            self.doc["next"] += 1
            self.doc["objects"][oid] = {"type": p["type"], "name": p["name"], "position": list(p["position"])}
            return {"id": oid, "object": self._view(oid)}
        if command == "move_object":
            if p["id"] not in self.doc["objects"]:
                raise ZbError("unknown_object", "nieznany identyfikator obiektu")
            self._change()
            o = self.doc["objects"][p["id"]]
            o["position"] = [a + b for a, b in zip(o["position"], p["position"])] if p.get("relative") else list(p["position"])
            return {"id": p["id"]}
        if command in ("rotate_object", "set_property"):
            self._change()
            self.doc["objects"][p["id"]][p.get("field", "rotated")] = p.get("value", p.get("degrees"))
            return {"id": p["id"]}
        if command in catalog.MESH_EDITS:
            self._change()
            self.doc.setdefault("mesh", []).append([command, p])
            return {"changed": 1}
        if command == "remove_object":
            self._change()
            del self.doc["objects"][p["id"]]
            return {"id": p["id"]}
        if command == "add_waypoint":
            self._change()
            self.doc["waypoints"][p["name"]] = list(p["position"])
            return {}
        if command == "set_waypoint":
            self._change()
            self.doc["waypoints"][p["name"]] = list(p["value"])
            return {}
        if command == "remove_waypoint":
            self._change()
            del self.doc["waypoints"][p["name"]]
            self.doc["edges"] = [e for e in self.doc["edges"] if p["name"] not in e]
            return {}
        if command == "connect_waypoints":
            self._change()
            self.doc["edges"].append([p["a"], p["b"]])
            return {}
        if command == "disconnect_waypoints":
            self._change()
            self.doc["edges"].remove([p["a"], p["b"]])
            return {}
        if command == "find_vobs":
            ids = sorted(self.doc["objects"])
            needle = p.get("name_contains", "").upper()
            ids = [i for i in ids if needle in self.doc["objects"][i]["name"].upper()]
            offset, limit = p.get("offset", 0), p.get("limit", 100)
            page = ids[offset:offset + limit]
            return {"objects": [self._view(i) for i in page], "total_matches": len(ids), "has_more": offset + limit < len(ids)}
        if command == "get_hierarchy":
            return {"roots": [{**self._view(i), "children": []} for i in sorted(self.doc["objects"])]}
        if command == "get_object":
            if p["id"] not in self.doc["objects"]:
                raise ZbError("unknown_object", "nieznany identyfikator obiektu")
            return self._view(p["id"])
        if command == "changes":
            return {"changes": [{}] * len(self.undo_stack)}
        if command == "raycast":
            origin, direction = p["origin"], p["direction"]
            if direction[1] < 0:
                distance = origin[1]
                return {"hit": True, "distance": distance, "point": [origin[0], 0.0, origin[2]], "normal": [0, 1, 0], "material": "GROUND"}
            return {"hit": False}
        if command == "find_near":
            return {"objects": [self._view(i) | {"visual": "X.3DS"} for i in sorted(self.doc["objects"])]}
        if command == "select":
            self.doc.setdefault("selections", {})[p["name"]] = p["targets"]
            return {"name": p["name"]}
        if command == "bulk_move":
            if not p["targets"]:
                return {"moved": 0}
            self._change()
            for oid in p["targets"]:
                o = self.doc["objects"][oid]
                o["position"] = [a + b for a, b in zip(o["position"], p["offset"])]
            return {"moved": len(p["targets"])}
        if command == "waynet_export":
            return {"nodes": [{"name": n, "position": list(v)} for n, v in self.doc["waypoints"].items()],
                    "edges": [{"a": a, "b": b} for a, b in self.doc["edges"]]}
        if command == "nearest_waypoints":
            ranked = sorted(self.doc["waypoints"].items(), key=lambda kv: sum((a - b) ** 2 for a, b in zip(kv[1], p["position"])))
            return {"items": [{"name": n} for n, _ in ranked[:p.get("k", 1)]]}
        if command == "waynet_import":
            self._change()
            for node in p["data"]["nodes"]:
                self.doc["waypoints"][node["name"]] = list(node["position"])
            for edge in p["data"]["edges"]:
                self.doc["edges"].append([edge["a"], edge["b"]])
            return {}
        if command == "export_preview":
            Path(p["output"]).write_text(json.dumps(self.doc), encoding="utf-8")
            return {}
        if command == "save_experimental":
            if self.editing and not p.get("during_edit"):
                raise ZbError("edit_active", "zapis wymaga zatwierdzenia")  # during_edit=true zapisuje bez zatwierdzania
            Path(p["output"]).write_text(json.dumps(self.doc), encoding="utf-8")
            return {"verification": {"differences": 0}}
        raise AssertionError(f"nieobsłużone polecenie atrapy: {command}")


class FakeEngine:
    def __init__(self):
        self.running = False
        self.loaded = None
        self.fail_opens = 0
        self.die_on_shot = False
        self.opens = 0
        self.last_camera = None
        self.pid = None
        self.starts = 0
        self.resolution = None
        self.synced = []
        self.refuse_sync = False
        self.wrong_sync_result = False

    def open_world(self, path):
        self.opens += 1
        self.running = True
        if self.fail_opens:
            self.fail_opens -= 1
            self.running = False
            raise EngineLost("injected")
        self.loaded = json.loads(Path(path).read_text(encoding="utf-8"))
        Path(path).unlink()

    def stop(self):
        self.running = False
        self.loaded = None

    def set_camera(self, position, target):
        self.last_camera = (list(position), list(target))

    def camera(self):
        position, target = self.last_camera
        return Camera.from_view(position, [t - p for t, p in zip(target, position)], 90.0, 60.0, 400, 300)

    def sync(self, operations):
        if self.refuse_sync:
            raise ZbError("engine_target_ambiguous", "injected")
        out = []
        for op in operations:
            self.synced.append(op[0])
            if op[0] == "M":
                rotation, position = op[6:15], list(op[15:18])
            elif op[0] == "A":
                rotation, position = op[3:12], list(op[12:15])
            else:
                rotation, position = [1, 0, 0, 0, 1, 0, 0, 0, 1], list(op[3:6])
            if self.wrong_sync_result:
                position = [position[0] + 999, position[1], position[2]]
            out.append({"op": op[0], "position": position, "right": [rotation[0], rotation[3], rotation[6]],
                        "up": [rotation[1], rotation[4], rotation[7]], "at": [rotation[2], rotation[5], rotation[8]],
                        "local_min": [-10.0, -10.0, -10.0], "local_max": [10.0, 10.0, 10.0]})
        return out

    def scan(self, columns, rows):
        return list(self.samples)

    def runtime(self, command, args):
        self.synced.append((command, list(args)))
        return {"found": True}

    def vob_dump(self):
        return [EngineVob(o["type"], o["name"], "", tuple(o["position"]), (1, 0, 0), (0, 1, 0)) for o in self.loaded["objects"].values()]

    def screenshot(self):
        if self.die_on_shot:
            self.running = False
            raise EngineLost("injected")
        return b"\x89PNG fake", 4, 2

    samples = ()

    def settle(self):
        pass

    def pick(self, x, y):
        return {"hit": True, "point": [1, 2, 3], "vob": "BUSH", "vob_class": "zCVob", "vob_pos": [10.0, 0.0, 10.0]}

    def waypoint_info(self, name):
        found = name in self.loaded["waypoints"]
        return {"found": found, "pos": self.loaded["waypoints"].get(name), "neighbors": []}


class CoreTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="zb-app-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.source = self.tmp / "khorinis.ZEN"
        self.source.write_text(json.dumps(world_document()), encoding="utf-8")
        config = Config(root=self.tmp, offline_exe=self.tmp / "none", game_dir=self.tmp / "none",
                        plugin_dll=self.tmp / "none", work_dir=self.tmp / "work")
        self.offline, self.engine = FakeOffline(), FakeEngine()
        self.core = Core(config, self.offline, self.engine)
        self.core.open_world(str(self.source))

    def assertCode(self, code, fn, *args, **kwargs):
        with self.assertRaises(ZbError) as caught:
            fn(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)
        return caught.exception


class PlacementAfterEdit(CoreTestCase):
    def test_evaluate_placement_syncs_a_stale_preview_before_judging(self):
        self.core.refresh_preview()
        before = self.core.evaluate_placement("BOX.3DS", [10, 300, 10])
        self.assertIn("object_overlap", [i["code"] for i in before["issues"]])
        self.core.move_object("vob:1", [200, 0, 0], relative=True)
        self.assertEqual(self.core.status()["preview"]["state"], "stale")
        after = self.core.evaluate_placement("BOX.3DS", [10, 300, 10])
        self.assertEqual(after["collisions"], [], "ocena po edycji nie może opierać się na starym podglądzie")
        self.assertNotIn("object_overlap", [i["code"] for i in after["issues"]])
        self.assertIsNotNone(after["preview_sync"])
        self.assertTrue(after["current"])

    def test_evaluate_placement_reports_no_sync_when_preview_is_current(self):
        self.core.refresh_preview()
        report = self.core.evaluate_placement("BOX.3DS", [10, 300, 10])
        self.assertIsNone(report["preview_sync"])


class AddWaypointIsOneStep(CoreTestCase):
    """add_waypoint z connect_nearest to jedna rewizja i jedno undo (wcześniej add + k × connect: undo zostawiało punkt i krawędź)."""

    def test_point_with_edges_is_one_revision_and_one_undo(self):
        before_doc = copy.deepcopy(self.offline.doc)
        revision = self.core.revision
        result = self.core.add_waypoint("WP_NEAR", [1, 0, 1], connect_nearest=2)
        self.assertEqual(len(result["connected_to"]), 2)
        self.assertEqual(self.core.revision, revision + 1)
        self.assertEqual(sum(1 for e in self.offline.doc["edges"] if "WP_NEAR" in e), 2)
        self.core.undo()
        self.assertEqual(self.offline.doc, before_doc)

    def test_without_neighbours_it_is_a_plain_add(self):
        self.core.add_waypoint("WP_ALONE", [9, 9, 9])
        self.assertNotIn("waynet_import", self.offline.calls)
        self.assertIn("WP_ALONE", self.offline.doc["waypoints"])


class Revisions(CoreTestCase):
    def test_preview_follows_revision_through_edit_undo_and_redo(self):
        self.assertEqual(self.core.status()["preview"]["state"], "none")
        self.core.refresh_preview()
        self.assertTrue(self.core.status()["preview"]["current"])
        self.core.move_object("vob:1", [5, 0, 0], relative=True)
        self.assertEqual(self.core.status()["preview"]["state"], "stale")
        self.core.undo()
        self.assertEqual(self.core.status()["preview"]["state"], "current")
        self.core.redo()
        self.assertEqual(self.core.status()["preview"]["state"], "stale")
        self.core.refresh_preview()
        self.assertTrue(self.core.status()["preview"]["current"])

    def test_mesh_edits_give_the_world_new_geometry_and_undo_brings_the_old_one_back(self):
        """Otwarty wcześniej warsztat geometrii nie może po cichu nadpisać takiej zmiany przy kompilacji (porównuje _geometry_id)."""
        calls = {"set_material": {"index": 1, "field": "disable_collision", "value": True},
                 "set_polygon_uv": {"polygon": 3, "uv": [[0, 0], [1, 0], [1, 1]]},
                 "transform_uv": {"polygons": [3], "rotate": 90},
                 "set_polygon_material": {"polygons": [3], "material": 2}}
        self.assertEqual(set(calls), catalog.MESH_EDITS)
        self.core.move_object("vob:1", [1, 0, 0])
        self.assertEqual(self.core._geometry_id(), 0)  # zwykła edycja obiektu nie zmienia geometrii świata
        for command, params in calls.items():
            with self.subTest(command=command):
                before = self.core._geometry_id()
                self.core.backend_command(command, params)
                after = self.core._geometry_id()
                self.assertNotEqual(after, before)
                self.core.undo()
                self.assertEqual(self.core._geometry_id(), before)
                self.core.redo()
                self.assertEqual(self.core._geometry_id(), after)

    def test_new_edit_after_undo_gets_a_revision_the_preview_has_never_shown(self):
        self.core.move_object("vob:1", [1, 1, 1])
        self.core.refresh_preview()
        shown = self.core.status()["preview"]["revision"]
        self.core.undo()
        self.core.move_object("vob:1", [2, 2, 2])
        self.assertNotEqual(self.core.revision, shown)
        self.assertFalse(self.core.status()["preview"]["current"])

    def test_failed_edit_does_not_create_a_revision(self):
        before = self.core.revision
        self.assertCode("unknown_object", self.core.move_object, "vob:999", [0, 0, 0])
        self.assertEqual(self.core.revision, before)
        self.assertFalse(self.core.status()["world"]["can_undo"])

    def test_history_limits(self):
        self.assertCode("nothing_to_undo", self.core.undo)
        self.assertCode("nothing_to_redo", self.core.redo)

    def test_source_file_is_never_modified(self):
        original = self.source.read_bytes()
        self.core.add_object("zCVob", "NEW", [1, 2, 3])
        self.core.save_world("result")
        self.assertEqual(self.source.read_bytes(), original)


class OpenSaveClose(CoreTestCase):
    def test_unsaved_changes_block_open_and_close(self):
        self.core.add_object("zCVob", "NEW", [1, 2, 3])
        self.assertCode("unsaved_changes", self.core.open_world, str(self.source))
        self.assertCode("unsaved_changes", self.core.close_world)
        self.core.close_world(discard=True)
        self.assertIsNone(self.core.status()["world"])

    def test_missing_source_keeps_the_open_world(self):
        self.assertCode("file_not_found", self.core.open_world, str(self.tmp / "missing.ZEN"))
        self.assertIsNotNone(self.core.status()["world"])

    def test_save_then_reopen_shows_saved_state(self):
        added = self.core.add_object("zCVob", "NEW", [1, 2, 3])["id"]
        saved = self.core.save_world("result")
        self.assertTrue(saved["verified"])
        self.assertFalse(self.core.status()["world"]["unsaved_changes"])
        self.assertTrue(self.core.status()["world"]["can_undo"])  # zapis nie odbiera historii
        self.core.open_world(saved["path"])
        self.assertEqual(self.core.get_object(added)["name"], "NEW")

    def test_editing_continues_after_save(self):
        self.core.add_object("zCVob", "NEW", [1, 2, 3])
        self.core.save_world("result")
        self.core.add_object("zCVob", "LATER", [4, 5, 6])
        self.assertTrue(self.core.status()["world"]["unsaved_changes"])
        self.core.undo()

    def test_shutdown_with_unsaved_work_keeps_the_files_the_journal_points_to(self):
        """recover_session po zwykłym zamknięciu: bez pliku siatki z dziennika skompilowany świat przepadał. Program wywołuje shutdown dwa razy."""
        for unsaved in (True, False):
            self.core.open_world(str(self.source), discard=True)
            mesh = self.core._geometry_file("lit")
            mesh.write_text("siatka", encoding="utf-8")
            if unsaved:
                self.core.add_object("zCVob", "NEW", [1, 2, 3])
            self.core.shutdown()
            self.core.shutdown()
            self.assertEqual(mesh.exists(), unsaved)

    def test_world_remembers_the_plan_it_was_made_from(self):
        """Pochodzenie WorldBuildera przeżywa ponowne otwarcie i kolejny zapis, a brak planu podpowiada specyfikację."""
        made = {"spec": {"type": "island", "seed": 3}, "generator_version": 1, "plan_sha256": "ab"}
        self.assertNotIn("worldbuilder", self.core.open_world(str(self.source)))
        self.core._wb_applied[self.core.revision] = made
        first = self.core.save_world("first")["path"]
        opened = self.core.open_world(first)["worldbuilder"]
        self.assertEqual((opened["spec"], opened["changed_after_apply"]), (made["spec"], False))
        refused = self.assertCode("plan_not_found", self.core.wb_check, "brak")
        self.assertEqual((refused.details["spec"], refused.details["same_generator"]), (made["spec"], False))
        self.core.add_object("zCVob", "NEW", [1, 2, 3])
        second = self.core.save_world("second")["path"]
        self.assertTrue(self.core.open_world(second)["worldbuilder"]["changed_after_apply"])
        third = self.core.save_world("third")["path"]  # bez nowych zmian świat nadal różni się od planu
        self.assertTrue(self.core.open_world(third)["worldbuilder"]["changed_after_apply"])
        shutil.copyfile(self.source, third)  # inny świat pod tą samą nazwą: stara notatka go nie opisuje
        self.assertNotIn("worldbuilder", self.core.open_world(third))

    def test_save_passes_the_format_and_the_class_loss_decision_to_the_backend(self):
        self.core.save_world("ASCII_OUT", format="ascii", allow_class_loss=True)
        sent = self.offline.last_params["save_experimental"]
        self.assertEqual((sent["format"], sent["allow_class_loss"]), ("ascii", True))
        self.core.save_world("DEFAULT_OUT")
        sent = self.offline.last_params["save_experimental"]
        self.assertEqual((sent["format"], sent["allow_class_loss"]), ("binsafe", False))
        with self.assertRaises(ZbError):
            self.core.save_world("BAD_FORMAT", format="xml")

    def test_save_never_overwrites(self):
        self.core.save_world("result")
        self.assertCode("output_exists", self.core.save_world, "result")

    def test_save_name_cannot_escape_the_saves_directory(self):
        for name in ("..\\evil", "../evil", "a/b", "C:evil", "", "x.ZEN"):
            with self.subTest(name=name):
                self.assertCode("invalid_name", self.core.save_world, name)

    def test_failed_save_leaves_the_world_editable(self):
        base = self.core.revision
        self.core.add_object("zCVob", "NEW", [1, 2, 3])
        edited = self.core.revision
        real = self.offline.call

        def failing(command, **params):
            if command == "save_experimental":
                raise ZbError("verification_failed", "injected")
            return real(command, **params)

        with mock.patch.object(self.offline, "call", failing):
            self.assertCode("verification_failed", self.core.save_world, "result")
        state = self.core.status()["world"]
        self.assertTrue(state["unsaved_changes"])
        self.assertTrue(state["can_undo"])
        self.assertEqual(self.core.revision, edited)
        # Undo po nieudanym zapisie cofa wcześniejszą edycję, a nie czyści historii.
        self.core.undo()
        self.assertEqual(self.core.revision, base)
        self.assertNotIn("NEW", {o["name"] for o in self.core.find_objects()["objects"]})
        self.assertFalse(self.core.status()["world"]["unsaved_changes"])
        self.core.redo()
        self.assertEqual(self.core.revision, edited)
        self.assertIn("NEW", {o["name"] for o in self.core.find_objects()["objects"]})
        self.core.add_object("zCVob", "AFTER", [0, 0, 0])


class SaveHistory(CoreTestCase):
    """Transakcyjność zapisu: ani nieudany, ani udany zapis nie usuwa historii Undo/Redo."""

    def names(self):
        return {o["name"] for o in self.core.find_objects()["objects"]}

    def state(self):
        world = self.core.status()["world"]
        return self.core.revision, world["unsaved_changes"], world["can_undo"], world["can_redo"]

    def two_edits(self):
        self.core.add_object("zCVob", "ONE", [1, 2, 3])
        first = self.core.revision
        self.core.add_object("zCVob", "TWO", [4, 5, 6])
        return first, self.core.revision

    def assert_history_intact(self, first, second):
        self.assertEqual(self.core.revision, second)
        self.core.undo()
        self.assertEqual(self.core.revision, first)
        self.assertEqual(self.names() & {"ONE", "TWO"}, {"ONE"})
        self.core.undo()
        self.assertNotIn("ONE", self.names())
        self.core.redo()
        self.core.redo()
        self.assertEqual(self.core.revision, second)
        self.assertEqual(self.names() & {"ONE", "TWO"}, {"ONE", "TWO"})

    def inject(self, code, command="save_experimental"):
        real = self.offline.call

        def failing(name, /, **params):
            if name == command:
                raise ZbError(code, "injected")
            return real(name, **params)
        return mock.patch.object(self.offline, "call", failing)

    def test_write_error_keeps_undo_chain(self):
        first, second = self.two_edits()
        with self.inject("write_failed"):
            self.assertCode("write_failed", self.core.save_world, "w1")
        self.assertEqual(self.state(), (second, True, True, False))
        self.assert_history_intact(first, second)

    def test_refused_overwrite_is_checked_before_commit(self):
        first, second = self.two_edits()
        self.core.save_world("taken")
        self.core.add_object("zCVob", "THREE", [7, 8, 9])
        before = len(self.offline.calls)
        self.assertCode("output_exists", self.core.save_world, "taken")
        self.assertNotIn("commit_edit", self.offline.calls[before:])
        self.core.undo()
        self.assertNotIn("THREE", self.names())

    def test_backend_refusal_of_overwrite_keeps_undo_chain(self):
        first, second = self.two_edits()
        with self.inject("output_exists"):
            self.assertCode("output_exists", self.core.save_world, "w2")
        self.assertEqual(self.state(), (second, True, True, False))
        self.assert_history_intact(first, second)

    def test_save_never_commits_the_edit_session(self):
        first, second = self.two_edits()
        before = len(self.offline.calls)
        self.core.save_world("w3")
        self.assertNotIn("commit_edit", self.offline.calls[before:])
        self.assertTrue(self.offline.last_params["save_experimental"]["during_edit"])

    def test_backend_lost_during_save_keeps_undo_chain(self):
        first, second = self.two_edits()
        self.offline.crash_on = "save_experimental"
        self.assertCode("save_failed", self.core.save_world, "w4")
        self.assertEqual(self.core.recoveries, 1)
        self.assertEqual(self.state(), (second, True, True, False))
        self.assert_history_intact(first, second)

    def test_successful_save_keeps_undo_and_tracks_the_saved_revision(self):
        first, second = self.two_edits()
        result = self.core.save_world("w5")
        self.assertTrue(result["verified"])
        self.assertEqual(self.state(), (second, False, True, False))
        self.core.undo()
        self.assertEqual(self.state(), (first, True, True, True))  # cofnięta zmiana jest niezapisana względem pliku
        self.core.redo()
        self.assertEqual(self.state(), (second, False, True, False))
        self.assert_history_intact(first, second)

    def test_undo_across_a_save_survives_a_backend_crash(self):
        first, second = self.two_edits()
        self.core.save_world("w8")
        self.core.add_object("zCVob", "THREE", [7, 8, 9])
        self.core.undo()
        self.offline.crash_on = "find_vobs"
        self.assertEqual(self.names() & {"ONE", "TWO", "THREE"}, {"ONE", "TWO"})
        self.assertEqual(self.core.recoveries, 1)
        self.core.redo()
        self.assertIn("THREE", self.names())
        self.core.undo()
        self.assert_history_intact(first, second)

    def test_failed_save_after_successful_save_keeps_post_save_edits(self):
        self.core.add_object("zCVob", "ONE", [1, 2, 3])
        self.core.save_world("w6")
        saved = self.core.revision
        self.core.add_object("zCVob", "TWO", [4, 5, 6])
        edited = self.core.revision
        with self.inject("verification_failed"):
            self.assertCode("verification_failed", self.core.save_world, "w7")
        self.assertEqual(self.state(), (edited, True, True, False))
        self.core.undo()
        self.assertEqual(self.core.revision, saved)
        self.assertFalse(self.core.status()["world"]["unsaved_changes"])
        self.assertNotIn("TWO", self.names())
        self.assertIn("ONE", self.names())
        self.core.undo()
        self.assertNotIn("ONE", self.names())


class SourceIntegrity(CoreTestCase):
    """A-02: agent dowiaduje się o stratach odczytu przy otwarciu, a zgoda jest jawna i przeżywa awarię backendu."""

    LOSS = {"kind": "lost_field", "class": "zCVob", "field": "modFlags", "count": 1}

    def test_clean_world_reports_no_losses(self):
        self.assertEqual(self.core.open_world(str(self.source), discard=True)["source_integrity"], {"ok": True, "unknown_classes": []})

    def test_open_lists_the_losses_and_how_to_accept_them(self):
        self.offline.losses = [self.LOSS]
        note = self.core.open_world(str(self.source), discard=True)["source_integrity"]
        self.assertFalse(note["ok"])
        self.assertEqual((note["losses"], note["accept_loss"]), ([self.LOSS], "token"))

    def test_consent_is_explicit_reported_and_replayed_after_a_crash(self):
        self.offline.losses = [self.LOSS]
        self.core.open_world(str(self.source), discard=True)
        self.assertCode("loss_token_mismatch", self.core.accept_source_losses, "wrong")
        self.assertIsNone(self.offline.accepted)
        self.core.accept_source_losses("token")
        self.offline.crash_on = "find_vobs"
        self.core.find_objects()
        self.assertEqual(self.offline.accepted, "token")
        self.assertEqual(self.core.save_world("lossy")["accepted_losses"], [self.LOSS])


class OfflineRecovery(CoreTestCase):
    def test_read_is_retried_on_a_rebuilt_session(self):
        added = self.core.add_object("zCVob", "NEW", [1, 2, 3])["id"]
        self.offline.crash_on = "get_object"
        self.assertEqual(self.core.get_object(added)["name"], "NEW")
        self.assertEqual(self.core.recoveries, 1)

    def test_mutation_is_not_repeated_after_a_crash(self):
        self.core.add_object("zCVob", "KEPT", [1, 2, 3])
        revision = self.core.revision
        self.offline.crash_on = "move_object"
        self.assertCode("backend_recovered", self.core.move_object, "vob:1", [999, 0, 0])
        self.assertEqual(self.core.revision, revision)
        self.assertEqual(self.core.get_object("vob:1")["position"], [10.0, 0.0, 10.0])
        self.assertEqual(self.core.get_object("vob:3")["name"], "KEPT")

    def test_replay_includes_undo_and_redo(self):
        self.core.move_object("vob:1", [20, 0, 0])
        self.core.move_object("vob:1", [30, 0, 0])
        self.core.undo()
        self.offline.crash_on = "get_object"
        self.assertEqual(self.core.get_object("vob:1")["position"], [20, 0, 0])
        self.core.redo()
        self.assertEqual(self.core.get_object("vob:1")["position"], [30, 0, 0])

    def test_replay_crosses_a_save(self):
        self.core.add_object("zCVob", "FIRST", [1, 2, 3])
        self.core.save_world("result")
        self.core.add_object("zCVob", "SECOND", [4, 5, 6])
        self.offline.crash_on = "find_vobs"
        names = {o["name"] for o in self.core.find_objects()["objects"]}
        self.assertTrue({"FIRST", "SECOND"} <= names)


class Preview(CoreTestCase):
    def test_engine_crash_during_refresh_is_retried_once(self):
        self.engine.fail_opens = 1
        self.core.refresh_preview()
        self.assertEqual(self.engine.opens, 2)
        self.assertTrue(self.core.status()["preview"]["current"])

    def test_repeated_engine_failure_is_reported(self):
        self.engine.fail_opens = 2
        self.assertCode("engine_failed", self.core.refresh_preview)
        preview = self.core.status()["preview"]
        self.assertEqual(preview["state"], "failed")
        self.assertEqual(preview["error"]["code"], "engine_failed")

    def test_closed_error_windows_are_shown_not_swallowed(self):
        """Podgląd zamykał okna błędów gry i nikomu o tym nie mówił."""
        self.assertNotIn("engine_dialogs", self.core.refresh_preview())
        original = self.engine.open_world

        def with_window(path):
            original(path)
            self.engine.dialogs = {"Error-Message: skipping object-chunk": 2}
        self.engine.open_world = with_window
        self.assertEqual(self.core.refresh_preview(full=True)["engine_dialogs"], [{"message": "Error-Message: skipping object-chunk", "count": 2}])
        self.engine.open_world = original
        self.assertNotIn("engine_dialogs", self.core.refresh_preview(full=True))

    def test_worlds_from_older_versions_are_announced_when_opened_and_saved(self):
        """Światy z 1.0.0-rc.1 i rc.2 mogą zatrzymać grę: użytkownik ma to zobaczyć bez pytania (zgłoszenie z GO3)."""
        note = self.core._visual_class_note({"visual_class_mismatches": 3})["visual_class_mismatches"]
        self.assertEqual(note["count"], 3)
        self.assertIn("repair_world", note["hint"])
        self.assertEqual(self.core._visual_class_note({"visual_class_mismatches": 0}), {})
        self.assertEqual(self.core._visual_class_note({}), {})

    def test_load_check_refuses_before_it_touches_the_preview(self):
        """Na Linuksie polecenie wywracało się zamiast odmówić (CI, 2026-12-31)."""
        def refuse():
            raise ZbError("engine_unsupported", "podgląd w silniku wymaga Windows")
        self.core.refresh_preview()
        self.engine._check_installation = refuse
        self.assertCode("engine_unsupported", self.core.engine_load_check)
        self.assertTrue(self.engine.running)
        self.assertTrue(self.core.status()["preview"]["current"])

    def test_failed_engine_does_not_block_editing_or_saving(self):
        self.engine.fail_opens = 2
        self.assertCode("engine_failed", self.core.refresh_preview)
        self.core.add_object("zCVob", "NEW", [1, 2, 3])
        self.assertTrue(self.core.save_world("result")["verified"])

    def test_engine_death_after_refresh(self):
        self.core.refresh_preview()
        self.engine.die_on_shot = True
        self.assertCode("engine_down", self.core.screenshot)
        self.assertEqual(self.core.status()["preview"]["state"], "engine_down")
        self.engine.die_on_shot = False
        self.core.refresh_preview()
        self.assertTrue(self.core.screenshot()["current"])

    def test_screenshot_reports_a_stale_frame(self):
        self.core.refresh_preview()
        self.core.move_object("vob:1", [5, 0, 0], relative=True)
        shot = self.core.screenshot()
        self.assertFalse(shot["current"])
        self.assertNotEqual(shot["world_revision"], shot["preview_revision"])

    def test_preview_tools_need_a_preview(self):
        self.assertCode("no_preview", self.core.screenshot)
        self.assertCode("no_preview", self.core.pick, 1, 1)
        self.assertCode("no_preview", self.core.engine_object, "vob:1")

    def test_pick_returns_the_persistent_id(self):
        self.core.refresh_preview()
        self.assertEqual(self.core.pick(5, 5)["id"], "vob:1")

    def test_engine_object_reports_the_engine_view(self):
        self.core.refresh_preview()
        found = self.core.engine_object("vob:1")
        self.assertEqual(found["status"], "matched")
        self.assertEqual(found["engine"]["position"], [10.0, 0.0, 10.0])

    def test_engine_find_reports_what_the_engine_loaded(self):
        self.core.refresh_preview()
        self.assertEqual(self.core.engine_find("bush")["count"], 1)
        self.core.delete_object("vob:1")
        self.core.refresh_preview()
        self.assertEqual(self.core.engine_find("BUSH")["count"], 0)

    def test_default_camera_looks_at_the_best_connected_waypoint(self):
        self.core.add_waypoint("WP_HUB", [900, 0, 900])
        self.core.connect_waypoints("WP_HUB", "WP_A")
        self.core.connect_waypoints("WP_HUB", "WP_B")
        self.core.add_waypoint("WP_C", [5, 5, 5])
        self.core.connect_waypoints("WP_HUB", "WP_C")
        self.core.refresh_preview()
        self.assertEqual(self.core.status()["camera"]["target"], [900, 0, 900])

    def assert_camera(self, position, target):
        for actual, expected in zip(self.engine.last_camera, (position, target)):
            for a, e in zip(actual, expected):
                self.assertAlmostEqual(a, e, places=3)

    def test_move_camera_forward_and_right_are_relative_to_the_view(self):
        self.core.refresh_preview()
        self.core.set_camera([0, 100, 0], [0, 100, 500])  # patrzy wzdłuż +Z
        self.core.move_camera(forward=300)
        self.assert_camera([0, 100, 300], [0, 100, 800])
        self.core.move_camera(right=200, up=50)
        self.assert_camera([200, 150, 300], [200, 150, 800])

    def test_move_camera_turns_before_it_moves(self):
        self.core.refresh_preview()
        self.core.set_camera([0, 0, 0], [0, 0, 500])
        self.core.move_camera(turn=90, forward=100)
        self.assert_camera([100, 0, 0], [600, 0, 0])

    def test_move_camera_tilt_is_limited(self):
        self.core.refresh_preview()
        self.core.set_camera([0, 0, 0], [0, 0, 500])
        self.core.move_camera(tilt=500)
        target = self.engine.last_camera[1]
        self.assertGreater(target[2], 1.0)
        self.assertGreater(target[1], 450.0)

    def test_move_camera_needs_a_preview(self):
        self.assertCode("no_preview", self.core.move_camera, forward=1)

    # ---- add_object(at): miejsce wskazane w widoku. Kamera (0, 100, 0) patrzy 45 stopni w dół, wzdłuż +Z; podłoga y=0.
    def view_over_floor(self):
        self.core.refresh_preview()
        self.core.set_camera([0, 100, 0], [0, 0, 100])
        original = self.offline.call

        def call(command, **p):
            if command != "raycast":
                return original(command, **p)
            origin, direction = p["origin"], p["direction"]
            if direction[1] >= 0:
                return {"hit": False}
            t = -origin[1] / direction[1]
            return {"hit": True, "point": [o + t * d for o, d in zip(origin, direction)]}
        self.offline.call = call

    def test_add_object_at_pixel_lands_under_that_pixel(self):
        self.view_over_floor()
        placed = self.core.add_object("zCVob", at={"pixel": [100, 200]})["object"]["position"]
        # rachunek niezależny od spatial: pole widzenia 90 x 60 stopni, klatka 400 x 300, środek piksela
        x, y = (100.5 - 200) / 200, -(200.5 - 150) / 150 * math.tan(math.radians(30))
        down, ahead = (-1 + y) / math.sqrt(2), (1 + y) / math.sqrt(2)
        t = -100 / down
        for got, want in zip(placed, [x * t, 0.0, ahead * t]):
            self.assertAlmostEqual(got, want, delta=0.02)
        self.assertLess(placed[0], 0)  # piksel z lewej strony kadru

    def test_add_object_at_camera_distance_is_in_the_middle_of_the_view(self):
        self.view_over_floor()
        placed = self.core.add_object("zCVob", at={"camera_distance": 50})["object"]["position"]
        side = 50 / math.sqrt(2)
        for got, want in zip(placed, [0.0, 100 - side, side]):
            self.assertAlmostEqual(got, want, delta=0.02)

    def test_add_object_at_refuses_bad_input_and_adds_nothing(self):
        self.view_over_floor()
        before = len(self.offline.doc["objects"])
        for at in ({}, {"pixel": [1, 2], "camera_distance": 5}, {"inne": 1}, {"pixel": [400, 10]}, {"pixel": [10, -1]}, {"pixel": [1]}, {"pixel": ["a", "b"]},
                   {"camera_distance": 0}, {"camera_distance": 1e9}, {"camera_distance": "x"}, {"camera_distance": None}, {"camera_distance": float("nan")}):
            self.assertCode("invalid_params", self.core.add_object, "zCVob", at=at)
        self.assertCode("invalid_params", self.core.add_object, "zCVob", position=[0, 0, 0], at={"camera_distance": 50})
        self.core.set_camera([0, 100, 0], [0, 200, 100])  # patrzy w niebo
        self.assertCode("no_surface", self.core.add_object, "zCVob", at={"pixel": [200, 100]})
        self.assertEqual(len(self.offline.doc["objects"]), before)

    def test_add_object_at_needs_a_preview(self):
        self.assertCode("no_preview", self.core.add_object, "zCVob", at={"camera_distance": 50})

    def test_focus_object_azimuth_and_elevation(self):
        self.core.refresh_preview()
        self.core.focus_object("vob:1", distance=500, azimuth=90, elevation=30)
        position = self.engine.last_camera[0]
        for got, want in zip(position, [10 + 500 * math.cos(math.radians(30)), 250.0, 10.0]):
            self.assertAlmostEqual(got, want, delta=0.01)

    def test_focus_object_points_the_camera_at_it(self):
        self.core.refresh_preview()
        self.core.focus_object("vob:1", distance=500)
        self.assertEqual(self.engine.last_camera[1], [10.0, 0.0, 10.0])

    def test_shutdown_stops_both_backends(self):
        self.core.refresh_preview()
        self.core.shutdown()
        self.assertFalse(self.offline.running)
        self.assertFalse(self.engine.running)


def vob(cls, name, pos, visual=""):
    return EngineVob(cls, name, visual, tuple(float(x) for x in pos), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))


class BindingRules(unittest.TestCase):
    def obj(self, oid, cls, name, pos, visual=None):
        return {"id": oid, "type": cls, "name": name, "position": pos, "visual": visual}

    def test_match_by_class_name_and_position(self):
        b = Binding([self.obj("vob:1", "zCVob", "TREE", [1, 2, 3])], [vob("zCVob", "TREE", [1.2, 2, 3])])
        self.assertEqual(b.lookup("vob:1")["status"], "matched")

    def test_unnamed_objects_match_by_position(self):
        b = Binding([self.obj("vob:1", "zCVob", "", [1, 2, 3]), self.obj("vob:2", "zCVob", "", [500, 2, 3])],
                    [vob("zCVob", "", [500, 2, 3]), vob("zCVob", "", [1, 2, 3])])
        self.assertEqual(b.summary()["matched"], 2)

    def test_two_engine_candidates_are_ambiguous(self):
        b = Binding([self.obj("vob:1", "zCVob", "", [1, 2, 3])], [vob("zCVob", "", [1, 2, 3]), vob("zCVob", "", [1, 2, 3])])
        self.assertEqual(b.lookup("vob:1"), {"status": "ambiguous", "candidates": 2})

    def test_visual_breaks_a_tie(self):
        b = Binding([self.obj("vob:1", "zCVob", "", [1, 2, 3], "A.3DS")],
                    [vob("zCVob", "", [1, 2, 3], "B.3DS"), vob("zCVob", "", [1, 2, 3], "a.3ds")])
        self.assertEqual(b.lookup("vob:1")["engine"]["visual"], "a.3ds")

    def test_two_ids_on_one_engine_object_are_both_ambiguous(self):
        b = Binding([self.obj("vob:1", "zCVob", "", [1, 2, 3]), self.obj("vob:2", "zCVob", "", [1, 2, 3])], [vob("zCVob", "", [1, 2, 3])])
        self.assertEqual(b.summary()["matched"], 0)
        self.assertEqual(b.summary()["ambiguous"], 2)

    def test_wrong_class_or_distance_is_unmatched(self):
        b = Binding([self.obj("vob:1", "zCVob", "X", [1, 2, 3]), self.obj("vob:2", "zCVob", "Y", [1, 2, 3])],
                    [vob("oCItem", "X", [1, 2, 3]), vob("zCVob", "Y", [90, 2, 3])])
        self.assertEqual(b.summary()["unmatched"], 2)

    def test_hit_on_an_unknown_object_has_no_id(self):
        b = Binding([], [vob("zCVob", "HERO", [1, 2, 3])])
        self.assertIsNone(b.resolve_hit("zCVob", "HERO", [1, 2, 3]))

    def test_world_sized_input_with_one_shared_class_and_no_names(self):
        n = 25000
        positions = [(float(i % 160) * 7.0, float(i // 160) * 7.0, 0.0) for i in range(n)]
        objects = [self.obj(f"vob:{i}", "zCVob", "", list(p)) for i, p in enumerate(positions)]
        started = time.perf_counter()
        b = Binding(objects, [vob("zCVob", "", p) for p in positions])
        self.assertLess(time.perf_counter() - started, 20.0)  # porównanie każdy z każdym trwało wiele minut
        self.assertEqual(b.summary()["matched"], n)

    def test_match_across_a_grid_cell_boundary(self):
        b = Binding([self.obj("vob:1", "zCVob", "", [0.99, 0, 0])], [vob("zCVob", "", [1.01, 0, 0])])
        self.assertEqual(b.lookup("vob:1")["status"], "matched")

    def test_dump_is_read_as_cp1250(self):
        line = "zCVob\tDRZEWO_ŻÓŁTE\tA.3DS\t1.0\t2.0\t3.0\t1\t0\t0\t0\t1\t0\n".encode("cp1250")
        self.assertEqual(parse_dump(line)[0].name, "DRZEWO_ŻÓŁTE")


class Imaging(unittest.TestCase):
    def test_bgra_top_left_tga_becomes_rgb_png(self):
        header = bytearray(18)
        header[2], header[12], header[14], header[16], header[17] = 2, 2, 1, 32, 0x28
        png, width, height = tga_to_png(bytes(header) + bytes([3, 2, 1, 255, 6, 5, 4, 255]))
        self.assertEqual((width, height), (2, 1))
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        start = png.index(b"IDAT")
        length = struct.unpack(">I", png[start - 4:start])[0]
        self.assertEqual(zlib.decompress(png[start + 4:start + 4 + length]), bytes([0, 1, 2, 3, 4, 5, 6]))

    def test_truncated_file_is_refused(self):
        header = bytearray(18)
        header[2], header[12], header[14], header[16] = 2, 10, 10, 32
        with self.assertRaises(ZbError):
            tga_to_png(bytes(header) + b"abc")


FAKE_CATALOG = [
    {"name": "bulk_move", "description": "Przesuwa wiele obiektów.", "requires_edit_session": True,
     "params": [{"name": "session", "type": "string", "required": True, "description": ""},
                {"name": "targets", "type": "any", "required": True, "description": "cele"},
                {"name": "offset", "type": "vec3 [x,y,z]", "required": True, "description": "wektor"}]},
    {"name": "select", "description": "Zapamiętuje zaznaczenie.", "requires_edit_session": False,
     "params": [{"name": "session", "type": "string", "required": True, "description": ""},
                {"name": "name", "type": "string", "required": True, "description": ""},
                {"name": "targets", "type": "any", "required": True, "description": ""}]},
    {"name": "find_near", "description": "Obiekty w promieniu.", "requires_edit_session": False,
     "params": [{"name": "session", "type": "string", "required": True, "description": ""},
                {"name": "center", "type": "vec3 [x,y,z]", "required": True, "description": ""},
                {"name": "radius", "type": "number", "required": True, "description": ""}]},
    {"name": "save_experimental", "description": "Nie powinno być widoczne.", "params": []},
]


class Api(CoreTestCase):
    def setUp(self):
        super().setUp()
        self.api = Dispatcher(self.core, registry=Registry(lambda: FAKE_CATALOG))

    def call(self, command, /, **params):
        response = self.api.handle({"command": command, "params": params})
        self.assertTrue(response["ok"], response)
        return response["result"]

    def error_code(self, request):
        response = self.api.handle(request)
        self.assertFalse(response["ok"], response)
        return response["error"]["code"]

    def test_every_command_is_implemented(self):
        for entries in ZENBRIDGE.values():
            for name in entries:
                if name not in ("describe", "shutdown"):
                    self.assertTrue(callable(getattr(self.core, name, None)), name)

    def test_success_keeps_the_request_id(self):
        response = self.api.handle({"id": 7, "command": "get_object", "params": {"id": "vob:1"}})
        self.assertEqual((response["ok"], response["id"], response["result"]["name"]), (True, 7, "BUSH"))

    def test_unknown_command(self):
        self.assertEqual(self.error_code({"command": "format_disk"}), "unknown_command")

    def test_private_methods_are_not_reachable(self):
        self.assertEqual(self.error_code({"command": "_close_session"}), "unknown_command")

    def test_missing_parameter(self):
        self.assertEqual(self.error_code({"command": "move_object", "params": {"id": "vob:1"}}), "invalid_params")

    def test_wrong_type(self):
        self.assertEqual(self.error_code({"command": "move_object", "params": {"id": "vob:1", "position": [1, 2]}}), "invalid_params")

    def test_unknown_parameter(self):
        self.assertEqual(self.error_code({"command": "undo", "params": {"steps": 3}}), "invalid_params")

    def test_unexpected_exception_becomes_internal_error(self):
        with mock.patch.object(self.core, "status", side_effect=RuntimeError("boom")):
            self.assertEqual(self.error_code({"command": "status"}), "internal_error")

    def test_describe_lists_zenbridge_engine_and_backend_commands(self):
        described = self.call("describe")
        listed = {name for group in described["groups"] for name in group["commands"]}
        own = {name for entries in ZENBRIDGE.values() for name in entries}
        self.assertTrue(own <= listed)
        self.assertTrue(set(catalog.ENGINE) <= listed)
        self.assertTrue({"bulk_move", "select", "find_near"} <= listed)
        self.assertNotIn("save_experimental", listed)
        self.assertEqual(described["command_count"], len(listed))

    def test_describe_one_command_has_its_schema_without_the_session(self):
        described = self.call("describe", command="bulk_move")
        self.assertEqual(set(described["params"]), {"targets", "offset"})
        self.assertEqual(described["params"]["offset"]["type"], "vec3")

    def test_describe_group(self):
        names = {c["command"] for c in self.call("describe", group="perception")["commands"]}
        self.assertTrue({"observe", "pick", "evaluate_placement", "preview_model", "frame_view"} <= names)

    def test_backend_command_that_changes_the_world_is_one_undoable_revision(self):
        before = self.core.revision
        result = self.call("bulk_move", targets=["vob:1", "vob:2"], offset=[0, 100, 0])
        self.assertTrue(result["changed"])
        self.assertNotEqual(self.core.revision, before)
        self.call("undo")
        self.assertEqual(self.core.revision, before)
        self.assertEqual(self.core.get_object("vob:1")["position"], [10.0, 0.0, 10.0])

    def test_journal_shows_who_changed_the_world_and_ignores_queries(self):
        self.api.handle({"command": "bulk_move", "params": {"targets": ["vob:1"], "offset": [0, 5, 0]}}, client="gui")
        self.api.handle({"command": "bulk_move", "params": {"targets": ["vob:2"], "offset": [0, 7, 0]}}, client="stdio")
        self.api.handle({"command": "world_summary", "params": {}}, client="stdio")
        self.api.handle({"command": "bulk_move", "params": {"targets": [], "offset": [0, 1, 0]}}, client="stdio")
        log = self.call("history_log")
        self.assertEqual([(e["client"], e["command"], e["changed"]) for e in log["entries"] if e["command"] == "bulk_move"],
                         [("gui", "bulk_move", True), ("stdio", "bulk_move", True)])
        self.assertTrue(all(e["command"] != "world_summary" for e in log["entries"]))
        self.assertEqual(log["revision"], self.core.revision)
        newer = self.call("history_log", since=log["entries"][0]["seq"])
        self.assertEqual(len(newer["entries"]), len(log["entries"]) - 1)
        self.call("undo")
        self.assertEqual(self.call("history_log", limit=1)["entries"][0]["command"], "undo")

    def test_journal_records_a_failed_changing_command_with_its_error_code(self):
        response = self.api.handle({"command": "move_object", "params": {"id": "vob:999", "position": [0, 0, 0]}}, client="gui")
        self.assertFalse(response["ok"])
        last = self.call("history_log", limit=1)["entries"][0]
        self.assertEqual((last["command"], last["ok"], last["client"]), ("move_object", False, "gui"))
        self.assertEqual(last["error"], response["error"]["code"])

    def test_backend_command_that_changed_nothing_creates_no_revision(self):
        before = self.core.revision
        result = self.call("bulk_move", targets=[], offset=[0, 1, 0])
        self.assertFalse(result["changed"])
        self.assertEqual(self.core.revision, before)

    def test_session_state_command_survives_a_backend_crash(self):
        self.call("select", name="mine", targets=["vob:1"])
        self.offline.crash_on = "get_object"
        self.core.get_object("vob:1")
        self.assertEqual(self.offline.doc["selections"], {"mine": ["vob:1"]})

    def test_parameters_of_backend_commands_are_validated(self):
        self.assertEqual(self.error_code({"command": "find_near", "params": {"center": [1, 2], "radius": 5}}), "invalid_params")
        self.assertEqual(self.error_code({"command": "find_near", "params": {"center": [1, 2, 3]}}), "invalid_params")

    def test_excluded_backend_command_is_not_callable(self):
        self.assertEqual(self.error_code({"command": "save_experimental"}), "unknown_command")

    def test_output_paths_are_confined_to_the_exports_directory(self):
        for path in ("../outside.obj", "C:/outside.obj", "a/../../outside.obj", "/outside.obj"):
            with self.subTest(path=path):
                with self.assertRaises(ZbError) as caught:
                    self.core._export_path(path)
                self.assertEqual(caught.exception.code, "invalid_path")
        inside = self.core._export_path("prefabs/stol.ZEN")
        self.assertEqual(inside, (self.tmp / "work" / "exports" / "prefabs" / "stol.ZEN").resolve())

    def test_engine_command_needs_a_preview(self):
        self.assertEqual(self.error_code({"command": "engine_trigger_fire", "params": {"name": "T"}}), "no_preview")

    def test_simulation_marks_the_preview_and_forces_a_full_reload(self):
        self.core.refresh_preview()
        self.call("engine_trigger_fire", name="EVT_TEST")
        self.assertIn(("trigger_fire", ["EVT_TEST"]), self.engine.synced)
        self.assertTrue(self.core.status()["preview"]["simulated"])
        self.core.move_object("vob:1", [1, 0, 0], relative=True)
        self.assertEqual(self.core.refresh_preview()["sync"]["mode"], "full")
        self.assertNotIn("simulated", self.core.status()["preview"])

    def test_hero_walk_turns_first_only_when_asked(self):
        self.call("refresh_preview")
        self.call("engine_hero_walk", position=[1, 2, 3])
        self.assertEqual(self.engine.synced[-1], ("hero_walk", [1.0, 2.0, 3.0]))
        self.call("engine_hero_walk", position=[1, 2, 3], turn_first=True)
        self.assertEqual(self.engine.synced[-1], ("hero_walk", [1.0, 2.0, 3.0, "turn"]))

    def test_read_only_engine_command_does_not_mark_the_preview(self):
        self.core.refresh_preview()
        self.call("engine_trigger_state", name="EVT_TEST")
        self.assertNotIn("simulated", self.core.status()["preview"])


class Http(CoreTestCase):
    def setUp(self):
        super().setUp()
        self.server = AppServer(Dispatcher(self.core), self.core, token="secret")
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.httpd.server_close)
        self.addCleanup(self.server.httpd.shutdown)

    def post(self, body, token="secret", host=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=10)
        self.addCleanup(conn.close)
        headers = {"Content-Type": "application/json"}
        if token is not None:
            headers["X-ZenBridge-Token"] = token
        if host is not None:
            headers["Host"] = host
        conn.request("POST", "/api", body=json.dumps(body), headers=headers)
        response = conn.getresponse()
        return response.status, json.loads(response.read())

    def test_call_with_token(self):
        status, payload = self.post({"command": "status"})
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])

    def test_client_that_left_is_not_reported_as_a_program_error(self):
        import contextlib
        import io

        def reported(error):
            with contextlib.redirect_stderr(io.StringIO()) as text:
                try:
                    raise error
                except Exception:
                    self.server.httpd.handle_error(None, ("127.0.0.1", 1))
            return text.getvalue()
        self.assertEqual(reported(ConnectionAbortedError(10053, "klient")), "")
        self.assertIn("ValueError", reported(ValueError("prawdziwy błąd")))  # innych błędów nie wolno ukryć

    def test_missing_token(self):
        self.assertEqual(self.post({"command": "status"}, token=None)[0], 401)

    def test_wrong_token(self):
        self.assertEqual(self.post({"command": "status"}, token="guess")[0], 401)

    def test_wrong_token_with_large_body_gets_an_answer(self):
        # Duża treść zostaje w gnieździe, dopóki serwer jej nie przeczyta; wtedy odpowiedź 401 musi dojść do klienta.
        for _ in range(5):
            status, payload = self.post({"command": "status", "pad": "x" * 300000}, token="guess")
            self.assertEqual(status, 401)
            self.assertEqual(payload["error"], "bad_token")

    def test_stalled_body_does_not_hold_the_server(self):
        # Klient deklaruje treść, ale jej nie wysyła: połączenie ma zostać zamknięte po limicie czasu,
        # a kolejne żądania nadal mają być obsłużone.
        import socket
        server = AppServer(Dispatcher(self.core), self.core, token="secret", request_timeout=0.5)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.httpd.server_close)
        self.addCleanup(server.httpd.shutdown)
        stalled = socket.create_connection(("127.0.0.1", server.port), timeout=10)
        self.addCleanup(stalled.close)
        stalled.sendall(b"POST /api HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nX-ZenBridge-Token: secret\r\nContent-Length: 500\r\n\r\n{" % server.port)
        started = time.monotonic()
        self.assertEqual(stalled.recv(4096), b"")  # serwer zamknął połączenie po limicie czasu
        self.assertLess(time.monotonic() - started, 5)
        conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
        self.addCleanup(conn.close)
        conn.request("POST", "/api", body=json.dumps({"command": "status"}), headers={"Content-Type": "application/json", "X-ZenBridge-Token": "secret"})
        self.assertEqual(conn.getresponse().status, 200)

    def test_connection_cap_refuses_extra_clients(self):
        import socket
        from zenbridge import server as server_module
        held = []
        for _ in range(server_module._MAX_CONNECTIONS):
            held.append(socket.create_connection(("127.0.0.1", self.server.port), timeout=5))
        self.addCleanup(lambda: [s.close() for s in held])
        time.sleep(0.2)
        extra = socket.create_connection(("127.0.0.1", self.server.port), timeout=5)
        self.addCleanup(extra.close)
        self.assertEqual(extra.recv(4096), b"")  # nadmiarowe połączenie zamknięte od razu
        for s in held:
            s.close()
        time.sleep(0.2)
        status, _ = self.post({"command": "status"})
        self.assertEqual(status, 200)

    def test_foreign_host_header(self):
        self.assertEqual(self.post({"command": "status"}, host="evil.example")[0], 403)

    def test_image_needs_token(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=10)
        self.addCleanup(conn.close)
        conn.request("GET", "/view.png")
        self.assertEqual(conn.getresponse().status, 401)


class Gui(unittest.TestCase):
    def test_gui_only_calls_commands_that_exist(self):
        page = (ROOT / "src" / "app" / "zenbridge" / "web" / "index.html").read_text(encoding="utf-8")
        used = set(re.findall(r'call\("([a-z_]+)"', page))
        self.assertGreater(len(used), 15)
        known = {name for entries in ZENBRIDGE.values() for name in entries}
        known |= set(catalog.READ) | set(catalog.MUTATE) | set(catalog.STATE) | set(catalog.EXPORT)  # polecenia backendu offline udostępnione pod własną nazwą
        known |= set(catalog.ENGINE)  # polecenia silnika (catalog.ENGINE) są w describe, np. engine_pfx_preview
        self.assertEqual(used - known, set())


class Completeness(unittest.TestCase):
    """Każde polecenie backendu jest udostępnione albo wyłączone z powodem. Katalog offline sprawdza test_real_offline.py."""

    def test_every_plugin_command_is_classified(self):
        source = (ROOT / "src" / "native" / "plugin" / "zenbridge_plugin.cc").read_text(encoding="utf-8")
        found = set(re.findall(r'cmd\.rfind\("([a-z_0-9]+)', source)) | set(re.findall(r'cmd == "([a-z_0-9]+)', source))
        self.assertGreater(len(found), 50)
        self.assertEqual(sorted(found - catalog.plugin_commands_known()), [])

    def test_no_stale_entries_in_the_plugin_classification(self):
        source = (ROOT / "src" / "native" / "plugin" / "zenbridge_plugin.cc").read_text(encoding="utf-8")
        for command in sorted(catalog.plugin_commands_known()):
            self.assertIn(f'"{command}', source, command)

    def test_offline_classes_do_not_overlap(self):
        sets = [catalog.READ, catalog.STATE, catalog.MUTATE, set(catalog.EXPORT), set(catalog.OFFLINE_EXCLUDED)]
        self.assertEqual(sum(len(s) for s in sets), len(set().union(*sets)))

    def test_every_exclusion_states_a_reason(self):
        for reasons in (catalog.OFFLINE_EXCLUDED, catalog.PLUGIN_EXCLUDED):
            for command, reason in reasons.items():
                self.assertGreater(len(reason), 10, command)


class LiveSync(CoreTestCase):
    def setUp(self):
        super().setUp()
        self.core.refresh_preview()
        self.opens = self.engine.opens

    def refresh(self):
        return self.core.refresh_preview()["sync"]

    def test_move_is_applied_without_reloading(self):
        self.core.move_object("vob:1", [5, 0, 0], relative=True)
        sync = self.refresh()
        self.assertEqual((sync["mode"], sync["operations"]), ("live", 1))
        self.assertEqual(self.engine.opens, self.opens)
        self.assertEqual(self.core.engine_object("vob:1")["engine"]["position"], [15.0, 0.0, 10.0])
        self.assertTrue(self.core.status()["preview"]["current"])

    def test_add_then_delete(self):
        added = self.core.add_object("zCVob", "NEW", [1, 2, 3], visual="A.3DS")["id"]
        self.assertEqual(self.refresh()["mode"], "live")
        self.assertEqual(self.core.engine_object(added)["status"], "matched")
        self.core.delete_object(added)
        self.assertEqual(self.refresh()["mode"], "live")
        self.assertEqual(self.engine.synced, ["A", "D"])
        self.assertEqual(self.core.engine_find("NEW")["count"], 0)

    def test_add_and_undo_before_refreshing_needs_no_operation(self):
        self.core.add_object("zCVob", "NEW", [1, 2, 3], visual="A.3DS")
        self.core.undo()
        self.assertEqual(self.refresh()["mode"], "none")
        self.assertEqual(self.engine.synced, [])

    def test_undo_of_a_synced_move_is_synced_back(self):
        self.core.move_object("vob:1", [5, 0, 0], relative=True)
        self.refresh()
        self.core.undo()
        self.assertEqual(self.refresh()["mode"], "live")
        self.assertEqual(self.core.engine_object("vob:1")["engine"]["position"], [10.0, 0.0, 10.0])

    def test_branching_history_is_followed_through_the_common_ancestor(self):
        self.core.move_object("vob:1", [5, 0, 0], relative=True)
        self.refresh()
        self.core.undo()
        self.core.move_object("vob:2", [0, 7, 0], relative=True)
        sync = self.refresh()
        self.assertEqual((sync["mode"], sync["operations"]), ("live", 2))

    def test_waynet_change_reloads(self):
        self.core.add_waypoint("WP_NEW", [1, 1, 1])
        sync = self.refresh()
        self.assertEqual(sync["mode"], "full")
        self.assertEqual(self.engine.opens, self.opens + 1)

    def test_property_change_reloads(self):
        self.core.set_property("vob:2", "range", 500)
        self.assertEqual(self.refresh()["mode"], "full")

    def test_adding_a_class_that_cannot_be_synced_reloads(self):
        self.core.add_object("zCVobLight", "LAMP", [1, 2, 3])
        self.assertEqual(self.refresh()["mode"], "full")

    def test_engine_refusal_falls_back_to_a_reload(self):
        self.engine.refuse_sync = True
        self.core.move_object("vob:1", [5, 0, 0], relative=True)
        sync = self.refresh()
        self.assertEqual(sync["mode"], "full")
        self.assertIn("odmówił", sync["reason"])

    def test_engine_state_that_does_not_match_the_data_falls_back_to_a_reload(self):
        self.engine.wrong_sync_result = True
        self.core.move_object("vob:1", [5, 0, 0], relative=True)
        sync = self.refresh()
        self.assertEqual(sync["mode"], "full")
        self.assertIn("inaczej niż dane", sync["reason"])

    def test_full_can_be_forced(self):
        self.core.move_object("vob:1", [5, 0, 0], relative=True)
        self.assertEqual(self.core.refresh_preview(full=True)["sync"]["mode"], "full")

    def test_dead_engine_reloads(self):
        self.core.move_object("vob:1", [5, 0, 0], relative=True)
        self.engine.stop()
        self.assertEqual(self.refresh()["mode"], "full")


class HistoryTree(unittest.TestCase):
    def test_union_of_both_sides(self):
        h = livesync.History()
        h.record(2, 1, {"a"})
        h.record(3, 2, {"b"})
        h.record(4, 2, {"c"})
        self.assertEqual(h.touched_between(3, 4), {"b", "c"})
        self.assertEqual(h.touched_between(1, 3), {"a", "b"})
        self.assertEqual(h.touched_between(3, 3), set())

    def test_unknown_change_on_the_path_refuses(self):
        h = livesync.History()
        h.record(2, 1, None)
        with self.assertRaises(livesync.NeedsReload):
            h.touched_between(1, 2)

    def test_unrelated_revisions_refuse(self):
        with self.assertRaises(livesync.NeedsReload):
            livesync.History().touched_between(1, 9)

    def test_add_with_model_bbox_is_live(self):
        # bbox wyliczony z modelu nie wymusza przeładowania (regresja z 2026-12-17: każde dodanie szło przez pełne odświeżenie)
        params = {"type": "zCVob", "name": "X", "position": [0, 0, 0], "visual": "A.3DS", "properties": {"bbox": [[0, 0, 0], [1, 1, 1]]}}
        self.assertEqual(livesync.touched_by("add_object", params, {"id": "vob:7"}), {"vob:7"})

    def test_add_with_other_properties_still_reloads(self):
        params = {"type": "zCVob", "name": "X", "position": [0, 0, 0], "visual": "A.3DS", "properties": {"bbox": [[0, 0, 0], [1, 1, 1]], "cd_static": True}}
        self.assertIsNone(livesync.touched_by("add_object", params, {"id": "vob:7"}))


class Spatial(unittest.TestCase):
    camera = spatial.Camera.from_view([0, 0, 0], [0, 0, 1], 90.0, 60.0, 800, 600)

    def assertVector(self, actual, expected, places=5):
        for a, e in zip(actual, expected):
            self.assertAlmostEqual(a, e, places=places)

    def test_basis_is_left_handed_with_y_up(self):
        self.assertVector(self.camera.right, [1, 0, 0])
        self.assertVector(self.camera.up, [0, 1, 0])

    def test_centre_ray_is_the_view_direction(self):
        self.assertVector(self.camera.ray(400, 300), [0, 0, 1])

    def test_project_inverts_ray(self):
        camera = spatial.Camera.from_view([100, 50, -30], [0.4, -0.3, 0.87], 99.8, 67.5, 1600, 900)
        for px, py in ((0, 0), (123, 456), (800, 450), (1599, 899)):
            point = [c + d * 777.0 for c, d in zip(camera.position, camera.ray(px, py))]
            x, y, _ = camera.project(point)
            self.assertAlmostEqual(x, px, places=3)
            self.assertAlmostEqual(y, py, places=3)

    def test_point_behind_the_camera(self):
        self.assertIsNone(self.camera.project([0, 0, -10]))

    def test_looking_straight_down_still_has_a_basis(self):
        camera = spatial.Camera.from_view([0, 100, 0], [0, -1, 0], 90, 60, 100, 100)
        self.assertAlmostEqual(math.hypot(*camera.right), 1.0, places=5)

    def test_yaw_matrix_matches_rotate_object(self):
        m = spatial.yaw_matrix(40)
        self.assertVector(m, [0.76604, 0, 0.64279, 0, 1, 0, -0.64279, 0, 0.76604], places=4)
        self.assertAlmostEqual(spatial.yaw_of(m[2::3]), 40.0, places=3)

    def box(self, yaw, position=(0, 0, 0)):
        m = spatial.yaw_matrix(yaw)
        return spatial.box_corners(list(position), m[0::3], m[1::3], m[2::3], [-100, 0, -20], [100, 80, 20])

    def test_overlap_of_touching_and_separate_boxes(self):
        self.assertEqual(spatial.footprint_overlap(self.box(0), [150, 0, -20], [250, 80, 20]), 0.0)
        self.assertAlmostEqual(spatial.footprint_overlap(self.box(0), [90, 0, -20], [250, 80, 20]), 10.0, places=3)

    def test_overlap_respects_rotation(self):
        obstacle = ([-10, 0, 60], [10, 80, 90])
        self.assertEqual(spatial.footprint_overlap(self.box(0), *obstacle), 0.0)
        self.assertGreater(spatial.footprint_overlap(self.box(90), *obstacle), 0.0)

    def test_no_overlap_above(self):
        self.assertEqual(spatial.footprint_overlap(self.box(0), [-10, 200, -10], [10, 300, 10]), 0.0)

    def test_framing_distance_grows_with_size(self):
        self.assertGreater(spatial.framing_distance(500, 90, 60), spatial.framing_distance(100, 90, 60))


class PerceptionTools(CoreTestCase):
    def setUp(self):
        super().setUp()
        self.core.refresh_preview()
        self.core.set_camera([10, 0, -500], [10, 0, 10])

    def sample(self, px, py, cls="", name="", position=(0, 0, 0), distance=100.0):
        return {"px": px, "py": py, "hit": True, "class": cls, "name": name, "vob_position": position, "point": (0, 0, 0), "distance": distance}

    def test_observe_groups_samples_by_object_and_resolves_ids(self):
        bush = dict(cls="zCVob", name="BUSH", position=(10.0, 0.0, 10.0))
        self.engine.samples = [self.sample(10, 10, **bush), self.sample(30, 40, distance=80.0, **bush), self.sample(50, 50),
                               {"px": 60, "py": 5, "hit": False}, self.sample(70, 70, cls="oCNpc", name="HERO", position=(9.0, 9.0, 9.0))]
        seen = self.core.observe(columns=5, rows=1)
        self.assertEqual(seen["share"], {"objects": 0.6, "world_geometry": 0.2, "no_hit": 0.2})
        first = seen["objects"][0]
        self.assertEqual((first["id"], first["samples"], first["bbox_px"], first["distance"]), ("vob:1", 2, [10, 10, 30, 40], 80.0))
        self.assertEqual(seen["objects_without_id"], 1)
        self.assertEqual(seen["camera"]["fov_x"], 90.0)
        self.assertTrue(seen["current"])

    def test_observe_needs_a_preview(self):
        self.core.close_world(discard=True)
        self.assertCode("no_world", self.core.observe)

    def test_project_points(self):
        out = self.core.project_points([[10, 0, 10], [10, 0, -900]])["points"]
        self.assertEqual(out[0]["pixel"], [200.0, 150.0])
        self.assertTrue(out[0]["in_frame"])
        self.assertFalse(out[1]["in_front"])

    def test_measure_object(self):
        measured = self.core.measure_object("vob:1")
        self.assertEqual(measured["size"], [20.0, 20.0, 20.0])
        self.assertEqual(measured["world_bounds"], {"min": [0.0, -10.0, 0.0], "max": [20.0, 10.0, 20.0]})

    def test_measure_unknown_object(self):
        self.assertCode("not_addressable", self.core.measure_object, "vob:999")

    def test_frame_view_needs_exactly_one_kind_of_target(self):
        self.assertCode("invalid_params", self.core.frame_view)
        self.assertCode("invalid_params", self.core.frame_view, ids=["vob:1"], box_min=[0, 0, 0], box_max=[1, 1, 1])

    def test_frame_view_picks_a_direction_that_sees_the_target(self):
        calls = {"n": 0}

        def scan(columns, rows):
            calls["n"] += 1
            if calls["n"] == 3:
                return [self.sample(1, 1, cls="zCVob", name="BUSH", position=(10.0, 0.0, 10.0))] * 10
            return [self.sample(1, 1)] * 10

        with mock.patch.object(self.engine, "scan", scan):
            framed = self.core.frame_view(ids=["vob:1"], azimuths=4)
        self.assertEqual((framed["azimuth"], framed["score"]), (180.0, 1.0))
        self.assertTrue(framed["unobstructed"])

    def test_evaluate_placement_snaps_to_the_ground_and_reports_overlaps(self):
        report = self.core.evaluate_placement("BOX.3DS", [10, 300, 10])
        self.assertEqual(report["position"], [10, 10.0, 10])
        self.assertEqual(report["ground"]["height"], 0.0)
        self.assertIn("object_overlap", [i["code"] for i in report["issues"]])
        self.assertEqual(report["collisions"][0]["id"], "vob:1")
        self.assertFalse(report["ok"])

    def test_evaluate_placement_can_ignore_the_object_being_moved(self):
        report = self.core.evaluate_placement("BOX.3DS", [10, 300, 10], ignore_ids=["vob:1"])
        self.assertTrue(report["ok"], report["issues"])

    def test_model_probe_leaves_nothing_behind(self):
        self.engine.synced.clear()
        self.core.evaluate_placement("BOX.3DS", [5000, 300, 5000])
        kinds = [k for k in self.engine.synced if k in ("A", "D")]
        self.assertEqual(kinds, ["A", "D"])


MATERIAL_FOR_PROPERTIES = "OCODWABIGWOODMI"


class BusyFiles(unittest.TestCase):
    """Plik poleceń gry trzymany przez chwilę przez inny proces przerywał wb_apply (E33)."""

    def test_removal_waits_for_a_short_lock_and_reports_a_long_one(self):
        from zenbridge import engine_backend
        client, calls = engine_backend.zenbridge_client, []

        def busy(times):
            def remove(path):
                calls.append(path)
                if len(calls) <= times:
                    raise PermissionError(5, "Odmowa dostępu")
            return remove
        with mock.patch.object(client.os, "remove", busy(3)):
            client.remove_file("x", delay=0)
        self.assertEqual(len(calls), 4)
        calls.clear()
        with mock.patch.object(client.os, "remove", busy(99)), self.assertRaises(PermissionError):
            client.remove_file("x", attempts=5, delay=0)
        client.remove_file(str(Path(tempfile.gettempdir()) / "nie-ma-takiego-pliku-zb"))


class FrameSmallerThanTheViewport(unittest.TestCase):
    """Ekran bez trybu 1600x900: gra rysuje 1440x900, a kamera silnika nadal podaje 1600x900 (regresja RC2, 2026-12-29)."""

    def setUp(self):
        from zenbridge.engine_backend import EngineBackend
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.shots = self.tmp / "System" / "zenbridge-shots"
        self.shots.mkdir(parents=True)
        self.engine = EngineBackend(self.tmp, self.tmp / "plugin.dll", self.tmp / "orig")
        self.engine._require_world = lambda: None
        self.size, self.calls = (1440, 900), []
        self.engine._call = self._call

    def _call(self, command, args=(), **params):
        self.calls.append((command, list(args)))
        if command == "shot":
            w, h = self.size
            header = bytearray(18)
            header[2], header[12:14], header[14:16], header[16] = 2, w.to_bytes(2, "little"), h.to_bytes(2, "little"), 32
            (self.shots / params["file"]).write_bytes(bytes(header) + bytes(w * h * 4))
        if command == "cam_info":
            return {"pos": [0, 0, 0], "at": [0, 0, 1], "fov_x": 90.0, "fov_y": 60.0, "vp": {"xmin": 0, "ymin": 0, "xdim": 1600, "ydim": 900}}
        if command == "scan":
            (self.engine.system / "zenbridge-scan.tsv").write_text("800\t450\t0\n1599\t899\t0\n0\t0\t0\n")
        return {}

    def test_camera_has_the_size_of_the_image(self):
        camera = self.engine.camera()
        self.assertEqual((camera.width, camera.height), (1440, 900))
        self.assertAlmostEqual(camera.project((0, 0, 100))[0], 720, delta=1)
        self.engine.camera()
        self.assertEqual(sum(c == "shot" for c, _ in self.calls), 1)  # rozmiar wystarczy poznać raz

    def test_scan_and_pick_use_image_pixels(self):
        self.assertEqual([(s["px"], s["py"]) for s in self.engine.scan(3, 1)], [(720, 450), (1439, 899), (0, 0)])
        self.engine.pick(720, 450)
        self.assertEqual(self.calls[-1], ("pick", [800, 450, 100000]))

    def test_supported_mode_changes_nothing(self):
        self.size = (1600, 900)
        self.engine.pick(1234, 567)
        self.assertEqual(self.calls[-1], ("pick", [1234, 567, 100000]))
        self.assertEqual([s["px"] for s in self.engine.scan(3, 1)], [800, 1599, 0])


class PreviewSlots(unittest.TestCase):
    """Slot podglądu: aktywny (potwierdzony przez silnik) a docelowy; porażki przeniesienia, wczytania i konfiguracji."""

    def setUp(self):
        from zenbridge.engine_backend import EngineBackend, LIVE_WORLDS
        self.live = LIVE_WORLDS
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        game = self.tmp / "game"
        (game / "System").mkdir(parents=True)
        (game / "_work/Data/Worlds").mkdir(parents=True)
        self.folder = game / "_work/Data/Worlds"
        self.engine = EngineBackend(game, self.tmp / "plugin.dll", self.tmp / "orig")
        self.calls = []
        self.fail = {}
        self.engine.start = lambda: None
        self.engine.stop = self._stop
        self.engine._call = self._call
        self.stops = 0
        self.alive = True

    def _stop(self):
        self.stops += 1
        self.engine._reset_world_state()

    def _call(self, command, **params):
        self.calls.append((command, params))
        failure = self.fail.get(command)
        if failure is not None:
            raise failure
        if command == "open":
            return {"loaded_world": params["name"][:-4].upper()}
        return {}

    def _zen(self, text="x"):
        path = self.tmp / "src.zen"
        path.write_text(text)
        return path

    def _present(self):
        return sorted(f.name for f in self.folder.iterdir())

    def test_successful_open_confirms_the_slot_and_moves_on_next_time(self):
        self.engine.open_world(self._zen())
        self.assertEqual(self.engine._active_slot, 0)
        self.assertEqual(self.engine._unconfirmed_slots, set())
        self.engine.open_world(self._zen())
        self.assertEqual(self.engine._active_slot, 1)
        self.assertEqual(self._present(), [self.live[1]])

    def test_bloated_game_is_restarted_before_the_next_world(self):
        answers = {"memstat": {"private_mb": 1500.0}}
        plain = self.engine._call
        self.engine._call = lambda command, **p: answers.get(command) or plain(command, **p)
        type(self.engine).running, original = property(lambda e: True), type(self.engine).running
        self.addCleanup(setattr, type(self.engine), "running", original)
        self.engine.open_world(self._zen())  # pierwszy świat: nie ma czego sprawdzać
        self.assertEqual((self.stops, self.engine.memory_restarts), (0, 0))
        self.engine.open_world(self._zen())
        self.assertEqual((self.stops, self.engine.memory_restarts, self.engine.memory_mb), (1, 1, 1500.0))
        self.assertTrue(self.engine._world_loaded)  # nowa gra ma już wczytany świat
        answers["memstat"] = {"private_mb": 400.0}
        self.engine.open_world(self._zen())
        self.assertEqual(self.stops, 1)
        self.fail["memstat"] = ZbError("engine_unknown_command", "stara wtyczka")
        answers.clear()
        self.engine.open_world(self._zen())  # brak pomiaru nie blokuje pracy
        self.assertEqual(self.stops, 1)

    def test_failed_file_move_keeps_the_active_slot_and_its_file(self):
        self.engine.open_world(self._zen("first"))
        with mock.patch("zenbridge.engine_backend.shutil.move", side_effect=OSError("dysk pełny")):
            with self.assertRaises(ZbError) as raised:
                self.engine.open_world(self._zen("second"))
        self.assertEqual(raised.exception.code, "engine_move_failed")
        self.assertEqual(self.engine._active_slot, 0)
        self.assertEqual(self.engine._unconfirmed_slots, set())
        self.assertEqual((self.folder / self.live[0]).read_text(), "first")  # plik używany przez silnik nietknięty
        self.engine.open_world(self._zen("third"))  # po porażce następna próba używa innego slotu niż aktywny
        self.assertEqual(self.engine._active_slot, 1)

    def test_failed_world_load_does_not_move_the_active_slot_and_protects_the_target(self):
        self.engine.open_world(self._zen("first"))
        self.fail["open"] = ZbError("engine_open_failed", "silnik odrzucił")
        with self.assertRaises(ZbError):
            self.engine.open_world(self._zen("second"))
        self.assertEqual(self.engine._active_slot, 0, "aktywny jest nadal slot potwierdzony przez silnik")
        self.assertEqual(self.engine._unconfirmed_slots, {1}, "slot docelowy jest tylko podejrzany")
        self.assertEqual((self.folder / self.live[0]).read_text(), "first")
        del self.fail["open"]
        self.engine.open_world(self._zen("third"))
        self.assertEqual(self.engine._active_slot, 2)  # ani aktywny (0), ani podejrzany (1)
        self.assertEqual(self.engine._unconfirmed_slots, set())

    def test_engine_that_loaded_another_of_our_files_makes_that_one_active(self):
        self.engine.open_world(self._zen("first"))
        self.engine._call = lambda command, **p: {"loaded_world": self.live[3][:-4]} if command == "open" else {}
        with self.assertRaises(ZbError):
            self.engine.open_world(self._zen("second"))
        self.assertEqual(self.engine._active_slot, 3)
        self.assertEqual(self.engine._unconfirmed_slots, set())

    def test_failure_after_the_world_changed_keeps_the_new_slot_active(self):
        self.engine.open_world(self._zen("first"))
        self.fail["cam_own"] = ZbError("engine_failed", "konfiguracja kamery")
        with self.assertRaises(ZbError):
            self.engine.open_world(self._zen("second"))
        self.assertEqual(self.engine._active_slot, 1, "silnik już wczytał świat, więc to jest slot aktywny")
        self.assertTrue(self.engine._world_loaded)
        del self.fail["cam_own"]
        self.engine.open_world(self._zen("third"))
        self.assertEqual(self.engine._active_slot, 2)
        self.assertEqual(self._present(), [self.live[2]])

    def test_failed_first_setup_is_repeated_not_skipped(self):
        self.fail["suppress_menu"] = ZbError("engine_failed", "menu")
        with self.assertRaises(ZbError):
            self.engine.open_world(self._zen())
        self.assertFalse(self.engine._menu_ready)
        self.assertEqual(self.engine._active_slot, 0)
        del self.fail["suppress_menu"]
        self.calls.clear()
        self.engine.open_world(self._zen())
        self.assertIn("suppress_menu", [c for c, _ in self.calls])
        self.assertTrue(self.engine._menu_ready)

    def test_only_suspect_slots_left_restarts_the_engine_instead_of_blocking(self):
        self.engine._active_slot, self.engine._world_loaded = None, False
        self.engine._unconfirmed_slots = set(range(len(self.live)))
        self.engine.open_world(self._zen())
        self.assertEqual(self.stops, 1)
        self.assertEqual(self.engine._active_slot, 0)


class EngineDefaults(unittest.TestCase):
    def test_a_new_light_is_on_static_white_and_the_agent_value_wins(self):
        merged, applied = defaults.with_defaults("zCVobLight", {"range": 800, "color": [255, 0, 0, 255]})
        self.assertTrue(merged["is_static"])
        self.assertNotIn("on", merged)  # ZEN nie zapisuje on dla świateł statycznych
        dynamic, _ = defaults.with_defaults("zCVobLight", {"is_static": False, "range": 300})
        self.assertTrue(dynamic["on"] and not dynamic["can_move"])
        self.assertEqual(merged["color"], [255, 0, 0, 255])
        self.assertEqual(merged["range"], 800)
        self.assertNotIn("color", applied)
        self.assertIn("quality", applied)

    def test_a_new_trigger_reacts_and_a_new_mover_is_unlocked(self):
        trigger, _ = defaults.with_defaults("zCTrigger", None)
        self.assertTrue(trigger["react_to_on_trigger"] and trigger["respond_to_pc"] and trigger["start_enabled"])
        self.assertEqual(trigger["max_activation_count"], -1)
        self.assertFalse(defaults.with_defaults("zCMover", None)[0]["locked"])

    def test_classes_without_defaults_are_left_alone(self):
        self.assertEqual(defaults.with_defaults("zCVob", {"a": 1}), ({"a": 1}, []))

    def test_hints_name_the_setting_that_makes_an_object_inert(self):
        self.assertTrue(any("range" in h for h in defaults.hints("zCVobLight", {})))
        self.assertEqual(defaults.hints("zCVobLight", {"range": 500}), [])
        self.assertTrue(any("sound_name" in h for h in defaults.hints("zCVobSound", {})))
        self.assertTrue(any("target" in h for h in defaults.hints("zCTrigger", {})))
        self.assertEqual(defaults.hints("zCVob", {}), [])

    def test_every_default_class_is_known_to_the_property_registry_naming(self):
        for vob_type, values in defaults.ENGINE_DEFAULTS.items():
            self.assertTrue(vob_type.startswith(("zC", "oC")), vob_type)
            self.assertTrue(all(isinstance(k, str) for k in values), vob_type)


class FindObjectsFilters(unittest.TestCase):
    compare = staticmethod(__import__("zenbridge.core", fromlist=["Core"]).Core._compare)

    def test_operators(self):
        self.assertTrue(self.compare(1500, ">", 1000) and self.compare(1000, ">=", 1000) and self.compare(5, "<", 6))
        self.assertTrue(self.compare("NW_HARBOUR_BARREL", "contains", "barrel"))
        self.assertTrue(self.compare("ZB_LAMP_01", "regex", "^zb_"))
        self.assertTrue(self.compare(False, "==", False) and self.compare(1, "!=", 2))

    def test_incomparable_values_do_not_match_instead_of_failing(self):
        self.assertFalse(self.compare("text", ">", 5))

    def test_unknown_operator_is_an_error(self):
        with self.assertRaises(ZbError):
            self.compare(1, "~", 1)

    def test_every_category_names_classes_once(self):
        from zenbridge.core import Core
        every = [c for classes in Core.CATEGORIES.values() for c in classes]
        self.assertEqual(len(every), len(set(every)))


class BaseDefaults(unittest.TestCase):
    def test_mobs_collide_with_the_player_but_not_the_level(self):
        merged, applied = defaults.with_defaults("oCMobInter", None)
        self.assertEqual((merged["cd_static"], merged["cd_dynamic"], merged["vob_static"]), (False, True, True))
        self.assertEqual((merged["hp"], merged["state_count"]), (10, 1))
        self.assertIn("state_count", applied)
        self.assertTrue(defaults.with_defaults("oCMobContainer", None)[0]["cd_static"])

    def test_lights_and_sounds_have_no_collision(self):
        for cls in ("zCVobLight", "zCVobSound", "zCPFXController", "oCZoneMusic", "zCVobSpot"):
            merged, _ = defaults.with_defaults(cls, None)
            self.assertEqual((merged["cd_static"], merged["cd_dynamic"]), (False, False), cls)

    def test_the_agent_value_wins_over_the_base_default(self):
        merged, applied = defaults.with_defaults("oCMobInter", {"cd_static": True, "hp": 50})
        self.assertEqual((merged["cd_static"], merged["hp"]), (True, 50))
        self.assertNotIn("hp", applied)

    def test_an_unlisted_class_gets_nothing(self):
        self.assertEqual(defaults.with_defaults("zCVob", None), ({}, []))


class ContainerItems(unittest.TestCase):
    fmt = staticmethod(__import__("zenbridge.core", fromlist=["Core"]).Core.format_container_items)

    def test_format_matches_the_spacer_notation(self):
        self.assertEqual(self.fmt([{"instance": "itfo_apple", "count": 3}, {"instance": "ITMI_GOLD"}, "ITFO_BREAD"]), "ITFO_APPLE:3,ITMI_GOLD,ITFO_BREAD")
        self.assertEqual(self.fmt([]), "")

    def test_unknown_item_keys_are_refused_instead_of_silently_ignored(self):
        with self.assertRaises(ZbError) as ctx:
            self.fmt([{"instance": "ITMI_GOLD", "amount": 7}])  # "amount" zamiast "count" dawało po cichu ilość 1
        self.assertEqual(ctx.exception.details["unknown"], ["amount"])

    def test_bad_names_and_counts_are_refused(self):
        for bad in ([{"instance": "ITFO APPLE"}], [{"instance": "ITFO_APPLE", "count": 0}], [{"instance": "ITFO_APPLE", "count": 1.5}],
                    [{"instance": "ITFO.APPLE"}], "ITFO_APPLE", [{"count": 2}]):
            with self.assertRaises(ZbError):
                self.fmt(bad)


class EngineLightPresets(unittest.TestCase):
    ARCHIVE = """ZenGin Archive
ver 1
zCArchiverGeneric
ASCII
saveGame 0
date 25.7.2003 20:50:39
user x
END
objects 2       
END

numVobLightPresets=int:2
[% zCVobLightPreset 0 0]
\tpresetName=string:FIRE
\tlightType=enum:0
\trange=float:100
\tcolor=color:255 0 0 255
\tspotConeAngle=float:0
\tlightStatic=bool:0
\tlightQuality=enum:2
\tlensflareFX=string:
\tturnedOn=bool:1
\trangeAniScale=string:1 0.5 
\trangeAniFPS=float:4
\trangeAniSmooth=bool:1
\tcolorAniList=string:(255 0 0) (255 128 0) 200 
\tcolorAniFPS=float:8
\tcolorAniSmooth=bool:0
\tcanMove=bool:0
[]
[% zCVobLightPreset 0 1]
\tpresetName=string:TEST
\tlightType=enum:1
\trange=float:250.5
\tcolor=color:1 2 3 4
\tspotConeAngle=float:45
\tlightStatic=bool:1
\tlightQuality=enum:0
\tlensflareFX=string:FLARE
[]
"""

    def test_parse_reads_every_field_and_fills_missing_ones_with_defaults(self):
        presets = lightpresets.parse(self.ARCHIVE)
        fire = presets["FIRE"]
        self.assertEqual((fire["range"], fire["color"], fire["is_static"], fire["quality"], fire["color_animation_smooth"]), (100.0, [255, 0, 0, 255], False, 2, False))
        self.assertEqual(fire["range_animation_scale"], [1.0, 0.5])
        self.assertEqual(fire["color_animation_list"], [[255, 0, 0, 255], [255, 128, 0, 255], [200, 200, 200, 255]])  # sam numer to szarość
        test = presets["TEST"]
        self.assertEqual((test["light_type"], test["range"], test["cone_angle"], test["is_static"], test["lensflare_fx"], test["on"]), (1, 250.5, 45.0, True, "FLARE", True))

    def test_write_then_parse_is_lossless(self):
        presets = lightpresets.parse(self.ARCHIVE)
        text = lightpresets.write(presets)
        self.assertTrue(text.startswith("ZenGin Archive"))
        self.assertIn("numVobLightPresets=int:2", text)
        self.assertEqual(lightpresets.parse(text), presets)

    def test_files_that_are_not_light_presets_are_refused(self):
        for bad in ("hello", "ZenGin Archive\nver 1\nEND\n"):
            with self.assertRaises(ZbError):
                lightpresets.parse(bad)


class WorldTextures(unittest.TestCase):
    def core(self, tex_names, materials):
        core = Core.__new__(Core)
        core._lock = threading.RLock()
        core._require_world = lambda: None

        def read(command, **p):
            if command == "asset_list":
                names = sorted(tex_names)
                page = names[p.get("offset", 0):p.get("offset", 0) + p["limit"]]
                return {"entries": [{"name": n} for n in page], "has_more": p.get("offset", 0) + len(page) < len(names)}
            if command == "list_materials":
                return {"items": materials}
            raise AssertionError(command)
        core._read = read
        return core

    def test_missing_textures_and_details_are_reported_with_their_materials(self):
        core = self.core({"WALL_01-C.TEX", "FLOOR-C.TEX"}, [
            {"name": "M_WALL", "texture": "WALL_01.TGA", "detail_object": ""},
            {"name": "M_GONE", "texture": "GONE.TGA", "detail_object": ""},
            {"name": "M_GONE2", "texture": "gone.tga", "detail_object": "NODETAIL.TGA"},
            {"name": "M_NONE", "texture": "", "detail_object": ""}])
        result = core.check_world_textures()
        self.assertEqual(result["missing_count"], 2)
        missing = {m["texture"]: m for m in result["missing"]}
        self.assertEqual(set(missing), {"GONE.TGA", "NODETAIL.TGA"})
        self.assertEqual(missing["GONE.TGA"]["materials"], ["M_GONE", "M_GONE2"])

    def test_empty_catalog_asks_for_mounting_and_long_catalogs_are_paged(self):
        with self.assertRaises(ZbError) as raised:
            self.core(set(), []).check_world_textures()
        self.assertEqual(raised.exception.code, "assets_not_mounted")
        names = {f"T{i:05d}-C.TEX" for i in range(2500)}
        core = self.core(names, [{"name": "A", "texture": "T02499.TGA"}, {"name": "B", "texture": "T00000.TGA"}])
        self.assertEqual(core.check_world_textures()["missing_count"], 0)


class MoverKeys(unittest.TestCase):
    edit = staticmethod(__import__("zenbridge.core", fromlist=["Core"]).Core.edit_keyframes)
    base = [{"position": [0.0, 0.0, 0.0], "rotation": [0.0, 0.0, 0.0, 1.0]}, {"position": [0.0, 100.0, 0.0], "rotation": [0.0, 0.0, 0.0, 1.0]}]

    def test_add_insert_remove_set(self):
        added = self.edit(self.base, "add", position=[1, 2, 3])
        self.assertEqual((len(added), added[-1]["position"], added[-1]["rotation"]), (3, [1.0, 2.0, 3.0], [0.0, 0.0, 0.0, 1.0]))
        self.assertEqual(self.edit(self.base, "insert", index=1, position=[5, 5, 5])[1]["position"], [5.0, 5.0, 5.0])
        self.assertEqual(len(self.edit(self.base, "remove", index=0)), 1)
        self.assertEqual(self.edit(self.base, "set", index=1, position=[0, 200, 0])[1]["position"], [0.0, 200.0, 0.0])

    def test_input_is_not_modified_and_errors_are_refused(self):
        self.edit(self.base, "set", index=0, position=[9, 9, 9])
        self.assertEqual(self.base[0]["position"], [0.0, 0.0, 0.0])
        for args in (("remove", 5), ("set", 0), ("insert", 9), ("fly", 0)):
            with self.assertRaises(ZbError):
                self.edit(self.base, args[0], index=args[1], position=[1, 1, 1] if args[0] == "insert" else None)
        with self.assertRaises(ZbError):
            self.edit(self.base, "add", position=[1, 2])


class NewWorld(CoreTestCase):
    def test_new_world_writes_an_empty_archive_and_opens_it(self):
        with mock.patch.object(self.core, "open_world", return_value={"objects": 0}) as opened:
            result = self.core.new_world("MOJA_LOKACJA")
        path = Path(result["created"])
        self.assertTrue(path.is_file())
        self.assertIn("zCWayNet", path.read_text(encoding="ascii"))
        opened.assert_called_once()
        with self.assertRaises(ZbError):
            self.core.new_world("MOJA_LOKACJA")
        with self.assertRaises(ZbError):
            self.core.new_world("../zle")

    def test_a_failed_open_leaves_no_file_behind(self):
        with mock.patch.object(self.core, "open_world", side_effect=ZbError("x", "y")):
            with self.assertRaises(ZbError):
                self.core.new_world("NIEUDANY")
        self.assertFalse((Path(self.core.config.work_dir) / "new_worlds" / "NIEUDANY.ZEN").exists())


class PortableLayout(unittest.TestCase):
    """Folder przenośny (Install-ZenBridge.ps1): bin/, game-copy/, work/ obok programu; config z BOM (PowerShell 5.1)."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        # wartości domyślne sprawdzamy bez zmiennych, którymi regresja wskazuje badany program
        clean = mock.patch.dict(os.environ, {k: "" for k in os.environ if k.startswith("ZENBRIDGE_")})
        clean.start()
        self.addCleanup(clean.stop)

    def test_defaults_follow_the_portable_layout_when_bin_exists(self):
        (self.root / "bin").mkdir()
        (self.root / "bin" / "zenbridge-offline.exe").write_bytes(b"")
        cfg = config.load(self.root)
        self.assertEqual(cfg.offline_exe, self.root / "bin" / "zenbridge-offline.exe")
        self.assertEqual(cfg.plugin_dll, self.root / "bin" / "ZenBridgeNative.dll")
        self.assertEqual(cfg.game_dir, self.root / "game-copy")
        self.assertEqual(cfg.work_dir, self.root / "work")

    def test_defaults_follow_the_repository_layout_without_bin(self):
        cfg = config.load(self.root)
        self.assertEqual(cfg.game_dir, self.root / "sandbox" / "native-regression" / "game")
        self.assertEqual(cfg.work_dir, self.root / "sandbox" / "zenbridge")

    def test_local_config_with_a_byte_order_mark_is_read(self):
        (self.root / "config").mkdir()
        (self.root / "config" / "local.zenbridge.json").write_bytes(b"\xef\xbb\xbf" + json.dumps({"game_dir": "kopia", "work_dir": "dane"}).encode())
        cfg = config.load(self.root)
        self.assertEqual(cfg.game_dir, self.root / "kopia")
        self.assertEqual(cfg.work_dir, self.root / "dane")


class CompileProgress(unittest.TestCase):
    def make(self):
        from zenbridge.geometry_ops import GeometryCommands

        class Engine:
            stops = 0

            def stop(self):
                self.stops += 1

            def log_tail(self, lines=4):
                return ["compile_light before GenerateStaticWorldLighting"]

        class Fake(GeometryCommands):
            pass
        fake = Fake()
        fake.engine = Engine()
        fake._session_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, fake._session_dir, True)
        return fake

    def test_idle_progress_and_cancel(self):
        fake = self.make()
        self.assertEqual(fake.compile_progress(), {"running": False})
        self.assertFalse(fake.compile_cancel()["cancelled"])

    def test_progress_during_a_compile_and_cancel_without_retry(self):
        fake = self.make()
        entered, release, calls, outcome = threading.Event(), threading.Event(), [], {}

        def action():
            calls.append(1)
            entered.set()
            release.wait(5)
            raise EngineLost("gra zakończyła działanie")

        def run():
            try:
                fake._compile_stage("lighting", action)
            except ZbError as e:
                outcome["error"] = e
        thread = threading.Thread(target=run)
        thread.start()
        self.assertTrue(entered.wait(5))
        progress = fake.compile_progress()  # działa w trakcie kompilacji, bez blokady
        self.assertTrue(progress["running"])
        self.assertEqual(progress["stage"], "lighting")
        self.assertIn("compile_light", progress["engine_log"][0])
        cancelled = fake.compile_cancel()
        self.assertTrue(cancelled["cancelled"])
        self.assertTrue(fake.compile_progress()["cancel_requested"])
        release.set()
        thread.join(5)
        self.assertEqual(outcome["error"].code, "compile_cancelled")
        self.assertEqual(len(calls), 1, "po anulowaniu nie ma ponowienia")
        self.assertEqual(fake.compile_progress(), {"running": False})

    def test_lighting_is_retried_once_after_an_engine_failure_but_geometry_is_not(self):
        fake = self.make()
        attempts = []

        def flaky():
            attempts.append(1)
            if len(attempts) == 1:
                raise EngineLost("c0000005")
            return "ok"
        self.assertEqual(fake._compile_stage("lighting", flaky), "ok")
        self.assertEqual(len(attempts), 2)

        def broken():
            raise EngineLost("c0000005")
        with self.assertRaises(ZbError) as raised:
            fake._compile_stage("geometry", broken)
        self.assertEqual(raised.exception.code, "compile_failed")

        tries = []

        def too_long():
            tries.append(1)
            raise EngineLost("brak odpowiedzi", timed_out=True)
        with self.assertRaises(ZbError) as raised:
            fake._compile_stage("lighting", too_long)
        self.assertEqual((raised.exception.code, len(tries)), ("compile_timeout", 1))  # ponowienie trwałoby tyle samo

    def test_stage_timeout_follows_the_size_of_the_world(self):
        from zenbridge.geometry_ops import GeometryCommands
        limit = GeometryCommands._stage_timeout
        self.assertEqual(limit(None, 12), 900)
        self.assertGreaterEqual(limit(None, 461283), 86 * 60 * 2)  # NEWWORLD: najdłuższy zmierzony etap 86 minut
        self.assertEqual(limit(60, 461283), 60)
        for bad in (0, -5):
            with self.assertRaises(ZbError):
                limit(bad, 10)


class SingleLeafWorld(CoreTestCase):
    """Świat z jednym liściem BSP wywraca silnik przy wczytaniu (0x0052DFF0): kompilacja odmawia, zanim ruszy oświetlenie."""

    def compile(self, nodes, textures=None):
        lit = []

        def compile_mesh(host, mesh, mode, output, timeout, properties):
            self.passed_properties = properties
            Path(output).write_text("{}", encoding="utf-8")
            return {"bsp_nodes": nodes, "polygons": 12}

        self.engine.compile_mesh = compile_mesh
        self.engine.compile_lighting = lambda *a: lit.append(a) or (_ for _ in ()).throw(ZbError("reached_lighting", "test"))
        self.engine.log_tail = lambda: []
        self.core._combine = lambda source, target, changeset=None: Path(target).write_text("{}", encoding="utf-8")
        self.core._geometry_id = lambda: 1
        ws = geometry.SourceMesh()
        ws.add_face("MAT", [[0, 0, 0], [0, 0, 100], [100, 0, 100]])
        ws.textures.update(textures or {})
        self.core._workspace, self.core._workspace_base = ws, 1
        with self.assertRaises(ZbError) as caught:
            self.core.compile_geometry(lighting="vertex")
        return caught.exception.code, lit

    def test_single_leaf_is_refused_before_lighting(self):
        code, lit = self.compile(1)
        self.assertEqual((code, lit), ("geometry_too_simple", []))
        self.assertEqual(self.core.revision, 1)

    def test_missing_texture_is_told_to_the_engine(self):
        """Materiał świata o tej samej nazwie zachowałby teksturę usuniętą w warsztacie: 3DS bez tekstury nic silnikowi nie mówi."""
        self.compile(1, {"MAT": ""})
        self.assertEqual(self.passed_properties, {"MAT": {"remove_texture": True}})
        self.compile(1, {"MAT": "X.TGA"})
        self.assertEqual(self.passed_properties, {})

    def test_tree_with_nodes_reaches_lighting(self):
        code, lit = self.compile(3)
        self.assertEqual(code, "compile_failed")  # atrapa zawodzi w oświetleniu, czyli odmowa nie zadziałała za wcześnie
        self.assertGreaterEqual(len(lit), 1)


class LightRegion(unittest.TestCase):
    """Pudło przeliczenia światła: walidacja argumentu region (bez gry)."""

    def test_region_box_from_center_radius_or_min_max_and_refusals(self):
        from zenbridge.geometry_ops import _light_box
        self.assertIsNone(_light_box(None))
        self.assertEqual(_light_box({"center": [0, 10, 0], "radius": 5}), ((-5.0, 5.0, -5.0), (5.0, 15.0, 5.0)))
        self.assertEqual(_light_box({"min": [1, 2, 3], "max": [4, 5, 6]}), ((1.0, 2.0, 3.0), (4.0, 5.0, 6.0)))
        for bad in ("x", {"center": [0, 0], "radius": 1}, {"center": [0, 0, 0], "radius": 0},
                    {"center": [0, 0, 0], "radius": True}, {"min": [5, 0, 0], "max": [1, 0, 0]}, {"foo": 1}):
            with self.assertRaises(ZbError):
                _light_box(bad)


class SourceGeometry(unittest.TestCase):
    """Geometria źródłowa poziomu: orientacja, portale, T-złącza, OBJ i 3DS. Bez gry i bez backendów."""

    def setUp(self):
        self.mesh = geometry.SourceMesh()

    def test_material_group_takes_a_name_or_a_number_0_to_6(self):
        self.mesh.set_properties("STONE", {"group": "stone"})
        self.assertEqual(self.mesh.properties["STONE"]["group"], 2)
        self.mesh.set_properties("STONE", {"group": 6})
        self.assertEqual(self.mesh.properties["STONE"]["group"], 6)
        for bad in ("GLASS", 7, -1, True, 1.5):
            with self.assertRaises(ZbError):
                self.mesh.set_properties("STONE", {"group": bad})
        self.assertEqual(self.mesh.properties["STONE"]["group"], 6)

    @staticmethod
    def _polygon_area(points):
        total = 0.0
        for i in range(1, len(points) - 1):
            a, b, c = points[0], points[i], points[i + 1]
            e1 = [b[k] - a[k] for k in range(3)]
            e2 = [c[k] - a[k] for k in range(3)]
            cross = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
            total += 0.5 * math.sqrt(sum(x * x for x in cross))
        return total

    def test_3ds_roundtrip_keeps_positions_materials_and_area(self):
        self.mesh.add_box((0, 0, 0), (100, 200, 300), "STONE")
        original = list(self.mesh.faces.values())
        prepared = [(f.material, f.points, f.uv) for f in original]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "box.3ds"
            written = geometry.write_3ds(path, prepared, {})
            back = geometry.SourceMesh()
            added, skipped = geometry.read_3ds(path, back)
        self.assertEqual(added, written)
        self.assertEqual(skipped, 0)
        area_in = sum(self._polygon_area(f.points) for f in original)
        area_out = sum(self._polygon_area(f.points) for f in back.faces.values())
        self.assertAlmostEqual(area_in, area_out, delta=1e-3 * area_in)
        self.assertEqual({f.material for f in back.faces.values()}, {"STONE"})
        corners_in = {tuple(round(c, 3) for c in p) for f in original for p in f.points}
        corners_out = {tuple(round(c, 3) for c in p) for f in back.faces.values() for p in f.points}
        self.assertEqual(corners_in, corners_out)

    def test_3ds_reader_refuses_a_file_that_is_not_3ds(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.3ds"
            path.write_bytes(b"not a 3ds file at all")
            with self.assertRaises(ValueError):
                geometry.read_3ds(path, geometry.SourceMesh())

    def square(self, material="STONE", facing=(0, 1, 0)):
        return self.mesh.add_face(material, [[0, 0, 0], [100, 0, 0], [100, 0, 100], [0, 0, 100]], list(facing))

    def test_facing_decides_the_visible_side(self):
        up = self.mesh.faces[self.square(facing=(0, 1, 0))]
        down = self.mesh.faces[self.square(facing=(0, -1, 0))]
        self.assertEqual(geometry.facing_of(up.points), (0, 1, 0))
        self.assertEqual(geometry.facing_of(down.points), (0, -1, 0))

    def test_uv_follows_the_vertices_when_the_order_is_reversed(self):
        points = [[0, 0, 0], [100, 0, 0], [100, 0, 100], [0, 0, 100]]
        uv = [[0, 0], [1, 0], [1, 1], [0, 1]]
        for facing in ([0, 1, 0], [0, -1, 0]):
            face = self.mesh.faces[self.mesh.add_face("STONE", points, facing, uv)]
            pairs = {tuple(p): tuple(c) for p, c in zip(face.points, face.uv)}
            self.assertEqual(pairs[(100, 0, 100)], (1, 1))
            self.assertEqual(pairs[(0, 0, 100)], (0, 1))

    def test_faces_that_cannot_be_compiled_are_refused(self):
        cases = {"two vertices": [[0, 0, 0], [1, 0, 0]],
                 "no area": [[0, 0, 0], [1, 0, 0], [2, 0, 0]],
                 "not planar": [[0, 0, 0], [100, 0, 0], [100, 50, 100], [0, 0, 100]],
                 "not convex": [[0, 0, 0], [100, 0, 0], [20, 0, 20], [0, 0, 100]]}
        for label, vertices in cases.items():
            with self.subTest(label), self.assertRaises(ZbError) as caught:
                self.mesh.add_face("STONE", vertices)
            self.assertEqual(caught.exception.code, "invalid_geometry")
        self.assertFalse(self.mesh.faces)

    def test_box_faces_point_outward_or_inward(self):
        for inward, sign in ((False, 1), (True, -1)):
            ids = self.mesh.add_box([0, 0, 0], [10, 20, 30], "STONE", inward=inward)
            self.assertEqual(geometry.facing_of(self.mesh.faces[ids["+x"]].points), (sign, 0, 0))
            self.assertEqual(geometry.facing_of(self.mesh.faces[ids["-y"]].points), (0, -sign, 0))

    def test_a_small_box_inside_a_big_face_selects_it_only_with_touching(self):
        self.mesh.add_box([0, 0, 0], [1000, 10, 1000], "GROUND")  # duże ściany, jak trójkąty terenu
        small = ([100, -5, 100], [200, 20, 200])
        self.assertEqual(self.mesh.select(box_min=small[0], box_max=small[1]), [])
        touched = self.mesh.select(box_min=small[0], box_max=small[1], touching=True)
        self.assertTrue(touched)
        self.assertTrue(all(f.material == "GROUND" for f in touched))
        far = self.mesh.select(box_min=[5000, 0, 5000], box_max=[5100, 10, 5100], touching=True)
        self.assertEqual(far, [])

    def test_portal_is_a_pair_of_opposite_faces(self):
        a, b = self.mesh.add_portal([[0, 0, 0], [0, 0, 100], [0, 100, 100], [0, 100, 0]], [1, 0, 0], "room1", "")
        self.assertEqual(self.mesh.faces[a].material, "P:ROOM1_")
        self.assertEqual(self.mesh.faces[b].material, "P:_ROOM1")
        self.assertEqual(geometry.facing_of(self.mesh.faces[a].points), (1, 0, 0))
        self.assertEqual(geometry.facing_of(self.mesh.faces[b].points), (-1, 0, 0))
        self.assertEqual(self.mesh.summary()["portal_sectors"], ["ROOM1"])
        self.assertEqual(self.mesh.validate(), [])

    def test_validation_names_what_would_break_the_compile(self):
        self.square("P:ROOM1_")
        self.square("S:ROOM1_WOOD")
        self.square("P:BROKEN")
        found = {p["problem"] for p in self.mesh.validate() if p["severity"] == "error"}
        self.assertEqual(found, {"portal_without_pair", "sector_prefix", "portal_name"})

    def test_empty_geometry_is_an_error(self):
        self.assertEqual([p["problem"] for p in self.mesh.validate()], ["empty_geometry"])

    def test_special_materials_have_no_texture(self):
        for name in ("P:A_B", "PN:A_B", "PI:A_B", "GHOSTOCCLUDER", "ghostoccluder"):
            self.assertEqual(geometry.texture_for(name), "", name)
        self.assertEqual(geometry.texture_for("OW_WALL"), "OW_WALL.TGA")

    def test_materials_that_never_have_a_texture_are_not_warned_about(self):
        for name in ("PN:ROOM3_", "PI:ROOM4_", "GHOSTOCCLUDER"):
            self.square(name)
        self.assertEqual(self.mesh.validate(), [])

    def test_material_named_after_a_path_from_the_original_newworld_is_accepted(self):
        name = "G:\\GOTHIC2_RELEASE_118_12-06-02\\_WORK\\DATA\\TEXTURES\\LEVEL\\NEWWORLD\\NW_CITY_BROKENSTONE_01"
        self.assertEqual(len(name), 89)
        self.square(name)
        self.assertEqual(self.mesh.summary()["faces"], 1)
        with self.assertRaises(geometry.ZbError):
            self.square("X" * 256)

    def test_material_properties_are_validated_and_undone_with_the_workspace(self):
        self.square(MATERIAL_FOR_PROPERTIES)
        self.mesh.checkpoint()
        self.mesh.set_properties(MATERIAL_FOR_PROPERTIES, {"disable_collision": True, "texture_anim_fps": 7})
        self.mesh.set_properties(MATERIAL_FOR_PROPERTIES, {"smooth_angle": 30})
        self.assertEqual(self.mesh.properties[MATERIAL_FOR_PROPERTIES], {"disable_collision": True, "texture_anim_fps": 7, "smooth_angle": 30})
        for bad in ({}, {"unknown": 1}, {"disable_collision": 1}, {"smooth_angle": 999}, {"smooth_angle": True}, {"color": [1, 2, 3, 255]}):
            with self.assertRaises(geometry.ZbError):
                self.mesh.set_properties(MATERIAL_FOR_PROPERTIES, bad)
        self.mesh.undo()
        self.assertEqual(self.mesh.properties, {})

    def test_undo_restores_faces_and_textures(self):
        self.square()
        self.mesh.checkpoint()
        self.mesh.set_material(self.mesh.select(material="STONE"), "WOOD")
        self.mesh.undo()
        self.assertEqual([f.material for f in self.mesh.faces.values()], ["STONE"])
        self.assertNotIn("WOOD", self.mesh.textures)

    def test_select_by_box_takes_only_faces_fully_inside(self):
        inside = self.square()
        self.mesh.add_face("STONE", [[90, 0, 0], [400, 0, 0], [400, 0, 100]])
        self.assertEqual([f.id for f in self.mesh.select(box_min=[-1, -1, -1], box_max=[101, 1, 101])], [inside])
        with self.assertRaises(ZbError):
            self.mesh.select()

    def test_transform_translates_and_turns(self):
        face = self.square()
        self.mesh.transform(self.mesh.select(ids=[face]), translate=[5, 10, 0], yaw=90, pivot=[0, 0, 0])
        points = {tuple(round(c, 3) for c in p) for p in self.mesh.faces[face].points}
        self.assertEqual(points, {(5, 10, 0), (5, 10, -100), (105, 10, -100), (105, 10, 0)})

    def test_moving_a_shared_vertex_keeps_neighbours_joined(self):
        self.mesh.add_face("STONE", [[0, 0, 0], [100, 0, 0], [0, 0, 100]], [0, 1, 0])
        self.mesh.add_face("STONE", [[100, 0, 0], [100, 0, 100], [0, 0, 100]], [0, 1, 0])
        self.assertEqual(self.mesh.move_vertices([{"from": [100, 0, 0], "to": [120, 0, 0]}]), 2)
        for face in self.mesh.faces.values():
            self.assertIn((120, 0, 0), face.points)

    def test_move_that_would_bend_a_quad_changes_nothing(self):
        face = self.square()
        before = self.mesh.faces[face].points
        with self.assertRaises(ZbError):
            self.mesh.move_vertices([{"from": [100, 0, 100], "to": [100, 80, 100]}])
        self.assertEqual(self.mesh.faces[face].points, before)

    def test_t_junction_gets_a_vertex_on_the_long_edge(self):
        self.mesh.add_face("A", [[0, 0, 0], [200, 0, 0], [200, 0, 100], [0, 0, 100]], [0, 1, 0], [[0, 0], [2, 0], [2, 1], [0, 1]])
        self.mesh.add_face("B", [[0, 0, 100], [100, 0, 100], [100, 0, 200], [0, 0, 200]], [0, 1, 0])
        prepared, inserted = geometry.close_t_junctions(list(self.mesh.faces.values()))
        self.assertEqual(inserted, 1)
        points, uv = prepared[0][1], prepared[0][2]
        where = points.index((100, 0, 100))
        self.assertAlmostEqual(uv[where][0], 1.0)
        self.assertAlmostEqual(uv[where][1], 1.0)
        self.assertEqual(len(prepared[1][1]), 4)

    def test_triangulation_keeps_collinear_vertices(self):
        points = [(0, 0, 0), (100, 0, 0), (200, 0, 0), (200, 0, 100), (0, 0, 100)]
        triangles, centre = geometry._triangles(points)
        self.assertTrue(centre)
        self.assertEqual({i for t in triangles for i in t}, set(range(6)))

    def test_triangulation_avoids_needles_and_keeps_the_area(self):
        """Długa ściana z gęstymi punktami przy narożniku: wachlarz dawał kąty 0,2 stopnia, a silnik liczył na nich czarne mapy światła (E32)."""
        wall = [(0, 0, 0), (1000, 0, 0), (1000, 240, 0), (980, 240, 0), (550, 240, 0), (530, 240, 0), (20, 240, 0), (0, 240, 0), (0, 220, 0)]
        for tilt in (0.0, 0.7):  # także ściana obrócona względem osi
            points = [(x * math.cos(tilt), y, x * math.sin(tilt)) for x, y, _ in wall]
            triangles, centre = geometry._triangles(points)
            everything = [*points, tuple(sum(p[i] for p in points) / len(points) for i in range(3))] if centre else points
            total, least = 0.0, 180.0
            facing = None
            for t in triangles:
                a, b, c = (everything[i] for i in t)
                n = geometry._cross(geometry._sub(b, a), geometry._sub(c, a))
                facing = facing or n
                self.assertGreater(geometry._dot(n, facing), 0)  # żaden trójkąt nie odwrócił się tyłem
                total += math.sqrt(geometry._dot(n, n)) / 2
                for p, q, r in ((a, b, c), (b, c, a), (c, a, b)):
                    u, v = geometry._sub(q, p), geometry._sub(r, p)
                    least = min(least, math.degrees(math.acos(geometry._dot(u, v) / math.sqrt(geometry._dot(u, u) * geometry._dot(v, v)))))
            self.assertAlmostEqual(total, 240000, delta=1)
            self.assertGreater(least, 3.0)
            edges = {frozenset((t[k], t[(k + 1) % 3])) for t in triangles for k in range(3)}
            self.assertTrue(all(frozenset((k, (k + 1) % len(wall))) in edges for k in range(len(wall))))  # brzeg bez T-złączy

    def test_obj_round_trip(self):
        self.square("OW WITH SPACE")
        self.mesh.add_box([0, 0, 0], [50, 50, 50], "WOOD")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "level.obj"
            geometry.write_obj(path, self.mesh)
            back = geometry.SourceMesh()
            self.assertEqual(geometry.read_obj(path, back), (7, 0))
        for old, new in zip(self.mesh.faces.values(), back.faces.values()):
            self.assertEqual(old.material, new.material)
            self.assertEqual(geometry.facing_of(old.points), geometry.facing_of(new.points))
            for a, b in zip(old.uv, new.uv):
                self.assertAlmostEqual(a[0], b[0], places=4)
                self.assertAlmostEqual(a[1], b[1], places=4)
        self.assertEqual(back.textures["WOOD"], "WOOD.TGA")

    def test_obj_without_material_needs_a_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bare.obj"
            path.write_text("v 0 0 0\nv 1 0 0\nv 0 0 1\nf 1 2 3\n", encoding="ascii")
            with self.assertRaises(ZbError):
                geometry.read_obj(path, self.mesh)
            self.assertEqual(geometry.read_obj(path, self.mesh, default_material="STONE"), (1, 0))

    def test_3ds_chunk_lengths_and_axes(self):
        self.mesh.add_face("STONE", [[1, 2, 3], [101, 2, 3], [1, 2, 103]])
        prepared, _ = geometry.close_t_junctions(list(self.mesh.faces.values()))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "level.3DS"
            self.assertEqual(geometry.write_3ds(path, prepared, self.mesh.textures), 1)
            data = path.read_bytes()
        self.assertEqual(struct.unpack_from("<HI", data), (0x4D4D, len(data)))
        self.assertIn(b"STONE.TGA\0", data)
        at = data.index(struct.pack("<HI", 0x4110, 6 + 2 + 36)) + 8
        self.assertEqual(struct.unpack_from("<3f", data, at), (1.0, 3.0, 2.0))


class ScreenshotConversion(unittest.TestCase):
    """scripts/tools/shots_to_png.py: TGA wolno usunąć tylko wtedy, gdy PNG zawiera dokładnie te same piksele."""

    def setUp(self):
        import importlib.util
        path = Path(__file__).resolve().parents[2] / "scripts" / "tools" / "shots_to_png.py"
        spec = importlib.util.spec_from_file_location("shots_to_png", path)
        self.tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.tool)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def tga(self, name, pixels, top_left=True):
        header = bytearray(18)
        header[2], header[12], header[14], header[16], header[17] = 2, 3, 2, 32, 0x28 if top_left else 0x08
        path = self.dir / name
        path.write_bytes(bytes(header) + pixels)
        return path

    def run_tool(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return self.tool.main([str(a) for a in args])

    def test_round_trip_keeps_every_channel(self):
        for name, pixels in (("varied.tga", bytes(range(24))), ("opaque.tga", bytes([10, 20, 30, 255] * 6))):
            source = self.tga(name, pixels)
            expected = self.tool.read_tga(source)
            self.assertEqual(self.run_tool(source), 0)
            self.assertTrue(self.tool.matches(source.with_suffix(".png"), *expected))
            self.assertTrue(source.exists())

    def test_bottom_up_rows_are_flipped(self):
        source = self.tga("flip.tga", bytes(range(24)), top_left=False)
        self.assertEqual(self.tool.read_tga(source)[2], bytes(range(12, 24)) + bytes(range(12)))

    def test_delete_removes_tga_and_rewrites_result_json(self):
        source = self.tga("frame.tga", bytes(range(24)))
        (self.dir / "result.json").write_text('{"shot": "frame.tga"}', encoding="utf-8")
        self.assertEqual(self.run_tool("--delete", "--rewrite-json", self.dir), 0)
        self.assertFalse(source.exists())
        self.assertEqual(json.loads((self.dir / "result.json").read_text(encoding="utf-8")), {"shot": "frame.png"})

    def test_an_existing_different_png_is_not_overwritten(self):
        source = self.tga("frame.tga", bytes(range(24)))
        preview = source.with_suffix(".png")
        preview.write_bytes(b"inny plik")
        self.assertEqual(self.run_tool("--delete", source), 0)
        self.assertEqual(preview.read_bytes(), b"inny plik")
        self.assertTrue((self.dir / "frame.full.png").exists())

    def test_unreadable_tga_is_kept(self):
        source = self.dir / "broken.tga"
        source.write_bytes(b"nie tga")
        self.assertEqual(self.run_tool("--delete", source), 1)
        self.assertTrue(source.exists())


class Stdio(CoreTestCase):
    def test_json_lines_until_shutdown(self):
        requests = "\n".join(json.dumps(r) for r in ({"command": "status"}, {"command": "shutdown"}, {"command": "status"}))
        out = io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO(requests)), mock.patch.object(sys, "stdout", out):
            self.assertEqual(entry.run_stdio(self.core), 0)
        replies = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual(len(replies), 2)
        self.assertTrue(all(r["ok"] for r in replies))
        self.assertFalse(self.offline.running)


class PfxPreview(CoreTestCase):
    """G-18: podgląd efektów PFX. Lista pól i polecenia wtyczki muszą zgadzać się z katalogiem; złe nadpisania
    są odrzucane przed wywołaniem silnika."""

    def plugin_source(self):
        return (Path(__file__).resolve().parents[2] / "src" / "native" / "plugin" / "zenbridge_plugin.cc").read_text(encoding="utf-8")

    def test_plugin_field_table_matches_the_catalog(self):
        kinds = {"kFloat": "float", "kInt": "int", "kVec2": "vec2", "kVec3": "vec3"}
        found = {}
        for name, kind, lo, hi in re.findall(r'ZB_PFX_FIELD\("(\w+)", (k\w+), ([-\d.]+)f, ([-\d.]+)f, \w+\)', self.plugin_source()):
            found[name] = (kinds[kind], float(lo), float(hi))
        self.assertEqual(len(found), 23)
        self.assertEqual(found, catalog.PFX_FIELDS)

    def test_plugin_answers_the_pfx_commands(self):
        source = self.plugin_source()
        for needle in ('cmd.rfind("pfx_preview ", 0)', 'cmd == "pfx_preview_stop"', 'cmd == "pfx_preview_state"', 'cmd.rfind("pfx_emitter ", 0)'):
            self.assertIn(needle, source)

    def test_preview_sends_name_position_and_override_text(self):
        self.core.refresh_preview()
        self.engine.synced.clear()
        self.core.engine_command("engine_pfx_preview", {"name": "SNOW", "position": [1.234, 2.0, 3.0], "overrides": {"ppsValue": 40, "visSizeStart": [2, 2]}})
        self.assertEqual(self.engine.synced, [("pfx_preview", ["SNOW", 1.23, 2.0, 3.0, "ppsValue=40.0,visSizeStart=2.0:2.0"])])

    def test_preview_without_overrides_sends_a_dash(self):
        self.core.refresh_preview()
        self.engine.synced.clear()
        self.core.engine_command("engine_pfx_preview", {"name": "SNOW", "position": [0, 0, 0]})
        self.assertEqual(self.engine.synced, [("pfx_preview", ["SNOW", 0.0, 0.0, 0.0, "-"])])

    def test_bad_overrides_are_refused_before_the_engine_is_called(self):
        self.core.refresh_preview()
        self.engine.synced.clear()
        cases = [{"fooBar": 1}, {"ppsValue": 900}, {"visSizeStart": 3}, {"ppsIsLooping": 0.5}, {"ppsValue": True},
                 {"ppsValue": float("nan")}, "ppsValue=40"]
        for bad in cases:
            with self.subTest(bad=bad):
                with self.assertRaises(ZbError) as caught:
                    self.core.engine_command("engine_pfx_preview", {"name": "SNOW", "position": [0, 0, 0], "overrides": bad})
                self.assertEqual(caught.exception.code, "invalid_params")
        with self.assertRaises(ZbError) as caught:
            self.core.engine_command("engine_pfx_preview", {"name": "SN OW", "position": [0, 0, 0], "overrides": {}})
        self.assertEqual(caught.exception.code, "invalid_params")
        self.assertEqual(self.engine.synced, [])

    def test_override_text_formats_scalars_and_vectors(self):
        self.assertEqual(catalog.pfx_override_text({"ppsValue": 40, "visSizeStart": [2, 2], "ppsIsLooping": 1}),
                         "ppsValue=40.0,visSizeStart=2.0:2.0,ppsIsLooping=1")
        self.assertEqual(catalog.pfx_override_text(None), "-")


class RenderView(CoreTestCase):
    """G-14: tryb rysowania i widoczność klas w podglądzie. Argumenty idą do wtyczki bez zmian świata."""

    def test_render_mode_is_passed_to_the_plugin(self):
        self.core.refresh_preview()
        self.engine.synced.clear()
        self.core.engine_command("engine_render_mode", {"mode": "wire"})
        self.assertEqual(self.engine.synced, [("render_mode", ["wire"])])

    def test_class_visibility_sends_names_and_a_flag(self):
        self.core.refresh_preview()
        self.engine.synced.clear()
        self.core.engine_command("engine_class_visibility", {"classes": "zCVob,zCVobLight", "visible": False})
        self.core.engine_command("engine_class_visibility", {"classes": "zCVob", "visible": True})
        self.assertEqual(self.engine.synced, [("class_visibility", ["zCVob,zCVobLight", 0]), ("class_visibility", ["zCVob", 1])])

    def test_bad_class_lists_are_refused_before_the_engine(self):
        self.core.refresh_preview()
        self.engine.synced.clear()
        for bad in ["zCVob;DROP", "zCVob,,zCVobLight", "", "zCVob zCVobLight", "x" * 500]:
            with self.subTest(classes=bad[:20]):
                with self.assertRaises(ZbError) as caught:
                    self.core.engine_command("engine_class_visibility", {"classes": bad, "visible": False})
                self.assertEqual(caught.exception.code, "invalid_params")
        self.assertEqual(self.engine.synced, [])


class ReconcileCounts(unittest.TestCase):
    """Rozliczenie liczby obiektów offline kontra silnik (scripts/app/reconcile_counts.py, G-07)."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("reconcile_counts", ROOT / "scripts" / "app" / "reconcile_counts.py")
        cls.rc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.rc)

    def test_known_differences_pass(self):
        offline = [{"type": "zCPFXController"}, {"type": "zCVob"}]
        engine = [{"cls": "zCPFXControler"}, {"cls": "zCVob"}, {"cls": "oCVisualFX"}]
        result = self.rc.reconcile(offline, engine)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["total_diff"], 1)
        self.assertIn("oCVisualFX", result["explained"])

    def test_unknown_difference_fails(self):
        offline = [{"type": "zCVob"}]
        engine = [{"cls": "zCVob"}, {"cls": "zCMover"}]
        result = self.rc.reconcile(offline, engine)
        self.assertFalse(result["ok"])
        self.assertIn("zCMover", result["unexplained"])


class PanelTools(unittest.TestCase):
    """A-05: formularze zakładki Narzędzia nie mogą rozjechać się z API (pełny przebieg w przeglądarce opisuje docs/GUI_AUDIT.md)."""

    def test_every_form_uses_an_existing_command_and_its_parameters(self):
        import re
        from zenbridge import api, catalog
        text = (ROOT / "src/app/zenbridge/web/tools.js").read_text(encoding="utf-8")
        own = {name: params for group in api.ZENBRIDGE.values() for name, (_, params) in group.items()}
        engine = {name: spec[2] for name, spec in catalog.ENGINE.items()}
        entries = re.findall(r'^    "([^"]+)": \{ command: "([a-z_0-9]+)"(.*?)(?=^    "|^  \})', text, re.M | re.S)
        self.assertGreater(len(entries), 55)
        for label, command, body in entries:
            self.assertTrue(command in own or command in engine or command in catalog.offline_exposed(), f"{label}: {command}")
            params = own.get(command, engine.get(command))
            if params is None or "build:" in body:
                continue  # parametry poleceń offline zna backend; przekształcane wartości sprawdza test w przeglądarce
            keys = set(re.findall(r'F\.(?:vec|num|int|text|flag|pick|pair|points)\("(\w+)"', body)) | ({"id"} if "F.id" in body else set())
            self.assertLessEqual(keys, set(params), label)
            fixed = re.search(r"fixed: \{([^}]*)\}", body)
            given = keys | set(re.findall(r"(\w+):", fixed.group(1)) if fixed else ()) | ({"ids"} if "F.faces" in body else set())
            self.assertLessEqual({k for k, p in params.items() if p.get("required")}, given, label)


class PackageGameData(unittest.TestCase):
    """Publiczny pakiet nie zawiera zasobów Gothic II (scripts/package-portable-app.py, check_no_game_data)."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("package_portable_app", ROOT / "scripts" / "package-portable-app.py")
        cls.pk = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.pk)

    def refused(self, rel, content=b"x"):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            try:
                self.pk.check_no_game_data(Path(tmp))
            except SystemExit as e:
                self.assertIn(Path(rel).name, str(e))
                return True
            return False

    def test_refuses_vdf_and_game_folders(self):
        for rel in ("Data/Textures.vdf", "game-copy/System/Gothic2.exe", "bin/Gothic2.exe", "work/world/NEWWORLD.ZEN", "union/Union.patch",
                    "bin/shw32.dll", "docs/OUTDOOR.TEX", "examples/agent/world.zip", "src/app/GOTHIC.DAT"):
            self.assertTrue(self.refused(rel), rel)

    def test_examples_have_no_exception_for_worlds(self):
        # A-08: dawny wyjątek przepuszczał każdy .ZEN pod examples.
        for rel in ("examples/agent/NEWWORLD.ZEN", "examples/sample.zen", "examples/agent/deep/er/X.3DS"):
            self.assertTrue(self.refused(rel), rel)

    def test_game_content_is_recognised_under_any_name(self):
        world = b"ZenGin Archive\nver 1\nzCArchiverGeneric\nBIN_SAFE\n"
        volume = b" " * 256 + b"PSVDSC_V2.00\n\r\n\r"
        for rel, content in (("examples/agent/notes.txt", world), ("docs/readme.md", volume), ("examples/agent/skin", b"ZTEX\0\0\0\0")):
            self.assertTrue(self.refused(rel, content), rel)

    def test_patch_extension_is_judged_by_content(self):
        # Union i łatki kodu mają to samo rozszerzenie: przechodzi tylko tekstowy diff w źródłach.
        diff, plugin = b"diff -ruN a/x b/x\n--- a/x\n", b"MZ\x90\0\3\0\0\0"
        self.assertFalse(self.refused("source/research/probe/fix.patch", diff))
        self.assertFalse(self.refused("source/patches/zenkit/1.patch", b"From 04888e4 Mon Sep 17\nSubject: x\n"))
        for rel, content in (("source/patches/Union.patch", plugin), ("source/research/Union.patch", b"VDFS plugin"), ("bin/fix.patch", diff), ("source/tools/readme.txt", plugin)):
            self.assertTrue(self.refused(rel, content), rel)

    def test_every_tracked_file_can_be_packaged_as_source(self):
        # Pakiet offline zawiera całe repozytorium w source/: ta kontrola ma zawieść tutaj, a nie dopiero w kroku pakowania w CI.
        import hashlib
        import subprocess
        import package_guard
        listed = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True)
        if listed.returncode or not listed.stdout:
            self.skipTest("brak repozytorium git")
        bad = []
        for rel in listed.stdout.decode("utf-8").split("\0"):
            path = ROOT / rel
            if rel and path.is_file():
                data = path.read_bytes()
                why = package_guard.problem_with("source/" + rel, data[:512], lambda d=data: hashlib.sha256(d).hexdigest())
                if why:
                    bad.append(f"{rel}: {why}")
        self.assertEqual(bad, [])

    def test_listed_synthetic_world_needs_the_exact_checksum(self):
        import hashlib
        import package_guard
        content = b"ZenGin Archive synthetic"
        with mock.patch.dict(package_guard.SYNTHETIC, {"examples/agent/tiny.zen": (hashlib.sha256(content).hexdigest(), "test")}):
            self.assertFalse(self.refused("examples/agent/tiny.zen", content))
            self.assertTrue(self.refused("examples/agent/tiny.zen", content + b"!"))
            self.assertTrue(self.refused("examples/agent/other.zen", content))

    def test_finished_archive_is_checked_too(self):
        import zipfile
        import package_guard
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "p.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("pkg/README.md", "x")
                z.writestr("pkg/examples/agent/hidden.txt", b"ZenGin Archive\n")
            self.assertEqual([p.split(":")[0] for p in package_guard.scan_zip(archive, "pkg")], ["examples/agent/hidden.txt"])

    def test_accepts_program_files_and_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "bin").mkdir()
            (root / "bin" / "zenbridge-offline.exe").write_bytes(b"x")
            (root / "examples").mkdir()
            (root / "examples" / "sample.py").write_bytes(b"x")
            (root / "runtime" / "python").mkdir(parents=True)
            (root / "runtime" / "python" / "python312.zip").write_bytes(b"x")
            (root / "runtime" / "python" / "python312.dll").write_bytes(b"x")
            self.pk.check_no_game_data(root)


class SpacerAudit(unittest.TestCase):
    def test_every_row_has_a_known_status_evidence_and_matching_totals(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("check_spacer_audit", ROOT / "scripts" / "check_spacer_audit.py")
        audit = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(audit)
        text = (ROOT / "docs" / "SPACER_PARITY_AUDIT.md").read_text(encoding="utf-8")
        self.assertEqual(audit.problems_in(text), [])
        row = next(line for line in text.splitlines() if line.startswith("| A01 |"))
        self.assertTrue(audit.problems_in(text.replace(row, "")))  # kontrola: brakujący wiersz i zły dowód muszą być zauważone
        self.assertTrue(audit.problems_in(text.replace("`scenario_npc`", "`scenario_nie_ma`")))


class SpacerMatrixCheck(unittest.TestCase):
    """A-07: kontrola macierzy daje ten sam wynik w świeżym klonie i w katalogu z pozostawionymi wynikami."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("check_spacer_matrix", ROOT / "scripts" / "check_spacer_matrix.py")
        cls.check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.check)

    def test_the_repository_matrix_passes(self):
        self.assertEqual(self.check.main(), 0)

    def test_paths_are_resolved_and_real_gaps_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in ("scripts/app/one.py", "scripts/app/twice.py", "tests/app/twice.py", "docs/A.md"):
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text("x")
            problems, artefacts = self.check.classify(["one.py", "scripts/app/one.py", "docs/A.md", "spawnlist_spacernet.txt", "build/run/20261220",
                                                       "twice.py", "gone.py", "scripts/app/gone.py"], root)
            self.assertEqual([p.split(":")[0] for p in problems], ["twice.py", "gone.py", "scripts/app/gone.py"])
            self.assertEqual(artefacts, ["build/run/20261220"])


class EngineLeftoverIni(unittest.TestCase):
    """Gothic.ini kopii testowej zostawiony przez zabity serwer wraca już przy tworzeniu backendu (scenario_stability)."""

    @unittest.skipUnless(os.name == "nt", "silnik działa tylko w Windows")
    def test_game_copy_in_a_path_union_rejects_is_reported_before_start(self):
        from zenbridge.engine_backend import EngineBackend
        with tempfile.TemporaryDirectory() as tmp:
            for folder, refused in (("gra ąę", ["ą", "ę"]), ("kopia~gry", ["~"]), ("gra-kopia 1", None)):
                system = Path(tmp) / folder / "System"
                system.mkdir(parents=True)
                (system / "Gothic2.exe").write_bytes(b"x")
                backend = EngineBackend(Path(tmp) / folder, Path(tmp) / "plugin.dll", Path(tmp) / "orig")
                if refused is None:
                    backend._check_installation()
                    continue
                with self.assertRaises(ZbError) as caught:
                    backend._check_installation()
                self.assertEqual(caught.exception.code, "game_path_unsupported")
                self.assertEqual(caught.exception.details["characters"], refused)

    def test_leftover_gothic_ini_restored_on_backend_creation(self):
        from zenbridge.engine_backend import EngineBackend
        with tempfile.TemporaryDirectory() as tmp:
            game = Path(tmp) / "game"
            system = game / "System"
            system.mkdir(parents=True)
            original = b"zVidResFullscreenX=1024\r\nzVidResFullscreenY=768\r\n"
            (system / "Gothic.ini.zenbridge-backup").write_bytes(original)
            (system / "Gothic.ini").write_bytes(b"zVidResFullscreenX=640\r\nzVidResFullscreenY=480\r\n")
            backend = EngineBackend(game, Path(tmp) / "plugin.dll", Path(tmp) / "orig")
            self.assertIsNone(backend.leftover_ini_error)
            self.assertEqual((system / "Gothic.ini").read_bytes(), original)
            self.assertFalse((system / "Gothic.ini.zenbridge-backup").exists())

    def test_backend_creation_survives_unrestorable_ini(self):
        from zenbridge.engine_backend import EngineBackend
        with tempfile.TemporaryDirectory() as tmp:
            game = Path(tmp) / "game"
            system = game / "System"
            system.mkdir(parents=True)
            (system / "Gothic.ini.zenbridge-backup").write_bytes(b"x=1\r\n")
            (system / "Gothic.ini").mkdir()  # nie da się zamienić katalogu plikiem: błąd przywracania
            with mock.patch("zenbridge.engine_backend.os.replace", side_effect=PermissionError), \
                    mock.patch("zenbridge.engine_backend.time.sleep"), \
                    mock.patch("zenbridge.engine_backend.time.time", side_effect=[0, 100]):
                backend = EngineBackend(game, Path(tmp) / "plugin.dll", Path(tmp) / "orig")
            self.assertIsNotNone(backend.leftover_ini_error)


if __name__ == "__main__":
    unittest.main(verbosity=2)
