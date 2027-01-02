#!/usr/bin/env python3
"""Pełna regresja kandydata do wydania: wszystkie scenariusze po kolei, na jednym wskazanym programie offline.

  set ZENBRIDGE_OFFLINE_EXE=...   (bez tego: build/integration-x64)
  python scripts/app/regression.py build/regression-rc3 [--only wzorzec] [--list]

Wymaga Windows, kopii testowej gry i kilku godzin. Dziennik każdej pozycji i SUMMARY.json leżą w podanym katalogu; ponowne uruchomienie pomija
pozycje zaliczone na tym samym programie, wtyczce i commicie. Każde uruchomienie gry ma włączony dziennik silnika: błąd Fault albo Fatal i każde okno,
które program zamknął, oblewa pozycję, chyba że jest opisane w EXPECTED (oryginalne światy nie zgłaszają żadnego). Oblewa ją też uruchomienie, w którym dziennik
nie odebrał znacznika sondy: pusty dziennik nie dowodzi, że błędów nie było. Zatrzymuje się, gdy na dysku zostaje mniej niż 2 GB.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = Path(os.environ.get("ZENBRIDGE_OFFLINE_EXE") or ROOT / "build/integration-x64/src/offline/Release/zenbridge-offline.exe")
PLUGIN = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"
WORLDS = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS"
REAL = [x for w in ("OLDWORLD/OLDWORLD.ZEN", "NEWWORLD/NEWWORLD.ZEN", "ADDON/ADDONWORLD.ZEN") for x in ("--world", str(WORLDS / w))]
# Najpierw świat testowy dla pozostałych pozycji (scenario_material_group), zapis, odczyt i odzyskiwanie sesji, na końcu najdłuższe pomiary światła i pamięci.
ITEMS = [
    "scenario_material_group.py", "scenario_load_check.py", "scenario_visual_class.py", "scenario_raw_values.py", "scenario.py", "scenario_api_world_edits.py", "scenario_engine_fields.py", "scenario_g07_engine.py",
    "scenario_g07_engine.py --structure", "scenario_concurrency.py", "scenario_stability.py --cycles 5", "scenario_mesh_edits.py",
    "scenario_modder.py", "scenario_acceptance.py", "scenario_editing_tools.py", "scenario_api_engine.py", "scenario_agent.py",
    "scenario_cameras.py", "scenario_npc_zen.py", "scenario_npc.py", "scenario_pfx_dat.py", "scenario_convert_object.py",
    "scenario_generated_assets.py", "scenario_compile_progress.py", "scenario_g20_external_3ds.py",
    "scenario_uncompiled_indoor.py", "scenario_bsp_repair.py", "scenario_material_state.py",
    *[f"suite_{n}.py" for n in ("queries", "editing", "assets", "world", "scripts", "geometry", "params", "refusals")],
    "scenario_time_rain.py", "scenario_rain_hold.py", "scenario_render_view.py", "scenario_view_range.py", "scenario_pfx_preview.py",
    "scenario_geometry.py --only house,uncompiled,edits,materials,occluder,oldworld", "diag_light_sectors.py", "scenario_region_light.py",
    "scenario_region_seam.py", "diag_region_world.py", "diag_region_polygons.py --quality mid --negative-control",
    "diag_region_polygons.py --layout grid --quality mid --negative-control", "diag_region_boundary.py", "diag_region_memory.py",
    "scenario_world_reloads.py --loads 30", "scenario_world_reloads.py --loads 100 --only raw",
    "../acceptance-real-worlds.py", "scenario_geometry.py --only newworld,addonworld",
]


# Pozycja -> komunikaty, które wywołuje celowo. Wpis działa tylko w tej jednej pozycji i zawiera nazwę użytego w niej modelu, więc nie ukryje niczego innego.
MISSING = "(zCVob::SetVisual): could not load visual '{}'"
EXPECTED = {
    "scenario_agent.py": [MISSING.format("ZB_THIS_MODEL_DOES_NOT_EXIST.3DS")],  # podgląd nieistniejącego modelu ma dać czytelny błąd
    "scenario_editing_tools.py": [MISSING.format("ZB_NIE_MA_TAKIEGO.3DS")],  # obiekt z brakującym modelem ma być wykryty
    # zCPFXController: obiekty ZBF_ mają domyślnie pustą nazwę efektu, a pole pfxName dostaje wymyślony tekst, który ma dojść do silnika bez zmian
    "scenario_engine_fields.py": [MISSING.format(".PFX") + " for vobName 'ZBF_", MISSING.format("ZBQ_PFX_NAME.PFX") + " for vobName 'ZBF_"],
    "scenario_generated_assets.py": [MISSING.format("ZBGA_LOOSE.3DS")],  # kontrola: obiekt z samym .MSH, bez .MRM, jest w grze pusty
}


def engine_problems(path, item):
    """{komunikat: ile razy} ze wszystkich uruchomień gry w pozycji, bez komunikatów, które pozycja wywołuje celowo (EXPECTED).

    Uruchomienie bez potwierdzonego dziennika też jest problemem. Wyjątek: gra, którą scenariusz sam zabił (numery uruchomień
    zapisuje scenario_stability.kill_pid) i która nie zdążyła potwierdzić dziennika; jej błędy i okna liczą się jak zwykle,
    a w pozycji musi być choć jedno uruchomienie z potwierdzonym dziennikiem."""
    found, confirmed, excused = {}, 0, 0
    killed = path.with_suffix(".killed")
    killed = {int(x) for x in killed.read_text(encoding="utf-8").split()} if killed.is_file() else set()
    if path.is_file():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
            row = json.loads(line)
            for text, count in [*row["errors"], *[(d, 1) for d in row["dialogs"]]]:
                text = " ".join(text.split())
                if not any(known in text for known in EXPECTED.get(item, ())):
                    found[text] = found.get(text, 0) + count
            probes = row.get("probes") or [(False, "brak sondy")]
            missing = [reason for arrived, reason in probes if not arrived]
            confirmed += not missing
            # Zabicie przerywa co najwyżej ostatnią sondę. Wcześniejsza nieudana oznacza niesprawny dziennik.
            if missing and number in killed and len(missing) == 1 and not probes[-1][0]:
                excused += 1
            else:
                for reason in missing:
                    text = f"niepotwierdzony dziennik silnika: {reason}"
                    found[text] = found.get(text, 0) + 1
    if excused and not confirmed:
        found["niepotwierdzony dziennik silnika: w żadnym uruchomieniu"] = excused
    return found


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("--only", default="")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()
    items = [i for i in ITEMS if args.only in i]
    if args.list:
        return print("\n".join(items))
    args.out.mkdir(parents=True, exist_ok=True)
    summary = args.out / "SUMMARY.json"
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    code = {"commit": commit, "exe": sha(EXE), "plugin": sha(PLUGIN)}
    done = json.loads(summary.read_text(encoding="utf-8")) if summary.is_file() else {}
    env = dict(os.environ, ZENBRIDGE_OFFLINE_EXE=str(EXE), PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    failed = []
    for item in items:
        if done.get(item, {}).get("exit") == 0 and done[item]["code"] == code:
            continue
        if shutil.disk_usage(ROOT).free < 2 * 2**30:
            sys.exit("mniej niż 2 GB wolnego miejsca: przerwano")
        script, *rest = item.split()
        if "acceptance" in script and "real-worlds" in script:
            rest = ["--exe", str(EXE), *REAL, "--save", "--out-dir", str(args.out / "real-worlds"), "--report", str(args.out / "real-worlds.json")]
        started, log = time.time(), args.out / (item.replace("../", "").replace(" ", "_").replace(",", "+").replace(".py", "") + ".log")
        engine = log.with_suffix(".engine.jsonl")
        engine.unlink(missing_ok=True)
        engine.with_suffix(".killed").unlink(missing_ok=True)
        with open(log, "w", encoding="utf-8") as f:
            exit_code = subprocess.run([sys.executable, str(ROOT / "scripts/app" / script), *rest], cwd=ROOT, env=dict(env, ZENBRIDGE_ENGINE_LOG=str(engine)), stdout=f, stderr=subprocess.STDOUT).returncode
        shutil.rmtree(args.out / "real-worlds", ignore_errors=True)
        same = sha(EXE) == code["exe"] and sha(PLUGIN) == code["plugin"]
        lines = [x for x in log.read_text(encoding="utf-8", errors="replace").splitlines() if x.strip()]
        problems = engine_problems(engine, item)
        starts = len(engine.read_text(encoding="utf-8").splitlines()) if engine.is_file() else 0
        if problems and not exit_code:
            exit_code = 90  # scenariusz przeszedł, ale silnik zgłosił błąd: dotąd byłby to wynik fałszywie pozytywny
        done[item] = {"exit": exit_code if same else -1, "game_runs": starts, "engine_errors": problems, "seconds": round(time.time() - started), "last": lines[-1][:200] if lines else "", "code": code}
        summary.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{'PASS' if done[item]['exit'] == 0 else 'FAIL'}  {item}  {done[item]['seconds']} s  uruchomień gry: {starts}  {done[item]['last']}", flush=True)
        for text, count in problems.items():
            print(f"      błąd silnika x{count}: {text[:300]}", flush=True)
        if done[item]["exit"]:
            failed.append(item)
    print(f"{len(items) - len(failed)}/{len(items)} pozycji", "NIEUDANE: " + "; ".join(failed) if failed else "", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
