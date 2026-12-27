#!/usr/bin/env python3
"""G-10: skala i widoczność zmian koloru na granicy regionu, na prawdziwym OLDWORLD (kopia testowa).

Dwa różne zjawiska, mierzone osobno:
  A. Rogi klas mieszanych: róg POZA pudłem dzieli cechę z rogiem w pudle, więc może zmienić kolor. Mierzona jest wielkość zmiany
     (największa różnica kanału, 0..255) względem świata zapisanego przez silnik bez zmiany światła.
  B. Szew: w pudle jest światło przeliczone, poza nim oryginalne. Kontrast to różnica koloru rogu w pudle i rogu poza nim w tym samym
     punkcie i na tej samej powierzchni (iloczyn normalnych > 0,7): w oryginale, po regionie i po pełnym przeliczeniu.
Widoczność: zrzuty z tych samych kamer (8 kierunków) dla oryginału, regionu i pełnego przeliczenia, z progiem szumu z dwóch
zrzutów tego samego stanu. Raport podaje udział pikseli zmienionych o więcej niż 8 i 24 poziomy.

To pomiar, nie test zaliczeniowy: sprawdzenia dotyczą tylko poprawności samego pomiaru.
  python scripts/app/diag_region_boundary.py [--quality vertex,low]
Wynik: build/app-region-boundary/<znacznik>/result.json i zrzuty PNG
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diag_region_polygons as dp  # noqa: E402
import diag_region_world as dw  # noqa: E402
import png_stats  # noqa: E402
import scenario_agent as sa  # noqa: E402
import scenario_geometry as sg  # noqa: E402

# Pudła jak w diag_region_world.py (20261221-124500): gęste skupisko zmian i skupisko przecięte granicą. To przypadki niekorzystne,
# wybrane tam, gdzie przeliczenie najbardziej różni się od oryginału.
BOXES = {"dense_cluster": ([7596.0, 6783.0, 38382.0], [9996.0, 9183.0, 40782.0]), "cluster_cut_by_boundary": ([-17993.0, -275.0, -1935.0], [-16993.0, 725.0, -935.0])}


def spread(values):
    values = sorted(values)
    if not values:
        return {"count": 0}
    pick = lambda q: values[min(len(values) - 1, int(q * len(values)))]  # noqa: E731
    return {"count": len(values), "zero": sum(v == 0 for v in values), "median": pick(0.5), "p90": pick(0.9), "p99": pick(0.99), "max": values[-1],
            "over_8": sum(v > 8 for v in values), "over_24": sum(v > 24 for v in values)}


def seam_pairs(dump, mask):
    """Pary (róg w pudle, róg poza nim) w tym samym punkcie i na tej samej powierzchni."""
    at = {}
    for i in range(dump.n):
        at.setdefault(tuple(round(v, 1) for v in dump.pos[3 * i:3 * i + 3]), []).append(i)
    pairs = []
    for members in at.values():
        inside, outside = [i for i in members if mask[i]], [i for i in members if not mask[i]]
        for i in inside:
            for j in outside:
                if sum(dump.attr[5 * i + k] * dump.attr[5 * j + k] for k in range(3)) > 0.7:
                    pairs.append((i, j))
    return pairs


def gap(dump, i, other, j):
    return max(abs(dump.col[3 * i + k] - other.col[3 * j + k]) for k in range(3))


def pixel_gap(a, b):
    (w, h, bpp, x), (w2, h2, bpp2, y) = png_stats.read_png(a), png_stats.read_png(b)
    if (w, h) != (w2, h2):
        raise ValueError("różne rozmiary zrzutów")
    over8 = over24 = total = worst = 0
    for p in range(0, w * h, 3):  # co trzeci piksel wystarcza do udziałów
        d = max(abs(x[p * bpp + k] - y[p * bpp2 + k]) for k in range(3))
        total += 1
        worst = max(worst, d)
        over8 += d > 8
        over24 += d > 24
    return {"share_over_8": round(over8 / total, 5), "share_over_24": round(over24 / total, 5), "max": worst}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quality", default="vertex,low")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = dp.ROOT / "build" / "app-region-boundary" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash, world_hash, ini_hash = sa.sha256(dp.GAME_DLL), sa.sha256(sg.WORLD), sa.ini_baseline()
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(dp.GAME_DLL, backup)
    shutil.copy2(dp.NEW_DLL, dp.GAME_DLL)
    env = dict(os.environ, PYTHONPATH=str(dp.ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=dp.ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb = None
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])

        def dump(label):
            path = out_dir / f"dump_{label}.jsonl"
            dp.raw_call(f"light_dump {path} --no-maps")
            result = dw.Lean(path)
            path.unlink()
            return result

        def original():
            zb.call("open_world", path=str(sg.WORLD), discard=True)
            zb.call("refresh_preview")

        def cameras(box):
            """Kamery patrzące na środek każdej z 8 krawędzi i ścian pudła z zewnątrz, z góry pod kątem."""
            lo, hi = box
            centre, half = [(a + b) / 2 for a, b in zip(lo, hi)], (hi[0] - lo[0]) / 2
            out = []
            for step in range(8):
                angle = step * math.pi / 4
                edge = [centre[0] + half * math.sin(angle), centre[1], centre[2] + half * math.cos(angle)]
                hit = zb.call("raycast", origin=[edge[0], hi[1] + 500.0, edge[2]], direction=[0, -1, 0])
                if hit.get("hit"):
                    edge[1] = hit["point"][1]
                out.append(([edge[0] + 700.0 * math.sin(angle), edge[1] + 600.0, edge[2] + 700.0 * math.cos(angle)], edge))
            return out

        def shots(label, views):
            paths = []
            for number, (position, target) in enumerate(views):
                zb.call("set_camera", position=position, target=target)
                time.sleep(0.6)
                paths.append(run.keep(zb.call("screenshot", name=f"boundary-{number}")["path"], f"{label}_{number}") or out_dir / f"{label}_{number}.png")
            return paths

        original()
        before = dump("before")
        run.check("baseline_dump_complete", before.n > 100000 and before.bad == 0, str(before.n))
        views = {name: cameras(box) for name, box in BOXES.items()}
        base_shots = {name: shots(f"{name}_original", views[name]) for name in BOXES}
        noise_shots = {name: shots(f"{name}_original_again", views[name]) for name in BOXES}
        # stan odniesienia dla A: ten sam świat zapisany przez silnik bez zmiany światła (zapis sam scala cechy)
        base_name = f"g10-boundary-{os.getpid()}.ZEN"
        dp.raw_call(f"save_world_compiled {base_name}")
        base_path = dp.GAME_DLL.parents[2] / "_work" / "Data" / "Worlds" / base_name
        zb.call("open_world", path=str(base_path), discard=True)
        zb.call("refresh_preview")
        normalised = dump("normalised")
        base_path.unlink(missing_ok=True)

        results = []
        for quality in args.quality.split(","):
            run.step(f"pełne przeliczenie {quality}")
            original()
            zb.call("compile_lighting", quality=quality, timeout=5400)
            zb.call("refresh_preview")
            full = dump(f"full_{quality}")
            run.check(f"{quality}_structure_ok", dw.same_structure(before, full) and dw.same_structure(before, normalised))
            full_shots = {name: shots(f"{name}_{quality}_full", views[name]) for name in BOXES}
            for name, (lo, hi) in BOXES.items():
                run.step(f"region {name} {quality}")
                original()
                zb.call("compile_lighting", quality=quality, region={"min": lo, "max": hi}, feather=0, timeout=5400)
                zb.call("refresh_preview")
                region = dump(f"{name}_{quality}")
                region_shots = shots(f"{name}_{quality}_region", views[name])
                mask, _, _ = dw.region_mask(before, {"min": lo, "max": hi})
                mixed = {i for group in dw.mixed_classes(full, mask) for i in group if not mask[i]}
                others = [i for i in range(before.n) if not mask[i] and i not in mixed]
                pairs = seam_pairs(before, mask)
                row = {"region": name, "quality": quality, "corners_total": before.n,
                       "A_mixed_outside_corners": spread([gap(normalised, i, region, i) for i in mixed]),
                       "A_other_outside_corners_changed": sum(gap(normalised, i, region, i) > 0 for i in others),
                       "B_seam_contrast_original": spread([gap(before, i, before, j) for i, j in pairs]),
                       "B_seam_contrast_region": spread([gap(region, i, region, j) for i, j in pairs]),
                       "B_seam_contrast_full": spread([gap(full, i, full, j) for i, j in pairs]),
                       "inside_change_vs_original": spread([gap(before, i, region, i) for i in range(before.n) if mask[i]]),
                       "views": [{"view": v, "noise": pixel_gap(base_shots[name][v], noise_shots[name][v]), "region_vs_original": pixel_gap(base_shots[name][v], region_shots[v]),
                                  "full_vs_original": pixel_gap(base_shots[name][v], full_shots[name][v])} for v in range(8)]}
                results.append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
                run.check(f"{name}_{quality}_measured", row["B_seam_contrast_region"]["count"] > 0 and len(mixed) > 0, f"par na szwie {len(pairs)}, rogów mieszanych poza pudłem {len(mixed)}")
        run.measurements["results"] = results
    except Exception as e:  # zapis wyniku nawet przy błędzie
        run.check("diagnostic_completed", False, f"{type(e).__name__}: {e}"[:600])
    finally:
        try:
            if zb:
                zb.call("shutdown")
        except Exception:  # noqa: BLE001
            pass
        try:
            program.wait(timeout=120)
        except subprocess.TimeoutExpired:
            program.kill()
        time.sleep(1)
        shutil.copy2(backup, dp.GAME_DLL)
        run.check("previous_dll_restored", sa.sha256(dp.GAME_DLL) == old_hash)
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
        run.check("source_world_unchanged", sa.sha256(sg.WORLD) == world_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} -> {out_dir}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
