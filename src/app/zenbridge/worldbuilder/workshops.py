"""Warsztaty osady: kuźnia pod otwartą szopą (F16). Pracownia alchemiczna to zwykły dom z innym zestawem mebli (furnish.SETS).

Łańcuch sprawdzony w grze (E36): z ITMISWORDRAW palenisko robi ITMISWORDRAWHOT, a kowadło ją przyjmuje. Surowiec leży więc na stole w kuźni. Szlifierka i wiadro
chcą gotowej klingi, tak jak w oryginałach, dlatego jedna leży obok.
"""
from . import building, dressing, interactive
from .cells import Cells

SIZE = (760.0, 560.0)
FLOOR = 12.0
EAVE, RISE = 330.0, 160.0  # palenisko z okapem ma 383 wysokości i stoi pod kalenicą
WOOD, STONE, ROOF = "NW_CITY_HAFEN_HOLZWAND_02", "NW_MISC_STRONG_STONEWALL_01", "NW_CITY_ROOF_04"
TABLE = "NW_CITY_TABLE_PEASANT_01.3DS"
# (model, x, z): przód każdego obiektu patrzy na otwartą stronę szopy, -z
PLACES = [("BSFIRE_OC.MDS", -210.0, 60.0), ("BSANVIL_OC.MDS", 60.0, -90.0), ("BSCOOL_OC.MDS", 30.0, 172.0), ("BSSHARP_OC.MDS", 250.0, 72.0), (TABLE, 200.0, 205.0)]
ENTRY = (-90.0, -200.0)


def visuals():
    return {v for v, _, _ in PLACES}


def smithy():
    """(siatka, opis): posadzka z fundamentem, cztery słupy, niska ściana z desek od tyłu i dach dwuspadowy."""
    w, d = SIZE[0] / 2, SIZE[1] / 2
    c = Cells(ground=-900.0)
    c.solid((-w, -250.0, -d), (w, FLOOR, d), STONE)
    for x in (-w + 8, w - 32):
        for z in (-d + 8, d - 32):
            c.solid((x, FLOOR, z), (x + 24, EAVE + 14, z + 24), WOOD)
    c.solid((-w + 32, FLOOR, d - 16), (w - 32, 190.0, d - 8), WOOD)
    mesh, _ = c.build({"*": {"floor": STONE, "wall": WOOD, "ceiling": WOOD}}, 300.0)
    mesh.extend(building.gable_roof(SIZE[0], SIZE[1], EAVE, RISE, 45.0, ROOF, WOOD, WOOD), (0.0, 0.0, 0.0))
    return mesh, {"kind": "smithy", "size": SIZE, "door": (0.0, -d), "walls": (w, d), "rooms": [], "links": [], "windows": [], "blocks": {}}


def equip(plan, models, origin, yaw, name, to_world):
    """Obiekty kuźni, światło paleniska i punkty nawigacji."""
    place = dressing.Place(plan, origin, yaw)
    plan.place = "smithy"
    for visual, x, z in PLACES:
        box = models.get(visual)
        cls, fields = ("zCVob", {}) if visual == TABLE else interactive.recipe(visual)
        plan.add(cls, to_world(origin, yaw, (x, FLOOR - box["min"][1], z)), visual, yaw % 360, properties={**fields, "cd_static": True, "cd_dynamic": True})
        for sx, sz in box["stand"]:
            plan.report.setdefault("interaction_points", []).append([round(v, 1) for v in to_world(origin, yaw, (x + sx, FLOOR, z + sz))])
    plan.place = None
    fire = (PLACES[0][1], FLOOR + 105.0, PLACES[0][2] - 25.0)  # sam model ma żar; bez dodatkowego płomienia, jak w Khorinis
    place.sound("FIRE_MEDIUM", fire, 900.0)
    place.light((fire[0], fire[1] + 45, fire[2] - 130), dressing.WARM, 750.0)
    place.light((fire[0], fire[1] + 30, fire[2] - 60), (210, 59, 0), 480.0, True)
    outer = plan.waypoint(f"WB_{name}_DOOR_OUT", to_world(origin, yaw, (ENTRY[0], 95.0, -SIZE[1] / 2 - 150)))
    inner = plan.waypoint("WB_SMITHY", to_world(origin, yaw, (ENTRY[0], FLOOR + 95.0, ENTRY[1])))
    plan.link(outer, inner)
