"""Diagnostyka G-10 na poziomie wielokatow: region kontra pelne przeliczenie, mapy swiatla i cechy wierzcholkow.

Dom testowy z scenario_region_light.py. Dla kazdego regionu z listy wykonuje lancuch: zmiana koloru swiatel, przeliczenie
REGIONU, zrzut stanu w procesie gry (light_dump + memstat, przed zapisem), odswiezenie podgladu (swiat wczytany z zapisanego
pliku) i zrzut, potem pelne przeliczenie z tymi samymi kolorami i takie same dwa zrzuty. Stan wyjsciowy kolejnego kroku to
pelne przeliczenie poprzedniego.

Kontrole (osobno strukturalne, kolorystyczne i dla map swiatla; tozsamosc to (wielokat, rog), nie pozycja):
  - kompletnosc kazdego zrzutu i zgodnosc struktury z odniesieniem (region_compare.structure_issues);
  - wielokaty poza regionem: kolory rogow i mapy swiatla bez zmian w stanie z procesu i po zapisie;
  - wielokaty w regionie: mapy i kolory rowne pelnemu przeliczeniu;
  - trwalosc: stan po zapisie i ponownym wczytaniu rowny stanowi z procesu;
  - pamiec: kazda zywa mapa swiatla jest osiagalna z wielokata, liczniki referencji rowne liczbie wielokatow (jak w swiezo
    wczytanym swiecie), brak kopii cech po wymianie swiata;
  - wspoldzielone cechy: rozdzielenie dozwolone tylko na granicy regionu (grupa obejmuje wielokaty po obu stronach);
  - czulosc: diagnostyka musi wykryc zmiane swiatla (pelne przeliczenie zmienia mapy), inaczej jest slepa.

Uruchomienie: build\\tools-python\\python.exe -I scripts\\app\\diag_region_polygons.py [--regions room1,slab] [--no-reopen]
Wynik: build/app-region-light-scenario/<znacznik>-polygons/result.json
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
import region_compare as rc  # noqa: E402
import scenario_region_light as rl  # noqa: E402

ROOT = sa.ROOT
GAME_DLL = rl.GAME_DLL
NEW_DLL = rl.NEW_DLL

# Rozne granice regionu w tym samym domu (pokoj 1: x 0..1014, pokoj 2: x 1015..2000, z 1000..1800, y 0..430).
REGIONS = {
    "room1": {"min": [0, 0, 1000], "max": [1014, 430, 1800]},     # caly pokoj 1 razem ze scianami
    "slab": {"min": [1000, 0, 1000], "max": [1030, 430, 1800]},   # waski pas na scianie dzialowej (rogi wspolne dla obu pokoi)
    "half": {"min": [0, 0, 1000], "max": [500, 430, 1800]},       # granica przez srodek podlogi, sufitu i scian pokoju 1
    "corner": {"min": [1900, 0, 1700], "max": [2100, 60, 1900]},  # maly narozny fragment pokoju 2
    "empty": {"min": [5000, 5000, 5000], "max": [5100, 5100, 5100]},  # nie przecina zadnego wielokata
}
# Uklad "grid": ten sam dom, ale podloga, sufit i sciana pokoju 1 podzielone na siatke plytek (wspolne wierzcholki wielu wielokatow
# po obu stronach granicy regionu). Plytki: x 30, 268,75, 507,5, 746,25, 985; z 1030, 1215, 1400, 1585, 1770.
REGIONS_GRID = {
    "gridline": {"min": [0, 0, 1000], "max": [507.5, 430, 1800]},    # granica dokladnie na linii siatki
    "midtile": {"min": [0, 0, 1000], "max": [400, 430, 1800]},       # granica przez srodek plytki
    "stripz": {"min": [0, 0, 1215], "max": [1014, 430, 1585]},       # pas przez cala podloge i sufit
    "floor": {"min": [0, 0, 1000], "max": [1014, 30, 1800]},         # tylko podloga i dolne krawedzie scian
    "tile": {"min": [268, 0, 1215], "max": [508, 30, 1400]},         # jedna plytka podlogi
    "ceiling": {"min": [0, 400, 1000], "max": [1014, 430, 1800]},    # tylko sufit i gorne krawedzie
    "empty": {"min": [5000, 5000, 5000], "max": [5100, 5100, 5100]},
}


def grid_faces():
    """house_faces() z siatka plytek 4x4 zamiast pojedynczej podlogi i sufitu pokoju 1 oraz plytkami tylnej sciany."""
    X, Y, Z = 0, 1, 2
    faces = sg.house_faces_original()
    drop = [sg.rect(sg.FLOOR1, Y, 10, 1, (30, 985), (1030, 1770)), sg.rect(sg.WOOD1, Y, 420, -1, (30, 985), (1030, 1770)),
            sg.rect(sg.WOOD1, Z, 1770, -1, (30, 985), (10, 420))]
    for d in drop:
        assert d in faces, d["material"]
        faces.remove(d)
    xs = [30 + 955 * i / 4 for i in range(5)]
    zs = [1030 + 740 * k / 4 for k in range(5)]
    for i in range(4):
        for k in range(4):
            faces.append(sg.rect(sg.FLOOR1, Y, 10, 1, (xs[i], xs[i + 1]), (zs[k], zs[k + 1])))
            faces.append(sg.rect(sg.WOOD1, Y, 420, -1, (xs[i], xs[i + 1]), (zs[k], zs[k + 1])))
        for j in range(2):
            faces.append(sg.rect(sg.WOOD1, Z, 1770, -1, (xs[i], xs[i + 1]), (10 + 205 * j, 10 + 205 * (j + 1))))
    return faces


COLOURS = [[255, 255, 255, 255], [255, 200, 60, 255], [60, 255, 120, 255], [200, 60, 255, 255], [255, 60, 60, 255]]
LIGHTS = ("ZB_LIGHT_ROOM1", "ZB_LIGHT_ROOM2", "ZB_LIGHT_OUT")


CALLS = []  # wywolania API i polecenia surowe w kolejnosci: dowod kolejnosci dla P2 (okno bez pelnej kompilacji)
NATIVE_LOG = GAME_DLL.parent.parent / "zenbridge-native.log"


class RecordingClient(sa.Client):
    def call(self, command, /, **params):
        CALLS.append((command, dict(params)))
        return super().call(command, **params)


def raw_call(command):
    sys.path.insert(0, str(ROOT / "src" / "app"))  # -I ignoruje PYTHONPATH
    from zenbridge.offline_backend import zenbridge_client
    CALLS.append(("raw:" + command.split(" ")[0], {"command": command}))
    with zenbridge_client.connect("native:" + str(GAME_DLL.parent.parent), timeout=600) as conn:
        return conn.call(command)


def log_size():
    return NATIVE_LOG.stat().st_size if NATIVE_LOG.exists() else 0


def log_since(offset):
    """Nowe wpisy zenbridge-native.log od podanego rozmiaru (pusty wynik to brak dowodu, nie dowod braku)."""
    if not NATIVE_LOG.exists():
        return []
    with open(NATIVE_LOG, "rb") as handle:
        handle.seek(offset)
        return handle.read().decode("utf-8", errors="replace").splitlines()


def parse_file(path):
    """Zrzut light_dump po kontroli struktury (region_compare). Brak pliku to brak danych, nie wyjatek i nie zaliczenie."""
    if not path.exists():
        return rc.parse_dump([])
    with open(path, encoding="utf-8") as handle:
        return rc.parse_dump(handle)


def brief(stats):
    return {k: v for k, v in stats.items() if k not in ("worst", "changed")}


def persistence_phase(zb, run, args, names, light_ids, noise, out_dir):
    """P2 (audyt commita 230afe74): trwalosc wyniku SAMEJ kompilacji regionalnej, zapisanego na dysk i otwartego ponownie.

    Dla kazdego regionu: (1) swiat zapisany i otwarty z dysku = stan wyjsciowy, zrzut; (2) zmiana koloru swiatel; (3) WYLACZNIE
    kompilacja regionalna, zrzut w procesie gry tuz przed zapisem; (4) save_world bez zadnej pelnej kompilacji; (5) open_world
    z dysku + odswiezenie podgladu; (6) zrzut i porownanie stanu sprzed zapisu ze stanem po otwarciu (struktura, kolory, atrybuty
    rogow, mapy swiatla, wnetrze i zewnetrze regionu, wspoldzielenie cech z udokumentowanym wyjatkiem granicy).
    Dowod kolejnosci: rejestr wywolan API i polecen surowych oraz wpisy zenbridge-native.log z tego samego okna
    (region_compare.window_violations). Kontrola negatywna: ta sama sekwencja z celowo wstawiona pelna kompilacja musi zostac
    wykryta jako naruszenie kolejnosci."""
    records = run.measurements.setdefault("persistence", [])

    def dump(label):
        path = out_dir / f"dump_{label}.jsonl"
        response = raw_call(f"light_dump {path}")
        run.check(f"light_dump_{label}_ok", response.get("corners", 0) > 0 and path.exists()
                  and response.get("unreadable_lightmaps", 1) == 0 and response.get("lightmaps", 0) > 0, json.dumps(response)[:240])
        return parse_file(path)

    def resolve_lights():
        return {n: zb.call("find_objects", name_contains=n)["objects"][0]["id"] for n in LIGHTS}

    def save_and_reopen(label):
        name = f"g10-persist-{os.getpid()}-{label}"
        saved = zb.call("save_world", name=name)
        run.check(f"persist_{label}_save_verified", saved["verified"], json.dumps(saved.get("verification", {}))[:300])
        zb.call("open_world", path=saved["path"], discard=True)
        preview = zb.call("refresh_preview")
        run.check(f"persist_{label}_reopened_preview_current", preview["preview"]["current"], json.dumps(preview, ensure_ascii=False)[:300])
        return saved["path"]

    saved_files = []
    try:
        # (1) stan wyjsciowy: swiat zapisany i otwarty z dysku
        saved_files.append(save_and_reopen("base"))
        light_ids = resolve_lights()
        before = dump("persist_base")
        run.check("persist_base_dump_complete", not rc.completeness_issues(before, "persist_base"),
                  json.dumps(rc.completeness_issues(before, "persist_base")[:5]))
        tol_noise = max(noise.get("tolerance", 0.0), 5.0) + 1.0

        def sequence(tag, region, colour, inject_full):
            for light_id in light_ids.values():
                zb.call("set_property", id=light_id, field="color", value=colour)
            calls_start, log_start = len(CALLS), log_size()
            report = zb.call("compile_lighting", quality=args.quality, region=region, feather=0)  # (3) tylko region
            inproc = dump(f"{tag}_inproc")  # stan w procesie gry tuz przed zapisem
            if inject_full:
                zb.call("compile_lighting", quality=args.quality)  # tylko w kontroli negatywnej wykrywalnosci
            path = save_and_reopen(tag)  # (4) i (5)
            reopened = dump(f"{tag}_reopened")  # (6)
            window = CALLS[calls_start:]
            lines = log_since(log_start)
            return report, inproc, reopened, rc.window_violations(window, lines), path, lines

        for index, name in enumerate(names):
            region = REGIONS[name]
            tag = f"persist_{index}_{name}"
            colour = COLOURS[(index + len(names)) % len(COLOURS)]
            report, inproc, reopened, violations, path, lines = sequence(tag, region, colour, False)
            saved_files.append(path)
            run.check(f"{tag}_no_full_compile_between_region_and_reopen", not violations,
                      json.dumps({"violations": violations[:5], "log": [l.strip()[-70:] for l in lines if "compile" in l][:6]}))
            result = rc.persistence_report(before, inproc, reopened, region["min"], region["max"], tol_noise)
            failures = result.pop("failures")
            kinds = {f["kind"] for f in failures}
            run.check(f"{tag}_structure_intact_after_save_and_reopen", not any(k.startswith("structure_") for k in kinds), json.dumps(failures[:2])[:500])
            run.check(f"{tag}_colours_persisted", "persist_colours_differ" not in kinds, json.dumps(result.get("persist", {}).get("colours")))
            run.check(f"{tag}_corner_attributes_persisted", "persist_attributes_differ" not in kinds, json.dumps(result.get("persist", {}).get("attributes")))
            run.check(f"{tag}_lightmaps_persisted", "persist_lightmaps_differ" not in kinds, json.dumps(result.get("persist", {}).get("maps")))
            run.check(f"{tag}_outside_unchanged_after_reopen", not any(k.startswith("outside_") for k in kinds), json.dumps(result.get("outside")))
            run.check(f"{tag}_sharing_only_boundary_split", not any(k.startswith("sharing_") for k in kinds), json.dumps(result.get("sharing_vs_before")))
            inside_p, _ = rc.region_polygons(before, region["min"], region["max"])
            if args.quality != "vertex" and any(before["polys"][p]["map"] for p in inside_p):
                run.check(f"{tag}_region_compile_changed_inside_and_it_persisted", result.get("inside_changed") is True, json.dumps(result.get("inside_vs_before")))
            if not inside_p:
                run.check(f"{tag}_empty_region_changes_nothing", result.get("inside_changed") is False and not failures, json.dumps(result.get("outside")))
            records.append({"region": name, "colour": colour, "region_report": {k: report.get(k) for k in ("seconds", "engine")},
                            "window_violations": violations, "result": result, "failures": failures,
                            "native_log": [l.strip() for l in lines if "compile" in l]})
            before = reopened  # nastepny region zaczyna od stanu otwartego z dysku
            light_ids = resolve_lights()
            memory_state = raw_call("memstat")
            run.check(f"{tag}_no_leaked_or_dangling_lightmaps", memory_state.get("lightmaps_unreferenced") == 0 and memory_state.get("lightmaps_dangling") == 0,
                      json.dumps({k: v for k, v in memory_state.items() if k.startswith("lightmap")}))

        # zgodnosc z pelnym przeliczeniem (osobna sekwencja, poza oknami dowodu): wnetrze regionu otwartego z dysku == pelne
        # przeliczenie tego samego stanu. Region musi miec wielokaty z mapami, inaczej porownanie byloby puste (falszywe zaliczenie).
        cross = next((n for n in names if any(before["polys"][p]["map"] for p in rc.region_polygons(before, REGIONS[n]["min"], REGIONS[n]["max"])[0])), None)
        run.check("persist_cross_check_region_has_lightmap_polygons", cross is not None, str(names))
        if cross is not None:
            region = REGIONS[cross]
            _, _, cross_reopened, violations, path, _ = sequence("persist_cross", region, COLOURS[(len(names) + 2) % len(COLOURS)], False)
            saved_files.append(path)
            run.check("persist_cross_no_full_compile_between_region_and_reopen", not violations, json.dumps(violations[:5]))
            zb.call("compile_lighting", quality=args.quality)
            full = dump("persist_full_after")
            inside_p, _ = rc.region_polygons(cross_reopened, region["min"], region["max"])
            inside_k, _ = rc.region_keys(cross_reopened, region["min"], region["max"])
            mp = rc.lightmap_stats(full, cross_reopened, inside_p, "persisted region vs full (inside)", tolerance=tol_noise, radius=1)
            col = rc.lighting_stats(full, cross_reopened, inside_k, "persisted region vs full colours (inside)")
            run.measurements["persist_inside_vs_full"] = {"region": cross, "maps": brief(mp), "colours": brief(col)}
            run.check("persist_inside_of_reopened_region_matches_full_compile",
                      len(inside_p) > 0 and mp["samples"] > 0 and col["corners"] == len(inside_k) > 0 and col.get("max", 0) <= noise.get("colour", 0)
                      and mp["polygons"] == len(inside_p) and mp["differences"] == 0,
                      json.dumps({"maps": brief(mp), "colours": brief(col), "noise_colour": noise.get("colour", 0)}))
            saved_files.append(save_and_reopen("after_full"))
            light_ids = resolve_lights()

        # kontrola negatywna dowodu kolejnosci: ta sama sekwencja z wstawiona pelna kompilacja MUSI byc wykryta
        control_region = REGIONS[names[0]]
        _, _, _, violations, path, lines = sequence("persist_control_injected_full", control_region, COLOURS[(len(names) + 1) % len(COLOURS)], True)
        saved_files.append(path)
        kinds = {v["kind"] for v in violations}
        run.measurements["persist_order_control"] = {"violations": violations, "log": [l.strip() for l in lines if "compile" in l]}
        run.check("persist_order_guard_detects_injected_full_compile_in_calls", "full_compile_call" in kinds, json.dumps(violations[:4]))
        run.check("persist_order_guard_detects_injected_full_compile_in_native_log", "full_compile_in_log" in kinds, json.dumps(violations[:4]))
        light_ids = resolve_lights()
    finally:
        for path in saved_files:
            for leftover in Path(path).parent.glob(Path(path).stem + ".ZEN*"):
                try:
                    leftover.unlink()
                except OSError:
                    pass
    return light_ids


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--regions", default=None)
    parser.add_argument("--layout", default="house", choices=("house", "grid", "vertexlit"))
    parser.add_argument("--quality", default="mid")
    parser.add_argument("--no-reopen", action="store_true")
    parser.add_argument("--no-persistence", action="store_true", help="pomin P2: zapis i ponowne otwarcie wyniku samej kompilacji regionalnej")
    parser.add_argument("--persist-regions", default=None, help="regiony sekwencji P2 (domyslnie: jak --regions)")
    parser.add_argument("--negative-control", action="store_true", help="na koniec: region z wylaczonym przywracaniem (norestore) musi zostac wykryty")
    args = parser.parse_args()
    global REGIONS
    if args.layout in ("grid", "vertexlit"):
        REGIONS = REGIONS_GRID
        sg.house_faces_original = sg.house_faces
        sg.house_faces = grid_faces
    names = [n for n in (args.regions or ",".join(REGIONS)).split(",") if n]
    if os.name != "nt":
        sys.exit("diagnostyka wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-region-light-scenario" / (time.strftime("%Y%m%d-%H%M%S") + "-polygons")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    old_hash = sa.sha256(GAME_DLL)
    backup = out_dir / "ZenBridgeNative.dll.previous"
    sa.keep_original(GAME_DLL, backup)
    shutil.copy2(NEW_DLL, GAME_DLL)
    world_hash, ini_hash = sa.sha256(sg.WORLD), sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8")
    zb = None
    try:
        hello = json.loads(program.stdout.readline())
        zb = RecordingClient(hello["url"], hello["token"])
        # vertexlit: podloga, sufit i sciana pokoju 1 bez map swiatla (disable_lightmap), wiec oswietla je tryb wierzcholkowy
        # i kolory cech zalezne od swiatel sa mierzalne wewnatrz i poza regionem
        no_maps = {sg.FLOOR1: {"disable_lightmap": True}, sg.WOOD1: {"disable_lightmap": True}} if args.layout == "vertexlit" else None
        rl.build_house(run, zb, material_properties=no_maps)
        zb.call("refresh_preview")
        light_ids = {n: zb.call("find_objects", name_contains=n)["objects"][0]["id"] for n in LIGHTS}

        def dump(label):
            path = out_dir / f"dump_{label}.jsonl"
            response = raw_call(f"light_dump {path}")
            run.check(f"light_dump_{label}_ok", response.get("corners", 0) > 0 and path.exists()
                      and response.get("unreadable_lightmaps", 1) == 0 and response.get("lightmaps", 0) > 0, json.dumps(response)[:240])
            return parse_file(path), response

        def memory(label):
            stat = raw_call("memstat")
            run.measurements.setdefault("memstat", {})[label] = stat
            return stat

        reference, response = dump("before")
        baseline_memory = memory("before_loaded")
        run.measurements["baseline"] = {"dump": response, "refcount_issues": rc.refcount_issues(reference)[:10]}
        run.check("baseline_dump_complete", not rc.completeness_issues(reference, "before"),
                  json.dumps(rc.completeness_issues(reference, "before")[:5]))
        run.check("baseline_has_lightmaps", sum(1 for r in reference["polys"].values() if r["map"]) > 0,
                  str(sum(1 for r in reference["polys"].values() if r["map"])))
        run.check("baseline_no_unreferenced_lightmaps", baseline_memory.get("lightmaps_unreferenced") == 0
                  and baseline_memory.get("lightmaps_dangling") == 0, json.dumps(baseline_memory))
        # Silnik liczy referencje roznych wielokatow (2026-12-24), wiec swiat wczytany z ZEN nie ma zadnej niezgodnosci.
        run.check("baseline_map_refcounts_equal_distinct_polygons", baseline_memory.get("lightmaps_refcount_wrong") == 0 and not rc.refcount_issues(reference),
                  json.dumps(baseline_memory.get("lightmaps_refcount_wrong")))
        run.measurements["baseline"]["refcount_deficit"] = rc.refcount_deficit(reference)
        noise = {}
        steps = []
        run.measurements["steps"] = steps
        last_full_saved = reference
        vertex_evidence = []
        run.measurements['vertex_evidence'] = vertex_evidence
        for index, name in enumerate(names):
            region = REGIONS[name]
            colour = COLOURS[index % len(COLOURS)]
            tag = f"{index}_{name}"
            for light_id in light_ids.values():
                zb.call("set_property", id=light_id, field="color", value=colour)
            region_report = zb.call("compile_lighting", quality=args.quality, region=region, feather=0)
            region_inproc, _ = dump(f"{tag}_region_inproc")
            region_memory = memory(f"{tag}_after_region")
            zb.call("refresh_preview")
            region_saved, _ = dump(f"{tag}_region_saved")
            full_report = zb.call("compile_lighting", quality=args.quality)
            full_inproc, _ = dump(f"{tag}_full_inproc")
            full_memory = memory(f"{tag}_after_full")
            zb.call("refresh_preview")
            full_saved, _ = dump(f"{tag}_full_saved")
            if index == 0:
                # Determinizm kompilatora: dwa pelne przeliczenia tego samego swiata. Roznica jest szumem silnika, wzgledem
                # ktorego ocenia sie region (tolerancje nie sa zgadywane, tylko mierzone).
                # Szum jednej pary jest niestabilny (zmierzone: maks. 4,83; 4,83; 2,0 w trzech przebiegach), wiec bierzemy
                # trzy pelne przeliczenia i najwieksza z trzech roznic par.
                zb.call("compile_lighting", quality=args.quality)
                noise_inproc, _ = dump(f"{tag}_full2_inproc")
                zb.call("compile_lighting", quality=args.quality)
                noise3_inproc, _ = dump(f"{tag}_full3_inproc")
                everything_p, everything_k = set(full_inproc["polys"]), set(full_inproc["rows"])
                pairs = (("full vs full2", full_inproc, noise_inproc), ("full vs full3", full_inproc, noise3_inproc),
                         ("full2 vs full3", noise_inproc, noise3_inproc))
                stats = [(rc.lightmap_stats(a, b, everything_p, f"noise: {n}", radius=1), rc.lighting_stats(a, b, everything_k, f"noise colours: {n}"))
                         for n, a, b in pairs]
                m = max((x[0] for x in stats), key=lambda x: x["max_polygon_difference"])
                c = max((x[1] for x in stats), key=lambda x: x.get("max", 0))
                noise.update({"tolerance": m["max_polygon_difference"], "colour": c.get("max", 0)})
                run.measurements["noise"] = {"maps": brief(m), "colours": brief(c),
                                             "pair_max": [x[0]["max_polygon_difference"] for x in stats]}
                run.check("noise_measured_on_complete_dumps", all(x[0]["polygons"] == len(everything_p) and x[0]["data_errors"] == 0
                                                                  and x[1]["corners"] == len(everything_k) for x in stats),
                          json.dumps({"maps": brief(m), "colours": brief(c), "pair_max": [x[0]["max_polygon_difference"] for x in stats]}))
                zb.call("refresh_preview")
            ref = last_full_saved
            dumps = {"before": ref, "region_inproc": region_inproc, "region_saved": region_saved,
                     "full_inproc": full_inproc, "full_saved": full_saved}
            report = rc.evaluate(dumps, "before")
            run.check(f"{tag}_structure_ok", report["structure_ok"],
                      json.dumps({k: v[:4] for k, v in report["structure"].items() if v})[:600])
            structure_ok = report["structure_ok"]
            inside_p, outside_p = rc.region_polygons(ref, region["min"], region["max"])
            inside_k, outside_k = rc.region_keys(ref, region["min"], region["max"])
            step = {"region": name, "colour": colour, "inside_polygons": len(inside_p), "outside_polygons": len(outside_p),
                    "region_seconds": region_report.get("seconds"), "full_seconds": full_report.get("seconds"),
                    "engine": region_report.get("engine", {})}
            steps.append(step)

            def lighting(a, b, keys, label):
                s = rc.lighting_stats(dumps[a], dumps[b], keys, label)
                return s

            # Tolerancja map = najwiekszy szum miedzy dwoma pelnymi przeliczeniami tego samego swiata (+1 na zaokraglenie);
            # kontrole czulosci uzywaja tolerancji 0, zeby kazda zmiana byla widoczna.
            # Rzeczywista usterka (podmieniona lub brakujaca mapa) daje roznice rzedu dziesiatek do >100 (czulosc: srednio 147),
            # a szum silnika to krawedzie tekseli do ok. 5; podloga 5,0 chroni przed wyjatkowo cichym pomiarem szumu.
            tol_noise = max(noise.get("tolerance", 0.0), 5.0) + 1.0

            def maps(a, b, polys, label, tolerance=None):
                # radius=1: tolerancja przesuniecia probki o ulamek teksela (granica teksela po przepakowaniu atlasu, G-10);
                # miara scisla zostaje w raporcie jako strict_max_polygon_difference
                return rc.lightmap_stats(dumps[a], dumps[b], polys, label, tolerance=tol_noise if tolerance is None else tolerance, radius=1)

            def attrs(a, b, keys, label):
                return rc.attribute_stats(dumps[a], dumps[b], keys, label)

            # 1. poza regionem nic sie nie zmienia (w procesie i po zapisie)
            for state in ("region_inproc", "region_saved"):
                col = lighting("before", state, outside_k, f"outside {state} vs before")
                mp = maps("before", state, outside_p, f"outside {state} vs before")
                at = attrs("before", state, outside_k, f"outside {state} vs before (attributes)")
                step[f"outside_{state}_colours"], step[f"outside_{state}_maps"], step[f"outside_{state}_attributes"] = brief(col), brief(mp), brief(at)
                run.check(f"{tag}_outside_unchanged_{state}",
                          structure_ok and col["corners"] == len(outside_k) and col.get("max", 0) == 0
                          and mp["polygons"] == len(outside_p) and mp["differences"] == 0,
                          json.dumps({"colours": brief(col), "maps": brief(mp), "worst": col["worst"][:2], "changed": mp["changed"][:3]}))
                run.check(f"{tag}_outside_attributes_unchanged_{state}", at["corners"] == len(outside_k) and at["changed"] == 0,
                          json.dumps({"attributes": brief(at), "worst": at["worst"][:3]}))
            # 2. w regionie wynik rowny pelnemu przeliczeniu
            for state in ("region_inproc", "region_saved"):
                reference_state = "full_inproc" if state == "region_inproc" else "full_saved"
                col = lighting(reference_state, state, inside_k, f"inside {state} vs full")
                mp = maps(reference_state, state, inside_p, f"inside {state} vs full")
                at = attrs(reference_state, state, inside_k, f"inside {state} vs full (attributes)")
                step[f"inside_{state}_colours"], step[f"inside_{state}_maps"], step[f"inside_{state}_attributes"] = brief(col), brief(mp), brief(at)
                run.check(f"{tag}_inside_matches_full_{state}",
                          structure_ok and col["corners"] == len(inside_k) and col.get("max", 0) <= noise.get("colour", 0)
                          and mp["polygons"] == len(inside_p) and mp["differences"] == 0,
                          json.dumps({"colours": brief(col), "maps": brief(mp), "worst": col["worst"][:2], "changed": mp["changed"][:3]}))
                run.check(f"{tag}_inside_attributes_match_full_{state}", at["corners"] == len(inside_k) and at["changed"] == 0,
                          json.dumps({"attributes": brief(at), "worst": at["worst"][:3]}))
            # 3. trwalosc: stan po zapisie i wczytaniu rowny stanowi z procesu (calosc swiata)
            all_keys, all_polys = set(ref["rows"]), set(ref["polys"])
            for a, b in (("region_inproc", "region_saved"), ("full_inproc", "full_saved")):
                col = lighting(a, b, all_keys, f"{a} vs {b}")
                mp = maps(a, b, all_polys, f"{a} vs {b}")
                step[f"persist_{b}_colours"], step[f"persist_{b}_maps"] = brief(col), brief(mp)
                run.check(f"{tag}_persisted_{b}", structure_ok and col["corners"] == len(all_keys) and col.get("max", 0) == 0
                          and mp["polygons"] == len(all_polys) and mp["differences"] == 0,
                          json.dumps({"colours": brief(col), "maps": brief(mp), "worst": col["worst"][:2], "changed": mp["changed"][:3]}))
            # 4. czulosc: pelne przeliczenie zmienia mapy (inaczej diagnostyka jest slepa); dla regionu z wielokatami tez
            sens_all = maps("before", "full_inproc", all_polys, "sensitivity: before vs full", tolerance=tol_noise)
            sens_in = maps("before", "region_inproc", inside_p, "sensitivity: before vs region (inside)", tolerance=tol_noise)
            col_all = lighting("before", "full_inproc", all_keys, "sensitivity colours: before vs full")
            col_in = lighting("before", "region_inproc", inside_k, "sensitivity colours: before vs region (inside)")
            step["sensitivity_full"], step["sensitivity_region_inside"] = brief(sens_all), brief(sens_in)
            step["sensitivity_colours_full"], step["sensitivity_colours_region_inside"] = brief(col_all), brief(col_in)
            vertex_mode = args.quality == "vertex"  # w trybie wierzcholkowym zmieniaja sie kolory cech, nie mapy
            # Tryb vertex: pomiar (2026-12-20) pokazal, ze kolory cech wierzcholkow NIE zaleza od koloru swiatel wobu
            # swiatow (pelne przeliczenie nie zmienia ani jednego rogu), wiec czulosc na zmiane swiatla nie jest tam
            # mierzalna. Nie zaliczamy jej na sile; w zamian wymagamy dowodu, ze silnik zmienial rogi poza pudlem
            # (changed_outside_corners) albo ze rozdzielono cechy, czyli ze ochrona poza pudlem byla naprawde sprawdzona.
            if vertex_mode:
                step["vertex_light_sensitive"] = col_all.get("max", 0) > 0
                # Czulosc wnetrza w trybie vertex (uklad vertexlit): rogi wewnatrz regionu, ktore pelne przeliczenie zmienia wzgledem
                # stanu sprzed, musza byc zmienione dokladnie tak samo przez region (kolor rowny pelnemu), a rogi poza - bez zmian.
                sens_keys = [k for k in inside_k if k in ref["rows"] and k in dumps["full_inproc"]["rows"]
                             and ref["rows"][k]["col"] != dumps["full_inproc"]["rows"][k]["col"]]
                hit_keys = [k for k in sens_keys if dumps["region_inproc"]["rows"][k]["col"] == dumps["full_inproc"]["rows"][k]["col"]]
                outside_sens = [k for k in outside_k if k in ref["rows"] and k in dumps["full_inproc"]["rows"]
                                and ref["rows"][k]["col"] != dumps["full_inproc"]["rows"][k]["col"]]
                outside_kept = [k for k in outside_sens if dumps["region_inproc"]["rows"][k]["col"] == ref["rows"][k]["col"]]
                step["vertex_inside_sensitive_corners"], step["vertex_inside_reproduced_by_region"] = len(sens_keys), len(hit_keys)
                step["vertex_outside_sensitive_corners"], step["vertex_outside_kept_by_region"] = len(outside_sens), len(outside_kept)
                if args.layout == "vertexlit":
                    run.check(f"{tag}_vertex_inside_follows_full_compile", len(hit_keys) == len(sens_keys),
                              json.dumps({"sensitive_inside": len(sens_keys), "reproduced": len(hit_keys)}))
                    run.check(f"{tag}_vertex_outside_keeps_old_colours", len(outside_kept) == len(outside_sens),
                              json.dumps({"sensitive_outside": len(outside_sens), "kept": len(outside_kept)}))
                vertex_evidence.append({"region": name, "light_sensitive": col_all.get("max", 0) > 0,
                                        "inside_sensitive": len(sens_keys), "outside_sensitive": len(outside_sens),
                                        "engine_changed_outside_corners": region_report.get("engine", {}).get("changed_outside_corners", 0),
                                        "boundary_followed_corners": region_report.get("engine", {}).get("boundary_followed_corners", 0)})
            else:
                run.check(f"{tag}_sensitivity_full_changes_lighting", sens_all["differences"] > 0,
                          json.dumps({"maps": brief(sens_all), "colours": brief(col_all)}))
                if any(ref["polys"][p]["map"] for p in inside_p):  # region z wielokatami musi zmienic swoje oswietlenie
                    run.check(f"{tag}_sensitivity_region_changes_inside", sens_in["differences"] > 0,
                              json.dumps({"maps": brief(sens_in), "colours": brief(col_in)}))
            # 5. pamiec w procesie po przeliczeniu regionu i po pelnym przeliczeniu
            for label, stat in (("region", region_memory), ("full", full_memory)):
                run.check(f"{tag}_{label}_no_leaked_or_dangling_lightmaps",
                          stat.get("lightmaps_unreferenced") == 0 and stat.get("lightmaps_dangling") == 0,
                          json.dumps({k: v for k, v in stat.items() if k.startswith("lightmap")}))
                run.check(f"{tag}_{label}_map_refcounts_equal_distinct_polygons", stat.get("lightmaps_refcount_wrong") == 0,
                          json.dumps({k: stat.get(k) for k in ("lightmaps_refcount_wrong", "lightmaps_refcount_low")}))
            issues = rc.refcount_issues(dumps["region_inproc"])  # to samo niezaleznie od licznika wtyczki, ze zrzutu
            run.check(f"{tag}_region_dump_refcounts_equal_distinct_polygons", not issues, json.dumps(issues[:3]))
            step["boundary_followed_corners"] = region_report.get("engine", {}).get("boundary_followed_corners", 0)
            # 6. wspoldzielone cechy: uklad wspoldzielenia regionu wzgledem pelnego przeliczenia tego samego stanu; rozdzielenie
            # dozwolone tylko na granicy regionu (grupa obejmuje wielokaty po obu stronach), scalen nie ma.
            # (Silnik po przeliczeniu ma wiecej cech niz swiat wczytany z ZEN, wiec porownanie z "before" byloby nieuczciwe.)
            for state, full_state in (("region_inproc", "full_inproc"), ("region_saved", "full_saved")):
                changes = rc.sharing_changes(dumps[full_state], dumps[state])
                classified = rc.classify_sharing(changes, inside_p)
                step[f"sharing_{state}"] = {k: len(v) for k, v in classified.items()}
                run.check(f"{tag}_sharing_only_split_on_boundary_{state}",
                          structure_ok and not classified["unexpected_splits"] and not classified["merges"],
                          json.dumps({k: v[:2] for k, v in classified.items()})[:500])
            last_full_saved = full_saved
        if args.quality == "vertex":
            # Pomiar, nie warunek: w tym swiecie (takze z disable_lightmap na podlodze/suficie/scianie) kolory wierzcholkow nie
            # reaguja na swiatla (zmierzone 2026-12-21), wiec czulosc wnetrza w trybie vertex dowodzi diag_region_world.py na
            # prawdziwym swiecie gry. Tu zapisujemy tylko, czy w tym ukladzie jakis rog zmienil sie po zmianie swiatla.
            run.measurements["vertex_light_sensitive_in_this_layout"] = {
                "inside_sensitive_corners": sum(e["inside_sensitive"] for e in vertex_evidence),
                "outside_sensitive_corners": sum(e["outside_sensitive"] for e in vertex_evidence)}
        if args.quality == "vertex":
            run.check("vertex_protection_of_outside_was_exercised",
                      any(e["engine_changed_outside_corners"] > 0 or e["boundary_followed_corners"] > 0 for e in vertex_evidence),
                      json.dumps(vertex_evidence))
        if not args.no_reopen:
            # Zapis swiata przez ZenBridge i ponowne otwarcie: oswietlenie nie moze sie zmienic.
            name = f"g10-reopen-{os.getpid()}"
            saved = zb.call("save_world", name=name)
            run.check("save_verified", saved["verified"], json.dumps(saved.get("verification", {}))[:300])
            zb.call("open_world", path=saved["path"], discard=True)
            preview = zb.call("refresh_preview")
            run.check("reopened_preview_current", preview["preview"]["current"], json.dumps(preview, ensure_ascii=False)[:300])
            reopened, _ = dump("reopened")
            ref = last_full_saved
            issues = rc.structure_issues(ref, reopened)
            run.check("reopened_structure_ok", not issues, json.dumps(issues[:5]))
            col = rc.lighting_stats(ref, reopened, set(ref["rows"]), "reopened vs last full")
            mp = rc.lightmap_stats(ref, reopened, set(ref["polys"]), "reopened vs last full")
            run.measurements["reopened"] = {"colours": brief(col), "maps": brief(mp)}
            run.check("reopened_lighting_unchanged", not issues and col["corners"] == len(ref["rows"]) and col.get("max", 0) == 0
                      and mp["polygons"] == len(ref["polys"]) and mp["differences"] == 0,
                      json.dumps({"colours": brief(col), "maps": brief(mp), "changed": mp["changed"][:3]}))
            memory("after_reopen")
            for path in sg.SAVES.glob(f"{name}.ZEN*"):
                path.unlink()
        if not args.no_reopen and not args.no_persistence:
            light_ids = persistence_phase(zb, run, args, names, light_ids, noise, out_dir)
        if args.negative_control:
            # Kontrola negatywna: ta sama diagnostyka musi wykryc naruszenie, gdy plugin NIE chroni obszaru poza pudlem
            # (norestore pomija przywracanie kolorow i map oraz rozdzielanie cech). Bez niej zielone wyniki moglyby znaczyc,
            # ze diagnostyka jest slepa na dany tryb (w trybie vertex swiatla nie zmieniaja kolorow, wiec bodzcem jest sam region).
            ctrl = names[0]
            if args.quality == "vertex":
                ctrl = next((e["region"] for e in vertex_evidence if e["engine_changed_outside_corners"] > 0), names[0])
            else:
                # Kontrola ma sens tylko tam, gdzie silnik w tym przebiegu naprawde zmienil cos poza pudlem. Dla "room1" w ukladzie
                # "house" zmienia 0 rogow, wiec wylaczenie ochrony niczego tam nie psuje i nie ma czego wykryc.
                disturbed = [s["region"] for s in steps if s["engine"].get("changed_outside_corners", 0) > 0]
                run.check("negative_control_has_stimulus", bool(disturbed), json.dumps(disturbed))
                ctrl = disturbed[0] if disturbed else names[0]
            region = REGIONS[ctrl]
            for light_id in light_ids.values():
                zb.call("set_property", id=light_id, field="color", value=COLOURS[(len(names) + 1) % len(COLOURS)])
            zb.call("refresh_preview", full=True)
            neg_before, _ = dump("neg_before")
            box = " ".join(str(v) for v in region["min"] + region["max"])
            neg_engine = raw_call(f"compile_light_region {box} {args.quality} norestore")
            neg_after, _ = dump("neg_after")
            in_p, out_p = rc.region_polygons(neg_before, region["min"], region["max"])
            in_k, out_k = rc.region_keys(neg_before, region["min"], region["max"])
            tol = max(noise.get("tolerance", 0.0), 5.0) + 1.0
            col = rc.lighting_stats(neg_before, neg_after, out_k, "negative control: outside colours")
            mp = rc.lightmap_stats(neg_before, neg_after, out_p, "negative control: outside maps", tolerance=tol, radius=1)
            run.measurements["negative_control"] = {"region": ctrl, "colours": brief(col), "maps": brief(mp),
                                                    "engine": {k: neg_engine.get(k) for k in ("changed_outside_corners", "restored_corners", "remaining_changed_corners")}}
            run.check("negative_control_diagnostic_detects_unprotected_region", col.get("max", 0) > 0 or mp["differences"] > 0,
                      json.dumps({"region": ctrl, "colours": brief(col), "maps": brief(mp)}))
        final = memory("final")
        run.measurements["pids"] = sorted({st.get("pid") for st in run.measurements["memstat"].values()})
        run.check("final_no_unreferenced_lightmaps", final.get("lightmaps_unreferenced") == 0, json.dumps(final))
    except Exception as e:  # zapis wyniku nawet przy bledzie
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
        rl.restore_dll(backup, old_hash)
        run.check("previous_dll_restored", sa.sha256(GAME_DLL) == old_hash)
        run.check("source_world_unchanged", sa.sha256(sg.WORLD) == world_hash)
        run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in failed:
        print("FAIL", c["name"], str(c.get("detail", ""))[:300], flush=True)
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} -> {out_dir}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
