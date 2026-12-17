"""Klient programu ZenBridge (`zenbridge.cmd stdio`) dla agentów pisanych w Pythonie. Tylko biblioteka standardowa.

To jest interfejs, którego używa agent: JEDEN proces na całą sesję (otwarty świat i podgląd żyją w procesie), polecenia JSON po jednym
w wierszu. Inny niż zb_client.py, który rozmawia bezpośrednio z silnikiem offline (`zenbridge-offline`).

    from zenbridge_app_client import ZenBridge
    with ZenBridge() as zb:
        zb.call("open_world", path="worlds/NEWWORLD.ZEN")
        print(zb.call("world_summary"))
"""
import json
import os
import subprocess
import sys
from pathlib import Path


class ZenBridgeError(Exception):
    def __init__(self, command, error):
        self.command = command
        self.code = error.get("code")
        self.details = error.get("details", {})
        super().__init__(f"{command}: {self.code}: {error.get('message')}")


class ZenBridge:
    def __init__(self, root=None):
        """root: folder ZenBridge (z zenbridge.cmd). Domyślnie folder nadrzędny katalogu examples."""
        self.root = Path(root) if root else Path(__file__).resolve().parents[2]
        launcher = self.root / "zenbridge.cmd"
        if not launcher.is_file():
            raise FileNotFoundError(f"brak {launcher}")
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        self.process = subprocess.Popen([str(launcher), "stdio"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                        encoding="utf-8", cwd=str(self.root), env=env)

    def call(self, command, **params):
        """Wykonuje polecenie i zwraca result; przy {"ok": false} zgłasza ZenBridgeError z kodem i szczegółami."""
        if self.process.poll() is not None:
            raise RuntimeError("proces ZenBridge już nie działa")
        self.process.stdin.write(json.dumps({"command": command, "params": params}, ensure_ascii=False) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError("proces ZenBridge zakończył się w trakcie polecenia " + command)
        response = json.loads(line)
        if not response.get("ok"):
            raise ZenBridgeError(command, response.get("error", {}))
        return response["result"]

    def close(self):
        if self.process.poll() is None:
            try:
                self.call("shutdown")
            except (ZenBridgeError, RuntimeError, BrokenPipeError, OSError):
                pass
            try:
                self.process.wait(30)
            except subprocess.TimeoutExpired:
                self.process.kill()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


if __name__ == "__main__":
    world = sys.argv[1] if len(sys.argv) > 1 else "worlds/OLDWORLD.ZEN"
    with ZenBridge() as zb:
        info = zb.call("open_world", path=world)
        print("świat:", info["objects"], "obiektów,", info["waypoints"], "punktów WayNet")
        near = zb.call("find_near", center=[0, 0, 0], radius=5000, limit=5)
        print("najbliższe obiekty:", [o["id"] for o in near.get("objects", [])])
        added = zb.call("add_object", type="zCVob", name="PRZYKLAD_VOB", position=[0, 0, 0])
        print("dodano", added["id"], "- dziennik:", [(e["command"], e["revision"]) for e in zb.call("history_log", limit=3)["entries"]])
        zb.call("undo")
        print("cofnięto; niczego nie zapisano")
