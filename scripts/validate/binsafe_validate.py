#!/usr/bin/env python3
"""Niezależny walidator struktury plików BIN_SAFE (zCArchiverBinSafe, ZenGin).

Walidator NIE używa ZenKit ani kodu projektu. Parsuje bajty wyłącznie według formatu:
  nagłówek tekstowy (linie do "END"), uint bs_version (2), uint liczba obiektów,
  uint offset tabeli skrótów; następnie ciało (obiekty i wpisy) i tabela skrótów na końcu pliku.

Źródło specyfikacji: build/zenkit-src/src/archive/ArchiveBinsafe.cc (odczyt i zapis) —
stwierdzenia o formacie są testem statycznym, a poprawność walidatora sprawdzają testy
tests/tools/test_binsafe_validator.py (w tym na prawdziwych zapisach gry).

Sprawdzane:
  - nagłówek (magiczne linie, saveGame, date, user, END), bs_version,
  - tabela skrótów: zakres indeksów, unikalność kluczy i indeksów, skrót klucza (hash % 0x61),
    brak danych po tabeli,
  - ciało: poprawny bajt początku wpisu, obiekty `[nazwa klasa wersja indeks]` i zamknięcia `[]`,
    sekwencja indeksów obiektów, odniesienia (klasa \xA7), długości ładunków wszystkich typów,
    klucze wpisów zdefiniowane w tabeli, brak przekroczenia granic,
  - liczba obiektów w nagłówku zgodna z liczbą obiektów nazwanych w ciele.

Użycie:
  python binsafe_validate.py PLIK [PLIK ...] [--json]
Kod wyjścia: 0 gdy wszystkie pliki poprawne, 1 gdy którykolwiek ma błędy, 2 przy błędzie wywołania.
"""

import argparse
import json
import re
import struct
import sys
from pathlib import Path

# Typy wpisów (ArchiveEntryType w ZenKit).
STRING, INTEGER, FLOAT, BYTE, WORD, BOOL, VEC3, COLOR, RAW, RAW_FLOAT, ENUM, HASH = (
    0x1, 0x2, 0x3, 0x4, 0x5, 0x6, 0x7, 0x8, 0x9, 0x10, 0x11, 0x12)
TYPE_NAMES = {STRING: "STRING", INTEGER: "INTEGER", FLOAT: "FLOAT", BYTE: "BYTE", WORD: "WORD", BOOL: "BOOL",
              VEC3: "VEC3", COLOR: "COLOR", RAW: "RAW", RAW_FLOAT: "RAW_FLOAT", ENUM: "ENUM", HASH: "HASH"}
# Ładunek o stałym rozmiarze (bajty).
FIXED_PAYLOAD = {INTEGER: 4, FLOAT: 4, BYTE: 1, WORD: 2, BOOL: 4, VEC3: 12, COLOR: 4, ENUM: 4, HASH: 4}
# Ładunek poprzedzony długością uint16 (ciągi i surowe bloki).
LENGTH_PREFIXED = {STRING, RAW, RAW_FLOAT}
HEADER_MAGIC = [b"ZenGin Archive", b"ver 1", b"zCArchiverBinSafe", b"BIN_SAFE"]
OBJECT_HEADER = re.compile(rb"^\[([^ \]\[]+) ([^ \]\[]+) (\d+) (\d+)\]$")
REFERENCE_CLASS = b"\xa7"   # klasa odniesienia w zapisie ZenKit (write_ref)
EMPTY_CLASS = b"%"          # obiekt bez klasy (write_object_begin)
END_MARK = b"[]"


def bs_key_hash(key: bytes) -> int:
    """Skrót klucza jak w ZenKit: h = h*0x21 + c (c ze znakiem, modulo 2^32), zapisywany jako h % 0x61."""
    h = 0
    for c in key:
        signed = c - 256 if c >= 128 else c
        h = (h * 0x21 + signed) & 0xFFFFFFFF
    return h % 0x61


class _Report:
    def __init__(self, path: str):
        self.path = path
        self.errors = []
        self.stats = {}

    def error(self, code: str, message: str, offset=None):
        item = {"code": code, "message": message}
        if offset is not None:
            item["offset"] = offset
        self.errors.append(item)

    def as_dict(self):
        return {"file": self.path, "ok": not self.errors, "errors": self.errors, "stats": self.stats}


MESH_END_CHUNK = 0xB060
BSP_VERSIONS = (0x2090000, 0x4090000)  # G1, G2


def _check_mesh_blob(data: bytes, start: int, end: int, rep: "_Report") -> dict:
    """Sekcja MeshAndBsp: chunki siatki (ushort typ, uint długość, ciało) aż do END (0xB060); reszta to BSP."""
    chunk_types = []
    p = start
    end_offset = None
    while p < end:
        if p + 6 > end:
            rep.error("mesh_chunk_header_truncated", "nagłówek chunka wykracza poza sekcję MeshAndBsp", p)
            break
        ctype, clen = struct.unpack_from("<HI", data, p)
        body_end = p + 6 + clen
        if body_end > end:
            rep.error("mesh_chunk_overrun", f"chunk 0x{ctype:04x} o długości {clen} wykracza poza sekcję", p)
            break
        chunk_types.append(ctype)
        p = body_end
        if ctype == MESH_END_CHUNK:
            end_offset = p
            break
    if end_offset is None:
        rep.error("mesh_end_missing", "brak chunka END (0xB060) w sekcji MeshAndBsp", start)
        return {"mesh_chunks": len(chunk_types), "bsp_bytes": None}
    return {"mesh_chunks": len(chunk_types), "mesh_chunk_types": [f"0x{t:04x}" for t in chunk_types],
            "bsp_bytes": end - end_offset}


def validate_bytes(data: bytes, path: str = "<bytes>") -> dict:
    rep = _Report(path)
    rep.stats["size"] = len(data)

    # 1) Nagłówek tekstowy: linie do "END".
    lines, pos = [], 0
    while True:
        end = data.find(b"\n", pos)
        if end < 0:
            rep.error("header_truncated", "brak linii END w nagłówku")
            return rep.as_dict()
        line = data[pos:end].rstrip(b"\r")
        pos = end + 1
        lines.append(line)
        if line == b"END":
            break
        if len(lines) > 16:
            rep.error("header_too_long", "nagłówek dłuższy niż 16 linii", pos)
            return rep.as_dict()
    if len(lines) != 8:
        rep.error("header_line_count", f"oczekiwano 8 linii nagłówka, jest {len(lines)}")
    if lines[:4] != HEADER_MAGIC:
        rep.error("header_magic", "niepoprawne linie identyfikujące BIN_SAFE")
    if len(lines) > 4 and lines[4] not in (b"saveGame 0", b"saveGame 1"):
        rep.error("header_save_game", "niepoprawna linia saveGame")
    if len(lines) > 5 and not lines[5].startswith(b"date "):
        rep.error("header_date", "brak linii date")
    if len(lines) > 6 and not lines[6].startswith(b"user "):
        rep.error("header_user", "brak linii user")

    # 2) Trzy uinty nagłówka binarnego.
    if len(data) < pos + 12:
        rep.error("header_binary_truncated", "plik kończy się w nagłówku binarnym", pos)
        return rep.as_dict()
    bs_version, declared_count, table_offset = struct.unpack_from("<III", data, pos)
    body_start = pos + 12
    rep.stats.update({"bs_version": bs_version, "declared_object_count": declared_count,
                      "hash_table_offset": table_offset, "body_start": body_start})
    if bs_version != 2:
        rep.error("bs_version", f"oczekiwano wersji 2, jest {bs_version}", pos)
    if not (body_start <= table_offset < len(data)):
        rep.error("hash_table_offset_range",
                  f"offset tabeli {table_offset} poza ciałem [{body_start}, {len(data)})", pos + 8)
        return rep.as_dict()

    # 3) Tabela skrótów: na końcu pliku, bez danych po niej.
    tp = table_offset
    if tp + 4 > len(data):
        rep.error("hash_table_truncated", "brak liczby wpisów tabeli", tp)
        return rep.as_dict()
    key_count = struct.unpack_from("<I", data, tp)[0]
    tp += 4
    keys = [None] * key_count
    seen_keys = set()
    for _ in range(key_count):
        if tp + 8 > len(data):
            rep.error("hash_table_truncated", "tabela skrótów kończy się w połowie wpisu", tp)
            return rep.as_dict()
        klen, index, hval = struct.unpack_from("<HHI", data, tp)
        tp += 8
        if tp + klen > len(data):
            rep.error("hash_table_truncated", "klucz wykracza poza koniec pliku", tp)
            return rep.as_dict()
        key = data[tp:tp + klen]
        tp += klen
        if index >= key_count:
            rep.error("hash_index_range", f"indeks wstawienia {index} poza tabelą ({key_count})", tp)
        elif keys[index] is not None:
            rep.error("hash_index_duplicate", f"indeks {index} występuje dwa razy", tp)
        else:
            keys[index] = key.decode("latin-1")
        if key in seen_keys:
            rep.error("hash_key_duplicate", f"klucz {key!r} występuje dwa razy", tp)
        seen_keys.add(key)
        if hval != bs_key_hash(key):
            rep.error("hash_value", f"skrót klucza {key!r} to {hval}, oczekiwano {bs_key_hash(key)}", tp)
    if tp != len(data):
        rep.error("trailing_bytes", f"{len(data) - tp} bajtów danych po tabeli skrótów", tp)
    rep.stats["key_count"] = key_count

    # 4) Ciało: obiekty i wpisy aż do tabeli skrótów.
    p = body_start
    stack = []
    named_objects = 0
    begins = ends = refs = props = 0
    max_depth = 0
    while p < table_offset:
        tag = data[p]
        if tag == STRING:
            if p + 3 > table_offset:
                rep.error("body_truncated", "wpis tekstowy kończy się w połowie", p)
                break
            ln = struct.unpack_from("<H", data, p + 1)[0]
            s, e = p + 3, p + 3 + ln
            if e > table_offset:
                rep.error("body_overrun", "tekst wykracza poza ciało", p)
                break
            text = data[s:e]
            if text == END_MARK:
                if not stack:
                    rep.error("end_without_begin", "znacznik [] bez otwarcia obiektu", p)
                else:
                    stack.pop()
                ends += 1
            else:
                m = OBJECT_HEADER.match(text)
                if not m:
                    rep.error("object_header_format", f"niepoprawny nagłówek obiektu {text[:80]!r}", p)
                    break
                name, cls, ver, idx = m.group(1), m.group(2), m.group(3), int(m.group(4))
                if cls == EMPTY_CLASS:
                    if idx != 0:
                        rep.error("object_empty_class_index", "obiekt bez klasy powinien mieć indeks 0", p)
                elif cls == REFERENCE_CLASS:
                    refs += 1
                    if idx >= declared_count:
                        rep.error("reference_index_range", f"odniesienie do obiektu {idx} poza liczbą obiektów", p)
                else:
                    if idx != named_objects:
                        rep.error("object_index_sequence",
                                  f"indeks obiektu {idx}, oczekiwano {named_objects}", p)
                    named_objects += 1
                stack.append(name)
                max_depth = max(max_depth, len(stack))
                begins += 1
            if text != END_MARK and name == b"MeshAndBsp":
                # Wyjątek formatu: payload MeshAndBsp nie jest wpisami BIN_SAFE, tylko surowym blokiem
                # (uint wersja BSP, uint rozmiar, bajty), zob. World::load / World::save w ZenKit.
                if e + 8 > table_offset:
                    rep.error("mesh_blob_header_truncated", "brak nagłówka sekcji MeshAndBsp", e)
                    break
                bsp_version, blob_size = struct.unpack_from("<II", data, e)
                blob_end = e + 8 + blob_size
                if blob_end > table_offset:
                    rep.error("mesh_blob_overrun", f"sekcja MeshAndBsp ({blob_size} B) wykracza poza ciało", e)
                    break
                if bsp_version not in BSP_VERSIONS:
                    rep.error("bsp_version_unknown", f"wersja BSP 0x{bsp_version:08x} nieznana (G1/G2)", e)
                blob_stats = _check_mesh_blob(data, e + 8, blob_end, rep)
                rep.stats["mesh_blob"] = {"offset": e, "size": blob_size, "bsp_version": f"0x{bsp_version:08x}",
                                          **blob_stats}
                p = blob_end
            else:
                p = e
        elif tag == HASH:
            if p + 6 > table_offset:
                rep.error("body_truncated", "nagłówek wpisu kończy się w połowie", p)
                break
            key_index = struct.unpack_from("<I", data, p + 1)[0]
            vtype = data[p + 5]
            p += 6
            if key_index >= key_count or keys[key_index] is None:
                rep.error("entry_key_unknown", f"wpis odwołuje się do nieznanego klucza {key_index}", p - 6)
            if vtype in LENGTH_PREFIXED:
                if p + 2 > table_offset:
                    rep.error("body_truncated", "długość ładunku poza ciałem", p)
                    break
                p += 2 + struct.unpack_from("<H", data, p)[0]
            elif vtype in FIXED_PAYLOAD:
                p += FIXED_PAYLOAD[vtype]
            else:
                rep.error("entry_type_unknown", f"nieznany typ wpisu 0x{vtype:02x}", p - 1)
                break
            if p > table_offset:
                rep.error("payload_overrun", "ładunek wykracza poza ciało", p)
                break
            props += 1
        else:
            rep.error("unexpected_tag", f"nieoczekiwany bajt 0x{tag:02x} w ciele", p)
            break
    if p == table_offset and stack:
        rep.error("unclosed_object", f"nieskończone obiekty: {len(stack)}", p)

    if named_objects != declared_count:
        rep.error("object_count", f"nagłówek deklaruje {declared_count} obiektów, ciało ma {named_objects}", pos + 4)

    rep.stats.update({"named_objects": named_objects, "object_begins": begins, "object_ends": ends,
                      "references": refs, "properties": props, "max_depth": max_depth,
                      "body_bytes": table_offset - body_start})
    return rep.as_dict()


def validate_file(path) -> dict:
    p = Path(path)
    return validate_bytes(p.read_bytes(), str(p))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Niezależny walidator struktury BIN_SAFE.")
    ap.add_argument("files", nargs="+", help="pliki BIN_SAFE do sprawdzenia")
    ap.add_argument("--json", action="store_true", help="wynik w formacie JSON")
    args = ap.parse_args(argv)
    results = []
    for f in args.files:
        if not Path(f).is_file():
            print(f"brak pliku: {f}", file=sys.stderr)
            return 2
        results.append(validate_file(f))
    if args.json:
        print(json.dumps(results if len(results) > 1 else results[0], ensure_ascii=False, indent=2))
    else:
        for r in results:
            state = "POPRAWNY" if r["ok"] else "BŁĘDY"
            print(f"{state}  {r['file']}  obiekty={r['stats'].get('named_objects')} "
                  f"wpisy={r['stats'].get('properties')} klucze={r['stats'].get('key_count')}")
            for e in r["errors"]:
                print(f"  - {e['code']}: {e['message']}" + (f" (@{e['offset']})" if "offset" in e else ""))
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
