"""Sterownik procesu zenbridge-offline. Używa istniejącego klienta z examples/agent/zenbridge_client.py."""
import sys

from .config import repository_root
from .errors import BackendLost, ZbError

sys.path.insert(0, str(repository_root() / "examples" / "agent"))
import zenbridge_client  # noqa: E402

# Kody nadzorcy oznaczające, że proces roboczy (a z nim sesje) przepadł.
_LOST_CODES = {"worker_crashed", "worker_timeout", "worker_unavailable"}


class OfflineBackend:
    def __init__(self, exe, timeout=600):
        self.exe = exe
        self.timeout = timeout
        self._client = None

    @property
    def running(self):
        return self._client is not None and self._client.t.p.poll() is None

    @property
    def pid(self):
        return self._client.t.p.pid if self.running else None

    def start(self):
        if self.running:
            return
        self.stop()
        if not self.exe.is_file():
            raise ZbError("offline_backend_missing",
                          "nie znaleziono zenbridge-offline; zbuduj projekt albo ustaw ZENBRIDGE_OFFLINE_EXE", {"path": str(self.exe)})
        self._client = zenbridge_client.connect("offline:" + str(self.exe), timeout=self.timeout)

    def stop(self):
        client, self._client = self._client, None
        if client is not None:
            client.t.close()

    def kill(self):
        client, self._client = self._client, None
        if client is not None:
            client.t.p.kill()
            client.t.p.wait(timeout=10)

    def call(self, command, **params):
        if not self.running:
            raise BackendLost("proces zenbridge-offline nie działa")
        try:
            return self._client.call(command, **params)
        except zenbridge_client.ZenBridgeError as e:
            if e.code in _LOST_CODES or e.stale_session:
                raise BackendLost(f"{e.code}: {e.message}")
            raise ZbError(e.code, e.message, e.details)
        except (zenbridge_client.BackendUnavailable, OSError) as e:
            self.kill()
            raise BackendLost(str(e))
