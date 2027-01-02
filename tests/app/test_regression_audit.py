"""Regresja nie może ukryć błędu silnika: wyjątek działa tylko w swojej pozycji, a zapis błędu pokazuje, co działo się przed nim."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts/app"), str(ROOT / "src/app")]
import regression  # noqa: E402

LEAF = "Fault: 0 M:   BSP leaf destroyed, but had still vob(s) in its lists."


class ExpectedMessages(unittest.TestCase):
    def problems(self, item, *errors, dialogs=()):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.engine.jsonl"
            path.write_text(json.dumps({"errors": [[e, 1] for e in errors], "dialogs": list(dialogs), "lines": 1, "probes": [[True, None]]}) + "\n", encoding="utf-8")
            return regression.engine_problems(path, item)

    def test_exception_works_only_in_its_own_item(self):
        for item, messages in regression.EXPECTED.items():
            self.assertIn(item, regression.ITEMS)
            for message in messages:
                self.assertEqual(self.problems(item, f"Fault: 0 D:   {message} for vobName 'X'"), {})
                self.assertEqual(len(self.problems("scenario_visual_class.py", f"Fault: 0 D:   {message} for vobName 'X'")), 1)

    def test_other_errors_and_windows_still_fail_an_item_with_exceptions(self):
        other = "Fault: 0 D:   (zCVob::SetVisual): could not load visual 'INNY.3DS' for vobName 'X'"
        for item in regression.EXPECTED:
            self.assertEqual(len(self.problems(item, LEAF, other, dialogs=["Access Violation"])), 3)


class UnconfirmedLog(unittest.TestCase):
    def problems(self, **row):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.engine.jsonl"
            path.write_text(json.dumps({"errors": [], "dialogs": [], "lines": 0, **row}) + "\n", encoding="utf-8")
            return regression.engine_problems(path, "scenario.py")

    def test_empty_log_without_a_confirmed_probe_fails(self):
        self.assertEqual(len(self.problems()), 1)
        self.assertEqual(len(self.problems(probes=[])), 1)
        self.assertEqual(len(self.problems(probes=[[True, None], [False, "nie wrócił"]])), 1)
        self.assertEqual(self.problems(probes=[[True, None], [True, None]]), {})

    def killed(self, numbers, *rows):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.engine.jsonl"
            path.write_text("".join(json.dumps({"errors": [], "dialogs": [], "lines": 1, **row}) + "\n" for row in rows), encoding="utf-8")
            path.with_suffix(".killed").write_text("".join(f"{n}\n" for n in numbers), encoding="utf-8")
            return regression.engine_problems(path, "scenario_concurrency.py")

    def test_game_killed_by_the_scenario_may_lack_its_last_probe_only(self):
        good, cut, silent = {"probes": [[True, None]]}, {"probes": [[True, None], [False, "sonda w toku"]]}, {"probes": []}
        self.assertEqual(self.killed([1, 2], good, cut, silent), {})
        self.assertEqual(len(self.killed([], good, cut)), 1)  # nikt jej nie zabił
        self.assertEqual(len(self.killed([0], good, cut)), 1)  # zabito inne uruchomienie
        self.assertEqual(len(self.killed([1], good, {"probes": [[False, "nie wrócił"], [True, None]]})), 1)  # dziennik zawiódł wcześniej
        self.assertEqual(len(self.killed([0, 1], cut, silent)), 1)  # żadne uruchomienie nie potwierdziło dziennika
        self.assertEqual(len(self.killed([1], good, {**silent, "errors": [[LEAF, 1]], "dialogs": ["Access Violation"]})), 2)  # błędy liczą się dalej


@unittest.skipUnless(sys.platform == "win32", "okno dziennika działa tylko w Windows")
class ErrorContext(unittest.TestCase):
    def test_context_has_lines_around_the_first_occurrence(self):
        from zenbridge.enginelog import EngineLog
        log = EngineLog()
        try:
            log.lines = [(float(i), f"Warn:  0 wpis {i}") for i in range(30)]
            log.lines[20] = log.lines[25] = (20.0, LEAF + " .... <zBsp.cpp,#2443>")
            context = log.context()
            self.assertEqual(len(context), 1)
            self.assertEqual([row[1] for row in context[0]][:1], ["Warn:  0 wpis 8"])
            self.assertEqual(len(context[0]), 17)
        finally:
            log.close()


if __name__ == "__main__":
    unittest.main()
