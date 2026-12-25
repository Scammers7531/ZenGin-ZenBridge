#!/usr/bin/env python3
"""Pamięć przy wielokrotnej podmianie dużych światów w jednym procesie gry (audyt A-03).

Na przemian wczytuje OLDWORLD i NEWWORLD przez wtyczkę i po każdym wczytaniu pobiera mem_report: pamięć prywatną, zajęte bloki stert,
wolne miejsce wewnątrz stert (fragmentacja), pamięci podręczne zasobów, żywe obiekty klas i największy wolny obszar adresów.
Porównywane są zawsze wizyty w tym samym świecie. Trend liczy regresja po rozgrzewce, a nie różnica dwóch dowolnych punktów.

Części:
  raw      --loads wczytań wprost przez wtyczkę (najkrótsza droga, największa liczba podmian),
  program  te same światy przez open_world i refresh_preview programu (kamera, powiązania, kopiowanie plików),
  control  kontrola negatywna: wtyczka nie sprząta po silniku; te same progi muszą wtedy zgłosić błąd.
Progi: przed poprawką z 2026-12-25 silnik gubił ok. 28 MB na wizytę (atlasy lightmap i informacje dialogowe), po niej 0,04-0,3 MB.

  python scripts/app/scenario_world_reloads.py [--loads 30] [--only raw,program,control] [--blocks]
--blocks: histogram bloków według typu na początku i na końcu, do szukania źródła wzrostu.
Wynik: build/app-world-reloads/<znacznik>/result.json
"""
import argparse
import json
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diag_light_sectors as dl  # noqa: E402
import scenario_agent as sa  # noqa: E402
import scenario_geometry as sg  # noqa: E402
import scenario_material_state as ms  # noqa: E402

ROOT = sa.ROOT
FILES = {"oldworld": ("ZB_NEG_MEMO.ZEN", sg.WORLD), "newworld": ("ZB_NEG_MEMN.ZEN", sg.NEWWORLD)}
MAX_PRIVATE_MB_PER_VISIT = 1.0  # pamięć prywatna procesu (z fragmentacją)
MAX_BUSY_MB_PER_VISIT = 0.25  # zajęte bloki stert: tu widać każdy wyciek, bez szumu fragmentacji
MAX_TOTAL_MB = 25.0  # pierwsza wizyta po rozgrzewce a ostatnia
WARMUP = 3  # wczytania na świat, w których silnik dopiero zapełnia pamięci podręczne


def slope(values):
    """Nachylenie prostej najmniejszych kwadratów (na krok)."""
    n = len(values)
    if n < 2:
        return 0.0
    mx, my = (n - 1) / 2, sum(values) / n
    return sum((i - mx) * (v - my) for i, v in enumerate(values)) / sum((i - mx) ** 2 for i in range(n))


def report(run, label, blocks=False):
    path = run.out_dir / f"{label}.jsonl"
    dl.raw_call(f"mem_report {path}" + (" blocks" if blocks else ""), timeout=900)
    out = {"heaps": [], "caches": {}, "classes": {}, "blocks": Counter()}
    for line in path.read_text(encoding="latin-1").splitlines():
        row = json.loads(line)
        kind = row.pop("kind")
        if kind == "process":
            out.update(row)
        elif kind == "heap":
            out["heaps"].append(row)
        elif kind == "cache":
            out["caches"][row["class"]] = row
        elif kind == "class":
            out["classes"][row["class"]] = (row["living"], row["size"])
        elif kind == "block":
            out["blocks"][(row["vtable"], row["size"])] = row["count"]
    out["busy"] = sum(h["busy"] for h in out["heaps"])
    out["busy_blocks"] = sum(h["busy_blocks"] for h in out["heaps"])
    out["free_inside"] = sum(h["free_inside"] for h in out["heaps"])
    out["cache_bytes"] = sum(c["bytes"] for c in out["caches"].values())
    if not blocks:
        path.unlink()
    return out


def load_row(run, label, n, total, world, started, blocks):
    seconds = round(time.time() - started, 1)
    r = report(run, f"{label}{n:03d}_{world}", blocks)
    r.update(n=n, world=world, seconds=seconds)
    print(f"{label} {n + 1:3d}/{total} {world} {seconds:5.1f} s  prywatna {r['private'] / 1e6:7.1f} MB  bloki {r['busy'] / 1e6:7.1f}  "
          f"wolne w stertach {r['free_inside'] / 1e6:6.1f}  zasoby {r['cache_bytes'] / 1e6:6.1f}  wolny obszar {r['free_largest'] / 1e6:6.0f}", flush=True)
    return r


def raw_loads(run, label, loads, blocks=False):
    for name, source in FILES.values():
        (ms.GAME_WORLDS / name).write_bytes(source.read_bytes())  # bez atrybutu tylko do odczytu
    pid, rows = dl.raw_call("memstat")["pid"], []
    for n in range(loads):
        world = list(FILES)[n % 2]
        started = time.time()
        answer = dl.raw_call(f"open {FILES[world][0]}", timeout=900)
        if answer["loaded_world"].upper() != FILES[world][0][:-4]:
            raise RuntimeError(f"nie wczytano {world}: {answer}")
        rows.append(load_row(run, label, n, loads, world, started, blocks and n in (2 * WARMUP, 2 * WARMUP + 1, loads - 2, loads - 1)))
    run.check(f"{label}_same_game_process", dl.raw_call("memstat")["pid"] == pid)
    return rows


def part_raw(run, zb, args):
    problems = judge(run, "raw", raw_loads(run, "raw", args.loads, args.blocks))
    run.check(f"raw_{args.loads}_reloads_memory_is_stable", not problems, "; ".join(problems))
    for size in args.sample:
        print("próbka", size, dl.raw_call(f"mem_sample {size} {run.out_dir / f'sample{size}.jsonl'}"), flush=True)


def part_program(run, zb, args):
    pid, rows, loads = dl.raw_call("memstat")["pid"], [], 14
    for n in range(loads):
        world = list(FILES)[n % 2]
        started = time.time()
        zb.call("open_world", path=str(FILES[world][1]), discard=True)
        zb.call("refresh_preview")
        rows.append(load_row(run, "program", n, loads, world, started, False))
    run.check("program_same_game_process", dl.raw_call("memstat")["pid"] == pid)
    problems = judge(run, "program", rows)
    run.check("program_14_reloads_memory_is_stable", not problems, "; ".join(problems))


def part_control(run, zb, args):
    dl.raw_call("mem_reclaim off")
    problems = judge(run, "control", raw_loads(run, "control", 14))
    run.check("control_engine_leak_is_detected", len(problems) >= 4, "; ".join(problems))


def judge(run, label, rows):
    """Trend pamięci po rozgrzewce, osobno dla każdego świata. Zwraca przekroczone progi."""
    keep = ("n", "world", "seconds", "private", "busy", "busy_blocks", "free_inside", "cache_bytes", "free_largest", "handles")
    out = run.measurements[label] = {"loads": [{k: r[k] for k in keep} for r in rows]}
    problems = []
    for world in FILES:
        visits = [r for r in rows if r["world"] == world][WARMUP:]
        if len(visits) < 4:
            problems.append(f"{world}: za mało wizyt do oceny trendu ({len(visits)})")
            continue
        trend = {k: round(slope([r[k] for r in visits]) / 1e6, 3) for k in ("private", "busy", "free_inside", "cache_bytes")}
        total = round((visits[-1]["private"] - visits[0]["private"]) / 1e6, 1)
        steps = len(visits) - 1
        first, last = visits[0]["classes"], visits[-1]["classes"]
        grown = {c: round((last.get(c, (0, 0))[0] - first.get(c, (0, 0))[0]) / steps, 2) for c in set(first) | set(last)}
        out[world] = {"mb_per_visit": trend, "total_private_mb": total, "visits": len(visits), "classes": len(last),
                      "objects_per_visit": {c: v for c, v in sorted(grown.items(), key=lambda kv: -abs(kv[1])) if abs(v) >= 0.2}}
        print(label, world, out[world], flush=True)
        if trend["private"] > MAX_PRIVATE_MB_PER_VISIT:
            problems.append(f"{world}: pamięć prywatna +{trend['private']} MB na wizytę")
        if trend["busy"] > MAX_BUSY_MB_PER_VISIT:
            problems.append(f"{world}: zajęte bloki +{trend['busy']} MB na wizytę")
        if total > MAX_TOTAL_MB:
            problems.append(f"{world}: łącznie +{total} MB")
        if visits[0]["blocks"] and visits[-1]["blocks"]:
            delta = {k: visits[-1]["blocks"][k] - visits[0]["blocks"][k] for k in set(visits[0]["blocks"]) | set(visits[-1]["blocks"])}
            top = sorted(delta.items(), key=lambda kv: -abs(kv[1] * kv[0][1]))[:40]
            out[world]["block_growth"] = [{"vtable": k[0], "size": k[1], "count": v, "bytes": v * k[1]} for k, v in top]
    return problems


PARTS = {"raw": part_raw, "program": part_program, "control": part_control}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--loads", type=int, default=30)
    parser.add_argument("--only", default=",".join(PARTS))
    parser.add_argument("--blocks", action="store_true")
    parser.add_argument("--sample", type=int, nargs="*", default=[], help="rozmiary bloków, których zawartość zapisać na końcu części raw")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build/app-world-reloads" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    ini_hash = sa.ini_baseline()
    shutil.copyfile(dl.NEW_DLL, dl.GAME_DLL)
    for name in args.only.split(","):
        program = ms.Program()
        try:
            zb = program.start()  # każda część w nowym procesie gry
            zb.call("open_world", path=str(sg.WORLD))
            zb.call("refresh_preview")
            PARTS[name](run, zb, args)
        except Exception as e:
            run.check(f"{name}_completed", False, f"{type(e).__name__}: {e}")
        finally:
            try:  # zwykłe zamknięcie przywraca Gothic.ini
                if program.process and program.process.poll() is None:
                    run.check(f"{name}_program_exited", program.stop() == 0)
            finally:
                program.kill()
            for file, _ in FILES.values():
                (ms.GAME_WORLDS / file).unlink(missing_ok=True)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "only": getattr(args, "only", None), "seconds": round(time.time() - run.started, 1), "plugin_sha256": sa.sha256(dl.NEW_DLL),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
