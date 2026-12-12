"""Minimalny klient JSON Lines dla zenbridge-offline (przykład dla agentów AI). Tylko biblioteka standardowa.

    with ZenBridge("path/to/zenbridge-offline") as zb:
        ses = zb.call("open_world", path="NEWWORLD.ZEN")["session"]
        print(zb.call("world_summary", session=ses))

`call` zwraca pole `result` albo zgłasza ZenBridgeError z kodem i szczegółami błędu (np. unknown_property).
"""
import json
import queue
import subprocess
import sys
import threading

# Windows: konsola cp1252 nie koduje polskich znakow; odpowiedzi serwera sa w UTF-8.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


class ZenBridgeError(Exception):
    def __init__(self, command, error):
        super().__init__(f"{command}: {error.get('code')}: {error.get('message')}")
        self.command, self.code, self.details = command, error.get("code"), error.get("details")


class ZenBridge:
    def __init__(self, exe, timeout=300):
        self.timeout = timeout
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", bufsize=1)
        self.q = queue.Queue()
        threading.Thread(target=lambda: [self.q.put(line) for line in self.p.stdout] + [self.q.put(None)], daemon=True).start()
        self.n = 0

    def call(self, command, **params):
        self.n += 1
        self.p.stdin.write(json.dumps({"protocol": 1, "id": self.n, "command": command, "params": params}) + "\n")
        self.p.stdin.flush()
        line = self.q.get(timeout=self.timeout)
        if line is None:
            raise RuntimeError("zenbridge-offline zakonczyl prace")
        resp = json.loads(line)
        if not resp.get("ok"):
            raise ZenBridgeError(command, resp.get("error", {}))
        return resp["result"]

    def try_call(self, command, **params):
        """Jak call, ale zwraca (ok, result_or_error) zamiast zglaszac wyjatek."""
        try:
            return True, self.call(command, **params)
        except ZenBridgeError as e:
            return False, {"code": e.code, "message": str(e), "details": e.details}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        except Exception:
            self.p.kill()
