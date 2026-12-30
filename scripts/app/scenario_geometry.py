#!/usr/bin/env python3
"""Weryfikacja geometrii poziomu i kompilacji w prawdziwym Gothic II, wyłącznie przez publiczne HTTP ZenBridge.

  house    - od pustej geometrii: dwa pokoje, drzwi, portale, materiały i światła; kompilacja, sektory, lightmapy,
             chodzenie postaci w grze, zapis i ponowne otwarcie, przeliczenie samego oświetlenia;
  oldworld - modyfikacja fragmentu istniejącego świata na kopii: porównanie klatek z tej samej kamery przed i po,
             kolizja z nową bryłą, awaria gry w trakcie kompilacji, zapis i ponowne otwarcie.

  uncompiled - świat bez MeshAndBsp: pierwsza kompilacja, materiały specjalne P:, PN:, PI: i GHOSTOCCLUDER, zapis i ponowne otwarcie.
  edits      - po każdej operacji kompilacja i kontrola skutku: materiał, UV, wierzchołki, przesunięcie, import i eksport OBJ,
               usunięcie (postać przechodzi tam, gdzie stała bryła), undo i nieaktualny warsztat.
  materials  - właściwości materiału (kolizja, animacja, wygładzanie) po rekompilacji i zapisie, zmiana tekstury istniejącego materiału.
  occluder   - GHOSTOCCLUDER w renderingu gry: płyta jest niewidzialna, a bryła stojąca za nią nie jest rysowana.
  newworld, addonworld - to samo co oldworld (bez testu awarii) na NEWWORLD i ADDONWORLD, największych światach gry. Długie (godzina i więcej
               na słabym komputerze); uruchamiane tylko przez --only newworld,addonworld.

  python scripts/app/scenario_geometry.py               -> build/app-geometry-scenario/<znacznik>/result.json + klatki PNG
  python scripts/app/scenario_geometry.py --only house
"""
import argparse
import json
import os
import signal
import struct
import subprocess
import sys
import threading
import time
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_agent import ApiError, Client, INI, ROOT, Run, sha256  # noqa: E402

sys.path.insert(0, str(ROOT / "src" / "app"))
from zenbridge import geometry  # noqa: E402

WORLD = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN"
NEWWORLD = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/NEWWORLD/NEWWORLD.ZEN"
ADDONWORLD = ROOT / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/ADDON/ADDONWORLD.ZEN"
SAVES = ROOT / "sandbox/zenbridge/saves"

GRASS, WALL = "OW_SURFACE_GRASSSTONES_06", "OW_OLDCAMP_WALL_10"
WOOD1, FLOOR1 = "OW_OLDCAMP_WOOD_04", "OW_FIREDRAGON_GROUND_01"
WOOD2, FLOOR2 = "OCODWABIGWOODMI", "OCODWABRETTERWAND"


def gothic_pids():
    """PID-y Gothic2.exe uruchomionych z kopii testowej (native-regression). Status zenbridge nie nadaje się: blokuje się
    w trakcie kompilacji i bywa nieaktualny. Gra uruchomiona przez użytkownika jest pomijana."""
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-Process -Name Gothic2 -ErrorAction SilentlyContinue | ForEach-Object { \"$($_.Id)|$($_.Path)\" }"],
                         capture_output=True, text=True).stdout
    pids = set()
    for line in out.splitlines():
        pid, _, path = line.strip().partition("|")
        if pid.isdigit() and "native-regression" in path.lower():
            pids.add(int(pid))
    return pids


def pid_alive(pid):
    """Czy proces o tym identyfikatorze działa (Windows: tasklist; os.kill nie służy do sprawdzania)."""
    out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
    return f" {pid} " in out


def read_png(path):
    """(szerokość, wysokość, bajty RGB). Obsługuje 8-bitowe PNG RGB i RGBA bez przeplotu."""
    data = Path(path).read_bytes()
    pos, idat = 8, b""
    while pos < len(data):
        length, kind = struct.unpack_from(">I4s", data, pos)
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            width, height, _, colour = struct.unpack_from(">IIBB", body)
        elif kind == b"IDAT":
            idat += body
        pos += 12 + length
    channels = 4 if colour == 6 else 3
    raw = zlib.decompress(idat)
    stride = width * channels
    out, previous = bytearray(), bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        kind, row = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        if kind == 1:
            for i in range(channels, stride):
                row[i] = (row[i] + row[i - channels]) & 255
        elif kind == 2:
            for i in range(stride):
                row[i] = (row[i] + previous[i]) & 255
        elif kind == 3:
            for i in range(stride):
                row[i] = (row[i] + ((row[i - channels] if i >= channels else 0) + previous[i]) // 2) & 255
        elif kind == 4:
            for i in range(stride):
                a = row[i - channels] if i >= channels else 0
                b = previous[i]
                c = previous[i - channels] if i >= channels else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        previous = row
        if channels == 4:
            del row[3::4]
        out += row
    return width, height, bytes(out)


def mean_rgb(path):
    _, _, rgb = read_png(path)
    n = len(rgb) // 3
    return [round(sum(rgb[c::3]) / n, 1) for c in range(3)]


def difference(a, b):
    """Średnia bezwzględna różnica składowych piksela (0..255) między dwiema klatkami tej samej wielkości."""
    wa, ha, pa = read_png(a)
    wb, hb, pb = read_png(b)
    assert (wa, ha) == (wb, hb)
    sample = range(0, len(pa), 7)
    return round(sum(abs(pa[i] - pb[i]) for i in sample) / len(sample), 2)


def changed_fraction(a, b, threshold=15, rect=None):
    """Odsetek próbkowanych pikseli, w których któraś składowa różni się o więcej niż threshold. rect: (x0, y0, x1, y1)."""
    wa, ha, pa = read_png(a)
    wb, hb, pb = read_png(b)
    assert (wa, ha) == (wb, hb)
    x0, y0, x1, y1 = rect or (0, 0, wa, ha)
    seen = changed = 0
    for y in range(y0, y1, 2):
        for x in range(x0, x1, 3):
            i = (y * wa + x) * 3
            seen += 1
            changed += max(abs(pa[i + c] - pb[i + c]) for c in range(3)) > threshold
    return round(changed / seen, 4)


def structure_correlation(a, b, rect):
    """Korelacja Pearsona luminancji dwóch obrazów w prostokącie. Jasność nie ma na nią wpływu: trawa, która tylko pojaśniała po
    przeliczeniu oświetlenia, zachowuje wzór (≈1), a bryła, która ją zastąpiła, go gubi (≈0)."""
    wa, ha, pa = read_png(a)
    wb, hb, pb = read_png(b)
    assert (wa, ha) == (wb, hb)
    x0, y0, x1, y1 = rect
    xs, ys = [], []
    for y in range(y0, y1, 2):
        for x in range(x0, x1, 3):
            i = (y * wa + x) * 3
            xs.append(0.299 * pa[i] + 0.587 * pa[i + 1] + 0.114 * pa[i + 2])
            ys.append(0.299 * pb[i] + 0.587 * pb[i + 1] + 0.114 * pb[i + 2])
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    vx, vy = sum((v - mx) ** 2 for v in xs), sum((v - my) ** 2 for v in ys)
    cov = sum((p - mx) * (q - my) for p, q in zip(xs, ys))
    return round(cov / ((vx * vy) ** 0.5 + 1e-9), 3)


def degenerate_only_materials(zb, materials):
    """Materiały, których wszystkie poligony są zdegenerowane (trzy wierzchołki na jednej prostej): kompilator ich nie zachowuje."""
    result = set()
    for m in materials:
        found = zb.call("find_polygons", material=m["index"], limit=4)
        if found["total"] > 4 or not found["items"]:
            continue
        degenerate = True
        for item in found["items"]:
            v = zb.call("get_polygon", polygon=item["polygon"])["vertices"]
            a = v[0]
            worst = 0.0
            for i in range(1, len(v) - 1):
                u = [v[i][k] - a[k] for k in range(3)]
                w = [v[i + 1][k] - a[k] for k in range(3)]
                cross = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
                longest = max(sum(c * c for c in u) ** 0.5, sum(c * c for c in w) ** 0.5, 1e-9)
                worst = max(worst, sum(c * c for c in cross) ** 0.5 / longest)  # wysokość trójkąta nad najdłuższym bokiem
            degenerate = degenerate and worst < 0.5  # cm
        if degenerate:
            result.add(m["name"])
    return result


def settled_shot(run, zb, label, position, target, timeout=60):
    """Klatka po ustabilizowaniu obrazu: silnik po skoku kamery płynnie przechodzi między strefami mgły."""
    zb.call("set_camera", position=position, target=target)
    time.sleep(3)
    previous, calm, deadline = None, 0, time.time() + timeout
    while time.time() < deadline and calm < 2:
        current = run.out_dir / "settle.png"
        Path(current).write_bytes(Path(zb.call("screenshot", name="geometry-settle")["path"]).read_bytes())
        if previous is not None:
            calm = calm + 1 if difference(previous, current) < 0.5 else 0
        previous = run.out_dir / "settle-previous.png"
        os.replace(current, previous)
        time.sleep(3)
    if previous:
        os.remove(previous)
    return shot(run, zb, label, position, target)


def shot(run, zb, label, position, target):
    zb.call("set_camera", position=position, target=target)
    time.sleep(2.5)
    zb.call("screenshot", name="geometry-warmup")
    time.sleep(0.8)
    path = zb.call("screenshot", name=label.replace("_", "-"))["path"]
    run.keep(path, label)
    return run.out_dir / f"{label}.png"


def walk(zb, start, waypoints, seconds, pause=0.5):
    """Stawia bohatera w start i każe mu iść przez kolejne punkty. Zwraca listę odczytanych pozycji."""
    zb.call("engine_hero_teleport", position=start)
    zb.call("engine_world_time", frozen=False)
    time.sleep(1.5)
    track = []
    for point in waypoints:
        zb.call("engine_hero_walk", position=point)
        deadline = time.time() + seconds
        while time.time() < deadline:
            time.sleep(pause)
            pos = zb.call("engine_hero_position")["pos"]
            track.append(pos)
            if abs(pos[0] - point[0]) < 70 and abs(pos[2] - point[2]) < 70:
                break
    zb.call("engine_world_time", frozen=True)
    return track


# ----------------------------------------------------------------------- dom


def rect(material, axis, value, sign, a, b):
    """Ściana prostopadła do osi: axis 0/1/2, value - położenie, sign - strona widoczna, a i b - zakresy pozostałych osi."""
    u, v = [i for i in range(3) if i != axis]
    corners = []
    for cu, cv in ((a[0], b[0]), (a[1], b[0]), (a[1], b[1]), (a[0], b[1])):
        p = [0, 0, 0]
        p[axis], p[u], p[v] = value, cu, cv
        corners.append(p)
    facing = [0, 0, 0]
    facing[axis] = sign
    return {"material": material, "vertices": corners, "facing": facing}


def house_faces():
    X, Y, Z = 0, 1, 2
    faces = []
    for i in range(8):
        for k in range(8):
            faces.append(rect(GRASS, Y, 0, 1, (-4000 + 1000 * i, -3000 + 1000 * i), (-4000 + 1000 * k, -3000 + 1000 * k)))
    # bryła zewnętrzna z otworem drzwiowym w ścianie z = 1000
    faces += [rect(WALL, Z, 1000, -1, (0, 400), (0, 450)), rect(WALL, Z, 1000, -1, (600, 2000), (0, 450)),
              rect(WALL, Z, 1000, -1, (400, 600), (300, 450)), rect(WALL, Z, 1800, 1, (0, 2000), (0, 450)),
              rect(WALL, X, 0, -1, (0, 450), (1000, 1800)), rect(WALL, X, 2000, 1, (0, 450), (1000, 1800)),
              rect(WALL, Y, 450, 1, (0, 2000), (1000, 1800))]
    # pokój 1
    faces += [rect(FLOOR1, Y, 10, 1, (30, 985), (1030, 1770)), rect(WOOD1, Y, 420, -1, (30, 985), (1030, 1770)),
              rect(WOOD1, Z, 1770, -1, (30, 985), (10, 420)), rect(WOOD1, X, 30, 1, (10, 420), (1030, 1770)),
              rect(WOOD1, Z, 1030, 1, (30, 400), (10, 420)), rect(WOOD1, Z, 1030, 1, (600, 985), (10, 420)),
              rect(WOOD1, Z, 1030, 1, (400, 600), (300, 420)),
              rect(WOOD1, X, 985, -1, (10, 420), (1030, 1300)), rect(WOOD1, X, 985, -1, (10, 420), (1500, 1770)),
              rect(WOOD1, X, 985, -1, (300, 420), (1300, 1500))]
    # pokój 2
    faces += [rect(FLOOR2, Y, 10, 1, (1015, 1970), (1030, 1770)), rect(WOOD2, Y, 420, -1, (1015, 1970), (1030, 1770)),
              rect(WOOD2, Z, 1770, -1, (1015, 1970), (10, 420)), rect(WOOD2, Z, 1030, 1, (1015, 1970), (10, 420)),
              rect(WOOD2, X, 1970, -1, (10, 420), (1030, 1770)),
              rect(WOOD2, X, 1015, 1, (10, 420), (1030, 1300)), rect(WOOD2, X, 1015, 1, (10, 420), (1500, 1770)),
              rect(WOOD2, X, 1015, 1, (300, 420), (1300, 1500))]
    # ościeże drzwi wejściowych: połowa zewnętrzna i połowa pokoju
    for material, floor, (z0, z1) in ((WALL, WALL, (1000, 1015)), (WOOD1, FLOOR1, (1015, 1030))):
        faces += [rect(material, X, 400, 1, (10, 300), (z0, z1)), rect(material, X, 600, -1, (10, 300), (z0, z1)),
                  rect(material, Y, 300, -1, (400, 600), (z0, z1)), rect(floor, Y, 10, 1, (400, 600), (z0, z1))]
    faces.append(rect(WALL, Z, 1000, -1, (400, 600), (0, 10)))
    # ościeże drzwi między pokojami: po połowie na każdy sektor
    for material, floor, (x0, x1) in ((WOOD1, FLOOR1, (985, 1000)), (WOOD2, FLOOR2, (1000, 1015))):
        faces += [rect(material, Z, 1300, 1, (x0, x1), (10, 300)), rect(material, Z, 1500, -1, (x0, x1), (10, 300)),
                  rect(material, Y, 300, -1, (x0, x1), (1300, 1500)), rect(floor, Y, 10, 1, (x0, x1), (1300, 1500))]
    return faces


def part_house(run, zb):
    run.step("dom: kopia świata bez obiektów, pusta geometria")
    zb.call("open_world", path=str(WORLD), discard=True)
    roots = [o["id"] for o in zb.call("list_children")["objects"]]
    zb.call("bulk_remove", targets={"ids": roots}, recursive=True)
    zb.call("add_object", type="zCVobStartpoint", name="START", position=[500, 120, 300])

    def light(name, position, colour, light_range):
        obj = zb.call("add_object", type="zCVobLight", name=name, position=position)["id"]
        # Typ i statyczność pochodzą z wartości domyślnych add_object (potwierdzone w grze: pokoje świecą); ZB_LIGHT_EXPLICIT=1 ustawia je jawnie
        fields = (("range", light_range), ("color", colour)) if not os.environ.get("ZB_LIGHT_EXPLICIT") else (
            ("light_type", 0), ("range", light_range), ("is_static", True), ("color", colour))
        for field, value in fields:
            zb.call("set_property", id=obj, field=field, value=value)
        return obj

    red = light("ZB_LIGHT_ROOM1", [500, 330, 1400], [255, 30, 30, 255], 1100)
    light("ZB_LIGHT_ROOM2", [1500, 330, 1400], [30, 60, 255, 255], 1100)
    light("ZB_LIGHT_OUT", [-600, 1200, -200], [240, 240, 240, 255], 6000)
    original = zb.call("bsp_summary")

    opened = zb.call("geometry_open", empty=True)
    run.check("house_workspace_empty", opened["faces"] == 0)
    zb.call("geometry_add_faces", faces=house_faces())

    run.step("dom: błędny portal jest odrzucany przed uruchomieniem kompilatora")
    zb.call("geometry_add_faces", faces=[{"material": "P:ROOM1_", "vertices": [[400, 10, 1015], [600, 10, 1015], [600, 300, 1015], [400, 300, 1015]], "facing": [0, 0, 1]}])
    before = zb.call("status")["world"]["revision"]
    try:
        zb.call("compile_geometry")
        run.check("house_unpaired_portal_refused", False)
    except ApiError as e:
        run.check("house_unpaired_portal_refused", e.code == "invalid_geometry", e.code)
    run.check("house_refusal_keeps_revision", zb.call("status")["world"]["revision"] == before)
    zb.call("geometry_undo")

    door = [[400, 10, 1015], [600, 10, 1015], [600, 300, 1015], [400, 300, 1015]]
    inner = [[1000, 10, 1300], [1000, 10, 1500], [1000, 300, 1500], [1000, 300, 1300]]
    zb.call("geometry_add_portal", vertices=door, facing=[0, 0, 1], front="ROOM1", back="")
    zb.call("geometry_add_portal", vertices=inner, facing=[1, 0, 0], front="ROOM2", back="ROOM1")
    valid = zb.call("geometry_validate")
    run.check("house_geometry_valid", valid["ok"], json.dumps(valid, ensure_ascii=False)[:400])

    run.step("dom: kompilacja BSP, portali i oświetlenia w oryginalnym silniku")
    report = zb.call("compile_geometry", lighting="mid")
    run.measurements["house_compile"] = report
    compiled = report["compiled"]
    sectors = {s["name"]: s["portals"] for s in compiled["sectors"]}
    run.check("house_two_sectors", set(sectors) == {"ROOM1", "ROOM2"}, json.dumps(sectors))
    run.check("house_sectors_have_portals", sectors and all(n > 0 for n in sectors.values()), json.dumps(sectors))
    run.check("house_has_lightmaps", compiled["lightmaps"] > 0, str(compiled["lightmaps"]))
    run.check("house_has_bsp", compiled["bsp_nodes"] > 10, str(compiled["bsp_nodes"]))
    run.check("house_no_sector_warnings", not [w for w in report["warnings"] if w.get("problem") == "sector_not_created"])
    names = {m["name"] for m in zb.call("list_materials")["items"]}
    run.check("house_interior_materials_in_sectors", {f"S:ROOM1_{WOOD1}", f"S:ROOM1_{FLOOR1}", f"S:ROOM2_{WOOD2}", f"S:ROOM2_{FLOOR2}"} <= names, str(sorted(names)))
    run.check("house_portal_materials", {"P:ROOM1_", "P:_ROOM1", "P:ROOM2_ROOM1", "P:ROOM1_ROOM2"} <= names, str(sorted(names)))
    run.check("house_exterior_stays_outdoor", WALL in names and GRASS in names)

    run.step("dom: undo przywraca poprzednią geometrię, redo wraca do domu")
    zb.call("undo")
    run.check("house_undo_restores_bsp", zb.call("bsp_summary") == original)
    zb.call("redo")
    run.check("house_redo_restores_house", {s["name"] for s in zb.call("bsp_summary")["sectors"]} == {"ROOM1", "ROOM2"})

    run.step("dom: zapis z weryfikacją i ponowne otwarcie zapisanego pliku")
    name = f"geometry-house-{os.getpid()}"
    saved = zb.call("save_world", name=name)
    run.check("house_save_verified", saved["verified"], json.dumps(saved["verification"]))
    reopened = zb.call("open_world", path=saved["path"], discard=True)
    run.check("house_reopened_objects", reopened["objects"] == 4, str(reopened["objects"]))
    run.check("house_reopened_sectors", {s["name"] for s in zb.call("bsp_summary")["sectors"]} == {"ROOM1", "ROOM2"})
    preview = zb.call("refresh_preview")
    run.check("house_gothic_opens_saved_world", preview["preview"]["current"], json.dumps(preview, ensure_ascii=False)[:300])

    run.step("dom: klatki z gry")
    shot(run, zb, "house_outside", [-1100, 650, -500], [900, 200, 1300])
    room1 = mean_rgb(shot(run, zb, "house_room1", [900, 300, 1720], [200, 80, 1100]))
    room2 = mean_rgb(shot(run, zb, "house_room2", [1900, 300, 1720], [1150, 80, 1100]))
    run.check("house_room1_lit_red", room1[0] > 1.6 * room1[2] and room1[0] > 1.4 * room1[1], str(room1))
    run.check("house_room2_lit_blue", room2[2] > 1.4 * room2[0], str(room2))
    through = shot(run, zb, "house_through_door", [500, 190, 450], [500, 170, 1500])
    size = read_png(through)
    hit = zb.call("pick", x=size[0] // 2, y=size[1] // 2)
    run.measurements["house_pick_through_door"] = hit
    point = hit.get("point") or [0, 0, 0]
    run.check("house_doorway_is_open_to_view", point[2] > 1100, json.dumps(hit, ensure_ascii=False)[:300])

    run.step("dom: postać w grze przechodzi przez drzwi do obu pokoi")
    track = walk(zb, [500, 110, 500], [[500, 110, 1400], [880, 110, 1400], [1500, 110, 1400]], seconds=25)
    run.measurements["house_walk"] = [[round(c) for c in p] for p in track]
    run.check("house_hero_entered_room1", any(100 < p[0] < 980 and 1100 < p[2] < 1760 for p in track))
    run.check("house_hero_entered_room2", any(1100 < p[0] < 1960 and 1040 < p[2] < 1760 for p in track))
    run.check("house_hero_stands_on_floor", track and all(40 < p[1] < 250 for p in track), str([round(p[1]) for p in track][:40]))
    blocked = walk(zb, [1600, 110, 500], [[1600, 110, 1400]], seconds=7, pause=0.05)
    run.measurements["house_walk_into_wall"] = [[round(c) for c in p] for p in blocked]
    # Postać idąca na ścianę może się po niej zsunąć aż do drzwi, więc warunkiem nie jest miejsce, w którym skończyła,
    # tylko to, że płaszczyznę ściany (z = 1015) przekroczyła wyłącznie w otworze drzwiowym.
    # Między odczytami postać mogła dojść wzdłuż ściany do drzwi (400-600), więc liczy się najbliższy im punkt odcinka między próbkami.
    crossings = [min(max(500, min(a[0], b[0])), max(a[0], b[0])) for a, b in zip(blocked, blocked[1:]) if (a[2] - 1015) * (b[2] - 1015) < 0]
    run.check("house_hero_reached_wall", any(p[0] > 700 and 900 < p[2] < 1000 for p in blocked), str(blocked[:4]))
    run.check("house_wall_blocks_hero", blocked and all(360 < x < 640 for x in crossings), str([round(x) for x in crossings]))

    run.step("dom: zmiana koloru światła i samo przeliczenie oświetlenia")
    red = zb.call("find_objects", name_contains="ZB_LIGHT_ROOM1")["objects"][0]["id"]
    zb.call("set_property", id=red, field="color", value=[30, 255, 30, 255])
    relit = zb.call("compile_lighting", quality="low")
    run.check("house_relight_has_lightmaps", relit["lightmaps"] > 0, json.dumps(relit))
    zb.call("refresh_preview")
    green = mean_rgb(shot(run, zb, "house_room1_relit", [900, 300, 1720], [200, 80, 1100]))
    run.check("house_room1_lit_green_after_relight", green[1] > 1.4 * green[0] and green[1] > 1.4 * green[2], str(green))

    run.step("dom: przeliczenie tylko w pudle pokoju 1 (region); pokój 2 zostaje jak był")
    white = zb.call("find_objects", name_contains="ZB_LIGHT_ROOM1")["objects"][0]["id"]
    zb.call("set_property", id=white, field="color", value=[255, 255, 255, 255])
    yellow = zb.call("find_objects", name_contains="ZB_LIGHT_ROOM2")["objects"][0]["id"]
    zb.call("set_property", id=yellow, field="color", value=[255, 255, 30, 255])
    # Region obejmuje CALY pokoj 1 razem ze scianami (x = 30, z = 1770) i sufitem (y = 420). Wielokaty poza regionem zostaja
    # ze starym oswietleniem, wiec region zostawiajacy sciany na zewnatrz dawalby w kadrze pokoju mieszanke nowego i starego
    # swiatla. To nie jest blad kompilacji; taki byl wymiar G-10 w tym tescie do 2026-12-20.
    region = zb.call("compile_lighting", quality="low", region={"min": [0, 0, 1000], "max": [1014, 430, 1800]}, feather=0)
    run.measurements["house_region_relight"] = region
    run.check("house_region_reports_box", region.get("region", {}).get("min") == [0.0, 0.0, 1000.0], json.dumps(region)[:200])
    zb.call("refresh_preview")
    room1_region_png = shot(run, zb, "house_room1_region", [900, 300, 1720], [200, 80, 1100])
    room1_region = mean_rgb(room1_region_png)
    # Pokoj 1 dostaje tez zolte swiatlo pokoju 2 (zasieg 1100 siega za sciane), wiec "biale" nie oznacza tu rownowagi
    # skladowych. Warunek: zielen znika, a obraz jest taki sam jak po PELNYM przeliczeniu (wzorzec z silnika).
    room2_region = mean_rgb(shot(run, zb, "house_room2_region", [1900, 300, 1720], [1150, 80, 1100]))
    run.check("house_room2_outside_region_unchanged_blue", room2_region[2] > 1.4 * room2_region[0], str(room2_region))
    run.check("house_room1_region_not_green_any_more", room1_region[1] < 1.2 * room1_region[0], str(room1_region))
    zb.call("compile_lighting", quality="low")
    zb.call("refresh_preview")
    room1_full_png = shot(run, zb, "house_room1_full", [900, 300, 1720], [200, 80, 1100])
    room1_diff = difference(room1_region_png, room1_full_png)
    run.measurements["house_room1_region_vs_full"] = {"difference": room1_diff, "region": room1_region, "full": mean_rgb(room1_full_png)}
    run.check("house_room1_region_matches_full_compile", room1_diff <= 4.0, f"region vs pelne przeliczenie: {room1_diff} (prog 4.0); region {room1_region}")
    for path in SAVES.glob(f"{name}.ZEN*"):
        path.unlink()


# ------------------------------------------- fragment istniejącego świata


def part_oldworld(run, zb):
    run.step("OLDWORLD: stan przed zmianą")
    info = zb.call("open_world", path=str(WORLD), discard=True)
    before_bsp = zb.call("bsp_summary")
    before_geometry = zb.call("geometry_summary")
    wp = None
    for node in zb.call("list_waypoints", name_contains="OW_PATH", limit=400)["waypoints"]:
        x, y, z = node["position"]
        heights = []
        for dx, dz in ((250, -200), (250, 200), (650, -200), (650, 200), (0, 0)):
            ray = zb.call("raycast", origin=[x + dx, y + 1500, z + dz], direction=[0, -1, 0])
            if not ray.get("hit", True) or "point" not in ray:
                break
            heights.append(ray["point"][1])
        if len(heights) == 5 and max(heights) - min(heights) < 60:
            wp, ground = node, heights
            break
    run.check("oldworld_found_flat_site", wp is not None)
    x, y, z = wp["position"]
    g = sum(ground) / len(ground)
    lo, hi = [x + 250, min(ground) - 80, z - 200], [x + 650, g + 330, z + 200]
    centre = [(lo[0] + hi[0]) / 2, g + 150, z]
    views = {"site": ([x - 450, g + 480, z - 750], centre),
             "camp": ([-1500, 2600, -6500], [1500, 800, -1500]),
             "hut_interior": ([-47200, 1925, 12600], [-47670, 1850, 12100])}
    zb.call("refresh_preview")
    before = {k: settled_shot(run, zb, f"oldworld_{k}_before", *v) for k, v in views.items()}

    run.step("OLDWORLD: warsztat z siatki świata i nowa bryła")
    opened = zb.call("geometry_open")
    run.check("oldworld_workspace_from_world", opened["faces"] > 80000, str(opened["faces"]))
    added = zb.call("geometry_add_box", min=lo, max=hi, material=WALL, skip=["-y"])
    run.check("oldworld_box_added", added["faces_total"] == opened["faces"] + 5)

    run.step("OLDWORLD: awaria gry w trakcie kompilacji")
    revision = zb.call("status")["world"]["revision"]
    failure = {}

    def compile_in_background():
        try:
            zb.call("compile_geometry", lighting="low")
        except ApiError as e:
            failure["code"] = e.code

    worker = threading.Thread(target=compile_in_background)
    worker.start()
    mesh_in_game = ROOT / "sandbox/native-regression/game/_work/Data/Meshes/ZB_COMPILE.3DS"
    deadline = time.time() + 240
    while worker.is_alive() and not mesh_in_game.exists() and time.time() < deadline:
        time.sleep(0.5)
    time.sleep(6)
    # Gra uruchamiana jest przy kompilacji, więc właściwy proces to ten, który pojawił się po jej starcie.
    engine_pids = sorted(gothic_pids())
    alive_before_kill = bool(engine_pids) and all(pid_alive(pid) for pid in engine_pids)
    killed = False
    if worker.is_alive() and alive_before_kill:
        for pid in engine_pids:
            os.kill(pid, signal.SIGTERM)  # proces gry uruchomiony przez ten scenariusz
        killed = True
    run.measurements["oldworld_engine_before_kill"] = {"pids": engine_pids, "alive": alive_before_kill, "killed_by_test": killed,
                                                       "worker_alive": worker.is_alive()}
    worker.join(timeout=300)
    run.check("oldworld_engine_crash_is_reported", failure.get("code") == "compile_failed", json.dumps(failure))
    run.check("oldworld_engine_crash_keeps_revision", zb.call("status")["world"]["revision"] == revision)
    run.check("oldworld_engine_crash_keeps_geometry", zb.call("geometry_summary") == before_geometry)

    run.step("OLDWORLD: kompilacja po awarii, w tej samej sesji")
    report = zb.call("compile_geometry", lighting="low")
    run.measurements["oldworld_compile"] = report
    compiled = report["compiled"]
    run.check("oldworld_sectors_preserved", sorted(s["name"] for s in compiled["sectors"]) == sorted(s["name"] for s in before_bsp["sectors"]),
              f"{len(compiled['sectors'])} / {before_bsp['sector_count']}")
    run.check("oldworld_has_lightmaps", compiled["lightmaps"] > 100, str(compiled["lightmaps"]))

    run.step("OLDWORLD: zapis, ponowne otwarcie, porównanie klatek")
    name = f"geometry-oldworld-{os.getpid()}"
    saved = zb.call("save_world", name=name)
    run.check("oldworld_save_verified", saved["verified"], json.dumps(saved["verification"]))
    run.check("oldworld_waypoints_untouched", saved["verification"]["waypoints"] == info["waypoints"], f"{saved['verification']['waypoints']} / {info['waypoints']}")
    reopened = zb.call("open_world", path=saved["path"], discard=True)
    run.check("oldworld_objects_untouched", reopened["objects"] == info["objects"], f"{reopened['objects']} / {info['objects']}")
    preview = zb.call("refresh_preview")
    run.check("oldworld_gothic_opens_saved_world", preview["preview"]["current"])
    after = {k: settled_shot(run, zb, f"oldworld_{k}_after", *v) for k, v in views.items()}
    diffs = {k: changed_fraction(before[k], after[k]) for k in views}
    zb.call("set_camera", position=views["site"][0], target=views["site"][1])
    corners = [[(lo, hi)[i][0], (g + 40, hi[1])[j], (lo, hi)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    pixels = [p["pixel"] for p in zb.call("project_points", points=corners)["points"]]
    xs, ys = sorted(p[0] for p in pixels), sorted(p[1] for p in pixels)
    # środkowa część rzutu bryły: tam każdy piksel powinien pokazywać nową ścianę zamiast dawnego tła
    rect = (int(xs[2]), int(ys[2]), int(xs[5]), int(ys[5]))
    diffs["box"] = changed_fraction(before["site"], after["site"], rect=rect)
    run.measurements["oldworld_changed_pixels"] = diffs
    run.check("oldworld_box_is_visible", diffs["box"] > 0.5, f"{diffs} rect={rect}")
    # tylko dolna część kadru: chmury płyną i zmieniają ok. 8% całej klatki także bez żadnej kompilacji
    diffs["camp"] = changed_fraction(before["camp"], after["camp"], rect=(0, 450, 1600, 900))
    run.check("oldworld_camp_unchanged", diffs["camp"] < 0.01, str(diffs))
    run.check("oldworld_hut_interior_unchanged", diffs["hut_interior"] < 0.03, str(diffs))

    run.step("OLDWORLD: nowa bryła ma teksturę i kolizję")
    ray = zb.call("raycast", origin=[lo[0] - 120, g + 200, z], direction=[1, 0, 0])
    run.check("oldworld_box_in_compiled_mesh", "point" in ray and abs(ray["point"][0] - lo[0]) < 15, json.dumps(ray)[:300])
    track = walk(zb, [x, y + 60, z], [[x + 900, y + 60, z]], seconds=8)
    run.measurements["oldworld_walk_into_box"] = [[round(c) for c in p] for p in track]
    inside = [p for p in track if lo[0] + 40 < p[0] < hi[0] - 40 and lo[2] + 40 < p[2] < hi[2] - 40 and p[1] < hi[1]]
    run.check("oldworld_box_blocks_hero", track and not inside, str(inside[:3]))
    run.check("oldworld_hero_really_moved", track and max(abs(p[0] - x) + abs(p[2] - z) for p in track) > 80, str(track[-1:]))
    for path in SAVES.glob(f"{name}.ZEN*"):
        path.unlink()


# ------------------------------------- świat nieskompilowany i materiały specjalne

UNCOMPILED_WORLD = """ZenGin Archive
ver 1
zCArchiverGeneric
ASCII
saveGame 0
date 1.1.2000 0:00:00
user ZenBridge
END
objects 2        
END

[% oCWorld:zCWorld 64513 0]
\t[VobTree % 0 0]
\t\tchilds0=int:0
\t[]
\t[WayNet % 0 0]
\t\t[% zCWayNet 0 1]
\t\t\twaynetVersion=int:1
\t\t\tnumWaypoints=int:0
\t\t\tnumWays=int:0
\t\t[]
\t[]
\t[EndMarker % 0 0]
\t[]
[]
"""


def material_flags(zb):
    """Flagi, z jakimi kompilator oznaczył poligony każdego materiału: {nazwa: flags}."""
    out = {}
    for material in zb.call("list_materials")["items"]:
        found = zb.call("find_polygons", material=material["index"])
        ids = next((v for v in found.values() if isinstance(v, list)), [])
        if ids:
            first = ids[0]
            if isinstance(first, dict):
                first = first.get("polygon", first.get("index"))
            out[material["name"]] = zb.call("get_polygon", polygon=first)["flags"]
    return out


def part_uncompiled(run, zb):
    run.step("świat nieskompilowany: otwarcie")
    source = run.out_dir / "uncompiled.ZEN"
    source.write_text(UNCOMPILED_WORLD, encoding="ascii", newline="\n")
    zb.call("open_world", path=str(source), discard=True)
    run.check("uncompiled_opens_without_mesh", zb.call("geometry_summary")["polygons"] == 0 and zb.call("bsp_summary")["nodes"] == 0)
    zb.call("add_object", type="zCVobStartpoint", name="START", position=[500, 120, 300])

    def panel(material, z):
        return {"material": material, "vertices": [[-900, 0, z], [-500, 0, z], [-500, 300, z], [-900, 300, z]], "facing": [0, 0, -1]}

    zb.call("geometry_open", empty=True)
    zb.call("geometry_add_faces", faces=house_faces() + [panel("GHOSTOCCLUDER", 1500), panel("PN:ROOM3_", 2000), panel("PI:ROOM4_", 2500)])
    zb.call("geometry_add_portal", vertices=[[400, 10, 1015], [600, 10, 1015], [600, 300, 1015], [400, 300, 1015]], facing=[0, 0, 1], front="ROOM1", back="")
    zb.call("geometry_add_portal", vertices=[[1000, 10, 1300], [1000, 10, 1500], [1000, 300, 1500], [1000, 300, 1300]], facing=[1, 0, 0], front="ROOM2", back="ROOM1")

    run.step("świat nieskompilowany: pierwsza kompilacja")
    report = zb.call("compile_geometry", lighting="none")
    run.measurements["uncompiled_compile"] = report
    sectors = {s["name"] for s in report["compiled"]["sectors"]}
    run.check("uncompiled_compiles_mesh_and_bsp", report["compiled"]["polygons"] > 100 and report["compiled"]["bsp_nodes"] > 10)
    run.check("uncompiled_sectors_from_P_PN_PI", sectors == {"ROOM1", "ROOM2", "ROOM3", "ROOM4"}, str(sorted(sectors)))

    def check_flags(stage):
        flags = material_flags(zb)
        run.measurements[f"special_material_flags_{stage}"] = flags
        portal = {name: flags.get(name, {}).get("portal") for name in ("P:ROOM1_", "PI:ROOM4_", "PN:ROOM3_", "OW_OLDCAMP_WALL_10")}
        run.check(f"{stage}_portal_flags", portal == {"P:ROOM1_": 1, "PI:ROOM4_": 1, "PN:ROOM3_": 3, "OW_OLDCAMP_WALL_10": 0}, json.dumps(portal))
        ghost = flags.get("GHOSTOCCLUDER", {})
        run.check(f"{stage}_ghost_occluder", ghost.get("ghost_occluder") and ghost.get("occluder"), json.dumps(ghost))

    check_flags("compiled")

    run.step("świat nieskompilowany: zapis, ponowne otwarcie, gra")
    name = f"geometry-uncompiled-{os.getpid()}"
    saved = zb.call("save_world", name=name)
    run.check("uncompiled_save_verified", saved["verified"], json.dumps(saved["verification"]))
    zb.call("open_world", path=saved["path"], discard=True)
    run.check("uncompiled_reopened_sectors", {s["name"] for s in zb.call("bsp_summary")["sectors"]} == sectors)
    check_flags("reopened")
    preview = zb.call("refresh_preview")
    run.check("uncompiled_gothic_opens_saved_world", preview["preview"]["current"], json.dumps(preview, ensure_ascii=False)[:300])
    for path in SAVES.glob(f"{name}.ZEN*"):
        path.unlink()


# --------------------------------------------- każda operacja edycji, do skutku w grze


def part_edits(run, zb):
    run.step("edycje: bryła na płaskim terenie")
    source = run.out_dir / "edits.ZEN"
    source.write_text(UNCOMPILED_WORLD, encoding="ascii", newline="\n")
    zb.call("open_world", path=str(source), discard=True)
    zb.call("add_object", type="zCVobStartpoint", name="START", position=[-500, 120, 300])
    light = zb.call("add_object", type="zCVobLight", name="ZB_LIGHT", position=[500, 1500, -500])["id"]
    for field, value in (("light_type", 0), ("range", 9000), ("is_static", True), ("color", [240, 240, 240, 255])):
        zb.call("set_property", id=light, field=field, value=value)
    zb.call("geometry_open", empty=True)
    zb.call("geometry_add_faces", faces=house_faces()[:64])  # sam teren
    box = list(zb.call("geometry_add_box", min=[0, 0, 1000], max=[400, 400, 1300], material=WALL, skip=["-y"])["ids"].values())

    def build():
        return zb.call("compile_geometry", lighting="low")

    def ray(x, y):
        return zb.call("raycast", origin=[x, y, 500], direction=[0, 0, 1], max_distance=3000)

    def front(x, y):
        r = ray(x, y)
        return r if r.get("hit") and abs(r["point"][2] - 1000) < 5 else None

    def uv_per_unit(x, y):
        polygon = zb.call("get_polygon", polygon=front(x, y)["polygon"])
        xs, us = [v[0] for v in polygon["vertices"]], [t[0] for t in polygon["uv"]]
        return (max(us) - min(us)) / (max(xs) - min(xs))

    build()
    hit = front(200, 200)
    run.check("edits_added_box_is_compiled", hit and hit["material"] == WALL, json.dumps(hit))
    normals = zb.call("get_polygon", polygon=hit["polygon"])["normals"]
    run.check("edits_normals_follow_the_face", all(abs(n[0]) < 0.05 and abs(n[1]) < 0.05 and abs(abs(n[2]) - 1) < 0.05 for n in normals), json.dumps(normals))
    scale_before = uv_per_unit(200, 200)
    run.check("edits_default_uv_scale", abs(scale_before - 1 / 256) < 2e-4, f"{scale_before:.6f}")

    run.step("edycje: materiał")
    zb.call("geometry_set_material", ids=box, material=WOOD1)
    build()
    hit = front(200, 200)
    run.check("edits_material_changed", hit and hit["material"] == WOOD1, json.dumps(hit))

    run.step("edycje: UV")
    zb.call("geometry_set_uv", ids=box, scale=128)
    build()
    scale_after = uv_per_unit(200, 200)
    run.check("edits_uv_scale_changed", abs(scale_after - 1 / 128) < 4e-4, f"{scale_after:.6f}")

    run.step("edycje: przesunięcie wierzchołków")
    run.check("edits_nothing_above_the_box", front(200, 600) is None)
    zb.call("geometry_move_vertices", moves=[{"from": [x, 400, z], "to": [x, 700, z]} for x in (0, 400) for z in (1000, 1300)])
    build()
    run.check("edits_box_is_taller", front(200, 600) is not None)

    run.step("edycje: przesunięcie bryły")
    zb.call("geometry_transform", ids=box, translate=[1500, 0, 0])
    build()
    run.check("edits_box_left_its_old_place", front(200, 200) is None)
    run.check("edits_box_is_in_its_new_place", front(1700, 200) is not None)

    run.step("edycje: import i eksport OBJ")
    donor = geometry.SourceMesh()
    donor.add_box([-1500, 0, 1000], [-1100, 400, 1300], WOOD2, skip=["-y"])
    obj = run.out_dir / "import.obj"
    geometry.write_obj(obj, donor)
    imported = zb.call("geometry_import_obj", path=str(obj))
    run.check("edits_obj_imported", imported["added"] == 5, json.dumps(imported))
    build()
    hit = front(-1300, 200)
    run.check("edits_imported_box_is_compiled", hit and hit["material"] == WOOD2, json.dumps(hit))
    name = f"scenario-geometry-{os.getpid()}.obj"
    exported = zb.call("geometry_export_obj", output=name)
    out = Path(exported["path"])
    back = geometry.SourceMesh()
    added, _ = geometry.read_obj(out, back)
    run.check("edits_obj_export_reads_back", added == exported["faces"] == zb.call("geometry_status")["faces"], f"{added} / {exported['faces']}")
    for path in (out, out.with_suffix(".mtl")):
        path.unlink()

    run.step("edycje: bryła blokuje postać")
    zb.call("refresh_preview")
    before = shot(run, zb, "edits_with_box", [700, 700, -300], [1700, 300, 1200])
    track = walk(zb, [1700, 110, 500], [[1700, 110, 1900]], seconds=7)
    inside = [p for p in track if 1540 < p[0] < 1860 and 1040 < p[2] < 1260]
    run.check("edits_box_blocks_hero", track and not inside and max(p[2] for p in track) > 800, str([[round(c) for c in p] for p in track[:8]]))

    run.step("edycje: usunięcie, undo, nieaktualny warsztat")
    zb.call("geometry_remove", ids=box)
    build()
    run.check("edits_removed_box_is_gone", front(1700, 200) is None)
    zb.call("undo")
    run.check("edits_undo_brings_the_box_back", front(1700, 200) is not None)
    run.check("edits_workspace_is_stale_after_undo", zb.call("geometry_status")["stale"])
    try:
        build()
        run.check("edits_stale_workspace_is_refused", False)
    except ApiError as e:
        run.check("edits_stale_workspace_is_refused", e.code == "stale_geometry", e.code)
    zb.call("redo")
    run.check("edits_redo_removes_it_again", front(1700, 200) is None and not zb.call("geometry_status")["stale"])

    run.step("edycje: zapis, gra, postać przechodzi tam, gdzie stała bryła")
    save = f"geometry-edits-{os.getpid()}"
    saved = zb.call("save_world", name=save)
    run.check("edits_save_verified", saved["verified"], json.dumps(saved["verification"]))
    zb.call("open_world", path=saved["path"], discard=True)
    preview = zb.call("refresh_preview")
    run.check("edits_gothic_opens_saved_world", preview["preview"]["current"])
    after = shot(run, zb, "edits_without_box", [700, 700, -300], [1700, 300, 1200])
    run.check("edits_frame_changed", changed_fraction(before, after) > 0.03, str(changed_fraction(before, after)))
    track = walk(zb, [1700, 110, 500], [[1700, 110, 1900]], seconds=10)
    crossings = [a[0] + (b[0] - a[0]) * (1150 - a[2]) / (b[2] - a[2]) for a, b in zip(track, track[1:]) if (a[2] - 1150) * (b[2] - 1150) < 0]
    run.check("edits_hero_walks_through_the_old_place", any(1520 < x < 1880 for x in crossings), str([round(x) for x in crossings]))
    for path in SAVES.glob(f"{save}.ZEN*"):
        path.unlink()


# ------------------------------------------ właściwości materiału przez rekompilację


def engine_material(name):
    """Materiał ze świata, który gra zapisała ze swojej pamięci."""
    sys.path.insert(0, str(ROOT / "src" / "app"))
    import diag_light_sectors as dl
    from zenbridge.offline_backend import OfflineBackend
    file = f"zb-material-{os.getpid()}.ZEN"
    path = ROOT / "sandbox/native-regression/game/_work/Data/Worlds" / file
    dl.raw_call(f"save_world_compiled {file}")
    off = OfflineBackend(Path(os.environ.get("ZENBRIDGE_OFFLINE_EXE") or ROOT / "build/integration-x64/src/offline/Release/zenbridge-offline.exe"))
    off.start()
    try:
        return next(m for m in off.call("list_materials", session=off.call("open_world", path=str(path))["session"])["items"] if m["name"].upper() == name)
    finally:
        off.stop()
        path.unlink()


def part_materials(run, zb):
    run.step("materiały: dwie bryły, właściwości ustawione na materiale pierwszej")
    source = run.out_dir / "materials.ZEN"
    source.write_text(UNCOMPILED_WORLD, encoding="ascii", newline="\n")
    zb.call("open_world", path=str(source), discard=True)
    zb.call("add_object", type="zCVobStartpoint", name="START", position=[-500, 120, 300])
    zb.call("geometry_open", empty=True)
    zb.call("geometry_add_faces", faces=house_faces()[:64])  # sam teren
    zb.call("geometry_add_box", min=[0, 0, 1000], max=[400, 400, 1300], material=WOOD2, skip=["-y"])
    zb.call("geometry_add_box", min=[1500, 0, 1000], max=[1900, 400, 1300], material=WALL, skip=["-y"])
    zb.call("compile_geometry", lighting="none")

    def material(name):
        return next(m for m in zb.call("list_materials")["items"] if m["name"].upper() == name)

    wanted = {"disable_collision": True, "texture_anim_fps": 7.0, "smooth_angle": 33.0, "dont_collapse": True}

    run.step("materiały: zmiana skompilowanej siatki poza warsztatem przechodzi przez kompilację")
    zb.call("set_material", index=material(WOOD2)["index"], field="smooth_angle", value=12.0)
    # Ta sama gra, która przed chwilą kompilowała: silnik używa żywego materiału o tej samej nazwie zamiast danych z pliku.
    zb.call("refresh_preview")
    seen = engine_material(WOOD2)
    run.check("materials_edit_after_compilation_reaches_the_running_game", abs(seen["smooth_angle"] - 12.0) < 0.01, str(seen["smooth_angle"]))
    zb.call("geometry_open")
    zb.call("compile_geometry", lighting="none")
    run.check("materials_low_level_edit_survives_compilation", abs(material(WOOD2)["smooth_angle"] - 12.0) < 0.01, str(material(WOOD2)["smooth_angle"]))
    zb.call("undo")
    zb.call("undo")

    run.step("materiały: właściwości nadawane przy kompilacji")
    zb.call("geometry_open")
    zb.call("geometry_set_material", material=WOOD2, from_material=WOOD2, properties=wanted)
    zb.call("compile_geometry", lighting="none")

    def check_properties(label):
        found = {k: material(WOOD2)[k] for k in wanted}
        run.check(label, found == wanted, json.dumps(found))

    check_properties("materials_properties_set")

    run.step("materiały: rekompilacja ze świata, bez podawania właściwości")
    zb.call("geometry_open")
    zb.call("compile_geometry", lighting="low")
    check_properties("materials_properties_survive_compilation")

    run.step("materiały: zapis, gra, kolizja")
    save = f"geometry-materials-{os.getpid()}"
    saved = zb.call("save_world", name=save)
    run.check("materials_save_verified", saved["verified"], json.dumps(saved["verification"]))
    zb.call("open_world", path=saved["path"], discard=True)
    check_properties("materials_properties_survive_save")
    run.check("materials_gothic_opens_saved_world", zb.call("refresh_preview")["preview"]["current"])

    def crossings(x):
        track = walk(zb, [x, 110, 500], [[x, 110, 1900]], seconds=10)
        return [round(a[0] + (b[0] - a[0]) * (1150 - a[2]) / (b[2] - a[2])) for a, b in zip(track, track[1:]) if (a[2] - 1150) * (b[2] - 1150) < 0]

    through = crossings(200)
    run.check("materials_no_collision_lets_hero_through", any(20 < x < 380 for x in through), str(through))
    around = crossings(1700)
    run.check("materials_control_box_blocks_hero", not any(1540 < x < 1860 for x in around), str(around))

    run.step("materiały: nowa tekstura dla istniejącego materiału")
    zb.call("geometry_open")
    zb.call("geometry_set_material", material=WALL, from_material=WALL, texture=f"{WOOD1}.TGA")
    zb.call("compile_geometry", lighting="none")
    run.check("materials_texture_change_survives_compilation", material(WALL)["texture"].upper() == f"{WOOD1}.TGA", material(WALL)["texture"])
    for path in SAVES.glob(f"{save}.ZEN*"):
        path.unlink()


# --------------------------------------------------- GHOSTOCCLUDER w renderingu gry


def part_occluder(run, zb):
    camera, target = [300, 300, -500], [300, 250, 2400]

    def frame(label, box, occluder):
        run.step(f"occluder: {label}")
        source = run.out_dir / "occluder.ZEN"
        source.write_text(UNCOMPILED_WORLD, encoding="ascii", newline="\n")
        zb.call("open_world", path=str(source), discard=True)
        zb.call("add_object", type="zCVobStartpoint", name="START", position=[-500, 120, 300])
        light = zb.call("add_object", type="zCVobLight", name="ZB_LIGHT", position=[300, 1500, 500])["id"]
        for field, value in (("light_type", 0), ("range", 9000), ("is_static", True), ("color", [240, 240, 240, 255])):
            zb.call("set_property", id=light, field=field, value=value)
        zb.call("geometry_open", empty=True)
        zb.call("geometry_add_faces", faces=house_faces()[:64])
        if box:
            zb.call("geometry_add_box", min=[0, 0, 2200], max=[600, 500, 2500], material=WALL, skip=["-y"])
        if occluder:
            zb.call("geometry_add_faces", faces=[{"material": "GHOSTOCCLUDER", "facing": [0, 0, -1],
                    "vertices": [[-900, 0, 1400], [1500, 0, 1400], [1500, 1300, 1400], [-900, 1300, 1400]]}])
        zb.call("compile_geometry", lighting="low")
        zb.call("refresh_preview")
        return settled_shot(run, zb, label, camera, target, timeout=25)

    empty = frame("occluder_terrain_only", False, False)
    box = frame("occluder_box", True, False)
    corners = [[x, y, 2200] for x in (60, 540) for y in (60, 440)]
    pixels = [p["pixel"] for p in zb.call("project_points", points=corners)["points"]]
    rect = (int(min(p[0] for p in pixels)), int(min(p[1] for p in pixels)), int(max(p[0] for p in pixels)), int(max(p[1] for p in pixels)))
    hidden = frame("occluder_box_behind_ghostoccluder", True, True)
    visible = changed_fraction(empty, box, rect=rect)
    run.check("occluder_control_box_is_drawn", visible > 0.9, f"{visible} rect={rect}")
    culled = changed_fraction(box, hidden, rect=rect)
    run.check("occluder_box_behind_it_is_not_drawn", culled > 0.9, f"{culled} rect={rect}")
    ground = changed_fraction(empty, hidden, rect=(400, 620, 1600, 900))
    run.check("occluder_itself_is_invisible", ground < 0.02, f"{ground}")


# --------------------------------------- największe światy gry: NEWWORLD i ADDONWORLD


def part_newworld(run, zb):
    big_world(run, zb, "newworld", NEWWORLD, "NW_")


def part_addonworld(run, zb):
    big_world(run, zb, "addonworld", ADDONWORLD, "ADW_")


def big_world(run, zb, tag, world, waypoint_prefix):
    compile_timeout = int(os.environ.get("ZB_NEWWORLD_TIMEOUT", "7200"))  # sekund na samą kompilację (2400 s przerywało etap BSP NEWWORLD, zob. wynik 2026-12-19)
    zb.timeout = compile_timeout + 3000
    source_hash = sha256(world)

    def check(name, passed, detail=""):
        run.check(f"{tag}_{name}", passed, detail)

    run.step(f"{tag}: stan przed zmianą")
    info = zb.call("open_world", path=str(world), discard=True)
    before_bsp = zb.call("bsp_summary")
    before_geometry = zb.call("geometry_summary")
    material_list = zb.call("list_materials")["items"]
    materials_before = {m["name"] for m in material_list}
    degenerate_only = degenerate_only_materials(zb, material_list)
    run.measurements[f"{tag}_before"] = {"geometry": before_geometry, "sectors": before_bsp["sector_count"], "objects": info["objects"], "waypoints": info["waypoints"]}
    wp = None
    for node in zb.call("list_waypoints", name_contains=waypoint_prefix, limit=600)["waypoints"]:
        x, y, z = node["position"]
        heights = []
        for dx, dz in ((250, -200), (250, 200), (650, -200), (650, 200), (0, 0)):
            ray = zb.call("raycast", origin=[x + dx, y + 500, z + dz], direction=[0, -1, 0])
            if "point" not in ray or abs(ray["point"][1] - y) > 250:
                break
            heights.append(ray["point"][1])
        if len(heights) != 5 or max(heights) - min(heights) > 60:
            continue
        sky = zb.call("raycast", origin=[x + 450, max(heights) + 400, z], direction=[0, 1, 0], max_distance=20000)
        if "point" not in sky:  # otwarte niebo: plac na zewnątrz, nie wnętrze domu ani jaskinia
            wp, ground = node, heights
            break
    check("found_flat_site", wp is not None)
    x, y, z = wp["position"]
    g = sum(ground) / len(ground)
    lo, hi = [x + 250, min(ground) - 80, z - 200], [x + 650, g + 330, z + 200]
    centre = [(lo[0] + hi[0]) / 2, g + 150, z]
    view = ([x - 450, g + 480, z - 750], centre)
    zb.call("refresh_preview")
    before = settled_shot(run, zb, f"{tag}_site_before", *view)

    run.step(f"{tag}: warsztat z siatki świata i nowa bryła")
    opened = zb.call("geometry_open")
    run.measurements[f"{tag}_workspace"] = opened
    check("workspace_from_world", opened["faces"] > 100000, str(opened["faces"]))
    added = zb.call("geometry_add_box", min=lo, max=hi, material=WALL, skip=["-y"])
    check("box_added", added["faces_total"] == opened["faces"] + 5)

    run.step(f"{tag}: kompilacja siatki, BSP, portali i oświetlenia")
    report = zb.call("compile_geometry", lighting="low", timeout=compile_timeout)
    run.measurements[f"{tag}_compile"] = report
    compiled = report["compiled"]
    was, now = sorted(s["name"] for s in before_bsp["sectors"]), sorted(s["name"] for s in compiled["sectors"])
    check("sectors_preserved", now == was, f"{len(now)} / {len(was)}; brak: {sorted(set(was) - set(now))[:10]}; nowe: {sorted(set(now) - set(was))[:10]}")
    check("has_lightmaps", compiled["lightmaps"] > 100, str(compiled["lightmaps"]))
    materials_after = {m["name"] for m in zb.call("list_materials")["items"]}
    lost, gained = sorted(materials_before - materials_after), sorted(materials_after - materials_before)
    unexplained = [n for n in lost if n not in degenerate_only]
    run.measurements[f"{tag}_materials"] = {"before": len(materials_before), "after": len(materials_after), "lost": lost, "lost_degenerate": sorted(degenerate_only & set(lost)), "gained": gained}
    check("no_material_lost", not unexplained, f"{len(materials_before)} -> {len(materials_after)}; utracone {len(lost)} (zdegenerowane: {len(lost) - len(unexplained)}), niewyjaśnione: {unexplained[:5]}; nowe: {gained[:5]}")

    run.step(f"{tag}: zapis, ponowne otwarcie, gra")
    name = f"geometry-{tag}-{os.getpid()}"
    saved = zb.call("save_world", name=name)
    try:
        check("save_verified", saved["verified"], json.dumps(saved["verification"]))
        check("waypoints_untouched", saved["verification"]["waypoints"] == info["waypoints"], f"{saved['verification']['waypoints']} / {info['waypoints']}")
        reopened = zb.call("open_world", path=saved["path"], discard=True)
        check("objects_untouched", reopened["objects"] == info["objects"], f"{reopened['objects']} / {info['objects']}")
        preview = zb.call("refresh_preview")
        check("gothic_opens_saved_world", preview["preview"]["current"])
        after = settled_shot(run, zb, f"{tag}_site_after", *view)
        corners = [[(lo, hi)[i][0], (g + 40, hi[1])[j], (lo, hi)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
        pixels = [p["pixel"] for p in zb.call("project_points", points=corners)["points"]]
        xs, ys = sorted(p[0] for p in pixels), sorted(p[1] for p in pixels)
        rect = (int(xs[2]), int(ys[2]), int(xs[5]), int(ys[5]))
        visible = changed_fraction(before, after, rect=rect)
        similarity = structure_correlation(before, after, rect)
        # Przeliczone oświetlenie zmienia jasność całej sceny, więc sama frakcja zmienionych pikseli nie odróżnia bryły od tła;
        # decyduje struktura: tam, gdzie stoi bryła, wzór terenu znika (korelacja ≈ 0), a poza nią zostaje (≈ 1).
        control = structure_correlation(before, after, (450, 700, 1000, 880))
        check("box_is_visible", similarity < 0.6, f"korelacja struktury {similarity} (kontrola terenu {control}), zmiana pikseli {visible}, rect={rect}")

        run.step(f"{tag}: nowa bryła ma teksturę i kolizję")
        ray = zb.call("raycast", origin=[lo[0] - 120, g + 200, z], direction=[1, 0, 0])
        check("box_in_compiled_mesh", ray.get("material", "").endswith(WALL) and abs(ray["point"][0] - lo[0]) < 15, json.dumps(ray)[:300])
        track = walk(zb, [x, y + 60, z], [[x + 900, y + 60, z]], seconds=8)
        run.measurements[f"{tag}_walk_into_box"] = [[round(c) for c in p] for p in track]
        inside = [p for p in track if lo[0] + 40 < p[0] < hi[0] - 40 and lo[2] + 40 < p[2] < hi[2] - 40 and p[1] < hi[1]]
        check("box_blocks_hero", track and not inside, str(inside[:3]))
        check("hero_really_moved", track and max(abs(p[0] - x) + abs(p[2] - z) for p in track) > 80, str(track[-1:]))
    finally:
        for path in SAVES.glob(f"{name}.ZEN*"):
            path.unlink()
    check("source_unchanged", sha256(world) == source_hash)


# Kolejność ma znaczenie: porównanie klatek OLDWORLD wymaga świeżej gry (po świecie bez stref mgły silnik rysuje inną mgłę).
PARTS = [("oldworld", part_oldworld), ("house", part_house), ("uncompiled", part_uncompiled), ("edits", part_edits), ("materials", part_materials), ("occluder", part_occluder)]
OPTIONAL_PARTS = [("newworld", part_newworld), ("addonworld", part_addonworld)]  # długie; tylko na życzenie przez --only


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", help="lista części po przecinku: " + ",".join(n for n, _ in PARTS + OPTIONAL_PARTS))
    args = parser.parse_args()
    if os.name != "nt":
        sys.exit("scenariusz wymaga Windows i kopii testowej Gothic II")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    selected = set(args.only.split(",")) if args.only else {n for n, _ in PARTS}

    out_dir = ROOT / "build" / "app-geometry-scenario" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)
    run = Run(out_dir)
    source_hash, ini_hash = sha256(WORLD), sha256(INI)
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src" / "app"), PYTHONIOENCODING="utf-8")
    program = subprocess.Popen([sys.executable, "-m", "zenbridge", "serve"], cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        hello = json.loads(program.stdout.readline())
        zb = Client(hello["url"], hello["token"])
        described = zb.call("describe", group="geometry")
        run.check("describe_lists_geometry_group", {"compile_geometry", "compile_lighting", "geometry_open", "geometry_add_portal"} <= {c["command"] for c in described["commands"]},
                  f"{len(described['commands'])} poleceń")
        for name, part in PARTS + OPTIONAL_PARTS:
            if name not in selected:
                continue
            try:
                part(run, zb)
            except Exception as e:  # jedna część nie zatrzymuje pozostałych
                extra = json.dumps(getattr(e, "details", {}), ensure_ascii=False)[:3000]
                run.check(f"{name}_completed", False, f"{type(e).__name__}: {e} | details: {extra}")
        zb.call("shutdown")
        program.wait(timeout=60)
        run.check("program_exited", program.returncode == 0, f"exit={program.returncode}")
    except Exception as e:
        run.check("scenario_completed", False, f"{type(e).__name__}: {e}")
    finally:
        if program.poll() is None:
            program.kill()
            program.wait(timeout=15)
    run.check("source_world_unchanged", sha256(WORLD) == source_hash)
    run.check("gothic_ini_restored", sha256(INI) == ini_hash)

    failed = [c for c in run.checks if not c["passed"]]
    result = {"passed": not failed, "only": getattr(args, "only", None), "seconds": round(time.time() - run.started, 1), "measurements": run.measurements, "checks": run.checks}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'PASSED' if not failed else 'FAILED'}: {len(run.checks) - len(failed)}/{len(run.checks)} sprawdzeń, {result['seconds']} s -> {out_dir.relative_to(ROOT) / 'result.json'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
