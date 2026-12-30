"""Wspolny klient ZenBridge dla backendu offline i (w przyszlosci) natywnego. Tylko biblioteka standardowa.

    from zenbridge_client import connect
    with connect("offline:/sciezka/zenbridge-offline") as zb:
        print(zb.info()["backend"])
        ses = zb.call("open_world", path="NEWWORLD.ZEN")["session"]
        print(zb.call("world_summary", session=ses))

Adresy:
  offline:<plik wykonywalny>     proces zenbridge-offline (JSON Lines na stdin/stdout)
  native:<katalog System>        protokol wtyczki ZenBridgeNative.dll: jedna linia tekstu w zenbridge-command.txt,
                                 odpowiedz JSON w zenbridge-response.json (bez `id`; jedno zadanie naraz).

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


def remove_file(path, attempts=100, delay=0.02):
    """os.remove z ponowieniem jak w replace_file; brak pliku to nie błąd."""
    for i in range(attempts):
        try:
            os.remove(path)
            return
        except FileNotFoundError:
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(delay)


class TextFileTransport:
    """Protokol wtyczki natywnej (ZenBridgeNative.dll), zgodny z jej kodem (ZB-18).

    Zadanie: jedna linia tekstu (np. "save_world NAZWA.ZEN"), zapisana atomowo do System\\zenbridge-command.txt.
    Silnik czyta ja co ok. 200 ms, kasuje i wykonuje na watku silnika (do 255 bajtow).
    Odpowiedz: JSON w System\\zenbridge-response.json. Nie ma w niej `id`, wiec odpowiedz jest przypisywana do
    zadania przez to, ze poprzednia odpowiedz jest kasowana przed wyslaniem, a zadanie idzie wylacznie po
    odebraniu poprzedniego. Po przekroczeniu czasu wynik jest nieznany: kanal sie blokuje (jak przy stdio, ZB-09).
    """

    MAX_COMMAND_BYTES = 250

    def __init__(self, directory, timeout, poll=0.05):
        self.cmd = os.path.join(directory, "zenbridge-command.txt")
        self.resp = os.path.join(directory, "zenbridge-response.json")
        self.timeout, self.poll = timeout, poll
        self.desynced = False

    @staticmethod
    def _to_text(command, params):
        parts = [command]
        for value in params.values():
            if value is None:
                continue
            if isinstance(value, (list, tuple)):
                parts.extend(str(x) for x in value)
            else:
                parts.append(str(value))
        return " ".join(parts)

    def request(self, req):
        if self.desynced:
            raise BackendUnavailable("kanal natywny jest zablokowany po wczesniejszym przekroczeniu czasu; "
                                     "wynik tamtego zadania nie jest znany, odczytaj stan przed kolejna zmiana")
        text = self._to_text(req["command"], req["params"])
        if len(text.encode("utf-8")) > self.MAX_COMMAND_BYTES:
            raise ValueError("polecenie dluzsze niz %d bajtow (limit wtyczki)" % self.MAX_COMMAND_BYTES)
        if os.path.exists(self.cmd):
            raise BackendUnavailable("poprzednie zadanie nie zostalo jeszcze odebrane przez silnik")
        remove_file(self.resp)  # stara odpowiedz nie moze zostac wzieta za nowa
        tmp = self.cmd + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        replace_file(tmp, self.cmd)
        deadline = time.time() + self.timeout
        while time.time() < deadline:
            try:
                with open(self.resp, encoding="utf-8") as f:
                    resp = json.load(f)
                # Kształt jak w stdio: ok / result / error; pola płaskie z DLL trafiają do result.
                ok = bool(resp.get("ok"))
                if ok:
                    result = {k: v for k, v in resp.items() if k not in ("ok", "command")}
                    return {"ok": True, "id": req["id"], "result": result}
                return {"ok": False, "id": req["id"], "error": resp.get("error", "unknown")}
            except (OSError, ValueError):
                pass  # brak pliku albo zapis w toku
            time.sleep(self.poll)
        self.desynced = True
        raise BackendUnavailable("przekroczono czas odpowiedzi wtyczki natywnej; wynik nieznany")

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
        return ZenBridge(TextFileTransport(target, timeout))
    raise ValueError("adres: offline:<exe> albo native:<katalog>")
