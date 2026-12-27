"""Klient ZenBridge dla eksperymentów WorldBuilder: jeden proces `stdio`, wyłącznie publiczne API programu."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class ApiError(Exception):
    def __init__(self, command, error):
        super().__init__(f"{command}: {error.get('code')}: {error.get('message')} {json.dumps(error.get('details') or {}, ensure_ascii=False)[:600]}")
        self.code = error.get("code")
        self.details = error.get("details") or {}


class ZenBridge:
    def __init__(self, work="zenbridge"):
        """work: osobny katalog danych w sandbox/. Dwa programy w jednym katalogu kasują sobie pliki sesji (E7), więc testy równoległe muszą go zmienić."""
        self.work = ROOT / "sandbox" / work
        self.exports = self.work / "exports"
        self.exports.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8", ZENBRIDGE_WORK_DIR=str(self.work))
        self.process = subprocess.Popen([sys.executable, "-m", "zenbridge", "stdio"], cwd=ROOT, env=env, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, text=True, encoding="utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def call(self, command, /, **params):
        self.process.stdin.write(json.dumps({"command": command, "params": params}) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError(f"program zakończył się podczas {command} (kod {self.process.poll()})")
        reply = json.loads(line)
        if not reply.get("ok"):
            raise ApiError(command, reply.get("error", {}))
        return reply["result"]

    def close(self):
        if self.process.poll() is None:
            try:
                self.call("shutdown")
                self.process.stdin.close()
                self.process.wait(timeout=60)
            except Exception:  # zamykanie awaryjne: gra jest przypięta do procesu programu i kończy się razem z nim
                self.process.kill()
                self.process.wait(timeout=15)
