"""Uszkodzone i niepełnie odczytane światy (audyt A-02): żadna strata nie może przejść po cichu.

  python tests/offline/test_damaged_worlds.py <zenbridge-offline> <świat BIN_SAFE z siatką>

Pliki tworzy i sprawdza tests/offline/zen_archive.py, niezależnie od ZenKit. Dla każdego uszkodzenia: albo otwarcie jest odmówione,
albo odmówione są zapis i podgląd; błąd nazywa straty; plik źródłowy się nie zmienia; nie zostają pliki wynikowe ani tymczasowe.
"""
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zen_archive as za  # noqa: E402

failures, checks, results = [], 0, []


def check(name, passed, detail=""):
    global checks
    checks += 1
    results.append({"name": name, "passed": bool(passed), "detail": "" if passed else str(detail)[:600]})
    if not passed:
        failures.append(name)
    print(f"{'PASS' if passed else 'FAIL'}  {name}  {detail if not passed else ''}"[:1200])


def save_results(folder):
    """Wynik obok wyników scenariuszy (build/<folder>/<znacznik>/result.json), skąd czyta go scripts/app/command_coverage.py."""
    import time
    out = Path(__file__).resolve().parents[2] / "build" / folder / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps({"passed": not failures, "checks": results}, ensure_ascii=False, indent=1), encoding="utf-8")


class Backend:
    def __init__(self, exe):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")

    def call(self, command, **params):
        self.p.stdin.write(json.dumps({"command": command, "params": params}) + "\n")
        self.p.stdin.flush()
        r = json.loads(self.p.stdout.readline())
        return r["result"] if r["ok"] else {"error": r["error"]}

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=60)


def code(r):
    return r.get("error", {}).get("code") if isinstance(r, dict) else None


def base_world(mesh):
    return za.world([(za.vob("LEVEL"), [za.vob("CHEST", (10, 0, 5)), za.spot("FP_ROAM", (5, 0, 0))]), za.vob("FLAG", (-4, 1, 2))], mesh)


def main():
    exe, fixture = sys.argv[1], Path(sys.argv[2])
    mesh = za.mesh_section(fixture.read_bytes())
    tmp = Path(tempfile.mkdtemp(prefix="zb-damaged-"))
    zb = Backend(exe)
    number = [0]

    def attempt(data):
        """Otwiera plik i próbuje podglądu oraz zapisu; zwraca wyniki i stan katalogu."""
        number[0] += 1
        folder = tmp / f"case{number[0]}"
        folder.mkdir()
        src = folder / "SRC.ZEN"
        src.write_bytes(data)
        before = hashlib.sha256(data).hexdigest()
        opened = zb.call("open_world", path=str(src))
        out = {"src": src, "folder": folder, "opened": opened, "session": opened.get("session")}
        if out["session"]:
            out["preview"] = zb.call("export_preview", session=out["session"], output=str(folder / "PREVIEW.ZEN"))
            for fmt in ("binsafe", "ascii", "binary"):
                out[fmt] = zb.call("save_experimental", session=out["session"], output=str(folder / f"OUT_{fmt}.ZEN"), enabled=True, format=fmt)
        out["source_same"] = hashlib.sha256(src.read_bytes()).hexdigest() == before
        out["files"] = sorted(p.name for p in folder.rglob("*") if p.is_file() and p.name != "SRC.ZEN" and "zenbridge_backups" not in p.parts)
        return out

    def expect_refusal(name, data, mention=None, codes=("fields_would_be_lost", "reader_errors_unresolved"), keep=False):
        r = attempt(data)
        if not r["session"]:
            check(f"{name}: otwarcie odmówione z kodem", code(r["opened"]) in ("world_parse_failed", "source_audit_failed"), r["opened"])
        else:
            for what in ("preview", "binsafe", "ascii", "binary"):
                check(f"{name}: {what} odmówiony", code(r[what]) in codes, r[what])
            if mention:
                text = json.dumps(r["binsafe"], ensure_ascii=False)
                check(f"{name}: błąd nazywa stratę ({mention})", mention in text, text)
        check(f"{name}: źródło bez zmian, brak plików wynikowych", r["source_same"] and not r["files"], r["files"])
        if r["session"] and not keep:
            zb.call("close_world", session=r["session"])
        return r

    # --- kontrola pozytywna: nieuszkodzone światy zapisują się, a niezależny czytnik widzi te same pola
    for fmt, writer in za.WRITERS.items():
        for label, section in (("bez siatki", None), ("z siatką", mesh)):
            data = writer(base_world(section))
            r = attempt(data)
            check(f"zdrowy {fmt} {label}: otwarty", bool(r["session"]), r["opened"])
            if not r["session"]:
                continue
            integrity = zb.call("source_integrity", session=r["session"])
            check(f"zdrowy {fmt} {label}: bez strat", integrity.get("ok") is True, integrity)
            check(f"zdrowy {fmt} {label}: podgląd i zapis", not code(r["preview"]) and not code(r["binsafe"]), (r["preview"], r["binsafe"]))
            check(f"zdrowy {fmt} {label}: źródło bez zmian", r["source_same"])
            if not code(r["binsafe"]):
                names = [za.read_fields((r["folder"] / "OUT_binsafe.ZEN").read_bytes())]
                got = sorted(v[2:].decode() for _, _, _, k, _, v in names[0] if k == "vobName" and len(v) > 2)
                check(f"zdrowy {fmt} {label}: niezależny czytnik widzi wszystkie obiekty", got == ["CHEST", "FLAG", "FP_ROAM", "LEVEL"], got)
                if section:
                    check(f"zdrowy {fmt} {label}: sekcja MeshAndBsp bajt w bajt", za.mesh_section((r["folder"] / "OUT_binsafe.ZEN").read_bytes()) == section)
            if fmt == "ascii" and not section and not code(r["ascii"]):
                src_fields, out_fields = za.read_fields(data), za.read_fields((r["folder"] / "OUT_ascii.ZEN").read_bytes())
                check("zdrowy ascii: zapis ASCII ma te same pola w tej samej kolejności",
                      [f[:5] for f in src_fields] == [f[:5] for f in out_fields],
                      next(((a, b) for a, b in zip(src_fields, out_fields) if a[:5] != b[:5]), (len(src_fields), len(out_fields))))
            elif fmt == "ascii" and not section:
                check("zdrowy ascii: zapis ASCII", False, r["ascii"])
            zb.call("close_world", session=r["session"])

    # --- nieznane pole i zmienione pola znanej klasy
    def damaged(change, cls="zCVob"):
        w = base_world(None)
        change(w.find(cls))
        return w

    def extra_at_end(o):
        o.items.append(("modFlags", "int", 77))

    def extra_in_middle(o):
        o.items.insert(o.index("cdStatic"), ("modFlags", "bool", 1))

    def renamed(o):
        i = o.index("showVisual")
        o.items[i] = ("showVisuaX", "bool", 1)

    def swapped(o):
        a, b = o.index("cdStatic"), o.index("cdDyn")
        o.items[a], o.items[b] = o.items[b], o.items[a]

    def missing(o):
        del o.items[o.index("isAmbient")]

    for fmt, writer in za.WRITERS.items():
        expect_refusal(f"{fmt}: nieznane pole na końcu zCVob", writer(damaged(extra_at_end)), None if fmt == "binary" else "modFlags")
        expect_refusal(f"{fmt}: nieznane pole na końcu zCVobSpot", writer(damaged(extra_at_end, "zCVobSpot:zCVob")), None if fmt == "binary" else "modFlags")
        expect_refusal(f"{fmt}: nieznane pole w środku", writer(damaged(extra_in_middle)))
        expect_refusal(f"{fmt}: brakujące pole", writer(damaged(missing)))
        if fmt != "binary":  # BINARY nie zapisuje nazw pól
            expect_refusal(f"{fmt}: pole o innej nazwie, o którym ZenKit milczy", writer(damaged(renamed)), "showVisuaX")
            expect_refusal(f"{fmt}: zamienione pola, o których ZenKit milczy", writer(damaged(swapped)))

    # --- nieznana sekcja świata: ZenKit zgłasza ją tylko jako ostrzeżenie
    section = za.Obj("ModSection", items=[("modValue", "int", 5)])
    for fmt, writer in za.WRITERS.items():
        expect_refusal(f"{fmt}: nieznana sekcja świata", writer(za.world([za.vob("A")], None, [section])), "ModSection")

    # --- uszkodzona sekcja MeshAndBsp
    chunks, p = [], 8
    while p + 6 <= len(mesh):
        kind, size = struct.unpack_from("<HI", mesh, p)
        chunks.append((p, kind, size))
        p += 6 + size
    check("siatka wzorcowa: łańcuch sekcji kończy się na końcu bloku", p == len(mesh), (p, len(mesh)))

    def patched(offset, value, fmt="<I"):
        data = bytearray(mesh)
        struct.pack_into(fmt, data, offset, value)
        return bytes(data)

    big = max(chunks, key=lambda c: c[2])
    broken = {
        "rozmiar sekcji poza blokiem": patched(big[0] + 2, 0x7FFFFFF0),
        "rozmiar sekcji o 1 za mały": patched(big[0] + 2, big[2] - 1),
        "nieznany typ sekcji": patched(big[0], 0xBEEF, "<H"),
        "obcięta siatka": mesh[:4] + struct.pack("<I", (len(mesh) - 8) // 2) + mesh[8:8 + (len(mesh) - 8) // 2],
        "zły rozmiar bloku (większy)": mesh[:4] + struct.pack("<I", len(mesh) - 8 + 4) + mesh[8:] + b"\0\0\0\0",
    }
    mesh_codes = ("fields_would_be_lost", "reader_errors_unresolved", "mesh_reserialization_blocked", "invalid_world", "verification_failed", "verification_crashed", "write_failed")
    for fmt, writer in za.WRITERS.items():
        for label, section_bytes in broken.items():
            expect_refusal(f"{fmt}: MeshAndBsp, {label}", writer(base_world(section_bytes)), codes=mesh_codes)
        whole = writer(base_world(mesh))
        for part in (0.3, 0.6, 0.95):
            expect_refusal(f"{fmt}: plik obcięty do {int(part * 100)}%", whole[:int(len(whole) * part)], codes=mesh_codes)

    # --- świadoma zgoda dotyczy dokładnie pokazanej listy strat
    r = expect_refusal("zgoda", za.write_binsafe(damaged(extra_at_end)), "modFlags", keep=True)
    s = r["session"]
    token = r["binsafe"]["error"]["details"]["accept_loss"]
    check("zgoda: zły skrót odrzucony", code(zb.call("accept_source_losses", session=s, accept_loss="0" * 16)) == "loss_token_mismatch")
    still = zb.call("save_experimental", session=s, output=str(r["folder"] / "NO.ZEN"), enabled=True, allow_class_loss=True)
    check("zgoda: allow_class_loss nie obejmuje pól", code(still) == "fields_would_be_lost", still)
    accepted = zb.call("accept_source_losses", session=s, accept_loss=token)
    check("zgoda: właściwy skrót przyjęty", accepted.get("accepted") is True, accepted)
    saved = zb.call("save_experimental", session=s, output=str(r["folder"] / "YES.ZEN"), enabled=True)
    check("zgoda: zapis po zgodzie", not code(saved), saved)
    fields = za.read_fields((r["folder"] / "YES.ZEN").read_bytes()) if not code(saved) else []
    check("zgoda: w wyniku brakuje tylko wymienionego pola", fields and not any(f[3] == "modFlags" for f in fields))
    zb.call("close_world", session=s)

    # --- dawca kopiowania i prefab
    donor = zb.call("open_world", path=str(r["src"]))
    target_file = tmp / "TARGET.ZEN"
    target_file.write_bytes(za.write_binsafe(base_world(None)))
    target = zb.call("open_world", path=str(target_file))
    zb.call("begin_edit", session=target["session"])
    ids = [o["id"] for o in zb.call("find_vobs", session=donor["session"], name_contains="CHEST")["objects"]]
    copied = zb.call("copy_objects", session=target["session"], source_session=donor["session"], ids=ids)
    check("kopiowanie z uszkodzonego świata odmówione", code(copied) == "fields_would_be_lost", copied)
    imported = zb.call("import_prefab", session=target["session"], path=str(r["src"]))
    check("import uszkodzonego prefabu odmówiony", code(imported) in ("fields_would_be_lost", "reader_errors_unresolved"), imported)
    geometry = tmp / "GEO.ZEN"
    geometry.write_bytes(za.write_binsafe(za.world([za.vob("A")], mesh, [section])))
    replaced = zb.call("replace_world_geometry", session=target["session"], source=str(geometry))
    check("podmiana geometrii z pliku czytanego ze stratami odmówiona", code(replaced) == "reader_errors_unresolved", replaced)
    count = zb.call("world_summary", session=target["session"])["vob_count"]
    check("odmowy nie zmieniły świata docelowego", count == 4, count)
    compared = zb.call("compare_worlds", path_a=str(geometry), path_b=str(geometry))
    check("porównanie nie nazywa niepełnego odczytu identycznym", compared.get("identical") is False and compared.get("incomplete_read"), compared)
    zb.close()
    save_results("app-damaged-worlds")
    print(f"{'FAILED' if failures else 'PASSED'}: {checks - len(failures)}/{checks}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
