#!/usr/bin/env python3
"""WorldBuilder w prawdziwym Gothic II, wyłącznie przez publiczne polecenia programu (stdio), tak jak pracuje agent.

Sprawdza: specyfikację i odmowy, powtarzalność planu, jedną rewizję wb_apply (undo i redo), odzyskanie sesji po zabiciu programu,
zgodność świata z planem po zapisie i ponownym otwarciu, pochodzenie obok zapisu i przejścia postaci do każdego pomieszczenia.

  python scripts/app/scenario_worldbuilder.py --seed 21     -> build/app-worldbuilder/<znacznik>/result.json + klatki PNG
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class ApiError(Exception):
    def __init__(self, command, error):
        super().__init__(f"{command}: {error.get('code')}: {error.get('message')} {json.dumps(error.get('details') or {}, ensure_ascii=False)[:500]}")
        self.code = error.get("code")


class Program:
    def __init__(self):
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
        self.process = subprocess.Popen([sys.executable, "-m", "zenbridge", "stdio"], cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")

    def call(self, command, /, **params):
        self.process.stdin.write(json.dumps({"command": command, "params": params}) + "\n")
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError(f"program zakończył się podczas {command}")
        reply = json.loads(line)
        if not reply["ok"]:
            raise ApiError(command, reply["error"])
        return reply["result"]

    def refused(self, command, /, **params):
        try:
            self.call(command, **params)
        except ApiError as e:
            return e.code
        return None

    def kill(self):
        self.process.kill()
        self.process.wait(timeout=30)

    def close(self):
        if self.process.poll() is None:
            try:
                self.call("shutdown")
                self.process.wait(timeout=60)
            except Exception:  # noqa: BLE001
                self.kill()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=21)
    ap.add_argument("--no-walk", action="store_true")
    args = ap.parse_args()
    out = ROOT / "build" / "app-worldbuilder" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    checks, data, started = [], {}, time.time()

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": str(detail)})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {str(detail)[:400]}", flush=True)

    def step(text):
        print(f"[{time.time() - started:6.0f}s] {text}", flush=True)
    zb = Program()
    try:
        stamp = int(time.time())
        spec = {"type": "island", "seed": args.seed}
        check("describe_has_group", {"wb_plan", "wb_apply", "wb_check", "wb_playtest"} <= {c["command"] for c in zb.call("describe", group="worldbuilder")["commands"]})
        zb.call("new_world", name=f"scwb-{stamp}")
        codes = [zb.refused("wb_plan", spec=s) for s in ({}, {"type": "island"}, {"type": "island", "seed": 1, "radius": 5}, {"type": "island", "seed": 1, "nieznane": 2}, {"type": "island", "seed": 1, "features": ["zamek"]})]
        check("bad_specs_refused", codes == ["invalid_spec"] * 5, codes)
        check("unknown_plan_refused", zb.refused("wb_apply", plan="brak") == "plan_not_found")
        step("dwa plany z tej samej specyfikacji")
        first = zb.call("wb_plan", spec=spec)
        second = zb.call("wb_plan", spec=spec)
        data["plan"] = first
        plan = first["plan"]
        check("plan_is_repeatable", first["sha256"] == second["sha256"] and first["plan"] == second["plan"], first["sha256"][:16])
        check("plan_has_no_problems", not first["problems"], first["problems"])
        check("planning_left_the_world_alone", zb.call("status")["world"]["revision"] == 1 and zb.call("find_objects", limit=1)["total_matches"] == 0)
        view = zb.call("wb_plan_view", plan=plan)
        shutil.copyfile(view["path"], out / "map.png")
        zb.call("add_object", type="zCVob", name="PRZESZKODA", position=[0, 0, 0])
        check("apply_refuses_a_world_with_content", zb.refused("wb_apply", plan=plan) == "world_not_empty")
        zb.call("undo")
        step("wb_apply")
        before = zb.call("status")["world"]["revision"]
        report = zb.call("wb_apply", plan=plan)
        data["apply"] = report
        applied = zb.call("wb_check", plan=plan)
        check("world_matches_plan", applied["ok"], applied["problems"][:3])
        zb.call("undo")
        empty = (zb.call("find_objects", limit=1)["total_matches"], len(zb.call("waynet_export")["nodes"]), zb.call("geometry_summary")["polygons"], zb.call("status")["world"]["revision"])
        check("one_undo_removes_mesh_objects_and_waynet", empty == (0, 0, 0, before), empty)
        zb.call("redo")
        check("redo_restores_the_plan", zb.call("wb_check", plan=plan)["ok"])
        step("zabicie programu z niezapisanym światem i odzyskanie sesji")
        zb.kill()
        time.sleep(5)
        zb = Program()
        zb.call("recover_session")
        counts = (zb.call("find_objects", limit=1)["total_matches"], len(zb.call("waynet_export")["nodes"]), len(zb.call("bsp_summary")["sectors"]))
        check("recovery_restores_the_world", counts == (first["objects"], first["waypoints"], len(first["sectors"])), counts)
        zb.call("undo")
        check("recovered_apply_is_still_one_undo", zb.call("find_objects", limit=1)["total_matches"] == 0 and zb.call("geometry_summary")["polygons"] == 0)
        zb.call("redo")
        again = zb.call("wb_plan", spec=spec)
        check("another_process_makes_the_same_plan", again["sha256"] == first["sha256"], again["sha256"][:16])
        check("recovered_world_matches_plan", zb.call("wb_check", plan=plan)["ok"])
        saved = zb.call("save_world", name=f"SCWB_{args.seed}_{stamp}")
        data["saved"] = saved["path"]
        check("save_verified", saved["verified"])
        zb.call("open_world", path=saved["path"])
        reopened = zb.call("wb_check", plan=plan)
        check("reopened_world_matches_plan", reopened["ok"], reopened["problems"][:3])
        zb.call("refresh_preview")
        half = view["world_max"][0]
        town = zb.call("get_waypoint", name="WB_TOWN")["position"]
        zb.call("set_camera", position=[town[0] - 2600, town[1] + 1600, town[2] - 3000], target=town)
        time.sleep(3)
        zb.call("screenshot", name="scwb-warmup")
        shutil.copyfile(zb.call("screenshot", name="scwb-town")["path"], out / "town.png")
        _ = half
        if not args.no_walk:
            step(f"przejścia: {len(first['goals'])} tras")
            walked = zb.call("wb_playtest", plan=plan)
            data["playtest"] = walked
            check("every_goal_is_reachable", walked["ok"], f"{walked['passed']}/{walked['routes']} " + json.dumps([r for r in walked["results"] if not r["ok"]], ensure_ascii=False))
    except (ApiError, RuntimeError) as e:
        check("scenario_completed", False, e)
    finally:
        zb.close()
    origin = Path(str(data.get("saved", "")) + ".zbwb.json")
    if data.get("saved"):
        check("origin_saved_next_to_world", origin.is_file() and json.loads(origin.read_text(encoding="utf-8"))["spec"]["seed"] == args.seed)
    failed = [c for c in checks if not c["passed"]]
    (out / "result.json").write_text(json.dumps({"passed": not failed, "seconds": round(time.time() - started, 1), "checks": checks, "data": data}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(checks) - len(failed)}/{len(checks)} sprawdzeń, {time.time() - started:.0f} s -> {(out / 'result.json').relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
