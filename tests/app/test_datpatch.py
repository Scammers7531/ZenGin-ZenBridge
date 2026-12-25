"""Testy datpatch.py na syntetycznym skrypcie .DAT zbudowanym tutaj (bez plików gry): parser, wzorce przypisań, zmiany liczb i tekstów,
odmowy (wspólna stała, pole nieprzypisane, prototyp, zły typ), zgodność z formatem ZenKit (rozmiar kodu = koniec pliku).

Uruchomienie: python tests/app/test_datpatch.py
"""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "app"))
from zenbridge import datpatch  # noqa: E402
from zenbridge.errors import ZbError  # noqa: E402

FLOAT, INT, STRING, CLASS, FUNCTION, PROTOTYPE, INSTANCE = 1, 2, 3, 4, 5, 6, 7
CONST, MEMBER = 1, 4


def f2i(value):
    return struct.unpack("<i", struct.pack("<f", value))[0]


def symbol(name, typ, flags=0, count=1, value=None, address=None, parent=-1, generated=False):
    out = struct.pack("<I", 1 if name else 0)
    if name:
        out += (b"\xff" + name.encode() if generated else name.encode()) + b"\n"
    out += struct.pack("<II", 0, count | (typ << 12) | (flags << 16)) + struct.pack("<5I", 0, 0, 0, 0, 0)
    if not flags & MEMBER:
        if typ == FLOAT:
            out += struct.pack("<f", value or 0.0)
        elif typ == INT:
            out += struct.pack("<i", value or 0)
        elif typ == STRING:
            out += (value or "").encode("cp1250") + b"\n"
        elif typ in (INSTANCE, PROTOTYPE, FUNCTION):
            out += struct.pack("<i", address)
        elif typ == CLASS:
            out += struct.pack("<i", 0)
    return out + struct.pack("<i", parent)


def build(second_user_of_text=False, with_prototype=False):
    """Skrypt: klasa C_X (pola A int, B float, S tekst, N int z nazwanej stałej), instancja INST i opcjonalnie druga instancja używająca tej samej stałej."""
    code = bytearray()

    def emit(op, arg=None, fmt="<I"):
        code.append(op)
        if arg is not None:
            code.extend(struct.pack(fmt, arg))

    syms = [
        ("C_X", CLASS, 0, 4, None, None, -1, False),                         # 0
        ("C_X.A", INT, MEMBER, 1, None, None, 0, False),                     # 1
        ("C_X.B", FLOAT, MEMBER, 1, None, None, 0, False),                   # 2
        ("C_X.S", STRING, MEMBER, 1, None, None, 0, False),                  # 3
        ("C_X.N", INT, MEMBER, 1, None, None, 0, False),                     # 4
        ("C_X.UNUSED", INT, MEMBER, 1, None, None, 0, False),                # 5
        ("1", STRING, CONST, 1, "stary tekst", None, -1, True),              # 6
        ("SHARED_N", INT, CONST, 1, 5, None, -1, False),                     # 7
        ("2", STRING, CONST, 1, "wspólny", None, -1, True),                  # 8
    ]
    start_inst = len(code)
    emit(datpatch.OP_PUSHI, 7, "<i"); emit(datpatch.OP_PUSHV, 1); emit(datpatch.OP_MOVI)             # A = 7
    emit(datpatch.OP_PUSHI, f2i(2.5), "<i"); emit(datpatch.OP_PUSHV, 2); emit(datpatch.OP_MOVF)     # B = 2.5
    emit(datpatch.OP_PUSHV, 6); emit(datpatch.OP_PUSHV, 3); emit(datpatch.OP_MOVS)                   # S = "stary tekst"
    emit(datpatch.OP_PUSHV, 7); emit(datpatch.OP_PUSHV, 4); emit(datpatch.OP_MOVI)                   # N = SHARED_N
    emit(datpatch.OP_RSR)
    start_other = len(code)
    emit(datpatch.OP_PUSHV, 7); emit(datpatch.OP_PUSHV, 4); emit(datpatch.OP_MOVI)                   # druga instancja też czyta SHARED_N
    if second_user_of_text:
        emit(datpatch.OP_PUSHV, 6); emit(datpatch.OP_PUSHV, 3); emit(datpatch.OP_MOVS)
    emit(datpatch.OP_RSR)
    syms.append(("INST", INSTANCE, CONST, 0, None, start_inst, 0, False))                             # 9
    syms.append(("OTHER", INSTANCE, CONST, 0, None, start_other, 0, False))                           # 10
    if with_prototype:
        syms.append(("PROTO", PROTOTYPE, CONST, 0, None, start_other, 0, False))                      # 11
        syms.append(("CHILD", INSTANCE, CONST, 0, None, start_other, 11, False))                      # 12
    body = b"".join(symbol(*s) for s in syms)
    head = struct.pack("<BI", 2, len(syms)) + struct.pack(f"<{len(syms)}I", *sorted(range(len(syms)), key=lambda i: (b"\xff" if syms[i][7] else b"") + syms[i][0].encode()))
    return head + body + struct.pack("<I", len(code)) + bytes(code)


class Parse(unittest.TestCase):
    def test_parses_symbols_and_code_boundary(self):
        data = build()
        script = datpatch.DatScript(data)
        self.assertEqual([s.name for s in script.symbols][:4], ["C_X", "C_X.A", "C_X.B", "C_X.S"])
        self.assertEqual(script.find("inst").type, INSTANCE)
        self.assertEqual(script.code_offset + len(script.code), len(data))

    def test_garbage_and_truncated_files_are_refused(self):
        for bad in (b"", b"abc", build()[:60], build() + b"extra"):
            with self.assertRaises(ZbError):
                datpatch.DatScript(bad)

    def test_assignment_patterns_are_recognised(self):
        fields, unsupported = datpatch.DatScript(build()).assignments("INST")
        self.assertEqual(sorted(fields), ["A", "B", "N", "S"])
        self.assertEqual([fields[k]["kind"] for k in ("A", "B", "N", "S")], ["int", "float", "int", "string"])
        self.assertEqual(unsupported, [])


class NewInstance(unittest.TestCase):
    FIELDS = {"A": 3, "B": -0.5, "S": "żółty", "N": 9, "UNUSED": 1}

    def made(self, base="INST", **build_args):
        data = build(**build_args)
        return data, datpatch.DatScript(datpatch.DatScript(data).with_instance("Nowa_1", base, self.FIELDS))

    def test_new_instance_has_every_field_and_old_code_is_untouched(self):
        data, script = self.made()
        old = datpatch.DatScript(data)
        fields, unsupported = script.assignments("NOWA_1")
        self.assertEqual((sorted(fields), unsupported), (sorted(self.FIELDS), []))
        self.assertEqual([fields[k]["value"] for k in ("A", "N", "UNUSED")], [3, 9, 1])
        self.assertEqual(struct.unpack("<f", struct.pack("<i", fields["B"]["value"]))[0], -0.5)
        self.assertEqual(script.string_value(fields["S"]["const"]), "żółty")
        self.assertEqual(script.code[:len(old.code)], old.code)
        for a, b in zip(old.symbols, script.symbols):
            self.assertEqual((a.name, a.type, a.flags, a.count, a.parent, a.address), (b.name, b.type, b.flags, b.count, b.parent, b.address))

    def test_sort_table_stays_sorted_and_complete(self):
        _, script = self.made()
        order = struct.unpack_from(f"<{len(script.symbols)}I", script.data, 5)
        self.assertEqual(sorted(order), list(range(len(script.symbols))))
        names = [script.symbols[i].raw_name for i in order]
        self.assertEqual(names, sorted(names))

    def test_pattern_with_a_prototype_leads_to_the_class(self):
        _, script = self.made(base="CHILD", with_prototype=True)
        self.assertEqual(script.symbols[script.find("NOWA_1").parent].name, "C_X")

    def test_refusals(self):
        script = datpatch.DatScript(build())
        for name, base, fields in (("INST", "INST", self.FIELDS), ("1x", "INST", self.FIELDS), ("ŻÓŁW", "INST", self.FIELDS), ("OK", "BRAK", self.FIELDS), ("OK", "INST", {"A": 1}),
                                   ("OK", "INST", {**self.FIELDS, "Z": 1}), ("OK", "INST", {**self.FIELDS, "A": "x"}), ("OK", "INST", {**self.FIELDS, "S": "a\nb"}), ("OK", "INST", {**self.FIELDS, "S": "漢"})):
            with self.assertRaises(ZbError):
                script.with_instance(name, base, fields)


class Patch(unittest.TestCase):
    def test_numbers_change_in_place_without_changing_size(self):
        data = build()
        out, report = datpatch.DatScript(data).patched("INST", {"a": 99, "B": -1.25})
        self.assertEqual(len(out), len(data))
        fields, _ = datpatch.DatScript(out).assignments("INST")
        self.assertEqual(fields["A"]["value"], 99)
        self.assertEqual(struct.unpack("<f", struct.pack("<i", fields["B"]["value"]))[0], -1.25)
        self.assertEqual([(c["field"], c["before"], c["after"]) for c in report["changes"]], [("A", 7, 99), ("B", 2.5, -1.25)])

    def test_only_the_operand_bytes_differ(self):
        data = build()
        out, _ = datpatch.DatScript(data).patched("INST", {"A": 99})
        diff = [i for i, (x, y) in enumerate(zip(data, out)) if x != y]
        self.assertEqual(len(diff), 1)  # 7 -> 99 różni się jednym bajtem operandu

    def test_text_changes_size_and_keeps_code_block_intact(self):
        data = build()
        script = datpatch.DatScript(data)
        out, _ = script.patched("INST", {"s": "nowy, dłuższy tekst"})
        self.assertEqual(len(out) - len(data), len("nowy, dłuższy tekst") - len("stary tekst"))
        patched = datpatch.DatScript(out)
        self.assertEqual(patched.code, script.code)
        self.assertEqual(patched.string_value(patched.assignments("INST")[0]["S"]["const"]), "nowy, dłuższy tekst")
        self.assertEqual(patched.string_value(patched.find("$2").index), "wspólny")

    def test_polish_text_roundtrips_in_windows_1250(self):
        out, _ = datpatch.DatScript(build()).patched("INST", {"S": "żółć"})
        script = datpatch.DatScript(out)
        self.assertEqual(script.string_value(script.assignments("INST")[0]["S"]["const"]), "żółć")

    def test_all_edits_together_keep_the_file_consistent(self):
        out, _ = datpatch.DatScript(build()).patched("INST", {"A": 1, "B": 2.0, "S": "x" * 300})
        self.assertEqual(datpatch.DatScript(out).assignments("INST")[0]["A"]["value"], 1)


class Refusals(unittest.TestCase):
    def refused(self, code, data=None, instance="INST", **overrides):
        with self.assertRaises(ZbError) as caught:
            datpatch.DatScript(data or build()).patched(instance, overrides)
        self.assertEqual(caught.exception.code, code)

    def test_unknown_instance_and_non_instance(self):
        self.refused("unknown_instance", instance="NIE_MA", A=1)
        self.refused("unknown_instance", instance="C_X", A=1)

    def test_field_never_assigned_is_refused_not_guessed(self):
        self.refused("field_not_assigned", UNUSED=1)
        self.refused("field_not_assigned", NIE_MA=1)

    def test_constant_shared_with_another_instance_is_refused(self):
        self.refused("shared_constant", N=9)  # SHARED_N czyta też OTHER

    def test_text_constant_used_twice_is_refused(self):
        self.refused("shared_string_constant", build(second_user_of_text=True), S="x")

    def test_prototype_instance_is_refused(self):
        self.refused("prototype_instance", build(with_prototype=True), instance="CHILD", A=1)

    def test_wrong_types_and_ranges(self):
        for field, value in (("A", "tekst"), ("A", True), ("A", 1.5), ("A", 2 ** 31), ("B", "x"), ("B", float("nan")), ("B", float("inf")),
                             ("S", 5), ("S", "a\nb"), ("S", "a\0b"), ("S", "日本語")):
            with self.subTest(field=field, value=value):
                self.refused("invalid_params", **{field: value})

    def test_empty_overrides(self):
        self.refused("invalid_params")

    def test_failed_patch_changes_nothing(self):
        data = build()
        script = datpatch.DatScript(data)
        with self.assertRaises(ZbError):
            script.patched("INST", {"A": 5, "UNUSED": 1})  # druga zmiana niemożliwa: cała odrzucona
        self.assertEqual(script.data, data)


class Compare(unittest.TestCase):
    def test_changed_fields_must_have_new_values_and_others_stay(self):
        changes = [{"field": "A", "kind": "int", "before": 1, "after": 2}]
        self.assertEqual(datpatch.compare_fields({"A": 1, "B": 3}, {"A": 2, "B": 3}, changes), ([], []))
        problems, _ = datpatch.compare_fields({"A": 1, "B": 3}, {"A": 1, "B": 3}, changes)
        self.assertEqual(problems[0]["field"], "A")
        problems, _ = datpatch.compare_fields({"A": 1, "B": 3}, {"A": 2, "B": 4}, changes)
        self.assertEqual(problems[0]["field"], "B")

    def test_field_that_copies_a_changed_one_is_a_side_effect_not_an_error(self):
        changes = [{"field": "NAME", "kind": "string", "before": "Jabłko", "after": "Gruszka"}]
        problems, effects = datpatch.compare_fields({"NAME": "Jabłko", "DESCRIPTION": "Jabłko", "TEXT": "x"}, {"NAME": "Gruszka", "DESCRIPTION": "Gruszka", "TEXT": "x"}, changes)
        self.assertEqual(problems, [])
        self.assertEqual(effects, [{"field": "DESCRIPTION", "follows": "NAME", "before": "Jabłko", "after": "Gruszka"}])
        problems, _ = datpatch.compare_fields({"NAME": "Jabłko", "TEXT": "stary"}, {"NAME": "Gruszka", "TEXT": "inny"}, changes)
        self.assertEqual([p["field"] for p in problems], ["TEXT"])

    def test_float_tolerance(self):
        changes = [{"field": "PPS", "kind": "float", "before": 1.0, "after": 99.5}]
        self.assertEqual(datpatch.compare_fields({"PPS": 1.0}, {"PPS": 99.50000001}, changes), ([], []))


if __name__ == "__main__":
    unittest.main(verbosity=1)
