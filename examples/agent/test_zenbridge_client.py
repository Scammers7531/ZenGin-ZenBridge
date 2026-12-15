"""Testy regresyjne klienta ZenBridge (ZB-09): korelacja odpowiedzi z identyfikatorem zadania.

Uruchomienie: python -m unittest examples/agent/test_zenbridge_client.py
Klient rozmawia z prawdziwym podprocesem (fałszywy backend JSON Lines) zachowującym się wadliwie na życzenie.
"""
import json
import os
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zenbridge_client as zc  # noqa: E402

FAKE_BACKEND = r'''
import json, sys, time
mode = sys.argv[1]
n = 0
for line in sys.stdin:
    req = json.loads(line)
    n += 1
    if mode == "echo":
        out = {"ok": True, "id": req["id"], "result": {"n": n}}
    elif mode == "slow_first" and n == 1:
        time.sleep(1.5)  # odpowiedz po przekroczeniu limitu klienta
        out = {"ok": True, "id": req["id"], "result": {"late": True}}
    elif mode == "slow_first":
        out = {"ok": True, "id": req["id"], "result": {"n": n}}
    elif mode == "error_no_id":
        out = {"ok": False, "error": {"code": "invalid_params", "message": "x", "details": {}}}
    else:
        out = {"ok": True, "id": req["id"], "result": {}}
    sys.stdout.write(json.dumps(out) + "\n")
    sys.stdout.flush()
'''


class ClientCorrelation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.backend = os.path.join(self.tmp.name, "fake_backend.py")
        with open(self.backend, "w", encoding="utf-8") as f:
            f.write(FAKE_BACKEND)

    def tearDown(self):
        self.tmp.cleanup()

    def client(self, mode, timeout):
        transport = zc.StdioTransport(None, timeout, argv=[sys.executable, self.backend, mode])
        return zc.ZenBridge(transport)

    def test_matching_responses_are_returned_in_order(self):
        with self.client("echo", timeout=5) as zb:
            self.assertEqual(zb.call("ping")["n"], 1)
            self.assertEqual(zb.call("ping")["n"], 2)

    def test_late_first_response_is_never_given_to_a_later_call(self):
        with self.client("slow_first", timeout=0.5) as zb:
            with self.assertRaises(zc.BackendUnavailable):
                zb.call("open_world", path="A.ZEN")
            # Kanal jest zablokowany: spozniona odpowiedz {"late": true} nie trafia do kolejnego wywolania.
            with self.assertRaises(zc.BackendUnavailable):
                zb.call("backend_info")
            self.assertTrue(zb.t.desynced)

    def test_error_without_identifier_is_not_accepted_as_an_answer(self):
        with self.client("error_no_id", timeout=5) as zb:
            with self.assertRaises(zc.BackendUnavailable):
                zb.call("open_world", path="A.ZEN")
            self.assertTrue(zb.t.desynced)


class FakePlugin(threading.Thread):
    """Zachowuje sie jak ZenBridgeNative.dll: czyta jedna linie z zenbridge-command.txt, kasuje ja i pisze JSON."""

    def __init__(self, directory):
        super().__init__(daemon=True)
        self.dir = directory
        self.cmd = os.path.join(directory, "zenbridge-command.txt")
        self.resp = os.path.join(directory, "zenbridge-response.json")
        self.stop_flag = threading.Event()
        self.seen = []

    def run(self):
        while not self.stop_flag.is_set():
            if os.path.exists(self.cmd):
                with open(self.cmd, encoding="utf-8") as f:
                    line = f.read().strip()
                os.remove(self.cmd)
                self.seen.append(line)
                name = line.split(" ")[0]
                if name == "slow":
                    time.sleep(1.0)  # odpowiedz po limicie klienta
                if name == "bad":
                    out = {"ok": False, "command": "bad", "error": "bad_name"}
                else:
                    out = {"ok": True, "command": name, "engine_thread": True, "echo": line}
                tmp = self.resp + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(out, f)
                os.replace(tmp, self.resp)
            time.sleep(0.02)

    def stop(self):
        self.stop_flag.set()


class NativeTextProtocol(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.plugin = FakePlugin(self.tmp.name)
        self.plugin.start()

    def tearDown(self):
        self.plugin.stop()
        self.plugin.join(timeout=5)
        self.tmp.cleanup()

    def test_text_command_roundtrip_and_params_become_arguments(self):
        zb = zc.connect("native:" + self.tmp.name, timeout=3)
        self.assertTrue(zb.call("ping")["engine_thread"])
        zb.call("save_world_compiled", name="X.ZEN", flags=[0, 1])
        self.assertEqual(self.plugin.seen[-1], "save_world_compiled X.ZEN 0 1")

    def test_plugin_error_is_reported_with_its_code(self):
        zb = zc.connect("native:" + self.tmp.name, timeout=3)
        with self.assertRaises(zc.ZenBridgeError) as ctx:
            zb.call("bad")
        self.assertEqual(ctx.exception.code, "bad_name")

    def test_late_answer_blocks_the_channel(self):
        zb = zc.connect("native:" + self.tmp.name, timeout=0.5)
        with self.assertRaises(zc.BackendUnavailable):
            zb.call("slow")
        with self.assertRaises(zc.BackendUnavailable):
            zb.call("ping")  # bez ponownego wyslania: kanal zablokowany

    def test_too_long_command_is_refused_before_it_reaches_the_plugin(self):
        zb = zc.connect("native:" + self.tmp.name, timeout=3)
        with self.assertRaises(ValueError):
            zb.call("open", path="x" * 300)
        self.assertNotIn("open", " ".join(self.plugin.seen))


if __name__ == "__main__":
    unittest.main(verbosity=2)
