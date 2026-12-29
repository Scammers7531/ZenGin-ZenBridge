"""Surowe wartości świata po zapisie (zgłoszenie z testu RC1 na modzie GO3, 2026-12-29).

  python tests/offline/test_raw_values.py <zenbridge-offline>

RC1 odmawiał zapisu, bo zmieniał dwie wartości, których nikt nie edytował:
- visualCamAlign -1 -> 255: silnik trzyma to pole na dwóch bitach ze znakiem i sam zapisuje -2 (FULL) oraz -1, a program czytał je do 8 bitów;
- wersja korzenia oCWorld 36865 -> 64513: program jej nie zapamiętywał; tak samo ginęła wersja 0 każdego obiektu.
Pliki tworzy i czyta zen_archive.py, niezależnie od ZenKit. Kontrola integralności zostaje nietknięta: próby negatywne sprawdzają, że nadal
zatrzymuje prawdziwą utratę danych.
"""
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zen_archive as za  # noqa: E402
from test_damaged_worlds import Backend, check, code, failures, save_results  # noqa: E402

CAMERA = (-2, -1, 0, 1, 2, 3)
VERSIONS = (64513, 36865, 1, 0)


def with_field(obj, key, value):
    i = obj.index(key)
    obj.items[i] = (key, obj.items[i][1], value)
    return obj


def world(version=36865, camera=CAMERA, wave=(0, 1, 2)):
    objects = [with_field(za.vob(f"CAM{n}", (n, 0, 0)), "visualCamAlign", value) for n, value in enumerate(camera)]
    objects += [with_field(za.vob(f"WAVE{n}", (n, 5, 0)), "visualAniMode", value) for n, value in enumerate(wave)]
    objects.append(za.vob("OLD_VERSION", (0, 9, 0), version=0))
    root = za.world([(objects[0], objects[1:3]), *objects[3:]])
    root.version = version
    return root


def versions(data):
    """[(nazwa, klasa, wersja)] wszystkich obiektów, prosto z bajtów pliku. Puste znaczniki (klasa %) istnieją tylko w postaci niespakowanej."""
    return [(a.decode("latin-1"), b.decode("latin-1"), int(v)) for a, b, v, _ in re.findall(rb"\[([^\s\[\]]+) ([^\s\[\]]+) (\d+) (\d+)\]", data) if b != b"%"]


def raw(value):
    """Wartość enum jako liczba ze znakiem: ASCII podaje tekst, BIN_SAFE cztery bajty."""
    return int(value) if isinstance(value, str) else int.from_bytes(value, "little", signed=True)


def camera_of(data):
    """{nazwa obiektu: visualCamAlign}: surowa liczba albo, w obiekcie spakowanym, ("bity", 0..3) z dataRaw."""
    out, name, packed = {}, None, None
    for _, _, _, key, _, value in za.read_fields(data):
        if key == "pack":
            name, packed = None, None
        elif key == "dataRaw":  # bryła 24 bajty, pozycja 12, obrót 36, potem bajt flag z polem na bitach 1-2
            packed = ("bity", (bytes.fromhex(value) if isinstance(value, str) else value[2:])[72] >> 1 & 3)
        elif key == "vobName":
            name = value if isinstance(value, str) else value[2:].decode("latin-1")
            if packed:
                out[name] = packed
        elif key == "visualCamAlign":
            out[name] = raw(value)
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # w CI na Windows domyślna strona kodowa nie ma polskich liter
    zb, tmp = Backend(sys.argv[1]), Path(tempfile.mkdtemp(prefix="zb-raw-"))
    number = [0]

    def store(data):
        number[0] += 1
        folder = tmp / f"case{number[0]}"
        folder.mkdir()
        (folder / "SRC.ZEN").write_bytes(data)
        opened = zb.call("open_world", path=str(folder / "SRC.ZEN"))
        return folder, opened.get("session"), opened

    def save(folder, session, name, fmt):
        out = folder / name
        reply = zb.call("save_experimental", session=session, output=str(out), enabled=True, format=fmt)
        return reply, out.read_bytes() if out.is_file() else None

    # --- niezmieniony świat wraca bez jednej różnicy: pola, kolejność, wersje
    for fmt in ("ascii", "binsafe"):
        for version in VERSIONS:
            label = f"{fmt}, wersja korzenia {version}"
            data = za.WRITERS[fmt](world(version))
            folder, session, opened = store(data)
            check(f"{label}: otwarty", bool(session), opened)
            integrity = zb.call("source_integrity", session=session)
            check(f"{label}: odczyt bez strat", integrity.get("ok") is True, integrity)
            reply, saved = save(folder, session, "OUT.ZEN", fmt)
            check(f"{label}: zapis bez zgody na straty", not code(reply) and saved is not None, reply)
            if saved is None:
                continue
            if fmt == "ascii":
                check(f"{label}: te same surowe pola", za.read_fields(saved) == za.read_fields(data),
                      next(((a, b) for a, b in zip(za.read_fields(data), za.read_fields(saved)) if a != b), "liczba pól"))
            else:  # program zapisuje BIN_SAFE w postaci spakowanej, jak silnik
                got = camera_of(saved)
                check(f"{label}: te same dwa bity visualCamAlign", [got.get(f"CAM{n}") for n in range(len(CAMERA))] == [("bity", v & 3) for v in CAMERA], got)
            check(f"{label}: te same wersje obiektów", versions(saved) == versions(data), [p for p in zip(versions(data), versions(saved)) if p[0] != p[1]][:3])
            again = zb.call("open_world", path=str(folder / "OUT.ZEN"))
            reply, second = save(folder, again["session"], "OUT2.ZEN", fmt)
            check(f"{label}: drugi zapis taki sam", second is not None and za.read_fields(second) == za.read_fields(saved) and versions(second) == versions(saved), reply)
            zb.call("close_world", session=again["session"])
            zb.call("close_world", session=session)

    # --- zmiana formatu: silnik bierze dwa najniższe bity, więc muszą się zgadzać
    for source, target in (("ascii", "binsafe"), ("binsafe", "ascii")):
        folder, session, _ = store(za.WRITERS[source](world()))
        reply, saved = save(folder, session, "OUT.ZEN", target)
        check(f"{source} -> {target}: zapis", saved is not None, reply)
        if saved is not None:
            got = camera_of(saved)
            bits = [v[1] if isinstance(v, tuple) else v & 3 for v in (got[f"CAM{n}"] for n in range(len(CAMERA)) if f"CAM{n}" in got)]
            check(f"{source} -> {target}: te same dwa bity visualCamAlign", bits == [v & 3 for v in CAMERA], (got, CAMERA))
            check(f"{source} -> {target}: wersja korzenia", versions(saved)[0][2] == 36865, versions(saved)[0])
            again = zb.call("open_world", path=str(folder / "OUT.ZEN"))
            check(f"{source} -> {target}: zapisany plik otwiera się bez strat", zb.call("source_integrity", session=again["session"]).get("ok") is True)
            zb.call("close_world", session=again["session"])
        zb.call("close_world", session=session)

    # --- edycja, undo i redo nie ruszają cudzych wartości
    data = za.WRITERS["ascii"](world())
    folder, session, _ = store(data)
    zb.call("begin_edit", session=session)
    added = zb.call("add_object", session=session, type="zCVob", name="NEW", position=[1, 2, 3])
    check("edycja: obiekt dodany", not code(added), added)
    zb.call("undo", session=session)
    zb.call("redo", session=session)
    zb.call("commit_edit", session=session)
    reply, saved = save(folder, session, "OUT.ZEN", "ascii")
    check("edycja: zapis", saved is not None, reply)
    if saved is not None:
        check("edycja: nowy obiekt jest w pliku", "NEW" in camera_of(saved) and len(camera_of(data)) > len(CAMERA), camera_of(saved))
        check("edycja: wartości sąsiadów i wersja bez zmian", {k: v for k, v in camera_of(saved).items() if k != "NEW"} == camera_of(data) and versions(saved)[0][2] == 36865, camera_of(saved))
    one = zb.call("find_vobs", session=session, name_contains="CAM1", limit=5)["objects"][0]["id"]
    value = zb.call("get_object", session=session, id=one)["properties"]["sprite_camera_facing_mode"]
    check("API podaje wartość ze znakiem, a nie 255 ani 4294967295", value == -1, value)
    zb.call("close_world", session=session)

    # --- próby negatywne: prawdziwa strata nadal zatrzymuje zapis w każdym formacie i nie zostawia pliku
    def lossy(label, change, mention):
        for fmt in ("ascii", "binsafe"):
            root = world()
            change(root)
            folder, session, opened = store(za.WRITERS[fmt](root))
            check(f"strata, {fmt}, {label}: otwarty", bool(session), opened)
            if not session:
                continue
            integrity = zb.call("source_integrity", session=session)
            check(f"strata, {fmt}, {label}: wykryta", integrity.get("ok") is False and mention in json.dumps(integrity), integrity)
            for target in ("ascii", "binsafe"):
                reply, saved = save(folder, session, f"OUT_{target}.ZEN", target)
                check(f"strata, {fmt}, {label}: zapis {target} odmówiony, bez pliku", code(reply) == "fields_would_be_lost" and saved is None, reply)
                reply = zb.call("save_experimental", session=session, output=str(folder / f"X_{target}.ZEN"), enabled=True, format=target, allow_class_loss=True)
                check(f"strata, {fmt}, {label}: allow_class_loss jej nie przepuszcza", bool(code(reply)) and not (folder / f"X_{target}.ZEN").exists(), reply)
            zb.call("close_world", session=session)
    lossy("dynShadow poza zakresem pola", lambda r: with_field(r.find("zCVob"), "dynShadow", 300), "dynShadow")
    # visualAniMode ma w ASCII pełną liczbę, a w BIN_SAFE dwa bity: wartości spoza nich nie wolno po cichu obciąć przy zmianie formatu
    root = world(wave=(0, 300))
    folder, session, _ = store(za.WRITERS["ascii"](root))
    reply, saved = save(folder, session, "OUT_ascii.ZEN", "ascii")
    check("visualAniMode 300: ASCII zachowuje pełną wartość", saved is not None and any(f[3] == "visualAniMode" and raw(f[5]) == 300 for f in za.read_fields(saved)), reply)
    reply, saved = save(folder, session, "OUT_binsafe.ZEN", "binsafe")
    check("visualAniMode 300: zapis BIN_SAFE odmówiony, bez pliku", bool(code(reply)) and saved is None, reply)
    zb.call("close_world", session=session)
    # Dwie nazwy z tym samym numerem: ZenKit czyta taki plik bez błędu, więc wykryć go musi drugi czytnik, przy zapisie i przy otwieraniu
    data = bytearray(za.WRITERS["binsafe"](world()))
    table = struct.unpack_from("<I", data, data.index(b"\nEND\n") + 5 + 8)[0]
    second = table + 4 + 8 + struct.unpack_from("<H", data, table + 4)[0]
    folder = Path(tempfile.mkdtemp(prefix="zb-names-"))
    (folder / "GOOD.ZEN").write_bytes(data)
    struct.pack_into("<H", data, second + 2, struct.unpack_from("<H", data, table + 6)[0])
    (folder / "BAD.ZEN").write_bytes(data)
    codes = {name: subprocess.run([sys.argv[1], "--fingerprint", str(folder / name)], capture_output=True).returncode for name in ("GOOD.ZEN", "BAD.ZEN")}
    check("powtórzony numer nazwy: weryfikacja zapisu go odrzuca", codes == {"GOOD.ZEN": 0, "BAD.ZEN": 2}, codes)
    check("powtórzony numer nazwy: plik się nie otwiera", code(zb.call("open_world", path=str(folder / "BAD.ZEN"))) == "world_parse_failed")
    shutil.rmtree(folder, ignore_errors=True)
    lossy("nieznane pole", lambda r: r.find("zCVob").items.append(("modValue", "int", 7)), "modValue")

    zb.close()
    save_results("offline-raw-values")
    print(f"{'FAILED' if failures else 'PASSED'}: {number[0]} światów, błędy: {failures[:10]}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
