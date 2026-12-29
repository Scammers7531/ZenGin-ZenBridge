"""Blokada katalogu danych: drugi program nie może skasować pierwszemu niezapisanego świata."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "src" / "app"
sys.path.insert(0, str(APP))
from zenbridge import workdir  # noqa: E402
from zenbridge.errors import ZbError  # noqa: E402

HOLDER = "import sys; from zenbridge import workdir; h = workdir.acquire(sys.argv[1], 'serve'); print('ok', flush=True); sys.stdin.read()"


class WorkDirLock(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name) / "dane ze spacją"
        self.env = dict(os.environ, PYTHONPATH=str(APP), PYTHONIOENCODING="utf-8", ZENBRIDGE_WORK_DIR=str(self.work))

    def hold(self):
        process = subprocess.Popen([sys.executable, "-c", HOLDER, str(self.work)], env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.stdin.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.assertEqual(process.stdout.readline().strip(), "ok")
        return process

    def test_second_program_is_refused_and_told_who_holds_it(self):
        first = self.hold()
        with self.assertRaises(ZbError) as caught:
            workdir.acquire(self.work, "stdio")
        self.assertEqual(caught.exception.code, "work_dir_in_use")
        self.assertEqual(caught.exception.details["owner"], {"pid": first.pid, "mode": "serve"})

    def test_lock_disappears_with_a_killed_program(self):
        first = self.hold()
        first.kill()
        first.wait()
        workdir.acquire(self.work, "gui").close()

    def test_second_program_leaves_the_unsaved_session_alone(self):
        session = self.work / "session"
        session.mkdir(parents=True)
        (session / "base.ZEN").write_text("x", encoding="ascii")
        (session / "journal.jsonl").write_text(json.dumps({"zenbridge": 1}) + "\n" + json.dumps({"command": "add_object", "params": {}, "revision": True}) + "\n", encoding="utf-8")
        first = self.hold()
        run = lambda: subprocess.run([sys.executable, "-m", "zenbridge", "stdio"], env=self.env, input="", capture_output=True, text=True, encoding="utf-8", timeout=60)  # noqa: E731
        refused = run()
        self.assertEqual(refused.returncode, 2)
        self.assertIn(str(first.pid), refused.stderr)
        self.assertTrue((session / "base.ZEN").is_file())
        self.assertFalse((self.work / "session-previous").exists())
        first.kill()
        first.wait()
        self.assertEqual(run().returncode, 0)  # kontrola: bez blokady ta sama sesja zostaje odłożona
        self.assertTrue((self.work / "session-previous" / "base.ZEN").is_file())


if __name__ == "__main__":
    unittest.main()
