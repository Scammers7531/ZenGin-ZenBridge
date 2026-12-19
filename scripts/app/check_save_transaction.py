# Sprawdzenie transakcyjnego zapisu na prawdziwym backendzie zenbridge-offline (bez silnika gry).
# Uruchomienie: ZENBRIDGE_WORK_DIR=<katalog roboczy> build\tools\python\python.exe -I scripts\app\check_save_transaction.py
# Świat źródłowy (OLDWORLD z kopii wyodrębnionej z oryginału) nie jest modyfikowany: backend kopiuje go do katalogu sesji.
import json, subprocess, sys, os
work = os.environ["ZENBRIDGE_WORK_DIR"]
env = dict(os.environ, PYTHONPATH="src/app")
p = subprocess.Popen([sys.executable, "-m", "zenbridge", "stdio"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", env=env, cwd=os.getcwd())
def call(c, **k):
    p.stdin.write(json.dumps({"command": c, "params": k}) + "\n"); p.stdin.flush()
    r = json.loads(p.stdout.readline())
    return r["result"] if r["ok"] else {"_error": r["error"]}
def st():
    w = call("status")["world"]
    return {"rev": w["revision"], "unsaved": w["unsaved_changes"], "undo": w["can_undo"], "redo": w["can_redo"]}
def names():
    return {o["name"] for o in call("find_objects", name_contains="TX_", limit=500)["objects"]}
checks = []
def check(name, ok, info=""):
    checks.append((name, bool(ok))); print(("PASS " if ok else "FAIL ") + name, info, flush=True)
src = "sandbox/worlds/extracted-gothicvdfs/Worlds/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN"
r = call("open_world", path=src, discard=True)
check("open", "_error" not in r, str(r.get("_error", ""))[:200])
base = st()
call("add_object", type="zCVob", name="TX_A", position=[1000, 100, 1000])
call("add_object", type="zCVob", name="TX_B", position=[1100, 100, 1000])
edited = st()
s1 = call("save_world", name="tx_ok1")
check("save_success", "_error" not in s1 and s1.get("verified") is True, str(s1)[:160])
after = st()
check("history_cleared_after_save", after["undo"] is False and after["unsaved"] is False and after["rev"] == edited["rev"], str(after))
call("add_object", type="zCVob", name="TX_C", position=[1200, 100, 1000])
check("edit_after_save", st()["unsaved"] is True and "TX_C" in names())
u = call("undo")
check("undo_after_save_back_to_saved", "_error" not in u and st()["rev"] == after["rev"] and st()["unsaved"] is False and "TX_C" not in names(), str(st()))
dup = call("save_world", name="tx_ok1")
check("overwrite_refused", dup.get("_error", {}).get("code") == "output_exists", str(dup)[:160])
check("refused_overwrite_keeps_state", st()["rev"] == after["rev"] and st()["unsaved"] is False, str(st()))
call("add_object", type="zCVob", name="TX_D", position=[1300, 100, 1000])
dup2 = call("save_world", name="tx_ok1")
check("refused_overwrite_after_edit_no_loss", dup2.get("_error", {}).get("code") == "output_exists" and st()["unsaved"] is True and "TX_D" in names(), str(st()))
u2 = call("undo")
check("undo_after_refused_overwrite", "_error" not in u2 and "TX_D" not in names() and st()["unsaved"] is False, str(st()))
call("shutdown")
print("RESULT", sum(1 for _, ok in checks if ok), "/", len(checks), flush=True)


