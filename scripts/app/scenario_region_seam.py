#!/usr/bin/env python3
"""A-04: szew oświetlenia regionalnego na prawdziwym OLDWORLD (kopia testowa), z pasem przejściowym i bez niego.

Przypadek celowo niekorzystny: w miejscu, gdzie jest najwięcej map świateł, dochodzi mocne światło o zasięgu większym niż region. Na granicy regionu
nowe światło jest więc nadal wyraźnie jaśniejsze od starego.

Porównywane stany tego samego świata: przed zmianą, pełne przeliczenie, region z feather=0 (kontrola: szew MUSI być widoczny w pomiarze)
i region z pasem przejściowym. Wszystko czytane z silnika po zapisie i ponownym wczytaniu świata. Sprawdzane:
  - kontrast na granicy (rogi i mapy świateł po obu stronach wspólnej krawędzi) nie większy niż w oryginale,
  - wnętrze regionu równe pełnemu przeliczeniu, świat poza pasem bez zmian,
  - przebieg w pasie zgodny ze wzorem policzonym tutaj niezależnie od wtyczki,
  - wynik oznaczony jako roboczy: save_world final=true i mod_build odmawiają, a pełne przeliczenie to zdejmuje.

  python scripts/app/scenario_region_seam.py
Wynik: build/app-region-seam/<znacznik>/result.json i zrzuty PNG
"""
import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diag_region_boundary as rb  # noqa: E402
import diag_region_polygons as dp  # noqa: E402
import diag_region_world as dw  # noqa: E402
import scenario_agent as sa  # noqa: E402
import scenario_geometry as sg  # noqa: E402

RADIUS, FEATHER, LIGHT_RANGE = 500.0, 400.0, 2000.0


class Dump(dw.Lean):
    """Zwarty zrzut rogów razem z mapami świateł."""

    def __init__(self, path):
        super().__init__(path)
        self.maps, self.texs, self.map_of = {}, {}, {}
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                if '"kind"' not in line:
                    continue
                row = json.loads(line)
                if row["kind"] == "tex":
                    self.texs[row["tex_id"]] = (row["w"], row["h"], row["pitch"], base64.b64decode(row["px"])) if int(row["readable"]) else None
                elif row["kind"] == "map":
                    self.maps[row["map_id"]] = (row["tex_id"], [float(v) for v in row["origin"]], [float(v) for v in row["up"]], [float(v) for v in row["right"]])
                elif row["kind"] == "poly" and int(row["map"]):
                    self.map_of[int(row["poly"])] = row["map_id"]
        self.corners = {}
        for i in range(self.n):
            self.corners.setdefault(self.poly[i], []).append(i)

    def point(self, i):
        return self.pos[3 * i:3 * i + 3]

    def lightmap(self, poly, p):
        """Kolor mapy świateł wielokąta w punkcie, z interpolacją dwuliniową jak na karcie. None bez mapy."""
        if poly not in self.map_of:
            return None
        tex, origin, up, right = self.maps[self.map_of[poly]]
        if self.texs.get(tex) is None:
            return None
        w, h, pitch, px = self.texs[tex]
        d = [a - b for a, b in zip(p, origin)]
        x, y = sum(a * b for a, b in zip(d, right)) * w - 0.5, sum(a * b for a, b in zip(d, up)) * h - 0.5
        x0, y0, size = int(x // 1), int(y // 1), pitch // w
        out = [0.0, 0.0, 0.0]
        for yy, ky in ((y0, 1 - (y - y0)), (y0 + 1, y - y0)):
            for xx, kx in ((x0, 1 - (x - x0)), (x0 + 1, x - x0)):
                at = min(max(yy, 0), h - 1) * pitch + min(max(xx, 0), w - 1) * size
                if size == 2:
                    v = px[at] | px[at + 1] << 8
                    c = ((v >> 11 & 31) * 255 / 31, (v >> 5 & 63) * 255 / 63, (v & 31) * 255 / 31)
                else:
                    c = (px[at + 2], px[at + 1], px[at])
                for a in range(3):
                    out[a] += c[a] * kx * ky
        return out


    def step(self, poly):
        """Krok jednego teksela mapy w świecie: (wzdłuż u, wzdłuż v)."""
        tex, _, up, right = self.maps[self.map_of[poly]]
        w, h, _, _ = self.texs[tex]
        return [[c / sum(v * v for v in axis) / n for c in axis] for axis, n in ((right, w), (up, h))]


def worst(a, b):
    return max(abs(x - y) for x, y in zip(a, b))


def nearest(a, b, poly, p):
    """Różnica dwóch map w punkcie z dokładnością do jednego teksela: każde przeliczenie inaczej pakuje atlas, więc siatka tekseli się przesuwa."""
    return min(worst(x.lightmap(poly, [c + i * u + j * v for c, u, v in zip(p, *x.step(poly))]), y.lightmap(poly, p)) for x, y in ((a, b), (b, a)) for i in (-1, 0, 1) for j in (-1, 0, 1))


def beyond(a, b, poly, p, reach=1.5):
    """O ile kolor mapy `a` w punkcie wychodzi poza zakres kolorów mapy `b` w promieniu `reach` teksela.

    Przy krawędzi cienia sąsiednie teksele różnią się o dziesiątki poziomów, więc samo przesunięcie siatki daje tam dużą różnicę w punkcie,
    ale kolor mieści się w zakresie sąsiedztwa. Inaczej policzone światło z tego zakresu wychodzi."""
    value, u, v = a.lightmap(poly, p), *b.step(poly)
    steps = [reach * k / 3 for k in range(-3, 4)]
    around = [b.lightmap(poly, [c + i * x + j * y for c, x, y in zip(p, u, v)]) for i in steps for j in steps]
    return max(max(min(c[k] for c in around) - value[k], value[k] - max(c[k] for c in around), 0.0) for k in range(3))


def grown(lo, hi, by):
    return [v - by for v in lo], [v + by for v in hi]


def edges_across(dump, inside):
    """Wspólne krawędzie wielokątów z mapami świateł po obu stronach granicy, na tej samej powierzchni."""
    at = {}
    for poly, ids in dump.corners.items():
        if poly not in dump.map_of:
            continue
        for a, b in zip(ids, ids[1:] + ids[:1]):
            pa, pb = tuple(round(v, 1) for v in dump.point(a)), tuple(round(v, 1) for v in dump.point(b))
            at.setdefault((min(pa, pb), max(pa, pb)), []).append((poly, a))
    out = []
    for (pa, pb), users in at.items():
        for p, i in users:
            for q, j in users:
                if p in inside and q not in inside and sum(dump.attr[5 * i + k] * dump.attr[5 * j + k] for k in range(3)) > 0.7:
                    out.append((p, q, [(x + y) / 2 for x, y in zip(pa, pb)]))
    return out


def weight(p, lo, hi, feather):
    d = min(min(v - a, b - v) for v, a, b in zip(p, lo, hi))
    t = min(max(d / feather, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quality", default="low")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = dp.ROOT / "build" / "app-region-seam" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash, world_hash, ini_hash = sa.sha256(dp.GAME_DLL), sa.sha256(sg.WORLD), sa.ini_baseline()
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(dp.GAME_DLL, backup)
    shutil.copy2(dp.NEW_DLL, dp.GAME_DLL)
    env = dict(os.environ, PYTHONPATH=str(dp.ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=dp.ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb, saved = None, []
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])

        def dump(label):
            path = out_dir / f"dump_{label}.jsonl"
            dp.raw_call(f"light_dump {path}")
            result = Dump(path)
            path.unlink()
            return result

        def refused(command, **params):
            try:
                zb.call(command, **params)
            except Exception as e:  # noqa: BLE001
                return "light_not_final" in str(e)
            return False

        zb.call("open_world", path=str(sg.WORLD), discard=True)
        zb.call("refresh_preview")
        before = dump("before")
        cells = {}
        for poly in before.map_of:
            p = before.point(before.corners[poly][0])
            cells.setdefault(tuple(int(v // 1000) for v in p), []).append(p)
        crowd = max(cells.values(), key=len)
        centre = [sum(p[a] for p in crowd) / len(crowd) for a in range(3)]
        lo, hi = grown(centre, centre, RADIUS)
        out_lo, out_hi = grown(lo, hi, FEATHER)
        run.check("place_with_lightmaps_found", len(crowd) > 50, f"{len(crowd)} wielokątów z mapami wokół {[round(v) for v in centre]}")

        def light():
            zb.call("open_world", path=str(sg.WORLD), discard=True)
            zb.call("add_object", type="zCVobLight", position=[centre[0], centre[1] + 150, centre[2]], name="SEAM_LIGHT", properties={"range": LIGHT_RANGE, "is_static": True})

        views = [([out_lo[0] - 200, out_hi[1], out_lo[2] - 200], centre), ([centre[0], centre[1] + 900, centre[2] - 1300], centre), ([out_hi[0] + 100, centre[1] + 500, out_hi[2] + 100], centre)]

        def shots(label):
            paths = []
            for number, (position, target) in enumerate(views):
                zb.call("set_camera", position=position, target=target)
                time.sleep(0.6)
                paths.append(run.keep(zb.call("screenshot", name=f"seam-{number}")["path"], f"{label}_{number}"))
            return paths

        shots("before")
        states, seconds = {}, {}
        for label, params in (("full", {}), ("again", {}), ("sharp", {"region": {"min": lo, "max": hi}, "feather": 0}), ("soft", {"region": {"min": lo, "max": hi}, "feather": FEATHER})):
            run.step(f"oświetlenie: {label}")
            light()
            answer = zb.call("compile_lighting", quality=args.quality, timeout=5400, **params)
            seconds[label] = answer["seconds"]
            zb.call("refresh_preview")
            states[label] = dump(label)
            shots(label)
            run.check(f"{label}_structure_ok", dw.same_structure(before, states[label]))
            changed_maps = before.map_of.keys() ^ states[label].map_of.keys()  # silnik sam decyduje, które ściany dostają mapę
            run.measurements[f"{label}_map_presence_changed"] = len(changed_maps)
            run.check(f"{label}_final_flag", answer["lighting"]["final"] is (label in ("full", "again")), json.dumps(answer["lighting"], ensure_ascii=False)[:200])
            if label == "soft":
                run.check("soft_no_unreadable_maps", answer["engine"]["feather"]["unreadable"] == 0 and answer["engine"]["feather"]["texels"] > 0, json.dumps(answer["engine"]["feather"]))
                run.check("final_save_refused", refused("save_world", name="SEAM_FINAL", final=True))
                saved.append(Path(zb.call("save_world", name=f"SEAM_{os.getpid()}")["path"]))
                run.check("mod_build_refused", refused("mod_build", name="SeamMod", world=str(saved[0])))
                reopened = zb.call("open_world", path=str(saved[0]))
                run.check("reopened_world_still_not_final", reopened["lighting"]["final"] is False)
        full, again, sharp, soft = (states[k] for k in ("full", "again", "sharp", "soft"))

        def corner_seam(state, box):
            mask, _, _ = dw.region_mask(before, {"min": box[0], "max": box[1]})
            pairs = rb.seam_pairs(before, mask)
            return [max(0, rb.gap(state, i, state, j) - rb.gap(before, i, before, j)) for i, j in pairs]

        def map_seam(state, box):
            mask, _, _ = dw.region_mask(before, {"min": box[0], "max": box[1]})
            inside = {before.poly[i] for i in range(before.n) if mask[i]}
            out = []
            for p, q, middle in edges_across(before, inside):
                a, b, c, d = state.lightmap(p, middle), state.lightmap(q, middle), before.lightmap(p, middle), before.lightmap(q, middle)
                if a and b and c and d:
                    out.append(max(0.0, worst(a, b) - worst(c, d)))
            return out

        # Przyrost kontrastu względem oryginału na granicy: ostra granica regionu i zewnętrzna granica pasa.
        seams = {"sharp_corners": corner_seam(sharp, (lo, hi)), "sharp_maps": map_seam(sharp, (lo, hi)), "soft_corners": corner_seam(soft, (out_lo, out_hi)), "soft_maps": map_seam(soft, (out_lo, out_hi)),
                 "soft_corners_at_region": corner_seam(soft, (lo, hi)), "soft_maps_at_region": map_seam(soft, (lo, hi)), "full_maps_at_region": map_seam(full, (lo, hi))}
        table = {k: rb.spread([round(v, 1) for v in values]) for k, values in seams.items()}
        run.measurements.update({"seam_increase": table, "seconds": seconds, "centre": centre, "radius": RADIUS, "feather": FEATHER})
        print(json.dumps(table, ensure_ascii=False, indent=1), flush=True)
        run.check("control_sharp_border_has_a_seam", max(table["sharp_corners"].get("max", 0), table["sharp_maps"].get("max", 0)) > 24, "kontrola: bez pasa szew musi być w pomiarze")
        run.check("soft_border_corners_no_seam", table["soft_corners"]["count"] > 0 and table["soft_corners"]["max"] <= 1)
        # Dopuszczamy 9 poziomów: krok koloru mapy (RGB565) to 8,2.
        run.check("soft_border_maps_no_seam", table["soft_maps"]["count"] > 0 and table["soft_maps"]["max"] <= 9, json.dumps(table["soft_maps"]))

        inner = [i for i in range(before.n) if all(lo[a] <= before.pos[3 * i + a] <= hi[a] for a in range(3))]
        run.check("region_corners_equal_full", len(inner) > 100 and not any(rb.gap(soft, i, full, i) > 2 for i in inner), f"{sum(rb.gap(soft, i, full, i) > 2 for i in inner)} z {len(inner)}")
        outside, _, _ = dw.region_mask(before, {"min": out_lo, "max": out_hi})
        far = [i for i in range(before.n) if not outside[i]]
        changed = sum(rb.gap(before, i, soft, i) > 0 for i in far)
        run.check("outside_corners_unchanged", changed <= len(far) * 0.0005, f"{changed} z {len(far)}")
        band, off = 0, []
        for i in range(before.n):
            w = weight(before.point(i), out_lo, out_hi, FEATHER) if outside[i] else 0
            if 0.02 < w < 0.98:
                band += 1
                off.append(max(abs(before.col[3 * i + k] * (1 - w) + full.col[3 * i + k] * w - soft.col[3 * i + k]) for k in range(3)))
        run.check("band_follows_the_formula", band > 100 and rb.spread(off)["max"] <= 3, json.dumps(rb.spread([round(v, 1) for v in off])))
        inner_maps, far_maps, control_maps, inner_beyond, control_beyond, outliers, noise_beyond, sharp_beyond = [], [], [], [], [], [], [], []
        for poly in before.map_of.keys() & full.map_of.keys() & soft.map_of.keys() & again.map_of.keys() & sharp.map_of.keys():
            points = [before.point(i) for i in before.corners[poly]]
            middle = [sum(p[a] for p in points) / len(points) for a in range(3)]
            if all(all(lo[a] <= p[a] <= hi[a] for a in range(3)) for p in points):
                inner_maps.append(nearest(soft, full, poly, middle))
                control_maps.append(nearest(before, full, poly, middle))
                inner_beyond.append(min(beyond(soft, full, poly, middle), beyond(full, soft, poly, middle)))
                control_beyond.append(min(beyond(before, full, poly, middle), beyond(full, before, poly, middle)))
                noise_beyond.append(min(beyond(again, full, poly, middle), beyond(full, again, poly, middle)))
                sharp_beyond.append(min(beyond(sharp, full, poly, middle), beyond(full, sharp, poly, middle)))
                if max(inner_beyond[-1], noise_beyond[-1], sharp_beyond[-1]) > 9:
                    outliers.append({"poly": poly, "point": [round(c) for c in middle], "at_point": round(inner_maps[-1], 1), "beyond_range": round(inner_beyond[-1], 1),
                                     "soft": [round(c) for c in soft.lightmap(poly, middle)], "full": [round(c) for c in full.lightmap(poly, middle)], "before": [round(c) for c in before.lightmap(poly, middle)],
                                     "again": [round(c) for c in again.lightmap(poly, middle)], "sharp": [round(c) for c in sharp.lightmap(poly, middle)], "noise": round(noise_beyond[-1], 1), "sharp_beyond": round(sharp_beyond[-1], 1),
                                     "size_soft": soft.texs[soft.maps[soft.map_of[poly]][0]][:2], "size_full": full.texs[full.maps[full.map_of[poly]][0]][:2]})
            elif not outside[before.corners[poly][0]]:
                far_maps.append(worst(soft.lightmap(poly, middle), before.lightmap(poly, middle)))
        run.check("region_maps_close_to_full_at_the_point", len(inner_maps) > 10 and rb.spread(inner_maps)["p90"] <= 9, json.dumps(rb.spread([round(v, 1) for v in inner_maps])))
        run.measurements["region_maps"] = {"soft_vs_full": rb.spread([round(v, 1) for v in inner_maps]), "before_vs_full": rb.spread([round(v, 1) for v in control_maps]),
                                           "soft_beyond_full": rb.spread([round(v, 1) for v in inner_beyond]), "again_beyond_full": rb.spread([round(v, 1) for v in noise_beyond]), "sharp_beyond_full": rb.spread([round(v, 1) for v in sharp_beyond]), "before_beyond_full": rb.spread([round(v, 1) for v in control_beyond]), "outliers": outliers}
        print(json.dumps(run.measurements["region_maps"], ensure_ascii=False), flush=True)
        run.check("region_maps_control_old_light_differs", rb.spread(control_maps)["p90"] > 20, json.dumps(rb.spread([round(v, 1) for v in control_maps])))
        # Żadna mapa nie może odstawać o więcej niż jeden krok koloru (RGB565: 8,2). Kontrole: dwa pełne przeliczenia są w tej mierze równe,
        # a stare światło MUSI wychodzić poza zakres. Do 2026-12-26 warunkiem był sam 90. centyl i 10 złych map przechodziło.
        run.check("full_relight_is_repeatable", rb.spread(noise_beyond)["max"] <= 9, json.dumps(rb.spread([round(v, 1) for v in noise_beyond])))
        run.check("sharp_region_maps_within_one_texel_of_full", rb.spread(sharp_beyond)["max"] <= 9, json.dumps(rb.spread([round(v, 1) for v in sharp_beyond])))
        run.check("region_maps_within_one_texel_of_full", rb.spread(inner_beyond)["max"] <= 9, json.dumps(rb.spread([round(v, 1) for v in inner_beyond])))
        run.check("region_maps_texel_control_detects_old_light", rb.spread(control_beyond)["p90"] > 20, json.dumps(rb.spread([round(v, 1) for v in control_beyond])))
        run.check("outside_maps_unchanged", rb.spread(far_maps)["max"] <= 0.01, json.dumps(rb.spread([round(v, 2) for v in far_maps])))
    except Exception as e:  # noqa: BLE001  zapis wyniku nawet przy błędzie
        import traceback
        traceback.print_exc()
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}"[:600])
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
        for path in saved:
            for item in path.parent.glob(path.name + "*"):
                item.unlink()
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
