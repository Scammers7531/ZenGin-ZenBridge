"""Przejścia postaci w silniku po trasach planu. Wykonawca dostaje tylko funkcję wydającą polecenia silnika."""
import heapq
import math
import time

ARRIVED_INSIDE, ARRIVED_OUTSIDE = 110.0, 130.0  # silnik kończy rozkaz 65-99 cm przed celem (E2)


def goals(plan):
    """Pomieszczenia i końce dróg; każdy ma być osiągalny z osady."""
    named = [n for n in plan.points if n in ("WB_CRYPT_HALL_C", "WB_CRYPT_SIDEA", "WB_CRYPT_SIDEB", "WB_CAVE_ROOM_A", "WB_CAVE_ROOM_B", "WB_RUIN_LOW", "WB_SMITHY")]
    piers = sorted((n for n in plan.points if n.startswith("WB_PORT_PIER_")), key=lambda n: int(n.rsplit("_", 1)[1]))
    named += [n for n in plan.points if n.startswith("WB_CAMP_")]
    return piers[-1:] + named + [n for n in plan.points if n.startswith("WB_H") and n.split("_")[-1][:1] == "H"]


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


def open_doors(engine, plan, clock=time.time, sleep=time.sleep):
    """Postać otwiera wszystkie drzwi, jak gracz; rozkaz marszu sam tego nie robi, a zmiana samego stanu nie rusza skrzydła (E34). Zwraca drzwi, których się nie dało."""
    failed = []
    for op in plan.ops:
        if op["type"] != "oCMobDoor" or not op["visual"].upper().startswith("DOOR"):
            continue
        at = {"position": op["position"]}
        if engine("engine_mob_state", at).get("state") == 1:  # ponowne użycie zamknęłoby otwarte drzwi (E36)
            continue
        spots = engine("engine_mob_spots", at)["spots"]
        front = next((s for s in spots if "FRONT" in s["name"]), spots[0])["pos"]
        engine("engine_hero_teleport", {"position": [front[0], front[1] + 10, front[2]]})
        engine("engine_world_time", {"frozen": False})
        sleep(1.0)
        engine("engine_hero_use", {**at, "state": 1})
        deadline, opened = clock() + 10, False
        while clock() < deadline and not opened:
            sleep(0.3)
            opened = engine("engine_mob_state", at).get("state") == 1
        sleep(1.5)  # skrzydło jeszcze się obraca
        if not opened:
            failed.append([round(v) for v in op["position"]])
    return failed


def run(engine, plan, wanted, clock=time.time, sleep=time.sleep):
    """engine(polecenie, parametry). Zwraca wynik każdej trasy; pierwszy zawód kończy trasę i podaje miejsce."""
    results = []
    position = lambda: engine("engine_hero_position", {})["pos"]  # noqa: E731
    stuck_doors = open_doors(engine, plan, clock, sleep)
    for goal in wanted:
        start = goal[:goal.index("_", 3)] + "_GATE" if goal.startswith("WB_H") else "WB_TOWN"
        names = route(plan, start, goal)
        if names is None:
            results.append({"goal": goal, "ok": False, "reason": "no_waynet_route"})
            continue
        inside = "_H" in goal or "CRYPT" in goal or "RUIN" in goal  # bez obrotu w miejscu postać zatacza łuk 1,5 m i wpada na ścianę (E5, E26)
        near = ARRIVED_INSIDE if inside else ARRIVED_OUTSIDE
        engine("engine_hero_teleport", {"position": list(plan.points[names[0]])})
        engine("engine_world_time", {"frozen": False})
        sleep(1.5)
        reached, repeats, failed = 0, 0, None
        try:
            for name in names[1:]:
                x, y, z = plan.points[name]
                order = {"position": [x, y, z], "turn_first": inside}
                engine("engine_hero_walk", order)
                deadline = clock() + 8 + math.dist(position(), (x, y, z)) / (60 if inside else 90)
                last, since, ok, trace, begun = None, clock(), False, [], clock()
                while clock() < deadline:
                    sleep(0.35)
                    p = position()
                    trace.append([round(clock() - begun, 1), *(round(v) for v in p)])
                    if math.hypot(p[0] - x, p[2] - z) < near and abs(p[1] - y) < 140:
                        ok = True
                        break
                    if last is None or math.dist(p, last) > 25:
                        last, since = p, clock()
                    elif clock() - since > 3:  # silnik bywa, że kończy rozkaz w drodze; ponowienia są w wyniku
                        engine("engine_hero_walk", order)
                        repeats += 1
                        last, since = p, clock()
                if not ok:
                    failed = {"waypoint": name, "stopped_at": [round(v) for v in p], "target": [round(x), round(y), round(z)], "trace": trace[::max(1, len(trace) // 12)]}  # [sekunda, x, y, z]
                    break
                reached += 1
        finally:
            engine("engine_world_time", {"frozen": True})
        results.append({"goal": goal, "ok": failed is None, "legs": len(names) - 1, "reached": reached, "repeated_orders": repeats, **({"failed": failed} if failed else {})})
    good = sum(r["ok"] for r in results)
    return {"ok": good == len(results) and not stuck_doors, "stuck_doors": stuck_doors, "passed": good, "routes": len(results), "results": results}
