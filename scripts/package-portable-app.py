#!/usr/bin/env python3
"""Buduje kompletne przenośne środowisko ZenBridge w jednym folderze (program, silnik offline, wtyczka, Python, dokumentacja, instalator).

Użycie: python scripts/package-portable-app.py --out dist [--name zenbridge-portable] [--zip]
Wymaga zbudowanych: build/integration-x64 (zenbridge-offline.exe), build/integration-native-x86 (ZenBridgeNative.dll) i build/tools/python.
Nie dołącza danych gry, światów, Union ani plików spoza repozytorium (poza kopią Pythona i zbudowanymi plikami wykonywalnymi).
Po zbudowaniu uruchamia test dymny z gotowego folderu: describe (liczba poleceń) i polecenie na backendzie offline.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import package_guard
import package_output

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "build/integration-x64/src/offline/Release/zenbridge-offline.exe"
PLUGIN = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"
PYTHON = ROOT / "build/tools/python"
DOCS = [
    "README.md", "README.en.md", "THIRD_PARTY_NOTICES.md", "CHANGELOG.md", "CHANGELOG.en.md", "AGENTS.md", "AGENTS.en.md",
    "docs/USER_GUIDE.md", "docs/USER_GUIDE.en.md", "docs/AGENT_GUIDE.md", "docs/AGENT_GUIDE.en.md",
    "docs/APP.md", "docs/APP.en.md", "docs/SAFETY.md", "docs/SAFETY.en.md", "docs/KNOWN_LIMITATIONS.md",
    "docs/SPACER_PARITY_MATRIX.md", "docs/SPACER_PARITY_MATRIX.en.md", "docs/COMMANDS_OFFLINE.md", "docs/OFFLINE_BACKEND.md", "docs/OFFLINE_BACKEND.en.md",
    "docs/NATIVE_INTEGRATION.md", "docs/NATIVE_INTEGRATION.en.md", "docs/INSTALLATION.md", "docs/QUICKSTART.md", "docs/INSTALLER_SAFETY.md", "docs/INSTALLER_SAFETY.en.md",
    "docs/INSTALLATION.en.md", "docs/KNOWN_LIMITATIONS.en.md", "docs/QUICKSTART.en.md", "docs/AI_USAGE.md", "docs/AI_USAGE.en.md",
    "docs/COMPATIBILITY.md", "docs/COMPATIBILITY.en.md", "docs/RC1_GO3_REPORT.md", "docs/RC1_GO3_REPORT.en.md", "docs/RC2_REPORT.md", "docs/RC2_REPORT.en.md", "SECURITY.md", "SECURITY.en.md", "docs/worldbuilder/ROADMAP.md", "docs/worldbuilder/ROADMAP.en.md",
    "docs/RC3_REPORT.md", "docs/RC3_REPORT.en.md", "docs/REPAIR_RC_WORLDS.md", "docs/REPAIR_RC_WORLDS.en.md",
]
REPOSITORY = "https://github.com/Scammers7531/ZenGin-ZenBridge"
OPTIONAL_DOCS = {"docs/USER_GUIDE.md", "docs/USER_GUIDE.en.md", "docs/AGENT_GUIDE.md", "docs/AGENT_GUIDE.en.md"}  # do czasu napisania


def check_no_game_data(out):
    """Publiczny pakiet nie może zawierać zasobów Gothic II. Grę kopiuje z instalacji użytkownika Install-ZenBridge.ps1."""
    package_guard.refuse_game_data(package_guard.scan_folder(out), "folder pakietu")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def copy_tree(src, dst):
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git", "Doc", "test", "tests"), dirs_exist_ok=True)


def revision():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "nieznana"


def link_to_repository(out):
    """Odnośniki do plików spoza pakietu prowadzą do repozytorium w tej samej rewizji, zamiast donikąd. Zwraca liczbę zmienionych."""
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if not commit:
        return 0
    changed = 0
    for rel in DOCS:
        path = out / rel
        if not path.is_file():
            continue

        def target(match):
            nonlocal changed
            link, anchor = match[1], match[2] or ""
            source = (ROOT / rel).parent / link
            if re.match(r"[a-z]+:", link) or (path.parent / link).exists() or not source.exists():
                return match[0]
            changed += 1
            return f"]({REPOSITORY}/blob/{commit}/{source.resolve().relative_to(ROOT).as_posix()}{anchor})"
        text = path.read_bytes().decode("utf-8")
        path.write_bytes(re.sub(r"\]\(([^)\s#]+)(#[^)\s]*)?\)", target, text).encode("utf-8"))
    return changed


def version():
    """Wersja programu z src/app/zenbridge/__init__.py (bez importu)."""
    text = (ROOT / "src/app/zenbridge/__init__.py").read_text(encoding="utf-8")
    return re.search(r'__version__ = "([^"]+)"', text).group(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="dist")
    parser.add_argument("--name", default="zenbridge-portable")
    parser.add_argument("--zip", action="store_true")
    parser.add_argument("--exe", type=Path, default=EXE, help="zenbridge-offline.exe, gdy zbudowano go w innym katalogu (np. drugi worktree)")
    parser.add_argument("--plugin", type=Path, default=PLUGIN)
    parser.add_argument("--python", type=Path, default=PYTHON, help="katalog z python.exe")
    args = parser.parse_args()
    for needed in (args.exe, args.plugin, args.python / "python.exe"):
        if not needed.exists():
            sys.exit(f"brak {needed}: zbuduj najpierw projekt")
    out = package_output.prepare(args.out, args.name, "SHA256SUMS.txt")
    (out / "bin").mkdir(parents=True)
    shutil.copy2(args.exe, out / "bin/zenbridge-offline.exe")
    shutil.copy2(args.plugin, out / "bin/ZenBridgeNative.dll")
    copy_tree(args.python, out / "runtime/python")
    copy_tree(ROOT / "src/app", out / "src/app")
    copy_tree(ROOT / "examples", out / "examples")
    (out / "tools").mkdir()
    shutil.copy2(ROOT / "scripts/portable/extract_worlds.py", out / "tools/extract_worlds.py")
    shutil.copy2(ROOT / "scripts/portable/Install-ZenBridge.ps1", out / "Install-ZenBridge.ps1")
    shutil.copy2(ROOT / "scripts/portable/ZenBridge-PathGuard.ps1", out / "ZenBridge-PathGuard.ps1")
    shutil.copy2(ROOT / "scripts/portable/Install-ZenBridge.cmd", out / "Install-ZenBridge.cmd")
    shutil.copy2(ROOT / "zenbridge.cmd", out / "zenbridge.cmd")
    shutil.copy2(ROOT / "LICENSE", out / "LICENSE")
    copy_tree(ROOT / "third_party/licenses", out / "third_party/licenses")
    if not (out / "runtime/python/LICENSE.txt").is_file():
        sys.exit("brak licencji Pythona w runtime/python")
    for rel in DOCS:
        src = ROOT / rel
        if not src.is_file():
            if rel in OPTIONAL_DOCS:
                continue
            sys.exit(f"brak dokumentu pakietu: {rel}")
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
    print(f"odnośniki do repozytorium: {link_to_repository(out)}")
    (out / "union").mkdir()
    (out / "union/README.txt").write_text(
        "Union 1.0m jest osobnym programem (nie jest dolaczony do ZenBridge).\n"
        "Jesli Twoja gra go nie ma, umiesc tu pliki Union (Data\\Union.vdf, System\\Union.patch, System\\shw32.dll, System\\vdfs32g.dll,\n"
        "System\\VDFS.CFG, System\\msvcp100.dll, System\\msvcr100.dll) w podkatalogach Data i System albo podaj -UnionFrom przy instalacji.\n"
        "Union is a separate program (not bundled): put its files here with the same Data\\ and System\\ layout, or pass -UnionFrom.\n",
        encoding="utf-8")
    (out / "REVISION.txt").write_text(f"{version()} {revision()}\n", encoding="utf-8")

    # Test dymny z gotowego folderu.
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    env.pop("PYTHONPATH", None)
    cmd = [str(out / "runtime/python/python.exe"), "-I", "-c",
           "import sys; sys.path.insert(0, r'%s'); import json, subprocess; p = subprocess.Popen([sys.executable, '-m', 'zenbridge', 'stdio'], "
           "stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8', env=dict(__import__('os').environ, PYTHONPATH=r'%s')); "
           "p.stdin.write(json.dumps({'command': 'describe', 'params': {}}) + '\\n'); p.stdin.flush(); r = json.loads(p.stdout.readline()); "
           "p.stdin.write(json.dumps({'command': 'shutdown', 'params': {}}) + '\\n'); p.stdin.flush(); print(r['result']['command_count'])"
           % (out / "src/app", out / "src/app")]
    smoke = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=str(out))
    if smoke.returncode != 0 or not smoke.stdout.strip().isdigit():
        sys.exit("test dymny (describe) nie powiódł się: " + (smoke.stderr or smoke.stdout)[:400])
    catalog = subprocess.run([str(out / "bin/zenbridge-offline.exe")], input=json.dumps({"command": "capabilities"}) + "\n", capture_output=True, text=True, encoding="utf-8", cwd=str(out))
    if catalog.returncode != 0 or '"ok":true' not in (catalog.stdout or "").replace(" ", ""):
        sys.exit("test dymny (backend offline) nie powiódł się: " + ((catalog.stderr or catalog.stdout) or "")[:400])
    print(f"test dymny: {smoke.stdout.strip()} poleceń API, backend offline odpowiada")

    check_no_game_data(out)
    sums = []
    for path in sorted(out.rglob("*")):
        if path.is_file():
            sums.append(f"{sha256(path)}  {path.relative_to(out).as_posix()}")
    (out / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"folder: {out} ({len(sums)} plików, {size / 1048576:.1f} MB)")
    if args.zip:
        archive = out.parent / f"{args.name}.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted(out.rglob("*")):
                if path.is_file():
                    z.write(path, Path(args.name) / path.relative_to(out))
        package_guard.refuse_game_data(package_guard.scan_zip(archive, args.name), "archiwum ZIP")
        print(f"archiwum: {archive} ({archive.stat().st_size / 1048576:.1f} MB)")


if __name__ == "__main__":
    main()
