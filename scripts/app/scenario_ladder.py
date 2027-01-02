#!/usr/bin/env python3
"""Czy postać wchodzi i schodzi po drabinie w prawdziwym Gothic II? (F16, E38)

Model LADDER_n prowadzi na podest o wysokości 100 * n: dolne miejsce użycia leży 48,6 przed drabiną, górne 48,6 za nią (węzły ZS_POS0 i ZS_POS1).
Przy każdym podeście stoi drabina; postać chwyta ją tak jak gracz, wspina się klawiszem „do przodu”, przechodzi po podeście, wraca i schodzi klawiszem „do tyłu”.

  python scripts/app/scenario_ladder.py [--sizes 2,3,5,9]   -> build/app-ladder/<znacznik>/result.json
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_worldbuilder import ROOT, ApiError, Program  # noqa: E402

Z, GAP = 1600, 8  # płaszczyzna drabiny i odstęp podestu od niej
START = 98.0  # środek postaci stojącej na podłodze


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", default="2,3,5,9")
    sizes = [int(n) for n in ap.parse_args().sizes.split(",")]
    out = ROOT / "build" / "app-ladder" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    checks, tracks, program = [], {}, Program()
    call = program.call

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {str(detail)[:900]}", flush=True)

    hero = lambda: call("engine_hero_state")  # noqa: E731

    def wait(done, seconds=10):
        end = time.time() + seconds
        s = hero()
        while time.time() < end and not done(s):
            time.sleep(0.25)
            s = hero()
        return s

    def climb(key, track, rungs):
        """Trzyma klawisz, aż postać zejdzie z drabiny, tak jak gracz. Zwraca ostatni stan."""
        time.sleep(1.5)  # chwyt drabiny ma własną animację
        call("engine_hero_press", key=key, hold=4 + 2 * rungs)
        end = time.time() + 4 + 2 * rungs
        while time.time() < end:
            s = hero()
            track.append([round(v, 1) for v in s["pos"]] + [s["mob"] and s["mob"]["state"], s["body_state"]])
            if not s["mob"]:
                break
            time.sleep(0.2)
        call("engine_hero_press", key=key, hold=0.01)
        return wait(lambda s: not s["mob"] and not s["queue"], 5)
    try:
        call("new_world", name=f"ladder{int(time.time())}", discard=True)
        call("add_object", type="zCVobStartpoint", name="START", position=[400, 120, 400])
        call("geometry_open", empty=True)
        width = 900 * len(sizes) + 600
        call("geometry_add_faces", faces=[{"material": "FLOOR", "facing": [0, 1, 0], "vertices": [[0, 0, 0], [width, 0, 0], [width, 0, 3200], [0, 0, 3200]]}])
        for x in (0, width):
            call("geometry_add_box", min=[x - 40, 0, 0], max=[x + 40, 300, 3200], material="FLOOR")
        for i, n in enumerate(sizes):
            x = 700 + 900 * i
            call("geometry_add_box", min=[x - 250, 0, Z + GAP], max=[x + 250, 100 * n, Z + 700], material="FLOOR")
        call("compile_geometry", lighting="none", timeout=1200)
        for i, n in enumerate(sizes):
            call("add_object", type="oCMobLadder", name=f"ZB_LADDER_{n}", position=[700 + 900 * i, 0, Z], visual=f"LADDER_{n}.ASC", properties={"cd_static": False, "cd_dynamic": False})
        call("refresh_preview", full=True)
        call("engine_world_time", frozen=False)
        time.sleep(1)
        for i, n in enumerate(sizes):
            x, top = 700 + 900 * i, 100 * n
            spot, track = [x, 0, Z], []
            tracks[n] = track
            try:
                info = call("engine_mob_spots", position=spot)
                track.append({"spots": info["spots"], "mob": info["mob"]})
                call("engine_hero_teleport", position=[x, 110, Z - 320])
                time.sleep(0.8)
                call("engine_hero_use", position=spot, state=1)
                s = wait(lambda s: s["mob"], 10)
                check(f"ladder_{n}_is_grabbed_from_below", s["mob"], json.dumps([s["pos"], s["mob"], info["spots"]])[:700])
                s = climb("up", track, n)
                check(f"ladder_{n}_leads_to_the_platform", not s["mob"] and abs(s["pos"][1] - top - START) < 25 and s["pos"][2] > Z, json.dumps([s["pos"], track[1:12]]))
                shot = Path(call("screenshot", name=f"ladder-{n}")["path"])
                (out / f"gora-{n}.png").write_bytes(shot.read_bytes())
                call("engine_hero_walk", position=[x, top + START, Z + 450], turn_first=True)
                s = wait(lambda s: s["pos"][2] > Z + 330, 8)
                check(f"ladder_{n}_hero_walks_on_the_platform", s["pos"][2] > Z + 330 and s["pos"][1] > top + 60, json.dumps(s["pos"]))
                call("engine_hero_use", position=spot, state=1)
                s = wait(lambda s: s["mob"], 10)
                check(f"ladder_{n}_is_grabbed_from_above", s["mob"], json.dumps([s["pos"], s["mob"]])[:500])
                track.append("down")
                s = climb("down", track, n)
                check(f"ladder_{n}_leads_back_down", not s["mob"] and s["pos"][1] < START + 25 and s["pos"][2] < Z and s["health"] == s["health_max"], json.dumps([s["pos"], s["health"], track[-12:]]))
            except ApiError as e:
                check(f"ladder_{n}_completed", False, str(e)[:500])
    except Exception as e:  # noqa: BLE001
        check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        program.close()
    bad = [c for c in checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"passed": not bad, "checks": checks, "tracks": tracks}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'PASSED' if not bad else 'FAILED'}: {len(checks) - len(bad)}/{len(checks)} -> {out}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
