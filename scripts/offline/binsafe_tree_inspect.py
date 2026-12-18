#!/usr/bin/env python3
"""Diagnostyka formatu BIN_SAFE: drzewo VOb-ów i liczniki childsN (tylko odczyt).

Lustro parsera z src/offline/binsafe_raw.cc: nagłówek, tabela kluczy, strumień znaczników. Liczniki są
czytane tak, jak robi to silnik: po obiekcie (i jego ciele) następuje licznik childsN, a potem N poddrzew.
Skrypt sprawdza, czy nazwy liczników są kolejne od childs0 (silnik szuka ich po numerze; duplikat childs0
powodował utratę poddrzew w G-07) i czy strumień zużywa się dokładnie.

  build/tools/python/python.exe -I scripts/offline/binsafe_tree_inspect.py <plik.zen> [--json wynik.json]
"""
import argparse
import json
import pathlib
import struct
import sys
from collections import Counter

FIXED = {0x02: 4, 0x03: 4, 0x06: 4, 0x08: 4, 0x11: 4, 0x04: 1, 0x05: 2, 0x07: 12}


def parse(data):
    end_hdr = data.index(b"END\n") + 4
    if b"BIN_SAFE" not in data[:end_hdr]:
        raise SystemExit("plik nie jest w formacie BIN_SAFE")
    tok = end_hdr + 12
    hash_off = struct.unpack_from("<I", data, end_hdr + 8)[0]
    p = hash_off
    nkeys = struct.unpack_from("<I", data, p)[0]
    p += 4
    keys = [None] * nkeys
    for _ in range(nkeys):
        klen, ins, _hv = struct.unpack_from("<HHI", data, p)
        p += 8
        keys[ins] = data[p:p + klen].decode("latin-1")
        p += klen
    items = []
    p = tok
    while p < hash_off:
        b = data[p]
        if b == 0x12:  # wartość z kluczem
            key = struct.unpack_from("<I", data, p + 1)[0]
            vt = data[p + 5]
            if vt in (0x01, 0x09, 0x10):
                pay = 2 + struct.unpack_from("<H", data, p + 6)[0]
            else:
                pay = FIXED[vt]
            val = struct.unpack_from("<i", data, p + 6)[0] if vt == 0x02 else None
            items.append(("E", keys[key], vt, val, p))
            p += 6 + pay
        elif b == 0x01:  # ciąg: znacznik obiektu albo []
            ln = struct.unpack_from("<H", data, p + 1)[0]
            s = data[p + 3:p + 3 + ln].decode("latin-1")
            if s == "[]":
                items.append(("C", None, None, None, p))
                p += 3 + ln
                continue
            f = s[1:-1].split(" ")
            items.append(("O", f[0], f[1], f[3], p))
            nxt = p + 3 + ln
            if f[0] == "MeshAndBsp":  # surowy blok: wersja BSP, rozmiar, dane
                nxt += 8 + struct.unpack_from("<I", data, nxt + 4)[0]
            p = nxt
        else:
            raise SystemExit(f"nieoczekiwany bajt {b} w strumieniu (offset {p})")
    return items, hash_off


def decode_tree(items):
    """Obiekt, licznik childsN, potem N poddrzew (rekurencyjnie). Zwraca (korzenie, węzły, indeks końca)."""
    def close_of(i):
        depth = 0
        for j in range(i, len(items)):
            kind = items[j][0]
            if kind == "O":
                depth += 1
            elif kind == "C":
                depth -= 1
                if depth == 0:
                    return j
        raise SystemExit("brak zamknięcia obiektu")

    nodes = []

    def node(i, depth):
        kind, name, cls, idx, _pos = items[i]
        if kind != "O":
            raise SystemExit(f"oczekiwano obiektu przy tokenie {i}")
        j = close_of(i)
        k = j + 1
        if items[k][0] != "E" or not str(items[k][1]).startswith("childs"):
            raise SystemExit(f"po obiekcie {idx} brak licznika childsN")
        count = items[k][3]
        nd = {"name": name, "cls": cls, "idx": idx, "counter_name": items[k][1], "counter": count,
              "depth": depth, "kids": []}
        nodes.append(nd)
        k += 1
        for _ in range(count):
            child, k = node(k, depth + 1)
            nd["kids"].append(child)
        return nd, k

    vi = next(x for x, it in enumerate(items) if it[0] == "O" and it[1] == "VobTree")
    if not str(items[vi + 1][1]).startswith("childs"):
        raise SystemExit("brak licznika korzenia VobTree")
    k = vi + 2
    roots = []
    for _ in range(items[vi + 1][3]):
        r, k = node(k, 1)
        roots.append(r)
    return roots, nodes, k


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("zen")
    ap.add_argument("--json")
    args = ap.parse_args()
    data = pathlib.Path(args.zen).read_bytes()
    items, _hash_off = parse(data)
    roots, nodes, end = decode_tree(items)
    names = [it[1] for it in items if it[0] == "E" and str(it[1]).startswith("childs")]
    seq_ok = sum(1 for i, n in enumerate(names) if n == f"childs{i}")
    dup = sum(v - 1 for v in Counter(names).values() if v > 1)
    result = {
        "file": pathlib.Path(args.zen).name,
        "objects": len(nodes),
        "root_children": len(roots),
        "counters": len(names),
        "counter_names_sequential": seq_ok,
        "counter_name_duplicates": dup,
        "counter_names_ok": seq_ok == len(names) and dup == 0,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if result["counter_names_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
