"""Łupy: co leży na stołach, w skrzyniach i w terenie, zależnie od przeznaczenia miejsca (F17).

Reguły z pomiaru NEWWORLD, OLDWORLD i ADDONWORLD (E33): w terenie leżą prawie wyłącznie zioła, grzyby i jagody, na stołach jedzenie i naczynia, skrzynia ma
przeciętnie 2,9 rodzaju rzeczy, niemal zawsze ze złotem, dwie trzecie skrzyń jest zamkniętych, a zamek ma zwykle 4-6 ruchów. Wartość i model przedmiotu
pochodzą ze skryptów gry użytkownika; instancji, której tam nie ma, generator nie użyje.
"""
import math

from . import interactive
from .furnish import turn
from .noise import unit

GOLD, PICK = "ITMI_GOLD", "ITKE_LOCKPICK"
TOOLS = ("ITFOMUTTONRAW", "ITMI_SCOOP", "ITMISWORDRAW", "ITMI_FLASK", "ITMISWORDBLADE")  # bez nich piec, kocioł, palenisko kuźni, stół alchemiczny i szlifierka odmawiają
FOOD = [("ITFO_BREAD", 5), ("ITFO_FISH", 4), ("ITFO_CHEESE", 3), ("ITFO_BACON", 3), ("ITFO_WATER", 3), ("ITFO_BEER", 3), ("ITFO_APPLE", 2), ("ITFO_MILK", 2), ("ITFO_HONEY", 1), ("ITFO_SAUSAGE", 2)]
FINE = [("ITFO_WINE", 4), ("ITMI_SILVERCUP", 3), ("ITMI_SILVERPLATE", 2), ("ITMI_GOLDCANDLEHOLDER", 1), ("ITFO_FISHSOUP", 2)]
TABLE = {"smithy": [("ITMISWORDRAW", 1)], "hut": FOOD, "cottage": FOOD, "farm": FOOD + [("ITPL_BEET", 3)], "town": FOOD + FINE + FINE, "castle": FOOD + FINE, "ruin": [("ITFO_BOOZE", 1)], "crypt": [("ITMI_GOLDCHALICE", 1), ("ITMI_SILVERCHALICE", 2), ("ITPO_MANA_01", 2)]}
BARREL = [("ITFO_WATER", 3), ("ITFO_BEER", 2), ("ITPL_BEET", 2), ("ITFO_WINE", 1), ("ITFO_BOOZE", 2)]
SUPPLIES = [("ITRW_ARROW", 6), ("ITRW_BOLT", 3), ("ITFO_FISH", 4), ("ITFO_BOOZE", 3), ("ITLSTORCH", 2), ("ITMW_1H_VLK_DAGGER", 2), ("ITPO_HEALTH_01", 2), ("ITMI_PITCH", 1), ("ITMI_SULFUR", 1)]
TREASURE = [("ITPO_HEALTH_02", 3), ("ITPO_MANA_02", 3), ("ITMI_ROCKCRYSTAL", 2), ("ITMI_QUARTZ", 2), ("ITMI_GOLDCUP", 2), ("ITMI_SILVERCHALICE", 2), ("ITSC_LIGHTHEAL", 1), ("ITSC_FIREBOLT", 1), ("ITRI_PROT_EDGE_01", 1), ("ITMI_GOLDNECKLACE", 1)]
# miejsce -> (wartość skrzyni w złocie, tabela, jak chętnie zamykana na tle innych)
CHEST = {"hut": (22, SUPPLIES, 0.5), "cottage": (38, SUPPLIES, 0.8), "farm": (45, SUPPLIES, 0.9), "town": (95, SUPPLIES + TREASURE, 1.25), "cellar": (65, SUPPLIES, 1.0), "tower": (55, SUPPLIES, 0.9), "castle": (150, SUPPLIES + TREASURE, 1.3),
         "ruin": (130, TREASURE + SUPPLIES, 1.2), "crypt": (190, TREASURE, 1.35), "cave": (150, TREASURE + SUPPLIES, 1.2)}
# w terenie: (instancja, waga w lesie, na łące, przy wodzie)
WILD = [("ITPL_MUSHROOM_01", 9, 1, 0), ("ITPL_MUSHROOM_02", 5, 0, 0), ("ITPL_HEALTH_HERB_01", 5, 8, 4), ("ITPL_HEALTH_HERB_02", 3, 4, 2), ("ITPL_HEALTH_HERB_03", 0.6, 1, 0.5), ("ITPL_BLUEPLANT", 2, 7, 3),
        ("ITPL_MANA_HERB_01", 3, 3, 3), ("ITPL_MANA_HERB_02", 2, 1.5, 2), ("ITPL_PLANEBERRY", 1, 5, 1), ("ITPL_FORESTBERRY", 5, 1, 1), ("ITPL_TEMP_HERB", 1, 2, 0), ("ITPL_SPEED_HERB_01", 0.5, 1.2, 0), ("ITPL_SWAMPHERB", 0, 0, 4)]
CAVE = [("ITPL_MUSHROOM_01", 5), ("ITPL_MUSHROOM_02", 4), ("ITMI_COAL", 1), ("ITMI_SULFUR", 1), ("ITMI_ROCKCRYSTAL", 1)]
PER_HECTARE = 8.0  # sztuk w terenie na hektar lądu przy items = 1, jak w OLDWORLD
FLAT = 8.0  # przedmiot nie leży bliżej krawędzi blatu niż tyle


def instances():
    """Wszystkie instancje, których moduł może użyć, w stałej kolejności."""
    groups = [*TABLE.values(), BARREL, SUPPLIES, TREASURE, CAVE, [(w[0], 1) for w in WILD], [(GOLD, 1), (PICK, 1)], [(t, 1) for t in TOOLS]]
    return sorted({name for group in groups for name, _ in group})


def draw(table, info, r, limit=None):
    """Losowanie z wagą wśród instancji znanych skryptom gry, opcjonalnie nie droższych niż limit."""
    known = [(n, w) for n, w in table if n in info and w > 0 and (limit is None or info[n]["value"] <= limit)]
    if not known:
        return None
    pick = r * sum(w for _, w in known)
    for name, weight in known:
        pick -= weight
        if pick < 0:
            return name
    return known[-1][0]


def fill(place, info, seed, value=1.0):
    """[(instancja, liczba)] skrzyni: złoto i 1-3 rodzaje rzeczy, razem o wartości bliskiej wartości miejsca."""
    base, table, _ = CHEST[place]
    want = base * value * (0.65 + 0.7 * unit(seed, 1))
    kinds = 1 + int(unit(seed, 2) * 3)
    left, out = want * (0.45 + 0.3 * unit(seed, 3)), {}
    for k in range(kinds):
        name = draw([q for q in table if q[0] not in out], info, unit(seed, 10 + k), left)
        if name is None:
            break
        price = max(1, info[name]["value"])
        pack = 5 + int(unit(seed, 20 + k) * 16) if name in ("ITRW_ARROW", "ITRW_BOLT") else 1 + int(unit(seed, 20 + k) * 1.6)
        out[name] = max(1, min(pack, int(left / price) or 1))
        left -= out[name] * price
    spent = sum(info[n]["value"] * c for n, c in out.items())
    return [(GOLD, max(1, round(want - spent))), *out.items()]


def combination(seed, worth):
    """Zamek: im cenniejsza zawartość, tym dłuższy (3-7 ruchów)."""
    length = min(7, 3 + int(min(3.0, worth / 60)) + int(unit(seed, 30) * 1.99))
    letters = ["LR"[unit(seed, 31 + k) < 0.5] for k in range(length)]
    if len(set(letters)) == 1:  # same L albo same R otwiera się przypadkiem
        letters[-1] = "L" if letters[0] == "R" else "R"
    return "".join(letters)


def worth(contents, info):
    return sum(info[n]["value"] * c for n, c in contents)


def chests(plan, info, seed, value, locked):
    """Zawartość i zamki skrzyń, które ustawił generator. Wytrychy dokłada na końcu lockpicks()."""
    found = [(k, op) for k, op in enumerate(plan.ops) if op["type"] == "oCMobContainer" and plan.where.get(k) in CHEST]
    rows = []
    for number, (k, op) in enumerate(found):
        s, place = seed + 5000 + 97 * number, plan.where[k]
        contents = fill(place, info, s, value)
        rows.append([k, op, place, contents, False, s])
    count = round(locked * len(rows))
    if locked < 1 and count == len(rows) > 1:
        count -= 1  # jedna zostaje otwarta: w niej leżą wytrychy
    for r in sorted(rows, key=lambda r: unit(r[5], 4) / CHEST[r[2]][2])[:count]:  # częściej zamknięte tam, gdzie jest co kraść
        r[4] = True
    shut = [r for r in rows if r[4]]
    for k, op, place, contents, closed, s in rows:
        style = next(name for name, pair in interactive.CHESTS.items() if op["visual"].upper() in pair)
        _, op["visual"], fields = interactive.chest(style, contents, combination(s, worth(contents, info)) if closed else "")
        op["properties"].update(fields)
    return {"chests": len(rows), "locked": len(shut), "chest_value": round(sum(worth(r[3], info) for r in rows))}


def lockpicks(plan, info):
    """Wytrychy w otwartych skrzyniach, na wszystkie zamki wyspy, także sekretne; zwraca ich liczbę.

    Kto nie zna kombinacji, myli się średnio raz na dwa ruchy, a przy początkowej zręczności 10 gra łamie wtedy wytrych w 90% przypadków (E35).
    Zapas 1,64 odchylenia: w 19 z 20 rozgrywek wystarczy na każdy zamek.
    """
    boxes = [(k, op) for k, op in enumerate(plan.ops) if op["type"] == "oCMobContainer"]
    moves = sum(len(op["properties"].get("pick_string") or "") for _, op in boxes)
    known = [op for k, op in boxes if plan.where.get(k) in CHEST and not op["properties"].get("locked")]  # bez skrzyń sekretnych: te trzeba dopiero znaleźć
    if PICK not in info or not moves or not known:
        return 0
    need = math.ceil(0.45 * moves + 1.64 * math.sqrt(0.2475 * moves))
    for n, op in enumerate(known):
        share = need // len(known) + (n < need % len(known))
        if share:
            old = op["properties"].get("contents") or ""
            op["properties"]["contents"] = ",".join(filter(None, [old, PICK if share == 1 else f"{PICK}:{share}"]))
    return need


def put(plan, models, info, instance, x, top, z, yaw):
    """Przedmiot stojący na wysokości top."""
    box = models.get(info[instance]["visual"])
    y = top - box["min"][1] + 0.5
    plan.add("oCItem", (x, y, z), name=instance, yaw=yaw, properties={"instance": instance, "cd_static": True, "cd_dynamic": True})
    corners = [turn(a, b, yaw) for a in (box["min"][0], box["max"][0]) for b in (box["min"][2], box["max"][2])]
    # model przedmiotu zna dopiero silnik (ze skryptu), ale rysuje go według bryły z pliku: bez niej jedzenie na stole jest niewidoczne (E33)
    plan.ops[-1]["fields"]["bbox"] = {"min": [round(x + min(q[0] for q in corners), 3), round(y + box["min"][1], 3), round(z + min(q[1] for q in corners), 3)],
                                      "max": [round(x + max(q[0] for q in corners), 3), round(y + box["max"][1], 3), round(z + max(q[1] for q in corners), 3)]}


def tops(plan, models, info, seed, density):
    """Jedzenie i naczynia na stołach, napitki na beczkach, dary na grobach."""
    placed, needed = 0, {}
    for user in [op for op in plan.ops if op["type"].startswith("oCMob") and (op["properties"].get("item") or "").upper() in TOOLS]:  # piec chce surowego mięsa, kocioł chochli: leżą na najbliższym stole
        near = [(math.dist(op["position"], user["position"]), k) for k, op in enumerate(plan.ops) if "TABLE" in (op.get("visual") or "").upper() and plan.where.get(k)]
        tool = user["properties"]["item"].upper()
        if near and min(near)[0] < 1300 and tool not in needed.setdefault(min(near)[1], []):
            needed[min(near)[1]].append(tool)
    for k, op in list(enumerate(plan.ops)):
        place, visual = plan.where.get(k), (op.get("visual") or "").upper()
        table = TABLE.get(place) if "TABLE" in visual else TABLE["crypt"] if "COFFIN" in visual and place == "crypt" else BARREL if "_BARREL_0" in visual and place else None
        if not table:
            continue
        s, box = seed + 7000 + 53 * k, models.get(op["visual"])
        most = 1 if "BARREL" in visual else 3
        count = sum(unit(s, n) < 0.62 * density / (1 + 0.45 * n) * (0.45 if "BARREL" in visual or "COFFIN" in visual else 1.0) for n in range(most))
        yaw = math.degrees(math.atan2(op["rotation"][2], op["rotation"][0]))
        tools = [q for q in needed.get(k, []) if q in info] if density > 0 else []
        count = max(count, len(tools))
        used = []
        for n in range(count):
            name = tools[n] if n < len(tools) else draw(table, info, unit(s, 10 + n))
            if name is None:
                break
            item = models.get(info[name]["visual"])
            half = max(abs(v) for v in (item["min"][0], item["max"][0], item["min"][2], item["max"][2]))
            side, middle, spin = (half, half), (0.0, 0.0), 360 * unit(s, 90 + n)
            if any(box["max"][a] - box["min"][a] < 2 * (half + FLAT) for a in (0, 2)):  # chochla i stal nie zmieszczą się w dowolnym obrocie: leżą wzdłuż stołu (E36)
                wide, deep = (item["max"][a] - item["min"][a] for a in (0, 2))
                along = (wide >= deep) == (box["max"][0] - box["min"][0] >= box["max"][2] - box["min"][2])
                spin, side = (0.0, (wide / 2, deep / 2)) if along else (90.0, (deep / 2, wide / 2))
                middle = turn((item["min"][0] + item["max"][0]) / 2, (item["min"][2] + item["max"][2]) / 2, spin)
            for attempt in range(40):
                span = [(box["min"][a] + side[b] + FLAT, box["max"][a] - side[b] - FLAT) for b, a in enumerate((0, 2))]
                if any(a > b for a, b in span):
                    break
                lx, lz = (span[a][0] + (span[a][1] - span[a][0]) * unit(s, 40 + 60 * n + attempt, a) for a in (0, 1))
                if "BARREL" in visual:
                    lx, lz = (box["min"][0] + box["max"][0]) / 2, (box["min"][2] + box["max"][2]) / 2
                if all(abs(lx - q[0]) > side[0] + q[2] + 2 or abs(lz - q[1]) > side[1] + q[3] + 2 for q in used):
                    used.append((lx, lz, *side))
                    dx, dz = turn(lx - middle[0], lz - middle[1], yaw)
                    put(plan, models, info, name, op["position"][0] + dx, op["position"][1] + box["max"][1], op["position"][2] + dz, spin if side[0] == side[1] else yaw + spin)
                    placed += 1
                    break
    return placed


def missing_tools(plan):
    """[(przedmiot, model)] obiektów, do których potrzebnego przedmiotu nie ma nigdzie na wyspie: postać nigdy ich nie użyje."""
    there = {op["name"].upper() for op in plan.ops if op["type"] == "oCItem"}
    wanted = {((op["properties"].get("item") or "").upper(), op["visual"]) for op in plan.ops if op["type"].startswith("oCMob")}
    return sorted(q for q in wanted if q[0] in TOOLS and q[0] not in there)


def wild(plan, models, info, seed, density, t, lane_distance, near_river, cover):
    """Zioła, grzyby i jagody. Rosną tam, gdzie gracz dojdzie: poza stromizną, wodą, domami i samą drogą, częściej w pobliżu drzew."""
    area = sum(1 for h in t.h if h > 130) * t.cell * t.cell / 1e8
    want, placed, attempt = round(PER_HECTARE * area * density), [], 0
    trunks = [(op["position"][0], op["position"][2]) for op in plan.ops if op["type"] == "zCVob" and op["properties"].get("cd_static") is not False and "TREE" in (op.get("visual") or "").upper()]
    counts = {}
    while len(placed) < want and attempt < want * 60:
        attempt += 1
        x, z = ((unit(seed + 8100, attempt, a) - 0.5) * 2 * t.half for a in (0, 1))
        h = t.sample(x, z)
        if h < 130:
            continue
        i, k = t.node(x, z)
        river = near_river(x, z)
        if t.slope(i, k) > 28 or t.flags.get((i, k)) or river < 420 or lane_distance(x, z) < 200 or cover.at(x, z)[1] < 350:
            continue
        if any(math.hypot(x - q[0], z - q[1]) < q[2] for q in plan.solid) or any(math.hypot(x - q[0], z - q[1]) < 260 for q in placed) or any(math.hypot(x - a, z - b) < 75 for a, b in trunks):
            continue
        zone = 3 if river < 900 else 1 if cover.forest.signed(x, z) < 0 else 2
        name = draw([(w[0], w[zone]) for w in WILD], info, unit(seed + 8200, attempt))
        if name is None:
            break
        low = min(t.sample(x + a, z + b) for a in (-15, 0, 15) for b in (-15, 0, 15))
        put(plan, models, info, name, x, low - 2.0, z, 360 * unit(seed + 8300, attempt))
        placed.append((x, z))
        counts[name] = counts.get(name, 0) + 1
    return counts
