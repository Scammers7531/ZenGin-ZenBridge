"""Testy regresyjne kontroli zrzutow G-10 (scripts/app/region_compare.py).

Kazdy przypadek odtwarza jeden z sposobow falszywego zaliczenia, ktory mial stary compare() w diagnostyce
(pomijanie nieobecnych kluczy, skracanie przez zip, porownanie posortowanych kolorow bez tozsamosci, pusty wynik
zaliczajacy kontrole), albo nowa klase bledow: nieczytelne mapy swiatla, brak rekordu mapy, rozbiezne liczniki
referencji, zmiany wspoldzielenia cech, roznice atrybutow cech.
"""
import base64
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "app"))
import region_compare as rc  # noqa: E402

DEFAULT_ATTRS = (0.0, 1.0, 0.0, 0.25, 0.75, 0)


class C:
    """Rog: (poly, corner, pos, colour) + numer cechy i atrybuty cechy (nx, ny, nz, u, v, dyn)."""

    def __init__(self, poly, corner, pos, col, fid=None, attrs=DEFAULT_ATTRS):
        self.poly, self.corner, self.pos, self.col, self.fid, self.attrs = poly, corner, pos, col, fid, attrs


ATLAS_W, ATLAS_H = 4, 4  # 4x4 tekseli po 2 bajty


def atlas(seed=1):
    """Atlas 4x4, 2 bajty na teksel; kazdy teksel ma unikalna wartosc zalezna od seed (pitch = 8)."""
    return bytes((seed * 31 + i * 7) % 256 for i in range(ATLAS_W * ATLAS_H * 2))


def map_spec(map_id, tex_id=0, ref=1, origin=(0.0, 0.0, 1000.0), up=(0.0, 0.0, 0.001), right=(0.001, 0.0, 0.0)):
    return {"id": map_id, "tex": tex_id, "ref": ref, "origin": origin, "up": up, "right": right}


def tex_spec(tex_id=0, seed=1, readable=1, px=None, bytes_=None, w=ATLAS_W, h=ATLAS_H, pitch=ATLAS_W * 2):
    data = px if px is not None else atlas(seed)
    encoded = data if isinstance(data, str) else base64.b64encode(data).decode("ascii")
    size = bytes_ if bytes_ is not None else (len(data) if isinstance(data, bytes) else 0)
    return {"kind": "tex", "tex_id": tex_id, "readable": readable, "w": w, "h": h, "pitch": pitch, "bytes": size,
            "ref": 1, "px": encoded}


def dump(corners, maps=None, nv=3, texs=None):
    """corners: lista C; maps: {poly: map_spec}; texs: lista tex_spec (domyslnie jeden atlas z seed 1)."""
    maps = maps or {}
    texs = [tex_spec()] if texs is None else texs
    lines = [json.dumps(t) for t in texs]
    emitted = set()
    for poly in sorted({c.poly for c in corners}):
        m = maps.get(poly)
        if m and m["id"] not in emitted:
            emitted.add(m["id"])
            lines.append(json.dumps({"kind": "map", "map_id": m["id"], "tex_id": m["tex"], "ref": m["ref"],
                                     "origin": list(m["origin"]), "up": list(m["up"]), "right": list(m["right"])}))
        lines.append(json.dumps({"kind": "poly", "poly": poly, "nv": nv, "map": 1 if m else 0,
                                 "map_id": m["id"] if m else -1}))
        for c in corners:
            if c.poly != poly:
                continue
            row = {"poly": c.poly, "corner": c.corner, "x": c.pos[0], "y": c.pos[1], "z": c.pos[2],
                   "r": c.col[0], "g": c.col[1], "b": c.col[2], "nv": nv}
            if c.fid is not None:
                row["fid"] = c.fid
            if c.attrs is not None:
                row.update({"nx": c.attrs[0], "ny": c.attrs[1], "nz": c.attrs[2], "u": c.attrs[3], "v": c.attrs[4], "dyn": c.attrs[5]})
            lines.append(json.dumps(row))
    return lines


def base():
    return [
        C(0, 0, (0.0, 0.0, 1000.0), (10, 20, 30), 0),
        C(0, 1, (100.0, 0.0, 1000.0), (40, 50, 60), 1),
        C(0, 2, (0.0, 100.0, 1000.0), (70, 80, 90), 2),
        C(1, 0, (100.0, 0.0, 1200.0), (40, 50, 60), 1),  # wspolna cecha 1 z (0,1)
        C(1, 1, (200.0, 0.0, 1200.0), (5, 6, 7), 3),
        C(1, 2, (200.0, 100.0, 1200.0), (8, 9, 10), 4),
    ]


def base_maps():
    # Wielokat 0 (z = 1000) probkuje wiersz 1 atlasu, wielokat 1 (z = 1200) wiersz 3: v = (z - 880) * 0,0025, wiersz = int(4 v).
    return {0: map_spec(0, origin=(0.0, 0.0, 880.0), right=(0.004, 0.0, 0.0), up=(0.0, 0.0, 0.0025)),
            1: map_spec(1, origin=(0.0, 0.0, 880.0), right=(0.004, 0.0, 0.0), up=(0.0, 0.0, 0.0025))}


def parsed(corners=None, maps=None, nv=3, texs=None):
    return rc.parse_dump(dump(base() if corners is None else corners, base_maps() if maps is None else maps, nv, texs))


def kinds(issues):
    return sorted({i["kind"] for i in issues})


def modified(corners, changes):
    """Kopia rogow z podmiana pol dla rogow wskazanych przez (poly, corner)."""
    out = []
    for c in corners:
        n = C(c.poly, c.corner, c.pos, c.col, c.fid, c.attrs)
        for (poly, corner), values in changes.items():
            if (c.poly, c.corner) == (poly, corner):
                for field, value in values.items():
                    setattr(n, field, value)
        out.append(n)
    return out


class IdenticalDumps(unittest.TestCase):
    def test_identical_dumps_pass_with_zero_difference(self):
        ref, other = parsed(), parsed()
        self.assertEqual(rc.structure_issues(ref, other), [])
        stats = rc.lighting_stats(ref, other, set(ref["rows"]), "same")
        self.assertEqual(stats["max"], 0)
        self.assertEqual(stats["corners"], 6)
        maps = rc.lightmap_stats(ref, other, set(ref["polys"]), "same")
        self.assertEqual(maps["differences"], 0)
        self.assertEqual(maps["identical"], 2)
        attrs = rc.attribute_stats(ref, other, set(ref["rows"]), "same")
        self.assertEqual((attrs["corners"], attrs["changed"]), (6, 0))


class EmptyAndBrokenDumps(unittest.TestCase):
    def test_empty_dump_is_structure_error_not_pass(self):
        self.assertEqual(kinds(rc.structure_issues(parsed(), rc.parse_dump([]))), ["empty_dump"])

    def test_empty_reference_is_error_not_pass(self):
        self.assertEqual(kinds(rc.structure_issues(rc.parse_dump([]), parsed())), ["empty_reference"])

    def test_blank_lines_only_is_empty(self):
        self.assertEqual(kinds(rc.structure_issues(parsed(), rc.parse_dump(["", "   ", "\n"]))), ["empty_dump"])

    def test_both_empty_does_not_pass(self):
        self.assertTrue(rc.structure_issues(rc.parse_dump([]), rc.parse_dump([])))

    def test_dump_with_no_valid_corners_is_error(self):
        broken = rc.parse_dump(["not json", "{\"poly\": 1}"])
        issues = kinds(rc.structure_issues(parsed(), broken))
        for expected in ("no_valid_corners", "parse_bad_json", "parse_bad_fields"):
            self.assertIn(expected, issues)

    def test_bad_line_among_valid_lines_is_reported(self):
        other = rc.parse_dump(dump(base(), base_maps()) + ["{garbage"])
        self.assertIn("parse_bad_json", kinds(rc.structure_issues(parsed(), other)))

    def test_json_that_is_not_an_object_is_reported(self):
        other = rc.parse_dump(dump(base(), base_maps()) + ["[1, 2, 3]"])
        self.assertIn("parse_bad_fields", kinds(rc.structure_issues(parsed(), other)))

    def test_duplicate_corner_is_reported(self):
        lines = dump(base(), base_maps())
        corner_line = next(l for l in lines if '"corner"' in l)
        other = rc.parse_dump(lines + [corner_line])
        self.assertIn("duplicate_corner", [e["kind"] for e in other["errors"]])
        self.assertIn("parse_duplicate_corner", kinds(rc.structure_issues(parsed(), other)))

    def test_duplicate_polygon_record_is_reported(self):
        lines = dump(base(), base_maps())
        poly_line = next(l for l in lines if '"kind": "poly"' in l)
        other = rc.parse_dump(lines + [poly_line])
        self.assertIn("parse_duplicate_polygon", kinds(rc.structure_issues(parsed(), other)))

    def test_duplicate_map_record_is_reported(self):
        lines = dump(base(), base_maps())
        map_line = next(l for l in lines if '"kind": "map"' in l)
        other = rc.parse_dump(lines + [map_line])
        self.assertIn("parse_duplicate_map", kinds(rc.structure_issues(parsed(), other)))

    def test_missing_polygon_records_are_reported(self):
        lines = [l for l in dump(base(), base_maps()) if '"kind": "poly"' not in l]
        self.assertIn("no_polygon_records", kinds(rc.structure_issues(parsed(), rc.parse_dump(lines))))

    def test_polygon_record_for_only_some_polygons_is_reported(self):
        lines = [l for l in dump(base(), base_maps()) if not ('"kind": "poly"' in l and '"poly": 1,' in l)]
        issues = kinds(rc.structure_issues(parsed(), rc.parse_dump(lines)))
        self.assertIn("corners_without_polygon_record", issues)
        self.assertIn("missing_polygon_record", issues)

    def test_polygon_record_missing_fields_is_reported(self):
        other = rc.parse_dump([json.dumps({"kind": "poly", "poly": 0, "nv": 3})])
        self.assertIn("bad_fields", [e["kind"] for e in other["errors"]])

    def test_map_record_missing_fields_is_reported(self):
        other = rc.parse_dump([json.dumps({"kind": "map", "map_id": 0, "readable": 1})])
        self.assertIn("bad_fields", [e["kind"] for e in other["errors"]])

    def test_unreadable_lightmap_is_incomplete_data_not_equal(self):
        self.assertIn("lightmap_unreadable", kinds(rc.structure_issues(parsed(), parsed(texs=[tex_spec(readable=0)]))))

    def test_polygon_pointing_to_missing_map_record_is_reported(self):
        lines = [l for l in dump(base(), base_maps()) if not ('"kind": "map"' in l and '"map_id": 1,' in l)]
        self.assertIn("polygon_map_record_missing", kinds(rc.structure_issues(parsed(), rc.parse_dump(lines))))

    def test_map_pointing_to_missing_texture_is_reported(self):
        self.assertIn("map_texture_missing", kinds(rc.structure_issues(parsed(), parsed(texs=[]))))

    def test_invalid_base64_pixels_are_reported(self):
        texs = [tex_spec(px="!!not base64!!", bytes_=32)]
        self.assertIn("lightmap_pixels_invalid", kinds(rc.structure_issues(parsed(), parsed(texs=texs))))

    def test_pixel_length_not_matching_declared_bytes_is_reported(self):
        self.assertIn("lightmap_pixels_invalid", kinds(rc.structure_issues(parsed(), parsed(texs=[tex_spec(bytes_=99)]))))

    def test_declared_bytes_not_matching_pitch_times_height_is_reported(self):
        # Odczyt tylko jednego wiersza (blad, ktory ukrywal rozbieznosci w pluginie): bytes = pitch zamiast pitch * h.
        one_row = atlas()[:ATLAS_W * 2]
        texs = [tex_spec(px=one_row)]
        self.assertIn("lightmap_pixels_invalid", kinds(rc.structure_issues(parsed(), parsed(texs=texs))))

    def test_duplicate_texture_record_is_reported(self):
        other = rc.parse_dump(dump(base(), base_maps(), texs=[tex_spec(), tex_spec()]))
        self.assertIn("parse_duplicate_texture", kinds(rc.structure_issues(parsed(), other)))

    def test_map_record_without_polygon_is_reported(self):
        extra = dump(base(), base_maps()) + [json.dumps({"kind": "map", "map_id": 9, "tex_id": 0, "ref": 1,
                                                          "origin": [0, 0, 0], "up": [0, 1, 0], "right": [1, 0, 0]})]
        self.assertIn("map_record_without_polygon", kinds(rc.structure_issues(parsed(), rc.parse_dump(extra))))

    def test_texture_record_without_map_is_reported(self):
        self.assertIn("texture_record_without_map", kinds(rc.structure_issues(parsed(), parsed(texs=[tex_spec(), tex_spec(1)]))))

    def test_corner_count_vs_nv_is_checked(self):
        self.assertIn("corner_count_vs_nv", kinds(rc.structure_issues(parsed(), parsed(nv=4))))


class MissingAndExtra(unittest.TestCase):
    def test_missing_corner_detected(self):
        issues = rc.structure_issues(parsed(), parsed(base()[:1] + base()[2:]))
        self.assertIn("missing_corner", kinds(issues))
        self.assertIn([0, 1], [i["key"] for i in issues if i["kind"] == "missing_corner"])

    def test_missing_polygon_detected(self):
        other = parsed([c for c in base() if c.poly != 1], {0: base_maps()[0]})
        issues = rc.structure_issues(parsed(), other)
        self.assertIn("missing_polygon", kinds(issues))
        self.assertEqual([i["poly"] for i in issues if i["kind"] == "missing_polygon"], [1])

    def test_extra_polygon_detected(self):
        extra = base() + [C(2, 0, (300.0, 0.0, 1000.0), (1, 1, 1), 5)]
        self.assertIn("extra_polygon", kinds(rc.structure_issues(parsed(), parsed(extra, {**base_maps(), 2: map_spec(2)}))))

    def test_extra_corner_on_existing_polygon_detected(self):
        extra = base() + [C(0, 3, (5.0, 5.0, 1000.0), (1, 1, 1), 6)]
        issues = kinds(rc.structure_issues(parsed(), parsed(extra)))
        self.assertIn("extra_corner", issues)
        self.assertIn("corner_count_mismatch", issues)

    def test_vertex_count_change_detected(self):
        issues = kinds(rc.structure_issues(parsed(), parsed(nv=4)))
        self.assertIn("vertex_count_mismatch", issues)
        self.assertIn("polygon_nv_mismatch", issues)

    def test_position_change_of_same_identity_detected(self):
        moved = [C(c.poly, c.corner, (c.pos[0] + 5.0, c.pos[1], c.pos[2]) if (c.poly, c.corner) == (1, 1) else c.pos, c.col, c.fid)
                 for c in base()]
        issues = rc.structure_issues(parsed(), parsed(moved))
        self.assertIn("position_mismatch", kinds(issues))
        self.assertIn([1, 1], [i["key"] for i in issues if i["kind"] == "position_mismatch"])

    def test_lost_feature_detected(self):
        changed = modified(base(), {(1, 2): {"col": (-1, -1, -1), "fid": -1}})
        self.assertIn("feature_lost", kinds(rc.structure_issues(parsed(), parsed(changed))))


class ColourIdentity(unittest.TestCase):
    def test_swapped_colours_between_identities_are_detected(self):
        # Dwa rogi w tym samym punkcie w roznych wielokatach: zamiana kolorow miedzy tozsamosciami.
        # Stary compare() porownywal posortowane listy kolorow dla pozycji i tego nie widzial.
        ref_corners = modified(base(), {(1, 0): {"col": (200, 210, 220)}})
        swapped = modified(ref_corners, {(0, 1): {"col": (200, 210, 220)}, (1, 0): {"col": (40, 50, 60)}})
        ref, other = parsed(ref_corners), parsed(swapped)
        self.assertEqual(rc.structure_issues(ref, other), [], "struktura nie zmienia sie przy zamianie kolorow")
        stats = rc.lighting_stats(ref, other, set(ref["rows"]), "swap")
        self.assertEqual(stats["max"], 160)
        self.assertEqual(sorted(w["key"] for w in stats["worst"][:2]), [[0, 1], [1, 0]])

    def test_colour_difference_reported_per_identity(self):
        ref = parsed()
        stats = rc.lighting_stats(ref, parsed(modified(base(), {(1, 2): {"col": (17, 9, 10)}})), set(ref["rows"]), "one")
        self.assertEqual(stats["max"], 9)
        self.assertEqual(stats["worst"][0]["key"], [1, 2])
        self.assertEqual(stats["over_8"], 1)

    def test_missing_feature_on_one_side_counts_as_full_difference(self):
        ref = parsed()
        changed = modified(base(), {(1, 2): {"col": (-1, -1, -1), "fid": -1}})
        self.assertEqual(rc.lighting_stats(ref, parsed(changed), set(ref["rows"]), "lost")["max"], 255)

    def test_corners_missing_from_other_are_not_counted_as_equal(self):
        ref = parsed()
        other = parsed(base()[:3], {0: base_maps()[0]})
        stats = rc.lighting_stats(ref, other, set(ref["rows"]), "partial")
        self.assertEqual(stats["corners"], 3)  # 3 z 6: wywolujacy porownuje z liczba oczekiwanych rogow


class FeatureAttributes(unittest.TestCase):
    def test_normal_change_reported_separately_from_colour(self):
        ref = parsed()
        changed = parsed(modified(base(), {(0, 1): {"attrs": (0.5, 0.5, 0.0, 0.25, 0.75, 0)}}))
        self.assertEqual(rc.structure_issues(ref, changed), [])
        self.assertEqual(rc.lighting_stats(ref, changed, set(ref["rows"]), "c")["max"], 0)
        stats = rc.attribute_stats(ref, changed, set(ref["rows"]), "a")
        self.assertEqual(stats["changed"], 1)
        self.assertEqual(stats["worst"][0]["key"], [0, 1])

    def test_uv_change_and_dyn_change_detected(self):
        ref = parsed()
        changed = parsed(modified(base(), {(1, 1): {"attrs": (0.0, 1.0, 0.0, 0.5, 0.75, 0)},
                                            (1, 2): {"attrs": (0.0, 1.0, 0.0, 0.25, 0.75, 7)}}))
        stats = rc.attribute_stats(ref, changed, set(ref["rows"]), "a")
        self.assertEqual(stats["changed"], 1)       # zmiana UV
        self.assertEqual(stats["dyn_changed"], 1)   # lightDyn jest stanem klatki: liczone, ale nie jest zmiana oswietlenia

    def test_tiny_float_noise_is_within_tolerance(self):
        ref = parsed()
        noisy = parsed(modified(base(), {(0, 0): {"attrs": (0.00001, 1.0, 0.0, 0.25, 0.75, 0)}}))
        self.assertEqual(rc.attribute_stats(ref, noisy, set(ref["rows"]), "a")["changed"], 0)

    def test_dump_without_attributes_is_reported_as_missing_not_equal(self):
        ref = parsed()
        none = parsed([C(c.poly, c.corner, c.pos, c.col, c.fid, None) for c in base()])
        stats = rc.attribute_stats(ref, none, set(ref["rows"]), "a")
        self.assertEqual(stats["corners"], 0)
        self.assertEqual(stats["missing"], 6)


ROW = ATLAS_W * 2


def with_row(rows, texel_changes=None):
    """Atlas z podmienionymi wierszami: rows = {numer wiersza: bytes}."""
    data = bytearray(atlas())
    for row, content in (rows or {}).items():
        data[row * ROW:(row + 1) * ROW] = content
    return bytes(data)


class LightmapComparison(unittest.TestCase):
    """Zawartosc mapy to probki atlasu w punktach wielokata. W bazie wielokat 0 probkuje wiersz 1, wielokat 1 wiersz 3."""

    def test_samples_land_in_the_expected_rows(self):
        for poly, row in ((0, 1), (1, 3)):
            colours = rc.sample_colours(parsed(), poly)
            self.assertEqual(len(colours), 4)  # srodek + 3 rogi
            expected = {rc.decode_texel(atlas()[row * ROW + i:row * ROW + i + 2]) for i in range(0, ROW, 2)}
            self.assertTrue(all(c in expected for c in colours), (poly, colours))

    def test_rgb565_is_decoded_to_8_bit_channels(self):
        self.assertEqual(rc.decode_texel((0xFFFF).to_bytes(2, "little")), (255, 255, 255))
        self.assertEqual(rc.decode_texel((0xF800).to_bytes(2, "little")), (255, 0, 0))
        self.assertEqual(rc.decode_texel((0x001F).to_bytes(2, "little")), (0, 0, 255))
        self.assertEqual(rc.decode_texel(bytes((10, 20, 30, 255))), (30, 20, 10))

    def test_changed_texels_under_one_polygon_detected_for_that_polygon_only(self):
        changed = parsed(texs=[tex_spec(px=with_row({3: bytes(range(100, 100 + ROW))}))])
        stats = rc.lightmap_stats(parsed(), changed, {0, 1}, "px")
        self.assertEqual(stats["content_changed"], 1)
        self.assertEqual(stats["identical"], 1)
        self.assertEqual([c["poly"] for c in stats["changed"]], [1])

    def test_change_in_unused_part_of_atlas_is_not_a_difference(self):
        # Wiersze 0 i 2 nie sa probkowane przez zaden wielokat: zmiana atlasu poza mapami nie jest zmiana oswietlenia.
        other = parsed(texs=[tex_spec(px=with_row({0: bytes(ROW), 2: bytes(ROW)}))])
        stats = rc.lightmap_stats(parsed(), other, {0, 1}, "unused")
        self.assertEqual(stats["differences"], 0)
        self.assertEqual(stats["identical"], 2)

    def test_repacked_atlas_with_same_content_is_identical(self):
        # Nowe przeliczenie pakuje atlas inaczej: wiersze przesuniete o jeden w gore i origin przesuniety o jeden teksel w v.
        data = atlas()
        rolled = data[ROW:] + data[:ROW]
        maps = {p: map_spec(p, origin=(0.0, 0.0, 980.0), right=(0.004, 0.0, 0.0), up=(0.0, 0.0, 0.0025)) for p in (0, 1)}
        repacked = parsed(maps=maps, texs=[tex_spec(px=rolled)])
        stats = rc.lightmap_stats(parsed(), repacked, {0, 1}, "repack")
        self.assertEqual(stats["differences"], 0)
        self.assertEqual(stats["identical"], 2)

    def test_swapped_content_between_polygons_is_detected(self):
        rows = {1: atlas()[3 * ROW:4 * ROW], 3: atlas()[ROW:2 * ROW]}
        stats = rc.lightmap_stats(parsed(), parsed(texs=[tex_spec(px=with_row(rows))]), {0, 1}, "swap")
        self.assertEqual(stats["content_changed"], 2)

    def test_single_byte_difference_is_detected_with_zero_tolerance(self):
        px = bytearray(with_row({}))
        for i in range(ROW):
            px[3 * ROW + i] ^= 1
        stats = rc.lightmap_stats(parsed(), parsed(texs=[tex_spec(px=bytes(px))]), {1}, "one")
        self.assertEqual(stats["content_changed"], 1)
        self.assertGreater(stats["max_polygon_difference"], 0)

    def test_tolerance_accepts_small_noise_only(self):
        px = bytearray(atlas())
        for i in range(ROW):
            px[3 * ROW + i] = px[3 * ROW + i] + 2 if px[3 * ROW + i] < 250 else px[3 * ROW + i] - 2
        other = parsed(texs=[tex_spec(px=bytes(px))])
        measured = rc.lightmap_stats(parsed(), other, {1}, "m")["max_polygon_difference"]
        self.assertGreater(measured, 0)
        self.assertEqual(rc.lightmap_stats(parsed(), other, {1}, "tol", tolerance=measured)["differences"], 0)
        self.assertEqual(rc.lightmap_stats(parsed(), other, {1}, "tol", tolerance=measured - 0.01)["differences"], 1)

    def test_lost_and_gained_map_are_presence_changes(self):
        stats = rc.lightmap_stats(parsed(), parsed(maps={0: base_maps()[0]}), {0, 1}, "presence")
        self.assertEqual(stats["presence_changed"], 1)
        self.assertEqual(stats["differences"], 1)

    def test_scale_change_of_mapping_is_reported(self):
        maps = base_maps()
        maps[1] = map_spec(1, origin=(0.0, 0.0, 1000.0), right=(0.008, 0.0, 0.0), up=(0.0, 0.0, 0.004))
        stats = rc.lightmap_stats(parsed(), parsed(maps=maps), {1}, "scale")
        self.assertEqual(stats["scale_changed"], 1)
        self.assertEqual(stats["identical"], 0)

    def test_polygons_without_map_in_both_are_not_counted_as_identical(self):
        stats = rc.lightmap_stats(parsed(maps={}, texs=[]), parsed(maps={}, texs=[]), {0, 1}, "none")
        self.assertEqual(stats["identical"], 0)
        self.assertEqual(stats["no_map_in_both"], 2)

    def test_unreadable_texture_is_data_error_not_identical(self):
        stats = rc.lightmap_stats(parsed(), parsed(texs=[tex_spec(readable=0)]), {0, 1}, "unreadable")
        self.assertEqual(stats["data_errors"], 2)
        self.assertEqual(stats["identical"], 0)
        self.assertEqual(stats["differences"], 2)

    def test_missing_texture_record_is_data_error_not_identical(self):
        stats = rc.lightmap_stats(parsed(), parsed(texs=[]), {0}, "missing")
        self.assertEqual(stats["data_errors"], 1)
        self.assertEqual(stats["identical"], 0)

    def test_polygon_missing_from_other_is_not_silently_skipped_in_total(self):
        ref = parsed()
        other = parsed([c for c in base() if c.poly == 0], {0: base_maps()[0]})
        stats = rc.lightmap_stats(ref, other, {0, 1}, "gap")
        self.assertEqual(stats["polygons"], 1)  # wywolujacy porownuje z oczekiwana liczba
        self.assertTrue(rc.structure_issues(ref, other))

    def test_sample_outside_atlas_is_clamped_not_an_exception(self):
        maps = {p: map_spec(p, origin=(-1.0e6, 0.0, 1000.0)) for p in (0, 1)}
        self.assertEqual(len(rc.sample_colours(parsed(maps=maps), 0)), 4)


class ReferenceCounts(unittest.TestCase):
    def shared(self, ref0, ref1=None):
        return {0: map_spec(7, ref=ref0), 1: map_spec(7, ref=ref0 if ref1 is None else ref1)}

    def test_refcount_equal_to_users_is_consistent(self):
        self.assertEqual(rc.refcount_issues(parsed(maps=self.shared(2))), [])

    def test_refcount_too_low_is_reported_and_counted_as_deficit(self):
        dump_low = parsed(maps=self.shared(1))
        issues = rc.refcount_issues(dump_low)
        self.assertEqual(kinds(issues), ["refcount_mismatch"])
        self.assertEqual(issues[0]["users"], 2)
        self.assertEqual(rc.refcount_deficit(dump_low), 1)

    def test_refcount_too_high_is_reported_but_not_a_deficit(self):
        dump_high = parsed(maps=self.shared(3))
        self.assertEqual(kinds(rc.refcount_issues(dump_high)), ["refcount_mismatch"])
        self.assertEqual(rc.refcount_deficit(dump_high), 0)

    def test_same_polygon_listed_twice_counts_once(self):
        lines = [json.dumps({**json.loads(l), "pfp": "0a"}) if '"corner"' in l else l for l in dump(base(), self.shared(1))]
        self.assertEqual(rc.refcount_issues(rc.parse_dump(lines)), [])
        lines = [l.replace('"ref": 1', '"ref": 2') for l in lines]  # licznik z wpisow listy: mapa zostaje w pamieci
        self.assertEqual(kinds(rc.refcount_issues(rc.parse_dump(lines))), ["refcount_mismatch"])

    def test_missing_map_record_is_reported(self):
        lines = [l for l in dump(base(), self.shared(2)) if '"kind": "map"' not in l]
        self.assertEqual(kinds(rc.refcount_issues(rc.parse_dump(lines))), ["map_record_missing"])


class FeatureSharing(unittest.TestCase):
    def test_split_of_shared_feature_detected(self):
        split = modified(base(), {(1, 0): {"fid": 9}})  # (1,0) nie dzieli juz cechy z (0,1)
        changes = rc.sharing_changes(parsed(), parsed(split))
        self.assertEqual(len(changes["splits"]), 1)
        self.assertEqual(changes["merges"], [])

    def test_boundary_split_is_separated_from_unexpected_split(self):
        changes = rc.sharing_changes(parsed(), parsed(modified(base(), {(1, 0): {"fid": 9}})))
        boundary = rc.classify_sharing(changes, {0})
        self.assertEqual(len(boundary["boundary_splits"]), 1)
        self.assertEqual(boundary["unexpected_splits"], [])
        both_inside = rc.classify_sharing(changes, {0, 1})
        self.assertEqual(len(both_inside["unexpected_splits"]), 1)
        self.assertEqual(both_inside["boundary_splits"], [])

    def test_merge_of_unshared_features_detected(self):
        merged = modified(base(), {(1, 1): {"fid": 0}})  # (1,1) zaczyna dzielic ceche z (0,0)
        self.assertEqual(len(rc.sharing_changes(parsed(), parsed(merged))["merges"]), 1)

    def test_identical_sharing_has_no_changes(self):
        self.assertEqual(rc.sharing_changes(parsed(), parsed()), {"splits": [], "merges": []})


class Evaluation(unittest.TestCase):
    def test_evaluate_fails_when_any_dump_is_structurally_wrong(self):
        report = rc.evaluate({"before": parsed(), "region": parsed(), "full": rc.parse_dump([])})
        self.assertFalse(report["structure_ok"])
        self.assertEqual(kinds(report["structure"]["full"]), ["empty_dump"])

    def test_evaluate_passes_only_for_complete_identical_structure(self):
        report = rc.evaluate({"before": parsed(), "region": parsed(), "full": parsed()})
        self.assertTrue(report["structure_ok"])
        self.assertEqual(report["structure_errors"], 0)

    def test_region_membership_uses_polygon_box_intersection(self):
        ref = parsed()
        inside_p, outside_p = rc.region_polygons(ref, (0, 0, 900), (150, 150, 1300))
        self.assertEqual((inside_p, outside_p), ({0, 1}, set()))
        inside_p, outside_p = rc.region_polygons(ref, (0, 0, 900), (50, 150, 1300))
        self.assertEqual((inside_p, outside_p), ({0}, {1}))

    def test_corner_membership_follows_polygon_not_corner_position(self):
        ref = parsed()
        inside, outside = rc.region_keys(ref, (0, 0, 900), (50, 150, 1300))
        self.assertIn((0, 1), inside)    # rog w x=100, ale wielokat 0 przecina pudlo
        self.assertIn((1, 0), outside)   # rog w x=100, wielokat 1 jest caly poza pudlem
        self.assertEqual(inside | outside, set(ref["rows"]))
        self.assertFalse(inside & outside)


if __name__ == "__main__":
    unittest.main()


class TexelBoundaryTolerance(unittest.TestCase):
    """Przepakowanie atlasu moze przesunac probke o ulamek teksela: to nie jest inne oswietlenie, ale gruntownie inna
    zawartosc nadal musi byc wykryta (G-10, siatka plytek: probka w ostrym gradiencie lezala na granicy teksela)."""

    def shifted(self, texels=1):
        # origin przesuniety o `texels` tekseli w v: probka wielokata 1 trafia w sasiedni wiersz tej samej zawartosci
        maps = base_maps()
        maps[1] = map_spec(1, origin=(0.0, 0.0, 880.0 + 100.0 * texels), right=(0.004, 0.0, 0.0), up=(0.0, 0.0, 0.0025))
        return parsed(maps=maps)

    def test_strict_metric_sees_a_one_texel_shift(self):
        stats = rc.lightmap_stats(parsed(), self.shifted(), {1}, "strict", radius=0)
        self.assertEqual(stats["content_changed"], 1)

    def test_window_metric_accepts_a_one_texel_shift_and_reports_the_strict_value(self):
        stats = rc.lightmap_stats(parsed(), self.shifted(), {1}, "window", radius=1)
        self.assertEqual(stats["differences"], 0)
        self.assertGreater(stats["strict_max_polygon_difference"], 0)  # tolerancja nie ukrywa miary scislej

    def test_window_metric_does_not_accept_a_three_texel_shift(self):
        stats = rc.lightmap_stats(parsed(), self.shifted(3), {1}, "far", radius=1)
        self.assertEqual(stats["content_changed"], 1)

    def test_window_metric_still_detects_different_content(self):
        white = {row: bytes([255] * ROW) for row in range(4)}
        other = parsed(texs=[tex_spec(px=with_row(white))])
        stats = rc.lightmap_stats(parsed(), other, {0, 1}, "different", radius=1)
        self.assertEqual(stats["content_changed"], 2)

    def test_window_metric_still_detects_swapped_content(self):
        rows = {1: atlas()[3 * ROW:4 * ROW], 3: atlas()[ROW:2 * ROW]}
        stats = rc.lightmap_stats(parsed(), parsed(texs=[tex_spec(px=with_row(rows))]), {0, 1}, "swap", radius=0)
        self.assertEqual(stats["content_changed"], 2)

    def test_window_never_hides_missing_data(self):
        stats = rc.lightmap_stats(parsed(), parsed(maps={0: base_maps()[0]}), {0, 1}, "presence", radius=1)
        self.assertEqual(stats["presence_changed"], 1)
        stats = rc.lightmap_stats(parsed(), parsed(texs=[tex_spec(readable=0)]), {0, 1}, "unreadable", radius=1)
        self.assertEqual(stats["data_errors"], 2)
