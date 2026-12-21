"""Testy przeciw falszywym zaliczeniom diagnostyki P2 (trwalosc kompilacji regionalnej po zapisie i ponownym otwarciu).

Sprawdzaja dwie funkcje scripts/app/region_compare.py na syntetycznych zrzutach:
  - persistence_report: stan sprzed zapisu (inproc) kontra stan po otwarciu z dysku (reopened) i stan wyjsciowy (before);
    kazdy sposob, w jaki zapis mogl cos zepsuc, musi dac niepusta liste 'failures', a poprawny wynik pusta;
  - window_violations: dowod, ze miedzy kompilacja regionalna a ponownym otwarciem nie bylo pelnej kompilacji; brak dowodow
    (puste rejestry) jest naruszeniem, nie zaliczeniem.
Uruchomienie: python tests/app/test_region_persistence.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_region_compare as t  # noqa: E402  (pomocnicze budowanie zrzutow)
import region_compare as rc  # noqa: E402

BOX = ((0, 0, 900), (50, 150, 1300))  # wielokat 0 w regionie, wielokat 1 poza (rog (0,1) i (1,0) dziela ceche 1: granica)
TOLERANCE = 6.0


def region_state(colour=(200, 20, 20), texel_row=None, attrs=None, fid=None):
    """Stan po kompilacji regionalnej: wielokat 0 (w regionie) ma nowe kolory i nowa zawartosc mapy; wielokat 1 jest jak w bazie.
    Rog (1,0) poza regionem dzielil ceche z rogiem (0,1) w regionie: kolor regionu przejmuje cala cecha (granica)."""
    changes = {(0, 0): {"col": colour}, (0, 1): {"col": colour}, (0, 2): {"col": colour}, (1, 0): {"col": colour}}
    if attrs:
        changes[(0, 0)]["attrs"] = attrs
    if fid is not None:
        changes[(1, 0)]["fid"] = fid
    rows = {1: bytes([200] * t.ROW)} if texel_row is None else texel_row
    return t.parsed(t.modified(t.base(), changes), texs=[t.tex_spec(px=t.with_row(rows))])


def report(inproc, reopened, before=None):
    return rc.persistence_report(before or t.parsed(), inproc, reopened, BOX[0], BOX[1], TOLERANCE)


def failure_kinds(result):
    return sorted({f["kind"] for f in result["failures"]})


class PersistedResult(unittest.TestCase):
    def test_identical_state_after_reopen_passes_and_inside_is_seen_as_changed(self):
        result = report(region_state(), region_state())
        self.assertEqual(result["failures"], [], result["failures"])
        self.assertTrue(result["inside_changed"])
        self.assertEqual(result["inside_polygons"], 1)
        self.assertEqual(result["outside_polygons"], 1)

    def test_boundary_feature_following_the_region_is_the_documented_limit_not_a_failure(self):
        # rog (1,0) leży poza regionem, ale dzieli cechę z (0,1): w stanie po regionie ma kolor regionu i oddzielną cechę
        state = region_state(fid=7)
        result = report(state, region_state(fid=7))
        self.assertEqual(result["sharing_vs_before"]["boundary_splits"], 1)
        self.assertEqual(result["failures"], [], result["failures"])

    def test_colour_changed_by_the_save_is_detected(self):
        lost = t.modified(t.base(), {(0, 0): {"col": (200, 20, 20)}, (0, 1): {"col": (200, 20, 20)}, (0, 2): {"col": (201, 20, 20)}, (1, 0): {"col": (200, 20, 20)}})
        reopened = t.parsed(lost, texs=[t.tex_spec(px=t.with_row({1: bytes([200] * t.ROW)}))])
        self.assertIn("persist_colours_differ", failure_kinds(report(region_state(), reopened)))

    def test_lightmap_content_changed_by_the_save_is_detected(self):
        reopened = region_state(texel_row={1: bytes([10] * t.ROW)})
        self.assertIn("persist_lightmaps_differ", failure_kinds(report(region_state(), reopened)))

    def test_lightmap_lost_by_the_save_is_detected(self):
        reopened = t.parsed(t.modified(t.base(), {(0, 0): {"col": (200, 20, 20)}, (0, 1): {"col": (200, 20, 20)},
                                                  (0, 2): {"col": (200, 20, 20)}, (1, 0): {"col": (200, 20, 20)}}), maps={1: t.base_maps()[1]},
                            texs=[t.tex_spec(px=t.with_row({1: bytes([200] * t.ROW)}))])
        self.assertIn("persist_lightmaps_differ", failure_kinds(report(region_state(), reopened)))

    def test_corner_attributes_changed_by_the_save_are_detected(self):
        reopened = region_state(attrs=(0.0, 0.0, 1.0, 0.25, 0.75, 0))
        self.assertIn("persist_attributes_differ", failure_kinds(report(region_state(), reopened)))

    def test_outside_corner_changed_after_reopen_is_detected(self):
        moved = t.modified(t.base(), {(0, 0): {"col": (200, 20, 20)}, (0, 1): {"col": (200, 20, 20)}, (0, 2): {"col": (200, 20, 20)}, (1, 0): {"col": (200, 20, 20)},
                                      (1, 2): {"col": (9, 9, 9)}})
        both = t.parsed(moved, texs=[t.tex_spec(px=t.with_row({1: bytes([200] * t.ROW)}))])
        result = report(both, both)  # zapis zachowal tę samą zmianę, ale zmiana poza regionem nie powinna była powstać
        self.assertIn("outside_colours_changed", failure_kinds(result))

    def test_boundary_corner_with_an_unrelated_colour_is_detected(self):
        # rog (1,0) wolno miec stary kolor albo kolor rogu wnetrza, ale nie trzeci
        odd = t.modified(t.base(), {(0, 0): {"col": (200, 20, 20)}, (0, 1): {"col": (200, 20, 20)}, (0, 2): {"col": (200, 20, 20)}, (1, 0): {"col": (1, 2, 3)}})
        state = t.parsed(odd, texs=[t.tex_spec(px=t.with_row({1: bytes([200] * t.ROW)}))])
        self.assertIn("outside_boundary_corner_neither_old_nor_inside_colour", failure_kinds(report(state, state)))

    def test_boundary_corner_keeping_its_old_colour_is_accepted_and_counted(self):
        kept = t.modified(t.base(), {(0, 0): {"col": (200, 20, 20)}, (0, 1): {"col": (200, 20, 20)}, (0, 2): {"col": (200, 20, 20)}})
        state = t.parsed(kept, texs=[t.tex_spec(px=t.with_row({1: bytes([200] * t.ROW)}))])
        result = report(state, state)
        self.assertEqual(result["failures"], [], result["failures"])
        self.assertEqual(result["outside"]["boundary_corners"], 1)
        self.assertEqual(result["outside"]["boundary_followed_inside"], 0)

    def test_corner_at_the_same_position_with_equal_features_counts_as_boundary(self):
        corners = t.base()
        corners[3] = t.C(1, 0, (100.0, 0.0, 1000.0), (40, 50, 60), 20)  # inny numer cechy, ale ta sama pozycja i cecha rowna
        ref = t.parsed(corners)
        bound = rc.boundary_corners(ref, {0}, {(1, 0), (1, 1), (1, 2)})
        self.assertEqual(sorted(bound), [(1, 0)])
        far = t.modified(corners, {(1, 0): {"attrs": (0.0, 0.0, 1.0, 0.25, 0.75, 0)}})  # normalna prostopadla: cechy nierowne
        self.assertEqual(rc.boundary_corners(t.parsed(far), {0}, {(1, 0)}), {})

    def test_outside_lightmap_changed_after_reopen_is_detected(self):
        changed_outside = region_state(texel_row={1: bytes([200] * t.ROW), 3: bytes([1] * t.ROW)})
        self.assertIn("outside_lightmaps_changed", failure_kinds(report(changed_outside, changed_outside)))

    def test_save_that_merges_features_of_unshared_corners_is_detected(self):
        merged = t.modified(t.base(), {(0, 0): {"col": (200, 20, 20)}, (0, 1): {"col": (200, 20, 20)}, (0, 2): {"col": (200, 20, 20)}, (1, 0): {"col": (200, 20, 20)},
                                       (1, 1): {"fid": 0}})
        state = t.parsed(merged, texs=[t.tex_spec(px=t.with_row({1: bytes([200] * t.ROW)}))])
        self.assertIn("sharing_changed_outside_boundary", failure_kinds(report(state, state)))

    def test_inprocess_state_with_more_features_than_the_saved_one_is_not_a_failure(self):
        # silnik w procesie ma wiecej cech niz zapisany swiat (ShareFeatures przy zapisie): numery cech inproc nie sa porownywane
        reopened = region_state()
        inproc = region_state(fid=50)
        result = report(inproc, reopened)
        self.assertNotIn("sharing_changed_by_save_and_reopen", failure_kinds(result))
        self.assertEqual(result["sharing_inproc_vs_reopened_measurement"]["merges"], 1)

    def test_split_of_shared_feature_far_from_the_boundary_is_not_accepted(self):
        far = t.modified(t.base(), {(0, 0): {"col": (200, 20, 20)}, (0, 1): {"col": (200, 20, 20)}, (0, 2): {"col": (200, 20, 20)}, (1, 0): {"col": (200, 20, 20)}, (1, 1): {"fid": 1}})
        state = t.parsed(far, texs=[t.tex_spec(px=t.with_row({1: bytes([200] * t.ROW)}))])
        self.assertIn("sharing_changed_outside_boundary", failure_kinds(report(state, state)))

    def test_structure_errors_stop_the_comparison_instead_of_passing(self):
        broken = t.parsed(t.base()[:-1])
        kinds = failure_kinds(report(region_state(), broken))
        self.assertTrue(any(k.startswith("structure_") for k in kinds), kinds)
        self.assertNotIn("persist_colours_differ", kinds)  # kolorow nie porownujemy, gdy struktura jest zla

    def test_empty_reopened_dump_fails(self):
        self.assertTrue(report(region_state(), rc.parse_dump([]))["failures"])

    def test_region_compile_that_changed_nothing_is_visible_as_blind_run(self):
        same = t.parsed()
        result = report(same, same)
        self.assertEqual(result["failures"], [])
        self.assertFalse(result["inside_changed"])  # wywolujacy wymaga True, inaczej diagnostyka jest slepa


FULL_LOG = ["zenbridge-native: compile_light_region enter", "zenbridge-native: compile_light_region exit"]
GOOD_CALLS = [("compile_lighting", {"quality": "mid", "region": {"min": [0, 0, 0], "max": [1, 1, 1]}}), ("raw:light_dump", {}),
              ("save_world", {"name": "x"}), ("open_world", {"path": "x"}), ("refresh_preview", {}), ("raw:light_dump", {})]


class OrderGuard(unittest.TestCase):
    def kinds(self, calls, log):
        return sorted({v["kind"] for v in rc.window_violations(calls, log)})

    def test_regional_only_window_is_clean(self):
        self.assertEqual(rc.window_violations(GOOD_CALLS, FULL_LOG), [])

    def test_no_evidence_is_a_violation_not_a_pass(self):
        self.assertIn("no_calls_recorded", self.kinds([], FULL_LOG))
        self.assertIn("no_log_lines", self.kinds(GOOD_CALLS, []))

    def test_full_compile_call_in_window_is_detected(self):
        calls = GOOD_CALLS[:2] + [("compile_lighting", {"quality": "mid"})] + GOOD_CALLS[2:]
        self.assertIn("full_compile_call", self.kinds(calls, FULL_LOG))

    def test_geometry_compile_in_window_is_detected(self):
        self.assertIn("full_compile_call", self.kinds(GOOD_CALLS + [("compile_geometry", {})], FULL_LOG))

    def test_raw_full_compile_commands_are_detected(self):
        for raw in ("raw:compile_light", "raw:compile_world", "raw:compile_mesh"):
            self.assertIn("full_compile_raw_command", self.kinds(GOOD_CALLS + [(raw, {})], FULL_LOG))
        self.assertEqual(self.kinds(GOOD_CALLS + [("raw:compile_light_region", {})], FULL_LOG), [])

    def test_every_full_compile_marker_in_native_log_is_detected(self):
        for marker in rc.FULL_COMPILE_LOG_MARKERS:
            self.assertIn("full_compile_in_log", self.kinds(GOOD_CALLS, FULL_LOG + ["zenbridge-native: " + marker]), marker)

    def test_region_markers_must_appear_exactly_once(self):
        self.assertIn("regional_markers_in_log", self.kinds(GOOD_CALLS, ["zenbridge-native: something else"]))
        self.assertIn("regional_markers_in_log", self.kinds(GOOD_CALLS, FULL_LOG + FULL_LOG))

    def test_two_regional_compiles_or_none_are_violations(self):
        self.assertIn("regional_compiles_in_calls", self.kinds(GOOD_CALLS + [GOOD_CALLS[0]], FULL_LOG))
        self.assertIn("regional_compiles_in_calls", self.kinds(GOOD_CALLS[1:], FULL_LOG))

    def test_wrong_order_is_detected(self):
        calls = [GOOD_CALLS[0], GOOD_CALLS[3], GOOD_CALLS[2], GOOD_CALLS[4]]  # open_world przed save_world
        self.assertIn("sequence_order", self.kinds(calls, FULL_LOG))

    def test_missing_save_or_open_is_detected(self):
        self.assertIn("missing_step", self.kinds([c for c in GOOD_CALLS if c[0] != "save_world"], FULL_LOG))
        self.assertIn("missing_step", self.kinds([c for c in GOOD_CALLS if c[0] != "open_world"], FULL_LOG))

    def test_compile_lighting_with_empty_region_counts_as_full(self):
        calls = [("compile_lighting", {"quality": "mid", "region": None})] + GOOD_CALLS[1:]
        kinds = self.kinds(calls, FULL_LOG)
        self.assertIn("full_compile_call", kinds)
        self.assertIn("regional_compiles_in_calls", kinds)


if __name__ == "__main__":
    unittest.main()
