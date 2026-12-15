"""Testy regresyjne klienta ZenBridge (ZB-09): korelacja odpowiedzi z identyfikatorem zadania.

Uruchomienie: python -m unittest examples/agent/test_zenbridge_client.py
Klient rozmawia z prawdziwym podprocesem (fałszywy backend JSON Lines) zachowującym się wadliwie na życzenie.
"""
import os
import sys
import tempfile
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
