#!/usr/bin/env python3
"""Test wspolnego klienta: backend offline (proces) oraz transport plikowy z atrapa backendu natywnego w watku."""
import sys as _s; _s.stderr = _s.stdout
import json, os, sys, tempfile, shutil, threading, time

examples, exe, fixture = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, examples)
from zenbridge_client import connect, ZenBridgeError, BackendUnavailable, replace_file

# 1) Offline przez wspolny klient.
with connect("offline:" + exe) as zb:
    assert zb.info()["backend"] == "offline"
    assert zb.supports("world_summary") and not zb.supports("nie_ma_takiego")
    zb.require("world_summary", "dependency_graph")
    try:
        zb.require("render_view_3d_x")
        raise SystemExit("require powinno zglosic brak")
    except ZenBridgeError as e:
        assert e.code == "unsupported_by_backend" and "render_view_3d_x" in e.details["missing"]
    ses = zb.with_session(fixture)
    assert zb.call("world_summary", session=ses)["vob_count"] >= 1
    ok, err = zb.try_call("get_object", session=ses, id="vob:99999999")
    assert not ok and err["code"] == "unknown_object", err
    ok, err = zb.try_call("world_summary", session="ses_deadbeef_1")
    assert not ok and err["code"] == "unknown_session" and err["details"].get("stale_session") is True, err

# 2) Transport plikowy z atrapa serwera: tylko sprawdza logike klienta (zgodnosc id, normalizacja bledow, czas).
d = tempfile.mkdtemp()
stop = False
def fake_server():
    # Protokol ZenBridgeNative.dll (ZB-18): jedna linia w zenbridge-command.txt, odpowiedz JSON bez `id`.
    cmd, resp = os.path.join(d, "zenbridge-command.txt"), os.path.join(d, "zenbridge-response.json")
    while not stop:
        if not os.path.exists(cmd):
            time.sleep(0.01); continue
        try:
            with open(cmd, encoding="utf-8") as f:
                line = f.read().strip()
            os.remove(cmd)
        except OSError:
            time.sleep(0.01); continue
        name = line.split(" ")[0]
        if name == "backend_info":
            out = {"ok": True, "command": name, "backend": "native", "features": {"ping": True}}
        elif name == "ping":
            out = {"ok": True, "command": name, "engine_thread": True}
        else:
            out = {"ok": False, "command": name, "error": "unknown_command"}  # DLL zwraca blad jako tekst
        tmp = resp + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(out, f)
        replace_file(tmp, resp)
th = threading.Thread(target=fake_server, daemon=True); th.start()
try:
    with connect("native:" + d, timeout=10) as nb:
        assert nb.info()["backend"] == "native"
        assert nb.call("ping")["engine_thread"] is True
        ok, err = nb.try_call("cokolwiek")
        assert not ok and err["code"] == "unknown_command" and err["details"] == {}, err
    stop = True; th.join(2)
    with connect("native:" + d, timeout=0.3) as late:  # brak serwera: czas minie
        try:
            late.call("ping"); raise SystemExit("powinien byc BackendUnavailable")
        except BackendUnavailable:
            pass
finally:
    stop = True
    shutil.rmtree(d, ignore_errors=True)
print("ok")
