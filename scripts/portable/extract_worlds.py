"""Wypakowuje oryginalne światy Gothica II Noc Kruka z archiwów VDF gry do katalogu (tylko odczyt gry).

Używa backendu offline (asset_mount_game + asset_extract). Zapisuje MANIFEST.txt z sumami SHA-256. Uruchamiany przez Install-ZenBridge.ps1.
"""
import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

WORLDS = ("OLDWORLD", "NEWWORLD", "ADDONWORLD")  # z dodatku: Worlds_Addon.vdf ma wyższy priorytet niż Worlds.vdf


def place(source, target):
    """Przenosi source na target. Istniejacy plik o innej tresci (np. swiat zmieniony przez uzytkownika) zostaje obok pod nowa nazwa."""
    if target.exists():
        if hashlib.sha256(target.read_bytes()).digest() == hashlib.sha256(source.read_bytes()).digest():
            source.unlink()
            return
        kept = target.with_name(f"{target.stem}.zachowany-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}{target.suffix}")
        os.rename(target, kept)
        print(f"uwaga: istniejacy {target.name} mial inna tresc; zachowany jako {kept.name}", file=sys.stderr)
    shutil.move(str(source), str(target))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--copy-to", default=None, help="dodatkowy katalog (kopia gry _work/Data/Worlds)")
    parser.add_argument("--exe", default=None)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    exe = Path(args.exe) if args.exe else next((root / c for c in ("bin/zenbridge-offline.exe", "build/integration-x64/src/offline/Release/zenbridge-offline.exe") if (root / c).is_file()), None)
    if not exe:
        sys.exit("brak zenbridge-offline.exe")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    extracted = Path(tempfile.mkdtemp(prefix="zb-extract-", dir=out))  # wlasny, nowy katalog: usuwamy potem tylko jego
    requests = [{"command": "asset_mount_game", "params": {"game_dir": str(Path(args.game))}}]
    requests += [{"command": "asset_extract", "params": {"directory": extracted.name, "contains": name, "extension": "ZEN", "max_files": 10}} for name in WORLDS]
    proc = subprocess.run([str(exe)], input="\n".join(json.dumps(r) for r in requests) + "\n", capture_output=True, text=True, encoding="utf-8", cwd=str(out))
    replies = [json.loads(line) for line in proc.stdout.splitlines() if line.strip().startswith("{")]
    if len(replies) != len(requests) or not all(r.get("ok") for r in replies):
        sys.exit("wypakowanie nie powiodło się: " + json.dumps([r for r in replies if not r.get("ok")])[:400])
    lines = ["# Światy wypakowane z archiwów gry (tylko odczyt gry); sumy SHA-256"]
    for name in WORLDS:
        source = extracted / f"{name}.ZEN"
        if not source.is_file():
            print(f"uwaga: brak {name}.ZEN w archiwach gry", file=sys.stderr)
            continue
        target = out / source.name
        place(source, target)
        lines.append(f"{hashlib.sha256(target.read_bytes()).hexdigest()}  {target.name}")
        if args.copy_to:
            Path(args.copy_to).mkdir(parents=True, exist_ok=True)
            destination = Path(args.copy_to) / target.name
            if destination.exists():
                # Kopia gry dostaje pliki światów tylko do odczytu (atrybut z oryginału); nadpisanie wymaga zdjęcia go w kopii.
                os.chmod(destination, stat.S_IREAD | stat.S_IWRITE)
            shutil.copyfile(target, destination)
        print(f"{target.name}: {target.stat().st_size} B")
    shutil.rmtree(extracted, ignore_errors=True)
    (out / "MANIFEST.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
