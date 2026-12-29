#!/usr/bin/env python3
"""Czy Gothic II widzi to samo w świecie źródłowym i w zapisach ZenBridge? (zgłoszenie z testu RC1 na modzie GO3, 2026-12-29)

Świat ze Spacera ma visualCamAlign -2 i -1 oraz korzeń oCWorld w wersji 36865. RC1 zmieniał je przy zapisie na 254, 255 i 64513, więc zapis
był blokowany. Scenariusz robi taki świat ze świata testowego, zapisuje go programem (ASCII i BIN_SAFE, po dodaniu obiektu, undo i redo),
a potem gra wczytuje kolejno źródło i oba zapisy i za każdym razem sama zapisuje świat ze swojej pamięci. Porównywane jest to, co wypisał silnik.

  python scripts/app/scenario_raw_values.py [--world świat.ZEN w ASCII z takimi wartościami]     -> build/app-raw-values/<znacznik>/result.json
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apisuite  # noqa: E402
import diag_light_sectors as dl  # noqa: E402
import scenario_agent as sa  # noqa: E402

ROOT = sa.ROOT
WORLDS = dl.GAME_DLL.parent.parent.parent / "_work/Data/Worlds"
VALUES = (-1, -1, -1, -2, -2, -1, -1)


def raw_state(path):
    """(wersja korzenia, {(klasa, nazwa, pozycja): [(visualCamAlign, visualAniMode), ...]}) z tekstowego ZEN, prosto z pliku.

    Lista, bo w jednym miejscu bywa kilka takich samych obiektów."""
    text = path.read_bytes().decode("cp1250", errors="replace")
    root = int(re.search(r"\[% oCWorld:zCWorld (\d+)", text)[1])
    out, cls, item = {}, None, {}
    for line in re.finditer(r"^\s*(?:\[\S+ (\S+) (\d+) \d+\]|(trafoOSToWSPos|vobName|visualCamAlign|visualAniMode)=\w+:(.*?))\s*$", text, re.M):
        if line[1]:
            if line[1] not in ("%", "\xa7"):
                cls, item = line[1], {}
            continue
        item[line[3]] = line[4]
        if line[3] == "visualAniMode" and "trafoOSToWSPos" in item:
            where = tuple(round(float(v)) for v in item["trafoOSToWSPos"].split())
            out.setdefault((cls, item.get("vobName", ""), where), []).append((int(item["visualCamAlign"]), int(line[4])))
    return root, {k: sorted(v) for k, v in out.items()}


def negatives(state):
    return sorted(v[0] for values in state.values() for v in values if v[0] < 0)


def make_source(run, zb, folder):
    """Świat testowy w ASCII z wartościami, jakie zapisuje Spacer."""
    zb.call("open_world", path=str(apisuite.fixture_path()), discard=True)
    plain = Path(zb.call("save_world", name=f"zb_raw_plain_{os.getpid()}", format="ascii")["path"])
    data = plain.read_bytes()
    spots = [m.start() for m in re.finditer(rb"visualCamAlign=enum:0", data)]
    chosen = [spots[k * len(spots) // len(VALUES)] for k in range(len(VALUES))]
    for at, value in sorted(zip(chosen, VALUES), reverse=True):
        data = data[:at] + f"visualCamAlign=enum:{value}".encode() + data[at + len(b"visualCamAlign=enum:0"):]
    data = data.replace(b"[% oCWorld:zCWorld 64513 0]", b"[% oCWorld:zCWorld 36865 0]", 1)
    source = folder / "SOURCE.ZEN"
    source.write_bytes(data)
    for leftover in (plain, Path(f"{plain}.zbids.json")):
        leftover.unlink(missing_ok=True)
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--world", type=Path)
    args = parser.parse_args()
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = ROOT / "build" / "app-raw-values" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run, ini_hash = sa.Run(out_dir), sa.ini_baseline()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    placed, seen = [], {}
    try:
        hello = json.loads(program.stdout.readline())
        zb = sa.Client(hello["url"], hello["token"])
        source = args.world or make_source(run, zb, out_dir)
        version, state = raw_state(source)
        unusual = {k: v for k, v in state.items() if v[0][0] < 0}
        run.measurements["source"] = {"root_version": version, "objects": sum(map(len, state.values())), "negative_camera_align": negatives(state)}
        run.check("source_has_the_reported_values", version == 36865 and len(negatives(state)) >= 7, run.measurements["source"])

        run.step("program: otwarcie, edycja, zapis")
        opened = zb.call("open_world", path=str(source), discard=True)
        run.check("source_reads_without_losses", opened["source_integrity"]["ok"] is True, opened["source_integrity"])
        first = state and next(iter(state))
        zb.call("add_object", type="zCVob", name="ZB_RAW_NEW", position=list(first[2]))
        zb.call("undo")
        zb.call("redo")
        files = {"source": source}
        for fmt in ("ascii", "binsafe"):
            saved = zb.call("save_world", name=f"zb_raw_{fmt}_{os.getpid()}", format=fmt)
            run.check(f"{fmt}_save_is_verified", saved["verified"], saved.get("verification"))
            files[fmt] = Path(saved["path"])
            run.check(f"{fmt}_reopens_without_losses", zb.call("open_world", path=saved["path"], discard=True)["source_integrity"]["ok"] is True)
            run.check(f"{fmt}_contains_the_new_object", len(zb.call("find_objects", name_contains="ZB_RAW_NEW")["objects"]) == 1)
            if fmt == "ascii":
                root, written = raw_state(files[fmt])
                run.check("ascii_file_holds_the_same_raw_values", root == version and all(written.get(k) == v for k, v in state.items()), {"root_version": root, "negative_camera_align": negatives(written)})

        run.step("podgląd zapisanego świata")
        preview = zb.call("refresh_preview")
        binding = preview["preview"]["binding"]
        zb.call("screenshot", name="raw-values")
        zb.call("open_world", path=str(source), discard=True)  # punkt odniesienia: silnik sam zmienia część obiektów przy wczytaniu, także w źródle
        base = zb.call("refresh_preview")["preview"]["binding"]
        run.check("preview_of_the_save_matches_like_the_source", preview["preview"]["current"] is True and binding["unmatched"] == base["unmatched"]
                  and binding["matched"] == base["matched"] + 1, {"save": binding, "source": base})

        run.step("silnik: wczytanie źródła i zapisów, zapis z pamięci gry")
        for label, path in {"original": apisuite.fixture_path(), **files}.items():
            inside, back = WORLDS / f"ZB_RAW_{label.upper()}.ZEN", WORLDS / f"ZB_RAW_{label.upper()}_OUT.ZEN"
            placed += [inside, back]
            back.unlink(missing_ok=True)
            shutil.copyfile(path, inside)
            answer = dl.raw_call(f"open {inside.name}", timeout=900)
            run.check(f"engine_loads_{label}", answer.get("loaded_world") == inside.stem, answer)
            answer = dl.raw_call(f"save_world {back.name}", timeout=900)
            run.check(f"engine_saves_{label}", bool(answer.get("bytes")), answer)
            seen[label] = raw_state(back)
        run.measurements["engine_root_version"] = {k: v[0] for k, v in seen.items()}
        original = seen.pop("original")[1]
        engine = {k: v for k, v in seen["source"][1].items() if k in unusual}
        run.measurements["engine_writes_for_reported_objects"] = negatives(engine)
        dropped = [k for k in unusual if k not in engine]
        run.check("engine_itself_writes_the_negative_values", engine and all(engine[k] == unusual[k] for k in engine), run.measurements["engine_writes_for_reported_objects"])
        run.check("objects_the_engine_leaves_out_are_the_same_in_the_original_world", all(k not in original for k in dropped) and set(original) == set(seen["source"][1]),
                  {"left_out": [str(k) for k in dropped], "original": len(original), "source": len(seen["source"][1])})
        for label in ("ascii", "binsafe"):
            differs = {str(k): (v, seen[label][1].get(k)) for k, v in seen["source"][1].items() if seen[label][1].get(k) != v}
            extra = [k for k in seen[label][1] if k not in seen["source"][1]]
            run.measurements[f"engine_differences_{label}"] = {"differs": dict(list(differs.items())[:10]), "extra": [str(k) for k in extra][:10]}
            run.check(f"engine_sees_the_same_world_in_{label}", not differs and len(extra) == 1 and extra[0][1] == "ZB_RAW_NEW", run.measurements[f"engine_differences_{label}"])
    except Exception as e:  # noqa: BLE001  (wynik zapisujemy także przy błędzie)
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        try:  # zwykłe zamknięcie, żeby program sam przywrócił Gothic.ini
            zb.call("shutdown")
            program.wait(timeout=60)
        except Exception:  # noqa: BLE001
            program.kill()
            program.wait(timeout=15)
        for path in placed:
            path.unlink(missing_ok=True)
    run.check("gothic_ini_restored", sa.sha256(sa.INI) == ini_hash)
    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {(out_dir / 'result.json').relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
