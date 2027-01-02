"""Przejścia postaci w silniku po trasach planu. Wykonawca dostaje tylko funkcję wydającą polecenia silnika."""
import heapq
import math
import time

ARRIVED_INSIDE, ARRIVED_OUTSIDE = 110.0, 130.0  # silnik kończy rozkaz 65-99 cm przed celem (E2)


def goals(plan):
    """Pomieszczenia i końce dróg; każdy ma być osiągalny z osady."""
    named = [n for n in plan.points if n in ("WB_CRYPT_HALL_C", "WB_CRYPT_SIDEA", "WB_CRYPT_SIDEB", "WB_CAVE_ROOM_A", "WB_CAVE_ROOM_B", "WB_MINE_ROOM_A", "WB_MINE_ROOM_B", "WB_MINE_ROOM_C", "WB_RUIN_LOW", "WB_SMITHY", "WB_TOWER", "WB_CASTLE_YARD", "WB_CASTLE_WALK_SE")]
    piers = sorted((n for n in plan.points if n.startswith("WB_PORT_PIER_")), key=lambda n: int(n.rsplit("_", 1)[1]))
    named += [n for n in plan.points if n.startswith("WB_CAMP_")]
    return piers[-1:] + named + [n for n in plan.points if n.startswith("WB_H") and n.split("_")[-1][:1] == "H"] + [n for n in plan.points if n.startswith("WB_KEEP_KEEP") and n.count("_") == 2]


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


def open_gates(engine, plan, clock=time.time, sleep=time.sleep):
    """Postać przestawia dźwignię przed każdą zamkniętą bramą, jak gracz. Zwraca bramy, które nie ruszyły."""
    failed, done = [], set()
    movers = {op["name"]: op for op in plan.ops if op["type"] == "zCMover" and op["name"]}
    for op in plan.ops:
        target = op["properties"].get("mob_target") if op["type"] == "oCMobSwitch" and op["visual"].upper().startswith("LEVER") else None
        if target not in movers or target in done:
            continue
        done.add(target)
        closed = movers[target]["position"]
        away = lambda: math.dist(engine("engine_mover_state", {"name": target})["position"], closed)  # noqa: E731, B023
        if away() > 100:  # już otwarta; ponowne użycie by ją zamknęło
            continue
        at = {"position": op["position"]}
        spot = engine("engine_mob_spots", at)["spots"][0]["pos"]
        engine("engine_hero_teleport", {"position": [spot[0], spot[1] + 10, spot[2]]})
        engine("engine_world_time", {"frozen": False})
        sleep(1.0)
        engine("engine_hero_use", {**at, "state": 1})
        deadline, pulled = clock() + 25, False
        while clock() < deadline:
            sleep(0.4)
            mob = engine("engine_hero_state", {})["mob"]
            if not pulled and mob and mob["state"] == 0:  # postać trzyma dźwignię i czeka na klawisz (E32)
                sleep(0.8)
                engine("engine_hero_use", {**at, "state": 1})
                pulled = True
            if away() > 300:
                break
        if away() <= 300:
            failed.append(target)
        engine("engine_hero_use", {**at, "state": -1})
        sleep(3.0)
        engine("engine_world_time", {"frozen": True})
    return failed


def climb(engine, plan, clock=time.time, sleep=time.sleep):
    """Postać wchodzi po każdej drabinie i z niej schodzi, trzymając klawisz jak gracz (E38). Zwraca opis każdej próby."""
    results = []

    def wait(done, seconds):
        deadline = clock() + seconds
        state = engine("engine_hero_state", {})
        while clock() < deadline and not done(state):
            sleep(0.3)
            state = engine("engine_hero_state", {})
        return state

    def pass_over(at, key, seconds, near=None):
        if near:  # rozkaz użycia prowadzi postać łukiem 1,5 m, a na małym podeście kończy się to na balustradzie (E38)
            engine("engine_hero_walk", {"position": near, "turn_first": True})
            wait(lambda s: math.hypot(s["pos"][0] - near[0], s["pos"][2] - near[2]) < ARRIVED_INSIDE, 8)
            sleep(0.5)
        engine("engine_hero_use", {**at, "state": 1})
        if not wait(lambda s: s["mob"], 10)["mob"]:
            return None
        sleep(1.5)  # chwyt drabiny ma własną animację
        engine("engine_hero_press", {"key": key, "hold": seconds})
        state = wait(lambda s: not s["mob"], seconds)
        engine("engine_hero_press", {"key": key, "hold": 0.01})
        sleep(0.8)
        return None if state["mob"] else engine("engine_hero_state", {})
    for op in plan.ops:
        if op["type"] != "oCMobLadder":
            continue
        at = {"position": op["position"]}
        spots = {s["name"]: s["pos"] for s in engine("engine_mob_spots", at)["spots"]}
        low, high = spots["ZS_POS0"], spots["ZS_POS1"]
        out = [low[k] - high[k] for k in (0, 2)]
        far = 150 / (math.hypot(*out) or 1.0)
        engine("engine_hero_teleport", {"position": [low[0] + out[0] * far, low[1] + 10, low[2] + out[1] * far]})
        engine("engine_world_time", {"frozen": False})
        seconds, row = 4 + (high[1] - low[1]) / 45, {"ladder": op["name"], "up": False, "down": False}
        try:
            sleep(1.0)
            health = engine("engine_hero_state", {})["health"]
            top = pass_over(at, "up", seconds)
            row["up"] = bool(top) and abs(top["pos"][1] - high[1]) < 60
            row["top"] = top and [round(v) for v in top["pos"]]
            if row["up"]:
                bottom = pass_over(at, "down", seconds, high)
                row["down"] = bool(bottom) and abs(bottom["pos"][1] - low[1]) < 90 and bottom["health"] == health
                row["bottom"] = bottom and [round(v) for v in bottom["pos"]]
        finally:
            engine("engine_world_time", {"frozen": True})
        results.append(row)
    return results


def run(engine, plan, wanted, clock=time.time, sleep=time.sleep):
    """engine(polecenie, parametry). Zwraca wynik każdej trasy; pierwszy zawód kończy trasę i podaje miejsce."""
    results = []
    position = lambda: engine("engine_hero_position", {})["pos"]  # noqa: E731
    stuck_doors, stuck_gates = open_doors(engine, plan, clock, sleep), open_gates(engine, plan, clock, sleep)
    for goal in wanted:
        start = goal[:goal.index("_", 3)] + "_GATE" if goal.startswith("WB_H") else "WB_CASTLE_ROAD" if goal.startswith(("WB_KEEP", "WB_CASTLE_WALK")) else "WB_TOWN"
        names = route(plan, start, goal)
        if names is None:
            results.append({"goal": goal, "ok": False, "reason": "no_waynet_route"})
            continue
        inside = "_H" in goal or "CRYPT" in goal or "RUIN" in goal or "KEEP" in goal or "WALK" in goal or "MINE" in goal  # bez obrotu w miejscu postać zatacza łuk 1,5 m i wpada na ścianę (E5, E26)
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
    ladders = climb(engine, plan, clock, sleep)
    return {"ok": good == len(results) and not stuck_doors and not stuck_gates and all(r["up"] and r["down"] for r in ladders), "stuck_doors": stuck_doors, "stuck_gates": stuck_gates, "ladders": ladders, "passed": good, "routes": len(results), "results": results}
