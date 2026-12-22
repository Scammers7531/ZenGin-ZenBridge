"""Kamery dialogowe silnika (_work/Data/Presets/DialogCams.zen) <-> świat ZEN.

Plik silnika to archiwum ASCII z listą obiektów zCCSCamera bez obiektu świata, więc open_world go nie czyta. wrap() zamienia go na
nieskompilowany świat ASCII z tymi samymi obiektami (do import_prefab), unwrap() robi odwrotnie. Numery obiektów są przeliczane,
bo odwołania w archiwum ([visual § 0 n]) wskazują numer obiektu w pliku."""
import re

from .errors import ZbError

FILE_NAME = "DialogCams.zen"
_OBJECT = re.compile(r"^(\s*\[[^\]\n]* )(\d+)\]$")
_HEADER = "ZenGin Archive\nver 1\nzCArchiverGeneric\nASCII\nsaveGame 0\ndate 1.1.2000 0:00:00\nuser ZenBridge\nEND\nobjects {:<9}\nEND\n\n"


def _renumber(line, shift):
    match = _OBJECT.match(line)
    if not match or line.rstrip().endswith("% 0 0]"):  # [x % 0 0] = brak obiektu
        return line
    return f"{match.group(1)}{int(match.group(2)) + shift}]"


def _objects(lines):
    return sum(1 for line in lines if _OBJECT.match(line) and not line.endswith("% 0 0]") and "\xa7" not in line)


def _body(text):
    lines = [line.rstrip("\r") for line in text.split("\n")]
    if not lines or lines[0].strip() != "ZenGin Archive" or "ASCII" not in [line.strip() for line in lines[:6]]:
        raise ZbError("invalid_file", "to nie jest archiwum ZEN w formacie ASCII")
    start = next((i for i, line in enumerate(lines) if line.startswith("[")), None)
    if start is None:
        raise ZbError("invalid_file", "archiwum nie zawiera obiektów")
    return lines[start:]


def _blocks(lines, indent):
    """Obiekty na danym poziomie wcięcia: listy wierszy od nagłówka do zamykającego []."""
    prefix, blocks, current = "\t" * indent, [], None
    for line in lines:
        if current is None:
            if line.startswith(prefix + "[%"):
                current = [line[indent:]]
            continue
        current.append(line[indent:])
        if line == prefix + "[]":
            blocks.append(current)
            current = None
    if current is not None:
        raise ZbError("invalid_file", "archiwum jest obcięte (niezamknięty obiekt)")
    return blocks


def wrap(text):
    """Archiwum kamer -> (świat ZEN ASCII, liczba kamer)."""
    blocks = _blocks(_body(text), 0)
    if not blocks or any(not block[0].startswith("[% zCCSCamera:zCVob ") for block in blocks):
        raise ZbError("invalid_file", "plik nie jest listą kamer zCCSCamera")
    count = _objects([line for block in blocks for line in block])
    out = [_HEADER.format(count + 2) + "[% oCWorld:zCWorld 64513 0]", "\t[VobTree % 0 0]", f"\t\tchilds0=int:{len(blocks)}"]
    for number, block in enumerate(blocks, 1):
        out += ["\t\t" + _renumber(line, 1) for line in block]
        out.append(f"\t\tchilds{number}=int:0")
    out += ["\t[]", "\t[WayNet % 0 0]", f"\t\t[% zCWayNet 0 {count + 1}]", "\t\t\twaynetVersion=int:1", "\t\t\tnumWaypoints=int:0", "\t\t\tnumWays=int:0",
            "\t\t[]", "\t[]", "\t[EndMarker % 0 0]", "\t[]", "[]", ""]
    return "\n".join(out), len(blocks)


def unwrap(text):
    """Świat ZEN ASCII zawierający wyłącznie kamery w korzeniu -> (archiwum kamer, liczba kamer)."""
    lines = _body(text)
    try:
        first = lines.index("\t[VobTree % 0 0]")
        last = lines.index("\t[]", first)
    except ValueError:
        raise ZbError("invalid_file", "świat nie ma drzewa obiektów") from None
    blocks = _blocks(lines[first + 1:last], 2)
    if not blocks or any(not block[0].startswith("[% zCCSCamera:zCVob ") for block in blocks):
        raise ZbError("invalid_file", "do pliku kamer dialogowych można zapisać tylko obiekty zCCSCamera")
    flat = [_renumber(line, -1) for block in blocks for line in block]
    return _HEADER.format(_objects(flat)) + "\n".join(flat) + "\n", len(blocks)
