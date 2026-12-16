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

    def call(command, **params):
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

        saved = call("save_world", name="app-real")
        check("save_verified", saved["verified"], str(saved["verification"]))
        call("open_world", path=saved["path"])
        found = call("find_objects", name_contains="ZB_APP_REAL")["objects"]
        check("reopen_object", len(found) == 1 and found[0]["position"] == [11.0, 2.0, 3.0])
        check("reopen_persistent_id", len(found) == 1 and found[0]["id"] == new_id)
        check("reopen_waynet", call("get_waypoint", name="ZB_APP_A")["neighbours"] == ["ZB_APP_B"])
        check("source_unchanged", fixture.read_bytes() == original)

        call("shutdown")
        check("backend_stopped", not offline.running)
    finally:
        offline.kill()
        shutil.rmtree(work, ignore_errors=True)
    print(f"{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
