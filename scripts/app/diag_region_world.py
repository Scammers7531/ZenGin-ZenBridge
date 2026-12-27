#!/usr/bin/env python3
"""G-10: region w trybie vertex na PRAWDZIWYM swiecie gry (kopia OLDWORLD), gdzie kolory cech wierzcholkow zaleza od swiatel.

W domu testowym kolory wierzcholkow nie reaguja na zadne swiatlo, wiec czulosc wnetrza regionu w trybie vertex nie jest tam
mierzalna. Tu bodziec jest rzeczywisty: wybrane swiatlo statyczne swiata zmienia kolor. Mierzone na pelnych zrzutach (bez map):
  - czy pelne przeliczenie zmienia rogi (bodziec dziala);
  - wnetrze regionu rowne pelnemu przeliczeniu, takze rogi, ktore pelne przeliczenie zmienilo;
  - poza regionem nic sie nie zmienia (kolory i atrybuty), takze rogi, ktore pelne przeliczenie zmienilo;
  - to samo po zapisie i ponownym wczytaniu.
Dwa regiony: wokol zmienionego swiatla (wnetrze czule) i daleko od niego (ochrona poza pudlem; swiatlo jest poza pudlem).

  python scripts/app/diag_region_world.py [--quality vertex|mid] [--half 1200]
"""
import argparse
import json
from array import array
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario_agent as sa  # noqa: E402
import scenario_geometry as sg  # noqa: E402
import region_compare as rc  # noqa: E402
import scenario_region_light as rl  # noqa: E402
import diag_region_polygons as dp  # noqa: E402


class Lean:
    """Zrzut light_dump w zwartej postaci (tablice zamiast slownikow): swiat ma ok. 470 tys. rogow, a slownikowy parser z
    region_compare zjadalby setki MB na zrzut (komputer ma 3,8 GB RAM). Kolejnosc rogow jest ta sama w kazdym zrzucie tego
    samego swiata; zgodnosc kluczy i pozycji sprawdza same_structure."""

    def __init__(self, path):
        self.poly, self.corner = array("i"), array("b")
        self.pos, self.col, self.attr = array("f"), array("h"), array("f")
        self.fid = array("i")
        self.bad = 0
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                try:
                    row = json.loads(line)
                except ValueError:
                    self.bad += 1
                    continue
                if "kind" in row:
                    continue
                self.poly.append(int(row["poly"]))
                self.corner.append(int(row["corner"]))
                self.pos.extend((float(row["x"]), float(row["y"]), float(row["z"])))
                self.col.extend((int(row["r"]), int(row["g"]), int(row["b"])))
                self.attr.extend((float(row["nx"]), float(row["ny"]), float(row["nz"]), float(row["u"]), float(row["v"])))
                self.fid.append(int(row["fid"]))
        self.n = len(self.poly)

    def colour(self, i):
        return tuple(self.col[3 * i:3 * i + 3])


def same_structure(a, b):
    """Te same rogi w tej samej kolejnosci, te same pozycje: bez tego porownanie po indeksie nic nie znaczy."""
    if a.n == 0 or a.n != b.n or a.bad or b.bad or a.poly != b.poly or a.corner != b.corner:
        return False
    return all(abs(x - y) <= 0.01 for x, y in zip(a.pos, b.pos))


def region_mask(ref, box):
    """Dla kazdego rogu: czy jego wielokat przecina pudlo (ta sama regula co w pluginie i region_compare)."""
    lo, hi, order = {}, {}, []
    for i in range(ref.n):
        p = ref.poly[i]
        if p not in lo:
            lo[p], hi[p] = [1e30] * 3, [-1e30] * 3
            order.append(p)
        for a in range(3):
            v = ref.pos[3 * i + a]
            if v < lo[p][a]:
                lo[p][a] = v
            if v > hi[p][a]:
                hi[p][a] = v
    inside = {p for p in order if not any(hi[p][a] < box["min"][a] or lo[p][a] > box["max"][a] for a in range(3))}
    return [ref.poly[i] in inside for i in range(ref.n)], len(inside), len(order) - len(inside)


def mixed_classes(dump, mask):
    """Rogi, ktore silnik moze scalic z rogiem po drugiej stronie granicy regionu. Silnik przy KAZDYM zapisie laczy cechy tego
    samego wierzcholka (S_FeaturesAreEqual: iloczyn normalnych > 0,7, UV w granicy 0,03; kolor nie jest porownywany), a cecha
    ma jeden kolor, wiec w takiej klasie rog poza pudlem nie moze zachowac starego koloru niezaleznie od wnetrza.
    Klasa to spojna skladowa relacji rownowaznosci rogow jednego wierzcholka; mieszana, gdy ma rogi w pudle i poza nim.
    Klasyfikacja wedlug cech zrzutu `dump` (stan po przeliczeniu pelnym). Zwraca liste klas mieszanych (listy indeksow rogow)."""
    def key(i):
        return (round(dump.pos[3 * i], 1), round(dump.pos[3 * i + 1], 1), round(dump.pos[3 * i + 2], 1))

    def equal(i, j):
        dot = sum(dump.attr[5 * i + k] * dump.attr[5 * j + k] for k in range(3))
        return dot > 0.7 and abs(dump.attr[5 * i + 3] - dump.attr[5 * j + 3]) <= 0.03 and abs(dump.attr[5 * i + 4] - dump.attr[5 * j + 4]) <= 0.03

    at = {}
    for i in range(dump.n):
        at.setdefault(key(i), []).append(i)
    mixed = []
    for members in at.values():
        if len(members) < 2 or all(mask[i] for i in members) or not any(mask[i] for i in members):
            continue
        parent = {i: i for i in members}

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for x in range(len(members)):
            for y in range(x + 1, len(members)):
                if equal(members[x], members[y]):
                    parent[find(members[x])] = find(members[y])
        groups = {}
        for i in members:
            groups.setdefault(find(i), []).append(i)
        for group in groups.values():
            if any(mask[i] for i in group) and not all(mask[i] for i in group):
                mixed.append(group)
    return mixed


def colour_diff(a, b, indices):
    """Liczba rogow, liczba roznych, maks. roznica kanalu i pierwsze przyklady (wielokat, naroze, pozycja, kolory)."""
    differing, worst, examples = 0, 0, []
    for i in indices:
        d = max(abs(a.col[3 * i + k] - b.col[3 * i + k]) for k in range(3))
        if d:
            differing += 1
            worst = max(worst, d)
            if len(examples) < 6:
                examples.append({"poly": a.poly[i], "corner": a.corner[i], "pos": [round(v, 1) for v in a.pos[3 * i:3 * i + 3]],
                                 "a": a.colour(i), "b": b.colour(i), "fid_a": a.fid[i], "fid_b": b.fid[i]})
    return {"corners": len(indices), "differing": differing, "max": worst, "examples": examples}


def attribute_diff(a, b, indices):
    differing, worst, examples = 0, 0.0, []
    for i in indices:
        d = max(abs(a.attr[5 * i + k] - b.attr[5 * i + k]) for k in range(5))
        if d > 1e-3:
            differing += 1
            worst = max(worst, d)
            if len(examples) < 6:
                examples.append({"poly": a.poly[i], "corner": a.corner[i], "a": [round(v, 4) for v in a.attr[5 * i:5 * i + 5]],
                                 "b": [round(v, 4) for v in b.attr[5 * i:5 * i + 5]]})
    return {"corners": len(indices), "differing": differing, "max": round(worst, 4), "examples": examples}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quality", default="vertex")
    parser.add_argument("--half", type=float, default=1200.0)
    parser.add_argument("--inproc-only", action="store_true", help="szybka sonda: surowe compile_light_region w procesie (bez zapisu i pelnego przeliczenia), porownanie z probe_full")
    parser.add_argument("--tokens", default="", help="dodatkowe slowa polecenia compile_light_region (np. noshare)")
    parser.add_argument("--only", default="", help="lista nazw regionow oddzielona przecinkami")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = dp.ROOT / "build" / "app-region-light-scenario" / (time.strftime("%Y%m%d-%H%M%S") + "-worldregion")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(dp.GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(dp.GAME_DLL, backup)
    shutil.copy2(dp.NEW_DLL, dp.GAME_DLL)
    world_hash, ini_hash = sa.sha256(sg.WORLD), sa.ini_baseline()
    ini_text = sa.INI.read_text(encoding="latin-1").splitlines()
    env = dict(os.environ, PYTHONPATH=str(dp.ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=dp.ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb = None
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        zb.call("open_world", path=str(sg.WORLD), discard=True)
        zb.call("refresh_preview")

        def dump(label):
            path = out_dir / f"dump_{label}.jsonl"
            response = dp.raw_call(f"light_dump {path} --no-maps")
            run.check(f"light_dump_{label}_ok", response.get("corners", 0) > 0 and path.exists(), json.dumps(response)[:200])
            mem = dp.raw_call("memstat")
            print(f"[{label}] gra: prywatna {mem.get('private_mb')} MB, zestaw roboczy {mem.get('working_set_mb')} MB", flush=True)
            result = Lean(path)
            path.unlink()  # zrzut ma ok. 100 MB; zwarta postac zostaje w pamieci, plik jest odtwarzalny skryptem
            return result

        before = dump("before")
        run.measurements["world"] = {"corners": before.n, "polygons": len(set(before.poly))}
        run.check("baseline_dump_complete", before.n > 100000 and before.bad == 0, json.dumps(run.measurements["world"]))

        # Pelne przeliczenie (vertex) zmienia wiele rogow wzgledem wczytanego ZEN (oryginal liczyly autorzy gry innymi ustawieniami);
        # to jest bodziec: miejsca, w ktorych przeliczenie daje inny kolor niz oryginal. Kolor swiatla NIE jest bodzcem: w trybie
        # vertex nie wplywa na kolory rogow (zmierzone tu i w domu testowym), wiec nie jest zmieniany.
        # Baza porownawcza dla rogow poza pudlem: ten sam swiat zapisany przez silnik BEZ zmiany swiatla. Zapis laczy cechy
        # (ShareFeatures), wiec nawet nietkniety swiat po zapisie ma kilkadziesiat rogow o kolorze innym niz w oryginale.
        base_name = f"g10-base-{os.getpid()}.ZEN"
        dp.raw_call(f"save_world_compiled {base_name}")
        norm_inproc = dump("norm_inproc")
        base_path = dp.GAME_DLL.parents[2] / "_work" / "Data" / "Worlds" / base_name
        zb.call("open_world", path=str(base_path), discard=True)
        zb.call("refresh_preview")
        norm_saved = dump("norm_saved")
        run.check("baseline_structure_ok", same_structure(before, norm_inproc) and same_structure(before, norm_saved), json.dumps({"n": norm_inproc.n}))
        run.measurements["engine_save_normalisation"] = {"inproc": colour_diff(before, norm_inproc, range(before.n))["differing"],
                                                       "saved": colour_diff(before, norm_saved, range(before.n))["differing"]}
        zb.call("open_world", path=str(sg.WORLD), discard=True)
        zb.call("refresh_preview")
        zb.call("compile_lighting", quality=args.quality)
        zb.call("refresh_preview")
        probe = dump("probe_full")
        run.check("probe_structure_ok", same_structure(before, probe), json.dumps({"before": before.n, "probe": probe.n}))
        changed = [i for i in range(before.n) if before.colour(i) != probe.colour(i)]
        cells = {}
        for i in changed:
            cells.setdefault((int(before.pos[3 * i] // 1000), int(before.pos[3 * i + 2] // 1000)), []).append(i)
        ranked = sorted(cells.items(), key=lambda kv: -len(kv[1]))
        run.measurements["probe"] = {"changed_corners": len(changed), "cells": len(cells), "top_cells": [(k, len(v)) for k, v in ranked[:5]]}
        run.check("relight_changes_vertex_colours_vs_original", len(changed) > 1000, json.dumps(run.measurements["probe"]))

        def centre(indices):
            return [sum(before.pos[3 * i + a] for i in indices) / len(indices) for a in range(3)]

        c1 = centre(ranked[0][1])
        far_cell = next(kv for kv in ranked if abs(kv[0][0] - ranked[0][0][0]) + abs(kv[0][1] - ranked[0][0][1]) >= 4)
        c2 = centre(far_cell[1])
        # trzeci region: miejsce bez zmian (nie ma tam zadnego rogu zmienionego przez przeliczenie)
        changed_set = set(changed)
        quiet = next(i for i in range(0, before.n, 97) if all(
            not (abs(before.pos[3 * j] - before.pos[3 * i]) < 1300 and abs(before.pos[3 * j + 2] - before.pos[3 * i + 2]) < 1300) for j in changed[::50]))
        c3 = [before.pos[3 * quiet + a] for a in range(3)]
        boxes = [("dense_cluster", c1, 1200.0), ("cluster_cut_by_boundary", c2, 500.0), ("quiet_area", c3, 1200.0)]
        steps = []
        if args.only:
            boxes = [b for b in boxes if b[0] in args.only.split(",")]
        for name, c, half in boxes:
            box = {"min": [c[a] - half for a in range(3)], "max": [c[a] + half for a in range(3)]}
            zb.call("open_world", path=str(sg.WORLD), discard=True)
            zb.call("refresh_preview")
            if args.inproc_only:
                corners = " ".join(f"{v:.4f}" for v in box["min"] + box["max"])
                report = dp.raw_call(f"compile_light_region {corners} {args.quality} {args.tokens}".strip())
                inproc = dump(f"{name}_raw_inproc")
                mask, inside_polys, outside_polys = region_mask(before, box)
                inside_i = [i for i in range(before.n) if mask[i]]
                outside_i = [i for i in range(before.n) if not mask[i]]
                inside = colour_diff(probe, inproc, inside_i)
                outside = colour_diff(before, inproc, outside_i)
                attrs = attribute_diff(before, inproc, outside_i)
                sens_in = sum(1 for i in inside_i if before.colour(i) != probe.colour(i))
                step = {"region": name, "tokens": args.tokens, "inside_corners": len(inside_i), "changed_by_full_inside": sens_in,
                        "inside_vs_full": inside, "outside_vs_before": outside, "outside_attributes": attrs,
                        "engine": {k: report.get(k) for k in ("changed_outside_corners", "restored_corners", "remaining_changed_corners", "boundary_followed_corners")}}
                steps.append(step)
                print(json.dumps(step, ensure_ascii=False)[:3000], flush=True)
                continue
            started = time.time()
            region_report = zb.call("compile_lighting", quality=args.quality, region=box, feather=0)
            region_seconds = round(time.time() - started, 1)
            region_inproc = dump(f"{name}_region_inproc")
            zb.call("refresh_preview")
            region_saved = dump(f"{name}_region_saved")
            started = time.time()
            zb.call("compile_lighting", quality=args.quality)
            full_seconds = round(time.time() - started, 1)
            full_inproc = dump(f"{name}_full_inproc")
            zb.call("refresh_preview")
            full_saved = dump(f"{name}_full_saved")
            ref = before
            ok = all(same_structure(ref, d) for d in (region_inproc, region_saved, full_inproc, full_saved))
            run.check(f"{name}_structure_ok", ok, json.dumps({"ref": ref.n, "region": region_inproc.n, "full": full_inproc.n}))
            mask, inside_polys, outside_polys = region_mask(ref, box)
            inside_i = [i for i in range(ref.n) if mask[i]]
            mixed_groups = mixed_classes(full_inproc, mask)
            mixed = {i for group in mixed_groups for i in group}
            mixed_i = sorted(mixed)
            inside_i = [i for i in inside_i if i not in mixed]
            outside_i = [i for i in range(ref.n) if not mask[i] and i not in mixed]
            changed_full = [i for i in range(ref.n) if ref.colour(i) != full_inproc.colour(i)]
            sens_in = [i for i in changed_full if mask[i] and i not in mixed]
            sens_out = [i for i in changed_full if not mask[i] and i not in mixed]
            step = {"mixed_boundary_corners": len(mixed_i), "region": name, "box": box, "inside_polygons": inside_polys, "outside_polygons": outside_polys,
                    "inside_corners": len(inside_i), "outside_corners": len(outside_i),
                    "full_changed_corners": len(changed_full), "full_changed_inside": len(sens_in), "full_changed_outside": len(sens_out),
                    "region_seconds": region_seconds, "full_seconds": full_seconds,
                    "full_equals_probe": colour_diff(probe, full_inproc, range(ref.n))["differing"],
                    "engine": {k: region_report.get("engine", {}).get(k) for k in ("changed_outside_corners", "restored_corners", "remaining_changed_corners", "boundary_followed_corners")}}
            steps.append(step)
            for state, region_dump, full_dump in (("inproc", region_inproc, full_inproc), ("saved", region_saved, full_saved)):
                inside = colour_diff(full_dump, region_dump, inside_i)
                base_dump = norm_inproc if state == "inproc" else norm_saved
                outside = colour_diff(base_dump, region_dump, outside_i)
                attrs = attribute_diff(base_dump, region_dump, outside_i)
                step[f"inside_{state}"], step[f"outside_{state}"], step[f"outside_attributes_{state}"] = inside, outside, attrs
                run.check(f"{name}_inside_equals_full_{state}", inside["differing"] == 0, json.dumps(inside)[:600])
                # klasy mieszane: kazdy rog ma wartosc silnika (z pelnego przeliczenia) albo stara (z bazowego zapisu), nic trzeciego
                # Silnik scala cechy klasy do jednej; zmierzone: kolor scalonej klasy nie musi byc kolorem zadnego czlonka ani miescic sie
                # w ich przedziale (zrodlo wartosci to wewnetrzny przebieg ShareFeatures, nieustalone). Warunek jest wiec tylko taki, jaki
                # wynika z modelu danych: cecha ma jeden kolor, czyli kazda klasa mieszana jest jednolita. Rozklad wartosci jest raportowany.
                strange, uniform, as_full, as_base = 0, 0, 0, 0
                for group in mixed_groups:
                    members = [full_dump.colour(i) if mask[i] else base_dump.colour(i) for i in group]
                    lows = [min(m[k] for m in members) for k in range(3)]
                    highs = [max(m[k] for m in members) for k in range(3)]
                    colours = {region_dump.colour(i) for i in group}
                    strange += sum(1 for i in group if any(not (lows[k] - 1 <= region_dump.colour(i)[k] <= highs[k] + 1) for k in range(3)))
                    uniform += 1 if len(colours) == 1 else 0
                    as_full += sum(1 for i in group if region_dump.colour(i) == full_dump.colour(i))
                    as_base += sum(1 for i in group if region_dump.colour(i) == base_dump.colour(i))
                step[f"mixed_{state}"] = {"classes": len(mixed_groups), "corners": len(mixed_i), "uniform_classes": uniform,
                                          "corners_equal_full": as_full, "corners_equal_baseline": as_base, "outside_range_of_members": strange}
                # Dowod, ze jednolitosc klasy to niezmiennik silnika, a nie wynik regionu: ten sam swiat zapisany przez silnik BEZ zadnej zmiany
                # swiatla (baza) ma te same klasy jednolite. Wartosc klasy po regionie jest mieszanka wyliczana przez silnik (ShareFeatures).
                base_uniform = sum(1 for group in mixed_groups if len({base_dump.colour(i) for i in group}) == 1)
                step[f"mixed_{state}"]["baseline_uniform_classes"] = base_uniform
                step[f"mixed_{state}"]["share_of_all_corners"] = round(len(mixed_i) / ref.n, 6)
                run.check(f"{name}_baseline_engine_save_makes_mixed_classes_uniform_{state}", base_uniform == len(mixed_groups), json.dumps(step[f"mixed_{state}"]))
                run.check(f"{name}_mixed_boundary_classes_are_uniform_{state}", uniform == len(mixed_groups), json.dumps(step[f"mixed_{state}"]))
                run.check(f"{name}_outside_unchanged_{state}", outside["differing"] == 0, json.dumps(outside)[:900])
                run.check(f"{name}_outside_attributes_unchanged_{state}", attrs["differing"] == 0, json.dumps(attrs)[:900])
            hit = sum(1 for i in sens_in if region_inproc.colour(i) == full_inproc.colour(i))
            kept = sum(1 for i in sens_out if region_inproc.colour(i) == norm_inproc.colour(i))
            step["inside_reproduced"], step["outside_kept"] = hit, kept
            run.check(f"{name}_changed_inside_corners_reproduced_by_region", hit == len(sens_in), json.dumps({"changed_inside": len(sens_in), "reproduced": hit}))
            run.check(f"{name}_changed_outside_corners_kept_old_by_region", kept == len(sens_out), json.dumps({"changed_outside": len(sens_out), "kept": kept}))
            del region_inproc, region_saved, full_inproc, full_saved
        run.measurements["steps"] = steps
        run.check("inside_sensitivity_demonstrated", sum(1 for s in steps if s["full_changed_inside"] > 100) >= 2, json.dumps([(s["region"], s["full_changed_inside"]) for s in steps]))
        run.check("outside_protection_demonstrated", all(s["full_changed_outside"] > 1000 for s in steps), json.dumps([(s["region"], s["full_changed_outside"]) for s in steps]))
        run.check("full_relight_is_repeatable", all(s["full_equals_probe"] == 0 for s in steps), json.dumps([(s["region"], s["full_equals_probe"]) for s in steps]))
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
        for leftover in dp.GAME_DLL.parents[2].rglob(f"g10-base-{os.getpid()}.ZEN"):
            leftover.unlink()  # zapis bazowy (kopia testowa, odtwarzalny)
        rl.restore_dll(backup, old_hash)
        run.check("previous_dll_restored", sa.sha256(dp.GAME_DLL) == old_hash)
        run.check("source_world_unchanged", sa.sha256(sg.WORLD) == world_hash)
        ini_now = sa.INI.read_text(encoding="latin-1").splitlines()
        ini_diff = [f"{a!r} -> {b!r}" for a, b in zip(ini_text, ini_now) if a != b] + ([f"liczba linii {len(ini_text)} -> {len(ini_now)}"] if len(ini_text) != len(ini_now) else [])
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash, "; ".join(ini_diff[:6]))
    failed = [c for c in run.checks if not c["passed"]]
    (out_dir / "result.json").write_text(json.dumps({"passed": not failed, "measurements": run.measurements, "checks": run.checks}, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} -> {out_dir}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
