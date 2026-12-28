"""Test integracyjny programu ZenBridge z prawdziwym zenbridge-offline (bez silnika).

Uruchamiany z zestawu testów C++, który przekazuje ścieżkę programu i syntetyczny świat:
  python tests/app/test_real_offline.py <zenbridge-offline> <świat.ZEN>
"""
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "app"))

from zenbridge import catalog  # noqa: E402
from zenbridge.api import Dispatcher  # noqa: E402
from zenbridge.config import Config  # noqa: E402
from zenbridge.core import Core  # noqa: E402
from zenbridge.offline_backend import OfflineBackend  # noqa: E402


class NoEngine:
    running = False
    pid = None
    starts = 0

    def stop(self):
        pass


def main():
    exe, fixture = Path(sys.argv[1]), Path(sys.argv[2])
    work = Path(tempfile.mkdtemp(prefix="zb-app-real-"))
    offline = OfflineBackend(exe, timeout=180)
    config = Config(root=work, offline_exe=exe, game_dir=work / "none", plugin_dll=work / "none", work_dir=work / "work")
    core = Core(config, offline, NoEngine())
    api = Dispatcher(core)
    failures = []

    def call(command, /, **params):
        response = api.handle({"command": command, "params": params})
        if not response["ok"]:
            raise AssertionError(f"{command}: {response['error']}")
        return response["result"]

    def check(name, passed, detail=""):
        print(f"{'PASS' if passed else 'FAIL'}  {name}  {detail}")
        if not passed:
            failures.append(name)

    try:
        original = fixture.read_bytes()
        call("open_world", path=str(fixture))
        new_id = call("add_object", type="zCVob", name="ZB_APP_REAL", position=[1.0, 2.0, 3.0])["id"]
        call("move_object", id=new_id, position=[10.0, 0.0, 0.0], relative=True)
        check("move", call("get_object", id=new_id)["position"] == [11.0, 2.0, 3.0])
        call("rotate_object", id=new_id, axis=[0.0, 1.0, 0.0], degrees=90.0)
        call("undo")
        call("undo")
        check("undo", call("get_object", id=new_id)["position"] == [1.0, 2.0, 3.0])
        call("redo")
        check("redo", call("get_object", id=new_id)["position"] == [11.0, 2.0, 3.0])

        call("add_waypoint", name="ZB_APP_A", position=[0.0, 0.0, 0.0])
        call("add_waypoint", name="ZB_APP_B", position=[100.0, 0.0, 0.0])
        call("connect_waypoints", a="ZB_APP_A", b="ZB_APP_B")
        check("waynet", call("get_waypoint", name="ZB_APP_A")["neighbours"] == ["ZB_APP_B"])

        preview = work / "preview.ZEN"
        core._read("export_preview", output=str(preview))
        check("preview_export", preview.is_file() and preview.stat().st_size > 0)

        offline.kill()
        check("state_after_backend_crash", call("get_object", id=new_id)["position"] == [11.0, 2.0, 3.0])
        check("recovery_counted", call("status")["recoveries"] == 1)

        # Kompletność: każde polecenie katalogu backendu jest udostępnione albo wyłączone z powodem.
        names = {c["name"] for c in offline.catalog()}
        classified = catalog.offline_exposed() | set(catalog.OFFLINE_EXCLUDED)
        check("every_backend_command_is_classified", not names - classified, str(sorted(names - classified)))
        check("no_stale_backend_entries", not classified - names, str(sorted(classified - names)))
        described = call("describe")
        listed = {n for g in described["groups"] for n in g["commands"]}
        check("describe_lists_every_exposed_backend_command", catalog.offline_exposed() <= listed)

        def snapshot():
            return call("find_objects", limit=1000)["objects"], call("list_waypoints", limit=1000)["waypoints"]

        def one_undo_reverts(label, command, /, **params):
            before = snapshot()
            result = call(command, **params)
            check(f"{label}_changes_the_world", result.get("changed") is True and snapshot() != before)
            call("undo")
            check(f"{label}_is_one_undo_step", snapshot() == before)

        one_undo_reverts("bulk_move", "bulk_move", targets={"ids": [new_id]}, offset=[0.0, 500.0, 0.0])
        one_undo_reverts("array_objects", "array_objects", targets={"ids": [new_id]}, count=3, offset=[100.0, 0.0, 0.0])
        one_undo_reverts("duplicate_object", "duplicate_object", id=new_id, offset=[0.0, 0.0, 250.0])
        one_undo_reverts("group_objects", "group_objects", targets={"ids": [new_id]}, name="ZB_APP_GROUP")
        one_undo_reverts("rename_waypoints", "rename_waypoints_prefix", from_prefix="ZB_APP_", to_prefix="ZB_RENAMED_")

        revision = call("status")["world"]["revision"]
        dry = call("replace_in_property", targets={"ids": [new_id]}, field="name", find="REAL", replacement="DRY", dry_run=True)
        check("dry_run_creates_no_revision", call("status")["world"]["revision"] == revision and dry.get("changed") is False)

        call("select", name="zb_selection", targets={"ids": [new_id]})
        check("state_command_creates_no_revision", call("status")["world"]["revision"] == revision)
        check("command_without_session_parameter", isinstance(call("asset_stats"), dict) and isinstance(call("script_list"), dict))
        check("near_query", any(o["id"] == new_id for o in call("find_near", center=[11.0, 2.0, 3.0], radius=50.0)["objects"]))

        prefab = call("export_prefab", id=new_id, output="prefabs/app-real.ZEN", enabled=True, recenter=False)
        prefab_path = Path(prefab["output"])
        check("export_lands_in_exports_dir", prefab_path.is_file() and (work / "work" / "exports").resolve() in prefab_path.resolve().parents)
        imported = call("import_prefab", path=str(prefab_path), offset=[0.0, 0.0, 999.0], name_prefix="ZB_COPY_")
        check("import_prefab_is_a_revision", imported.get("changed") is True)
        call("undo")
        copied = call("copy_from_world", path=str(prefab_path), ids=["vob:1"], offset=[0.0, 0.0, 777.0])
        check("copy_from_world_is_a_revision", copied["revision"] != revision)
        call("undo")
        diff = call("compare_with", path=str(fixture))
        check("compare_with_sees_the_added_object", "ZB_APP_REAL" in str(diff.get("ops")))

        saved = call("save_world", name="app-real")
        check("save_verified", saved["verified"], str(saved["verification"]))
        call("open_world", path=saved["path"])
        found = call("find_objects", name_contains="ZB_APP_REAL")["objects"]
        check("reopen_object", len(found) == 1 and found[0]["position"] == [11.0, 2.0, 3.0])
        check("reopen_persistent_id", len(found) == 1 and found[0]["id"] == new_id)
        check("reopen_waynet", call("get_waypoint", name="ZB_APP_A")["neighbours"] == ["ZB_APP_B"])
        check("source_unchanged", fixture.read_bytes() == original)

        # Audyt 2026-12-28 (P2): odrzucony zestaw zmian nie zostawia śladu w świecie, historii ani dzienniku odzyskiwania.
        def refusal(changeset, **params):
            response = api.handle({"command": "changeset_apply", "params": {"changeset": changeset, **params}})
            return None if response["ok"] else response["error"]

        def history():
            world = call("status")["world"]
            return world["revision"], world["can_undo"], world["can_redo"], call("status")["recoveries"], snapshot()

        first = call("add_object", type="zCVob", name="ZB_P2_A", position=[1.0, 0.0, 0.0])["id"]
        call("add_object", type="zCVob", name="ZB_P2_B", position=[2.0, 0.0, 0.0])
        call("undo")
        before = history()
        good = {"op": "add", "key": "zCVob|ZB_P2_C", "type": "zCVob", "name": "ZB_P2_C", "position": [3, 0, 0]}
        broken = [{"op": "set", "key": "zCVob|ZB_P2_A", "old": [1, 0, 0], "new": [5, 0, 0]}, {"op": "reparent", "key": "zCVob|ZB_P2_A"}, {"op": "edge_add", "a": "ZB_APP_A"},
                  {**good, "position": [1, 2]}, {"op": "wp_add", "name": "ZB_P2_WP", "position": [0, 0, 0]}, "add", None]
        errors = [refusal({"format": "zenbridge-changeset-1", "ops": [good, op]}, dry_run=dry) for op in broken for dry in (False, True)]
        check("invalid_changeset_is_a_structured_error", all(e and e["code"] == "invalid_changeset" and e["details"]["errors"][0]["index"] == 1 for e in errors), str(errors)[:600])
        check("refusal_keeps_world_and_history", history() == before, str(history()[:4]) + str(before[:4]))
        call("redo")
        check("redo_after_refusal_restores_the_object", len(call("find_objects", name_contains="ZB_P2_B")["objects"]) == 1)
        applied = call("changeset_apply", changeset={"format": "zenbridge-changeset-1", "ops": [good]}, on_conflict="abort")
        check("valid_changeset_without_optional_fields", applied["changed"] and applied["applied_count"] == 1)
        refusal({"format": "zenbridge-changeset-1", "ops": broken})
        expected = history()[4]
        offline.kill()
        check("state_after_crash_following_a_refusal", snapshot() == expected and call("status")["recoveries"] == before[3] + 1)
        offline.kill()  # koniec programu bez zamknięcia: następny program odzyskuje sesję z dziennika
        other = OfflineBackend(exe, timeout=180)
        next_api = Dispatcher(Core(config, other, NoEngine()))
        try:
            recovered = next_api.handle({"command": "recover_session", "params": {}})
            objects = next_api.handle({"command": "find_objects", "params": {"limit": 1000}})["result"]["objects"] if recovered["ok"] else None
            check("session_recovery_after_refusals", recovered["ok"] and objects == expected[0], str(recovered)[:400])
            steps = 0
            while next_api.handle({"command": "undo", "params": {}})["ok"]:
                steps += 1
            check("recovered_history_can_be_undone", steps >= 3 and not next_api.handle({"command": "find_objects", "params": {"name_contains": "ZB_P2"}})["result"]["objects"], str(steps))
            next_api.handle({"command": "shutdown", "params": {}})
        finally:
            other.kill()
        _ = first

        call("shutdown")
        check("backend_stopped", not offline.running)
    finally:
        offline.kill()
        shutil.rmtree(work, ignore_errors=True)
    print(f"{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
