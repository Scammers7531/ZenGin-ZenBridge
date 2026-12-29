"""Zwykłe zamknięcie programu z niezapisaną, skompilowaną siatką: następny program musi ją odzyskać (prawdziwy backend, bez gry).

RC1 zostawiał dziennik sesji, ale kasował plik siatki, na który dziennik wskazywał: recover_session kończyło się błędem, a praca przepadała.

  python tests/app/test_shutdown_recovery.py <zenbridge-offline> <świat .ZEN z siatką>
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
    running, pid, starts = False, None, 0

    def stop(self):
        pass


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # w CI na Windows domyślna strona kodowa nie ma polskich liter
    exe, fixture = Path(sys.argv[1]), Path(sys.argv[2])
    work, failures, started = Path(tempfile.mkdtemp(prefix="zb-shutdown-")), [], []
    config = Config(root=work, offline_exe=exe, game_dir=work / "none", plugin_dll=work / "none", work_dir=work / "work")

    def check(name, passed, detail=""):
        print(f"{'PASS' if passed else 'FAIL'}  {name}  {'' if passed else detail}")
        if not passed:
            failures.append(name)

    def program():
        started.append(OfflineBackend(exe, timeout=180))
        core = Core(config, started[-1], NoEngine())
        api = Dispatcher(core)

        def call(command, /, **params):
            response = api.handle({"command": command, "params": params})
            if not response["ok"]:
                raise AssertionError(f"{command}: {response['error']}")
            return response["result"]
        return core, call

    def state(call):
        """Siatka, obiekty i WayNet: to, co ma wrócić."""
        objects = call("find_objects", limit=1000)["objects"]
        return call("geometry_summary"), sorted((o["type"], o["name"], tuple(o["position"])) for o in objects)
    try:
        core, call = program()
        call("open_world", path=str(fixture))
        check("fixture_has_a_mesh", call("geometry_summary")["polygons"] > 0)
        before = state(call)
        mesh = core._geometry_file("lit")  # tak samo odkłada wynik compile_geometry i compile_lighting
        shutil.copyfile(fixture, mesh)
        core._install_geometry(mesh, [])
        call("add_object", type="zCVob", name="ZB_AFTER_MESH", position=[4.0, 0.0, 0.0])
        expected = state(call)
        call("shutdown")
        core.shutdown()  # pętla programu woła je jeszcze raz przy wyjściu
        check("mesh_file_is_kept", mesh.is_file())

        core, call = program()
        check("session_is_offered", bool(call("status").get("recoverable")), call("status").get("recoverable"))
        try:
            recovered = call("recover_session")
        except AssertionError as e:
            recovered = {"restored_changes": str(e)}
        check("both_changes_are_restored", recovered["restored_changes"] == 2, recovered)
        if not failures:
            check("world_is_the_same", state(call) == expected)
            call("undo")
            call("undo")
            check("history_is_the_same", state(call) == before)
            call("redo")
            call("redo")
            saved = call("save_world", name="recovered")
            check("recovered_world_can_be_saved", saved["verified"], saved)
        call("shutdown")
        check("saved_work_leaves_no_files", not list((work / "work" / "session").glob("geometry-*.ZEN")))
        core, call = program()
        check("nothing_left_to_recover", not call("status").get("recoverable"), call("status").get("recoverable"))
        call("shutdown")
    finally:
        for backend in started:
            backend.kill()
        shutil.rmtree(work, ignore_errors=True)
    print(f"{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
