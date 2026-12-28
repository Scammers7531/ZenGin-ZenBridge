"""Parametryczne budynki na kompleksie komórek: piętra, piwnica, okna, drzwi, schody, dach dwuspadowy."""
from .cells import OUTSIDE, SOLID, Cells
from .mesh import Mesh
from .noise import perlin, unit

DOOR = (140.0, 230.0)    # mediana otworów drzwiowych OLDWORLD: 140 x 220 (E1)
WINDOW = (100.0, 110.0)
WALL, INNER, SLAB = 40.0, 30.0, 30.0
STAIR_RUN = 1.8  # długość biegu / wysokość: 29 stopni. W silniku postać wchodzi na 30,5, a na 35,5 już nie (E5)


def gable_roof(width, depth, base, rise, overhang, material, gable_material, underside, thickness=18.0):
    """Dach dwuspadowy z kalenicą wzdłuż X; środek w (0, 0)."""
    m = Mesh()
    hw, hd = width / 2, depth / 2
    slope = rise / hd
    top, drop = base + rise, overhang * slope
    X = hw + overhang
    for s in (-1, 1):
        eave = (s * (hd + overhang), base - drop)
        a, b, c, d = (-X, eave[1], eave[0]), (X, eave[1], eave[0]), (X, top, 0.0), (-X, top, 0.0)
        normal = (0.0, hd, s * rise)
        length = (hd ** 2 + rise ** 2) ** 0.5 / hd
        uv = [(p[0] / 300.0, abs(p[2]) * length / 300.0) for p in (a, b, c, d)]
        up = [tuple((p[0], p[1] + thickness, p[2])) for p in (a, b, c, d)]
        m.poly(material, up, normal, uv=uv)
        m.poly(underside, [a, b, c, d], (0.0, -hd, -s * rise), 300.0)
        m.poly(underside, [a, b, up[1], up[0]], (0.0, 0.0, float(s)), 300.0)  # deska okapu
        for x, side, side_up in ((-X, (a, d), (up[0], up[3])), (X, (b, c), (up[1], up[2]))):  # wiatrownice
            m.poly(underside, [side[0], side[1], side_up[1], side_up[0]], (1.0 if x > 0 else -1.0, 0.0, 0.0), 300.0)
    for x in (-hw, hw):
        m.poly(gable_material, [(x, base, -hd), (x, base, hd), (x, top, 0.0)], (1.0 if x > 0 else -1.0, 0.0, 0.0), 300.0)
    return m


def house(name, width=900.0, depth=900.0, storeys=1, height=270.0, cellar=False, partition=True, floor=15.0, style=None, rise=320.0, foundation=250.0, decay=0.0, seed=1):
    """Dom ze środkiem w (0, 0) i terenem na y=0, drzwi w ścianie -z. Zwraca (siatka, opis pomieszczeń i portali).

    decay 0..1: zniszczenie. Dach znika, korona murów jest wyszczerbiona, a kondygnacje nad ziemią stają się zewnętrzem (bez sektorów i portali);
    piwnica zostaje normalnym sektorem. To ten sam budynek z tego samego ziarna, więc decay=0 jest jego odbudową."""
    s = style
    c = Cells(ground=-foundation)  # ściany schodzą poniżej terenu, więc nierówny grunt nie odsłania szczeliny
    X, Z = width / 2, depth / 2
    ix, iz = X - WALL, Z - WALL
    top = floor + storeys * height + (storeys - 1) * SLAB
    rooms, windows = [], []
    if cellar:  # bryła obejmuje też ściany i dno piwnicy; niżej jest ziemia
        foundation = height + 2 * SLAB - floor
        c.ground = -foundation
    c.solid((-X, -foundation, -Z), (X, top + SLAB, Z))
    split = -ix + (2 * ix) * 0.55
    for level in range(storeys):
        y0 = floor + level * (height + SLAB)
        y1 = y0 + height
        halves = [("A", -ix, split), ("B", split + INNER, ix)] if partition else [("A", -ix, ix)]
        for tag, x0, x1 in halves:
            room = OUTSIDE if decay else f"{name}{level}{tag}"
            c.room((x0, y0, -iz), (x1, y1, iz), room)
            if room:
                rooms.append({"name": room, "min": (x0, y0, -iz), "max": (x1, y1, iz), "level": level})
            middle = (x0 + x1) / 2
            for z_at, front, back in ((-Z, OUTSIDE, room), (iz, room, OUTSIDE)):
                if z_at < 0 and level == 0 and tag == "A":
                    continue  # tu są drzwi
                if x1 - x0 > WINDOW[0] + 120:
                    c.opening(2, z_at, WALL, (middle - WINDOW[0] / 2, y0 + 95), (middle + WINDOW[0] / 2, y0 + 95 + WINDOW[1]), front, back)
                    windows.append((middle, y0 + 95, z_at))
        if partition:
            c.opening(0, split, INNER, (y0, -DOOR[0] / 2 - 100), (y0 + DOOR[1], DOOR[0] / 2 - 100), OUTSIDE if decay else f"{name}{level}A", OUTSIDE if decay else f"{name}{level}B")
    door_x = (-ix + (split if partition else ix)) / 2
    c.opening(2, -Z, WALL, (door_x - DOOR[0] / 2, floor), (door_x + DOOR[0] / 2, floor + DOOR[1]), OUTSIDE, OUTSIDE if decay else f"{name}0A")
    c.solid((door_x - 100, -foundation, -Z - 60), (door_x + 100, floor - 0.5 if floor < 25 else floor / 2, -Z), s.get("step"))
    ground_room = lambda level, tag: OUTSIDE if decay else f"{name}{level}{tag}"  # noqa: E731
    links = [{"kind": "door", "from": "", "to": f"{name}0A", "at": (door_x, floor, -Z + WALL / 2)}]
    if partition:
        for level in range(storeys):
            links.append({"kind": "door", "from": f"{name}{level}A", "to": f"{name}{level}B", "at": (split + INNER / 2, floor + level * (height + SLAB), -100.0)})

    def flight(low_room, high_room, y_low, y_high, x0):
        """Bieg w stronę +z przy ścianie bocznej (x0..x0+130) z otworem w stropie; przed i za schodami zostaje miejsce na wejście."""
        run = (y_high - y_low) * STAIR_RUN
        landing = iz - run / 2
        if landing < 120:  # postać ścina zakręt o ok. 80 cm, więc podest musi być głębszy
            raise ValueError(f"budynek za płytki na schody: potrzeba {run + 240 + 2 * WALL:.0f}, jest {depth:.0f}")
        x1 = x0 + 130.0
        z0 = -run / 2
        z1 = z0 + run
        middle = y_high - SLAB / 2
        c.room((x0, y_high - SLAB, z0), (x1, middle, z1), low_room)
        c.room((x0, middle, z0), (x1, y_high, z1), high_room)
        c.stairs((x0, y_low, z0), (x1, y_high, z1), "+z", max(4, round((y_high - y_low) / 20.0)), s.get("stairs"))
        links.append({"kind": "stairs", "from": low_room, "to": high_room, "bottom": (x0 + 65, y_low, z0 - landing / 2), "top": (x0 + 65, y_high, z1 + landing / 2), "opening": (x0, z0, x1, z1)})
    for level in range(storeys - 1):
        y = floor + level * (height + SLAB)
        flight(ground_room(level, "A"), ground_room(level + 1, "A"), y, y + height + SLAB, -ix)
    if cellar:
        y0 = floor - SLAB - height
        room = f"{name}K"
        c.room((-ix, y0, -iz), (ix, y0 + height, iz), room)
        rooms.append({"name": room, "min": (-ix, y0, -iz), "max": (ix, y0 + height, iz), "level": -1})
        flight(room, ground_room(0, "B" if partition else "A"), y0, floor, ix - 130.0)
    if decay:  # wyszczerbiona korona: słupki co 90 jednostek ścinane do losowej, wygładzonej wysokości
        full = top + SLAB
        low = floor + 60 + (1 - decay) * 0.6 * (full - floor)

        def crown(u, v):
            return round((full - (full - low) * min(1.0, 0.35 + 0.9 * abs(perlin(seed + 3, u / 260.0, v / 260.0)) + 0.35 * unit(seed, int(u // 90), int(v // 90)))) / 30.0) * 30.0
        nx, nz = round(width / 90), round(depth / 90)
        for i in range(nx):
            for k in range(nz):
                a, b = -X + width * i / nx, -Z + depth * k / nz
                c.room((a, crown(a, b), b), (a + width / nx, full, b + depth / nz), OUTSIDE)
    materials = {"*": {"floor": s["floor"], "wall": s["inner"], "ceiling": s["ceiling"]}, "": {"floor": s["top"], "wall": s["wall"], "ceiling": s["wall"]}}
    if cellar:
        materials[f"{name}K"] = {"floor": s["cellar_floor"], "wall": s["cellar_wall"], "ceiling": s["ceiling"]}
    mesh, info = c.build(materials)
    if not decay:
        mesh.extend(gable_roof(width, depth, top + SLAB, rise, 60.0, s["roof"], s["gable"], s["beam"]))
    info.update(rooms=rooms, links=links, windows=windows, size=(width, depth), top=top + SLAB + rise)
    return mesh, info
