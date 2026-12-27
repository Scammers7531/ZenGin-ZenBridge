#!/usr/bin/env python3
"""G-10: stabilnosc pamieci przy powtarzanym przeliczeniu regionu w prawdziwym Gothic II (kopia testowa).

Ten sam dom testowy co scenario_region_light.py. Wykonuje N przeliczen regionu z tym samym pudlem. Po kazdym
przeliczeniu pyta wtyczke o komende "memstat" (tylko odczyt): pamiec prywatna (commit) i PID procesu, w ktorym
przeliczenie sie wykonalo. Wyciek map (zwolnienie pominiete) dawalby stale rosnaca pamiec w tym samym procesie.

Kryteria:
  - kazda iteracja konczy sie poprawnie (compiled=1, remaining_changed_corners=0, remaining_changed_lightmaps=0,
    unrestorable_refs=0, liczba map stala od pierwszej iteracji);
  - PID procesu jest stale ten sam we wszystkich odczytach (pomiar dotyczy jednej instancji gry);
  - od drugiej iteracji wzrost pamieci prywatnej miedzy kolejnymi przeliczeniami jest ponizej MEMORY_STEP_MB.

Wtyczka natywna z build/integration-native-x86 jest na czas przebiegu kopiowana do kopii testowej i przywracana.

  python scripts/app/diag_region_memory.py
"""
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
import region_compare as rc  # noqa: E402

ROOT = sa.ROOT
GAME_DLL = rl.GAME_DLL
NEW_DLL = rl.NEW_DLL
ITERATIONS = 30
WARMUP = 5  # pierwsze przeliczenia wypelniaja pule silnika i cache tekstur (zmierzone 2026-12-20: skok 5,3 MB w iteracji 4)
STEP_MB = 4.0  # skok przydzialu sterty silnika; kontrola pelnego przeliczenia (ZB_MEM_CONTROL=full, 30 iteracji) ma skoki do 3,4 MB
TOTAL_MB = 8.0  # laczny wzrost po rozgrzewce; kontrola pelnego przeliczenia silnika: 7,4 MB w tym samym oknie, region 6,5 MB (2026-12-20). Dokladnym kryterium wycieku jest stala liczba zywych map i kopii cech
NEW_DLL_OVERRIDE = os.environ.get("ZB_MEMTEST_DLL")  # kontrola: inny plik DLL (np. wariant bez zwalniania map)


def audit_of(mem):
    """Pola audytu map swiatla z odpowiedzi memstat (liczone w procesie gry przez wtyczke)."""
    return {"live": mem.get("lightmaps_live"), "referenced": mem.get("lightmaps_referenced"),
            "unreferenced": mem.get("lightmaps_unreferenced"), "dangling": mem.get("lightmaps_dangling"),
            "refcount_low": mem.get("lightmaps_refcount_low"), "refcount_wrong": mem.get("lightmaps_refcount_wrong"), "feature_copies": mem.get("feature_copies"),
            "ctors": mem.get("lightmap_ctors"), "dtors": mem.get("lightmap_dtors")}


def raw_call(command):
    sys.path.insert(0, str(ROOT / "src" / "app"))  # -I ignoruje PYTHONPATH
    from zenbridge.offline_backend import zenbridge_client
    with zenbridge_client.connect("native:" + str(GAME_DLL.parent.parent), timeout=600) as conn:
        return conn.call(command)


def main():
    if os.name != "nt":
        sys.exit("diagnostyka wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-region-light-scenario" / (time.strftime("%Y%m%d-%H%M%S") + "-memory")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(GAME_DLL, backup)
    shutil.copy2(Path(NEW_DLL_OVERRIDE) if NEW_DLL_OVERRIDE else NEW_DLL, GAME_DLL)
    world_hash, ini_hash = sa.sha256(sg.WORLD), sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb = None
    steps = []
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        rl.build_house(run, zb)
        zb.call("refresh_preview")
        white_id = zb.call("find_objects", name_contains="ZB_LIGHT_ROOM1")["objects"][0]["id"]
        zb.call("set_property", id=white_id, field="color", value=[255, 255, 255, 255])
        # Powtorzenia wykonuja sie surowymi poleceniami wtyczki w TYM SAMYM procesie gry: kazde polecenie
        # backendu (compile_lighting) otwiera swiat od nowa i moze zrestartowac grę, wiec nie nadaje sie do pomiaru narostu.
        mem = raw_call("memstat")
        steps.append({"iteration": 0, "stage": "before_region", "pid": mem.get("pid"),
                      "private_mb": mem.get("private_mb"), "world": mem.get("world"), "audit": audit_of(mem)})
        baseline_audit = audit_of(mem)
        run.check("baseline_no_leak_no_dangling", baseline_audit["unreferenced"] == 0 and baseline_audit["dangling"] == 0
                  and baseline_audit["live"] == baseline_audit["referenced"], json.dumps(baseline_audit))
        if os.environ.get("ZB_MEM_CONTROL") == "full":
            # Kontrola: ten sam narost pamieci przy zwyklym PELNYM przeliczeniu (bez regionu i bez naszych zmian),
            # zeby odroznic wlasny wyciek od zachowania silnika.
            control = []
            for i in range(1, ITERATIONS + 1):
                raw_call("compile_light mid")
                control.append(raw_call("memstat")["private_mb"])
            run.measurements["control_full_private_mb"] = control
            print("control_full_private_mb:", control, flush=True)
            run.check("control_full_done", len(control) == ITERATIONS, str(len(control)))
            raise SystemExit(0)  # sprzatanie w finally ponizej
        # ZB_MEM_ALT=1: kolejne przeliczenia na przemian z trzema roznymi pudlami (granice przez wspolne cechy i mapy), w tym samym
        # swiecie bez ponownego wczytania: sprawdza to wielokrotne przestawianie granicy, a nie tylko powtarzanie jednego regionu.
        boxes = [rl.REGION]
        if os.environ.get("ZB_MEM_ALT") == "1":
            boxes += [{"min": [1000, 0, 1000], "max": [1030, 430, 1800]}, {"min": [0, 0, 1000], "max": [500, 430, 1800]}]
        commands = ["compile_light_region " + " ".join(str(v) for v in b["min"] + b["max"]) + " " + rl.QUALITY for b in boxes]

        def dump_of(label):
            path = out_dir / f"dump_{label}.jsonl"
            raw_call(f"light_dump {path}")
            with open(path, encoding="utf-8") as handle:
                return rc.parse_dump(handle)

        baseline_dump = dump_of("baseline")
        run.check("baseline_dump_complete", not rc.completeness_issues(baseline_dump, "baseline"),
                  json.dumps(rc.completeness_issues(baseline_dump, "baseline")[:3]))
        keys = set(baseline_dump["rows"])
        for i in range(1, ITERATIONS + 1):
            started = time.time()
            which = (i - 1) % len(commands)
            eng = raw_call(commands[which])
            mem = raw_call("memstat")
            steps.append({"iteration": i, "stage": "after_region", "pid": mem.get("pid"),
                          "private_mb": mem.get("private_mb"), "world": mem.get("world"),
                          "seconds": round(time.time() - started, 1),
                          "compiled": eng.get("compiled"),
                          "remaining_changed_corners": eng.get("remaining_changed_corners"),
                          "remaining_changed_lightmaps": eng.get("remaining_changed_lightmaps"),
                          "unrestorable_refs": eng.get("unrestorable_refs"),
                          "box": which, "lightmaps": eng.get("inside_maps_after"), "audit": audit_of(mem)})
            audit = audit_of(mem)
            run.check(f"iteration_{i}_no_leak_no_dangling", audit["unreferenced"] == 0 and audit["dangling"] == 0
                      and audit["live"] == audit["referenced"] and audit["refcount_wrong"] == 0,
                      json.dumps(audit))
            run.check(f"iteration_{i}_engine_clean",
                      eng.get("compiled") == 1 and eng.get("remaining_changed_corners") == 0
                      and eng.get("remaining_changed_lightmaps") == 0 and eng.get("unrestorable_refs") == 0,
                      json.dumps({k: eng.get(k) for k in ("compiled", "remaining_changed_corners",
                                                          "remaining_changed_lightmaps", "unrestorable_refs")}))
            # Calosc wnetrza gry po zapisie swiata: zapis rozdziela i laczy cechy oraz zwalnia ich bloki, wiec tu wychodzi
            # uszkodzenie pamieci cech (np. dwa wielokaty na jednym bloku). Geometria, normalne i UV nie zmieniaja sie nigdy.
            for stage, command in (("after_region", None), ("after_save", f"save_world_compiled memchk-{os.getpid()}-{i}.ZEN")):
                if command:
                    saved = raw_call(command)
                    run.check(f"iteration_{i}_save_ok", saved.get("bytes", 0) > 0, json.dumps(saved)[:160])
                now = dump_of(f"{i}_{stage}")
                issues = rc.structure_issues(baseline_dump, now)
                at = rc.attribute_stats(baseline_dump, now, keys, f"iteration {i} {stage}")
                run.check(f"iteration_{i}_{stage}_features_intact", not issues and at["corners"] == len(keys) and at["changed"] == 0,
                          json.dumps({"structure": issues[:3], "attributes": {k: at[k] for k in ("corners", "changed", "max_normal_uv")}}))
        run.measurements["steps"] = steps
        pids = {s["pid"] for s in steps}
        run.check("single_game_process", len(pids) == 1 and None not in pids, json.dumps(sorted(p for p in pids if p)))
        lightmaps = {s["lightmaps"] for s in steps[1:]}
        # Przy przeplatanych pudlach pierwsze odwiedziny pudla widza jeszcze oryginalne mapy swiata wczytanego z ZEN (inna liczba
        # zywych map); po pierwszym pelnym cyklu liczba dla kazdego pudla musi byc stala.
        warm = len(boxes) if len(boxes) > 1 else 0
        by_box = {}
        for s in steps[1:]:
            if s["iteration"] > warm:
                by_box.setdefault(s["box"], set()).add(s["lightmaps"])
        run.check("lightmap_count_stable_per_box", all(len(v) == 1 for v in by_box.values()),
                  json.dumps({k: sorted(v) for k, v in by_box.items()}))
        # Dokladny kryterium wycieku: liczba zywych map (rejestr konstruktorow i destruktorow) po rozgrzewce jest stala,
        # a liczba kopii cech nie rosnie (zamiany sa zastepowane, nie dopisywane).
        live = [s["audit"]["live"] for s in steps[1:]]
        copies = [s["audit"]["feature_copies"] for s in steps[1:]]
        run.measurements["live_lightmaps"] = live
        run.measurements["feature_copies"] = copies
        live_by_box = {}
        for s in steps[1:]:
            if s["iteration"] > warm:
                live_by_box.setdefault(s["box"], set()).add(s["audit"]["live"])
        run.check("live_lightmap_count_constant_per_box", all(len(v) == 1 for v in live_by_box.values()),
                  json.dumps({k: sorted(v) for k, v in live_by_box.items()}))
        run.check("no_foreign_features_left_in_world", all(c == 0 for c in copies), json.dumps(copies[:6]))
        mbs = [s["private_mb"] for s in steps]
        run.measurements["private_mb"] = mbs
        post = mbs[WARMUP:]  # wartosci po rozgrzewce: indeks 0 = iteracja WARMUP
        growth = [round(post[i] - post[i - 1], 2) for i in range(1, len(post))]
        total = round(post[-1] - post[0], 2) if len(post) > 1 else None
        run.measurements["growth_mb_after_warmup"] = growth
        run.measurements["total_growth_mb_after_warmup"] = total
        run.check("memory_has_post_warmup_samples", len(post) >= 5 and None not in post,
                  json.dumps(post))
        run.check("memory_step_growth_bounded", bool(growth) and all(g <= STEP_MB for g in growth),
                  json.dumps(growth))
        run.check("memory_total_growth_bounded", total is not None and total <= TOTAL_MB, json.dumps(total))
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
        for leftover in GAME_DLL.parents[2].rglob(f"memchk-{os.getpid()}-*.ZEN"):
            leftover.unlink()  # zapisy kontrolne iteracji (kopia testowa, odtwarzalne)
        rl.restore_dll(backup, old_hash)
        run.check("previous_dll_restored", sa.sha256(GAME_DLL) == old_hash)
        run.check("source_world_unchanged", sa.sha256(sg.WORLD) == world_hash)
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for s in steps:
        print(json.dumps(s, ensure_ascii=False), flush=True)
    print(f"private_mb: {run.measurements.get('private_mb')}", flush=True)
    print(f"growth_mb_after_warmup: {run.measurements.get('growth_mb_after_warmup')} total: {run.measurements.get('total_growth_mb_after_warmup')}", flush=True)
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} -> {out_dir}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
