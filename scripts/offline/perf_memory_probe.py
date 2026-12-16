#!/usr/bin/env python3
"""Pomiar czasu i pamieci backendu offline na prawdziwym swiecie (kopia, zrodlo tylko do odczytu).

Mierzy (Windows, GetProcessMemoryInfo; bez zewnetrznych pakietow):
  - czas open_world (w tym dopasowanie ID: pole id_table.mode/matched),
  - pamiec procesu (WorkingSet, PeakWorkingSet) po otwarciu,
  - czas i pamiec duzego wsadu (N dodan) z cofnieciem (rollback_to), powtorzony K razy,
  - czas zapisu save_experimental (BIN_SAFE, z weryfikacja) do nowego pliku w katalogu wyjsciowym.

Wynik: JSON (--report). Nie zmienia pliku zrodlowego.

Uzycie:
  python scripts/offline/perf_memory_probe.py --exe <zenbridge-offline.exe> --source <ZEN> --out-dir <dir> --report <json> [--batch 2500] [--cycles 3]
"""
import argparse, ctypes, ctypes.wintypes as wt, json, os, subprocess, sys, time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t)]


def children_of(pid):
    """Procesy potomne (bezposrednie) przez Toolhelp; zenbridge-offline.exe to nadzorca, a praca idzie w dziecku."""
    TH32CS_SNAPPROCESS = 0x00000002
    class PE(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
                    ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wt.DWORD), ("szExeFile", ctypes.c_wchar * 260)]
    snap = ctypes.windll.kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    out = []
    try:
        e = PE(); e.dwSize = ctypes.sizeof(PE)
        ok = ctypes.windll.kernel32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.th32ParentProcessID == pid and e.th32ProcessID != pid:
                out.append(e.th32ProcessID)
            ok = ctypes.windll.kernel32.Process32NextW(snap, ctypes.byref(e))
    finally:
        ctypes.windll.kernel32.CloseHandle(snap)
    return out


def mem_of_one(pid):
    # PROCESS_QUERY_INFORMATION | PROCESS_VM_READ; kody zwrotu sprawdzane.
    h = ctypes.windll.kernel32.OpenProcess(0x0400 | 0x0010, False, pid)
    if not h:
        raise OSError(f"OpenProcess nie powiodlo sie dla pid={pid} (kod {ctypes.GetLastError()})")
    try:
        c = PROCESS_MEMORY_COUNTERS()
        c.cb = ctypes.sizeof(c)
        if not ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(c), c.cb):
            raise OSError(f"GetProcessMemoryInfo nie powiodlo sie (kod {ctypes.GetLastError()})")
    finally:
        ctypes.windll.kernel32.CloseHandle(h)
    return c


def mem_of(pid):
    """Suma working set i commit dla procesu i jego potomkow (praca backendu jest w dziecku)."""
    pids = [pid] + children_of(pid)
    ws = peak = commit = 0
    for q in pids:
        c = mem_of_one(q)
        ws += c.WorkingSetSize; peak += c.PeakWorkingSetSize; commit += c.PagefileUsage
    return {"working_set_mb": round(ws / 2**20, 1), "peak_working_set_mb": round(peak / 2**20, 1),
            "commit_mb": round(commit / 2**20, 1), "processes": len(pids)}


class Cli:
    def __init__(self, exe):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")

    def call(self, command, params):
        self.p.stdin.write(json.dumps({"protocol": 1, "command": command, "params": params}) + "\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def close(self):
        try:
            self.p.stdin.close()
        finally:
            self.p.wait()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--source", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--batch", type=int, default=2500)
    ap.add_argument("--cycles", type=int, default=3)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
    res = {"source": args.source, "batch": args.batch, "cycles": args.cycles, "steps": []}

    cli = Cli(args.exe)
    try:
        t0 = time.perf_counter()
        o = cli.call("open_world", {"path": os.path.abspath(args.source)})
        t_open = time.perf_counter() - t0
        sid = o["result"]["session"]
        res["open"] = {"seconds": round(t_open, 3), "id_table": o["result"].get("id_table"), "vob_count": o["result"].get("vob_count")}
        res["steps"].append({"step": "open", **mem_of(cli.p.pid)})

        for k in range(args.cycles):
            cli.call("begin_edit", {"session": sid})
            t1 = time.perf_counter()
            for i in range(args.batch):
                cli.call("add_object", {"session": sid, "type": "zCVob", "name": f"PERF_{k}_{i}", "position": [float(i), 0.0, 0.0]})
            t_add = time.perf_counter() - t1
            res["steps"].append({"step": f"batch_{k}_added", "seconds": round(t_add, 3), **mem_of(cli.p.pid)})
            t2 = time.perf_counter()
            cli.call("rollback_edit", {"session": sid})
            cnt = cli.call("world_summary", {"session": sid}).get("result", {}).get("vob_count")
            res.setdefault("vob_count_after_rollback", []).append(cnt)
            t_rb = time.perf_counter() - t2
            res["steps"].append({"step": f"batch_{k}_rolled_back", "seconds": round(t_rb, 3), **mem_of(cli.p.pid)})

        out = os.path.abspath(os.path.join(args.out_dir, "PERF_SAVE.ZEN"))
        if os.path.exists(out):
            os.remove(out)
        t3 = time.perf_counter()
        s = cli.call("save_experimental", {"session": sid, "output": out, "enabled": True, "format": "binsafe", "backup_dir": os.path.abspath(os.path.join(args.out_dir, "backup"))})
        t_save = time.perf_counter() - t3
        res["save"] = {"seconds": round(t_save, 3), "ok": s.get("ok"), "differences": (s.get("result", {}).get("verification") or {}).get("differences"),
                       "error": (s.get("error") or {}).get("code")}
        res["steps"].append({"step": "save", **mem_of(cli.p.pid)})
    finally:
        cli.close()

    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("open_s", res["open"]["seconds"], "save_s", res["save"]["seconds"], "save_ok", res["save"]["ok"], "diff", res["save"]["differences"])
    for st in res["steps"]:
        print(st["step"], st.get("seconds", ""), st["working_set_mb"], "MB ws / peak", st["peak_working_set_mb"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
