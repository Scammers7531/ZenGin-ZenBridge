#!/usr/bin/env python3
"""Każde edytowalne pole każdej tworzonej klasy odczytane z pamięci Gothic II (kopia testowa).

Dlaczego: test „ustaw, zapisz, wczytaj przez ZenBridge” nie widzi błędu, który tak samo psuje zapis i odczyt. Tak przez cały etap RC
ukrywał się zły układ bitów anim_mode, bias i ambient (łatka ZenKit 0018).

Dla każdej klasy z list_classes powstaje obiekt wzorcowy i po jednym obiekcie na każde pole z list_properties, ze zmienionym tylko tym
polem. Silnik wczytuje świat, a jego własny archiwizator (vob_archive) oddaje pola z pamięci gry. Zaliczenie pola: względem wzorca
zmieniło się dokładnie jedno pole archiwum i ma dokładnie ustawioną wartość. Wyjątki są wypisane w EXCEPTIONS z powodem.
Pola wspólne spoza list_properties (nazwa, model, pozycja, kolizje…) sprawdza COMMON: razem z 7 polami z listy to wszystkie 17 pól zCVob.

  python scripts/app/scenario_engine_fields.py [--classes zCVob,zCTrigger]
Wynik: build/app-engine-fields/<znacznik>/result.json (w measurements: pole API -> pole silnika i wartość)
"""
import argparse
import json
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apisuite  # noqa: E402  (fixture_path: mały świat testowy)
import diag_light_sectors as dl  # noqa: E402
import scenario_agent as sa  # noqa: E402

ROOT = sa.ROOT
ARCHIVE = dl.GAME_DLL.parent.parent.parent / "zenbridge-vob-archive.txt"
SKIP = {"position_frames", "target_frames", "keyframes"}  # tablice obiektów: scenario_cameras, scenario_api_world_edits, scenario_modder
NUMBERS = {"integer": [7, 3, 2, 1, 0], "number": [12.5, 0.5]}
SPECIAL = {"contents": "ITFO_APPLE:3", "color": [10, 20, 30, 255], "color_animation_list": [[10, 20, 30, 255], [40, 50, 60, 255]],
           "range_animation_scale": [1.5, 2.5], "amplitude": [1.5, 2.5, 3.5], "slaves": ["ZBF_SLAVE"], "instance": "ITFO_APPLE",
           "targets": [{"name": "ZBF_TARGET", "delay": 2.5}],
           "inner_range_percentage": 0.5,  # ułamek 0-1; silnik obcina większe wartości do 1
           "fx": "ZSUN_FLARE", "lensflare_fx": "ZSUN_FLARE"}  # silnik zachowuje tylko efekt, który zna (Lensflare.zen)
CLASS_PROPERTIES = {"zCVobLight": {"is_static": False}}  # pola animacji silnik zapisuje tylko dla światła dynamicznego
SAVE_GAME_ONLY = ["oCItem.amount", "oCItem.flags"]  # program ma odmówić: plik świata tych pól nie przechowuje
# Dodatkowe pola, które silnik sam zmienia razem z ustawianym: {(klasa, pole): pola silnika}
SIDE_EFFECTS = {("zCVobLight", "is_static"): None,  # światło statyczne nie ma pól dynamicznych, więc znikają z archiwum
                ("zCTriggerList", "targets"): {"triggerTarget0", "fireDelay0"},
                ("zCVobSound", "volume_type"): {"sndVolType", "sndRadius"}, ("zCVobSoundDaytime", "volume_type"): {"sndVolType", "sndRadius"},
                ("zCMover", "auto_rotate"): {"autoRotate", "trafoOSToWSRot"}}  # mover obraca się w kierunku ruchu
# Pola, których silnik nie oddaje tak, jak są zapisane. Każde wyjątkowe zachowanie jest sprawdzane (funkcja), a nie tylko pomijane.
EXCEPTIONS = {
    "ease_last": ("silnik zeruje easeFromLastKey zaraz po wczytaniu (Gothic2.exe 0x4BFD01)", lambda diff: diff == {}),
    "range_animation_scale": ("silnik wczytuje z listy tylko pierwszą wartość (pętla kończy się po 0x60A417)", lambda diff: {k: v[1] for k, v in diff.items()} == {"rangeAniScale": ["1.5"]}),
}


def destroyed_in_game_save():
    """{nazwa obiektu: isDestroyed} ze świata, który gra zapisała ze swojej pamięci (save_world, tekstowy ZEN).

    vob_archive działa w trybie właściwości, w którym oCMOB::Archive pomija to pole (Gothic2.exe 0x71C66E); zwykły zapis świata go nie pomija."""
    name = f"zb-fields-{os.getpid()}.ZEN"
    path = dl.GAME_DLL.parent.parent.parent / "_work/Data/Worlds" / name
    try:
        answer = dl.raw_call(f"save_world {name}")
        if not answer.get("bytes"):
            raise RuntimeError(f"gra nie zapisała świata: {answer}")
        text = path.read_text(encoding="cp1250", errors="replace")
    finally:
        path.unlink(missing_ok=True)
    out, current = {}, None
    for key, value in re.findall(r"^\s*(vobName|isDestroyed)=\w+:(.*?)\s*$", text, re.M):
        if key == "vobName":
            current = value
        else:
            out[current] = int(value) != 0
    return out


def numbers(value):
    return [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?(?:e[-+]?\d+)?", value)]


# Pola wspólne spoza list_properties: pole API -> (wartość, pole silnika, sprawdzenie tekstu z archiwum silnika)
QUARTER_TURN = [0.0, 0.0, 1.0, 0.0, 1.0, 0.0, -1.0, 0.0, 0.0]
COMMON = {
    "name": ("ZBC_NAME_NEW", "vobName", lambda v: v == "ZBC_NAME_NEW"),
    "preset_name": ("ZBC_PRESET", "presetName", None),  # zob. DISCARDED
    "visual": ("NW_HARBOUR_BARREL_01.3DS", "visual", lambda v: v.upper() == "NW_HARBOUR_BARREL_01.3DS"),
    "show_visual": (None, "showVisual", None), "cd_static": (None, "cdStatic", None), "cd_dynamic": (None, "cdDyn", None), "vob_static": (None, "staticVob", None),
    "position": ([5000.0, 2100.0, 700.0], "trafoOSToWSPos", lambda v: near(numbers(v), [5000.0, 2100.0, 700.0])),
    "rotation": (QUARTER_TURN, "trafoOSToWSRot", lambda v: near(struct.unpack("<9f", bytes.fromhex(v)), QUARTER_TURN)),
    "bbox": ({"min": [-15.0, 1990.0, -25.0], "max": [35.0, 2045.0, 55.0]}, "bbox3DWS", lambda v: near(numbers(v), [-15.0, 1990.0, -25.0, 35.0, 2045.0, 55.0])),
}


# Silnik czyta presetName i od razu go odrzuca (0x5FF329), a zCVob::SetVobPresetName to pusta funkcja (0x5FE940): opis tylko dla edytora.
DISCARDED = {"preset_name"}


def near(got, want):
    return len(got) == len(want) and all(abs(a - b) < 0.05 for a, b in zip(got, want))


def build_common(zb):
    """Dla każdego pola wspólnego dwa obiekty: bez zmiany i ze zmianą. {pole: (nazwa wzorca, nazwa zmienionego, wartość)}"""
    plan = {}
    for field, (value, _, _) in COMMON.items():
        base, new = f"ZBC_{field.upper()}_A", f"ZBC_{field.upper()}_B"
        ids = [zb.call("add_object", type="zCVob", name=n, position=[0.0, 2000.0, 0.0])["id"] for n in (base, new)]
        if value is None:
            value = not zb.call("get_object", id=ids[1])[field]
        zb.call("set_property", id=ids[1], field=field, value=value)
        plan[field] = (base, value if field == "name" else new, value)
    return plan


def compare_common(plan):
    table = {}
    for field, (base, new, value) in plan.items():
        key, test = COMMON[field][1:]
        old, now = (dict(archive(n, drop=()) or []) for n in (base, new))
        ignore = {"vobName"} - {key}
        diff = {k: [old.get(k), now.get(k)] for k in {**old, **now} if old.get(k) != now.get(k) and k not in ignore}
        if field in DISCARDED:
            table[field] = {"set": value, "engine": diff, "ok": bool(old) and now.get(key) == "" and diff == {}, "exception": "silnik odrzuca pole przy wczytaniu"}
            continue
        ok = bool(old) and key in diff and diff[key][1] is not None and (test(diff[key][1]) if test else (numbers(diff[key][1])[0] != 0) == value)
        allowed = {key} | ({"bbox3DWS"} if field in ("position", "rotation", "visual") else set())  # bryła wynika z pozycji, obrotu i modelu
        table[field] = {"set": value, "engine": diff, "ok": ok and set(diff) <= allowed}
    return table


def archive(name, drop=("vobName", "bbox3DWS", "trafoOSToWSPos")):
    """Pola obiektu z archiwizatora silnika w kolejności zapisu: [(pole, wartość)]; None, gdy silnik nie ma obiektu."""
    r = dl.raw_call(f"vob_archive {name}")
    if not r.get("found"):
        return None
    text = ARCHIVE.read_text(encoding="cp1250", errors="replace")
    ARCHIVE.unlink()
    rows = re.findall(r"^\s*(\w+)=[^:\n]*:(.*)$", text, re.M)
    return [(k, v.strip()) for k, v in rows if k not in drop]


def changed(base, rows):
    """Pola różne od wzorca. Dodatkowe wiersze (np. elementy listy) też są różnicą."""
    a, b = {}, {}
    for target, source in ((a, base), (b, rows)):
        for k, v in source:
            target.setdefault(k, []).append(v)
    return {k: (a.get(k), b.get(k)) for k in list(dict.fromkeys(list(a) + list(b))) if a.get(k) != b.get(k)}


def flat(value):
    if isinstance(value, dict):
        return [x for v in value.values() for x in flat(v)]
    return [x for v in value for x in flat(v)] if isinstance(value, list) else [value]


def carries(want, diff):
    """Czy zmienione wiersze zawierają dokładnie ustawioną wartość."""
    text = " ".join(v for _, new in diff.values() for v in (new or []))
    values = flat(want)
    if isinstance(want, bool):  # jednobitowe pole ze znakiem: silnik pokazuje „tak” jako -1
        got = numbers(text)
        return len(got) == 1 and (got[0] != 0) == want
    if all(isinstance(v, (bool, int, float)) for v in values):
        got = numbers(text)
        return all(any(abs(float(v) - g) < 0.01 for g in got) for v in values)
    return all((str(v).upper() in text.upper()) if isinstance(v, str) else any(abs(float(v) - g) < 0.01 for g in numbers(text)) for v in values)


def refused(zb, vob, field):
    try:
        zb.call("set_property", id=vob, field=field, value=3)
    except sa.ApiError as e:
        return e.code == "invalid_params"
    return False


def check_item(run, zb):
    before = zb.call("engine_find", name="ITFO_APPLE")["count"]
    vob = zb.call("add_object", type="oCItem", name="ZBF_ITEM_X", position=[30.0, 2100.0, 30.0], properties={"instance": "ITFO_APPLE"})["id"]
    zb.call("refresh_preview")
    found = [o for o in zb.call("engine_find", name="ITFO_APPLE")["objects"] if o["class"] == "oCItem" and max(abs(a - b) for a, b in zip(o["position"], (30.0, 2100.0, 30.0))) < 1.0]
    seen = zb.call("engine_object", id=vob)
    run.measurements["item"] = {"engine_object": seen, "by_instance": found, "before": before}
    run.check("item_instance_reaches_the_engine", len(found) == 1 or (seen.get("engine") or {}).get("class") == "oCItem", json.dumps(run.measurements["item"], ensure_ascii=False)[:300])


def build(run, zb, only):
    """Tworzy obiekty; zwraca {klasa: {"base": nazwa, "fields": {pole: (nazwa, wartość)}}}."""
    plan, unset = {}, []
    classes = [c["name"] for c in zb.call("list_classes")["classes"]]
    for number, cls in enumerate(classes):
        if (only and cls not in only) or cls in ("oCNpc", "zCCamTrj_KeyFrame"):
            continue  # oCNpc: scenario_npc_zen (w świecie tylko instancja); klatka kamery: nie jest samodzielnym obiektem świata

        where = [10.0 * number, 2000.0, 0.0]

        def add(name, **properties):
            vob = zb.call("add_object", type=cls, name=name, position=where, properties={**CLASS_PROPERTIES.get(cls, {}), **properties})["id"]

            if cls == "zCMover":  # prędkość i tryby ruchu istnieją w pliku tylko razem z klatkami
                for step in (0.0, 100.0):
                    zb.call("mover_key", id=vob, op="add", position=[step, 2000.0, 0.0], rotation=[0.0, 0.0, 0.0, 1.0])
            return vob

        entry = plan[cls] = {"base": f"ZBF_{number}_BASE", "fields": {}, "positions": {}}
        fields = zb.call("list_properties", id=add(entry["base"]))["properties"]
        if cls == "oCItem":  # przedmiot nosi w grze nazwę instancji, więc sprawdza go osobno check_item
            unset += [f"{cls}.{f['name']}" for f in fields if f["class"] != "VirtualObject" and f["name"] != "instance" and refused(zb, add("ZBF_ITEM"), f["name"])]
            del plan[cls]
            continue
        if cls == "zCVobLevelCompo" and all(f["class"] == "VirtualObject" for f in fields):
            del plan[cls]  # bez własnych pól; silnik scala obiekt poziomu z istniejącym
            continue
        for index, prop in enumerate(fields):
            field, kind, default = prop["name"], prop["type"], prop["value"]
            if field in SKIP or (cls != "zCVob" and prop["class"] == "VirtualObject"):
                continue  # pola wspólne mają jeden zapis dla wszystkich klas; sprawdza je zCVob
            name = f"ZBF_{number}_{index}"
            if field in SPECIAL:
                candidates = [SPECIAL[field]]
            elif kind == "boolean":
                candidates = [not default]
            elif kind == "string":
                candidates = [f"ZBQ_{field.upper()}"]
            else:
                candidates = NUMBERS.get(kind, [])
            if cls.startswith("oCMob"):  # osobne miejsca: engine_mob_state szuka obiektu po pozycji
                where = entry["positions"][field] = [1000.0 * number, 2000.0, 400.0 * (index + 1)]
            vob = add(name)
            for value in candidates:
                if value == default:
                    continue
                try:
                    zb.call("set_property", id=vob, field=field, value=value)
                except sa.ApiError:
                    continue
                entry["fields"][field] = (name, value)
                break
            else:
                unset.append(f"{cls}.{field} ({kind}, {default})")
    run.check("only_savegame_fields_are_refused", unset == ([] if only and "oCItem" not in only else SAVE_GAME_ONLY), "; ".join(unset))
    return plan


def compare(run, zb, plan):
    table, problems, destroyed = {}, [], destroyed_in_game_save()
    bases = run.measurements["engine_archive_of_base_objects"] = {}
    for cls, entry in plan.items():
        base = archive(entry["base"])
        if base is None:
            problems.append(f"{cls}: brak obiektu w silniku")
            continue
        bases[cls] = base
        for field, (name, value) in entry["fields"].items():
            rows = archive(name)
            if rows is None:
                problems.append(f"{cls}.{field}: brak obiektu w silniku")
                continue
            diff = changed(base, rows)
            extra = SIDE_EFFECTS.get((cls, field), set())
            if extra is None:
                ok = {k: v[1] for k, v in diff.items()}.get("lightStatic") == ["1"] and value is True
            elif field == "sprite_camera_facing_mode":  # dwubitowe pole ze znakiem: 2 (FULL) silnik pokazuje jako -2
                ok = list(diff) == ["visualCamAlign"] and int(diff["visualCamAlign"][1][0]) % 4 == value
            else:
                ok = (len(diff) == 1 or set(diff) == extra) and carries([c[:3] for c in value] if field == "color_animation_list" else value,  # lista kolorów w pliku nie ma alfy
                                                                              {k: v for k, v in diff.items() if k != "trafoOSToWSRot"})
            if field == "state_count":  # archiwizator w trybie właściwości pomija stateNum; stan obiektu w grze go podaje
                state = zb.call("engine_mob_state", position=entry["positions"][field])
                diff, ok = {"state_num": [None, [state.get("state_num")]]}, diff == {} and state.get("name") == name and state.get("state_num") == value
            if field == "destroyed":  # wzorzec i obiekt z polem ustawionym na True, oba ze świata zapisanego przez grę
                seen = [destroyed.get(entry["base"]), destroyed.get(name)]
                diff, ok = {"isDestroyed": seen}, diff == {} and value is True and seen == [False, True]
            table[f"{cls}.{field}"] = {"set": value, "engine": {k: v for k, v in diff.items()}, "ok": ok}
            if ok:
                continue
            reason, holds = EXCEPTIONS.get(field, (None, None))
            if reason and holds(diff):
                table[f"{cls}.{field}"]["exception"] = reason
            else:
                problems.append(f"{cls}.{field}={value}: {json.dumps(diff, ensure_ascii=False)[:160]}")
    return table, problems


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--classes", help="tylko te klasy (po przecinku)")
    args = parser.parse_args()
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-engine-fields" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = sa.Run(out_dir)
    world, ini_hash = apisuite.fixture_path(), sa.ini_baseline()
    world_hash = sa.sha256(world)
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        run.step("obiekt na każde pole każdej klasy")
        zb.call("open_world", path=str(world), discard=True)
        plan = build(run, zb, set(args.classes.split(",")) if args.classes else None)
        common = build_common(zb) if not args.classes or "zCVob" in args.classes.split(",") else {}
        total = sum(len(e["fields"]) for e in plan.values())
        run.step(f"wczytanie w silniku: {len(plan)} klas, {total} pól")
        zb.call("refresh_preview")
        table, problems = compare(run, zb, plan)
        run.measurements.update({"classes": len(plan), "fields": total, "confirmed": sum(1 for r in table.values() if r["ok"]), "table": table, "problems": problems})
        if common:
            seen = run.measurements["common"] = compare_common(common)
            wrong = {k: v for k, v in seen.items() if not v["ok"]}
            run.check("common_vob_fields_reach_the_engine_unchanged", len(seen) == len(COMMON) and not wrong, f"potwierdzone {len(seen) - len(wrong) - len(DISCARDED)}, wyjątki {len(DISCARDED)}, niezgodne {len(wrong)} {json.dumps(wrong, ensure_ascii=False)[:500] if wrong else ''}")
        if not args.classes:
            check_item(run, zb)
        excused = [k for k, r in table.items() if not r["ok"] and r.get("exception")]
        run.check("every_class_and_field_was_read_from_the_engine", len(table) == total and total > 0, f"{len(table)} z {total}")
        run.check("every_field_reaches_the_engine_unchanged", not problems, f"potwierdzone {run.measurements['confirmed']}, wyjątki {len(excused)}, niezgodne {len(problems)}")
        for line in problems:
            print("     ", line)
    except Exception as e:  # noqa: BLE001  (wynik zapisujemy także przy błędzie)
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        try:  # zwykłe zamknięcie, żeby program sam przywrócił Gothic.ini
            zb.call("shutdown")
            program.wait(timeout=60)
        except Exception:  # noqa: BLE001
            program.kill()
            program.wait(timeout=15)
    run.check("program_exited", program.returncode == 0, f"exit={program.returncode}")
    run.check("source_world_unchanged", sa.sha256(world) == world_hash)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {(out_dir / 'result.json').relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
