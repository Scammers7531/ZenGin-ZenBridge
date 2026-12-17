import json, subprocess, sys, time, os, random
W = os.environ["ZENBRIDGE_WORK_DIR"]
p = subprocess.Popen([sys.executable, "-m", "zenbridge", "stdio"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
def call(c, **k):
    p.stdin.write(json.dumps({"command": c, "params": k}) + "\n"); p.stdin.flush(); r = json.loads(p.stdout.readline()); return r["result"] if r["ok"] else {"_error": r["error"]}
def rss():
    out = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-Process | Where-Object {$_.ProcessName -match 'zenbridge-offline|^python$'} | Measure-Object WorkingSet64 -Sum).Sum/1MB"], capture_output=True, text=True).stdout.strip()
    return round(float(out.replace(",", ".")), 0) if out else -1
call("open_world", path="sandbox/worlds/extracted-gothicvdfs/Worlds/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN")
print("start MB", rss(), flush=True)
random.seed(1)
errors = 0; t0 = time.time()
for rnd in range(1, 6):
    ids = []
    for i in range(300):
        r = call("add_object", type="zCVobLight", name=f"S{rnd}_{i}", position=[random.uniform(-5000, 5000), 100, random.uniform(-5000, 5000)], properties={"range": 500})
        if "_error" in r: errors += 1
        else: ids.append(r["id"])
        if i % 3 == 0 and ids:
            call("set_property", id=ids[-1], field="range", value=700.0)
    for _ in range(150):
        r = call("undo")
        if "_error" in r: errors += 1
    for _ in range(100):
        r = call("redo")
        if "_error" in r: errors += 1
    s = call("save_world", name=f"SOAK{rnd}")
    ok = "_error" not in s and s.get("verified")
    call("open_world", path=f"work/saves/SOAK{rnd}.ZEN" if os.path.exists(f"work/saves/SOAK{rnd}.ZEN") else s.get("path", ""), discard=True) if False else None
    print(f"round {rnd}: save ok={ok} errors={errors} MB={rss()} t={round(time.time()-t0)}s", flush=True)
# error handling probes
print("bad id:", call("get_object", id="vob:99999999")["_error"]["code"])
print("bad cmd:", call("nonexistent")["_error"]["code"])
print("history:", call("history_log", limit=3).get("count", "n/a"))
call("shutdown")
