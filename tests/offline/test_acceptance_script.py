#!/usr/bin/env python3
"""Regresja skryptu acceptance-real-worlds.py: limit czasu CLI i unikalne nazwy wyników (etap 8, pkt 7)."""
import sys as _s; _s.stderr = _s.stdout  # błędy do pliku wynikowego (run_process przechwytuje tylko stdout)
import json, os, shutil, stat, subprocess, sys, tempfile

script, exe = sys.argv[1], sys.argv[2]
fixture = sys.argv[3]  # świat syntetyczny
tmp = tempfile.mkdtemp()
try:
    for d in ("a", "b"):
        os.makedirs(os.path.join(tmp, d))
        shutil.copy(fixture, os.path.join(tmp, d, "w.zen"))
    # 1) CLI, które nie odpowiada: skrypt kończy się w rozsądnym czasie i zgłasza błąd.
    if os.name == "nt":
        slow = os.path.join(tmp, "slow.bat")
        with open(slow, "w") as f:
            f.write("@echo off\r\nping -n 12 127.0.0.1 >nul\r\n")
    else:
        slow = os.path.join(tmp, "slow.py")
        with open(slow, "w") as f:
            f.write("#!%s\nimport time\ntime.sleep(60)\n" % sys.executable)
        os.chmod(slow, os.stat(slow).st_mode | stat.S_IEXEC)
    r = subprocess.run([sys.executable, script, "--exe", slow, "--world-dir", tmp, "--timeout", "2",
                        "--report", os.path.join(tmp, "r1.json")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    assert r.returncode == 1, r.stdout + r.stderr
    rep = json.load(open(os.path.join(tmp, "r1.json")))
    assert rep["passed"] == 0 and rep["total"] == 2
    assert rep["worlds"][0]["checks"]["open"]["error"]["code"] == "cli_timeout"
    # 2) Dwa światy o tej samej nazwie pliku dają dwa różne pliki wynikowe.
    out = os.path.join(tmp, "out")
    r = subprocess.run([sys.executable, script, "--exe", exe, "--world-dir", tmp, "--save", "--out-dir", out,
                        "--report", os.path.join(tmp, "r2.json")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    outs = [x for x in os.listdir(out) if x.endswith(".zb.zen")]
    assert len(outs) == 2, outs
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("ok")
