#!/usr/bin/env python3
"""Weryfikacja G-07 w oryginalnym silniku Gothic II (kopia testowa sandbox/native-regression).

Kopia NEWWORLD w sandbox/g07-engine ma osiem obiektów zCPFXControler przepisanych na zCTouchAnimate (ta sama
długość nazwy). ZenKit nie zna tej klasy, więc pomija te obiekty; silnik Gothica ją zna.
Scenariusz:
1. Backend offline: nazwy kontrolerów z oryginalnego NEWWORLD (sandbox/worlds), otwarcie kopii, zapis przez
   G-07 (save_experimental z weryfikacją), ponowne otwarcie wyniku. Klasa ma zostać zachowana, a weryfikacja bez różnic.
2. Silnik Gothic II (kopia testowa, aktualna wtyczka z build/): wczytanie kopii źródłowej i wyniku, a dla każdej
   nazwy engine_find musi znaleźć obiekt w obu wersjach.
Oryginalnej instalacji Gothica ani oryginalnych światów nie dotyka; podmienia wtyczkę w kopii testowej i ją przywraca.

  python scripts/app/scenario_g07_engine.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402  (Client, Run, sha256, WORLD, INI, ApiError)

ROOT = sa.ROOT
GAME_DLL = ROOT / "sandbox/native-regression/game/System/Autorun/ZenBridgeNative.dll"
NEW_DLL = ROOT / "build/integration-native-x86/Release/ZenBridgeNative.dll"
OFFLINE = Path(os.environ.get("ZENBRIDGE_OFFLINE_EXE") or ROOT / "build/integration-x64/src/offline/Release/zenbridge-offline.exe")
ENGINE_SRC = ROOT / "sandbox/g07-engine/NEWWORLD_TOUCHANIM.ZEN"
STRUCTURAL = "--structure" in sys.argv  # zmiana struktury znanych VOb-ów przed zapisem (dodanie i usunięcie)
# Klasyczny NEWWORLD (nie Addon): z niego powstała kopia testowa, więc nazwy i punkt odniesienia muszą być stąd.
CLASSIC_WORLD = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds/_WORK/DATA/WORLDS/NEWWORLD/NEWWORLD.ZEN"
CLASS_NAME = "zCTouchAnimate"
ORIGINAL_CLASS = "zCPFXControler"  # pisownia z pliku; ta sama długość co CLASS_NAME, więc układ pliku się nie zmienia


def ensure_engine_source():
    """Odtwarza kopię wejściową z klasycznego NEWWORLD, gdy jej nie ma. Oryginalny świat jest tylko czytany."""
    if ENGINE_SRC.exists():
        return "istniała"
    old, new = ORIGINAL_CLASS.encode("ascii"), CLASS_NAME.encode("ascii")
    data = CLASSIC_WORLD.read_bytes()
    hits = data.count(old)
    if len(old) != len(new) or hits != 8 or new in data:
        raise RuntimeError(f"nieoczekiwany świat źródłowy: {hits} wystąpień {ORIGINAL_CLASS}")
    ENGINE_SRC.parent.mkdir(parents=True, exist_ok=True)
    ENGINE_SRC.write_bytes(data.replace(old, new))
    return f"utworzona, {hits} zamian"


class Offline:
    """Minimalny klient protokołu JSON zenbridge-offline (jedna linia na polecenie)."""

    def __init__(self):
        self.proc = subprocess.Popen([str(OFFLINE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")

    def call(self, command, **params):
        self.proc.stdin.write(json.dumps({"protocol": 1, "command": command, "params": params}) + "\n")
        self.proc.stdin.flush()
        reply = json.loads(self.proc.stdout.readline())
        if not reply.get("ok"):
            raise RuntimeError(f"{command}: {reply.get('error')}")
        return reply["result"]

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=60)
        finally:
            if self.proc.poll() is None:
                self.proc.kill()


STRUCT_ADDED = "G07_STRUCT_NEW"  # obiekt dodany w sesji przed zapisem (zmiana struktury znanych VOb-ów)


def offline_part(run, out_dir):
    """Zwraca listę nazw kontrolerów z oryginału; zapisuje kopię wynikową i raport zapisu.

    Zmiana struktury: przed zapisem dodajemy znany VOb i usuwamy nazwany znany liść. Jednostki nieznanej klasy
    (kontrolery) muszą zostać na miejscu, a silnik ma widzieć dodany obiekt i nie widzieć usuniętego.
    """
    names = []
    src = Offline()
    try:
        opened = src.call("open_world", path=str(CLASSIC_WORLD), isolated_check=False)
        controllers = []
        offset = 0
        while True:  # backend nazywa klasę zCPFXController (w pliku zCPFXControler, 14 znaków)
            page = src.call("find_vobs", session=opened["session"], limit=1000, offset=offset)
            controllers += [o for o in page["objects"] if o["type"] == "zCPFXController"]
            if not page.get("has_more"):
                break
            offset += 1000
        controllers = list({o["id"]: o for o in controllers}.values())  # strony mogą się nakładać
        names = sorted({o["name"] for o in controllers if o["name"]})
        src.call("close_world", session=opened["session"])
    finally:
        src.close()
    run.measurements["original_pfx_controllers"] = len(controllers)
    run.measurements["original_pfx_controllers_named"] = len(names)
    run.check("original_has_eight_controllers", len(controllers) == 8, f"{len(controllers)} obiektów")
    run.check("named_controllers_present", len(names) >= 1, f"{len(names)} nazw (bez nazwy: {len(controllers) - len(names)})")

    out_path = out_dir / "NEWWORLD_TOUCHANIM_saved.ZEN"
    backup_dir = out_dir / "backups"
    off = Offline()
    try:
        opened = off.call("open_world", path=str(ENGINE_SRC), isolated_check=False)
        run.check("engine_copy_reports_unknown_class", CLASS_NAME in json.dumps(opened.get("unknown_classes", [])),
                  json.dumps(opened.get("unknown_classes", []))[:200])
        removed_name = None
        if STRUCTURAL:
            off.call("begin_edit", session=opened["session"])
            off.call("add_object", session=opened["session"], type="zCVob", name=STRUCT_ADDED, position=[0.0, 0.0, 0.0])
            page = off.call("find_vobs", session=opened["session"], name_contains="", limit=1000)
            for obj in page["objects"]:
                if obj["children_count"] == 0 and obj["name"] and obj["name"] != STRUCT_ADDED:
                    off.call("remove_object", session=opened["session"], id=obj["id"], recursive=False)
                    removed_name = obj["name"]
                    break
            target = next(o for o in off.call("unknown_objects", session=opened["session"])["objects"] if o["name"] in names and o["position"])
            moved = [target["position"][0], target["position"][1] + 777.0, target["position"][2]]
            off.call("set_unknown_field", session=opened["session"], object=target["object"], field="position", value=moved)
            run.measurements["moved_unknown"] = {"name": target["name"], "from": target["position"], "to": moved}
            off.call("commit_edit", session=opened["session"])
            run.check("structure_changed_before_save", removed_name is not None, f"usunięty liść: {removed_name}")
        saved = off.call("save_experimental", session=opened["session"], output=str(out_path), enabled=True,
                         backup_dir=str(backup_dir))
        run.measurements["save"] = saved
        run.check("save_verification_no_differences", saved["verification"]["differences"] == 0,
                  json.dumps(saved["verification"])[:200])
        run.check("unknown_objects_preserved_on_save", saved.get("unknown_objects", {}).get("unknown_objects") == 8
                  and CLASS_NAME in json.dumps(saved.get("unknown_objects", {}).get("classes", {})),
                  json.dumps(saved.get("unknown_objects", {}))[:200])
        off.call("close_world", session=opened["session"])
        reopened = off.call("open_world", path=str(out_path), isolated_check=False)
        run.check("saved_copy_keeps_unknown_class", CLASS_NAME in json.dumps(reopened.get("unknown_classes", [])),
                  json.dumps(reopened.get("unknown_classes", []))[:200])
        off.call("close_world", session=reopened["session"])
    finally:
        off.close()
    return names, out_path, (removed_name if STRUCTURAL else None)


def engine_part(run, names, out_path, removed_name=None):
    """Silnik Gothic II: każda nazwa kontrolera musi istnieć w wczytanej kopii źródłowej i w wyniku zapisu."""
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        # Punkt odniesienia: te same nazwy w nietkniętym NEWWORLD (tylko odczyt; plik źródłowy nie jest zmieniany).
        zb.call("open_world", path=str(CLASSIC_WORLD))
        zb.call("refresh_preview")
        baseline = {name: zb.call("engine_find", name=name)["count"] for name in names}
        run.measurements["engine_find_original"] = baseline
        run.check("engine_finds_named_controllers_in_original", all(c >= 1 for c in baseline.values()), json.dumps(baseline)[:200])
        counts = {}
        extra = [STRUCT_ADDED] + ([removed_name] if removed_name else [])
        for label, path in (("source", ENGINE_SRC), ("saved", out_path)):
            zb.call("open_world", path=str(path))
            zb.call("refresh_preview")
            found = {}
            for name in names:
                found[name] = zb.call("engine_find", name=name)["count"]
            if STRUCTURAL:
                edited = run.measurements["moved_unknown"]
                spots = [o["position"] for o in zb.call("engine_find", name=edited["name"])["objects"]]
                near = lambda p: any(max(abs(a - b) for a, b in zip(p, q)) < 1.0 for q in spots)  # noqa: E731
                run.check(f"engine_position_of_the_edited_unknown_object_{label}", near(edited["to"]) == (label == "saved") and near(edited["from"]) == (label == "source"), f"{edited} {spots[:4]}")
                for name in extra:
                    found[name] = zb.call("engine_find", name=name)["count"]
            counts[label] = found
            run.measurements[f"engine_find_{label}"] = found
            run.check(f"engine_loads_all_named_objects_{label}", all(found[name] >= 1 for name in names),
                      json.dumps(found)[:200])
        controllers_same = all(counts["source"][n] == counts["saved"][n] for n in names)
        run.check("engine_sees_same_objects_in_saved_copy", controllers_same,
                  "identyczne liczniki kontrolerów" if controllers_same else json.dumps(counts)[:200])
        if STRUCTURAL:
            run.measurements["engine_struct_counts"] = {"source": {n: counts["source"][n] for n in extra},
                                                        "saved": {n: counts["saved"][n] for n in extra}}
            run.check("engine_sees_added_object_after_structure_change", counts["saved"][STRUCT_ADDED] == 1 and counts["source"][STRUCT_ADDED] == 0,
                      json.dumps(run.measurements["engine_struct_counts"])[:200])
            if removed_name:
                run.check("engine_no_longer_sees_removed_leaf", counts["saved"][removed_name] == counts["source"][removed_name] - 1,
                          f"{removed_name}: źródło {counts['source'][removed_name]}, wynik {counts['saved'][removed_name]}")
        zb.call("shutdown")
        program.wait(timeout=60)
    except Exception as e:  # wynik zapisujemy nawet przy błędzie
        run.check("engine_scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=15)


def main():
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-g07-engine-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(GAME_DLL, backup)
    shutil.copy2(NEW_DLL, GAME_DLL)
    run.check("dll_swapped_in_test_copy", sa.sha256(GAME_DLL) == sa.sha256(NEW_DLL))
    world_hash = sa.sha256(CLASSIC_WORLD)
    ini_hash = sa.ini_baseline()
    try:
        run.measurements["engine_source"] = ensure_engine_source()
        names, out_path, removed_name = offline_part(run, out_dir)
        engine_part(run, names, out_path, removed_name)
    except Exception as e:
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        shutil.copy2(backup, GAME_DLL)
        run.check("previous_dll_restored", sa.sha256(GAME_DLL) == old_hash)
    run.check("source_world_unchanged", sa.sha256(CLASSIC_WORLD) == world_hash)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)

    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, "
          f"{result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
