#!/usr/bin/env python3
"""Kontrola wczytania świata w oryginalnym silniku Gothic II (kopia testowa), bez serwera HTTP.

Wczytuje podany plik .ZEN (podgląd, tak jak robi to aplikacja), zlicza obiekty z vob_dump i sprawdza:
- czy silnik wczytał dokładnie ten plik (suma SHA-256 pliku przekazanego i pliku w slocie silnika),
- ile obiektów widzi silnik (łącznie i wg klasy),
- czy po zatrzymaniu gry wszystkie procesy zadania zakończyły się, a Gothic.ini wrócił do stanu sprzed startu.

Podmienia wtyczkę w kopii testowej na build/ i przywraca poprzednią; oryginalnej instalacji nie dotyka.

  build/tools/python/python.exe -I scripts/app/engine_load_check.py --world <plik.zen> --out <katalog>
"""
import argparse
import collections
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "app"))
from zenbridge.engine_backend import EngineBackend, LIVE_WORLDS  # noqa: E402

GAME = ROOT / "sandbox/native-regression/game"
DLL_IN_GAME = GAME / "System/Autorun/ZenBridgeNative.dll"
NEW_DLL = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"
INI = GAME / "System/Gothic.ini"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--world", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="world")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    world = Path(args.world).resolve()

    saved_dll = DLL_IN_GAME.read_bytes()
    ini_before = sha(INI)
    shutil.copy2(NEW_DLL, DLL_IN_GAME)
    engine = EngineBackend(GAME, NEW_DLL, ROOT / "game")
    result = {"world": world.name, "input_sha256": sha(world)}
    try:
        inp = out / f"input_{args.label}.zen"
        shutil.copyfile(world, inp)  # bez atrybutu "tylko do odczytu" oryginału: zablokowałby na stałe plik podglądu; silnik przenosi plik do katalogu światów; kopia chroni oryginał
        engine.open_world(inp)
        slot = GAME / "_work/Data/Worlds" / LIVE_WORLDS[engine._active_slot]
        result["slot"] = slot.name
        result["slot_matches_input"] = sha(slot) == result["input_sha256"] if slot.exists() else None
        rows = engine.vob_dump()
        result["engine_objects"] = len(rows)
        result["engine_classes_top"] = dict(collections.Counter(v.cls for v in rows).most_common(6))
        (out / f"vobdump_{args.label}.json").write_text(
            json.dumps([{"cls": v.cls, "name": v.name, "pos": list(v.position)} for v in rows], ensure_ascii=False),
            encoding="utf-8")
    finally:
        engine.stop()
        result["stop"] = getattr(engine, "last_stop", None)
        for _ in range(60):
            try:
                DLL_IN_GAME.write_bytes(saved_dll)
                break
            except PermissionError:
                time.sleep(1)
        result["dll_restored"] = sha(DLL_IN_GAME) == hashlib.sha256(saved_dll).hexdigest()
        result["ini_restored"] = sha(INI) == ini_before
        result["ini_backup_left"] = INI.with_name("Gothic.ini.zenbridge-backup").exists()
        (out / f"result_{args.label}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False))
    ok = result.get("slot_matches_input") is True and result["stop"] == {"processes_left": 0} \
        and result["dll_restored"] and result["ini_restored"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
