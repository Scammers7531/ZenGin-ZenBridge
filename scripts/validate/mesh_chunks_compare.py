# D1/D2: porownanie chunkow siatki (MeshAndBsp) dwoch plikow BIN_SAFE: typ, deklarowana dlugosc, pozycja nastepnego chunka.
# Uzycie: python mesh_chunks_compare.py <plik-a.zen> <plik-b.zen>
# Korzysta z parsera binsafe_validate (offset i rozmiar bloku MeshAndBsp z raportu walidatora).
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import binsafe_validate as bv  # noqa: E402


def chunks(path):
    data = Path(path).read_bytes()
    rep = bv.validate_bytes(data, str(path))
    blob = rep["stats"]["mesh_blob"]
    start = blob["offset"] + 8
    end = start + blob["size"] - 8 + 8  # rozmiar z raportu obejmuje cala sekcje po naglowku (8 B)
    out = []
    p = start
    while p + 6 <= start + blob["size"]:
        ctype, clen = struct.unpack_from("<HI", data, p)
        out.append({"type": ctype, "declared": clen, "at": p, "next": p + 6 + clen, "body": data[p + 6:p + 6 + clen]})
        p = p + 6 + clen
        if ctype == 0xB060:
            break
    return blob, out


def main(argv):
    a_blob, a = chunks(argv[1])
    b_blob, b = chunks(argv[2])
    print("blob sizes", a_blob["size"], b_blob["size"])
    for i in range(max(len(a), len(b))):
        ca = a[i] if i < len(a) else None
        cb = b[i] if i < len(b) else None
        ta = f"0x{ca['type']:04x} len={ca['declared']}" if ca else "-"
        tb = f"0x{cb['type']:04x} len={cb['declared']}" if cb else "-"
        same = ca and cb and ca["body"] == cb["body"]
        print(f"{i:2d} A {ta:22s} B {tb:22s} body_equal={bool(same)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
