"""engine_load_check: ok=true tylko z dowodami. Brak błędów w pustym dzienniku nie jest dowodem (audyt 2027-01-01, P2)."""
import builtins
import hashlib
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src/app"), str(Path(__file__).resolve().parent)]
from test_zenbridge_app import CoreTestCase  # noqa: E402
from zenbridge import loadcheck  # noqa: E402
from zenbridge.enginelog import PROBE, LogLines  # noqa: E402
from zenbridge.errors import EngineLost  # noqa: E402

FAULT = "Fault: 0 D:   zArchiver(::ReadChunkStart): class from file does not match class from 'objectUseThis' .... <zArchiver.cpp,#1>"


class Log(LogLines):
    def close(self):
        pass


class Engine:
    """Gra z dziennikiem: każda flaga psuje jeden element, od którego zależy wynik."""
    running = False

    def __init__(self, folder):
        self.slot, self.log, self.dialogs, self.dialogs_closed = folder / "ZB_LIVE.ZEN", None, {}, 0
        self.messages, self.windows, self.objects, self.delivered = [], {}, 3, [True, True]
        self.fail = self.replace = self.on_open = None
        self.sent = 0

    def start(self):
        self.running = True

    def stop(self):
        self.running = False

    def log_probe(self, mark):
        arrives, self.sent = self.delivered[self.sent], self.sent + 1
        if arrives == "warn":
            self.log.lines.append((0.0, f"Warn:  0 D:   {PROBE} {mark}"))
        elif arrives:
            self.log.lines.append((0.0, f"Fault: 0 U:   {PROBE} {mark} .... <zenbridge_plugin.cc,#1>"))

    def open_world(self, path, _retry=True):
        if self.fail:
            raise self.fail
        self.slot.write_bytes(self.replace or Path(path).read_bytes())
        self.log.lines += [(0.0, m) for m in self.messages]
        self.dialogs.update(self.windows)
        if self.on_open:
            self.on_open()

    def loaded_file(self):
        return self.slot

    def vob_dump(self):
        return [None] * self.objects


class LoadCheck(CoreTestCase):
    def setUp(self):
        super().setUp()
        self.engine = self.core.engine = Engine(self.tmp)
        patched = mock.patch.object(loadcheck.time, "sleep")
        patched.start()
        self.addCleanup(patched.stop)

    def run_check(self, path=None):
        probe = Log.probe
        with mock.patch.object(Log, "probe", lambda log, send: probe(log, send, wait=0.0)):
            return loadcheck.run(self.core, path, make_log=Log)

    def assertStatus(self, status, result):
        self.assertEqual((result["status"], result["ok"]), (status, status == "passed"), result)

    def test_working_log_without_errors_passes_and_names_the_exact_file(self):
        result = self.run_check()
        self.assertStatus("passed", result)
        self.assertEqual(result["log_channel"], {"verified": True, "before_load": True, "after_load": True})
        self.assertEqual(result["engine_errors"], [])  # własne sondy nie są błędami świata
        self.assertEqual(result["file"]["sha256"], hashlib.sha256(self.source.read_bytes()).hexdigest())
        self.assertEqual(result["file"]["loaded_sha256"], result["file"]["sha256"])

    def test_empty_log_is_unverified(self):
        """Odtworzenie zgłoszenia: log_lines=0 dawało ok=true."""
        self.engine.delivered = [False, False]
        result = self.run_check()
        self.assertEqual((result["log_lines"], result["loaded"]), (0, True))
        self.assertStatus("unverified", result)
        self.assertTrue(result["log_channel"]["reason"])

    def test_many_lines_do_not_replace_the_probe(self):
        self.engine.delivered = [False, False]
        self.engine.messages = ["Info:  5 wpis"] * 400
        self.assertStatus("unverified", self.run_check())

    def test_channel_lost_during_loading_or_passing_only_warnings_is_unverified(self):
        for delivered in ([True, False], [False, True], ["warn", "warn"]):
            with self.subTest(delivered=delivered):
                self.engine.sent, self.engine.delivered = 0, delivered
                self.assertStatus("unverified", self.run_check())

    def test_engine_errors_and_windows_fail_even_without_a_confirmed_channel(self):
        for delivered in ([True, True], [False, False]):
            with self.subTest(delivered=delivered):
                self.engine.sent, self.engine.delivered, self.engine.messages, self.engine.windows = 0, delivered, [FAULT, FAULT], {}
                result = self.run_check()
                self.assertStatus("failed", result)
                self.assertEqual([e["count"] for e in result["engine_errors"]], [2])
                self.engine.sent, self.engine.messages, self.engine.windows = 0, [], {"Access Violation": 1}
                self.assertStatus("failed", self.run_check())

    def test_foreign_probe_text_is_an_error_not_a_proof(self):
        self.engine.delivered, self.engine.messages = [False, False], [f"Fault: 0 U:   {PROBE} 0123456789abcdef"]
        result = self.run_check()
        self.assertStatus("failed", result)
        self.assertFalse(result["log_channel"]["verified"])

    def test_failed_loading_and_an_empty_world_fail(self):
        self.engine.fail = EngineLost("gra zakończyła działanie")
        result = self.run_check()
        self.assertStatus("failed", result)
        self.assertFalse(result["loaded"])
        self.engine.fail, self.engine.sent, self.engine.objects = None, 0, 0
        self.assertStatus("failed", self.run_check())

    def test_engine_with_fewer_objects_than_the_file_and_an_unreadable_file_are_unverified(self):
        """Pusty plik ZEN gra wczytuje bez błędu, jako świat z 3 własnymi obiektami (zmierzone 2027-01-01)."""
        with mock.patch.object(loadcheck, "_count", return_value=(4, None)):
            self.assertStatus("unverified", self.run_check())
        self.engine.sent = 0
        with mock.patch.object(loadcheck, "_count", return_value=(None, "ZenBridge nie odczytał pliku")):
            self.assertStatus("unverified", self.run_check())

    def test_unreadable_and_missing_files_are_refused_before_the_game_starts(self):
        real = builtins.open

        def denied(path, *args, **kwargs):
            if str(path) == str(self.source):
                raise PermissionError(13, "odmowa dostępu")
            return real(path, *args, **kwargs)
        with mock.patch("builtins.open", denied):
            self.assertCode("file_unreadable", self.run_check, str(self.source))
        self.assertCode("file_not_found", self.run_check, str(self.tmp / "nie_ma.ZEN"))
        self.assertEqual(self.engine.sent, 0)

    def test_checks_the_saved_file_and_not_the_session(self):
        self.core.add_object("zCVob", "NEW", [1, 2, 3])
        self.assertCode("unsaved_changes", self.run_check)
        saved = self.core.save_world("candidate")
        result = self.run_check()
        self.assertStatus("passed", result)
        self.assertEqual((result["file"]["path"], result["file"]["sha256"], self.engine.slot.read_bytes()),
                         (saved["path"], saved["sha256"], Path(saved["path"]).read_bytes()))
        self.assertNotIn("export_preview", self.offline.calls)
        Path(saved["path"]).write_bytes(b"podmieniony")
        self.assertCode("file_changed", self.run_check)

    def test_engine_with_another_file_or_a_file_changed_meanwhile_is_unverified(self):
        self.engine.replace = b"inny plik"
        self.assertStatus("unverified", self.run_check())
        self.engine.replace, self.engine.sent = None, 0
        self.engine.on_open = lambda: self.source.write_bytes(b"zmieniony w trakcie")
        result = self.run_check()
        self.assertStatus("unverified", result)
        self.assertFalse(result["file"]["unchanged"])

    def test_original_stays_untouched_and_the_copy_is_removed(self):
        before = (self.source.read_bytes(), self.source.stat().st_mtime_ns)
        for fail in (None, EngineLost("awaria")):
            self.engine.fail, self.engine.sent = fail, 0
            self.assertTrue(self.run_check()["file"]["unchanged"])
            self.assertEqual((self.source.read_bytes(), self.source.stat().st_mtime_ns), before)
            self.assertFalse((self.core._session_dir / "load-check.ZEN").exists())


if __name__ == "__main__":
    unittest.main()
