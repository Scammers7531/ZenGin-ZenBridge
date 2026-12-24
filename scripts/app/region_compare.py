"""Porownanie zrzutow light_dump (G-10) z kontrola struktury PRZED porownaniem swiatla.

Tozsamosc rogu to para (poly, corner): indeks wielokata na liscie BSP i indeks rogu w wielokacie, zapisane przez
light_dump. Pozycja XYZ NIE jest tozsamoscia; sluzy tylko do sprawdzenia, ze geometria sie nie zmienila, i do
przydzielenia wielokata do regionu (geometria jest taka sama we wszystkich zrzutach z tego samego domu).
Zrzut ma cztery rodzaje rekordow: "tex" (cala powierzchnia tekstury; mapy jednego przeliczenia dziela jeden atlas),
"map" (obiekt mapy: numer tekstury, origin/up/right, licznik referencji), "poly" (wielokat i numer jego mapy) i rekord rogu
(kolor cechy, numer cechy, normalna, UV, lightDyn). Zawartosc mapy to PROBKI atlasu w pozycjach wielokata, nie bufor mapy:
przy kazdym przeliczeniu atlas jest pakowany inaczej (inne origin), wiec porownywac mozna tylko to, co mapa daje w danym punkcie.

Zasady, ktore zapobiegaja falszywemu zaliczeniu:
  - pusty zrzut, linia niebedaca JSON, zduplikowany rekord, brakujace pola, nieczytelna mapa swiatla albo brak
    rekordow wielokatow to blad struktury (nie pomijamy ani nie liczymy jako zgodne);
  - brakujace i dodatkowe wielokaty oraz narozniki, zmiana liczby rogow wielokata i zmiana pozycji rogu o tej samej
    tozsamosci to bledy struktury;
  - kolory i mapy porownywane sa tylko dla tych samych tozsamosci (nigdy posortowane listy kolorow);
  - bledy struktury, roznice kolorow wierzcholkow, roznice map swiatla i zmiany wspoldzielenia cech sa
    raportowane osobno; wynik nie jest zaliczony, gdy struktura jest bledna.
"""
import base64
import binascii
import json

POSITION_TOLERANCE = 1e-3  # jednostki silnika; pozycje zapisane z dokladnoscia 0,001
MAX_LISTED = 12
ATTRIBUTE_TOLERANCE = 1e-3  # normalne i UV cech (zapis z dokladnoscia 0,0001)


def _vec(value):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError("wektor")
    return tuple(float(v) for v in value)


def parse_dump(lines):
    """Zamienia linie light_dump na rekordy. Bledy nie sa pomijane cicho: trafiaja do 'errors'.
    Rekordy: "kind":"tex" (powierzchnia tekstury), "kind":"map" (obiekt mapy), "kind":"poly" (wielokat i numer jego mapy),
    bez "kind" (rog wielokata: kolor cechy, numer cechy, normalna, UV, lightDyn)."""
    rows, polys, maps, texs, errors, nonblank = {}, {}, {}, {}, [], 0
    for number, line in enumerate(lines, 1):
        text = line.strip()
        if not text:
            continue
        nonblank += 1
        try:
            row = json.loads(text)
        except ValueError:
            errors.append({"kind": "bad_json", "line": number})
            continue
        if not isinstance(row, dict):
            errors.append({"kind": "bad_fields", "line": number})
            continue
        kind = row.get("kind")
        if kind == "tex":
            try:
                tex_id = int(row["tex_id"])
                record = {"readable": int(row["readable"]) == 1, "w": int(row["w"]), "h": int(row["h"]),
                          "pitch": int(row["pitch"]), "bytes": int(row["bytes"]), "ref": int(row["ref"]), "px": str(row["px"])}
            except (KeyError, TypeError, ValueError):
                errors.append({"kind": "bad_fields", "line": number})
                continue
            if tex_id in texs:
                errors.append({"kind": "duplicate_texture", "line": number, "tex_id": tex_id})
                continue
            texs[tex_id] = record
            continue
        if kind == "map":
            try:
                map_id = int(row["map_id"])
                record = {"tex_id": int(row["tex_id"]), "ref": int(row["ref"]),
                          "origin": _vec(row["origin"]), "up": _vec(row["up"]), "right": _vec(row["right"])}
            except (KeyError, TypeError, ValueError):
                errors.append({"kind": "bad_fields", "line": number})
                continue
            if map_id in maps:
                errors.append({"kind": "duplicate_map", "line": number, "map_id": map_id})
                continue
            maps[map_id] = record
            continue
        if kind == "poly":
            try:
                poly = int(row["poly"])
                record = {"nv": int(row["nv"]), "map": int(row["map"])}
                if record["map"] not in (0, 1):
                    raise ValueError("map")
                record["map_id"] = int(row["map_id"]) if record["map"] else None
            except (KeyError, TypeError, ValueError):
                errors.append({"kind": "bad_fields", "line": number})
                continue
            if poly in polys:
                errors.append({"kind": "duplicate_polygon", "line": number, "poly": poly})
                continue
            polys[poly] = record
            continue
        try:
            key = (int(row["poly"]), int(row["corner"]))
            if key[1] == 0 and "pfp" in row and key[0] in polys:  # ten sam wielokat bywa na liscie drzewa kilka razy
                polys[key[0]]["identity"] = row["pfp"]
            pos = (float(row["x"]), float(row["y"]), float(row["z"]))
            col = (int(row["r"]), int(row["g"]), int(row["b"]))
            nv = row.get("nv")
            fid = row.get("fid")
            attrs = None
            if "nx" in row:
                attrs = (float(row["nx"]), float(row["ny"]), float(row["nz"]), float(row["u"]), float(row["v"]), int(row["dyn"]))
            record = {"pos": pos, "col": col, "nv": int(nv) if nv is not None else None,
                      "fid": int(fid) if fid is not None else None, "attrs": attrs}
        except (KeyError, TypeError, ValueError):
            errors.append({"kind": "bad_fields", "line": number})
            continue
        if key in rows:
            errors.append({"kind": "duplicate_corner", "line": number, "key": list(key)})
            continue
        rows[key] = record
    return {"rows": rows, "polys": polys, "maps": maps, "texs": texs, "lines": nonblank, "errors": errors}


def corner_counts(dump):
    counts = {}
    for poly, _ in dump["rows"]:
        counts[poly] = counts.get(poly, 0) + 1
    return counts


def _pixels(tex_record):
    """Piksele tekstury jako bytes (z base64, z pamiecia podreczna) albo None, gdy dane sa niepoprawne."""
    if "_px" not in tex_record:
        try:
            tex_record["_px"] = base64.b64decode(tex_record["px"], validate=True)
        except (binascii.Error, ValueError):
            tex_record["_px"] = None
    return tex_record["_px"]


def _texture_valid(tex):
    pixels = _pixels(tex)
    return (pixels is not None and tex["w"] > 0 and tex["h"] > 0 and tex["pitch"] % tex["w"] == 0
            and 1 <= tex["pitch"] // tex["w"] <= 4 and len(pixels) == tex["bytes"] == tex["pitch"] * tex["h"])


def completeness_issues(dump, label):
    """Bledy wewnetrznej spojnosci jednego zrzutu (niezalezne od zrzutu odniesienia)."""
    issues = []
    if dump["lines"] == 0:
        return [{"kind": "empty_dump", "dump": label}]
    issues.extend(dict(e, kind="parse_" + e["kind"], dump=label) for e in dump["errors"])
    if not dump["rows"]:
        issues.append({"kind": "no_valid_corners", "dump": label})
        return issues
    if not dump["polys"]:
        issues.append({"kind": "no_polygon_records", "dump": label})
        return issues
    counts = corner_counts(dump)
    for poly in sorted(set(counts) - set(dump["polys"])):
        issues.append({"kind": "corners_without_polygon_record", "poly": poly, "dump": label})
    for poly in sorted(set(dump["polys"]) - set(counts)):
        issues.append({"kind": "polygon_record_without_corners", "poly": poly, "dump": label})
    for poly in sorted(set(counts) & set(dump["polys"])):
        if counts[poly] != dump["polys"][poly]["nv"]:
            issues.append({"kind": "corner_count_vs_nv", "poly": poly, "corners": counts[poly],
                           "nv": dump["polys"][poly]["nv"], "dump": label})
    for poly, record in sorted(dump["polys"].items()):
        if not record["map"]:
            continue
        map_record = dump["maps"].get(record["map_id"])
        if map_record is None:
            issues.append({"kind": "polygon_map_record_missing", "poly": poly, "map_id": record["map_id"], "dump": label})
            continue
        tex = dump["texs"].get(map_record["tex_id"])
        if tex is None:
            issues.append({"kind": "map_texture_missing", "poly": poly, "tex_id": map_record["tex_id"], "dump": label})
        elif not tex["readable"]:
            issues.append({"kind": "lightmap_unreadable", "poly": poly, "dump": label})
        elif not _texture_valid(tex):
            issues.append({"kind": "lightmap_pixels_invalid", "poly": poly, "dump": label})
    used = {r["map_id"] for r in dump["polys"].values() if r["map"]}
    for map_id in sorted(set(dump["maps"]) - used):
        issues.append({"kind": "map_record_without_polygon", "map_id": map_id, "dump": label})
    for tex_id in sorted(set(dump["texs"]) - {m["tex_id"] for m in dump["maps"].values()}):
        issues.append({"kind": "texture_record_without_map", "tex_id": tex_id, "dump": label})
    return issues


def structure_issues(ref, other):
    """Bledy struktury zrzutu 'other' wzgledem zrzutu referencyjnego 'ref' (zwykle stan przed zmiana)."""
    issues = []
    if other["lines"] == 0:
        return [{"kind": "empty_dump"}]
    if ref["lines"] == 0:
        return [{"kind": "empty_reference"}]
    issues.extend(completeness_issues(other, "other"))
    issues.extend(completeness_issues(ref, "reference"))
    if not other["rows"] or not ref["rows"]:
        return issues
    ref_rows, oth_rows = ref["rows"], other["rows"]
    ref_polys = {p for p, _ in ref_rows}
    oth_polys = {p for p, _ in oth_rows}
    for p in sorted(ref_polys - oth_polys):
        issues.append({"kind": "missing_polygon", "poly": p})
    for p in sorted(oth_polys - ref_polys):
        issues.append({"kind": "extra_polygon", "poly": p})
    for key in sorted(set(ref_rows) - set(oth_rows)):
        if key[0] in oth_polys:
            issues.append({"kind": "missing_corner", "key": list(key)})
    for key in sorted(set(oth_rows) - set(ref_rows)):
        if key[0] in ref_polys:
            issues.append({"kind": "extra_corner", "key": list(key)})
    for key in sorted(set(ref_rows) & set(oth_rows)):
        a, b = ref_rows[key], oth_rows[key]
        if max(abs(x - y) for x, y in zip(a["pos"], b["pos"])) > POSITION_TOLERANCE:
            issues.append({"kind": "position_mismatch", "key": list(key)})
        if a["nv"] is not None and b["nv"] is not None and a["nv"] != b["nv"]:
            issues.append({"kind": "vertex_count_mismatch", "key": list(key)})
        if a["col"][0] >= 0 and b["col"][0] < 0:
            issues.append({"kind": "feature_lost", "key": list(key)})
    counts_ref, counts_oth = corner_counts(ref), corner_counts(other)
    for p in sorted(set(counts_ref) & set(counts_oth)):
        if counts_ref[p] != counts_oth[p]:
            issues.append({"kind": "corner_count_mismatch", "poly": p, "ref": counts_ref[p], "other": counts_oth[p]})
    for p in sorted(set(ref["polys"]) & set(other["polys"])):
        if ref["polys"][p]["nv"] != other["polys"][p]["nv"]:
            issues.append({"kind": "polygon_nv_mismatch", "poly": p})
    for p in sorted(set(ref["polys"]) - set(other["polys"])):
        issues.append({"kind": "missing_polygon_record", "poly": p})
    for p in sorted(set(other["polys"]) - set(ref["polys"])):
        issues.append({"kind": "extra_polygon_record", "poly": p})
    return issues


def lighting_stats(ref, other, keys, name, worst_count=MAX_LISTED):
    """Roznica kolorow wierzcholkow tylko dla tych samych tozsamosci (poly, corner). Maks. roznica kanalu na rog."""
    diffs = []
    skipped = 0
    for key in sorted(keys):
        if key in ref["rows"] and key in other["rows"]:
            a, b = ref["rows"][key]["col"], other["rows"][key]["col"]
            if (a[0] < 0) != (b[0] < 0):
                diffs.append((255, key, a, b))
            elif a[0] < 0:
                skipped += 1  # obie cechy puste: nie ma koloru do porownania
            else:
                diffs.append((max(abs(x - y) for x, y in zip(a, b)), key, a, b))
    summary = {"name": name, "corners": len(diffs), "no_feature": skipped}
    if diffs:
        values = [d for d, *_ in diffs]
        summary.update({"mean": round(sum(values) / len(values), 2), "max": max(values),
                        "over_8": sum(1 for v in values if v > 8), "over_24": sum(1 for v in values if v > 24)})
    summary["worst"] = [{"key": list(k), "diff": d, "ref": list(a), "other": list(b)}
                        for d, k, a, b in sorted(diffs, key=lambda t: (-t[0], t[1]))[:worst_count]]
    return summary


def _map_of(dump, poly):
    record = dump["polys"].get(poly)
    if record is None or not record["map"]:
        return None
    return dump["maps"].get(record["map_id"])


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def decode_texel(raw):
    """Surowy teksel atlasu na (r, g, b) 0..255. 2 B: RGB565 (format map swiatla w G2), 4 B: BGRA, 3 B: BGR."""
    if len(raw) == 2:
        word = int.from_bytes(raw, "little")
        r, g, b = (word >> 11) & 31, (word >> 5) & 63, word & 31
        return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)
    if len(raw) in (3, 4):
        return (raw[2], raw[1], raw[0])
    return (raw[0],) * 3 if raw else (0, 0, 0)


def sample_windows(dump, poly, shrink=0.5, radius=0):
    """Dla kazdej probki (srodek i rogi sciagniete do srodka o `shrink`): kolor teksela probki (pierwszy) oraz kolory
    tekseli okna (2*radius+1)^2 wokol niego, przycietego do tekstury. Okno pozwala odroznic przesuniecie probki o
    ulamek teksela (granica teksela przy innym przepakowaniu atlasu) od innego oswietlenia. None przy braku danych."""
    record = dump["polys"].get(poly)
    map_record = _map_of(dump, poly)
    if record is None or map_record is None:
        return None
    tex = dump["texs"].get(map_record["tex_id"])
    if tex is None or not tex["readable"] or not _texture_valid(tex):
        return None
    points = [dump["rows"][(poly, c)]["pos"] for c in range(record["nv"]) if (poly, c) in dump["rows"]]
    if len(points) != record["nv"] or not points:
        return None
    centre = tuple(sum(p[a] for p in points) / len(points) for a in range(3))
    samples = [centre] + [tuple(centre[a] + shrink * (p[a] - centre[a]) for a in range(3)) for p in points]
    pixels = _pixels(tex)
    per_texel = tex["pitch"] // tex["w"]
    windows = []
    for point in samples:
        offset = tuple(point[a] - map_record["origin"][a] for a in range(3))
        u, v = _dot(offset, map_record["right"]), _dot(offset, map_record["up"])
        x = min(max(int(u * tex["w"]), 0), tex["w"] - 1)
        y = min(max(int(v * tex["h"]), 0), tex["h"] - 1)
        window = []
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                xx, yy = x + dx, y + dy
                if 0 <= xx < tex["w"] and 0 <= yy < tex["h"]:
                    start = yy * tex["pitch"] + xx * per_texel
                    colour = decode_texel(pixels[start:start + per_texel])
                    if dx == 0 and dy == 0:
                        window.insert(0, colour)
                    else:
                        window.append(colour)
        windows.append(window)
    return windows


def sample_colours(dump, poly, shrink=0.5):
    """Kolory z atlasu w punktach wewnatrz wielokata (srodek i rogi sciagniete do srodka o `shrink`), przez odwzorowanie
    mapy swiatla: u = (P - origin) . right, v = (P - origin) . up. Punkty przy samej krawedzi pomijamy: tekseli brzegowych
    nie wyznacza oswietlenie wielokata, tylko sasiedztwo w atlasie. None przy braku danych."""
    windows = sample_windows(dump, poly, shrink, 0)
    return None if windows is None else [w[0] for w in windows]


def _channel_gap(u, v):
    return max(abs(x - y) for x, y in zip(u, v))


def lightmap_stats(ref, other, polys, name, tolerance=0.0, radius=0):
    """Porownanie tego, co mapa swiatla daje wielokatom o tej samej tozsamosci (indeks wielokata): kolory probek atlasu
    wewnatrz wielokata. Miara wielokata to srednia (po probkach) z maksymalnej roznicy kanalu 0..255; wielokat jest
    zmieniony, gdy miara > tolerance. Osobno raportowane: zmiana obecnosci mapy, skali mapowania (|right|, |up|) i bledy
    danych (brak rekordu, nieczytelna tekstura, niepoprawne piksele), ktore nigdy nie liczą sie jako zgodnosc.
    radius > 0: roznica probki to mniejsza z dwoch odleglosci probki jednego zrzutu od okna (2*radius+1)^2 wokol probki
    drugiego (i odwrotnie), czyli tolerancja przesuniecia o ulamek teksela. Zawsze liczona tez miara scisla
    (strict_max_polygon_difference), zeby tolerancja nie ukrywala jej wartosci."""
    summary = {"name": name, "polygons": 0, "identical": 0, "no_map_in_both": 0, "content_changed": 0,
               "presence_changed": 0, "scale_changed": 0, "data_errors": 0, "samples": 0,
               "max_polygon_difference": 0.0, "mean_polygon_difference": 0.0, "strict_max_polygon_difference": 0.0}
    changed, measures = [], []
    for p in sorted(polys):
        if p not in ref["polys"] or p not in other["polys"]:
            continue
        summary["polygons"] += 1
        has_a, has_b = bool(ref["polys"][p]["map"]), bool(other["polys"][p]["map"])
        if not has_a and not has_b:
            summary["no_map_in_both"] += 1
            continue
        if has_a != has_b:
            summary["presence_changed"] += 1
            changed.append({"poly": p, "what": "presence", "ref": int(has_a), "other": int(has_b)})
            continue
        wa, wb = sample_windows(ref, p, 0.5, radius), sample_windows(other, p, 0.5, radius)
        if wa is None or wb is None or len(wa) != len(wb):
            summary["data_errors"] += 1
            changed.append({"poly": p, "what": "data_error"})
            continue
        same = True
        a, b = _map_of(ref, p), _map_of(other, p)
        for key in ("right", "up"):
            la = sum(x * x for x in a[key]) ** 0.5
            lb = sum(x * x for x in b[key]) ** 0.5
            if abs(la - lb) > 0.01 * max(la, lb, 1e-12):
                summary["scale_changed"] += 1
                changed.append({"poly": p, "what": "scale", "axis": key})
                same = False
                break
        strict = [_channel_gap(u[0], v[0]) for u, v in zip(wa, wb)]
        summary["strict_max_polygon_difference"] = round(max(summary["strict_max_polygon_difference"], sum(strict) / len(strict)), 2)
        diffs = [min(min(_channel_gap(u[0], n) for n in v), min(_channel_gap(v[0], n) for n in u)) for u, v in zip(wa, wb)]
        summary["samples"] += len(diffs)
        measure = sum(diffs) / len(diffs)
        measures.append(measure)
        summary["max_polygon_difference"] = round(max(summary["max_polygon_difference"], measure), 2)
        if measure > tolerance:
            summary["content_changed"] += 1
            changed.append({"poly": p, "what": "content", "difference": round(measure, 2)})
            same = False
        if same:
            summary["identical"] += 1
    if measures:
        summary["mean_polygon_difference"] = round(sum(measures) / len(measures), 3)
    summary["changed"] = changed[:MAX_LISTED]
    summary["differences"] = (summary["presence_changed"] + summary["scale_changed"] + summary["content_changed"]
                              + summary["data_errors"])
    return summary


def attribute_stats(ref, other, keys, name, worst_count=MAX_LISTED):
    """Normalna i UV cech: tylko dla tych samych tozsamosci rogow, osobno od koloru lightStat. lightDyn (swiatlo
    dynamiczne, stan ostatniej klatki) jest tylko liczone w dyn_changed i nie jest zmiana zapisanego oswietlenia."""
    summary = {"name": name, "corners": 0, "changed": 0, "max_normal_uv": 0.0, "dyn_changed": 0, "missing": 0}
    worst = []
    for key in sorted(keys):
        if key not in ref["rows"] or key not in other["rows"]:
            continue
        a, b = ref["rows"][key]["attrs"], other["rows"][key]["attrs"]
        if a is None or b is None:
            summary["missing"] += 1
            continue
        summary["corners"] += 1
        delta = max(abs(x - y) for x, y in zip(a[:5], b[:5]))
        dyn = a[5] != b[5]
        summary["max_normal_uv"] = round(max(summary["max_normal_uv"], delta), 5)
        if dyn:
            summary["dyn_changed"] += 1
        if delta > ATTRIBUTE_TOLERANCE:
            summary["changed"] += 1
            worst.append({"key": list(key), "delta": round(delta, 5), "dyn": dyn})
    summary["worst"] = sorted(worst, key=lambda w: -w["delta"])[:worst_count]
    return summary


def refcount_issues(dump):
    """Liczniki referencji map w jednym zrzucie wzgledem liczby ROZNYCH wielokatow wskazujacych na obiekt mapy (tak liczy
    silnik; lista drzewa powtarza wielokaty). Licznik za wysoki zostawia mape w pamieci po podmianie swiata, za niski zwalnia ja za wczesnie."""
    polygons = {}
    for poly, record in dump["polys"].items():
        if record["map"]:
            polygons.setdefault(record["map_id"], set()).add(record.get("identity", poly))
    users = {map_id: len(found) for map_id, found in polygons.items()}
    issues = []
    for map_id in sorted(users):
        record = dump["maps"].get(map_id)
        if record is None:
            issues.append({"kind": "map_record_missing", "map_id": map_id})
        elif record["ref"] != users[map_id]:
            issues.append({"kind": "refcount_mismatch", "map_id": map_id, "users": users[map_id], "ref": record["ref"]})
    return issues


def refcount_deficit(dump):
    """Liczba map, ktorych licznik jest NIZSZY niz liczba wielokatow (przedwczesne zwolnienie przy pierwszym Release)."""
    return sum(1 for i in refcount_issues(dump) if i["kind"] == "refcount_mismatch" and i["ref"] < i["users"])


def sharing_groups(dump):
    """{fid: [tozsamosci rogow]} dla cech wspoldzielonych przez wiecej niz jeden rog."""
    groups = {}
    for key, row in dump["rows"].items():
        if row["fid"] is not None and row["fid"] >= 0:
            groups.setdefault(row["fid"], []).append(key)
    return {fid: sorted(keys) for fid, keys in groups.items() if len(keys) > 1}


def sharing_changes(ref, other):
    """Zmiany ukladu wspoldzielenia cech: 'splits' (cecha wspolna w ref rozdzielona w other) i 'merges' (rogi
    niewspolne w ref wspolne w other). Zwraca grupy jako listy tozsamosci."""
    splits, merges = [], []
    for keys in sharing_groups(ref).values():
        parts = {}
        for key in keys:
            row = other["rows"].get(key)
            if row is not None and row["fid"] is not None:
                parts.setdefault(row["fid"], []).append(key)
        if len(parts) > 1:
            splits.append({"keys": [list(k) for k in keys], "parts": [[list(k) for k in v] for v in parts.values()]})
    ref_fid = {key: row["fid"] for key, row in ref["rows"].items()}
    for keys in sharing_groups(other).values():
        origins = {ref_fid.get(key) for key in keys}
        if len(origins) > 1:
            merges.append({"keys": [list(k) for k in keys]})
    return {"splits": splits, "merges": merges}


def region_polygons(ref, box_min, box_max):
    """(wewnatrz, na zewnatrz): zbiory indeksow wielokatow. Rogi dziedzicza przydzial od wielokata."""
    by_poly = {}
    for (p, _), row in ref["rows"].items():
        by_poly.setdefault(p, []).append(row["pos"])
    inside, outside = set(), set()
    for p, corners in by_poly.items():
        out = False
        for axis in range(3):
            lo = min(c[axis] for c in corners)
            hi = max(c[axis] for c in corners)
            if hi < box_min[axis] or lo > box_max[axis]:
                out = True
                break
        (outside if out else inside).add(p)
    return inside, outside


def region_keys(ref, box_min, box_max):
    """(wewnatrz, na zewnatrz): zbiory tozsamosci rogow wg przydzialu wielokatow do regionu."""
    inside_p, _ = region_polygons(ref, box_min, box_max)
    inside = {key for key in ref["rows"] if key[0] in inside_p}
    return inside, set(ref["rows"]) - inside


def classify_sharing(changes, inside_polys):
    """Zmiany wspoldzielenia z podzialem: 'boundary' (grupa obejmowala wielokaty wewnatrz i na zewnatrz regionu, czyli
    oczekiwane rozdzielenie na granicy) kontra 'unexpected' (grupa tylko po jednej stronie albo scalenie)."""
    boundary, unexpected = [], []
    for change in changes["splits"]:
        sides = {key[0] in inside_polys for key in change["keys"]}
        (boundary if sides == {True, False} else unexpected).append(change)
    return {"boundary_splits": boundary, "unexpected_splits": unexpected, "merges": changes["merges"]}


def evaluate(dumps, reference_name="before"):
    """Kontrola calego zestawu zrzutow. dumps: {nazwa: parsed}. Zwraca raport z osobnymi bledami struktury."""
    ref = dumps[reference_name]
    report = {"structure": {}, "structure_errors": 0}
    for name, dump in dumps.items():
        if name == reference_name:
            continue
        issues = structure_issues(ref, dump)
        report["structure"][name] = issues
        report["structure_errors"] += len(issues)
    report["structure_ok"] = report["structure_errors"] == 0
    return report


# ----------------------------------------------------------------------------------------------------------------------
# P2 (audyt commita 230afe74): trwalosc wyniku SAMEJ kompilacji regionalnej, zapisanego i ponownie otwartego z dysku, bez
# pelnej kompilacji pomiedzy pomiarem regionalnym a ponownym otwarciem.

# Wpisy w zenbridge-native.log, ktore zostawia KAZDA pelna sciezka przeliczenia swiatla w pluginie (zob. zenbridge_plugin.cc).
FULL_COMPILE_LOG_MARKERS = ("compile_light lightmaps enter", "compile_light vertex enter", "compile_light before GenerateStaticWorldLighting",
                            "compile_world light enter", "mesh_compile light enter")
REGION_LOG_ENTER = "compile_light_region enter"
REGION_LOG_EXIT = "compile_light_region exit"
# Polecenia API, ktore przeliczaja geometrie albo swiatlo calego swiata (compile_lighting bez region sprawdzane osobno).
FULL_COMPILE_COMMANDS = ("compile_geometry",)


def window_violations(calls, log_lines):
    """Dowod kolejnosci: w oknie od pomiaru regionalnego do ponownego otwarcia byla DOKLADNIE jedna kompilacja regionalna i
    zadna pelna. calls: [(polecenie, parametry)] wywolania API w oknie (wlacznie z kompilacja regionalna); log_lines: wpisy
    zenbridge-native.log z tego samego okna. Zwraca liste naruszen (pusta = kolejnosc udowodniona); brak dowodow (puste
    calls albo log) tez jest naruszeniem, nie zaliczeniem."""
    violations = []
    if not calls:
        violations.append({"kind": "no_calls_recorded"})
    if not log_lines:
        violations.append({"kind": "no_log_lines"})
    regional = [i for i, (command, params) in enumerate(calls) if command == "compile_lighting" and params.get("region")]
    full = [i for i, (command, params) in enumerate(calls)
            if (command == "compile_lighting" and not params.get("region")) or command in FULL_COMPILE_COMMANDS]
    if len(regional) != 1:
        violations.append({"kind": "regional_compiles_in_calls", "count": len(regional)})
    for index in full:
        violations.append({"kind": "full_compile_call", "command": calls[index][0], "index": index})
    for command, _ in calls:
        if command.startswith("raw:compile_") and command != "raw:compile_light_region":
            violations.append({"kind": "full_compile_raw_command", "command": command})
    # sekwencja: kompilacja regionalna -> zapis na dysk -> ponowne otwarcie -> odswiezenie podgladu; nic wiecej nie przelicza swiata
    names = [command for command, _ in calls]
    first = {}
    for want in ("compile_lighting", "save_world", "open_world", "refresh_preview"):
        positions = [i for i, n in enumerate(names) if n == want and (want != "compile_lighting" or calls[i][1].get("region"))]
        if not positions:
            violations.append({"kind": "missing_step", "command": want})
        else:
            first[want] = positions[0]
    ordered = [first[w] for w in ("compile_lighting", "save_world", "open_world", "refresh_preview") if w in first]
    if ordered != sorted(ordered) or len(set(ordered)) != len(ordered):
        violations.append({"kind": "sequence_order", "positions": first})
    enters = sum(1 for line in log_lines if REGION_LOG_ENTER in line)
    exits = sum(1 for line in log_lines if REGION_LOG_EXIT in line)
    if enters != 1 or exits != 1:
        violations.append({"kind": "regional_markers_in_log", "enter": enters, "exit": exits})
    for line in log_lines:
        for marker in FULL_COMPILE_LOG_MARKERS:
            if marker in line:
                violations.append({"kind": "full_compile_in_log", "line": line.strip()[:160]})
    return violations


def features_equal(a, b):
    """Warunek silnika na wspolna ceche (S_FeaturesAreEqual, 0x00571B20): iloczyn skalarny normalnych > 0,7 i UV rozne
    najwyzej o 0,03; kolor nie jest porownywany."""
    if a is None or b is None:
        return False
    dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    return dot > 0.7 and abs(a[3] - b[3]) <= 0.03 and abs(a[4] - b[4]) <= 0.03


def boundary_corners(ref, inside_polys, outside_keys):
    """Rogi poza regionem zwiazane z wnetrzem wspolna cecha (udokumentowane ograniczenie G-10: silnik scala takie cechy przy
    kazdym zapisie, wiec rog dostaje wartosc wybrana przez silnik, nie stary kolor). Zwraca {rog zewnetrzny: [rogi wewnetrzne]}.
    Zwiazanie: ten sam numer cechy w stanie wyjsciowym albo ta sama pozycja i cechy rowne wg warunku silnika."""
    by_fid, by_pos = {}, {}
    for key, row in ref["rows"].items():
        if key[0] not in inside_polys:
            continue
        if row["fid"] is not None and row["fid"] >= 0:
            by_fid.setdefault(row["fid"], []).append(key)
        by_pos.setdefault(tuple(round(v, 2) for v in row["pos"]), []).append(key)
    bound = {}
    for key in outside_keys:
        row = ref["rows"].get(key)
        if row is None:
            continue
        partners = list(by_fid.get(row["fid"], [])) if row["fid"] is not None and row["fid"] >= 0 else []
        for other in by_pos.get(tuple(round(v, 2) for v in row["pos"]), []):
            if other not in partners and features_equal(row["attrs"], ref["rows"][other]["attrs"]):
                partners.append(other)
        if partners:
            bound[key] = partners
    return bound


def persistence_report(before, inproc, reopened, box_min, box_max, tolerance):
    """Trwalosc kompilacji regionalnej. before: stan wyjsciowy (po zapisie i ponownym otwarciu), inproc: stan w procesie gry
    bezposrednio PO kompilacji regionalnej i PRZED zapisem, reopened: stan po zapisie na dysk i ponownym otwarciu.
    Zwraca slownik pomiarow i liste 'failures' (pusta = zaliczone). Zadne porownanie nie jest pomijane, gdy brakuje danych:
    brak rogow, map albo atrybutow jest bledem."""
    failures = []
    inside_p, outside_p = region_polygons(before, box_min, box_max)
    inside_k, outside_k = region_keys(before, box_min, box_max)
    all_k, all_p = set(before["rows"]), set(before["polys"])
    out = {"inside_polygons": len(inside_p), "outside_polygons": len(outside_p)}

    def fail(kind, detail=None):
        failures.append({"kind": kind, "detail": detail})

    # struktura: w procesie wzgledem stanu wyjsciowego i po otwarciu wzgledem stanu w procesie
    for label, a, b in (("inproc_vs_before", before, inproc), ("reopened_vs_inproc", inproc, reopened), ("reopened_vs_before", before, reopened)):
        issues = structure_issues(a, b)
        out[f"structure_{label}"] = len(issues)
        if issues:
            fail(f"structure_{label}", issues[:4])
    if failures:  # przy blednej strukturze porownania kolorow i map nie maja sensu
        return {**out, "failures": failures}

    # 1. trwalosc: to, co bylo w procesie tuz przed zapisem, jest po otwarciu (cale oswietlenie, rowno; mapy z tolerancja szumu)
    col = lighting_stats(inproc, reopened, all_k, "persist colours")
    mp = lightmap_stats(inproc, reopened, all_p, "persist maps", tolerance=tolerance, radius=1)
    at = attribute_stats(inproc, reopened, all_k, "persist attributes")
    out["persist"] = {"colours": _brief(col), "maps": _brief(mp), "attributes": _brief(at)}
    if col["corners"] != len(all_k) or col.get("max", 0) != 0:
        fail("persist_colours_differ", col["worst"][:3])
    if mp["polygons"] != len(all_p) or mp["differences"] != 0 or mp.get("data_errors", 0):
        fail("persist_lightmaps_differ", {"stats": _brief(mp), "changed": mp["changed"][:3]})
    if at["corners"] != len(all_k) or at["changed"] != 0 or at["missing"]:
        fail("persist_attributes_differ", {"stats": at["corners"], "changed": at["changed"], "missing": at["missing"], "worst": at["worst"][:3]})

    # 2. poza regionem nic sie nie zmienilo wzgledem stanu wyjsciowego (po otwarciu z dysku)
    # Rogi zwiazane z wnetrzem wspolna cecha (granica): kolor ma byc starym albo kolorem rogu wnetrza (wybor silnika); reszta bez zmian.
    bound = boundary_corners(before, inside_p, outside_k)
    plain_k = outside_k - set(bound)
    col = lighting_stats(before, reopened, plain_k, "outside colours")
    mp = lightmap_stats(before, reopened, outside_p, "outside maps", tolerance=tolerance, radius=1)
    at = attribute_stats(before, reopened, outside_k, "outside attributes")
    stray = []
    for key, partners in sorted(bound.items()):
        if key not in reopened["rows"]:
            stray.append({"key": list(key), "reason": "missing"})
            continue
        allowed = {before["rows"][key]["col"]} | {reopened["rows"][p]["col"] for p in partners if p in reopened["rows"]}
        if reopened["rows"][key]["col"] not in allowed:
            stray.append({"key": list(key), "got": list(reopened["rows"][key]["col"]), "allowed": [list(a) for a in sorted(allowed)]})
    out["outside"] = {"colours": _brief(col), "maps": _brief(mp), "attributes": _brief(at),
                      "boundary_corners": len(bound), "boundary_followed_inside": sum(1 for k in bound if k in reopened["rows"] and reopened["rows"][k]["col"] != before["rows"][k]["col"])}
    if col["corners"] != len(plain_k) or col.get("max", 0) != 0:
        fail("outside_colours_changed", col["worst"][:3])
    if stray:
        fail("outside_boundary_corner_neither_old_nor_inside_colour", stray[:3])
    if mp["polygons"] != len(outside_p) or mp["differences"] != 0:
        fail("outside_lightmaps_changed", {"stats": _brief(mp), "changed": mp["changed"][:3]})
    if at["corners"] != len(outside_k) or at["changed"] != 0:
        fail("outside_attributes_changed", {"changed": at["changed"], "worst": at["worst"][:3]})

    # 3. czulosc: w regionie kompilacja cos zmienila (inaczej diagnostyka jest slepa), a zmiana przetrwala zapis
    sens_p = lightmap_stats(before, reopened, inside_p, "inside maps vs before", tolerance=tolerance, radius=1)
    sens_c = lighting_stats(before, reopened, inside_k, "inside colours vs before")
    out["inside_vs_before"] = {"maps": _brief(sens_p), "colours": _brief(sens_c)}
    out["inside_changed"] = sens_p["differences"] > 0 or sens_c.get("max", 0) > 0

    # 4. wspoldzielone cechy. Stan w procesie ma wiecej cech niz zapisany (silnik scala je przy zapisie: ShareFeatures), wiec
    # numerow cech inproc i reopened NIE porownujemy (pomiar 2026-12-21: 713 kontra 535); ich kolory sa rowne rog po rogu (pkt 1).
    # Uklad wspoldzielenia oceniamy w tej samej postaci, czyli stan wyjsciowy (otwarty z dysku) kontra stan otwarty z dysku po
    # kompilacji regionalnej: dozwolone tylko rozdzielenie na granicy regionu (udokumentowane ograniczenie cech granicznych),
    # scalen i innych rozdzielen nie ma.
    persisted = sharing_changes(inproc, reopened)
    out["sharing_inproc_vs_reopened_measurement"] = {k: len(v) for k, v in persisted.items()}
    classified = classify_sharing(sharing_changes(before, reopened), inside_p)
    out["sharing_vs_before"] = {k: len(v) for k, v in classified.items()}
    if classified["unexpected_splits"] or classified["merges"]:
        fail("sharing_changed_outside_boundary", {k: v[:2] for k, v in classified.items()})
    out["failures"] = failures
    return out


def _brief(stats):
    return {k: v for k, v in stats.items() if k != "name" and not isinstance(v, (list, dict))}
