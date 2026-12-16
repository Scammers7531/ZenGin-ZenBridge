#!/usr/bin/env python3
"""Pełny scenariusz pracy agenta w ZenBridge, z prawdziwym Gothic II, wyłącznie przez publiczny interfejs programu.

Skrypt uruchamia `python -m zenbridge serve` i od tej chwili rozmawia tylko z API HTTP. Nie zarządza backendem offline
ani grą: to zadanie programu. Kroki: uruchomienie, otwarcie kopii Khorinis, analiza i podgląd 3D, dodanie, przesunięcie,
obrót i usunięcie obiektu, edycja WayNetu, cofnięcie i ponowienie, odświeżenie podglądu, zapis, ponowne otwarcie,
sprawdzenie rezultatów (w backendzie i w silniku), awaria backendu offline i awaria silnika w trakcie sesji (skrypt
zabija procesy, program ma się sam pozbierać), zamknięcie programu i jego procesów.

Wynik: build/app-scenario/<znacznik>/result.json oraz dwie klatki PNG. Zapis świata z przebiegu jest usuwany, chyba że
podano --keep-save. Kod wyjścia 0 oznacza, że przeszły wszystkie sprawdzenia.
"""
import argparse
import ctypes
import hashlib
import http.client
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WORLD = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/NEWWORLD/NEWWORLD.ZEN"

NEW_OBJECT = "ZB_SCENARIO_OBJECT"
DOOMED_OBJECT = "NW_NATURE_BUSH_300P"  # istniejący obiekt Khorinis o unikalnej nazwie
NEW_WAYPOINT = "ZB_SCENARIO_WP"


class ApiError(Exception):
    def __init__(self, command, error):
        super().__init__(f"{command}: {error.get('code')}: {error.get('message')}")
        self.code = error.get("code")


class Client:
    def __init__(self, url, token):
        parts = urlsplit(url)
        self.host, self.port, self.token = parts.hostname, parts.port, token

    def call(self, command, **params):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=600)
        try:
            conn.request("POST", "/api", body=json.dumps({"command": command, "params": params}),
                         headers={"Content-Type": "application/json", "X-ZenBridge-Token": self.token})
            payload = json.loads(conn.getresponse().read())
        finally:
            conn.close()
        if not payload.get("ok"):
            raise ApiError(command, payload.get("error", {}))
        return payload["result"]


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def process_exists(pid):
    k32 = ctypes.windll.kernel32
    handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    code = ctypes.c_ulong()
    k32.GetExitCodeProcess(handle, ctypes.byref(code))
    k32.CloseHandle(handle)
    return code.value == 259  # STILL_ACTIVE


def child_processes(parent):
    """PID-y bezpośrednich procesów potomnych (Toolhelp)."""
    import ctypes.wintypes as wt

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


def kill_process(pid):
    k32 = ctypes.windll.kernel32
    handle = k32.OpenProcess(0x0001, False, pid)  # PROCESS_TERMINATE
    if handle:
        k32.TerminateProcess(handle, 1)
        k32.CloseHandle(handle)


def png_rows(path):
    """Piksele PNG zapisanego przez ZenBridge (RGB, filtr 0)."""
    data = Path(path).read_bytes()
    width, height = struct.unpack(">II", data[16:24])
    start = data.index(b"IDAT")
    length = struct.unpack(">I", data[start - 4:start])[0]
    raw = zlib.decompress(data[start + 4:start + 4 + length])
    stride = width * 3 + 1
    return width, height, [raw[y * stride + 1:(y + 1) * stride] for y in range(height)]


def changed_fraction(a, b, threshold=40):
    """Udział pikseli w środku kadru (tam stoi dodawany obiekt) różniących się o więcej niż `threshold` w sumie kanałów.

    Brzegi kadru są pomijane celowo: drzewa i trawa poruszają się na wietrze między klatkami.
    """
    width, height, rows_a = png_rows(a)
    _, _, rows_b = png_rows(b)
    total = changed = 0
    for y in range(int(height * 0.45), int(height * 0.57)):
        ra, rb = rows_a[y], rows_b[y]
        for x in range(int(width * 0.48) * 3, int(width * 0.525) * 3, 3):
            total += 1
            if abs(ra[x] - rb[x]) + abs(ra[x + 1] - rb[x + 1]) + abs(ra[x + 2] - rb[x + 2]) > threshold:
                changed += 1
    return changed / total


def close(a, b, tolerance):
    return len(a) == len(b) and all(abs(x - y) <= tolerance for x, y in zip(a, b))


class Run:
    def __init__(self, out_dir):
        self.out_dir = out_dir
        self.checks = []
        self.timings = {}
        self.started = time.time()

    def check(self, name, passed, detail=""):
        self.checks.append({"name": name, "passed": bool(passed), "detail": detail})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {detail}", flush=True)

    def step(self, title):
        print(f"[{time.time() - self.started:6.1f}s] {title}", flush=True)

    def timed(self, label, fn, /, *args, **kwargs):
        t = time.time()
        result = fn(*args, **kwargs)
        self.timings[label] = round(time.time() - t, 1)
        return result


def scenario(run, zb, world, keep):
    source_hash = sha256(world)

    run.step("otwarcie kopii Khorinis")
    opened = run.timed("open_world", zb.call, "open_world", path=str(world))
    run.check("open_world_has_objects", opened["objects"] > 20000, f"objects={opened['objects']}")
    status = zb.call("status")
    pids = [status["backends"]["offline_pid"]]
    run.check("offline_backend_started_by_program", status["backends"]["offline"] == "running")
    run.check("engine_not_started_before_preview", status["backends"]["engine"] == "stopped")

    run.step("analiza obiektów")
    lights = zb.call("find_objects", type="zCVobLight", limit=5)
    run.check("find_objects_by_type", lights["total_matches"] > 0, f"lights={lights['total_matches']}")
    roots = zb.call("list_children")["objects"]
    run.check("object_tree_has_roots", len(roots) > 0, f"roots={len(roots)}")
    doomed = [o for o in zb.call("find_objects", name_contains=DOOMED_OBJECT)["objects"] if o["name"] == DOOMED_OBJECT]
    run.check("object_to_delete_exists", len(doomed) == 1)
    doomed_id = doomed[0]["id"]
    anchor = zb.call("list_waypoints", name_contains="NW_CITY_", limit=1)["waypoints"][0]
    x, y, z = anchor["position"]
    barrels = zb.call("find_objects", visual_contains="BARREL", limit=1)["objects"]
    visual = barrels[0]["visual"] if barrels else doomed[0]["visual"]
    run.check("visual_for_new_object_found", bool(visual), visual or "")

    run.step("podgląd 3D stanu wyjściowego (uruchomienie silnika)")
    run.timed("first_refresh_preview", zb.call, "refresh_preview")
    status = zb.call("status")
    pids.append(status["backends"]["engine_pid"])
    run.check("preview_current_after_refresh", status["preview"]["current"], status["preview"]["state"])
    binding = status["preview"].get("binding", {})
    share = binding.get("matched", 0) / opened["objects"]
    run.check("ids_bound_to_engine_objects", share > 0.9, f"matched={binding.get('matched')} ({share:.1%}) ambiguous={binding.get('ambiguous')} unmatched={binding.get('unmatched')}")
    run.check("deleted_candidate_visible_in_engine_before", zb.call("engine_find", name=DOOMED_OBJECT)["count"] == 1)
    final_position = [x + 120.0, y + 40.0, z]
    camera = {"position": [final_position[0] - 330.0, final_position[1] + 260.0, final_position[2] - 330.0], "target": final_position}
    zb.call("set_camera", **camera)
    time.sleep(1.0)
    before = zb.call("screenshot", name="scenario-before")
    noise = zb.call("screenshot", name="scenario-noise")
    run.check("screenshot_is_current_frame", before["current"] and before["width"] >= 640, f"{before['width']}x{before['height']}")
    noise_level = changed_fraction(before["path"], noise["path"])

    run.step("dodanie, przesunięcie, obrót i usunięcie obiektu")
    rev0 = zb.call("status")["world"]["revision"]
    added = zb.call("add_object", type="zCVob", name=NEW_OBJECT, position=[x, y + 40.0, z], visual=visual)
    new_id = added["id"]
    run.check("add_object", zb.call("get_object", id=new_id)["name"] == NEW_OBJECT, new_id)
    zb.call("move_object", id=new_id, position=[120.0, 0.0, 0.0], relative=True)
    moved = zb.call("get_object", id=new_id)
    run.check("move_object", close(moved["position"], final_position, 0.05), str(moved["position"]))
    zb.call("rotate_object", id=new_id, axis=[0.0, 1.0, 0.0], degrees=40.0)
    rotated = zb.call("get_object", id=new_id)
    r = rotated["rotation"]
    run.check("rotate_object", abs(abs(r[0]) - math.cos(math.radians(40))) < 0.01, str([round(v, 3) for v in r]))
    zb.call("delete_object", id=doomed_id)
    run.check("delete_object", zb.call("find_objects", name_contains=DOOMED_OBJECT)["total_matches"] == 0)
    status = zb.call("status")
    run.check("preview_reported_stale_after_edits", status["preview"]["state"] == "stale" and not status["preview"]["current"], status["preview"]["state"])

    run.step("edycja WayNetu")
    zb.call("add_waypoint", name=NEW_WAYPOINT, position=[x + 90.0, y, z + 90.0])
    zb.call("connect_waypoints", a=anchor["name"], b=NEW_WAYPOINT)
    wp = zb.call("get_waypoint", name=NEW_WAYPOINT)
    run.check("waypoint_added_and_connected", wp["neighbours"] == [anchor["name"]], str(wp["neighbours"]))

    run.step("cofnięcie i ponowienie zmian")
    zb.call("undo")
    run.check("undo_removes_connection", zb.call("get_waypoint", name=NEW_WAYPOINT)["neighbours"] == [])
    zb.call("undo")
    run.check("undo_removes_waypoint", zb.call("list_waypoints", name_contains=NEW_WAYPOINT)["total_matches"] == 0)
    zb.call("undo")
    run.check("undo_restores_deleted_object", zb.call("find_objects", name_contains=DOOMED_OBJECT)["total_matches"] == 1)
    zb.call("redo")
    zb.call("redo")
    zb.call("redo")
    run.check("redo_restores_all", zb.call("find_objects", name_contains=DOOMED_OBJECT)["total_matches"] == 0
              and zb.call("get_waypoint", name=NEW_WAYPOINT)["neighbours"] == [anchor["name"]])
    run.check("revision_advanced", zb.call("status")["world"]["revision"] != rev0)

    run.step("odświeżenie podglądu bez restartu silnika")
    run.timed("second_refresh_preview", zb.call, "refresh_preview")
    status = zb.call("status")
    run.check("preview_current_after_second_refresh", status["preview"]["current"])
    run.check("same_engine_process", status["backends"]["engine_starts"] == 1 and status["backends"]["engine_pid"] == pids[1])
    seen = zb.call("engine_object", id=new_id)
    run.check("engine_shows_new_object", seen["status"] == "matched", json.dumps(seen)[:200])
    if seen["status"] == "matched":
        run.check("engine_position_matches", close(seen["engine"]["position"], final_position, 0.5), str(seen["engine"]["position"]))
        expected_right = [r[0], r[3], r[6]]
        run.check("engine_rotation_matches", close(seen["engine"]["right"], expected_right, 0.01), f"engine={seen['engine']['right']} offline={[round(v, 4) for v in expected_right]}")
    run.check("engine_no_longer_has_deleted_object", zb.call("engine_find", name=DOOMED_OBJECT)["count"] == 0)
    engine_wp = zb.call("engine_waypoint", name=NEW_WAYPOINT)
    run.check("engine_has_new_waypoint", engine_wp["found"] and anchor["name"] in engine_wp["neighbours"], str(engine_wp))
    zb.call("set_camera", **camera)
    time.sleep(1.0)
    after = zb.call("screenshot", name="scenario-after")
    change = changed_fraction(before["path"], after["path"])
    run.check("frame_shows_the_change", change > max(0.25, noise_level * 3), f"changed={change:.1%} of the frame centre, noise={noise_level:.1%}")
    for shot, label in ((before, "before"), (after, "after")):
        shutil.copyfile(shot["path"], run.out_dir / f"{label}.png")
    turned = zb.call("move_camera", turn=90.0)["camera"]
    time.sleep(1.0)
    side = zb.call("screenshot", name="scenario-turned")
    run.check("camera_moves_without_gui", close(turned["position"], camera["position"], 0.5) and changed_fraction(after["path"], side["path"]) > 0.25)

    run.step("zapis świata")
    name = "scenario-" + run.out_dir.name
    saved = run.timed("save_world", zb.call, "save_world", name=name)
    run.check("save_verified", saved["verified"], json.dumps(saved["verification"]))
    run.check("no_unsaved_changes_after_save", not zb.call("status")["world"]["unsaved_changes"])

    run.step("ponowne otwarcie zapisu i sprawdzenie rezultatów")
    run.timed("reopen_saved", zb.call, "open_world", path=saved["path"])
    reopened = [o for o in zb.call("find_objects", name_contains=NEW_OBJECT)["objects"] if o["name"] == NEW_OBJECT]
    run.check("reopened_has_new_object", len(reopened) == 1)
    if reopened:
        again = zb.call("get_object", id=reopened[0]["id"])
        run.check("persistent_id_survives_save", reopened[0]["id"] == new_id, f"{new_id} -> {reopened[0]['id']}")
        run.check("reopened_position", close(again["position"], final_position, 0.05), str(again["position"]))
        run.check("reopened_rotation", close(again["rotation"], r, 0.002))
    run.check("reopened_without_deleted_object", zb.call("find_objects", name_contains=DOOMED_OBJECT)["total_matches"] == 0)
    run.check("reopened_waypoint", zb.call("get_waypoint", name=NEW_WAYPOINT)["neighbours"] == [anchor["name"]])
    run.timed("third_refresh_preview", zb.call, "refresh_preview")
    status = zb.call("status")
    run.check("engine_loads_the_saved_world", status["preview"]["current"] and zb.call("engine_object", id=new_id)["status"] == "matched")
    run.check("still_same_engine_process", status["backends"]["engine_starts"] == 1)

    run.step("awaria backendu offline w trakcie sesji")
    zb.call("move_object", id=new_id, position=[0.0, 25.0, 0.0], relative=True)
    unsaved = zb.call("get_object", id=new_id)["position"]
    workers = child_processes(zb.call("status")["backends"]["offline_pid"])
    run.check("offline_worker_found", len(workers) == 1, str(workers))
    for pid in workers:
        kill_process(pid)
    time.sleep(0.5)
    run.check("unsaved_edit_survives_backend_crash", close(zb.call("get_object", id=new_id)["position"], unsaved, 0.001))
    status = zb.call("status")
    run.check("backend_recovery_reported", status["recoveries"] == 1, f"recoveries={status['recoveries']}")
    zb.call("undo")
    run.check("undo_works_after_recovery", close(zb.call("get_object", id=new_id)["position"], final_position, 0.05))

    run.step("awaria silnika w trakcie sesji")
    crashed_pid = status["backends"]["engine_pid"]
    kill_process(crashed_pid)
    deadline = time.time() + 20  # TerminateProcess jest asynchroniczne
    status = zb.call("status")
    while status["preview"]["state"] != "engine_down" and time.time() < deadline:
        time.sleep(0.3)
        status = zb.call("status")
    run.check("engine_crash_reported", status["preview"]["state"] == "engine_down" and not status["preview"]["current"], status["preview"]["state"])
    try:
        zb.call("screenshot")
        refused = None
    except ApiError as e:
        refused = e.code
    run.check("no_frame_from_dead_engine", refused == "engine_down", str(refused))
    run.timed("refresh_after_engine_crash", zb.call, "refresh_preview")
    status = zb.call("status")
    pids.append(status["backends"]["engine_pid"])
    pids.append(status["backends"]["offline_pid"])
    run.check("preview_recovered_with_new_engine", status["preview"]["current"] and status["backends"]["engine_starts"] == 2
              and status["backends"]["engine_pid"] != crashed_pid)
    run.check("recovered_engine_shows_new_object", zb.call("engine_object", id=new_id)["status"] == "matched")

    run.check("source_world_unchanged", sha256(world) == source_hash)
    if not keep:
        for suffix in ("", ".zbids.json"):
            path = Path(saved["path"] + suffix)
            if path.is_file():
                path.unlink()
    zb.call("close_world", discard=True)
    return pids


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--world", type=Path, default=DEFAULT_WORLD)
    parser.add_argument("--keep-save", action="store_true")
    args = parser.parse_args()
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    if not args.world.is_file():
        sys.exit(f"brak pliku świata: {args.world}")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    stamp = time.strftime("%Y%m%d-%H%M%S")
    out_dir = ROOT / "build" / "app-scenario" / stamp
    out_dir.mkdir(parents=True)
    run = Run(out_dir)

    run.step("uruchomienie ZenBridge")
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    pids, error = [], None
    try:
        hello = json.loads(program.stdout.readline())
        zb = Client(hello["url"], hello["token"])
        run.check("program_started", zb.call("status")["world"] is None)
        pids = scenario(run, zb, args.world, args.keep_save)
        run.step("zamknięcie programu i jego procesów")
        zb.call("shutdown")
        try:
            code = program.wait(timeout=30)
        except subprocess.TimeoutExpired:
            code = None
        run.check("program_exited", code == 0, f"exit={code}")
        time.sleep(1.0)
        left = [pid for pid in pids if pid and process_exists(pid)]
        run.check("no_processes_left", not left, f"checked={pids} left={left}")
        worlds = ROOT / "sandbox/native-regression/game/_work/Data/Worlds"
        left_files = [p.name for p in worlds.glob("ZB_LIVE*.ZEN")]
        run.check("preview_file_removed_from_game", not left_files, str(left_files))
    except Exception as e:
        error = f"{type(e).__name__}: {e}"
        run.check("scenario_completed", False, error)
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=15)

    passed = error is None and all(c["passed"] for c in run.checks)
    result = {"passed": passed, "seconds": round(time.time() - run.started, 1), "timings": run.timings, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    failed = sum(not c["passed"] for c in run.checks)
    print(f"{'PASSED' if passed else 'FAILED'}: {len(run.checks) - failed}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
