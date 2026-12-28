#!/usr/bin/env python3
"""E2: cała wyspa z jednego ziarna, wyłącznie przez publiczne API ZenBridge, skompilowana i sprawdzona w prawdziwym Gothic II.

  python research/worldbuilder/e2_island.py --seed 11 [--lighting low] [--name WB_E2] [--no-walk]
Wynik: build/worldbuilder/e2/<znacznik>/result.json + klatki PNG; świat: sandbox/zenbridge/saves/<nazwa>.ZEN (poza Git).
"""
import argparse
import heapq
import json
import math
import shutil
import sys
import time

from wb import island
from wb.assets import Models
from wb.client import ROOT, ApiError, ZenBridge

GAME = json.loads((ROOT / "config/local.zenbridge.json").read_text(encoding="utf-8"))["game_dir"]


class Run:
    def __init__(self, kind):
        self.dir = ROOT / "build/worldbuilder" / kind / time.strftime("%Y%m%d-%H%M%S")
        self.dir.mkdir(parents=True)
        self.checks, self.data, self.started = [], {}, time.time()

    def check(self, name, passed, detail=""):
        self.checks.append({"name": name, "passed": bool(passed), "detail": str(detail)})
        print(f"  {'PASS' if passed else 'FAIL'}  {name}  {detail}", flush=True)

    def step(self, title):
        print(f"[{time.time() - self.started:6.0f}s] {title}", flush=True)

    def finish(self):
        failed = [c for c in self.checks if not c["passed"]]
        out = {"passed": not failed, "seconds": round(time.time() - self.started, 1), "checks": self.checks, "data": self.data}
        (self.dir / "result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        print(f"{len(self.checks) - len(failed)}/{len(self.checks)} sprawdzeń, {out['seconds']} s -> {(self.dir / 'result.json').relative_to(ROOT)}", flush=True)
        return 1 if failed else 0


def build_world(run, zb, plan, name, lighting):
    """Plan -> świat: siatka przez warsztat, obiekty i WayNet jedną transakcją, kompilacja w silniku."""
    exports = zb.exports
    obj = exports / "wb-island.obj"
    textures = {f[0]: island.TEXTURES.get(f[0], "" if f[0].startswith("P:") else f[0] + ".TGA") for f in plan.mesh.faces}
    plan.mesh.write_obj(obj, textures)
    zb.call("geometry_open", empty=True)
    imported = zb.call("geometry_import_obj", path=str(obj))
    run.check("mesh_import_complete", imported["added"] == len(plan.mesh.faces) and not imported["skipped_without_area"], imported)
    used = {f[0] for f in plan.mesh.faces}
    for material, properties in island.PROPERTIES.items():
        if material in used:
            zb.call("geometry_set_material", material=material, from_material=material, properties=properties)
    valid = zb.call("geometry_validate")
    run.check("geometry_valid", valid["ok"], {k: valid[k] for k in ("errors", "warnings")})
    changes = plan.changeset()
    before = zb.call("status")["world"]["revision"]
    applied = zb.call("changeset_apply", changeset=changes, on_conflict="abort")
    after = zb.call("status")["world"]["revision"]
    run.check("changeset_is_one_revision", after == before + 1, f"{before} -> {after}, operacji {changes['op_count']}")
    run.data["changeset"] = {"counts": changes["counts"], "reply": {k: v for k, v in applied.items() if not isinstance(v, (list, dict))}}
    zb.call("undo")
    run.check("undo_removes_everything", zb.call("find_objects", limit=1)["total_matches"] == 0 and not zb.call("waynet_export")["nodes"])
    zb.call("redo")
    run.check("redo_restores_everything", zb.call("find_objects", limit=1)["total_matches"] == changes["counts"]["add"])
    empty = sum(1 for o in changes["ops"] if o["op"] == "add" and o.get("visual") and "bbox" not in o.get("fields", {}))
    sample = zb.call("find_objects", visual_contains=".", limit=40)["objects"]
    zero = sum(1 for o in sample if zb.call("get_object", id=o["id"])["bbox"]["max"] == [0.0, 0.0, 0.0])
    run.check("objects_have_bounding_boxes", not empty and sample and not zero, f"bez bryły w planie: {empty}, zerowe w świecie: {zero}/{len(sample)}")
    run.step(f"kompilacja w silniku: {len(plan.mesh.faces)} ścian, oświetlenie {lighting}")
    report = zb.call("compile_geometry", lighting=lighting, mode="outdoor", timeout=5400)
    run.data["compile"] = report
    names = {s for f in plan.mesh.faces if f[0].startswith("P:") for s in f[0][2:].split("_") if s}
    found = {s["name"] for s in report["compiled"]["sectors"]}
    run.check("all_sectors_created", names == found, f"{len(found)}/{len(names)}, brak: {sorted(names - found)}")
    run.data["seconds"] = report["seconds"]
    saved = zb.call("save_world", name=name)
    run.data["saved"] = {k: v for k, v in saved.items() if not isinstance(v, (list, dict))}
    obj.unlink(missing_ok=True)
    obj.with_suffix(".mtl").unlink(missing_ok=True)
    return saved


def shot(run, zb, label, eye, target):
    zb.call("set_camera", position=eye, target=target)
    time.sleep(2.5)
    zb.call("screenshot", name="wb-warmup")
    time.sleep(0.6)
    path = zb.call("screenshot", name="wb-" + label.replace("_", "-"))["path"]
    shutil.copyfile(path, run.dir / f"{label}.png")


def route(plan, start, goal):
    near = {}
    for a, b in plan.edges:
        d = math.dist(plan.points[a], plan.points[b])
        near.setdefault(a, []).append((b, d))
        near.setdefault(b, []).append((a, d))
    best, previous, queue = {start: 0.0}, {}, [(0.0, start)]
    while queue:
        cost, node = heapq.heappop(queue)
        if node == goal:
            break
        for other, d in near.get(node, ()):
            if cost + d < best.get(other, math.inf):
                best[other], previous[other] = cost + d, node
                heapq.heappush(queue, (cost + d, other))
    if goal not in best:
        return None
    out = [goal]
    while out[-1] != start:
        out.append(previous[out[-1]])
    return out[::-1]


def walk(run, zb, plan, label, names):
    """Postać idzie kolejnymi waypointami z kolizjami silnika. Zwraca (udane odcinki, wszystkie, pierwszy zawód)."""
    zb.call("engine_hero_teleport", position=list(plan.points[names[0]]))
    zb.call("engine_world_time", frozen=False)
    time.sleep(1.5)
    reached, failed, repeats = 0, None, 0
    indoors = "_H" in names[-1] or "CRYPT" in names[-1] or "RUIN" in names[-1]  # silnik sam kończy rozkaz 65-99 cm przed celem (E2, ziarna 11 i 12), więc próg 110 to jego dokładność, a nie pobłażliwość testu
    for name in names[1:]:
        x, y, z = plan.points[name]
        zb.call("engine_hero_walk", position=[x, y, z], turn_first=indoors)
        distance = math.dist(zb.call("engine_hero_position")["pos"], (x, y, z))
        deadline = time.time() + 8 + distance / (60 if indoors else 90)
        ok, last, since = False, None, time.time()
        while time.time() < deadline:
            time.sleep(0.35)
            pos = zb.call("engine_hero_position")["pos"]
            if last is None or math.dist(pos, last) > 25:
                last, since = pos, time.time()
            elif time.time() - since > (4 if indoors else 2.5):  # silnik bywa, że kończy rozkaz w drodze; ponowienia są liczone w wyniku
                zb.call("engine_hero_walk", position=[x, y, z], turn_first=indoors)
                repeats += 1
                last, since = pos, time.time()
            if math.hypot(pos[0] - x, pos[2] - z) < (110 if indoors else 130) and abs(pos[1] - y) < 140:
                ok = True
                break
        if ok:
            reached += 1
        elif failed is None:
            failed = {"to": name, "stuck_at": [round(v) for v in pos], "target": [round(x), round(y), round(z)]}
            break
    zb.call("engine_world_time", frozen=True)
    run.data.setdefault("walks", {})[label] = {"legs": len(names) - 1, "reached": reached, "failed": failed, "repeated_orders": repeats}
    run.check(f"walk_{label}", failed is None, f"{reached}/{len(names) - 1} odcinków, ponowień {repeats} {failed or ''}")


def views(plan):
    r = plan.report
    t = plan.terrain
    town, y = r["town"], r["plaza_y"]
    out = [("01_town", [town[0] - 2600, y + 1700, town[1] - 3000], [town[0], y + 150, town[1]]), ("02_plaza_eye", [town[0] - 700, y + 190, town[1] - 500], [town[0] + 1500, y + 260, town[1] + 1500]),
           ("03_island", [town[0] * .6, 6500, -18500], [0, 900, 0]), ("04_mountains", [town[0], y + 2600, town[1]], [0, 1500, 9000])]
    if "pier" in r:
        p, s = plan.points["WB_PORT_PIER_1"], plan.points["WB_PORT_SHORE"]
        out.append(("05_port", [p[0] + 2600, 900, p[2] - 1500], [p[0], 100, p[2]]))
        out.append(("06_shore_from_pier", [p[0], p[1] + 260, p[2]], [s[0] + (town[0] - s[0]) * .7, s[1] + 250, s[2] + (town[1] - s[2]) * .7]))
    for tag, a, b in (("07_crypt_out", "WB_CRYPT_OUT", "WB_CRYPT_DOOR"), ("08_crypt_hall", "WB_CRYPT_HALL_A", "WB_CRYPT_HALL_C"), ("09_cave_gate", "WB_CAVE_OUT", "WB_CAVE_GATE"),
                      ("10_cave_in", "WB_CAVE_IN", "WB_CAVE_FORK"), ("11_cave_room", "WB_CAVE_FORK", "WB_CAVE_ROOM_A"), ("12_road", "WB_ROAD_CRYPT_02", "WB_ROAD_CRYPT_04")):
        if a in plan.points and b in plan.points:
            p, q = plan.points[a], plan.points[b]
            back = 500 if "OUT" in a else 0
            d = math.dist(p, q) or 1
            out.append((tag, [p[0] - (q[0] - p[0]) / d * back, p[1] + 60 + back * .35, p[2] - (q[2] - p[2]) / d * back], [q[0], q[1] + 30, q[2]]))
    home = next(n for n in plan.points if n.endswith("_DOOR_IN"))
    room = home.replace("DOOR_IN", home.split("_")[1] + "0A")
    p, q = plan.points[home], plan.points[room]
    out.append(("13_room", [p[0], p[1] + 70, p[2]], [q[0] + (q[0] - p[0]), q[1] - 40, q[2] + (q[2] - p[2])]))
    for number in (0, 1, 2, 3):  # domy z zewnątrz, z wysokości oczu i z ukosa
        name = f"WB_H{number}_DOOR_"
        if name + "OUT" in plan.points:
            p, q = plan.points[name + "OUT"], plan.points[name + "IN"]
            d = math.hypot(p[0] - q[0], p[2] - q[2])
            fx, fz = (p[0] - q[0]) / d, (p[2] - q[2]) / d
            eye = (p[0] + fx * 750 + fz * 650, p[2] + fz * 750 - fx * 650)
            out.append((f"2{number}_house", [eye[0], max(t.sample(*eye), p[1] - 95) + 210, eye[1]], [q[0] - fx * 300, q[1] + 60, q[2] - fz * 300]))
    if "WB_BRIDGE0_A" in plan.points:
        p, q = plan.points["WB_BRIDGE0_A"], plan.points["WB_BRIDGE0_B"]
        dx, dz = q[0] - p[0], q[2] - p[2]
        out.append(("40_bridge", [p[0] + dx * .5 - dz * 1.0, p[1] + 420, p[2] + dz * .5 + dx * 1.0], [p[0] + dx * .5, p[1] - 100, p[2] + dz * .5]))
        out.append(("41_bridge_eye", [p[0] - dx * .35, p[1] + 120, p[2] - dz * .35], [q[0], q[1], q[2]]))
    if "WB_RUIN_OUT" in plan.points:
        p, q = plan.points["WB_RUIN_OUT"], plan.points["WB_RUIN_IN"]
        dx, dz = q[0] - p[0], q[2] - p[2]
        out.append(("42_ruin", [p[0] - dx * 2.2 - dz * 1.4, p[1] + 260, p[2] - dz * 2.2 + dx * 1.4], [q[0], q[1] + 60, q[2]]))
        out.append(("43_ruin_in", [p[0], p[1] + 70, p[2]], [plan.points["WB_RUIN_D1"][0], q[1] + 10, plan.points["WB_RUIN_D1"][2]]))
    if "pier" in r:  # plaża wzdłuż brzegu i z góry
        s = plan.points["WB_PORT_SHORE"]
        angle = math.radians(r["pier"]["yaw"] + 90)
        eye = (s[0] + 500 * math.sin(angle), s[2] + 500 * math.cos(angle))
        far = (s[0] + 4500 * math.sin(angle), s[2] + 4500 * math.cos(angle))
        out.append(("30_beach_eye", [eye[0], max(0, t.sample(*eye)) + 190, eye[1]], [far[0], 60, far[1]]))
        out.append(("31_beach_above", [eye[0], 1500, eye[1]], [far[0] - (far[0] - eye[0]) * .5, 0, far[1] - (far[1] - eye[1]) * .5]))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--lighting", default="low")
    ap.add_argument("--name", default="WB_E2")
    ap.add_argument("--no-walk", action="store_true")
    args = ap.parse_args()
    run = Run("e2")
    with ZenBridge() as zb:
        try:
            zb.call("new_world", name=f"wbe2-{int(time.time())}")
            zb.call("asset_mount_game", game_dir=GAME)
            run.step(f"plan wyspy, ziarno {args.seed}")
            clock = time.perf_counter()
            plan = island.generate(args.seed, Models(zb, zb.exports))
            run.data["plan"] = {**plan.report, "faces": len(plan.mesh.faces), "objects": len(plan.ops), "waypoints": len(plan.points), "edges": len(plan.edges), "seconds": round(time.perf_counter() - clock, 1)}
            run.check("plan_has_no_problems", not plan.report["problems"], plan.report["problems"])
            saved = build_world(run, zb, plan, f"{args.name}_{int(time.time())}", args.lighting)
            run.step("ponowne otwarcie zapisu i podgląd w silniku")
            zb.call("open_world", path=saved["path"], discard=True)
            zb.call("refresh_preview")
            for label, eye, target in views(plan):
                shot(run, zb, label, eye, target)
            if not args.no_walk:
                run.step("przejścia postaci")
                goals = [n for n in ("WB_PORT_PIER_2", "WB_CRYPT_HALL_C", "WB_CRYPT_SIDEA", "WB_CRYPT_SIDEB", "WB_CAVE_ROOM_A", "WB_CAVE_ROOM_B", "WB_RUIN_LOW") if n in plan.points]
                goals += [n for n in plan.points if n.startswith("WB_H") and n.split("_")[-1][:1] == "H"]
                for goal in goals:
                    names = route(plan, goal[:goal.index("_", 3)] + "_GATE" if goal.startswith("WB_H") else "WB_TOWN", goal)
                    if names is None:
                        run.check(f"walk_{goal}", False, "brak połączenia w WayNecie")
                    else:
                        walk(run, zb, plan, goal, names)
        except ApiError as e:
            run.check("scenario_completed", False, f"{e} {json.dumps(e.details, ensure_ascii=False)[:1500]}")
    return run.finish()


if __name__ == "__main__":
    sys.exit(main())
