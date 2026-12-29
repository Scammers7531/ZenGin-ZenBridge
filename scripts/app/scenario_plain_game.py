#!/usr/bin/env python3
"""Czy zapisany świat działa w zwykłym Gothic II, bez wtyczki ZenBridge? (warunek akceptacji 1.5)

Składa z zapisu moda (mod_build), wkłada go do KOPII TESTOWEJ, na czas próby wyjmuje z Autorun wtyczkę ZenBridge i uruchamia grę
z parametrami -game:<mod>.ini -zwindow -nomenu. Dowody: lista modułów procesu (bez ZenBridgeNative.dll), zajęte archiwum moda oraz stan odczytany z pamięci: wczytany świat, bohater i czas klatek.
Po próbie przywraca wtyczkę i Gothic.ini oraz usuwa moda.

  python scripts/app/scenario_plain_game.py <zapisany świat .ZEN albo gotowa paczka .ZIP>     -> build/app-plain-game/<znacznik>/
"""
import argparse
import ctypes
import ctypes.wintypes as wt
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_worldbuilder import ROOT, Program  # noqa: E402

sys.path.insert(0, str(ROOT / "src" / "app"))
from zenbridge import config  # noqa: E402

user32, psapi, k32 = (ctypes.WinDLL(n, use_last_error=True) for n in ("user32", "psapi", "kernel32"))
k32.OpenProcess.restype = wt.HANDLE


class Memory:
    """Odczyt stanu zwykłej gry z zewnątrz, bez wtyczki, ekranu i fokusu. Adresy: Gothic II 2.6 (fix), nagłówki Gothic API."""

    def __init__(self, pid):
        self.handle = k32.OpenProcess(0x0410, False, pid)

    def read(self, address, size):
        buffer, done = ctypes.create_string_buffer(size), ctypes.c_size_t()
        if not k32.ReadProcessMemory(wt.HANDLE(self.handle), ctypes.c_void_p(address), buffer, ctypes.c_size_t(size), ctypes.byref(done)) or done.value != size:
            raise OSError(f"brak dostępu do 0x{address:08X}")
        return buffer.raw

    def u32(self, address):
        return struct.unpack("<I", self.read(address, 4))[0]

    def string(self, address):
        pointer, length = self.u32(address + 8), self.u32(address + 12)
        return self.read(pointer, min(length, 200)).decode("latin-1") if pointer and length else ""

    def state(self):
        out = {}
        try:
            game = self.u32(0x00AB0884)
            world = self.u32(game + 8) if game else 0
            hero = self.u32(0x00AB2684)
            out["world"] = self.string(world + 0x6258) if world else None
            if hero:
                m = struct.unpack("<16f", self.read(hero + 0x3C, 64))
                out["hero"] = [round(v) for v in (m[3], m[7], m[11])]
            out["frame_ms"], out["total_ms"] = struct.unpack("<ff", self.read(0x0099B3D4 + 4, 8))
        except OSError as e:
            out["error"] = str(e)
        return out


def crash_text(pid):
    """Treść okna błędu gry (BugslayerUtil), jeśli jest."""
    texts = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def child(hwnd, _):
        buffer = ctypes.create_unicode_buffer(4000)
        user32.SendMessageTimeoutW(wt.HWND(hwnd), 0x000D, 4000, buffer, 2, 500, None)
        if buffer.value:
            texts.append(buffer.value)
        return True

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def visit(hwnd, _):
        owner = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            user32.EnumChildWindows(hwnd, child, 0)
        return True
    user32.EnumWindows(visit, 0)
    return next((t for t in texts if "violation" in t.lower() or "caused" in t.lower()), None)


def modules(pid):
    """Nazwy modułów 32-bitowego procesu gry."""
    handle = k32.OpenProcess(0x0410, False, pid)
    if not handle:
        return []
    array, needed = (ctypes.c_void_p * 2048)(), wt.DWORD()
    names = []
    if psapi.EnumProcessModulesEx(wt.HANDLE(handle), array, ctypes.sizeof(array), ctypes.byref(needed), 3):
        for m in array[:needed.value // ctypes.sizeof(ctypes.c_void_p)]:
            buffer = ctypes.create_unicode_buffer(300)
            psapi.GetModuleBaseNameW(wt.HANDLE(handle), ctypes.c_void_p(m), buffer, 300)
            names.append(buffer.value)
    k32.CloseHandle(wt.HANDLE(handle))
    return names


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("world", type=Path)
    ap.add_argument("--seconds", type=int, default=150)
    ap.add_argument("--menu", action="store_true", help="bez -nomenu: gra zatrzymuje się w menu (kontrola uruchomienia)")
    args = ap.parse_args()
    game = config.load().game_dir
    system = game / "System"
    out = ROOT / "build" / "app-plain-game" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    checks, data = [], {"frames": []}

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": str(detail)})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {str(detail)[:300]}", flush=True)
    plugin = system / "Autorun" / "ZenBridgeNative.dll"
    parked, ini, name = out / "ZenBridgeNative.dll", system / "Gothic.ini", "ZBWBPLAIN"
    volume, mod_ini = game / "Data" / "ModVDF" / f"{name}.mod", system / f"{name}.ini"
    if volume.exists() or mod_ini.exists():
        sys.exit("pozostałość po przerwanej próbie; sprawdź i usuń")
    if args.world.suffix.lower() == ".zip":  # dokładnie to, co dostaje gracz
        folder = out / "paczka"
        with zipfile.ZipFile(args.world) as z:
            z.extractall(folder)
        archive, packed = next(folder.glob("Data/ModVDF/*.mod")), next(folder.glob("System/*.ini"))
        world = next(line.split("=", 1)[1].strip() for line in packed.read_text(encoding="cp1250").splitlines() if line.startswith("World="))
        built = {"archive": str(archive), "ini": str(packed), "world": world, "bytes": archive.stat().st_size, "files": [], "folder": str(folder)}
    else:
        zb = Program()
        try:
            zb.call("new_world", name=f"plain-{int(time.time())}")
            built = zb.call("mod_build", name=f"{name}{int(time.time())}", world=str(args.world.resolve()), title="WorldBuilder plain game test")
        finally:
            zb.close()
    stem = Path(built["world"].replace("\\", "/")).stem.upper()
    data["mod"] = {k: built[k] for k in ("bytes", "world", "files")}
    shutil.copyfile(ini, out / "Gothic.ini")
    process = None
    try:
        shutil.copyfile(built["archive"], volume)
        mod_ini.write_bytes(Path(built["ini"]).read_bytes().replace(Path(built["archive"]).name.encode(), volume.name.encode()))
        if plugin.exists():
            shutil.move(str(plugin), parked)
        process = subprocess.Popen([str(system / "Gothic2.exe"), f"-game:{name}.ini", "-zwindow", *([] if args.menu else ["-nomenu"])], cwd=str(system))
        started = time.time()
        while time.time() - started < args.seconds and process.poll() is None:
            time.sleep(5)
            data["frames"].append({"at": round(time.time() - started), **Memory(process.pid).state()})
            print("   ", data["frames"][-1], flush=True)
        loaded = modules(process.pid) if process.poll() is None else []
        data["modules"] = loaded
        data["crash"] = crash_text(process.pid) if process.poll() is None else f"kod {process.returncode}"
        check("game_did_not_crash", process.poll() is None and not data["crash"], data["crash"])
        check("zenbridge_plugin_not_loaded", loaded and not [m for m in loaded if "zenbridge" in m.lower()], f"{len(loaded)} modułów")
        try:
            with open(volume, "r+b"):
                held = False
        except PermissionError:
            held = True
        check("game_uses_the_mod_archive", held)
        inside = [f for f in data["frames"] if f.get("hero") and f.get("world")]
        check("the_game_entered_the_world", len(inside) >= 3 and Path(inside[-1]["world"].replace("\\", "/")).stem.upper() == stem, inside[-1:])
        check("time_runs_in_the_world", len(inside) >= 3 and inside[-1]["total_ms"] - inside[-3]["total_ms"] > 3000, [f.get("total_ms") for f in inside[-3:]])
    finally:
        if process and process.poll() is None:
            process.kill()
            process.wait(timeout=30)
        time.sleep(2)
        if parked.exists():
            shutil.copyfile(parked, plugin)
        shutil.copyfile(out / "Gothic.ini", ini)
        for p in (volume, mod_ini):
            p.unlink(missing_ok=True)
        shutil.rmtree(built["folder"], ignore_errors=True)
    failed = [c for c in checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"passed": not failed, "checks": checks, "data": data, "world": args.world.name}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(checks) - len(failed)}/{len(checks)} sprawdzeń -> {out.relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    _ = os
    sys.exit(main())
