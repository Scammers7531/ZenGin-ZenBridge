#!/usr/bin/env python3
"""Uruchamia przyklady dla agentow (examples/agent) na swiecie syntetycznym; kazdy musi zakonczyc sie kodem 0."""
import sys as _s; _s.stderr = _s.stdout  # błędy do pliku wynikowego (run_process przechwytuje tylko stdout)
import os, subprocess, sys, tempfile, shutil

examples, exe, fixture = sys.argv[1], sys.argv[2], sys.argv[3]
tmp = tempfile.mkdtemp()
try:
    out = os.path.join(tmp, "saved.zen")
    for script, extra in (("01_inspect.py", []), ("02_edit_batch.py", []), ("03_waynet_and_lights.py", []), ("04_safe_save.py", ["--out", out])):
        r = subprocess.run([sys.executable, os.path.join(examples, script), "--exe", exe, "--world", fixture] + extra,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, cwd=examples, env=dict(os.environ, PYTHONPATH=examples))
        assert r.returncode == 0, f"{script}: {r.stdout}\n{r.stderr}"
    assert os.path.isfile(out)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("ok")
