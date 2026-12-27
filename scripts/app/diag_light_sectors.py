#!/usr/bin/env python3
"""F05: reguła STATIC_LIGHT_NO_PORTAL kontra silnik (zCVob::GetSectorNameVobIsIn), czyli to samo pytanie, które zadaje Spacer.

Dla światów skompilowanych (dom outdoor i indoor zbudowany od zera, NEWWORLD) porównuje:
  - silnik: każde światło statyczne i jego sektor (plugin: `vob_sectors <plik>`; pusta nazwa = silnik zwrócił nullptr),
  - backend offline: findings reguły STATIC_LIGHT_NO_PORTAL (BSP z pliku).
Zgodność musi być pełna: światło bez sektora wg silnika <=> zgłoszone przez regułę. Każda rozbieżność jest wypisana (pierwsze
wpisy) i oznacza błąd w interpretacji węzłów sektora w backendzie.

  python scripts/app/diag_light_sectors.py [--worlds house_outdoor,house_indoor,newworld]
Wynik: build/app-light-sectors/<znacznik>/result.json
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402
import scenario_geometry as sg  # noqa: E402
import scenario_region_light as rl  # noqa: E402

ROOT = sa.ROOT
GAME_DLL, NEW_DLL = rl.GAME_DLL, rl.NEW_DLL


def raw_call(command, timeout=600):
    sys.path.insert(0, str(ROOT / "src" / "app"))
    from zenbridge.offline_backend import zenbridge_client
    with zenbridge_client.connect("native:" + str(GAME_DLL.parent.parent), timeout=timeout) as conn:
        return conn.call(command)


def key(name, position):
    return (name.upper(), round(position[0], 1), round(position[1], 1), round(position[2], 1))


def compare(run, zb, label, out_dir):
    """Porównanie reguły z silnikiem dla każdego światła statycznego.

    Silnik (zCVob::GetSectorNameVobIsIn) pyta o PIERWSZY liść obiektu z listy liści, do których obiekt jest podpięty (zasięg światła
    obejmuje wiele liści), a reguła pyta o liść w pozycji światła (to, co światło oznacza dla użytkownika). Rozbieżność jest
    "wyjaśniona", gdy światło leży w liściu sektora (reguła: jest w sektorze), a silnik zwrócił null, bo pierwszy liść obiektu
    leży poza liśćmi tego sektora; każda inna rozbieżność jest błędem reguły."""
    path = out_dir / f"vob_sectors_{label}.tsv"
    dump_path = out_dir / f"sector_dump_{label}.jsonl"
    run.measurements[f"{label}_sector_dump"] = raw_call(f"sector_dump {dump_path}")
    response = raw_call(f"vob_sectors {path}")
    run.check(f"{label}_engine_dump_ok", path.exists() and response.get("total", 0) > 0, json.dumps(response))
    sector_leaves = {}
    for line in dump_path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["kind"] == "sector" and row["name"]:  # sektor bez nazwy (indoor) silnik nie zgłasza jako sektora
            sector_leaves[row["name"]] = {n[1] for n in row["nodes"] if n[0] == 1}
    engine = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split("\t")
        if len(parts) < 13 or parts[5] != "1" or parts[6] != "1":
            continue
        # kolumna 12: czy silnik zwrócił wskaźnik (sektor bez nazwy, jak w trybie indoor, to nadal sektor)
        engine[key(parts[1], [float(parts[2]), float(parts[3]), float(parts[4])])] = {"sector": parts[7], "has_sector": parts[12] == "1", "probe_leaf": int(parts[10]), "first_leaf": int(parts[11]),
                                                                                    "leaf_count": int(parts[9]), "position": [float(parts[2]), float(parts[3]), float(parts[4])]}
    no_sector_engine = {k for k, v in engine.items() if not v["has_sector"]}
    rules = zb.call("check_spacer_rules", rules=["STATIC_LIGHT_NO_PORTAL"], limit=100000)
    flagged_ids = {i["id"] for i in rules["findings"] if i["rule"] == "STATIC_LIGHT_NO_PORTAL"}
    lights, offset = {}, 0
    while True:
        page = zb.call("find_objects", type="zCVobLight", limit=500, offset=offset)
        for o in page["objects"]:
            lights[o["id"]] = key(o["name"], o["position"])
        offset += len(page["objects"])
        if not page["objects"] or offset >= page["total_matches"]:
            break
    flagged = {lights[i] for i in flagged_ids if i in lights}
    only_engine = sorted(no_sector_engine - flagged)  # silnik: brak sektora, reguła: w sektorze
    only_rule = sorted(flagged - no_sector_engine)    # reguła: poza sektorem, silnik: ma sektor
    located = {}
    if only_engine:
        points = [engine[k]["position"] for k in only_engine]
        for k, l in zip(only_engine, zb.call("bsp_summary", locate=points)["locate"]):
            located[k] = l
    explained, unexplained = [], []
    for k in only_engine:
        l = dict(located[k])
        l["sectors"] = [n for n in l["sectors"] if n]
        leaves = set().union(*[sector_leaves.get(n, set()) for n in l["sectors"]]) if l["sectors"] else set()
        # reguła widzi sektor, a pierwszy liść obiektu w silniku jest poza nim, mimo że liść w pozycji światła należy do sektora
        ok = bool(l["sectors"]) and engine[k]["probe_leaf"] in leaves and engine[k]["first_leaf"] not in leaves and engine[k]["leaf_count"] > 1 and l["leaf_ordinal"] == engine[k]["probe_leaf"]
        (explained if ok else unexplained).append({"light": list(k), "engine_probe_leaf": engine[k]["probe_leaf"], "engine_first_leaf": engine[k]["first_leaf"],
                                                    "engine_leaf_count": engine[k]["leaf_count"], "offline_leaf": l["leaf_ordinal"], "offline_sectors": l["sectors"]})
    run.measurements[label] = {"engine_total": response.get("total"), "engine_static_lights": len(engine), "engine_in_sector": len(engine) - len(no_sector_engine),
                               "engine_no_sector": len(no_sector_engine), "rule_flagged": len(flagged), "only_engine": len(only_engine), "only_rule": len(only_rule),
                               "explained_by_first_leaf": explained, "unexplained": unexplained, "examples_only_rule": [list(k) for k in only_rule[:5]]}
    run.check(f"{label}_has_static_lights", len(engine) > 0, str(len(engine)))
    run.check(f"{label}_rule_never_flags_a_light_the_engine_places_in_a_sector", not only_rule, json.dumps(only_rule[:5]))
    run.check(f"{label}_every_disagreement_is_the_documented_first_leaf_case", not unexplained, json.dumps(unexplained[:3]))
    return run.measurements[label]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worlds", default="house_outdoor,house_indoor,newworld")
    args = parser.parse_args()
    if os.name != "nt":
        sys.exit("diagnostyka wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-light-sectors" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(GAME_DLL, backup)
    shutil.copy2(NEW_DLL, GAME_DLL)
    ini_hash = sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb = None
    saved_paths = []
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        for world in args.worlds.split(","):
            run.step(world)
            if world.startswith("house"):
                rl.build_house(run, zb, mode="indoor" if world.endswith("indoor") else "outdoor", lighting="low")
            elif world == "newworld":
                zb.call("open_world", path=str(sa.WORLD), discard=True)
            elif world == "newworld_saved":
                # ten sam świat po zapisie przez ZenBridge i ponownym otwarciu: sektory nie mogą się zmienić (zapis nie zmienia indeksów)
                zb.call("open_world", path=str(sa.WORLD), discard=True)
                saved = zb.call("save_world", name=f"light-sectors-{os.getpid()}")
                run.check("newworld_saved_verified", saved["verified"], json.dumps(saved.get("verification", {}))[:200])
                zb.call("open_world", path=saved["path"], discard=True)
                saved_paths.append(saved["path"])
            preview = zb.call("refresh_preview")
            run.check(f"{world}_loaded_in_engine", preview["preview"]["current"], json.dumps(preview["preview"])[:200])
            compare(run, zb, world, out_dir)
    except Exception as e:  # zapis wyniku nawet przy błędzie
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        if zb is not None:
            try:
                zb.call("shutdown")
            except Exception:
                pass
        try:
            program.wait(timeout=120)
        except subprocess.TimeoutExpired:
            program.kill()
        for path in saved_paths:
            for leftover in Path(path).parent.glob(Path(path).stem + ".ZEN*"):
                leftover.unlink(missing_ok=True)
        rl.restore_dll(backup, old_hash)
        run.check("previous_dll_restored", sa.sha256(GAME_DLL) == old_hash)
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} -> {out_dir}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
