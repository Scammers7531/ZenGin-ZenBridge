"""Obiekty, z których gracz i NPC naprawdę korzystają: model, klasa silnika i pola takie jak w oryginalnych światach.

Pomiar w NEWWORLD, OLDWORLD i ADDONWORLD (E32): ten sam model ma tam prawie zawsze tę samą klasę, funkcję i wymagany przedmiot. Zła klasa albo brak
pola daje atrapę: obiekt widać, ale postać go nie użyje. Dlatego generator bierze te pola stąd, a nie dobiera ich sam.
"""

BED = {"on_state_change_function": "SLEEPABIT", "mob_name": "MOBNAME_BED"}
CHEST = {"mob_name": "MOBNAME_CHEST"}

# model -> (klasa, pola). "item" to przedmiot, który postać musi mieć przy sobie.
RECIPES = {
    **{v: ("oCMobDoor", BED) for v in ("BEDHIGH_NW_NORMAL_01.ASC", "BEDHIGH_NW_MASTER_01.ASC", "BEDHIGH_NW_EDEL_01.ASC", "BEDHIGH_2_OC.ASC", "BEDHIGH_PC.ASC")},
    **{v: ("oCMobInter", {"mob_name": "MOBNAME_CHAIR"}) for v in ("CHAIR_NW_NORMAL_01.ASC", "CHAIR_NW_EDEL_01.ASC", "CHAIR_1_OC.ASC")},
    **{v: ("oCMobInter", {"mob_name": "MOBNAME_BENCH"}) for v in ("BENCH_NW_CITY_01.ASC", "BENCH_NW_CITY_02.ASC", "BENCH_NW_OW_01.ASC", "BENCH_1_OC.ASC", "BENCH_3_OC.ASC")},
    "THRONE_NW_CITY_01.ASC": ("oCMobInter", {"mob_name": "MOBNAME_ARMCHAIR"}),
    "THRONE_BIG.ASC": ("oCMobInter", {"mob_name": "MOBNAME_THRONE"}),
    "STOVE_NW_CITY_01.ASC": ("oCMobInter", {"mob_name": "MOBNAME_STOVE", "item": "ITFOMUTTONRAW"}),
    "PAN_OC.MDS": ("oCMobInter", {"mob_name": "MOBNAME_PAN", "item": "ITFOMUTTONRAW"}),
    "CAULDRON_OC.ASC": ("oCMobInter", {"mob_name": "MOBNAME_CAULDRON", "item": "ITMI_SCOOP"}),
    "BSFIRE_OC.MDS": ("oCMobInter", {"mob_name": "MOBNAME_FORGE", "item": "ITMISWORDRAW"}),
    "BSANVIL_OC.MDS": ("oCMobInter", {"mob_name": "MOBNAME_ANVIL", "item": "ITMISWORDRAWHOT", "on_state_change_function": "SMITHWEAPON"}),
    "BSCOOL_OC.MDS": ("oCMobInter", {"mob_name": "MOBNAME_BUCKET", "item": "ITMISWORDBLADEHOT"}),
    "BSSHARP_OC.MDS": ("oCMobInter", {"mob_name": "MOBNAME_GRINDSTONE", "item": "ITMISWORDBLADE"}),
    "LAB_PSI.ASC": ("oCMobInter", {"mob_name": "MOBNAME_LAB", "item": "ITMI_FLASK", "on_state_change_function": "POTIONALCHEMY"}),
    "RMAKER_1.MDS": ("oCMobInter", {"mob_name": "MOBNAME_RUNEMAKER", "item": "ITMI_RUNEBLANK", "on_state_change_function": "MAKERUNE"}),
    "BAUMSAEGE_1.ASC": ("oCMobInter", {"mob_name": "MOBNAME_SAW", "item": "ITMI_SAW"}),
    "HERB_NW_MISC_01.ASC": ("oCMobInter", {"mob_name": "MOBNAME_WINEMAKER", "item": "ITMI_STOMPER"}),
    "REPAIR_PLANK.ASC": ("oCMobInter", {"item": "ITMI_HAMMER"}),
    "SMOKE_WATERPIPE.MDS": ("oCMobInter", {"mob_name": "MOBNAME_WATERPIPE"}),
    "INNOS_NW_MISC_01.ASC": ("oCMobInter", {"mob_name": "MOBNAME_INNOS", "on_state_change_function": "PRAYSHRINE"}),
    "ORE_GROUND.ASC": ("oCMobInter", {"mob_name": "MOBNAME_ORE", "item": "ITMW_2H_AXE_L_01"}),
    "TREASURE_ADDON_01.ASC": ("oCMobInter", {"item": "ITMW_2H_AXE_L_01", "on_state_change_function": "B_SCGETTREASURE"}),
    **{v: ("oCMobDoor", {"mob_name": "MOBNAME_DOOR"}) for v in ("DOOR_NW_POOR_01.MDS", "DOOR_NW_NORMAL_01.MDS", "DOOR_NW_RICH_01.MDS", "DOOR_WOODEN.MDS")},
    **{f"LADDER_{n}.ASC": ("oCMobLadder", {}) for n in range(2, 11)},  # podest na wysokości 100 * n; zob. tower.py
    "LEVER_1_OC.MDS": ("oCMobSwitch", {"mob_name": "MOBNAME_SWITCH", "rewind": True}),
    "TOUCHPLATE_STONE.MDS": ("oCMobSwitch", {"mob_name": "MOBNAME_SECRETSWITCH"}),
    "VWHEEL_1_OC.MDS": ("oCMobWheel", {"mob_name": "MOBNAME_WHEEL"}),
}
# skrzynia: (model otwarty, model z zamkiem); kłódkę widać na modelu, więc zamknięta skrzynia musi mieć drugi
CHESTS = {
    "poor": ("CHESTSMALL_NW_POOR_OPEN.MDS", "CHESTSMALL_NW_POOR_LOCKED.MDS"), "normal": ("CHESTBIG_NW_NORMAL_OPEN.MDS", "CHESTBIG_NW_NORMAL_LOCKED.MDS"),
    "rich": ("CHESTBIG_NW_RICH_OPEN.MDS", "CHESTBIG_NW_RICH_LOCKED.MDS"), "small": ("CHESTSMALL_OCCHESTSMALL.MDS", "CHESTSMALL_OCCHESTSMALLLOCKED.MDS"),
    "medium": ("CHESTBIG_OCCHESTMEDIUM.MDS", "CHESTBIG_OCCHESTMEDIUMLOCKED.MDS"), "large": ("CHESTBIG_OCCHESTLARGE.MDS", "CHESTBIG_OCCHESTLARGELOCKED.MDS"),
}


def recipe(visual):
    """(klasa, pola) dla modelu albo KeyError, żeby nieznany model nie trafił do świata jako atrapa."""
    cls, fields = RECIPES[visual.upper()]
    return cls, dict(fields)


def chest(kind, contents, combination="", key=""):
    """Skrzynia: contents to [(instancja, liczba)]; combination z liter L i R otwiera się wytrychem, key to instancja klucza ze skryptów gry."""
    if any(c not in "LR" for c in combination):
        raise ValueError("kombinacja zamka składa się z liter L i R")
    locked = bool(combination or key)
    text = ",".join(name if amount == 1 else f"{name}:{amount}" for name, amount in contents)
    fields = {**CHEST, "contents": text}
    if locked:
        fields.update({"locked": True, **({"pick_string": combination} if combination else {}), **({"key": key} if key else {})})
    return "oCMobContainer", CHESTS[kind][locked], fields
