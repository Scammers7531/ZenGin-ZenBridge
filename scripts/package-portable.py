#!/usr/bin/env python3
"""Pakuje przenośną wersję ZenBridge offline (zenbridge-offline + dokumentacja + przykłady) do archiwum ZIP.

Użycie: python3 scripts/package-portable.py --exe build/Release/zenbridge-offline.exe --out dist [--name zenbridge-offline-windows-x64]
        [--zenkit-dir reference/ZenKit --json-dir build/_deps/nlohmann_json-src]   # dołącza źródła do odtworzenia kompilacji bez sieci
Nie dołącza danych gry, tajnych danych ani plików spoza repozytorium. Zapisuje SHA256SUMS i uruchamia test dymny
(`--catalog`) spakowanego pliku wykonywalnego przed utworzeniem archiwum.
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import package_guard
import package_output

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = ["docs/OFFLINE_BACKEND.md", "docs/OFFLINE_BACKEND.en.md", "docs/COMMANDS_OFFLINE.md", "docs/SAFETY.md", "docs/SAFETY.en.md",
        "docs/SPACER_PARITY_MATRIX.md", "docs/SPACER_PARITY_MATRIX.en.md", "docs/HANDOVER_OFFLINE_PL.md", "docs/HANDOVER_OFFLINE_EN.md",
        "docs/AI_USAGE.md", "docs/NATIVE_INTEGRATION.md", "docs/NATIVE_INTEGRATION.en.md", "LICENSE", "THIRD_PARTY_NOTICES.md", "CHANGELOG.md", "CHANGELOG.en.md",
        *("third_party/licenses/" + name for name in ("ZenKit-MIT.txt", "libsquish-MIT.txt", "nlohmann-json-MIT.txt"))]

README = """ZenBridge offline (wersja przenosna) / ZenBridge offline (portable)

PL: Uruchom `zenbridge-offline.exe` (JSON Lines na stdin/stdout) albo `zenbridge-offline.exe "{\\"command\\":\\"capabilities\\"}"`.
    Zapis swiatow jest eksperymentalny i domyslnie wylaczony; oryginalne pliki nigdy nie sa nadpisywane.
    Dokumentacja: docs/OFFLINE_BACKEND.md, lista polecen: docs/COMMANDS_OFFLINE.md, przyklady: examples/agent/.
EN: Run `zenbridge-offline.exe` (JSON Lines on stdin/stdout) or pass one request as an argument.
    World saving is experimental and off by default; original files are never overwritten.
    Docs: docs/OFFLINE_BACKEND.en.md, commands: docs/COMMANDS_OFFLINE.md, examples: examples/agent/.
Licences of bundled components: THIRD_PARTY_NOTICES.md. No game data is included.
"""


SOURCE_BUILD_PL = """# Budowanie ze źródeł (bez sieci)

Katalog `source/` zawiera pełne źródła ZenBridge (pliki śledzone przez Git w rewizji z REVISION.txt), ZenKit
w pinowanej rewizji z łatkami `patches/zenkit` (`reference/ZenKit`, bez testów ZenKit i historii Git) oraz nlohmann/json
(`third_party/json`). Wymagane narzędzia: CMake >= 3.20 i kompilator C++20 (Windows: Visual Studio 2022, Linux: GCC/Clang).
Nie są potrzebne dostęp do GitHuba ani pliki z środowiska chmurowego.

Windows (PowerShell): `powershell -File build-from-source.ps1`   Linux/macOS: `./build-from-source.sh`
Wynik: `source/build/src/offline/(Release/)zenbridge-offline(.exe)`; testy: `ctest --test-dir source/build -C Release`.
Gry, światów ani zasobów Gothica pakiet nie zawiera. Licencje: source/THIRD_PARTY_NOTICES.md, source/reference/ZenKit/license.md.
"""

BUILD_PS1 = """$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot 'source')
cmake -S . -B build -G "Visual Studio 17 2022" -A x64 -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_DEFAULT_CMP0091=NEW -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded -DFETCHCONTENT_FULLY_DISCONNECTED=ON
cmake --build build --config Release --parallel 4
ctest --test-dir build -C Release --output-on-failure
"""

BUILD_SH = """#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/source"
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DFETCHCONTENT_FULLY_DISCONNECTED=ON
cmake --build build --parallel
ctest --test-dir build --output-on-failure
"""


def copy_tree_filtered(src, dst, skip_dirs=(".git", "build", "tests", "docs", "examples", "__pycache__")):
    for base, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        rel = os.path.relpath(base, src)
        os.makedirs(os.path.join(dst, rel), exist_ok=True)
        for fn in files:
            if fn == ".git":
                continue
            shutil.copy(os.path.join(base, fn), os.path.join(dst, rel, fn))


def bundle_sources(stage, zenkit_dir, json_dir):
    """Źródła do odtworzenia kompilacji: repozytorium (git ls-files) + ZenKit z łatkami + nlohmann/json."""
    src = os.path.join(stage, "source")
    files = subprocess.run(["git", "ls-files"], capture_output=True, text=True, cwd=ROOT, timeout=60, encoding="utf-8").stdout.splitlines()
    for rel in files:
        p = os.path.join(ROOT, rel)
        if os.path.isfile(p):
            os.makedirs(os.path.dirname(os.path.join(src, rel)) or src, exist_ok=True)
            shutil.copy(p, os.path.join(src, rel))
    if zenkit_dir:
        copy_tree_filtered(zenkit_dir, os.path.join(src, "reference", "ZenKit"), skip_dirs=(".git", "build", "tests", "__pycache__"))
    if json_dir:
        copy_tree_filtered(json_dir, os.path.join(src, "third_party", "json"), skip_dirs=(".git", "build", "tests", "__pycache__", "docs", "benchmarks"))
    with open(os.path.join(stage, "BUILD_FROM_SOURCE.md"), "w", encoding="utf-8") as f:
        f.write(SOURCE_BUILD_PL)
    with open(os.path.join(stage, "build-from-source.ps1"), "w", encoding="utf-8", newline="\n") as f:
        f.write(BUILD_PS1)
    with open(os.path.join(stage, "build-from-source.sh"), "w", encoding="utf-8", newline="\n") as f:
        f.write(BUILD_SH)
    os.chmod(os.path.join(stage, "build-from-source.sh"), 0o755)
    # skrypty testowe także na wierzchu pakietu
    sc = os.path.join(src, "scripts")
    if os.path.isdir(sc):
        shutil.copytree(sc, os.path.join(stage, "scripts"), ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    tp = os.path.join(src, "tests", "offline")
    if os.path.isdir(tp):
        os.makedirs(os.path.join(stage, "tests"), exist_ok=True)
        for fn in os.listdir(tp):
            if fn.endswith(".py"):
                shutil.copy(os.path.join(tp, fn), os.path.join(stage, "tests", fn))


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
    ap.add_argument("--zenkit-dir", default="", help="ZenKit po scripts/fetch-zenkit.sh (dołączany do źródeł)")
    ap.add_argument("--json-dir", default="", help="źródła nlohmann/json (dołączane do źródeł)")
    args = ap.parse_args()
    if not os.path.isfile(args.exe):
        print("brak pliku wykonywalnego:", args.exe, file=sys.stderr)
        return 2
    smoke = subprocess.run([args.exe, "--catalog"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    if smoke.returncode != 0 or not json.loads(smoke.stdout)["commands"]:
        print("test dymny nie powiodl sie", smoke.stderr, file=sys.stderr)
        return 3
    stage = str(package_output.prepare(args.out, args.name, "SHA256SUMS"))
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
    if args.zenkit_dir or args.json_dir:
        bundle_sources(stage, args.zenkit_dir, args.json_dir)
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
    package_guard.refuse_game_data(package_guard.scan_folder(stage), "folder pakietu")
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
    package_guard.refuse_game_data(package_guard.scan_zip(zip_path, args.name), "archiwum ZIP")
    print(zip_path, sha256(zip_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
