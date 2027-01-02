"""Sterownik oryginalnego silnika Gothic II z wtyczką ZenBridgeNative.dll.

Uruchamia grę z kopii testowej w oknie (-zwindow), otwiera w niej świat podglądu bez restartu, steruje kamerą i pobiera
klatki. Gra jest przypięta do obiektu zadania Windows, więc kończy się razem z programem, także po jego awarii.
"""
import ctypes
import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from .binding import parse_dump
from .errors import EngineLost, ZbError
from .imaging import bgra_to_tga, tga_to_bgra, tga_to_png
from .spatial import Camera
from .offline_backend import zenbridge_client

# Dwie nazwy używane na zmianę: silnik potrafi trzymać otwarty plik wczytanego świata, więc nowy nigdy go nie nadpisuje.
# Cztery sloty: silnik potrafi jeszcze trzymać plik świata sprzed dwóch wczytań (duży świat), więc kolejny podgląd idzie do wolnego slotu.
LIVE_WORLDS = ("ZB_LIVE.ZEN", "ZB_LIVE2.ZEN", "ZB_LIVE3.ZEN", "ZB_LIVE4.ZEN")
_SHOT_NAME = "zenbridge-app.tga"
# Pliki wymiany z kompilatorem silnika w kopii testowej; powstają na czas jednej kompilacji.
_COMPILE_MESH = "ZB_COMPILE.3DS"
_COMPILE_MATERIALS = "ZENBRIDGE_MATERIALS.TXT"
_COMPILE_OUTPUT = "ZB_COMPILED.ZEN"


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


def _job_terminate_and_wait(job, timeout=30.0):
    """Windows: kończy wszystkie procesy zadania gry (także potomne) i czeka, aż zadanie jest puste.

    Zwraca liczbę procesów, które nadal działają po upływie czasu. Bez tego potomek gry mógł przepisać Gothic.ini
    już po jego przywróceniu.
    """
    if os.name != "nt" or not job:
        return 0
    import ctypes.wintypes as wt

    class Accounting(ctypes.Structure):
        _fields_ = [("TotalUserTime", ctypes.c_int64), ("TotalKernelTime", ctypes.c_int64),
                    ("ThisPeriodTotalUserTime", ctypes.c_int64), ("ThisPeriodTotalKernelTime", ctypes.c_int64),
                    ("TotalPageFaultCount", wt.DWORD), ("TotalProcesses", wt.DWORD),
                    ("ActiveProcesses", wt.DWORD), ("TotalTerminatedProcesses", wt.DWORD)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.TerminateJobObject.argtypes = [wt.HANDLE, wt.UINT]
    k32.QueryInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p]
    k32.TerminateJobObject(job, 1)
    deadline = time.time() + timeout
    while True:
        acc = Accounting()
        ok = k32.QueryInformationJobObject(job, 1, ctypes.byref(acc), ctypes.sizeof(acc), None)  # JobObjectBasicAccountingInformation
        active = acc.ActiveProcesses if ok else 0
        if active == 0 or time.time() > deadline:
            return active
        time.sleep(0.2)


def _close_job(job):
    if os.name == "nt" and job:
        import ctypes.wintypes as wt
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CloseHandle.argtypes = [wt.HANDLE]
        k32.CloseHandle(job)


def _close_modal_dialogs(pid):
    """Zamyka okna dialogowe (#32770) procesu gry, bo okno błędu silnika zatrzymuje automatyzację. Zwraca ich treść: błąd nie może zniknąć bez śladu."""
    if os.name != "nt":
        return []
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

    def text(hwnd):
        buffer = ctypes.create_unicode_buffer(2048)
        user32.GetWindowTextW(hwnd, buffer, 2048)
        return " ".join(buffer.value.split())
    user32.EnumWindows(visit, 0)
    texts = []
    for hwnd in found:
        parts = []
        inner = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(lambda child, _: parts.append(text(child)) or True)  # noqa: B023
        user32.EnumChildWindows(hwnd, inner, 0)
        texts.append(": ".join(p for p in (text(hwnd), " ".join(q for q in parts if q and q != "OK")) if p))
        user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
    return texts


LOG_ARGUMENT = "-zlog:0,s"  # dziennik silnika do zSpy; poziom 0 wystarcza na Fault i Fatal, a nie zalewa kanału tysiącami wpisów
DIALOG_LIMIT = 10  # tyle okien błędu zamyka sprawdzenie świata z dziennikiem, zanim uzna go za niewczytany


class EngineBackend:
    # Gra jest 32-bitowa. Po poprawkach wtyczki NEWWORLD zajmuje ok. 360 MB i nie rośnie przy podmianach świata; limit chroni przed wyciekami,
    # których nie znamy (np. pluginy moda), zanim zabraknie pamięci w środku kompilacji.
    MEMORY_LIMIT_MB = 1200

    def __init__(self, game_dir, plugin_dll, original_game_dir, start_timeout=180, command_timeout=240, memory_limit_mb=MEMORY_LIMIT_MB):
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
        # Sloty podglądu: aktywny to plik, który silnik potwierdził jako wczytany; docelowy (niepotwierdzony) to plik,
        # który właśnie przekazujemy silnikowi. Do potwierdzenia obu trzeba chronić przed usunięciem.
        self._active_slot = None
        self._unconfirmed_slots = set()
        self._menu_ready = False
        self.dialogs_closed = 0
        self.dialogs = {}  # treść zamkniętego okna gry -> ile razy, od ostatniego wczytania świata
        self._audit = None  # EngineLog na czas jednego uruchomienia gry, gdy ZENBRIDGE_ENGINE_LOG wskazuje plik wyników
        self.log = None  # EngineLog: gra startuje z dziennikiem silnika (engine_load_check)
        self.starts = 0
        self.memory_limit_mb = memory_limit_mb
        self.memory_mb = None  # ostatni pomiar pamięci prywatnej gry
        self.memory_restarts = 0
        self._frame_size = None  # prawdziwy rozmiar klatki tej gry; zob. _frame_and_viewport
        self.resolution = None  # (szerokość, wysokość) albo None = ustawienie kopii testowej
        self.leftover_ini_error = None
        # Po zabiciu serwera w trakcie pracy Gothic.ini kopii testowej zostaje zmieniony; przywracamy go od razu,
        # a nie dopiero przy następnym uruchomieniu gry.
        self._restore_leftover_ini()

    def _restore_leftover_ini(self):
        try:
            self._restore_ini()
        except ZbError as e:
            self.leftover_ini_error = str(e)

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
        # Union pokazuje "Union Fatal" i gra kończy działanie, gdy ścieżka gry ma znaki spoza ASCII albo tyldę (zmierzone 2026-12-22).
        bad = sorted({c for c in str(resolved) if ord(c) > 126 or c == "~"})
        if bad:
            raise ZbError("game_path_unsupported", "Union nie uruchomi gry z tej ścieżki przez znaki: " + " ".join(bad) +
                          "; przenieś kopię gry do katalogu z samymi literami łacińskimi (instalator: -Recreate -Target \"C:\\ZenBridge-gra\")",
                          {"game_dir": str(resolved), "characters": bad})

    def _install_plugin(self):
        target = self.system / "Autorun" / "ZenBridgeNative.dll"
        if self.plugin_dll.is_file():
            if not target.is_file() or target.read_bytes() != self.plugin_dll.read_bytes():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(self.plugin_dll, target)
        elif not target.is_file():
            raise ZbError("plugin_missing", "nie znaleziono ZenBridgeNative.dll; zbuduj wtyczkę albo ustaw ZENBRIDGE_PLUGIN_DLL", {"path": str(self.plugin_dll)})

    # Rozdzielczość klatki to tryb wideo z Gothic.ini. Gothic.ini jest kopiowany przed każdym uruchomieniem i przywracany
    # po zakończeniu gry: program zmienia w nim rozdzielczość, a sama gra też go przepisuje.
    def _ini_paths(self):
        ini = self.system / "Gothic.ini"
        return ini, ini.with_name("Gothic.ini.zenbridge-backup")

    def _restore_ini(self):
        ini, backup = self._ini_paths()
        if not backup.is_file():
            return
        expected = backup.read_bytes()
        deadline = time.time() + 15
        while True:
            try:
                os.replace(backup, ini)
                break
            except PermissionError:
                if time.time() > deadline:
                    raise ZbError("engine_config", "nie udało się przywrócić Gothic.ini kopii testowej (plik zablokowany)",
                                  {"path": str(ini)})
                time.sleep(0.25)
        if ini.read_bytes() != expected:
            raise ZbError("engine_config", "Gothic.ini kopii testowej po przywróceniu nie zgadza się z kopią", {"path": str(ini)})

    def _apply_resolution(self):
        self._restore_ini()  # pozostałość po przerwanym przebiegu
        ini, backup = self._ini_paths()
        if not ini.is_file():
            return
        original = ini.read_bytes()
        if self.resolution is None:
            backup.write_bytes(original)
            return
        text = original.decode("latin-1")
        for key, value in (("zVidResFullscreenX", self.resolution[0]), ("zVidResFullscreenY", self.resolution[1])):
            text, found = re.subn(rf"(?mi)^({key}=)[^\r\n]*", rf"\g<1>{value}", text)
            if not found:
                raise ZbError("engine_config", f"w Gothic.ini kopii testowej nie ma klucza {key}")
        backup.write_bytes(original)
        ini.write_bytes(text.encode("latin-1"))

    def _remove(self, path):
        zenbridge_client.remove_file(path)  # gra albo antywirus potrafi przez chwilę trzymać plik otwarty

    def _remove_after_exit(self, path, timeout=10.0):
        """Po zabiciu gry Windows (albo antywirus) potrafi jeszcze chwilę trzymać jej pliki."""
        deadline = time.time() + timeout
        while True:
            try:
                return self._remove(path)
            except PermissionError:
                if time.time() > deadline:
                    return  # zostanie nadpisany albo usunięty przy następnym uruchomieniu
                time.sleep(0.25)

    def start(self):
        if self.running:
            return
        self.stop()
        self._check_installation()
        self._install_plugin()
        self._apply_resolution()
        self._frame_size = None
        for name in ("zenbridge-command.txt", "zenbridge-response.json"):
            self._remove(self.system / name)
        if self.log is None and os.environ.get("ZENBRIDGE_ENGINE_LOG"):  # regresja: każde uruchomienie gry z dziennikiem, żeby błąd silnika nie zniknął (regression.py)
            from .enginelog import EngineLog
            self._audit = EngineLog()
        self._process = subprocess.Popen([str(self.system / "Gothic2.exe"), "-zwindow", *([LOG_ARGUMENT] if self.log or self._audit else [])], cwd=str(self.system))
        self._job = _kill_on_close_job(self._process)
        self.starts += 1
        self._reset_world_state()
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
                if self._audit:
                    self._audit.probe(self.log_probe)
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
            for text in _close_modal_dialogs(process.pid):
                self.dialogs_closed += 1
                self.dialogs[text] = self.dialogs.get(text, 0) + 1
                if self._audit:
                    self._audit.windows.append(text)
                if self.log and self.dialogs_closed >= DIALOG_LIMIT:  # u gracza gra stanęłaby na pierwszym; dalsze zamykanie nic nie wnosi
                    process.kill()
                    return

    def stop(self):
        process, self._process = self._process, None
        job, self._job = self._job, None
        if self._stop_watcher is not None:
            self._stop_watcher.set()
            self._stop_watcher = None
        if process is not None:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=15)
        audit, self._audit = self._audit, None
        if audit is not None:
            audit.close()
            row = {"errors": audit.problems(), "dialogs": audit.windows, "lines": len(audit.lines), "probes": [[ok, reason] for _, ok, reason in audit.probes], "context": audit.context()}
            with open(os.environ["ZENBRIDGE_ENGINE_LOG"], "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        # Gothic.ini wraca dopiero po zakończeniu całego zadania gry (także procesów potomnych).
        self.last_stop = {"processes_left": _job_terminate_and_wait(job)}
        _close_job(job)
        if process is not None:
            self._restore_ini()
            for name in ("zenbridge-command.txt", "zenbridge-response.json", "zenbridge-patch.tsv",
                         "zenbridge-patch-result.tsv", "zenbridge-scan.tsv", "zenbridge-visuals.txt"):
                self._remove(self.system / name)
            for name in (*LIVE_WORLDS, _COMPILE_OUTPUT):
                self._remove_after_exit(self.game_dir / "_work" / "Data" / "Worlds" / name)
            self._remove_after_exit(self.game_dir / "_work" / "Data" / "Meshes" / _COMPILE_MESH)
            self._remove_after_exit(self.system / "zenbridge-shots" / _SHOT_NAME)
        self._job = None
        self._reset_world_state()

    def _reset_world_state(self):
        self._world_loaded = False
        self._active_slot = None
        self._unconfirmed_slots = set()
        self._menu_ready = False

    def _call(self, command, **params):
        if not self.running:
            raise EngineLost("proces gry nie działa")
        started = time.time()
        deadline = started + self.command_timeout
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
        timed_out = self.running and time.time() - started >= self.command_timeout - 1
        self.stop()
        raise EngineLost(f"brak odpowiedzi wtyczki na polecenie {command} w ciągu {round(time.time() - started)} s: {error}", timed_out=timed_out)

    def open_world(self, zen_path, _retry=True):
        """Wczytuje plik jako świat podglądu. Plik jest przenoszony do katalogu światów kopii testowej."""
        self._refresh_bloated_process()
        self.start()
        folder = self.game_dir / "_work" / "Data" / "Worlds"
        folder.mkdir(parents=True, exist_ok=True)
        active = self._active_slot if self._world_loaded else None  # tego pliku silnik na pewno używa
        protected = set(self._unconfirmed_slots) | ({active} if active is not None else set())  # i tych mógł użyć po nieudanej próbie
        start_at = (active + 1) if active is not None else 0
        order = [(start_at + i) % len(LIVE_WORLDS) for i in range(len(LIVE_WORLDS))]
        target, index = None, None
        for candidate_index in order:
            if candidate_index in protected:
                continue
            candidate = folder / LIVE_WORLDS[candidate_index]
            for attempt in range(6):  # ok. 2,5 s na slot; zajęty slot pomijamy zamiast czekać w nieskończoność
                try:
                    self._remove(candidate)
                    target, index = candidate, candidate_index
                    break
                except PermissionError:
                    time.sleep(0.5)
            if target is not None:
                break
        if target is None and self._unconfirmed_slots:
            # Zostały tylko sloty, o których nie wiadomo, czy silnik ich używa po nieudanych próbach: restart gry rozstrzyga to jednoznacznie.
            self.stop()
            return self.open_world(zen_path)
        if target is None and _retry and self.running:
            # Gra trzyma pliki podglądu (wczytane światy): zakończenie procesu je zwalnia. Ponawiamy raz z nowym procesem.
            self.stop()
            return self.open_world(zen_path, _retry=False)
        if target is None:
            raise ZbError("engine_file_busy", "wszystkie pliki podglądu są zajęte przez inny proces", {"folder": str(folder)})
        name = target.name
        try:
            shutil.move(str(zen_path), str(target))
        except OSError as e:
            self._remove_quietly(target)  # ewentualna połowa pliku; aktywny slot się nie zmienia
            raise ZbError("engine_move_failed", f"nie udało się przenieść świata do pliku podglądu: {e}", {"target": str(target)}) from e
        # Od tej chwili silnik może już używać nowego pliku, choć jeszcze tego nie potwierdził.
        self._unconfirmed_slots.add(index)
        result = self._call("open", name=name)
        loaded = str(result.get("loaded_world", "")).upper()
        if loaded != name[:-4]:
            if loaded + ".ZEN" in LIVE_WORLDS:  # silnik zmienił świat na inny nasz plik: wiemy, który jest aktywny
                self._active_slot = LIVE_WORLDS.index(loaded + ".ZEN")
                self._unconfirmed_slots = set()
                self._world_loaded = True
            raise ZbError("engine_open_failed", "silnik nie wczytał świata podglądu", {"loaded_world": loaded})
        # Silnik potwierdził wczytanie: ten slot jest aktywny, niezależnie od tego, czy dalsze kroki się powiodą.
        self._active_slot = index
        self._unconfirmed_slots = set()
        self._world_loaded = True
        for other in LIVE_WORLDS:  # poprzednie pliki nie są już potrzebne; jeśli gra któryś trzyma, zniknie przy następnej okazji
            if other != name:
                try:
                    self._remove(folder / other)
                except PermissionError:
                    pass
        first_frame = False
        if not self._menu_ready:
            self._call("suppress_menu", mode="on")
            self._call("screen_clear")
            self._menu_ready = True
            first_frame = True
        self._call("cam_own")
        self._call("freeze_world", mode="on")
        if self._audit:
            self._audit.probe(self.log_probe)  # kanał działał także po wczytaniu tego świata
        if first_frame:
            # Mały świat wczytuje się szybciej, niż silnik rysuje klatkę po ukryciu menu; bez tej chwili pierwszy zrzut pokazywał menu gry.
            time.sleep(1.0)

    def _refresh_bloated_process(self):
        """Przed wczytaniem świata sprawdza pamięć gry i powyżej limitu zamyka ją; start() uruchomi nową.

        To jedyny moment, w którym restart nic nie kosztuje: stary świat i tak znika, a dane i historia zmian są w backendzie offline."""
        if not self.running or not self._world_loaded:
            return
        try:
            self.memory_mb = float(self._call("memstat")["private_mb"])
        except (ZbError, EngineLost, KeyError, TypeError, ValueError):
            return  # brak pomiaru nie może zablokować pracy
        if self.memory_limit_mb and self.memory_mb > self.memory_limit_mb:
            self.memory_restarts += 1
            self.stop()

    def _remove_quietly(self, path):
        try:
            self._remove(path)
        except OSError:
            pass

    # ------------------------------------------------ kompilatory silnika

    def compile_mesh(self, host, mesh_file, mode, output, timeout, properties=None):
        """Kompiluje plik 3DS do siatki i BSP. host: świat do wczytania przed kompilacją (źródło właściwości materiałów).

        Plik host jest przenoszony. Wynik (ZEN bez oświetlenia) trafia do output."""
        meshes = self.game_dir / "_work" / "Data" / "Meshes"
        meshes.mkdir(parents=True, exist_ok=True)
        produced = self.game_dir / "_work" / "Data" / "Worlds" / _COMPILE_OUTPUT
        overrides = produced.parent / _COMPILE_MATERIALS
        self.open_world(host)
        self._remove(produced)
        self._remove(overrides)
        if properties:
            lines = []
            for name, fields in properties.items():
                for field, value in fields.items():
                    if isinstance(value, (list, tuple)):
                        value = " ".join(str(float(v)) for v in value)
                    lines.append(f"{name}\t{field} {int(value) if isinstance(value, bool) else value}")
            overrides.write_text("\n".join(lines) + "\n", encoding="latin-1", newline="\n")
        shutil.copyfile(mesh_file, meshes / _COMPILE_MESH)
        previous, self.command_timeout = self.command_timeout, max(self.command_timeout, timeout)
        try:
            report = self._call("mesh_compile", args=[_COMPILE_MESH, mode, "none", _COMPILE_OUTPUT])
        finally:
            self.command_timeout = previous
            self._remove_after_exit(meshes / _COMPILE_MESH)
            self._remove_after_exit(overrides)
        if properties and "materials_overridden" not in report:
            self._remove(produced)
            raise ZbError("plugin_outdated", "wtyczka w kopii gry nie obsługuje właściwości materiałów; zbuduj i zainstaluj aktualną ZenBridgeNative.dll")
        if not produced.is_file():
            raise ZbError("engine_no_output", "silnik zgłosił kompilację, ale nie zapisał wyniku")
        shutil.move(str(produced), str(output))
        return report

    def compile_lighting(self, world, quality, output, timeout, box=None, feather=0):
        """Liczy oświetlenie statyczne skompilowanego świata (plik jest przenoszony) i zapisuje wynik do output.
        box: ((x0, y0, z0), (x1, y1, z1)): poza pudłem zostaje dotychczasowe światło; None = cały świat."""
        produced = self.game_dir / "_work" / "Data" / "Worlds" / _COMPILE_OUTPUT
        self.open_world(world)
        self._remove(produced)
        previous, self.command_timeout = self.command_timeout, max(self.command_timeout, timeout)
        try:
            if box is None:
                report = self._call("compile_light", args=[quality])
            else:
                corners = [f"{v:.4f}" for v in (*box[0], *box[1])]
                report = self._call("compile_light_region", args=[*corners, quality, *([f"feather={feather:.4f}"] if feather else [])])
            self._call("save_world_compiled", args=[_COMPILE_OUTPUT])
        finally:
            self.command_timeout = previous
        if not produced.is_file():
            raise ZbError("engine_no_output", "silnik zgłosił oświetlenie, ale nie zapisał wyniku")
        shutil.move(str(produced), str(output))
        return report

    def log_probe(self, mark):
        """Wtyczka zgłasza znacznik jako Fault przez dziennik silnika (zerr->Report)."""
        return self._call("log_probe", args=[mark])

    def loaded_file(self):
        """Plik w katalogu światów kopii testowej, który silnik potwierdził jako wczytany."""
        return None if self._active_slot is None else self.game_dir / "_work" / "Data" / "Worlds" / LIVE_WORLDS[self._active_slot]

    def log_tail(self, lines=12):
        """Ostatnie istotne wiersze dziennika wtyczki, do diagnozy awarii."""
        try:
            with open(self.system / "zenbridge-native.log", "rb") as f:
                f.seek(0, os.SEEK_END)
                f.seek(max(0, f.tell() - 65536))
                text = f.read().decode("latin-1")
        except OSError:
            return []
        relevant = [l[:300] for l in text.splitlines() if "406d1388" not in l]
        return relevant[-lines:]

    def _require_world(self):
        if not self.running or not self._world_loaded:
            raise EngineLost("w silniku nie jest wczytany żaden świat podglądu")

    def set_camera(self, position, target):
        self._require_world()
        values = [round(float(v), 2) for v in (*position, *target)]
        self._call("cam_look", args=values)

    def screenshot(self):
        self._require_world()
        return tga_to_png(self._take_shot())

    def _take_shot(self):
        """Klatka z silnika. TGA jest tylko formatem przekazania z wtyczki: po odczycie znika, zapisywane zrzuty są PNG."""
        path = self.system / "zenbridge-shots" / _SHOT_NAME
        self._call("shot", file=_SHOT_NAME)
        data = path.read_bytes()
        self._remove(path)
        self._frame_size = (int.from_bytes(data[12:14], "little"), int.from_bytes(data[14:16], "little"))
        return data

    def _frame_and_viewport(self):
        """(stan kamery, rozmiar klatki, rozmiar widoku według silnika).

        Gdy ekran nie obsługuje rozdzielczości z Gothic.ini, gra rysuje w innej (np. 1440x900 zamiast 1600x900), a kamera silnika nadal podaje
        ustawioną. Piksele w odpowiedziach i poleceniach dotyczą obrazu, więc przelicza je proporcja obu rozmiarów."""
        info = self._call("cam_info")
        if self._frame_size is None:
            self._take_shot()
        return info, self._frame_size, (info["vp"]["xdim"], info["vp"]["ydim"])

    def frame(self):
        """Surowa klatka: (szerokość, wysokość, piksele BGRA)."""
        self._require_world()
        return tga_to_bgra(self._take_shot())

    @staticmethod
    def frame_as_tga(frame):
        return bgra_to_tga(*frame)

    def settle(self):
        """Daje silnikowi chwilę na narysowanie klatek po zmianie kamery albo widoczności."""
        time.sleep(0.35)

    def camera(self):
        self._require_world()
        info, size, _ = self._frame_and_viewport()
        return Camera.from_view(info["pos"], info["at"], info["fov_x"], info["fov_y"], *size)

    def scan(self, columns, rows):
        self._require_world()
        _, size, view = self._frame_and_viewport()
        self._call("scan", args=[int(columns), int(rows)])
        path = self.system / "zenbridge-scan.tsv"
        samples = []
        for line in path.read_bytes().decode("cp1250", errors="replace").splitlines():
            f = line.split("\t")
            if len(f) == 3:
                samples.append({"px": int(f[0]), "py": int(f[1]), "hit": False})
            elif len(f) == 15:
                samples.append({"px": int(f[0]), "py": int(f[1]), "hit": True, "class": f[3], "name": f[4],
                                "vob_position": (float(f[5]), float(f[6]), float(f[7])),
                                "point": (float(f[8]), float(f[9]), float(f[10])), "distance": float(f[14])})
        self._remove(path)
        for s in samples:
            s["px"], s["py"] = s["px"] * size[0] // view[0], s["py"] * size[1] // view[1]
        return samples

    def sync(self, operations):
        """Stosuje operacje vob_sync w wczytanym świecie. Zwraca stan każdego obiektu odczytany z silnika."""
        self._require_world()
        lines = []
        for op in operations:
            fields = [format(v, ".6f") if isinstance(v, float) else str(v) for v in op]
            if any(c in f for f in fields for c in "\t\r\n"):
                raise ZbError("invalid_params", "nazwa obiektu albo modelu zawiera znak sterujący")
            lines.append("\t".join(fields))
        try:
            payload = ("\n".join(lines) + "\n").encode("cp1250")
        except UnicodeEncodeError:
            raise ZbError("invalid_params", "nazwa obiektu albo modelu zawiera znaki spoza kodowania silnika (CP1250)")
        (self.system / "zenbridge-patch.tsv").write_bytes(payload)
        self._call("vob_sync")
        path = self.system / "zenbridge-patch-result.tsv"
        out = []
        for line in path.read_bytes().decode("ascii").splitlines():
            f = line.split("\t")
            n = [float(x) for x in f[1:]]
            out.append({"op": f[0], "position": n[0:3], "right": n[3:6], "up": n[6:9], "at": n[9:12],
                        "local_min": n[12:15], "local_max": n[15:18]})
        return out

    def write_list(self, name, lines):
        """Lista dla wtyczki w katalogu System kopii testowej (nazwy mogą zawierać spacje, których nie wolno podać w poleceniu)."""
        (self.system / name).write_text("\n".join(lines) + "\n", encoding="cp1250", errors="strict", newline="\n")
        return name

    def runtime(self, command, args):
        """Polecenie symulacji (triggery, movery, dźwięki, ...) w wczytanym świecie."""
        self._require_world()
        for value in args:
            if isinstance(value, str) and (not value or any(c.isspace() for c in value)):
                raise ZbError("invalid_params", "argument polecenia silnika nie może być pusty ani zawierać spacji", {"value": value})
        return self._call(command, args=list(args))

    def pick(self, x, y):
        self._require_world()
        _, size, view = self._frame_and_viewport()
        return self._call("pick", args=[int(x) * view[0] // size[0], int(y) * view[1] // size[1], 100000])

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

    def spawn_state(self):
        # Diagnostyka wstawiania NPC: wywołania CheckInsertNpcs, lista spawnu, zasięgi (tylko odczyt).
        self._require_world()
        return self._call("spawn_hook")
