"""Nieznane klasy VObów (G-07) razem z kontrolą strat (A-02): trzy przypadki, których nie wolno pomylić.

  1. nieznana klasa z kompletnym blokiem: zapis BIN_SAFE i podgląd są dozwolone, a blok jest w wyniku bez zmian,
  2. prawdziwy błąd odczytu albo utrata danych: odmowa, także wtedy, gdy w tym samym pliku jest nieznana klasa,
  3. nieznane pole znanej klasy: odmowa, bo jego zachowania nie da się dowieść.

  python tests/offline/test_unknown_classes.py <zenbridge-offline>

Pliki tworzy i porównuje tests/offline/zen_archive.py, bez ZenKit i bez kodu ZenBridge.
"""
import hashlib
import json
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_damaged_worlds as td  # noqa: E402
import zen_archive as za  # noqa: E402
from test_damaged_worlds import Backend, check, code  # noqa: E402

MOD = "modCThing:zCVob"
LOSS = ("fields_would_be_lost", "reader_errors_unresolved")


def mod(name, position=(3, 0, 0), cls=MOD, extra=None):
    """Obiekt klasy moda: pola zCVob i własne pola każdego typu, także takie, których silnik nie używa w VObach."""
    return za.vob(name, position, cls, 17, extra or [("modInt", "int", -5), ("modText", "string", "abc \xb3"), ("modRaw", "raw", bytes(range(40))), ("modVec", "vec3", [1, 2, 3]),
                                                     ("modColor", "color", (1, 2, 3, 4)), ("modWord", "word", 700), ("modByte", "byte", 9), ("modReal", "float", 1.25),
                                                     za.Obj("modPart", "modCPart", 3, [("partValue", "int", 11)])])


def extra_field(obj):
    obj.items.append(("modFlags", "int", 77))
    return obj


def renamed_field(obj):
    obj.items[obj.index("showVisual")] = ("showVisuaX", "bool", 1)
    return obj


def world(level_kids=(), roots=(), sections=()):
    return za.world([(za.vob("LEVEL"), [za.vob("CHEST", (10, 0, 5)), *level_kids]), za.vob("FLAG", (-4, 1, 2)), *roots], None, sections)


def units(data, classes=(MOD, "modCPart")):
    """Pola wszystkich obiektów nieznanych klas w kolejności pliku."""
    return [f for f in za.read_fields(data) if f[1] in classes]


def fields_of(data, name):
    """Pola obiektu o tej nazwie, bez liczników; wystarcza do porównania znanych dzieci w nieznanym bloku."""
    out, current = [], []
    for f in za.read_fields(data):
        if f[3] == "pack":
            current = []
        current.append(f)
        if f[3] == "vobName" and f[5][2:] == name.encode():
            out = current
    return [f for f in out if not f[3].startswith("childs")]


def engine_classes(zb, opened, save):
    """Obiekty klas, które zna silnik, a nie zna ZenKit: tworzenie, miejsce w drzewie, wartości, cofanie, usuwanie (A-01)."""
    data = za.write_binsafe(world(level_kids=[mod("OLDMOD")], roots=[mod("LASTMOD", (6, 0, 0))]))
    folder, _, s = opened(data)
    zb.call("begin_edit", session=s)
    ids = {o["name"]: o["id"] for o in zb.call("find_vobs", session=s)["objects"]}
    add = lambda **p: zb.call("add_engine_object", session=s, **p)  # noqa: E731
    original = za.read_fields(data)

    turn = [0.0, 0.0, 1.0, 0.0, 1.0, 0.0, -1.0, 0.0, 0.0]
    echo = add(type="zCZoneReverb", name="ECHO", position=[7, 8, 9], half_extents=[100, 50, 25], rotation=turn, fields={"reverbPreset": 5, "reverbWeight": 0.5})
    values = {f["field"]: f["value"] for f in echo.get("fields", [])}
    check("nowy obiekt silnika: klasa, nazwa, pozycja, pola", echo.get("class") == "zCZoneReverb:zCVob" and echo["name"] == "ECHO" and echo["position"] == [7, 8, 9] and values["reverbPreset"] == 5 and values["reverbWeight"] == 0.5, echo)
    check("nowy obiekt silnika: bryła wokół pozycji", values.get("bbox3DWS") == [-93, -42, -16, 107, 58, 34], values.get("bbox3DWS"))
    kid = add(type="zCTriggerTeleport", name="Żabi skok", position=[1, 1, 1], parent_id=ids["LEVEL"], fields={"triggerTarget": "Łąka", "sfxTeleport": "MFX_TELEPORT_CAST"})
    check("nowy obiekt silnika pod rodzicem", not code(kid), kid)
    plain = zb.call("add_object", session=s, type="zCVob", name="TURNED", position=[0, 0, 0], rotation=turn)
    check("zwykły obiekt o tym samym obrocie (wzorzec)", not code(plain), plain)
    listed = zb.call("unknown_objects", session=s)["objects"]
    check("na liście są stare i nowe", [o["name"] for o in listed if o["block_root"]] == ["OLDMOD", "Żabi skok", "LASTMOD", "ECHO"], [o["name"] for o in listed])

    saved = save(folder, s, "ENGINE.ZEN", during_edit=True)
    check("zapis z nowymi obiektami silnika", not code(saved) and saved["unknown_objects"]["independent_check"]["ok"], saved)
    out = (folder / "ENGINE.ZEN").read_bytes()
    after = za.read_fields(out)
    check("stare nieznane bloki bez zmian", [u for u in units(out)] == units(data))
    raw = {name: {f[3]: f[5] for f in fields_of(out, name)} for name in ("ECHO", "TURNED")}
    check("obrót zapisany tak samo jak w zwykłym obiekcie", raw["ECHO"]["trafoOSToWSRot"][2:] == raw["TURNED"]["dataRaw"][2 + 36:2 + 72] == struct.pack("<9f", *turn), raw)  # dataRaw: bryła, pozycja, obrót
    check("polskie litery w kodowaniu gry", any(f[3] == "triggerTarget" and f[5][2:] == "Łąka".encode("cp1250") for f in after))
    counters = [f[3] for f in after if f[3].startswith("childs")]
    check("numery liczników kolejne", counters == [f"childs{i}" for i in range(len(counters))], counters)
    zb.call("commit_edit", session=s)
    r = zb.call("open_world", path=str(folder / "ENGINE.ZEN"))
    again = zb.call("unknown_objects", session=r["session"])["objects"]
    strip = lambda items: [{k: v for k, v in o.items() if k != "object"} for o in items]  # noqa: E731
    check("po ponownym otwarciu te same obiekty i pola", strip(again) == strip(listed) and zb.call("source_integrity", session=r["session"])["ok"], [o["name"] for o in again])
    zb.call("close_world", session=r["session"])

    # zmiana pola po dodaniu, usunięcie w środku i zmiana po usunięciu: numery obowiązują od ostatniej zmiany listy
    zb.call("begin_edit", session=s)
    number = lambda name: next(o["object"] for o in zb.call("unknown_objects", session=s)["objects"] if o["name"] == name)  # noqa: E731
    zb.call("set_unknown_field", session=s, object=number("ECHO"), field="reverbPreset", value=9)
    gone = zb.call("remove_unknown_object", session=s, object=number("OLDMOD"))
    check("usunięty nieznany obiekt", gone.get("removed", {}).get("name") == "OLDMOD", gone)
    zb.call("set_unknown_field", session=s, object=number("ECHO"), field="innerRangePerc", value=0.25)
    zb.call("set_unknown_field", session=s, object=number("LASTMOD"), field="modInt", value=6)
    now = {o["name"]: {f["field"]: f["value"] for f in o["fields"]} for o in zb.call("unknown_objects", session=s)["objects"]}
    check("zmiany trafiły do właściwych obiektów", "OLDMOD" not in now and now["ECHO"]["reverbPreset"] == 9 and now["ECHO"]["innerRangePerc"] == 0.25 and now["LASTMOD"]["modInt"] == 6, now.get("ECHO"))
    check("zapis po usunięciu", not code(save(folder, s, "REMOVED.ZEN", during_edit=True)))
    names = [f[5][2:] for f in za.read_fields((folder / "REMOVED.ZEN").read_bytes()) if f[3] == "vobName"]
    check("w pliku nie ma usuniętego, reszta jest", b"OLDMOD" not in names and {b"ECHO", b"LASTMOD", b"CHEST", b"FLAG", b"TURNED"} <= set(names), names)
    inner = next((o["object"] for o in listed if not o["block_root"]), None)
    if inner is not None:
        check("część innego obiektu nie jest usuwalna osobno", code(zb.call("remove_unknown_object", session=s, object=next(o["object"] for o in zb.call("unknown_objects", session=s)["objects"] if not o["block_root"]))) == "unknown_object_not_removable")
    for _ in range(4):
        zb.call("undo", session=s)
    check("cofnięcie przywraca listę", zb.call("unknown_objects", session=s)["objects"] == listed)
    for label, params, want in (("nieznany typ", {"type": "zCNope"}, "invalid_params"), ("klasa z add_object", {"type": "zCMover"}, "invalid_params"), ("nieznane pole", {"type": "zCZoneReverb", "fields": {"nope": 1}}, "unknown_field"),
                                ("zły typ pola", {"type": "zCZoneReverb", "fields": {"reverbPreset": "x"}}, "invalid_params"), ("ujemna bryła", {"type": "zCZoneReverb", "half_extents": [-1, 1, 1]}, "invalid_params"),
                                ("rodzic spoza pliku", {"type": "zCZoneReverb", "parent_id": plain["id"]}, "parent_not_in_file")):
        answer = add(**{"position": [0, 0, 0], **params})
        check(f"odmowa: {label}", code(answer) == want and zb.call("unknown_objects", session=s)["objects"] == listed, answer)
    check("plik źródłowy bez zmian", (folder / "SRC.ZEN").read_bytes() == data and za.read_fields((folder / "SRC.ZEN").read_bytes()) == original)

    # świat bez żadnej nieznanej klasy: dodanie, cofnięcie i dodanie z usunięciem nie zostawiają śladu
    folder, _, s = opened(za.write_binsafe(world()))
    zb.call("begin_edit", session=s)
    every = ["zCZoneReverb", "zCZoneReverbDefault", "zCZoneMusic", "zCTriggerTeleport", "zCTouchDamage", "zCTouchAnimate", "zCTouchAnimateSound", "zCMusicControler", "oCMobItemSlot", "oCDummyVobGenerator", "zCVobWaypoint"]
    made = [add(type=t, name=f"E_{t}", position=[n, 0, 0]) for n, t in enumerate(every)]
    check("wszystkie 11 klas w czystym świecie", [m.get("class", "").split(":")[0] for m in made] == every, [m for m in made if code(m)])
    check("zapis czystego świata z 11 klasami", not code(save(folder, s, "ALL.ZEN", during_edit=True)))
    refused = save(folder, s, "ALL_ASCII.ZEN", format="ascii", during_edit=True)
    check("zapis ASCII takiego świata odmówiony", code(refused) == "unknown_classes_would_be_lost", refused)
    for _ in every:
        zb.call("undo", session=s)
    check("po cofnięciu zapis ASCII znowu działa", not code(save(folder, s, "BACK_ASCII.ZEN", format="ascii", during_edit=True)))
    add(type="zCZoneMusic", name="GONE", position=[0, 0, 0])
    zb.call("remove_unknown_object", session=s, object=0)
    saved = save(folder, s, "GONE.ZEN", during_edit=True)
    check("dodany i usunięty obiekt: zapis działa i nie ma po nim śladu", not code(saved) and b"\x04\x00GONE" not in (folder / "GONE.ZEN").read_bytes(), saved)
    check("po usunięciu ostatniego obiektu zapis ASCII znowu działa", not code(save(folder, s, "GONE_ASCII.ZEN", format="ascii", during_edit=True)))
    only_folder, _, only = opened(za.write_binsafe(world(roots=[mod("ONLY")])))
    zb.call("begin_edit", session=only)
    zb.call("remove_unknown_object", session=only, object=0)
    saved = save(only_folder, only, during_edit=True)
    check("usunięty jedyny nieznany obiekt z pliku: zapis działa", not code(saved) and not units((only_folder / "OUT.ZEN").read_bytes()) and saved["verification"]["differences"] == 0, saved)
    for fmt in ("ascii", "binary"):
        path = folder / f"S_{fmt}.ZEN"
        path.write_bytes((za.write_ascii if fmt == "ascii" else za.write_binary)(world()))
        r = zb.call("open_world", path=str(path))
        zb.call("begin_edit", session=r["session"])
        answer = zb.call("add_engine_object", session=r["session"], type="zCZoneMusic", position=[0, 0, 0])
        check(f"świat {fmt}: odmowa z podpowiedzią", code(answer) == "unknown_objects_not_editable", answer)


def main():
    exe = sys.argv[1]
    tmp = Path(tempfile.mkdtemp(prefix="zb-unknown-"))
    zb = Backend(exe)
    number = [0]

    def opened(data):
        number[0] += 1
        folder = tmp / f"case{number[0]}"
        folder.mkdir()
        (folder / "SRC.ZEN").write_bytes(data)
        r = zb.call("open_world", path=str(folder / "SRC.ZEN"))
        return folder, r, r.get("session")

    def save(folder, session, name="OUT.ZEN", **params):
        return zb.call("save_experimental", session=session, output=str(folder / name), enabled=True, **params)

    def leftovers(folder):
        return sorted(p.name for p in folder.iterdir() if p.is_file() and p.name != "SRC.ZEN")

    # ------------------------------------------------ 1. kompletny blok nieznanej klasy
    complete = {
        "korzeń bez dzieci": world(roots=[mod("M1")]),
        "dziecko znanego obiektu": world([mod("M1")]),
        "korzeń ze znanymi dziećmi": world(roots=[(mod("M1"), [za.vob("KID", (1, 1, 1)), za.spot("KID_FP", (2, 2, 2))])]),
        "nieznany w nieznanym": world([(mod("M1"), [(mod("M2"), [za.vob("KID")]), za.vob("KID2")])]),
        "pierwszy korzeń pliku": za.world([mod("M1"), (za.vob("LEVEL"), [za.vob("CHEST")]), za.vob("FLAG")]),
        "kilka bloków w różnych miejscach": world([mod("M1"), mod("M2")], [mod("M3"), za.vob("LAST")]),
        "nieznane pole znanego dziecka wewnątrz bloku": world(roots=[(mod("M1"), [extra_field(za.vob("KID"))])]),
        "pola tylko podstawowe": world([mod("M1", extra=[("x", "int", 1)])]),
    }
    for label, tree in complete.items():
        data = za.write_binsafe(tree)
        want = units(data)
        folder, r, s = opened(data)
        check(f"{label}: otwarty, klasa zgłoszona", bool(s) and "modCThing" in json.dumps(r.get("unknown_classes", zb.call("world_summary", session=s))), r)
        if not s:
            continue
        integrity = zb.call("source_integrity", session=s)
        check(f"{label}: odczyt bez strat, nieznana klasa nadal wymieniona", integrity.get("ok") is True and integrity["unknown_classes"], integrity)
        preview = zb.call("export_preview", session=s, output=str(folder / "PREVIEW.ZEN"))
        check(f"{label}: podgląd zachowuje blok bajt w bajt", not code(preview) and units((folder / "PREVIEW.ZEN").read_bytes()) == want, preview)
        saved = save(folder, s)
        ok = not code(saved)
        check(f"{label}: zapis bez zgody na straty", ok, saved)
        if ok:
            out = (folder / "OUT.ZEN").read_bytes()
            proof = saved["unknown_objects"].get("independent_check", {})
            check(f"{label}: blok w pliku bez zmian (niezależny czytnik)", units(out) == want and proof.get("ok") is True and proof["units"] >= 1, proof)
            check(f"{label}: znane obiekty na miejscu", all(fields_of(out, n) == fields_of(data, n) for n in ("LEVEL", "CHEST", "FLAG", "KID", "KID2", "LAST") if fields_of(data, n) and n not in ("LEVEL", "CHEST", "FLAG", "LAST"))
                  and {n for n in ("LEVEL", "CHEST", "FLAG", "KID", "KID2", "LAST") if fields_of(out, n)} == {n for n in ("LEVEL", "CHEST", "FLAG", "KID", "KID2", "LAST") if fields_of(data, n)})
        # edycja struktury znanych obiektów i drugi obrót przez plik
        zb.call("begin_edit", session=s)
        ids = {o["name"]: o["id"] for o in zb.call("find_vobs", session=s, limit=100)["objects"]}
        zb.call("add_object", session=s, type="zCVob", name="ADDED", position=[7, 7, 7])
        zb.call("move_object", session=s, id=ids["CHEST"], position=[99, 0, 0])
        zb.call("remove_object", session=s, id=ids["FLAG"])
        edited = save(folder, s, "EDITED.ZEN", during_edit=True)
        ok = not code(edited)
        check(f"{label}: zapis po dodaniu, przesunięciu i usunięciu znanych obiektów", ok, edited)
        if ok:
            out = (folder / "EDITED.ZEN").read_bytes()
            check(f"{label}: po edycji blok bez zmian, a edycja jest w pliku", units(out) == want and fields_of(out, "ADDED") and not fields_of(out, "FLAG"), (len(units(out)), len(want)))
            again = zb.call("open_world", path=str(folder / "EDITED.ZEN"))
            second = save(folder, again["session"], "SECOND.ZEN")
            check(f"{label}: drugi zapis z zapisanego pliku też zachowuje blok", not code(second) and units((folder / "SECOND.ZEN").read_bytes()) == want, second)
            zb.call("close_world", session=again["session"])
        zb.call("rollback_edit", session=s)
        for fmt in ("ascii", "binary"):  # w tych formatach bloku nie da się zachować i sprawdzić
            check(f"{label}: zapis {fmt} odmówiony właściwym kodem", code(save(folder, s, f"NO_{fmt}.ZEN", format=fmt)) == "unknown_classes_would_be_lost")
        check(f"{label}: źródło bez zmian", (folder / "SRC.ZEN").read_bytes() == data)
        zb.call("close_world", session=s)

    # źródło w formacie, z którego bloku nie umiemy przenieść
    for fmt in ("ascii", "binary"):
        folder, r, s = opened(za.WRITERS[fmt](complete["dziecko znanego obiektu"]))
        refused = save(folder, s)
        check(f"źródło {fmt}: odmowa właściwym kodem", code(refused) == "unknown_classes_would_be_lost", refused)
        check(f"źródło {fmt}: podgląd odmówiony", code(zb.call("export_preview", session=s, output=str(folder / "P.ZEN"))) == "unknown_classes_would_be_lost")
        lossy = save(folder, s, allow_class_loss=True)
        check(f"źródło {fmt}: świadoma zgoda działa i jest zapisana w wyniku", not code(lossy) and lossy["unknown_objects"]["lost"] is True, lossy)
        zb.call("close_world", session=s)

    # usunięcie rodzica nieznanego obiektu
    folder, r, s = opened(za.write_binsafe(complete["dziecko znanego obiektu"]))
    zb.call("begin_edit", session=s)
    level = next(o["id"] for o in zb.call("find_vobs", session=s, limit=100)["objects"] if o["name"] == "LEVEL")
    zb.call("remove_object", session=s, id=level, recursive=True)
    refused = save(folder, s, during_edit=True)
    check("usunięty rodzic: odmowa z właściwym kodem i powodem", code(refused) == "unknown_classes_would_be_lost" and refused["error"]["details"]["details"]["reason"] == "unit_parent_removed", refused)
    check("usunięty rodzic: brak plików", not leftovers(folder), leftovers(folder))
    zb.call("undo", session=s)
    check("cofnięcie usunięcia odblokowuje zapis", not code(save(folder, s, during_edit=True)))
    zb.call("close_world", session=s)

    # ------------------------------------------------ edycja pól nieznanej klasy
    tree = world([(mod("M1", (3, 4, 5)), [mod("M2", (6, 0, 0))])], [mod("M3")])
    data = za.write_binsafe(tree)
    folder, r, s = opened(data)
    zb.call("begin_edit", session=s)
    listed = zb.call("unknown_objects", session=s)["objects"]
    things = [o for o in listed if o["class"] == MOD]
    check("lista: obiekty, nazwy, pozycje i zagnieżdżenie", [(o["name"], o["position"], o["block_root"]) for o in things] == [("M1", [3, 4, 5], True), ("M2", [6, 0, 0], False), ("M3", [3, 0, 0], True)], things)
    values = {f["field"]: f["value"] for f in things[0]["fields"]}
    check("lista: wartości każdego typu", values["modInt"] == -5 and values["modText"] == "abc ł" and values["modRaw"] == bytes(range(40)).hex() and values["modVec"] == [1, 2, 3] and values["modColor"] == [1, 2, 3, 4]
          and values["modWord"] == 700 and values["modByte"] == 9 and values["modReal"] == 1.25, values)
    first = things[0]["object"]

    def put(field, value, obj=first, **k):
        return zb.call("set_unknown_field", session=s, object=obj, field=field, value=value, **k)
    changes = {"modInt": 123456, "modText": "dużo dłuższy tekst niż przedtem", "modRaw": bytes(range(40, 80)).hex(), "modVec": [9, 8.5, 7], "modColor": [250, 0, 10, 255], "modWord": 65535, "modByte": 0, "modReal": -0.5, "showVisual": False}
    for field, value in changes.items():
        check(f"zmiana pola {field}", not code(put(field, value)))
    check("przesunięcie", not code(put("position", [103, 4, 5])))
    for label, params in {"zły typ": ("modInt", "x"), "liczba poza zakresem": ("modByte", 256), "ułamek w liczbie całkowitej": ("modInt", 1.5), "raw innej długości": ("modRaw", "00"), "raw spoza szesnastek": ("modRaw", "zz" * 40),
                          "wektor za krótki": ("modVec", [1, 2]), "nieznane pole": ("nope", 1), "znak spoza Windows-1250": ("modText", "漢"), "licznik dzieci": ("childs1", 0), "pozycja nieskończona": ("position", [1e30, 0, 0])}.items():
        check(f"odmowa: {label}", code(put(*params)) in ("invalid_params", "unknown_field"), put(*params))
    check("odmowa: zły numer obiektu", code(put("modInt", 1, obj=99)) == "unknown_object")
    saved = save(folder, s, "EDIT.ZEN", during_edit=True)
    check("zapis po edycji nieznanych pól", not code(saved) and saved["unknown_objects"]["independent_check"]["ok"], saved)
    before, after = units(data), units((folder / "EDIT.ZEN").read_bytes())
    differ = {i: (a[3], b[5]) for i, (a, b) in enumerate(zip(before, after)) if a[:5] != b[:5] or a[5] != b[5]}
    check("w pliku zmieniły się tylko wskazane pola", len(before) == len(after) and sorted(f for f, _ in differ.values()) == sorted([*changes, "trafoOSToWSPos", "bbox3DWS"]), differ)
    got = {f: v for f, v in differ.values()}
    check("wartości w pliku (niezależny czytnik)", got.get("modText", b"")[2:] == "dużo dłuższy tekst niż przedtem".encode("cp1250") and got.get("modInt") == struct.pack("<i", 123456)
          and got.get("trafoOSToWSPos") == struct.pack("<3f", 103, 4, 5) and got.get("bbox3DWS", b"")[2:] == struct.pack("<6f", 102, 3, 4, 104, 5, 6), got)
    again = zb.call("open_world", path=str(folder / "EDIT.ZEN"))
    reread = zb.call("unknown_objects", session=again["session"])["objects"][first]
    check("po ponownym otwarciu", {f["field"]: f["value"] for f in reread["fields"]}["modText"] == changes["modText"] and reread["position"] == [103, 4, 5], reread)
    zb.call("close_world", session=again["session"])
    preview = zb.call("export_preview", session=s, output=str(folder / "PE.ZEN"))
    check("podgląd zawiera zmienione pola", not code(preview) and units((folder / "PE.ZEN").read_bytes()) == after, preview)
    for _ in range(len(changes) + 1):
        zb.call("undo", session=s)
    save(folder, s, "BACK.ZEN", during_edit=True)
    check("cofnięcie przywraca blok bajt w bajt", units((folder / "BACK.ZEN").read_bytes()) == before)
    zb.call("redo", session=s)
    save(folder, s, "REDO.ZEN", during_edit=True)
    check("ponowienie jednej zmiany", sum(a != b for a, b in zip(before, units((folder / "REDO.ZEN").read_bytes()))) == 1)
    check("edycja nie rusza pliku źródłowego ani nie zostawia plików", (folder / "SRC.ZEN").read_bytes() == data and not [n for n in leftovers(folder) if ".unknown" in n or "zbtmp" in n], leftovers(folder))
    zb.call("close_world", session=s)

    # ------------------------------------------- 2. i 3. prawdziwe straty obok nieznanej klasy
    def refused(label, data, mention=None, codes=LOSS):
        folder, r, s = opened(data)
        digest = hashlib.sha256(data).hexdigest()
        if not s:
            check(f"{label}: otwarcie odmówione z kodem", code(r) in ("world_parse_failed", "source_audit_failed"), r)
        else:
            answers = {"podgląd": zb.call("export_preview", session=s, output=str(folder / "P.ZEN")), "zapis": save(folder, s)}
            # zgoda na utratę nieznanych klas nie może objąć innych strat
            answers["zapis z allow_class_loss"] = save(folder, s, "L.ZEN", allow_class_loss=True)
            for what, a in answers.items():
                check(f"{label}: {what} odmówiony", code(a) in codes, a)
            if mention:
                check(f"{label}: błąd nazywa stratę", mention in json.dumps(answers["zapis"], ensure_ascii=False), answers["zapis"])
            zb.call("close_world", session=s)
        check(f"{label}: źródło bez zmian, brak plików", hashlib.sha256((folder / "SRC.ZEN").read_bytes()).hexdigest() == digest and not leftovers(folder), leftovers(folder))

    for place, build in (("korzeń", lambda o: world(roots=[mod("M1"), o])), ("rodzeństwo", lambda o: world([mod("M1"), o]))):
        for fmt in ("binsafe", "ascii"):
            writer = za.WRITERS[fmt]
            refused(f"{fmt}, {place}: nieznane pole znanej klasy obok nieznanej klasy", writer(build(extra_field(za.vob("X")))), "modFlags")
            refused(f"{fmt}, {place}: pole o innej nazwie obok nieznanej klasy", writer(build(renamed_field(za.vob("X")))), "showVisuaX")
        refused(f"binary, {place}: nieznane pole znanej klasy obok nieznanej klasy", za.write_binary(build(extra_field(za.vob("X")))), "zCVob", LOSS + ("unknown_classes_would_be_lost",))
    section = za.Obj("ModSection", items=[("modValue", "int", 5)])
    refused("nieznana sekcja świata obok nieznanej klasy", za.write_binsafe(world([mod("M1")], sections=[section])), "ModSection")

    # odwołanie donikąd w miejscu korzenia: ZenKit zgłasza ten sam komunikat, co dla korzenia nieznanej klasy
    dangling = za.Obj("%", "\xa7", 0)
    for fmt in ("binsafe", "ascii", "binary"):
        refused(f"{fmt}: korzeń zamieniony na odwołanie donikąd obok nieznanej klasy", za.WRITERS[fmt](world(roots=[mod("M1"), dangling])), "Unresolved reference" if fmt == "binary" else None)

    # uszkodzony sam blok nieznanej klasy
    good = za.write_binsafe(world([mod("M1")], [za.vob("END")]))
    start = good.index(b"[% " + MOD.encode())
    text = good.index(b"abc \xb3", start)
    damaged = {
        "za długi tekst w bloku": (text - 2, struct.pack("<H", 60000)),
        "nieznany typ wartości w bloku": (text - 3, b"\x6f"),
        "wpis spoza tabeli kluczy w bloku": (text - 7, struct.pack("<I", 5000)),
        "uszkodzony znacznik obiektu bloku": (start, b"("),
        "brak zamknięcia obiektu bloku": (good.index(b"[]", text), b"[["),
    }
    for label, (offset, value) in damaged.items():
        data = bytearray(good)
        data[offset:offset + len(value)] = value
        refused(label, bytes(data), codes=LOSS + ("unknown_classes_would_be_lost",))
    for part in (0.5, 0.8):
        refused(f"plik ucięty do {int(part * 100)}% z nieznaną klasą", good[:int(len(good) * part)])
    # licznik dzieci rodzica, który nie zgadza się z zawartością
    fields = [f for f in za.read_fields(good) if f[3] == "childs1"]
    raw = struct.pack("<i", 2)
    assert fields[0][5] == raw
    level_counter = next(p for p in range(len(good)) if good[p] == 0x12 and good[p + 5] == 2 and good[p + 6:p + 10] == raw and good[p - 2:p] == b"[]" and p > good.index(b"LEVEL"))
    for value in (1, 3):
        data = bytearray(good)
        data[level_counter + 6:level_counter + 10] = struct.pack("<i", value)
        refused(f"licznik dzieci {value} zamiast 2 przy nieznanej klasie", bytes(data), codes=LOSS + ("unknown_classes_would_be_lost",))

    # ------------------------------------------------ 5. klasy silnika nieznane ZenKit
    engine_classes(zb, opened, save)

    zb.close()
    td.save_results("app-unknown-classes")
    print(f"{'FAILED' if td.failures else 'PASSED'}: {td.checks - len(td.failures)}/{td.checks}")
    return 1 if td.failures else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
