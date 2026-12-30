"""Wymiary modeli i punkty interakcji ZS_POS* z zasobów gry użytkownika (odczyt przez API; pliki tymczasowe znikają)."""
import struct
from pathlib import Path


def hierarchy_nodes(data):
    """{nazwa: (x, y, z, (kierunek przodu))} z chunka 0xD100 (MDH albo MDL). Macierz węzła 4x4 wierszami, przesunięcie w 4. kolumnie."""
    pos = 0
    while pos + 6 <= len(data):
        ident, size = struct.unpack_from("<HI", data, pos)
        if ident == 0xD100:
            p = pos + 6 + 4  # wersja
            count = struct.unpack_from("<H", data, p)[0]
            p += 2
            nodes, order = {}, []
            for _ in range(count):
                end = data.index(b"\n", p)
                name = data[p:end].decode("latin-1").strip()
                p = end + 1
                parent = struct.unpack_from("<H", data, p)[0]
                m = struct.unpack_from("<16f", data, p + 2)
                p += 66
                if parent != 0xFFFF and parent < len(order):  # z obrotem rodzica: bez niego 34 z 50 mebli miało przód z tyłu (E33)
                    b = order[parent]
                    m = [sum(b[4 * i + k] * m[4 * k + j] for k in range(4)) for i in range(4) for j in range(4)]
                order.append(m)
                nodes[name.upper()] = (m[3], m[7], m[11], (m[2], m[6], m[10]))
            return nodes
        pos += 6 + size
    return {}


class Models:
    def __init__(self, zb, exports):
        self.zb, self.exports, self.cache = zb, Path(exports), {}

    def get(self, visual):
        """{'min', 'max', 'stand': [(x, z)]}: pudełko lokalne i miejsca, w których staje postać używająca obiektu."""
        if visual in self.cache:
            return self.cache[visual]
        stem = visual.rsplit(".", 1)[0].upper()
        found = None
        for extension, key in ((".MRM", "mesh"), (".MDL", "model"), (".MDH", "hierarchy")):
            try:
                info = self.zb.call("asset_info", name=stem + extension)
            except Exception:
                continue
            box = info.get(key) or {}
            if "bbox_min" in box:
                found = {"min": box["bbox_min"], "max": box["bbox_max"], "stand": []}
                if key != "mesh":
                    for ext in (".MDH", ".MDL"):
                        target = self.exports / f"wb-node{ext}"
                        target.unlink(missing_ok=True)
                        try:
                            self.zb.call("asset_export", name=stem + ext, output=target.name)
                        except Exception:
                            continue
                        nodes = hierarchy_nodes(target.read_bytes())
                        target.unlink(missing_ok=True)
                        found["stand"] = [(n[0], n[2]) for name, n in nodes.items() if name.startswith("ZS_POS")]
                        if nodes:
                            break
                break
        if found is None:
            raise KeyError(f"brak modelu {visual} w zasobach gry")
        self.cache[visual] = found
        return found
