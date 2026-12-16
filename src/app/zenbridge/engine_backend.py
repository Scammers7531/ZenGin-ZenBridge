"""Sterownik oryginalnego silnika Gothic II z wtyczką ZenBridgeNative.dll.

Uruchamia grę z kopii testowej w oknie (-zwindow), otwiera w niej świat podglądu bez restartu, steruje kamerą i pobiera
klatki. Gra jest przypięta do obiektu zadania Windows, więc kończy się razem z programem, także po jego awarii.
"""
import ctypes
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

from .binding import parse_dump
from .errors import EngineLost, ZbError
from .imaging import tga_to_png
from .offline_backend import zenbridge_client

LIVE_WORLD = "ZB_LIVE.ZEN"
_SHOT_NAME = "zenbridge-app.tga"


def _kill_on_close_job(process):
    """Windows: obiekt zadania z KILL_ON_JOB_CLOSE. Zwraca uchwyt, który musi żyć tak długo jak program."""
    if os.name != "nt":
        return None
    import ctypes.wintypes as wt

    class Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wt.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wt.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wt.DWORD), ("SchedulingClass", wt.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", ctypes.c_uint64 * 6),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = wt.HANDLE
    k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wt.LPCWSTR]
    k32.SetInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD]
    k32.AssignProcessToJobObject.argtypes = [wt.HANDLE, wt.HANDLE]
    job = k32.CreateJobObjectW(None, None)
    if not job:
        return None
    info = Extended()
    info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
        return None
    if not k32.AssignProcessToJobObject(job, int(process._handle)):
        return None
    return job


def _close_modal_dialogs(pid):
    """Zamyka okna dialogowe (#32770) procesu gry; bez tego okno błędu silnika zatrzymuje automatyzację."""
    if os.name != "nt":
        return 0
    import ctypes.wintypes as wt
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def visit(hwnd, _):
        owner = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            name = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(hwnd, name, 64)
            if name.value == "#32770":
                found.append(hwnd)
        return True

    user32.EnumWindows(visit, 0)
    for hwnd in found:
        user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
    return len(found)


class EngineBackend:
    def __init__(self, game_dir, plugin_dll, original_game_dir, start_timeout=180, command_timeout=240):
        self.game_dir = Path(game_dir)
        self.system = self.game_dir / "System"
        self.plugin_dll = Path(plugin_dll)
        self.original_game_dir = Path(original_game_dir)
        self.start_timeout = start_timeout
        self.command_timeout = command_timeout
        self._process = None
        self._job = None
        self._stop_watcher = None
        self._world_loaded = False
        self.dialogs_closed = 0
        self.starts = 0

    @property
    def running(self):
        return self._process is not None and self._process.poll() is None

    @property
    def pid(self):
        return self._process.pid if self.running else None

    def _check_installation(self):
        if os.name != "nt":
            raise ZbError("engine_unsupported", "podgląd w silniku wymaga Windows")
        resolved = self.game_dir.resolve()
        original = self.original_game_dir.resolve()
        if resolved == original or original in resolved.parents:
            raise ZbError("engine_refused", "silnika nie wolno uruchamiać z oryginalnej instalacji; wskaż kopię testową", {"game_dir": str(resolved)})
        if not (self.system / "Gothic2.exe").is_file():
            raise ZbError("engine_missing", "nie znaleziono System/Gothic2.exe w kopii testowej; ustaw ZENBRIDGE_GAME_DIR", {"game_dir": str(resolved)})

    def _install_plugin(self):
        target = self.system / "Autorun" / "ZenBridgeNative.dll"
        if self.plugin_dll.is_file():
            if not target.is_file() or target.read_bytes() != self.plugin_dll.read_bytes():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(self.plugin_dll, target)
        elif not target.is_file():
            raise ZbError("plugin_missing", "nie znaleziono ZenBridgeNative.dll; zbuduj wtyczkę albo ustaw ZENBRIDGE_PLUGIN_DLL", {"path": str(self.plugin_dll)})

    def _remove(self, path):
        try:
            os.remove(path)
        except FileNotFoundError:
            pass

    def start(self):
        if self.running:
            return
        self.stop()
        self._check_installation()
        self._install_plugin()
        for name in ("zenbridge-command.txt", "zenbridge-response.json"):
            self._remove(self.system / name)
        self._process = subprocess.Popen([str(self.system / "Gothic2.exe"), "-zwindow"], cwd=str(self.system))
        self._job = _kill_on_close_job(self._process)
        self.starts += 1
        self._world_loaded = False
        self._stop_watcher = threading.Event()
        threading.Thread(target=self._watch_dialogs, args=(self._process, self._stop_watcher), daemon=True).start()
        deadline = time.time() + self.start_timeout
        while time.time() < deadline:
            if self._process.poll() is not None:
                code = self._process.returncode
                self.stop()
                raise EngineLost(f"gra zakończyła działanie podczas uruchamiania (kod {code})")
            try:
                with zenbridge_client.connect("native:" + str(self.system), timeout=10) as zb:
                    zb.call("ping")
                return
            except zenbridge_client.BackendUnavailable:
                self._remove(self.system / "zenbridge-command.txt")
                time.sleep(1)
            except zenbridge_client.ZenBridgeError:
                time.sleep(1)
        self.stop()
        raise EngineLost(f"wtyczka nie odpowiedziała w ciągu {self.start_timeout} s od uruchomienia gry")

    def _watch_dialogs(self, process, stop):
        while not stop.wait(1.0):
            if process.poll() is not None:
                return
            self.dialogs_closed += _close_modal_dialogs(process.pid)

    def stop(self):
        process, self._process = self._process, None
        if self._stop_watcher is not None:
            self._stop_watcher.set()
            self._stop_watcher = None
        if process is not None:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=15)
            for name in ("zenbridge-command.txt", "zenbridge-response.json"):
                self._remove(self.system / name)
            self._remove(self.game_dir / "_work" / "Data" / "Worlds" / LIVE_WORLD)
            self._remove(self.system / "zenbridge-shots" / _SHOT_NAME)
        self._job = None
        self._world_loaded = False

    def _call(self, command, **params):
        if not self.running:
            raise EngineLost("proces gry nie działa")
        deadline = time.time() + self.command_timeout
        box = {}

        def work():
            try:
                with zenbridge_client.connect("native:" + str(self.system), timeout=self.command_timeout) as zb:
                    box["result"] = zb.call(command, **params)
            except Exception as e:  # przekazywane do wątku wywołującego
                box["error"] = e

        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        while thread.is_alive():
            thread.join(0.2)
            if thread.is_alive() and (self._process is None or self._process.poll() is not None):
                self.stop()
                raise EngineLost(f"gra zakończyła działanie podczas polecenia {command}")
            if time.time() > deadline + 5:
                break
        error = box.get("error")
        if error is None and "result" in box:
            return box["result"]
        if isinstance(error, zenbridge_client.ZenBridgeError):
            raise ZbError("engine_" + error.code, f"silnik odrzucił polecenie {command}: {error.message}")
        self.stop()
        raise EngineLost(f"brak odpowiedzi wtyczki na polecenie {command}: {error}")

    def open_world(self, zen_path):
        """Wczytuje plik jako świat podglądu. Plik jest przenoszony do katalogu światów kopii testowej."""
        self.start()
        target = self.game_dir / "_work" / "Data" / "Worlds" / LIVE_WORLD
        target.parent.mkdir(parents=True, exist_ok=True)
        self._remove(target)
        shutil.move(str(zen_path), str(target))
        first = not self._world_loaded
        result = self._call("open", name=LIVE_WORLD)
        loaded = str(result.get("loaded_world", "")).upper()
        if loaded != LIVE_WORLD[:-4]:
            raise ZbError("engine_open_failed", "silnik nie wczytał świata podglądu", {"loaded_world": loaded})
        if first:
            self._call("suppress_menu", mode="on")
            self._call("screen_clear")
        self._call("cam_own")
        self._call("freeze_world", mode="on")
        self._world_loaded = True

    def _require_world(self):
        if not self.running or not self._world_loaded:
            raise EngineLost("w silniku nie jest wczytany żaden świat podglądu")

    def set_camera(self, position, target):
        self._require_world()
        values = [round(float(v), 2) for v in (*position, *target)]
        self._call("cam_look", args=values)

    def screenshot(self):
        self._require_world()
        self._call("shot", file=_SHOT_NAME)
        return tga_to_png((self.system / "zenbridge-shots" / _SHOT_NAME).read_bytes())

    def pick(self, x, y):
        self._require_world()
        return self._call("pick", args=[int(x), int(y), 100000])

    def vob_dump(self):
        self._require_world()
        self._call("vob_dump")
        path = self.system / "zenbridge-vobdump.tsv"
        data = path.read_bytes()
        self._remove(path)
        return parse_dump(data)

    def waypoint_info(self, name):
        self._require_world()
        return self._call("waypoint_info", name=name)
