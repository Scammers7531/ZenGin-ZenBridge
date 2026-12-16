#!/usr/bin/env python3
"""Pomiar czasu, pamięci i zapisów na dysk dla typowego cyklu pracy ZenBridge na kopii Khorinis.

Cykl: otwarcie świata, pierwszy podgląd (z uruchomieniem gry), trzy razy "przesuń obiekt i odśwież podgląd",
to samo z wymuszonym pełnym wczytaniem, klatka, zapis z weryfikacją. Przy każdym kroku podawana jest też liczba MB
zapisanych na dysk przez program, backend i grę (liczniki I/O procesów). Program działa w tym procesie, a fazy są mierzone przez owinięcie jego metod, więc ten sam
skrypt daje porównywalny wynik przed i po optymalizacjach.

  python scripts/app/benchmark.py <etykieta>      -> build/app-bench/<etykieta>.json
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "app"))

from zenbridge import config as config_module  # noqa: E402
from zenbridge.__main__ import build_core  # noqa: E402

WORLD = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/NEWWORLD/NEWWORLD.ZEN"
OBJECT_NAME = "NW_NATURE_BUSH_300P"


class _Memory(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t)]


def children_of(parent):
    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
                    ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wt.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

    k32 = ctypes.windll.kernel32
    snapshot = k32.CreateToolhelp32Snapshot(2, 0)
    found, entry = [], Entry()
    entry.dwSize = ctypes.sizeof(Entry)
    ok = k32.Process32FirstW(snapshot, ctypes.byref(entry))
    while ok:
        if entry.th32ParentProcessID == parent and entry.szExeFile.lower() == "zenbridge-offline.exe":
            found.append(entry.th32ProcessID)
        ok = k32.Process32NextW(snapshot, ctypes.byref(entry))
    k32.CloseHandle(snapshot)
    return found


def peak_working_set_mb(pid):
    if not pid:
        return None
    k32 = ctypes.windll.kernel32
    handle = k32.OpenProcess(0x0410, False, pid)
    if not handle:
        return None
    info = _Memory()
    info.cb = ctypes.sizeof(info)
    ok = ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(info), info.cb)
    k32.CloseHandle(handle)
    return round(info.PeakWorkingSetSize / 2**20) if ok else None


class _IoCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in ("ReadOps", "WriteOps", "OtherOps", "ReadBytes", "WriteBytes", "OtherBytes")]


def written_bytes(pid):
    if not pid:
        return 0
    k32 = ctypes.windll.kernel32
    handle = k32.OpenProcess(0x0400, False, pid)
    if not handle:
        return 0
    info = _IoCounters()
    ok = k32.GetProcessIoCounters(handle, ctypes.byref(info))
    k32.CloseHandle(handle)
    return info.WriteBytes if ok else 0


def io_snapshot(core):
    pids = [os.getpid()]
    if core.offline.pid:
        pids += [core.offline.pid, *children_of(core.offline.pid)]
    if core.engine.pid:
        pids.append(core.engine.pid)
    return {pid: written_bytes(pid) for pid in pids}


class Phases:
    """Sumuje czas owiniętych wywołań w bieżącym kroku."""

    def __init__(self):
        self.current = {}

    def wrap(self, owner, attribute, label):
        original = getattr(owner, attribute, None)
        if original is None:
            return

        def timed(*args, **kwargs):
            started = time.perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                self.current[label] = round(self.current.get(label, 0) + time.perf_counter() - started, 2)

        setattr(owner, attribute, timed)

    def wrap_offline_calls(self, offline):
        original = offline.call

        def timed(command, **params):
            started = time.perf_counter()
            try:
                return original(command, **params)
            finally:
                label = "offline:" + command
                self.current[label] = round(self.current.get(label, 0) + time.perf_counter() - started, 2)

        offline.call = timed


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    core = build_core(config_module.load())
    phases = Phases()
    phases.wrap_offline_calls(core.offline)
    for attribute, name in (("start", "engine:start"), ("open_world", "engine:load_world"), ("vob_dump", "engine:vob_dump"),
                            ("screenshot", "engine:screenshot"), ("sync", "engine:live_update")):
        phases.wrap(core.engine, attribute, name)

    result = {"label": label, "steps": []}

    def step(name, fn, *args, **kwargs):
        phases.current = {}
        io_before = io_snapshot(core)
        started = time.perf_counter()
        value = fn(*args, **kwargs)
        entry = {"step": name, "seconds": round(time.perf_counter() - started, 2), "phases": phases.current}
        written = sum(max(0, after - io_before.get(pid, 0)) for pid, after in io_snapshot(core).items())
        entry["written_mb"] = round(written / 2**20, 1)
        if isinstance(value, dict) and "sync" in value:
            entry["sync"] = value["sync"]
        result["steps"].append(entry)
        print(f"{name:28s} {entry['seconds']:7.2f} s  {entry['written_mb']:7.1f} MB  {json.dumps(phases.current)}", flush=True)
        return value

    saved = None
    try:
        step("open_world", core.open_world, str(WORLD))
        target = [o for o in core.find_objects(name_contains=OBJECT_NAME)["objects"] if o["name"] == OBJECT_NAME][0]["id"]
        step("first_preview", core.refresh_preview)
        for n in (1, 2, 3):
            core.move_object(target, [0.0, 40.0, 0.0], relative=True)
            step(f"move_and_refresh_{n}", core.refresh_preview)
        core.move_object(target, [0.0, 40.0, 0.0], relative=True)
        step("move_and_full_reload", core.refresh_preview, full=True)
        step("screenshot", core.screenshot, "benchmark")
        workers = children_of(core.offline.pid)
        memory = {"program_mb": peak_working_set_mb(os.getpid()),
                  "offline_worker_mb": peak_working_set_mb(workers[0]) if workers else None,
                  "engine_mb": peak_working_set_mb(core.engine.pid)}
        saved = step("save_world", core.save_world, "benchmark-" + time.strftime("%H%M%S"))
        workers = children_of(core.offline.pid)
        memory["offline_worker_after_save_mb"] = peak_working_set_mb(workers[0]) if workers else None
        result["peak_working_set"] = memory
        result["engine_starts"] = core.engine.starts
        print("peak working set (MB):", memory, "| engine starts:", core.engine.starts)
    finally:
        core.shutdown()
        if saved:
            for suffix in ("", ".zbids.json"):
                path = Path(saved["path"] + suffix)
                if path.is_file():
                    path.unlink()
    out = ROOT / "build" / "app-bench" / f"{label}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("->", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
