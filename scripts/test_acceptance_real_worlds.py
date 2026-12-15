#!/usr/bin/env python3
"""Testy regresji dla scripts/acceptance-real-worlds.py (ZB-24). Bez silnika i bez danych gry.

Uruchomienie: python -m unittest scripts/test_acceptance_real_worlds.py
"""
import argparse
import importlib.util
import os
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("acceptance", os.path.join(HERE, "acceptance-real-worlds.py"))
acc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acc)


class FakeCli:
    """Odpowiedzi CLI podawane z góry; zapisuje parametry save_experimental."""

    def __init__(self, assets_response):
        self.assets_response = assets_response
        self.save_params = None

    def call(self, command, **params):
        if command == "open_world":
            return {"ok": True, "result": {"session": "ses_1"}}
        if command == "world_summary":
            return {"ok": True, "result": {"unknown_classes": []}}
        if command == "validate_world":
            return {"ok": True, "result": {"issues": [], "counts": {}}}
        if command == "check_world_assets":
            return self.assets_response
        if command == "save_experimental":
            self.save_params = params
            return {"ok": True, "result": {"verification": {"differences": 0}}}
        if command == "close_world":
            return {"ok": True, "result": {}}
        raise AssertionError("nieoczekiwane polecenie: " + command)


def args(**kw):
    base = dict(vdf=["Worlds.vdf"], save=False, ascii=False, format="binsafe", out_dir="unused")
    base.update(kw)
    return argparse.Namespace(**base)


class AssetsCheck(unittest.TestCase):
    def test_command_success_with_missing_visuals_is_not_a_pass(self):
        # ZB-24: wcześniej ok komendy wystarczało; tu brakuje 418 plików.
        a = {"ok": True, "result": {"found": 26, "missing": 418, "unknown_extension": 0}}
        c = acc.assets_check(a)
        self.assertFalse(c["ok"])
        self.assertEqual(c["missing"], 418)

    def test_unknown_extension_is_not_a_pass(self):
        a = {"ok": True, "result": {"found": 10, "missing": 0, "unknown_extension": 2}}
        self.assertFalse(acc.assets_check(a)["ok"])

    def test_all_found_is_a_pass(self):
        a = {"ok": True, "result": {"found": 444, "missing": 0, "unknown_extension": 0}}
        self.assertTrue(acc.assets_check(a)["ok"])

    def test_failed_command_is_not_a_pass(self):
        a = {"ok": False, "error": {"code": "catalog_empty", "message": "najpierw zamontuj zasoby"}}
        c = acc.assets_check(a)
        self.assertFalse(c["ok"])
        self.assertEqual(c["result"]["code"], "catalog_empty")


class RunWorldAssets(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.world = os.path.join(self.tmp.name, "W.ZEN")
        with open(self.world, "wb") as f:
            f.write(b"fake world bytes")

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_assets_make_the_world_fail(self):
        cli = FakeCli({"ok": True, "result": {"found": 1, "missing": 3, "unknown_extension": 0}})
        r = acc.run_world(cli, self.world, args())
        self.assertFalse(r["ok"])
        self.assertFalse(r["checks"]["assets"]["ok"])

    def test_complete_assets_keep_the_world_passing(self):
        cli = FakeCli({"ok": True, "result": {"found": 4, "missing": 0, "unknown_extension": 0}})
        r = acc.run_world(cli, self.world, args())
        self.assertTrue(r["ok"])


class SaveFormat(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.world = os.path.join(self.tmp.name, "W.ZEN")
        with open(self.world, "wb") as f:
            f.write(b"fake world bytes")

    def tearDown(self):
        self.tmp.cleanup()

    def test_default_save_uses_binsafe_like_the_cli(self):
        cli = FakeCli({"ok": True, "result": {"found": 0, "missing": 0, "unknown_extension": 0}})
        acc.run_world(cli, self.world, args(save=True, out_dir=self.tmp.name))
        self.assertEqual(cli.save_params["format"], "binsafe")

    def test_ascii_flag_still_selects_ascii(self):
        cli = FakeCli({"ok": True, "result": {"found": 0, "missing": 0, "unknown_extension": 0}})
        acc.run_world(cli, self.world, args(save=True, out_dir=self.tmp.name, ascii=True))
        self.assertEqual(cli.save_params["format"], "ascii")


if __name__ == "__main__":
    unittest.main()
