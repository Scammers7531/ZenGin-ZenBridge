"""Drewniana wieża strażnicza: platforma na czterech słupach, na którą prowadzi drabina (F3, F16).

Model LADDER_n jest zrobiony dla podestu o wysokości dokładnie 100 * n: postać chwyta go 48,6 przed płaszczyzną drabiny, a schodzi z niego 48,6 za nią.
Wejście i zejście sprawdzono w grze dla trzech wysokości (E38). Oś drabiny musi więc trafić w przerwę w balustradzie, a podest zacząć się tuż za nią.
"""
from . import building, dressing, interactive
from .cells import Cells

RUNGS = 5
FLOOR = 12.0
DECK = FLOOR + 100.0 * RUNGS
SIZE = (420.0, 580.0)  # fundament razem z miejscem na wejście na drabinę
HALF, FRONT, BACK = 200.0, -90.0, 280.0  # platforma: x od -HALF do HALF, z od FRONT do BACK
LADDER_Z = FRONT - 8.0
GAP = 75.0  # połowa przerwy w balustradzie
RAIL, EAVE, RISE, POST = 92.0, 250.0, 125.0, 24.0
WOOD, PLANKS, STONE, ROOF = "NW_CITY_HAFEN_HOLZWAND_02", "NW_CITY_BODENDIELEN_02", "NW_MISC_STRONG_STONEWALL_01", "NW_CITY_ROOF_04"
LADDER, CHEST = f"LADDER_{RUNGS}.ASC", interactive.CHESTS["poor"][0]
STORES = (("NW_HARBOUR_CRATE_01.3DS", -95.0, 190.0), ("NW_HARBOUR_BARREL_01.3DS", 110.0, 200.0))


def visuals():
    return {LADDER, CHEST} | {v for v, _, _ in STORES}


def tower():
    """(siatka, opis) w układzie lokalnym: wejście od -z, teren na y = 0."""
    w, d = SIZE[0] / 2, SIZE[1] / 2
    c = Cells(ground=-900.0)
    c.solid((-w, -250.0, -d), (w, FLOOR, d), STONE)
    for x in (-HALF, HALF - POST):
        for z in (FRONT, BACK - POST):
            c.solid((x, FLOOR, z), (x + POST, DECK + EAVE + 12, z + POST), WOOD)
    middle = FLOOR + 245.0  # rygle z trzech stron; od frontu byłyby w drodze wspinającej się postaci
    for lo, hi in (((-HALF + POST, BACK - 16), (HALF - POST, BACK - 4)), ((-HALF + 4, FRONT + POST), (-HALF + 16, BACK - POST)), ((HALF - 16, FRONT + POST), (HALF - 4, BACK - POST))):
        c.solid((lo[0], middle, lo[1]), (hi[0], middle + 20, hi[1]), WOOD)
    c.solid((-HALF, DECK - 18, FRONT), (HALF, DECK, BACK))
    for lo, hi in (((-HALF, FRONT), (-GAP, FRONT + 10)), ((GAP, FRONT), (HALF, FRONT + 10)), ((-HALF, BACK - 10), (HALF, BACK)), ((-HALF, FRONT), (-HALF + 10, BACK)), ((HALF - 10, FRONT), (HALF, BACK))):
        c.solid((lo[0], DECK, lo[1]), (hi[0], DECK + RAIL, hi[1]), WOOD)
    mesh, _ = c.build({"*": {"floor": PLANKS, "wall": WOOD, "ceiling": WOOD}}, 300.0)
    mesh.extend(building.gable_roof(2 * HALF, BACK - FRONT, DECK + EAVE, RISE, 45.0, ROOF, WOOD, WOOD), (0.0, 0.0, (FRONT + BACK) / 2))
    return mesh, {"kind": "tower", "size": SIZE, "door": (0.0, -d), "walls": (w, d), "rooms": [], "links": [], "windows": [], "blocks": {}}


def equip(plan, models, origin, yaw, name, to_world):
    """Drabina, skrzynia i lampa strażnika na górze, zapasy i pochodnia na dole oraz waypoint przy drabinie."""
    place = dressing.Place(plan, origin, yaw)
    cls, fields = interactive.recipe(LADDER)
    plan.add(cls, to_world(origin, yaw, (0.0, FLOOR, LADDER_Z)), LADDER, yaw % 360, name="WB_TOWER_LADDER", properties=fields)
    box = models.get(CHEST)
    turned = 180.0 if box["stand"] and box["stand"][0][1] > 0 else 0.0  # miejsce użycia skrzyni ma leżeć od strony drabiny
    plan.place = "tower"
    cls, _, fields = interactive.chest("poor", [])
    plan.add(cls, to_world(origin, yaw, (105.0, DECK - box["min"][1], BACK - 55)), CHEST, (yaw + turned) % 360, properties={**fields, "cd_static": True, "cd_dynamic": True})
    plan.place = None
    for visual, x, z in STORES:
        place.model(visual, (x, FLOOR - models.get(visual)["min"][1], z), 12.0 if x < 0 else 0.0, True)
    place.lamp(*dressing.hang(place, dressing.LAMP, (-HALF + POST / 2, BACK - POST, 180.0), DECK, DECK + EAVE, 26.0), reach=700.0)
    place.torch(*dressing.hang(place, dressing.TORCH, (-HALF + POST / 2, FRONT, 180.0), FLOOR, DECK - 18, 40.0))
    outer = plan.waypoint(f"WB_{name}_DOOR_OUT", to_world(origin, yaw, (0.0, 95.0, -SIZE[1] / 2 - 150)))
    foot = plan.waypoint("WB_TOWER", to_world(origin, yaw, (0.0, FLOOR + 95.0, -SIZE[1] / 2 + 60)))
    plan.link(outer, foot)
    plan.report["tower"] = {"position": [round(v) for v in origin], "height": round(DECK), "deck": [round(v, 1) for v in to_world(origin, yaw, (0.0, DECK, (FRONT + BACK) / 2))]}
