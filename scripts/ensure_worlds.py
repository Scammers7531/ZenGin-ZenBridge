#!/usr/bin/env python3
"""Zapewnia oryginalne światy Gothica II (OLD/NEW/ADDON WORLD) w katalogu roboczym, bez stałych duplikatów.

Światy nie są przechowywane w repozytorium ani w paczkach. Gdy brakuje któregoś pliku w katalogu roboczym
(domyślnie sandbox/worlds/extracted-gothicvdfs), wypakowuje je z archiwów VDF instalacji gry (`game/`, tylko odczyt)
przez scripts/portable/extract_worlds.py i zapisuje sumy SHA-256 w MANIFEST.txt. Istniejące pliki są tylko sprawdzane.

  python scripts/ensure_worlds.py            # uzupełnij brakujące
  python scripts/ensure_worlds.py --check    # tylko sprawdź (kod 1, gdy czegoś brak)
"""
import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TARGET = ROOT / "sandbox" / "worlds" / "extracted-gothicvdfs"
GAME = ROOT / "game"
# nazwa w extract_worlds.py -> ścieżka względem katalogu docelowego (układ jak w katalogu WORLDS gry)
LAYOUT = {
    "OLDWORLD": Path("Worlds_Addon/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN"),
    "NEWWORLD": Path("Worlds_Addon/_WORK/DATA/WORLDS/NEWWORLD/NEWWORLD.ZEN"),
    "ADDONWORLD": Path("Worlds_Addon/_WORK/DATA/WORLDS/ADDON/ADDONWORLD.ZEN"),
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def missing(target):
    return [name for name, rel in LAYOUT.items() if not (target / rel).is_file()]


def extract(target):
    """Wypakowuje brakujące światy z gry do katalogu tymczasowego w obrębie projektu i przenosi je na miejsce."""
    if not GAME.is_dir():
        sys.exit("brak katalogu gry (game/): nie można wypakować światów")
    work = ROOT / "build" / "ensure-worlds"
    work.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="extract-", dir=work))
    try:
        exe = ROOT / "build" / "integration-x64" / "src" / "offline" / "Release" / "zenbridge-offline.exe"
        if not exe.is_file():
            sys.exit("brak zbudowanego zenbridge-offline.exe (najpierw zbuduj projekt)")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "portable" / "extract_worlds.py"), "--game", str(GAME), "--out", str(out),
                        "--exe", str(exe)], check=True)
        for name, rel in LAYOUT.items():
            dst = target / rel
            if dst.is_file():
                continue
            src = out / f"{name}.ZEN"
            if not src.is_file():
                sys.exit(f"wypakowanie nie zwróciło {name}.ZEN")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
        lines = ["# Światy wypakowane z archiwów gry (tylko odczyt gry); sumy SHA-256"]
        for name, rel in LAYOUT.items():
            lines.append(f"{sha256(target / rel)}  {rel.as_posix()}")
        (target / "MANIFEST.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    finally:
        shutil.rmtree(out, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--target", default=str(DEFAULT_TARGET))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    target = Path(args.target)
    gone = missing(target)
    if args.check:
        print("brak:", gone or "nic")
        return 1 if gone else 0
    if gone:
        print("brakuje:", ", ".join(gone), "- wypakowuję z gry")
        extract(target)
    for name, rel in LAYOUT.items():
        print(f"{name}: {sha256(target / rel)}  {rel.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
