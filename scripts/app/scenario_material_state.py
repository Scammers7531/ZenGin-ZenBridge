#!/usr/bin/env python3
"""Materiały po podmianach świata w tej samej grze: właściwości, odwołania, liczby obiektów i nazwy (P1 z 2026-12-24).

Silnik szuka materiału po nazwie wśród żywych obiektów i gdy go znajdzie, pomija dane z pliku (zCMesh::LoadMSH). Materiał, który
przeżył poprzedni świat, cofał więc zmianę zrobioną w programie, a kompilacja zapisywała starą wartość z powrotem do świata.

Wzorcem jest gra uruchomiona od nowa z tym samym światem: tam starych materiałów nie ma. Źródła odczytu:
- material_dump (wtyczka): każdy żywy materiał, licznik odwołań, liczby obiektów klas i użytkownicy materiałów (siatka poziomu,
  siatki, modele, dekale); wskaźnik na nieistniejący materiał = "dangling";
- świat zapisany przez samą grę (save_world_compiled), czytany backendem offline;
- świat zapisany przez program: brak tymczasowych nazw ZBSTALE_.
Kontrola negatywna: open_keep_materials wczytuje ten sam plik jak wtyczka sprzed poprawki; ten sam odczyt musi wtedy pokazać błąd.

  python scripts/app/scenario_material_state.py [--only synthetic,worlds] [--cycles 6]
Wynik: build/app-material-state/<znacznik>/result.json
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "app"))
import diag_light_sectors as dl  # noqa: E402  (raw_call: polecenie wprost do wtyczki)
import scenario_agent as sa  # noqa: E402
import scenario_geometry as sg  # noqa: E402
from zenbridge.offline_backend import OfflineBackend  # noqa: E402

ROOT = sa.ROOT
GAME_WORLDS = ROOT / "sandbox/native-regression/game/_work/Data/Worlds"
EXE = Path(os.environ.get("ZENBRIDGE_OFFLINE_EXE") or ROOT / "build/integration-x64/src/offline/Release/zenbridge-offline.exe")
STALE = b"ZBSTALE_"
PLAIN = "ZB_PLAIN_MATERIAL"  # bez tekstury: tylko wtedy kolor jest własnością materiału, bo dla materiału z teksturą silnik liczy go z obrazu
VALUES = {"texture": sg.WOOD1 + ".TGA", "group": 1, "smooth_angle": 12.0, "texture_anim_fps": 7.0,
          "disable_collision": True, "disable_lightmap": True, "dont_collapse": True, "force_occluder": True, "ignore_sun": True,
          "detail_object": "NW_NATURE_GRASSGROUP_01.3DS"}


class Program:
    """Serwer programu; stop() kończy też grę, więc następny start to gra uruchomiona od nowa."""

    def __init__(self):
        self.process, self.zb = None, None

    def start(self):
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
        self.process = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        hello = json.loads(self.process.stdout.readline())
        self.zb = sa.Client(hello["url"], hello["token"])
        self.zb.timeout = 3600
        return self.zb

    def stop(self):
        self.zb.call("shutdown")
        self.process.wait(timeout=90)
        return self.process.returncode

    def kill(self):
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.wait(timeout=15)


def dump(run, label):
    path = run.out_dir / f"{label}.jsonl"
    answer = dl.raw_call(f"material_dump {path}")
    state = {"counts": {}, "materials": {}, "users": [], "stale": answer["stale"], "dangling": answer["dangling"]}
    for line in path.read_text(encoding="ascii").splitlines():
        row = json.loads(line)
        kind = row.pop("kind")
        if kind == "class":
            state["counts"][row["class"]] = row["living"]
        elif kind == "material":
            state["materials"][row["id"]] = row
        else:
            state["users"].append(row)
    return state


# Wyciek samego Gothica: oCGame::LoadGame (0x006C6AC2) zeruje wskaźnik gracza i nie zwalnia postaci, więc każde wczytanie świata zostawia
# jednego bohatera z tym, co do niego należy. Nie zwalniamy go z wtyczki (silnik nie daje gwarancji, że nikt już na niego nie wskazuje).
# Dopuszczamy dokładnie tyle, ile wynika z liczby wczytań; wszystko ponad to jest błędem.
HERO_PER_LOAD = {"oCNpc": 1, "oCNpcTalent": 4, "zCEventManager": 1, "zCModel": 1, "zCMorphMesh": 1}


def private_mb():
    """Pamięć prywatna gry z kopii testowej."""
    pid = max(sg.gothic_pids())
    out = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {pid}).PrivateMemorySize64"], capture_output=True, text=True).stdout
    return round(int(out) / 1e6, 1)


def described(state, ident, names=True):
    """Materiał bez danych zależnych od przebiegu (numer, licznik odwołań, alfa koloru ustawiana przez silnik po wczytaniu tekstury)."""
    if ident not in state["materials"]:
        return f"brak materiału {ident}"
    row = {k: v for k, v in state["materials"][ident].items() if k not in ("id", "ref")}
    row["color"] &= 0xFFFFFF
    if row["name"].upper().startswith(("P:", "PN:", "PI:")):
        # Mieszanie portalu przełącza samo rysowanie, zależnie od odległości kamery (sprawdzone w NEWWORLD bez ponownego wczytania).
        row.pop("alpha_func")
    if not names or row["name"].startswith(STALE.decode()):
        row.pop("name")
    return row


def level(state):
    users = [u for u in state["users"] if u["type"] == "level"]
    return {state["materials"][i]["name"]: described(state, i) for u in users for i in u["materials"] if i in state["materials"]}


def visuals(state):
    """(rodzaj, nazwa) -> materiały wizualizacji oraz to, czy są tym samym obiektem co materiał siatki poziomu."""
    of_level = {i for u in state["users"] if u["type"] == "level" for i in u["materials"]}
    found = {}
    for u in state["users"]:
        if u["type"] in ("progmesh", "softskin", "decal", "lensflare"):
            found.setdefault((u["type"], u["name"]), []).append([(described(state, i, names=False), i in of_level) for i in u["materials"]])
    return {k: sorted(v, key=json.dumps) for k, v in found.items()}


def compare(running, fresh):
    """Różnice gry działającej wobec uruchomionej od nowa. Zbędne wizualizacje pozostałe w pamięci podręcznej nie są różnicą."""
    a, b = level(running), level(fresh)
    problems = [f"poziom {n}: {a.get(n)} zamiast {b.get(n)}" for n in sorted(a.keys() | b.keys()) if a.get(n) != b.get(n)]
    a, b = visuals(running), visuals(fresh)
    for key in sorted(b):
        for item in b[key]:
            if item not in a.get(key, []):
                problems.append(f"{key}: {a.get(key)} zamiast {item}")
    return problems


def values_of(row):
    return {k: row[k] for k in VALUES}


def wanted(**changes):
    return dict(VALUES, **changes)


def growing(counts, loads):
    """Klasy, których liczba żywych obiektów rośnie między drugim a ostatnim pomiarem (pierwszy dopiero wypełnia pamięci podręczne)."""
    return {c: [k.get(c, 0) for k in counts] for c in sorted(set().union(*counts))
            if counts[-1].get(c, 0) - counts[1].get(c, 0) > loads * HERO_PER_LOAD.get(c, 0)}


def offline_materials(path):
    off = OfflineBackend(EXE)
    off.start()
    try:
        session = off.call("open_world", path=str(path))["session"]
        return {m["name"].upper(): m for m in off.call("list_materials", session=session)["items"]}
    finally:
        off.stop()


def saved_by_game(label):
    """Materiały ze świata, który gra zapisała ze swojej pamięci, i to, czy plik zawiera nazwę tymczasową."""
    path = GAME_WORLDS / f"zb-mat-{os.getpid()}-{label}.ZEN"
    try:
        answer = dl.raw_call(f"save_world_compiled {path.name}", timeout=3 * 3600)
        if not answer.get("bytes"):
            raise RuntimeError(f"gra nie zapisała świata: {answer}")
        return offline_materials(path), STALE in path.read_bytes()
    finally:
        path.unlink(missing_ok=True)


def differences(found, expected):
    return {k: [found.get(k), v] for k, v in expected.items() if found.get(k) != v}


def healthy(run, label, state):
    run.check(f"{label}_no_reference_to_deleted_material", state["dangling"] == 0, str(state["dangling"]))
    bad = [n for n in level(state) if n.startswith(STALE.decode())]
    run.check(f"{label}_level_uses_no_temporary_name", not bad, str(bad[:5]))


# --------------------------------------------------------------------------- mały świat: wszystkie pola, kompilacje, restart


def part_synthetic(run, program, cycles):
    zb = program.start()
    run.step("mały świat: teren, dwie bryły i obiekty (siatka, model, dekal, efekt)")
    source = run.out_dir / "materials.ZEN"
    source.write_text(sg.UNCOMPILED_WORLD, encoding="ascii", newline="\n")
    zb.call("open_world", path=str(source), discard=True)
    zb.call("add_object", type="zCVobStartpoint", name="START", position=[-500, 120, 300])
    zb.call("add_object", type="zCVob", name="ZB_M_BARREL", position=[300, 60, 400], visual=sa.BARREL)
    zb.call("add_object", type="oCMobContainer", name="ZB_M_BOX", position=[900, 60, 400], visual="CHESTBIG_OCCHESTMEDIUM.MDS")
    zb.call("add_object", type="zCVob", name="ZB_M_DECAL", position=[600, 160, 400], visual="FIREFLARE.TGA")
    zb.call("add_object", type="zCPFXController", name="ZB_M_FIRE", position=[1200, 60, 400], properties={"pfx_name": "FIRE.PFX"})
    zb.call("geometry_open", empty=True)
    zb.call("geometry_add_faces", faces=sg.house_faces()[:64])
    zb.call("geometry_add_box", min=[0, 0, 1000], max=[400, 400, 1300], material=sg.WOOD2, skip=["-y"])
    zb.call("compile_geometry", lighting="none")
    zb.call("refresh_preview")
    first = dump(run, "synthetic_first")
    barrel = next(u for u in first["users"] if u["type"] == "progmesh" and u["name"].upper().startswith(sa.BARREL.split(".")[0]))
    shared = first["materials"][barrel["materials"][0]]["name"]
    kinds = Counter(u["type"] for u in first["users"])
    run.measurements["synthetic"] = {"users": dict(kinds), "shared_material": shared}
    run.check("synthetic_scene_has_all_kinds_of_material_users", all(kinds[k] for k in ("level", "progmesh", "decal")) and kinds["progmesh"] + kinds["softskin"] >= 2, str(dict(kinds)))

    run.step(f"materiał wspólny dla siatki poziomu i beczki: {shared}")
    texture = first["materials"][barrel["materials"][0]]["texture"]
    zb.call("geometry_add_box", min=[1500, 0, 1000], max=[1900, 400, 1300], material=sg.WALL, skip=["-y"])
    zb.call("geometry_set_material", material=sg.WALL, from_material=sg.WALL, texture=texture)
    zb.call("geometry_add_box", min=[2300, 0, 1000], max=[2600, 300, 1300], material=PLAIN, skip=["-y"])
    zb.call("compile_geometry", lighting="low")

    def index(name):
        return next(m["index"] for m in zb.call("list_materials")["items"] if m["name"].upper() == name.upper())

    zb.call("set_material", index=index(sg.WALL), field="name", value=shared)

    def edit(material, **fields):
        for field, value in fields.items():
            zb.call("set_material", index=index(material), field=field, value=value)

    run.step("zmiana wszystkich właściwości dwóch materiałów w grze, która przed chwilą kompilowała")
    for name in (sg.WOOD2, shared):
        edit(name, **VALUES)
    edit(PLAIN, color=[10, 20, 30, 255], texture="")
    zb.call("refresh_preview")
    running = dump(run, "synthetic_running")
    healthy(run, "synthetic_running", running)
    rows, temporary = saved_by_game("running")
    for label, name in (("level", sg.WOOD2), ("shared", shared)):
        wrong = differences(values_of(rows[name.upper()]), wanted())
        run.check(f"edit_all_fields_reach_the_running_game_{label}", not wrong, json.dumps(wrong))
    run.check("edit_colour_of_untextured_material_reaches_the_running_game", rows[PLAIN]["color"][:3] == [10, 20, 30], str(rows[PLAIN]["color"]))
    run.check("game_save_has_no_temporary_name", not temporary)

    run.step("kompilacja w tej samej grze zachowuje właściwości w świecie programu")
    zb.call("geometry_open")
    zb.call("compile_geometry", lighting="none")
    rows = {m["name"].upper(): m for m in zb.call("list_materials")["items"]}
    for label, name in (("level", sg.WOOD2), ("shared", shared)):
        wrong = differences(values_of(rows[name.upper()]), wanted())
        run.check(f"all_fields_survive_compilation_{label}", not wrong, json.dumps(wrong))
    run.check("colour_of_untextured_material_survives_compilation", rows[PLAIN]["color"][:3] == [10, 20, 30] and rows[PLAIN]["texture"] == "", f'{rows[PLAIN]["color"]} {rows[PLAIN]["texture"]!r}')
    zb.call("geometry_open")
    zb.call("geometry_set_material", material=sg.GRASS, from_material=sg.GRASS, texture="")
    zb.call("compile_geometry", lighting="none")
    texture = next(m for m in zb.call("list_materials")["items"] if m["name"].upper() == sg.GRASS)["texture"]
    run.check("texture_removed_in_workspace_is_removed_in_world", texture == "", repr(texture))
    zb.call("undo")

    run.step(f"{cycles} cykli: zmiana, kompilacja, podgląd")
    counts, memory, wrong = [], [], {}
    for n in range(cycles):
        change = {"smooth_angle": 20.0 + n, "disable_collision": bool(n % 2), "group": 1 + n % 4}
        edit(sg.WOOD2, **change)
        zb.call("geometry_open")
        zb.call("compile_geometry", lighting="low")
        zb.call("refresh_preview")
        state = dump(run, f"synthetic_cycle{n}")
        rows = {m["name"].upper(): m for m in zb.call("list_materials")["items"]}
        bad = differences(values_of(rows[sg.WOOD2]), wanted(**change))
        in_game = level(state).get(sg.WOOD2, {})
        if bad or abs(in_game.get("smooth_angle", -1) - change["smooth_angle"]) > 0.01 or bool(in_game.get("disable_collision")) != change["disable_collision"]:
            wrong[n] = [bad, in_game]
        if state["dangling"]:
            wrong[f"dangling {n}"] = state["dangling"]
        counts.append({**state["counts"], "stale": state["stale"]})
        memory.append(private_mb())
    run.measurements["cycle_counts"] = counts
    run.check("cycles_every_edit_is_kept", not wrong, json.dumps(wrong)[:900])
    run.measurements["cycle_private_mb"] = memory
    more = growing(counts, 2 * (cycles - 2))  # cykl = dwa wczytania: świat źródłowy kompilacji i podgląd
    run.check("cycles_object_counts_do_not_grow", not more, f"{len(counts[0]) - 1} klas, pamięć {memory} MB; " + json.dumps(more))
    last = dict(VALUES, **change)

    run.step("zmiana nazwy materiału")
    edit(sg.WOOD2, name="ZB_RENAMED_MATERIAL")
    zb.call("refresh_preview")
    names = set(level(dump(run, "synthetic_renamed")))
    run.check("renamed_material_reaches_the_game", "ZB_RENAMED_MATERIAL" in names and sg.WOOD2 not in names, str(sorted(names)))

    run.step("zapis, ponowne otwarcie, restart gry")
    before = {m["name"]: m for m in zb.call("list_materials")["items"]}
    save = f"material-state-{os.getpid()}"
    saved = zb.call("save_world", name=save)
    run.check("save_verified", saved["verified"], json.dumps(saved["verification"]))
    path = Path(saved["path"])
    kept = run.out_dir / "saved.ZEN"
    shutil.copyfile(path, kept)
    run.check("saved_world_has_no_temporary_name", STALE not in kept.read_bytes())
    zb.call("open_world", path=str(path), discard=True)
    after = {m["name"]: m for m in zb.call("list_materials")["items"]}
    run.check("reopened_world_has_the_same_names_and_fields", {n: values_of(m) for n, m in before.items()} == {n: values_of(m) for n, m in after.items()}, f"{len(before)} -> {len(after)}")
    bad = differences(values_of(after["ZB_RENAMED_MATERIAL"]), last)
    run.check("reopened_world_has_the_last_values", not bad, json.dumps(bad))
    zb.call("refresh_preview")
    running = dump(run, "synthetic_reopened")
    healthy(run, "synthetic_reopened", running)
    run.check("program_exited", program.stop() == 0)

    zb = program.start()
    zb.call("open_world", path=str(kept), discard=True)
    zb.call("refresh_preview")
    fresh = dump(run, "synthetic_fresh")
    # Gra ładuje siatki efektów (PFX) jeszcze przed światem, więc ich materiały dostają nazwy tymczasowe także tutaj. Nie może ich być tylko w poziomie.
    healthy(run, "synthetic_fresh", fresh)
    run.measurements["materials_loaded_before_any_world"] = fresh["stale"]
    problems = compare(running, fresh)
    run.check("running_game_equals_restarted_game", not problems, f"{len(level(fresh))} materiałów poziomu, {len(visuals(fresh))} wizualizacji; " + json.dumps(problems, ensure_ascii=False)[:1500])

    run.step("kontrola negatywna: ten sam plik wczytany jak przed poprawką")
    zb.call("geometry_open")
    zb.call("compile_geometry", lighting="none")
    zb.call("refresh_preview")  # gra trzyma teraz materiały z wartościami z zapisu
    other = run.out_dir / "changed.ZEN"
    edit("ZB_RENAMED_MATERIAL", smooth_angle=77.0, disable_collision=not last["disable_collision"], group=6)
    changed = zb.call("save_world", name=save + "-b")
    shutil.copyfile(changed["path"], other)
    in_file = offline_materials(other)["ZB_RENAMED_MATERIAL"]
    probe = GAME_WORLDS / f"ZB_NEG_{os.getpid()}.ZEN"
    shutil.copyfile(other, probe)
    try:
        dl.raw_call(f"open_keep_materials {probe.name}")
        old = level(dump(run, "negative_old_behaviour"))["ZB_RENAMED_MATERIAL"]
        run.check("negative_control_detects_the_original_bug", in_file["smooth_angle"] == 77.0 and abs(old["smooth_angle"] - 77.0) > 1,
                  f"plik 77, gra {old['smooth_angle']}")
        rows, _ = saved_by_game("negative")
        run.check("negative_control_old_value_would_be_saved", rows["ZB_RENAMED_MATERIAL"]["smooth_angle"] != 77.0, str(rows["ZB_RENAMED_MATERIAL"]["smooth_angle"]))
        dl.raw_call(f"open {probe.name}")
        new = level(dump(run, "negative_fixed_behaviour"))["ZB_RENAMED_MATERIAL"]
        run.check("same_file_is_right_with_the_fix", abs(new["smooth_angle"] - 77.0) < 0.01 and new["group"] == 6, json.dumps(new))
    finally:
        run.check("program_exited_after_negative_control", program.stop() == 0)
        probe.unlink(missing_ok=True)
        for p in sg.SAVES.glob(f"{save}*"):
            p.unlink()


# --------------------------------------------------------------------------- prawdziwe światy: podmiany w jednej grze


def part_worlds(run, program, cycles):
    zb = program.start()
    worlds = {"oldworld": sg.WORLD, "newworld": sg.NEWWORLD}
    states, memory = {name: [] for name in worlds}, []
    for n in range(3):
        for name, path in worlds.items():
            run.step(f"podmiana {n + 1}: {name}")
            zb.call("open_world", path=str(path), discard=True)
            zb.call("refresh_preview")
            states[name].append(dump(run, f"{name}_visit{n}"))
            healthy(run, f"{name}_visit{n}", states[name][-1])
            memory.append([name, private_mb()])
    run.measurements["worlds_private_mb"] = memory
    run.step(f"pamięć gry po kolejnych wczytaniach: {memory}")
    for name, visited in states.items():
        counts = [{**s["counts"], "stale": s["stale"]} for s in visited]
        run.measurements[f"{name}_counts"] = counts
        more = growing(counts, 2)  # między drugą a trzecią wizytą są dwa wczytania
        run.check(f"{name}_object_counts_do_not_grow", not more, f"{len(counts[0]) - 1} klas; " + json.dumps(more))
    run.check("worlds_program_exited", program.stop() == 0)
    for name, path in worlds.items():
        run.step(f"wzorzec: {name} w grze uruchomionej od nowa")
        zb = program.start()
        zb.call("open_world", path=str(path), discard=True)
        zb.call("refresh_preview")
        fresh = dump(run, f"{name}_fresh")
        run.check(f"{name}_program_exited", program.stop() == 0)
        problems = compare(states[name][-1], fresh)
        run.measurements[f"{name}_problems"] = problems[:40]
        run.check(f"{name}_running_game_equals_restarted_game", not problems and len(level(fresh)) > 100,
                  f"{len(level(fresh))} materiałów poziomu, {len(visuals(fresh))} wizualizacji, różnic {len(problems)}: " + json.dumps(problems[:3], ensure_ascii=False)[:1200])


PARTS = {"synthetic": part_synthetic, "worlds": part_worlds}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", default=",".join(PARTS))
    parser.add_argument("--cycles", type=int, default=6)
    args = parser.parse_args()
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-material-state" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    ini_hash = sa.ini_baseline()
    sources = {p: sa.sha256(p) for p in (sg.WORLD, sg.NEWWORLD)}
    shutil.copyfile(dl.NEW_DLL, dl.GAME_DLL)
    for name in args.only.split(","):
        program = Program()
        try:
            PARTS[name](run, program, args.cycles)
        except Exception as e:  # jedna część nie zatrzymuje pozostałych
            run.check(f"{name}_completed", False, f"{type(e).__name__}: {e} | {json.dumps(getattr(e, 'details', {}), ensure_ascii=False)[:1500]}")
        finally:
            try:  # zwykłe zamknięcie przywraca Gothic.ini; zabicie tylko, gdy program nie odpowiada
                if program.process and program.process.poll() is None:
                    program.stop()
            finally:
                program.kill()
    run.check("source_worlds_unchanged", all(sa.sha256(p) == h for p, h in sources.items()))
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "only": getattr(args, "only", None), "seconds": round(time.time() - run.started, 1), "plugin_sha256": sa.sha256(dl.NEW_DLL),
              "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
