"""Zapis zmian instancji Daedalus (np. efektu C_PARTICLEFX) do NOWEGO pliku .DAT bez kompilatora skryptów.

Skompilowany skrypt (.DAT) przechowuje wartości pól instancji jako kod konstruktora, nie jako dane:
    PUSHI <liczba> ; PUSHV <pole> ; MOVI        (int)
    PUSHI <bity float> ; PUSHV <pole> ; MOVF    (float)
    PUSHV <stała tekstowa> ; PUSHV <pole> ; MOVS (tekst; stała to osobny, wygenerowany symbol z wartością w tabeli symboli)
Zmiana wartości to więc podmiana operandu (liczby) albo tekstu stałej, bez zmiany adresów kodu. Moduł nie zmienia struktury skryptu:
- liczby: ten sam rozmiar, zmiana 4 bajtów operandu;
- teksty: zmiana napisu stałej w tabeli symboli (rozmiar pliku się zmienia, ale adresy kodu są liczone w obrębie bloku kodu, więc
  zostają); stała musi być użyta w całym skrypcie dokładnie raz, inaczej zmiana dotknęłaby innych instancji i jest odrzucana;
- nowa instancja (with_instance): dopisany na końcu kod kompletnego konstruktora i nowe symbole; istniejący kod i symbole się nie zmieniają;
- przy zmianie istniejącej instancji: pole nieprzypisywane w konstruktorze instancji (wartość domyślna) i instancje z prototypem nie są obsługiwane (wymagałyby nowego
  kodu), co jest zgłaszane wprost.

Format (ZenKit DaedalusScript::load): bajt wersji, liczba symboli, tablica sortowania, symbole, rozmiar kodu, kod. Wynik jest weryfikowany
niezależnie (maszyna wirtualna ZenKit w backendzie offline: script_instance na nowym pliku) w Core.script_patch_dat.
"""
import bisect
import struct

from .errors import ZbError

OP_PUSHI, OP_PUSHV, OP_MOVI, OP_MOVS, OP_MOVF, OP_RSR = 64, 65, 9, 70, 73, 60
OP_PUSHVI, OP_GMOVI, OP_BE, OP_BL, OP_B, OP_BZ, OP_PUSHVV = 67, 80, 62, 61, 75, 76, 245
T_FLOAT, T_INT, T_STRING, T_CLASS, T_FUNCTION, T_PROTOTYPE, T_INSTANCE = 1, 2, 3, 4, 5, 6, 7
F_CONST, F_MEMBER = 1, 4


class Symbol:
    __slots__ = ("index", "name", "type", "flags", "count", "parent", "address", "start", "value_offset", "string_spans", "raw_name")

    def __init__(self):
        self.index = 0
        self.name = ""
        self.raw_name = b""
        self.type = 0
        self.flags = 0
        self.count = 0
        self.parent = -1
        self.address = -1
        self.start = 0
        self.value_offset = 0
        self.string_spans = []

    @property
    def is_member(self):
        return bool(self.flags & F_MEMBER)

    @property
    def is_const(self):
        return bool(self.flags & F_CONST)


def _read_line(data, pos):
    """Jak zenkit::Read::read_line(false): do '\\0', '\\r' albo '\\n'; kończący znak jest pochłaniany."""
    end = pos
    while data[end] not in (0, 10, 13):
        end += 1
    return data[pos:end], end + 1


class DatScript:
    def __init__(self, data):
        self.data = bytes(data)
        self.symbols = []
        self.by_name = {}
        self.code_offset = 0
        self.code = b""
        try:
            self._parse()
        except (IndexError, struct.error):
            raise ZbError("invalid_dat", "plik nie jest poprawnym skryptem .DAT (uciął się w tabeli symboli)") from None

    # ------------------------------------------------------------------ odczyt
    def _parse(self):
        data = self.data
        if len(data) < 9:
            raise ZbError("invalid_dat", "plik jest za krótki na skrypt .DAT")
        count = struct.unpack_from("<I", data, 1)[0]
        pos = 5 + 4 * count
        for i in range(count):
            sym = Symbol()
            sym.index, sym.start = i, pos
            named = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            if named:
                raw, pos = _read_line(data, pos)
                sym.raw_name = raw
                sym.name = ("$" + raw[1:].decode("latin-1")) if raw[:1] == b"\xff" else raw.decode("latin-1")
            props = struct.unpack_from("<I", data, pos + 4)[0]
            pos += 8 + 20  # vary, properties, plik, linia, liczba linii, znak, liczba znaków
            sym.count = props & 0xFFF
            sym.type = (props >> 12) & 0xF
            sym.flags = (props >> 16) & 0x3F
            if not sym.is_member:
                if sym.type in (T_FLOAT, T_INT):
                    sym.value_offset = pos
                    pos += 4 * sym.count
                elif sym.type == T_STRING:
                    for _ in range(sym.count):
                        begin = pos
                        _, pos = _read_line(data, pos)
                        sym.string_spans.append((begin, pos))
                elif sym.type in (T_CLASS, T_INSTANCE, T_FUNCTION, T_PROTOTYPE):
                    if sym.type != T_CLASS:
                        sym.address = struct.unpack_from("<i", data, pos)[0]
                    pos += 4
            sym.parent = struct.unpack_from("<i", data, pos)[0]
            pos += 4
            self.symbols.append(sym)
            self.by_name.setdefault(sym.name.upper(), sym)
        size = struct.unpack_from("<I", data, pos)[0]
        self.code_offset = pos + 4
        if self.code_offset + size != len(data):
            raise ZbError("invalid_dat", "rozmiar bloku kodu nie zgadza się z rozmiarem pliku (nietypowa budowa .DAT)",
                          {"code_end": self.code_offset + size, "file": len(data)})
        self.code = data[self.code_offset:]

    def find(self, name):
        return self.by_name.get(str(name).upper())

    # ------------------------------------------------------------------ kod
    def _instructions(self, address):
        """Instrukcje od adresu do pierwszego RSR włącznie: (adres, opcode, operand, rozmiar)."""
        code, a = self.code, address
        while True:
            op = code[a]
            if op in (OP_BL, OP_B, OP_BZ):
                arg, size = struct.unpack_from("<I", code, a + 1)[0], 5
            elif op == OP_PUSHI:
                arg, size = struct.unpack_from("<i", code, a + 1)[0], 5
            elif op in (OP_BE, OP_PUSHV, OP_PUSHVI, OP_GMOVI):
                arg, size = struct.unpack_from("<I", code, a + 1)[0], 5
            elif op == OP_PUSHVV:
                arg, size = (struct.unpack_from("<I", code, a + 1)[0], code[a + 5]), 6
            else:
                arg, size = None, 1
            yield a, op, arg, size
            if op == OP_RSR:
                return
            a += size

    def symbol_references(self):
        """Ile razy każdy symbol (indeks) jest użyty jako PUSHV w całym kodzie instancji, prototypów i funkcji."""
        counts = {}
        for sym in self.symbols:
            if sym.type in (T_INSTANCE, T_PROTOTYPE) or (sym.type == T_FUNCTION and sym.is_const and not sym.is_member):
                if sym.address < 0:
                    continue
                try:
                    for _, op, arg, _ in self._instructions(sym.address):
                        if op in (OP_PUSHV, OP_PUSHVI) and isinstance(arg, int) and arg < len(self.symbols):
                            counts[arg] = counts.get(arg, 0) + 1
                        elif op == OP_PUSHVV and arg[0] < len(self.symbols):
                            counts[arg[0]] = counts.get(arg[0], 0) + 1
                except (IndexError, struct.error):
                    continue
        return counts

    def assignments(self, instance_name):
        """Pola przypisywane w konstruktorze instancji: ({POLE: opis}, lista adresów nietypowych instrukcji).

        Rozpoznaje wyłącznie trzy opisane wzorce; nietypowy kod (rozgałęzienia, wywołania, obliczenia) jest raportowany jako
        nieobsługiwany zamiast zgadywania.
        """
        inst = self.find(instance_name)
        if inst is None or inst.type != T_INSTANCE:
            raise ZbError("unknown_instance", "brak instancji o tej nazwie w skrypcie", {"name": str(instance_name)})
        if inst.parent >= 0 and self.symbols[inst.parent].type == T_PROTOTYPE:
            raise ZbError("prototype_instance", "instancja dziedziczy po prototypie; zmiana wymagałaby nowego kodu (nieobsługiwane)", {"name": str(instance_name)})
        out, window, unsupported = {}, [], []
        for addr, op, arg, size in self._instructions(inst.address):
            window.append((addr, op, arg, size))
            if op in (OP_MOVI, OP_MOVF, OP_MOVS):
                if len(window) < 3:
                    unsupported.append(addr)
                    continue
                (a1, op1, arg1, _), (_, op2, arg2, _), _ = window[-3:]
                if op2 != OP_PUSHV or arg2 >= len(self.symbols) or not self.symbols[arg2].is_member:
                    unsupported.append(addr)
                    continue
                field = self.symbols[arg2].name.split(".")[-1].upper()
                source = self.symbols[arg1] if op1 == OP_PUSHV and arg1 < len(self.symbols) else None
                if op == OP_MOVS and source is not None and source.type == T_STRING:
                    out[field] = {"kind": "string", "const": arg1}
                elif op in (OP_MOVI, OP_MOVF) and op1 == OP_PUSHI:
                    out[field] = {"kind": "float" if op == OP_MOVF else "int", "operand_offset": self.code_offset + a1 + 1, "value": arg1}
                elif (op in (OP_MOVI, OP_MOVF) and source is not None and source.is_const and not source.is_member and source.count == 1 and
                      source.type == (T_FLOAT if op == OP_MOVF else T_INT)):
                    # wartość z nazwanej stałej (np. value = Value_Apple): zmiana stałej, o ile nikt inny jej nie używa
                    raw = struct.unpack_from("<i", self.data, source.value_offset)[0]
                    out[field] = {"kind": "float" if op == OP_MOVF else "int", "operand_offset": source.value_offset, "value": raw, "const": arg1}
                else:
                    unsupported.append(addr)
            elif op not in (OP_PUSHI, OP_PUSHV, OP_RSR):
                unsupported.append(addr)
        return out, unsupported

    def string_value(self, index):
        begin, end = self.symbols[index].string_spans[0]
        return self.data[begin:end - 1].decode("cp1250", "replace")

    # ------------------------------------------------------------------ zapis
    def patched(self, instance_name, overrides):
        """(bajty nowego pliku, raport zmian). Błąd bez zmiany czegokolwiek, jeśli któraś zmiana jest niemożliwa."""
        if not isinstance(overrides, dict) or not overrides:
            raise ZbError("invalid_params", "overrides: niepusty obiekt {pole: wartość}")
        fields, unsupported = self.assignments(instance_name)
        refs = None
        edits, report = [], []

        def own_constant(entry, field):
            """Pole z nazwanej stałej: stała musi być używana tylko tu, inaczej zmiana dotknęłaby innych miejsc skryptu."""
            nonlocal refs
            if "const" not in entry:
                return
            if refs is None:
                refs = self.symbol_references()
            if refs.get(entry["const"], 0) != 1:
                raise ZbError("shared_constant", "wartość pola pochodzi ze stałej używanej także w innym miejscu skryptu; zmiana dotknęłaby innych obiektów",
                              {"field": str(field), "constant": self.symbols[entry["const"]].name, "uses": refs.get(entry["const"], 0)})
  # (początek, koniec, nowe bajty) w pliku
        for raw_name, value in overrides.items():
            field = str(raw_name).upper()
            entry = fields.get(field)
            if entry is None:
                raise ZbError("field_not_assigned", "instancja nie przypisuje tego pola w konstruktorze (zostaje wartość domyślna); "
                              "zmiana wymagałaby nowego kodu albo nowej instancji", {"field": str(raw_name), "assigned": sorted(fields)[:80]})
            if entry["kind"] in ("int", "float"):
                own_constant(entry, raw_name)
            if entry["kind"] == "int":
                if isinstance(value, bool) or not isinstance(value, int) or not -2 ** 31 <= value < 2 ** 31:
                    raise ZbError("invalid_params", "pole całkowite: liczba całkowita 32-bitowa", {"field": str(raw_name), "value": value})
                edits.append((entry["operand_offset"], entry["operand_offset"] + 4, struct.pack("<i", value)))
                report.append({"field": field, "kind": "int", "before": entry["value"], "after": value})
            elif entry["kind"] == "float":
                if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or abs(value) == float("inf"):
                    raise ZbError("invalid_params", "pole zmiennoprzecinkowe: liczba skończona", {"field": str(raw_name), "value": value})
                before = struct.unpack("<f", struct.pack("<i", entry["value"]))[0]
                packed = struct.pack("<f", float(value))
                edits.append((entry["operand_offset"], entry["operand_offset"] + 4, packed))
                report.append({"field": field, "kind": "float", "before": before, "after": struct.unpack("<f", packed)[0]})
            else:
                if not isinstance(value, str) or any(c in value for c in "\r\n\0"):
                    raise ZbError("invalid_params", "pole tekstowe: napis bez znaków nowej linii i zera", {"field": str(raw_name)})
                try:
                    encoded = value.encode("cp1250")
                except UnicodeEncodeError:
                    raise ZbError("invalid_params", "pole tekstowe: znaki spoza Windows-1250", {"field": str(raw_name)}) from None
                if refs is None:
                    refs = self.symbol_references()
                index = entry["const"]
                if refs.get(index, 0) != 1:
                    raise ZbError("shared_string_constant", "stała tekstowa tego pola jest używana także w innym miejscu skryptu; zmiana dotknęłaby innych instancji",
                                  {"field": str(raw_name), "constant": self.symbols[index].name, "uses": refs.get(index, 0)})
                begin, end = self.symbols[index].string_spans[0]
                edits.append((begin, end, encoded + b"\n"))
                report.append({"field": field, "kind": "string", "before": self.string_value(index), "after": value})
        out = bytearray(self.data)
        # tekst zmienia rozmiar pliku, więc edycje od końca; rozmiar bloku kodu (liczony od jego początku) się nie zmienia
        for begin, end, new in sorted(edits, key=lambda e: -e[0]):
            out[begin:end] = new
        return bytes(out), {"changes": report, "unsupported_instructions": len(unsupported)}


    # ------------------------------------------------------------- nowa instancja
    def with_instance(self, name, base, fields):
        """Bajty skryptu z nową instancją klasy, do której należy `base`. fields: komplet wartości pól {POLE: wartość albo lista}.

        Konstruktor przypisuje każde pole wprost, więc wynik nie zależy od prototypu wzorca. Teksty dostają własne stałe, nazwane jak te
        z kompilatora (\xff i kolejny numer). Tablica sortowania zostaje posortowana po bajtach nazw, tak jak w skryptach gry."""
        if not isinstance(name, str) or not name.isascii() or not name.replace("_", "a").isalnum() or name[0].isdigit() or len(name) > 60:
            raise ZbError("invalid_name", "nazwa instancji: litery bez polskich znaków, cyfry i _, nie od cyfry, do 60 znaków", {"name": name})
        name = name.upper()
        if self.find(name) is not None:
            raise ZbError("instance_exists", "symbol o tej nazwie już jest w skrypcie", {"name": name})
        pattern = self.find(base)
        if pattern is None or pattern.type != T_INSTANCE:
            raise ZbError("unknown_instance", "brak instancji o tej nazwie w skrypcie", {"name": str(base)})
        owner = pattern
        while owner.type != T_CLASS:
            if owner.parent < 0:
                raise ZbError("invalid_dat", "instancja nie prowadzi do klasy", {"name": str(base)})
            owner = self.symbols[owner.parent]
        members = [s for s in self.symbols if s.is_member and s.parent == owner.index]
        wanted = {k.upper(): v for k, v in fields.items()}
        short = [m.name.split(".")[-1].upper() for m in members]
        if set(wanted) != set(short):
            raise ZbError("invalid_params", "pola nie odpowiadają klasie", {"unknown": sorted(set(wanted) - set(short)), "missing": sorted(set(short) - set(wanted))})
        count, code, added = len(self.symbols), bytearray(), []
        number = max((int(s.raw_name[1:]) for s in self.symbols if s.raw_name[:1] == b"\xff" and s.raw_name[1:].isdigit()), default=9999)

        def symbol(raw_name, props, value, parent):
            return struct.pack("<I", 1) + raw_name + b"\n" + struct.pack("<II5I", 0, props, 0, 0, 0, 0, 0) + value + struct.pack("<i", parent)

        added.append((name.encode("ascii"), None))  # treść po poznaniu adresu; instancja ma być pierwszym nowym symbolem
        for member, key in zip(members, short):
            values = wanted[key] if member.count != 1 else [wanted[key]]
            if not isinstance(values, list) or len(values) != member.count:
                raise ZbError("invalid_params", "liczba wartości pola nie zgadza się z klasą", {"field": key, "count": member.count})
            for at, value in enumerate(values):
                target = bytes([OP_PUSHV]) + struct.pack("<I", member.index) if member.count == 1 else bytes([OP_PUSHVV]) + struct.pack("<IB", member.index, at)
                try:
                    if member.type in (T_INT, T_FUNCTION):
                        code += bytes([OP_PUSHI]) + struct.pack("<i", value) + target + bytes([OP_MOVI])
                    elif member.type == T_FLOAT:
                        code += bytes([OP_PUSHI]) + struct.pack("<f", float(value)) + target + bytes([OP_MOVF])
                    elif member.type == T_STRING:
                        text = value.encode("cp1250")
                        if any(c in text for c in b"\r\n\0"):
                            raise ValueError
                        number += 1
                        label = b"\xff%d" % number
                        code += bytes([OP_PUSHV]) + struct.pack("<I", count + len(added)) + target + bytes([OP_MOVS])
                        added.append((label, symbol(label, 1 | T_STRING << 12 | F_CONST << 16 | 1 << 22, text + b"\n", -1)))
                    else:
                        raise ValueError
                except (struct.error, ValueError, TypeError, AttributeError, OverflowError):
                    raise ZbError("invalid_params", "wartość nie pasuje do typu pola", {"field": key, "value": str(value)[:80]}) from None
        code += bytes([OP_RSR])
        added[0] = (added[0][0], symbol(added[0][0], T_INSTANCE << 12 | F_CONST << 16 | 1 << 22, struct.pack("<i", len(self.code)), owner.index))
        order = list(struct.unpack_from(f"<{count}I", self.data, 5))
        keys = [self.symbols[i].raw_name for i in order]
        if keys != sorted(keys):
            raise ZbError("invalid_dat", "tablica sortowania skryptu ma nietypową kolejność; nowej instancji nie da się bezpiecznie dopisać")
        for i, (raw_name, _) in enumerate(added):
            at = bisect.bisect_right(keys, raw_name)
            keys.insert(at, raw_name)
            order.insert(at, count + i)
        return (self.data[:1] + struct.pack("<I", len(order)) + struct.pack(f"<{len(order)}I", *order) + self.data[5 + 4 * count:self.code_offset - 4]
                + b"".join(body for _, body in added) + struct.pack("<I", len(self.code) + len(code)) + self.code + bytes(code))


def compare_fields(before, after, changes):
    """(niezgodności, skutki uboczne) między polami instancji z VM przed i po zapisie.

    Zmienione pola muszą mieć nowe wartości, pozostałe muszą być równe, z jednym wyjątkiem: pole nietknięte, które w konstruktorze jest
    kopią zmienionego (description = name), podąża za nim: jego stara wartość była równa starej wartości zmienionego pola, a nowa nowej.
    Takie pola są zwracane jako skutki uboczne, nie jako błąd."""
    wanted = {c["field"]: c for c in changes}
    problems, side_effects = [], []
    for name in sorted(set(before) | set(after)):
        old, new = before.get(name), after.get(name)
        if name.upper() in wanted:
            expect = wanted[name.upper()]["after"]
            if isinstance(expect, float):
                same = isinstance(new, (int, float)) and abs(float(new) - expect) <= 1e-6 * max(1.0, abs(expect))
            else:
                same = new == expect
            if not same:
                problems.append({"field": name, "expected": expect, "got": new})
        elif old != new:
            followers = [c for c in changes if isinstance(old, str) and c["kind"] == "string" and c["before"] == old and c["after"] == new]
            if followers:
                side_effects.append({"field": name, "follows": followers[0]["field"], "before": old, "after": new})
            else:
                problems.append({"field": name, "before": old, "after": new, "unchanged_field_differs": True})
    return problems, side_effects
