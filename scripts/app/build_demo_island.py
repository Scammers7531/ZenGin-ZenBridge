#!/usr/bin/env python3
"""Nowa wersja WorldBuilder Demo Island z przepisu docs/worldbuilder/demo-island.json: to samo ziarno, bieżący generator, bez ręcznych poprawek.

Bierze specyfikację, oświetlenie i manual_changes z ostatniego wpisu, buduje świat w silniku, sprawdza go (wb_check, przejścia postaci),
zapisuje i pakuje jako samodzielny mod. Istniejącej wersji nie nadpisuje. Wpis do JSON wypisuje, ale go nie dopisuje: najpierw próba w zwykłej grze.

  python scripts/app/build_demo_island.py 2     -> demo-island/demo-2/ (ZEN, ZIP, klatki, result.json)
"""
import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from scenario_worldbuilder import ROOT, Program

README = """WYSPA DEMONSTRACYJNA WORLDBUILDERA (ziarno {seed})
Modyfikacja do Gothic II: Noc Kruka (2.6). Wersja demonstracyjna {number}.

Paczka zawiera tylko świat i plik ustawień. Modele, tekstury, dźwięki i skrypty
gra bierze z Twojej instalacji. ZenBridge nie jest potrzebny.

INSTALACJA
1. Zamknij grę.
2. Skopiuj foldery Data i System z tej paczki do katalogu z grą
   (tam, gdzie są już foldery Data i System). Dochodzą dwa nowe pliki:
     Data\\ModVDF\\{mod}.mod
     System\\{mod}.ini
   Żaden plik gry nie jest nadpisywany. Wcześniejsze wersje demonstracyjne
   mogą zostać: ta ma osobną nazwę i osobne zapisy.
3. Uruchom System\\GothicStarter.exe (albo GothicStarter_mod.exe, jeśli go masz).
4. Wybierz "{title}", uruchom grę i wybierz Nowa gra.

Jeżeli starter nie pokazuje listy modów, uruchom w folderze System:
     Gothic2.exe -game:{mod}.ini

CO ZOBACZYSZ
Bohater zaczyna na placu osady. W skrzyni obok są pochodnie, napoje
przyspieszające i jabłka. Pochodnia przyda się w krypcie, jaskini i piwnicach.
Miejsca: osada (domy: {houses}, w tym z piwnicą: {cellars}), pomost, kaplica z kryptą,
jaskinia pod skałą i ruina z piwnicą. Prowadzą do nich drogi z placu.

CZEGO TU NIE MA
Na wyspie nie ma postaci, potworów ani zadań. Dziennik i statystyki pochodzą
z oryginalnej gry. Zapisy tej modyfikacji są osobne i nie mieszają się
z zapisami Nocy Kruka.

ODINSTALOWANIE
Usuń oba pliki wymienione wyżej. Zapisy są w folderze saves_{mod}.
"""


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def floor(zb, x, y, z):
    hit = zb.call("raycast", origin=[x, y + 250, z], direction=[0, -1, 0])
    return hit["point"][1] if hit.get("hit") else None


def pack(zb, world, folder, result, seed, number):
    mod, title = f"WBWyspa{seed}d{number}", f"WorldBuilder: wyspa demonstracyjna {seed} (demo {number})"
    built = zb.call("mod_build", name=mod, world=str(world), title=title, version=f"demo {number}", authors="ZenBridge WorldBuilder", world_path=f"{mod}\\{mod}.zen",
                    description=f"Wyspa wygenerowana z ziarna {seed}. Bez NPC i potworów, do zwiedzania.")
    houses = {s[:2] for s in result["sectors"] if re.match(r"H\d", s)}  # H<dom><piętro><część> albo H<dom>K dla piwnicy; domów jest najwyżej 9
    text = README.format(seed=seed, number=number, mod=mod, title=title, houses=len(houses), cellars=sum(bool(re.fullmatch(r"H\dK", s)) for s in result["sectors"]))
    package = folder / f"{mod}.zip"
    with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(built["archive"], f"Data/ModVDF/{mod}.mod")
        z.write(built["ini"], f"System/{mod}.ini")
        z.writestr(f"CZYTAJ_{mod}.txt", ("\ufeff" + text.replace("\n", "\r\n")).encode("utf-8"))
    shutil.rmtree(built["folder"], ignore_errors=True)
    result["files"] = {p.name: {"bytes": p.stat().st_size, "sha256": sha(p)} for p in (package, folder / f"WYSPA{seed}.ZEN")}
    result["mod"] = {"name": mod, "world_path": built["world"]}


def repack(number, seed):
    """Tylko paczka: świat i wyniki prób zostają."""
    folder = ROOT / "demo-island" / f"demo-{number}"
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    zb = Program()
    try:
        zb.call("new_world", name=f"demo{number}-{int(time.time())}", discard=True)
        pack(zb, folder / f"WYSPA{seed}.ZEN", folder, result, seed, number)
    finally:
        zb.close()
    (folder / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("files", "mod")}, indent=1))
    return 0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("number", type=int)
    ap.add_argument("--repack", action="store_true", help="złóż ponownie paczkę z istniejącego świata tej wersji")
    args = ap.parse_args()
    recipe = json.loads((ROOT / "docs" / "worldbuilder" / "demo-island.json").read_text(encoding="utf-8"))["versions"][-1]
    seed, label = recipe["spec"]["seed"], f"demo-{args.number}"
    out = ROOT / "demo-island" / label
    if args.repack:
        return repack(args.number, seed)
    if out.exists() or label == recipe["version"]:
        sys.exit(f"{label} już istnieje; wersji nie nadpisujemy")
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "src"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    if dirty:
        sys.exit("niezatwierdzone zmiany w src: wersja demonstracyjna musi wskazywać commit generatora\n" + dirty)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    previous = ROOT / "demo-island" / recipe["version"] / f"WYSPA{seed}.ZEN"
    name = f"WYSPA{seed}_DEMO{args.number}"
    started, result = time.time(), {"version": label, "generator_commit": commit}

    def step(text):
        print(f"[{time.time() - started:6.0f}s] {text}", flush=True)
    zb = Program()
    work = out.with_name(label + "-w-budowie")
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        # ręczny dodatek stoi względem gruntu poprzedniej wersji, więc nowy teren go nie zakopie
        zb.call("open_world", path=str(previous), discard=True)
        above = [c["position"][1] - floor(zb, *c["position"]) for c in recipe["manual_changes"]]
        step("plan")
        zb.call("new_world", name=f"demo{args.number}-{int(started)}", discard=True)
        plan = zb.call("wb_plan", spec=recipe["spec"])
        if plan["problems"]:
            raise SystemExit(f"plan ma problemy: {plan['problems']}")
        result.update(plan_sha256=plan["sha256"], generator_version=plan["generator_version"], sectors=plan["sectors"], objects=plan["objects"], faces=plan["faces"])
        step(f"budowa ({recipe['lighting']})")
        zb.call("wb_apply", plan=plan["plan"], lighting=recipe["lighting"])
        checked = zb.call("wb_check", plan=plan["plan"])  # przed dodatkami: porównuje liczbę obiektów z planem
        if not checked["ok"]:
            raise SystemExit(f"wb_check: {checked['problems'][:5]}")
        result["manual_changes"] = []
        for change, height in zip(recipe["manual_changes"], above):
            x, y, z = change["position"]
            ground = floor(zb, x, y, z)
            if ground is None or abs(ground - (y - height)) > 200:
                raise SystemExit(f"grunt pod dodatkiem zmienił się za bardzo: {y - height} -> {ground}")
            position = [x, round(ground + height, 3), z]
            near = [o for o in zb.call("find_in_box", min=[x - 60, position[1] - 40, z - 60], max=[x + 60, position[1] + 60, z + 60], intersect=True, limit=50)["objects"]
                    if o["type"] != "zCVobLevelCompo" and (o.get("visual") or "")]
            if near:
                raise SystemExit(f"miejsce dodatku jest zajęte: {near[:3]}")
            zb.call("add_object", **{k: v for k, v in change.items() if k not in ("command", "why", "position")}, position=position)
            result["manual_changes"].append({**change, "position": position})
        saved = zb.call("save_world", name=f"{name}_{int(started)}")
        if not saved["verified"]:
            raise SystemExit("zapis niezweryfikowany")
        shutil.copyfile(saved["path"], work / f"WYSPA{seed}.ZEN")
        step(f"przejścia: {len(plan['goals'])} tras")
        zb.call("refresh_preview")
        walked = zb.call("wb_playtest", plan=plan["plan"])
        result["playtest"] = walked
        step(f"{walked['passed']}/{walked['routes']}")
        zb.call("engine_set_time", hour=12, minute=0)
        town = zb.call("get_waypoint", name="WB_TOWN")["position"]
        d = math.hypot(town[0], town[2]) or 1.0
        views = {"osada": ([town[0] - 2600, town[1] + 1600, town[2] - 3000], town), "wyspa": ([town[0] + town[0] / d * 5000, town[1] + 2600, town[2] + town[2] / d * 5000], town)}
        for view, (position, target) in views.items():
            zb.call("set_camera", position=position, target=target)
            time.sleep(3)
            shutil.copyfile(zb.call("screenshot", name="demo")["path"], work / f"{view}.png")
        step("paczka")
        pack(zb, saved["path"], work, result, seed, args.number)
    finally:
        zb.close()
    (work / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    (work / "NIE_USUWAC.txt").write_text(f"WorldBuilder Demo Island, wersja {label}. Nie usuwać przy porządkowaniu dysku. Przepis: docs/worldbuilder/demo-island.json.\n", encoding="utf-8")
    work.rename(out)
    step(f"gotowe: {out.relative_to(ROOT)}")
    print(json.dumps({k: v for k, v in result.items() if k != "playtest"}, ensure_ascii=False, indent=1))
    failed = [r for r in walked["results"] if not r["ok"]]
    print("nieudane trasy:", json.dumps(failed, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
