"""Jednolity interfejs poleceń ZenBridge. Ten sam rejestr obsługuje HTTP, stdio i GUI."""
import numbers

from .errors import ZbError


def _vec3(value):
    return isinstance(value, (list, tuple)) and len(value) == 3 and all(isinstance(x, numbers.Real) and not isinstance(x, bool) for x in value)


_TYPES = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, numbers.Real) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "vec3": _vec3,
    "object": lambda v: isinstance(v, dict),
    "any": lambda v: True,
}


def _req(kind, text):
    return {"type": kind, "required": True, "description": text}


def _opt(kind, text):
    return {"type": kind, "required": False, "description": text}


ID = _req("string", "identyfikator obiektu, np. vob:12")

# nazwa polecenia -> (opis, parametry). Każde polecenie jest metodą klasy Core o tej samej nazwie.
COMMANDS = {
    "status": ("Stan programu: otwarty świat, rewizja, aktualność podglądu, backendy.", {}),
    "open_world": ("Otwiera kopię roboczą świata ZEN. Plik źródłowy nie jest zmieniany.",
                   {"path": _req("string", "ścieżka do pliku .ZEN"), "discard": _opt("boolean", "porzuć niezapisane zmiany otwartego świata")}),
    "close_world": ("Zamyka otwarty świat.", {"discard": _opt("boolean", "porzuć niezapisane zmiany")}),
    "save_world": ("Zapisuje świat do nowego pliku z weryfikacją i kopią zapasową. Zeruje historię cofania.",
                   {"name": _req("string", "nazwa zapisu bez rozszerzenia; plik powstaje w katalogu saves")}),
    "undo": ("Cofa ostatnią zmianę.", {}),
    "redo": ("Ponawia cofniętą zmianę.", {}),
    "find_objects": ("Wyszukuje obiekty po fragmencie nazwy, typie lub wizualizacji.",
                     {"name_contains": _opt("string", "fragment nazwy"), "type": _opt("string", "dokładny typ, np. zCVobLight"),
                      "visual_contains": _opt("string", "fragment nazwy wizualizacji"),
                      "limit": _opt("integer", "maks. 1000, domyślnie 100"), "offset": _opt("integer", "stronicowanie")}),
    "list_children": ("Obiekty główne świata albo bezpośrednie dzieci wskazanego obiektu.", {"id": _opt("string", "rodzic; brak = korzenie")}),
    "get_object": ("Pełny opis obiektu: pozycja, obrót, flagi, właściwości klasy.", {"id": ID}),
    "list_properties": ("Edytowalne właściwości klasy obiektu.", {"id": ID}),
    "add_object": ("Dodaje obiekt.",
                   {"type": _req("string", "klasa, np. zCVob"), "name": _req("string", "nazwa obiektu"), "position": _req("vec3", "pozycja [x,y,z]"),
                    "visual": _opt("string", "model, np. NW_NATURE_BUSH_300P.3DS"), "parent_id": _opt("string", "rodzic w hierarchii"),
                    "properties": _opt("object", "właściwości klasy")}),
    "move_object": ("Przesuwa obiekt.",
                    {"id": ID, "position": _req("vec3", "pozycja albo wektor przesunięcia"), "relative": _opt("boolean", "traktuj position jako przesunięcie"),
                     "with_children": _opt("boolean", "przesuń też potomków")}),
    "rotate_object": ("Obraca obiekt wokół osi świata.", {"id": ID, "axis": _req("vec3", "oś obrotu"), "degrees": _req("number", "kąt w stopniach")}),
    "delete_object": ("Usuwa obiekt.", {"id": ID, "recursive": _opt("boolean", "usuń także potomków")}),
    "set_property": ("Ustawia pole obiektu (name, visual, show_visual, ... albo właściwość klasy).",
                     {"id": ID, "field": _req("string", "nazwa pola"), "value": _req("any", "nowa wartość")}),
    "list_waypoints": ("Punkty WayNet.", {"name_contains": _opt("string", "fragment nazwy"), "limit": _opt("integer", "domyślnie 200")}),
    "get_waypoint": ("Punkt WayNet z listą sąsiadów.", {"name": _req("string", "nazwa punktu")}),
    "add_waypoint": ("Dodaje punkt WayNet.", {"name": _req("string", "unikalna nazwa"), "position": _req("vec3", "pozycja"), "direction": _opt("vec3", "kierunek")}),
    "set_waypoint": ("Zmienia pole punktu WayNet (name, position, direction, water_depth, under_water, in_main_list).",
                     {"name": _req("string", "nazwa punktu"), "field": _req("string", "pole"), "value": _req("any", "nowa wartość")}),
    "remove_waypoint": ("Usuwa punkt WayNet razem z jego połączeniami.", {"name": _req("string", "nazwa punktu")}),
    "connect_waypoints": ("Łączy dwa punkty WayNet.", {"a": _req("string", "pierwszy punkt"), "b": _req("string", "drugi punkt")}),
    "disconnect_waypoints": ("Rozłącza dwa punkty WayNet.", {"a": _req("string", "pierwszy punkt"), "b": _req("string", "drugi punkt")}),
    "refresh_preview": ("Wczytuje bieżącą rewizję świata do silnika Gothic II (uruchamia go w razie potrzeby).", {}),
    "set_camera": ("Ustawia kamerę podglądu.", {"position": _req("vec3", "pozycja kamery"), "target": _req("vec3", "punkt, na który kamera patrzy")}),
    "move_camera": ("Porusza kamerą względem bieżącego widoku. Wszystkie parametry są opcjonalne i domyślnie równe 0.",
                    {"forward": _opt("number", "naprzód w poziomie (ujemne: wstecz), jednostki świata"), "right": _opt("number", "w prawo (ujemne: w lewo)"),
                     "up": _opt("number", "w górę (ujemne: w dół)"), "turn": _opt("number", "obrót w prawo w stopniach (ujemne: w lewo)"),
                     "tilt": _opt("number", "pochylenie w górę w stopniach (ujemne: w dół)")}),
    "focus_object": ("Ustawia kamerę tak, aby patrzyła na obiekt.",
                     {"id": ID, "distance": _opt("number", "odległość; domyślnie z rozmiaru obiektu"), "azimuth": _opt("number", "stopnie, domyślnie 45"),
                      "elevation": _opt("number", "stopnie, domyślnie 25")}),
    "screenshot": ("Zapisuje klatkę z silnika jako PNG i podaje, czy przedstawia bieżącą rewizję.", {"name": _opt("string", "nazwa pliku bez rozszerzenia")}),
    "pick": ("Obiekt widoczny w silniku pod pikselem klatki, z identyfikatorem offline, jeśli da się go wskazać jednoznacznie.",
             {"x": _req("integer", "kolumna piksela"), "y": _req("integer", "wiersz piksela")}),
    "engine_object": ("Jak silnik widzi obiekt o danym identyfikatorze (klasa, pozycja, orientacja).", {"id": ID}),
    "engine_find": ("Obiekty o podanej nazwie w świecie wczytanym w silniku (stan z ostatniego refresh_preview).", {"name": _req("string", "nazwa obiektu")}),
    "engine_waypoint": ("Jak silnik widzi punkt WayNet (pozycja, sąsiedzi).", {"name": _req("string", "nazwa punktu")}),
    "describe": ("Katalog poleceń z parametrami.", {}),
    "shutdown": ("Kończy pracę: zamyka silnik, backend offline i program. Niezapisane zmiany przepadają.", {}),
}


def catalog():
    return {"commands": [{"command": name, "description": text, "params": params} for name, (text, params) in COMMANDS.items()]}


class Dispatcher:
    def __init__(self, core, on_shutdown=lambda: None):
        self.core = core
        self.on_shutdown = on_shutdown

    def handle(self, request):
        """Przyjmuje {"command": str, "params": {...}, "id"?: any}; zawsze zwraca obiekt odpowiedzi."""
        response = {}
        if isinstance(request, dict) and "id" in request:
            response["id"] = request["id"]
        try:
            response["result"] = self._run(request)
            response["ok"] = True
        except ZbError as e:
            response["ok"] = False
            response["error"] = e.to_json()
        except Exception as e:  # błąd programu nie może zerwać kanału agenta
            response["ok"] = False
            response["error"] = {"code": "internal_error", "message": f"{type(e).__name__}: {e}", "details": {}}
        return response

    def _run(self, request):
        if not isinstance(request, dict) or not isinstance(request.get("command"), str):
            raise ZbError("invalid_request", 'żądanie musi mieć postać {"command": "...", "params": {...}}')
        command = request["command"]
        if command not in COMMANDS:
            raise ZbError("unknown_command", "nieznane polecenie; wywołaj describe", {"command": command})
        params = request.get("params", {})
        if not isinstance(params, dict):
            raise ZbError("invalid_params", "params musi być obiektem")
        spec = COMMANDS[command][1]
        unknown = sorted(set(params) - set(spec))
        if unknown:
            raise ZbError("invalid_params", "nieznane parametry: " + ", ".join(unknown), {"unknown": unknown})
        for name, rule in spec.items():
            if name not in params or params[name] is None:
                if rule["required"]:
                    raise ZbError("invalid_params", f"brak wymaganego parametru: {name}", {"param": name})
                continue
            if not _TYPES[rule["type"]](params[name]):
                raise ZbError("invalid_params", f"parametr {name} musi mieć typ {rule['type']}", {"param": name, "type": rule["type"]})
        arguments = {k: v for k, v in params.items() if v is not None}
        if command == "describe":
            return catalog()
        if command == "shutdown":
            result = self.core.shutdown()
            self.on_shutdown()
            return result
        return getattr(self.core, command)(**arguments)
