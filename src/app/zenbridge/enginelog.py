"""Dziennik silnika na żywo: niewidoczne okno udające zSpy odbiera komunikaty gry.

Bez parametru -zlog silnik po cichu pomija wszystko poza błędami krytycznymi, dlatego wadliwy świat może się wczytać bez śladu, a u kogoś innego zatrzymać grę.
Użycie: utworzyć EngineLog() przed uruchomieniem gry, a grę uruchomić z engine_backend.LOG_ARGUMENT. Okno działa tylko w Windows, LogLines wszędzie.

Pusty dziennik niczego nie dowodzi: gra mogła wystartować bez -zlog albo wysyłać wpisy do okna innego programu zSpy. Dlatego sprawność kanału potwierdza
sonda: wtyczka zgłasza błędem Fault samego silnika jednorazowy znacznik, a dziennik musi go odebrać.
"""
import ctypes
import os
import secrets
import threading
import time

PROBE = "ZB-LOG-PROBE"


class LogLines:
    """Odebrane wpisy i sondy kanału."""

    def __init__(self):
        self.lines, self.windows = [], []  # windows: okna błędu, które zamknął program
        self.probes = []  # [(znacznik, czy wrócił, powód niepowodzenia)]

    def probe(self, send, wait=3.0):
        """Wysyła przez silnik jednorazowy znacznik (send(znacznik)) i czeka, aż wróci dziennikiem jako Fault. Zwraca, czy wrócił."""
        mark, reason = f"{PROBE} {secrets.token_hex(8)}", None
        self.probes.append((mark, False, "sonda w toku"))
        try:
            send(mark.split()[1])
            deadline = time.monotonic() + wait
            while not (arrived := any(mark in line and is_problem(line) for _, line in list(self.lines))) and time.monotonic() < deadline:
                time.sleep(0.05)
            if not arrived:
                reason = "silnik wysłał znacznik, ale dziennik go nie odebrał"
        except Exception as e:  # noqa: BLE001  nieudana sonda to wynik, a nie awaria sprawdzenia
            arrived, reason = False, f"nie udało się wysłać znacznika: {e}"
        self.probes[-1] = (mark, arrived, reason)
        return arrived

    def _own(self, line):
        return any(mark in line for mark, _, _ in self.probes)

    def problems(self):
        """Komunikaty Fault i Fatal bez powtórzeń i bez własnych sond: [(treść, ile razy)]."""
        count = {}
        for _, line in list(self.lines):
            if is_problem(line) and not self._own(line):
                text = line.split("....")[0].strip()
                count[text] = count.get(text, 0) + 1
        return list(count.items())

    def context(self, before=12, after=4):
        """Wpisy wokół pierwszego wystąpienia każdego błędu, z czasem: bez nich nie wiadomo, przy jakiej czynności powstał."""
        seen, rows = set(), []
        for i, (_, line) in enumerate(self.lines):
            text = line.split("....")[0].strip()
            if is_problem(line) and not self._own(line) and text not in seen:
                seen.add(text)
                rows.append([[round(t, 3), x[:200]] for t, x in self.lines[max(0, i - before):i + after + 1]])
        return rows


def is_problem(line):
    return "Fault:" in line[:24] or "Fatal:" in line[:24]


if os.name == "nt":
    from ctypes import wintypes
    user32, kernel32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    user32.DefWindowProcA.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.DefWindowProcA.restype = ctypes.c_ssize_t
    user32.CreateWindowExA.restype = wintypes.HWND
    user32.CreateWindowExA.argtypes = [wintypes.DWORD, ctypes.c_char_p, ctypes.c_char_p, wintypes.DWORD, *[ctypes.c_int] * 4, wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p]
    user32.PostMessageA.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    kernel32.GetModuleHandleA.restype = wintypes.HMODULE

    class _Class(ctypes.Structure):
        _fields_ = [("style", wintypes.UINT), ("proc", WNDPROC), ("extra", ctypes.c_int), ("wide", ctypes.c_int), ("instance", wintypes.HINSTANCE), ("icon", wintypes.HICON),
                    ("cursor", wintypes.HANDLE), ("brush", wintypes.HBRUSH), ("menu", ctypes.c_char_p), ("name", ctypes.c_char_p)]

    class _Copy(ctypes.Structure):
        _fields_ = [("kind", ctypes.c_size_t), ("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


class EngineLog(LogLines):
    def __init__(self):
        super().__init__()
        self.on = True
        ready = threading.Event()
        threading.Thread(target=self._spy, args=(ready,), daemon=True).start()
        if not ready.wait(10) or not self.window:
            raise RuntimeError("nie udało się utworzyć okna dziennika")

    def _spy(self, ready):
        def receive(window, message, w, value):
            if message == 0x4A:  # WM_COPYDATA
                sent = ctypes.cast(value, ctypes.POINTER(_Copy)).contents
                self.lines.append((time.time(), ctypes.string_at(sent.data, sent.size).split(b"\0")[0].decode("cp1250", "replace").strip()))
                return 1
            return user32.DefWindowProcA(window, message, w, value)
        self._keep = WNDPROC(receive)
        name = f"zb_spy_{id(self)}".encode()
        self._class = _Class(0, self._keep, 0, 0, kernel32.GetModuleHandleA(None), None, None, None, None, name)
        user32.RegisterClassA(ctypes.byref(self._class))
        self.window = user32.CreateWindowExA(0, name, b"[zSpy]", 0, 0, 0, 10, 10, None, None, self._class.instance, None)
        ready.set()
        message = wintypes.MSG()
        while self.on and user32.GetMessageA(ctypes.byref(message), None, 0, 0) > 0:
            user32.DispatchMessageA(ctypes.byref(message))

    def close(self):
        self.on = False
        user32.PostMessageA(self.window, 0, 0, 0)
