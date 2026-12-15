"""Wspolny klient ZenBridge dla backendu offline i (w przyszlosci) natywnego. Tylko biblioteka standardowa.

    from zenbridge_client import connect
    with connect("offline:/sciezka/zenbridge-offline") as zb:
        print(zb.info()["backend"])
        ses = zb.call("open_world", path="NEWWORLD.ZEN")["session"]
        print(zb.call("world_summary", session=ses))

Adresy:
  offline:<plik wykonywalny>     proces zenbridge-offline (JSON Lines na stdin/stdout)
  native:<katalog System>        TRANSPORT PLIKOWY (PROPOZYCJA, niezweryfikowana na prawdziwym backendzie natywnym):
                                 zenbridge-command.json (zadanie) i zenbridge-response.json (odpowiedz z tym samym `id`).
                                 Obecny prototyp wtyczki natywnej uzywa jeszcze starszego formatu tekstowego.

Ta sama klasa obsluguje oba backendy; `info()` i `require()` wykrywaja mozliwosci zamiast je zgadywac.
"""
import json
import os
import queue
import subprocess
import sys
import threading
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


class ZenBridgeError(Exception):
    def __init__(self, command, error):
        error = _normalize_error(error)
        super().__init__(f"{command}: {error['code']}: {error['message']}")
        self.command, self.code, self.message, self.details = command, error["code"], error["message"], error["details"]

    @property
    def stale_session(self):
        """True, gdy identyfikator sesji pochodzi z utraconego procesu (restart procesu roboczego)."""
        return bool(self.details.get("stale_session")) if isinstance(self.details, dict) else False


class BackendUnavailable(Exception):
    """Backend nie odpowiada (zakonczyl prace, przekroczono czas)."""


def _normalize_error(error):
    # Starszy prototyp natywny zwraca "error": "tekst"; kontrakt wymaga {code, message, details}.
    if isinstance(error, str):
        return {"code": error, "message": error, "details": {}}
    if not isinstance(error, dict):
        return {"code": "unknown", "message": str(error), "details": {}}
    return {"code": error.get("code", "unknown"), "message": error.get("message", ""), "details": error.get("details", {})}


class StdioTransport:
    """Kanal JSON Lines do procesu. Kazda odpowiedz musi miec identyfikator wysylanego zadania (ZB-09).

    Po przekroczeniu czasu albo odpowiedzi o obcym identyfikatorze nie wiadomo, do ktorego wywolania nalezy
    kolejna linia. Kanal wtedy przechodzi w stan niezsynchronizowany i odmawia dalszych zadan; wynik ostatniego
    wywolania jest nieznany, wiec mutacji nie wolno powtarzac bez odczytu stanu.
    """

    def __init__(self, exe, timeout, argv=None):
        self.timeout = timeout
        self.desynced = False
        self.p = subprocess.Popen(argv or [exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
                                  errors="replace", bufsize=1)
        self.q = queue.Queue()
        threading.Thread(target=lambda: [self.q.put(line) for line in self.p.stdout] + [self.q.put(None)], daemon=True).start()

    def request(self, req):
        if self.desynced:
            raise BackendUnavailable("kanal jest niezsynchronizowany po wczesniejszym przekroczeniu czasu; "
                                     "zamknij polaczenie i otworz ponownie, potem odczytaj stan")
        self.p.stdin.write(json.dumps(req) + "\n")
        self.p.stdin.flush()
        try:
            line = self.q.get(timeout=self.timeout)
        except queue.Empty:
            self.desynced = True
            raise BackendUnavailable("przekroczono czas odpowiedzi backendu offline; wynik nieznany, nie ponawiaj mutacji bez odczytu stanu")
        if line is None:
            self.desynced = True
            raise BackendUnavailable("zenbridge-offline zakonczyl prace")
        try:
            resp = json.loads(line)
        except ValueError:
            self.desynced = True
            raise BackendUnavailable("odpowiedz backendu nie jest poprawnym JSON; kanal zablokowany")
        if not isinstance(resp, dict) or resp.get("id") != req["id"]:
            # Spozniona albo obca odpowiedz (takze bez identyfikatora): nie wolno jej przypisac do tego wywolania.
            self.desynced = True
            raise BackendUnavailable("odpowiedz o identyfikatorze %r zamiast %r; kanal zablokowany" % (
                resp.get("id") if isinstance(resp, dict) else None, req["id"]))
        return resp

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        except Exception:
            self.p.kill()


def replace_file(src, dst, attempts=100, delay=0.02):
    """os.replace z ponowieniem: w Windows zwraca WinError 5, gdy inny proces ma `dst` otwarty do odczytu.
    Ponawiamy krótko; po wyczerpaniu prób błąd jest zgłaszany bez zmian."""
    for i in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(delay)


class FileTransport:
    """Transport plikowy: zadanie zapisywane atomowo (rename), odpowiedz czytana, gdy ma to samo `id`."""

    def __init__(self, directory, timeout, poll=0.05):
        self.cmd = os.path.join(directory, "zenbridge-command.json")
        self.resp = os.path.join(directory, "zenbridge-response.json")
        self.timeout, self.poll = timeout, poll

    def request(self, req):
        tmp = self.cmd + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(req, f)
        replace_file(tmp, self.cmd)
        deadline = time.time() + self.timeout
        while time.time() < deadline:
            try:
                with open(self.resp, encoding="utf-8") as f:
                    resp = json.load(f)
                if resp.get("id") == req["id"]:
                    return resp
            except (OSError, ValueError):
                pass  # brak pliku albo zapis w toku
            time.sleep(self.poll)
        raise BackendUnavailable("przekroczono czas odpowiedzi backendu natywnego")

    def close(self):
        pass


class ZenBridge:
    def __init__(self, transport):
        self.t, self.n, self._info = transport, 0, None

    def call(self, command, **params):
        """Zwraca `result` albo zglasza ZenBridgeError (kod, komunikat, szczegoly)."""
        self.n += 1
        resp = self.t.request({"protocol": 1, "id": self.n, "command": command, "params": params})
        if not resp.get("ok"):
            raise ZenBridgeError(command, resp.get("error"))
        return resp["result"]

    def try_call(self, command, **params):
        try:
            return True, self.call(command, **params)
        except ZenBridgeError as e:
            return False, {"code": e.code, "message": e.message, "details": e.details}

    def info(self):
        if self._info is None:
            self._info = self.call("backend_info")
        return self._info

    def supports(self, command):
        return command in self.info().get("features", {})

    def require(self, *commands):
        """Zglasza wyjatek z lista brakujacych polecen (zamiast odkrywac brak w polowie pracy)."""
        missing = [c for c in commands if not self.supports(c)]
        if missing:
            raise ZenBridgeError("require", {"code": "unsupported_by_backend", "message": "backend nie obsluguje: " + ", ".join(missing),
                                             "details": {"missing": missing, "backend": self.info().get("backend")}})

    def with_session(self, path, **open_params):
        """Otwiera swiat i zwraca (id sesji); przy utracie sesji (restart) wywolujacy moze wywolac to ponownie."""
        return self.call("open_world", path=path, **open_params)["session"]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.t.close()


def connect(address, timeout=300):
    kind, _, target = address.partition(":")
    if kind == "offline" or (kind not in ("native",) and os.path.isfile(address)):
        return ZenBridge(StdioTransport(target if kind == "offline" else address, timeout))
    if kind == "native":
        return ZenBridge(FileTransport(target, timeout))
    raise ValueError("adres: offline:<exe> albo native:<katalog>")
