#!/usr/bin/env python3
"""Pakuje przenośną wersję ZenBridge offline (zenbridge-offline + dokumentacja + przykłady) do archiwum ZIP.

Użycie: python3 scripts/package-portable.py --exe build/Release/zenbridge-offline.exe --out dist [--name zenbridge-offline-windows-x64]
Nie dołącza danych gry, tajnych danych ani plików spoza repozytorium. Zapisuje SHA256SUMS i uruchamia test dymny
(`--catalog`) spakowanego pliku wykonywalnego przed utworzeniem archiwum.
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = ["docs/OFFLINE_BACKEND.md", "docs/OFFLINE_BACKEND.en.md", "docs/COMMANDS_OFFLINE.md", "docs/SAFETY.md", "docs/SAFETY.en.md",
        "docs/SPACER_PARITY_MATRIX.md", "docs/SPACER_PARITY_MATRIX.en.md", "docs/HANDOVER_OFFLINE_PL.md", "docs/HANDOVER_OFFLINE_EN.md",
        "docs/AI_USAGE.md", "docs/NATIVE_INTEGRATION.md", "docs/NATIVE_INTEGRATION.en.md", "THIRD_PARTY_NOTICES.md", "CHANGELOG.md", "CHANGELOG.en.md"]

README = """ZenBridge offline (wersja przenosna) / ZenBridge offline (portable)

PL: Uruchom `zenbridge-offline.exe` (JSON Lines na stdin/stdout) albo `zenbridge-offline.exe "{\\"command\\":\\"capabilities\\"}"`.
    Zapis swiatow jest eksperymentalny i domyslnie wylaczony; oryginalne pliki nigdy nie sa nadpisywane.
    Dokumentacja: docs/OFFLINE_BACKEND.md, lista polecen: docs/COMMANDS_OFFLINE.md, przyklady: examples/agent/.
EN: Run `zenbridge-offline.exe` (JSON Lines on stdin/stdout) or pass one request as an argument.
    World saving is experimental and off by default; original files are never overwritten.
    Docs: docs/OFFLINE_BACKEND.en.md, commands: docs/COMMANDS_OFFLINE.md, examples: examples/agent/.
Licences of bundled components: THIRD_PARTY_NOTICES.md. No game data is included.
"""


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--out", default="dist")
    ap.add_argument("--name", default="zenbridge-offline-portable")
    args = ap.parse_args()
    if not os.path.isfile(args.exe):
        print("brak pliku wykonywalnego:", args.exe, file=sys.stderr)
        return 2
    smoke = subprocess.run([args.exe, "--catalog"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    if smoke.returncode != 0 or not json.loads(smoke.stdout)["commands"]:
        print("test dymny nie powiodl sie", smoke.stderr, file=sys.stderr)
        return 3
    stage = os.path.join(args.out, args.name)
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    shutil.copy(args.exe, stage)
    for rel in DOCS:
        src = os.path.join(ROOT, rel)
        if os.path.isfile(src):
            dst = os.path.join(stage, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy(src, dst)
    ex = os.path.join(ROOT, "examples", "agent")
    if os.path.isdir(ex):
        shutil.copytree(ex, os.path.join(stage, "examples", "agent"), ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    rev = os.environ.get("GITHUB_SHA") or ""
    if not rev:
        try:
            rev = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT, timeout=20).stdout.strip()
        except Exception:
            rev = "unknown"
    with open(os.path.join(stage, "REVISION.txt"), "w", encoding="utf-8") as f:
        f.write(rev + "\n")
    with open(os.path.join(stage, "README_PORTABLE.txt"), "w", encoding="utf-8") as f:
        f.write(README + "Revision / Rewizja: " + rev + "\n")
    sums = []
    for base, _, files in os.walk(stage):
        for fn in sorted(files):
            p = os.path.join(base, fn)
            sums.append(f"{sha256(p)}  {os.path.relpath(p, stage).replace(os.sep, '/')}")
    with open(os.path.join(stage, "SHA256SUMS"), "w") as f:
        f.write("\n".join(sorted(sums, key=lambda s: s.split('  ')[1])) + "\n")
    zip_path = os.path.join(args.out, args.name + ".zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, files in os.walk(stage):
            for fn in files:
                p = os.path.join(base, fn)
                z.write(p, os.path.join(args.name, os.path.relpath(p, stage)))
    print(zip_path, sha256(zip_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
