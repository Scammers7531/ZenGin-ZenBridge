"""Jednolity interfejs poleceń ZenBridge. Ten sam rejestr obsługuje HTTP, stdio i podgląd diagnostyczny.

Rejestr składa się z trzech źródeł:
  * polecenia ZenBridge (sesja, edycja, podgląd, percepcja) - zdefiniowane tutaj, implementowane w Core;
  * polecenia backendu offline - schematy pochodzą z katalogu zenbridge-offline, klasyfikacja z catalog.py;
  * polecenia symulacji w silniku - z catalog.ENGINE.
"""
import numbers

from . import catalog as backends
from .errors import ZbError


def _is_number(x):
    return isinstance(x, numbers.Real) and not isinstance(x, bool)


def _vector(length):
    return lambda v: isinstance(v, (list, tuple)) and len(v) == length and all(_is_number(x) for x in v)


_TYPES = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": _is_number,
    "boolean": lambda v: isinstance(v, bool),
    "vec3": _vector(3),
    "mat9": _vector(9),
    "array": lambda v: isinstance(v, (list, tuple)),
    "object": lambda v: isinstance(v, dict),
    "any": lambda v: True,
}


def _req(kind, text):
    return {"type": kind, "required": True, "description": text}


def _opt(kind, text):
    return {"type": kind, "required": False, "description": text}


ID = _req("string", "identyfikator obiektu, np. vob:12")


def _selection():
    return {"ids": _opt("array", "identyfikatory ścian"), "material": _opt("string", "ściany o tym materiale"),
            "box_min": _opt("vec3", "ściany w całości w bryle: narożnik minimalny"), "box_max": _opt("vec3", "narożnik maksymalny")}

# Polecenia ZenBridge: grupa -> {nazwa: (opis, parametry)}. Każde jest metodą klasy Core o tej samej nazwie.
ZENBRIDGE = {
    "worldbuilder": {
        "wb_types": ("Rodzaje światów, które umie zaplanować WorldBuilder, z parametrami i zakresami.", {}),
        "wb_plan": ("Planuje świat ze specyfikacji, bez zmiany otwartego świata: siatka, obiekty, WayNet, sektory, problemy. Ok. 2 minuty; postęp w operation_progress. To samo ziarno daje ten sam plan.",
                    {"spec": _req("object", "np. {\"type\": \"island\", \"seed\": 11}; pola i zakresy: wb_types")}),
        "wb_plan_view": ("Mapa planu z góry jako PNG: rzeźba, woda, WayNet i budowle. Nie wymaga gry.",
                         {"plan": _req("string", "identyfikator z wb_plan"), "name": _opt("string", "nazwa obrazu"), "size": _opt("integer", "bok obrazu w pikselach, domyślnie 640")}),
        "wb_apply": ("Tworzy zaplanowany świat w pustym świecie (new_world): kompiluje siatkę w silniku, liczy światło i dodaje obiekty oraz WayNet. Jedna rewizja i jedno undo; po błędzie świat się nie zmienia.",
                     {"plan": _req("string", "identyfikator z wb_plan"), "lighting": _opt("string", "none, vertex, low (domyślnie), mid albo hi"), "timeout": _opt("integer", "limit czasu etapu w sekundach")}),
        "wb_check": ("Porównuje otwarty świat z planem: sektory, liczby obiektów i punktów, spójność WayNetu, diagnostyka.", {"plan": _req("string", "identyfikator z wb_plan")}),
        "wb_playtest": ("Postać przechodzi w silniku z osady do każdego pomieszczenia i podziemia. Wymaga aktualnego podglądu; ok. 8 minut dla całej wyspy.",
                        {"plan": _req("string", "identyfikator z wb_plan"), "goals": _opt("array", "tylko te cele (goals z wb_plan)")}),
        "wb_openings": ("Szuka w istniejących budynkach miejsc na okno albo drzwi: pełny mur, wolna przestrzeń po obu stronach, przy drzwiach także podłoże na zbliżonym poziomie. Najpierw miejsca niezastawione; blocked_by wymienia obiekty do przesunięcia. Wymaga geometry_open. Nic nie zmienia.",
                        {"kind": _opt("string", "window (domyślnie, 100 × 110) albo door (160 × 240)"), "sector": _opt("string", "nazwa pomieszczenia"), "near": _opt("vec3", "punkt [x,y,z], gdy nie znasz sektora"),
                         "radius": _opt("number", "zasięg od near, domyślnie 2000"), "limit": _opt("integer", "najwięcej miejsc, domyślnie 10")}),
        "wb_cut_opening": ("Wycina w warsztacie znalezione okno albo drzwi: ościeże i para portali. geometry_undo cofa, compile_geometry zapisuje w świecie.", {"place": _req("string", "identyfikator z ostatniego wb_openings")}),
        "wb_fragment": ("Wycina z innego świata budynek wokół wskazanego pomieszczenia: siatkę z portalami, obiekty z rodzicami, WayNet. Zwraca listę zależności, które zostałyby zerwane. Otwarty świat się nie zmienia.",
                        {"path": _req("string", "plik .ZEN źródła"), "sector": _req("string", "nazwa pomieszczenia (błąd podaje dostępne)"), "include": _opt("array", "nazwy obiektów spoza budynku, które też mają być przeniesione, np. dźwignia"),
                         "margin": _opt("number", "zapas wokół pomieszczenia na mury i okap, domyślnie 140")}),
        "wb_transplant": ("Stawia fragment w otwartym świecie: wyrównuje grunt, łączy go z murami, dodaje obiekty i WayNet, kompiluje. Jedna rewizja i jedno undo; po błędzie świat się nie zmienia.",
                          {"fragment": _req("string", "identyfikator z wb_fragment"), "position": _req("array", "[x, z] na gruncie albo [x, y, z]"), "yaw": _opt("number", "obrót w stopniach"),
                           "waypoint_prefix": _opt("string", "przedrostek nazw waypointów, gdy się powtarzają"), "lighting": _opt("string", "none, vertex, low (domyślnie), mid albo hi"), "timeout": _opt("integer", "limit czasu etapu w sekundach")}),
        "library_build": ("Dodaje do lokalnej biblioteki dowolny świat ZEN: z gry, moda albo własny. Wylicza materiały, nachylenia, budowę domów, detale, światło, roślinność i WayNet. Zapisuje same statystyki, bez geometrii; plik źródłowy się nie zmienia. Kilka minut dla dużego świata.",
                          {"path": _req("string", "plik .ZEN"), "label": _opt("string", "nazwa wpisu, np. VELAYA; domyślnie nazwa pliku")}),
        "library_remake": ("Bada, jak przebudowano mapę: porównuje świat z pierwowzorem (np. moda na bazie NEWWORLD) i podaje, ile powierzchni zostało, co przemalowano, doszyto i dodano. Oba pliki zostają bez zmian. Kilka minut.",
                           {"base": _req("string", "plik .ZEN pierwowzoru"), "path": _req("string", "plik .ZEN przebudowanego świata")}),
        "library_compare": ("Zestawia te same miary kilku światów z biblioteki, np. moda z oryginałem.", {"entries": _req("array", "od 2 do 12 wpisów z library_query")}),
        "library_query": ("Odczytuje bibliotekę reguł. Bez parametrów: lista wpisów.",
                          {"entry": _opt("string", "wpis z library_build"), "section": _opt("string", "geometry, architecture, nature, rooms albo waynet"), "material": _opt("string", "reguły jednego materiału")}),
    },
    "session": {
        "status": ("Stan programu: otwarty świat, rewizja, aktualność podglądu, backendy.", {}),
        "open_world": ("Otwiera kopię roboczą świata ZEN. Plik źródłowy nie jest zmieniany.",
                       {"path": _req("string", "ścieżka do pliku .ZEN"), "discard": _opt("boolean", "porzuć niezapisane zmiany otwartego świata")}),
        "new_world": ("Tworzy pusty świat (bez siatki i obiektów) i otwiera go. Dalej: geometry_open z empty=true, geometry_*, compile_geometry, save_world.",
                      {"name": _req("string", "nazwa świata (litery, cyfry, _ i -)"), "discard": _opt("boolean", "porzuć niezapisane zmiany otwartego świata")}),
        "recover_session": ("Odtwarza niezapisany świat z historią cofania po awarii albo zabiciu programu. status pokazuje recoverable, gdy jest co odtworzyć.", {"discard": _opt("boolean", "porzuć niezapisane zmiany otwartego teraz świata")}),
        "close_world": ("Zamyka otwarty świat.", {"discard": _opt("boolean", "porzuć niezapisane zmiany")}),
        "save_world": ("Zapisuje świat do nowego pliku z weryfikacją i kopią zapasową. Historia cofania zostaje. Świat odczytany ze stratami wymaga accept_source_losses.",
                       {"name": _req("string", "nazwa zapisu bez rozszerzenia; plik powstaje w katalogu saves"),
                        "format": _opt("string", "binsafe (domyślnie, jak oryginalne światy) | binary | ascii (eksperymentalny, liczby do 6 miejsc)"),
                        "allow_class_loss": _opt("boolean", "zapisz bez obiektów klas, których ZenKit nie zna, gdy nie da się ich zachować bajt w bajt (zmieniona struktura świata, format inny niż BIN_SAFE); obiekty nieznanych klas z pliku BIN_SAFE są zachowywane bez tej zgody; domyślnie false"),
                        "uncompiled": _opt("boolean", "zapisz sam świat VObów bez siatki i BSP (jak SAVE_ZEN_UC w Spacerze); świat w sesji zostaje skompilowany; domyślnie false"),
                        "final": _opt("boolean", "zapis wydania: odmowa, gdy oświetlenie przeliczono tylko regionalnie; domyślnie false")}),
        "source_integrity": ("Czy plik świata odczytano bez strat: błędy parsera, klasy odczytane częściowo i niezależne porównanie surowych pól. Przy stratach podaje ich listę i skrót accept_loss.", {}),
        "accept_source_losses": ("Świadoma zgoda na utratę dokładnie tych danych, które wymienia source_integrity. Bez niej zapis, podgląd, kompilacja i kopiowanie są odrzucane.",
                                 {"accept_loss": _req("string", "skrót accept_loss z source_integrity, open_world albo z błędu odmowy")}),
        "undo": ("Cofa ostatnią zmianę.", {}),
        "redo": ("Ponawia cofniętą zmianę.", {}),
        "history_log": ("Dziennik zmian sesji: kto (gui, stdio, api), jakim poleceniem, kiedy i w której rewizji. Wspólny dla GUI i agentów; since pozwala odczytać tylko nowe wpisy.",
                        {"limit": _opt("integer", "ile ostatnich wpisów (domyślnie 50, maks. 500)"), "since": _opt("integer", "tylko wpisy o seq większym od podanego")}),
        "compare_with": ("Zestaw zmian między innym plikiem świata (baza) a bieżącą rewizją. Niczego nie zmienia.",
                         {"path": _req("string", "plik .ZEN traktowany jako baza"), "include_waynet": _opt("boolean", "uwzględnij WayNet (domyślnie true)")}),
        "describe": ("Katalog poleceń. Bez parametrów: wszystkie grupy z opisami. group: polecenia grupy z parametrami. command: jedno polecenie.",
                     {"group": _opt("string", "nazwa grupy"), "command": _opt("string", "nazwa polecenia")}),
        "shutdown": ("Kończy pracę: zamyka silnik, backend offline i program. Niezapisane zmiany przepadają.", {}),
    },
    "objects": {
        "find_objects": ("Wyszukuje obiekty po fragmencie nazwy, typie lub wizualizacji. Wyszukiwanie przestrzenne: find_near, find_in_box.",
                         {"name_contains": _opt("string", "fragment nazwy"), "type": _opt("string", "dokładny typ, np. zCVobLight"),
                          "visual_contains": _opt("string", "fragment nazwy wizualizacji"),
                          "limit": _opt("integer", "maks. 1000, domyślnie 100"), "offset": _opt("integer", "stronicowanie"),
                          "types": _opt("array", "lista klas (suma wyników)"),
                          "category": _opt("string", "kategoria jak w Spacerze: lights, sounds, mobs, triggers, movers, zones, particles, items, markers, cameras"),
                          "where": _opt("array", 'warunki na polach [{"field": "range", "op": ">", "value": 1000}]; op: ==, !=, contains, regex, >, <, >=, <=; pola: właściwości klasy oraz name, visual, position... (z category sprawdza najwyżej 3000 obiektów; z filter bez tego limitu)'),
                          "filter": _opt("string", "filtr zaznaczania Spacera: all, without_movers, items, vobs, freepoints, mobs, dynamic_collision, interactive_mobs, lights, sounds, without_particles, invisible, without_decals, decals, particles, triggers, zones, music_zones, only_zcvob, zcvob_and_mobs, movers"),
                          "derived": _opt("boolean", "type i types obejmują też klasy pochodne, np. oCMobInter z drzwiami i skrzyniami"),
                          "name_regex": _opt("string", "wyrażenie regularne dla nazwy"), "visual_regex": _opt("string", "wyrażenie regularne dla wizualizacji"),
                          "has_children": _opt("boolean", "tylko obiekty z dziećmi (true) albo bez (false)"),
                          "contains_item": _opt("string", "skrzynie, w których jest przedmiot o tej instancji (fragment)"),
                          "box": _opt("object", '{"min": [x,y,z], "max": [x,y,z]}: pozycja w bryle'), "sphere": _opt("object", '{"center": [x,y,z], "radius": r}')}),
        "list_children": ("Obiekty główne świata albo bezpośrednie dzieci wskazanego obiektu.", {"id": _opt("string", "rodzic; brak = korzenie")}),
        "get_object": ("Pełny opis obiektu: pozycja, obrót, flagi, właściwości klasy.", {"id": ID}),
        "list_properties": ("Edytowalne właściwości klasy obiektu.", {"id": ID}),
        "list_classes": ("Klasy VOb możliwe do utworzenia przez add_object. Bez name: lista klas; z name: właściwości klasy.",
                         {"name": _opt("string", "nazwa klasy, np. zCMover; bez niej lista wszystkich")}),
        "add_object": ("Dodaje obiekt.",
                       {"type": _req("string", "klasa, np. zCVob"), "name": _opt("string", "nazwa obiektu; może być pusta (jak większość dekoracji w oryginalnych światach)"), "position": _opt("vec3", "pozycja [x,y,z]; zamiast niej można podać at"),
                        "at": _opt("object", 'wskazanie w widoku zamiast position: {"pixel": [x, y]} (punkt powierzchni pod pikselem) albo {"camera_distance": d} (przed kamerą); wymaga podglądu'),
                        "visual": _opt("string", "model, np. NW_HARBOUR_BARREL_01.3DS"), "parent_id": _opt("string", "rodzic w hierarchii"),
                        "properties": _opt("object", "właściwości klasy oraz pola bazowe cd_static, cd_dynamic, vob_static, show_visual i bbox {min,max}"),
                        "yaw": _opt("number", "obrót wokół pionu w stopniach"),
                        "rotation": _opt("mat9", "pełna macierz obrotu 3x3 wierszami (zamiast yaw)"),
                        "defaults": _opt("boolean", "wartości domyślne silnika dla klasy (światło włączone i statyczne, wyzwalacz reagujący, dźwięk 100/1200, mover odblokowany, kolizje jak w oryginalnych światach, bbox z modelu statycznego); domyślnie true; false = zera ZenKit")}),
        "mover_key": ("Edytuje klatki kluczowe movera: add (na końcu), insert (przed index), remove, set. Pozycje bezwzględne, rotacja jako kwaternion [x,y,z,w] (domyślnie bez obrotu). Stan w grze: engine_mover_state.",
                      {"id": ID, "op": _req("string", "add | insert | remove | set"), "index": _opt("integer", "numer klatki od 0 (insert, remove, set)"),
                       "position": _opt("vec3", "pozycja klatki"), "rotation": _opt("array", "kwaternion [x,y,z,w]")}),
        "mover_edit_key": ("Klucze movera z jego bieżącego położenia, jak przyciski Spacera: insert_after, insert_before i overwrite względem index, clear usuwa wszystkie. Mover ma stać tam, gdzie ma być klucz: przesuń go przedtem przez move_object z keep_keyframes=true (bez tego klucze przesuwają się razem z nim) albo podaj position.",
                           {"id": ID, "op": _req("string", "insert_after | insert_before | overwrite | clear"), "index": _opt("integer", "klucz odniesienia od 0; niepotrzebny, gdy mover nie ma kluczy"),
                            "position": _opt("vec3", "pozycja klucza zamiast bieżącej"), "rotation": _opt("array", "kwaternion [x,y,z,w] zamiast bieżącego obrotu")}),
        "camera_path": ("Tor kamery fabularnej między klatkami: próbki pozycji, celu, FOV i przechyłu, długość, prędkość oraz miejsca, w których kamera przechodzi przez geometrię.",
                        {"id": ID, "samples": _opt("integer", "liczba próbek 2..500, domyślnie 25"), "check_collisions": _opt("boolean", "sprawdź przejście przez ściany (domyślnie true)")}),
        "camera_set_frame": ("Zmienia pola jednej klatki kamery fabularnej: position, rotation, time, roll_angle, fov_scale, motion_type, tension, bias, continuity, time_scale, time_fixed.",
                             {"id": ID, "index": _req("integer", "numer klatki od 0"), "changes": _req("object", '{"pole": wartość}'), "target": _opt("boolean", "true = klatka celu")}),
        "camera_retime": ("Rozkłada klatki kamery w nowym czasie ujęcia: scale (te same proporcje), even (równe odstępy), distance (stała prędkość na torze).",
                          {"id": ID, "total_time": _req("number", "czas ujęcia w sekundach"), "mode": _opt("string", "scale (domyślnie), even albo distance")}),
        "trigger_volume": ("Ustawia bryłę triggera albo strefy: size z opcjonalnym center albo around, czyli otoczenie wskazanych obiektów.",
                           {"id": ID, "center": _opt("vec3", "środek; domyślnie pozycja obiektu"), "size": _opt("vec3", "rozmiar [x,y,z]"), "around": _opt("array", "identyfikatory obiektów, które bryła ma objąć"),
                            "margin": _opt("number", "margines, domyślnie 0")}),
        "trigger_test": ("Które triggery zareagują w danym miejscu na gracza, NPC albo obiekt i dlaczego pozostałe nie. Liczone z danych świata; potwierdzenie w grze: engine_hero_teleport i engine_trigger_state.",
                         {"position": _req("vec3", "miejsce (stopy postaci)"), "actor": _opt("string", "pc (domyślnie), npc albo object"), "radius": _opt("number", "promień postaci, domyślnie 40"),
                          "height": _opt("number", "wysokość postaci, domyślnie 180")}),
        "trigger_chain": ("Kolejność zdarzeń po wyzwoleniu obiektu: cele z opóźnieniami, brakujące nazwy celów i pętle.", {"id": ID, "limit": _opt("integer", "maks. liczba kroków, domyślnie 100")}),
        "merge_world": ("Dołącza obiekty i WayNet innego świata (Merge ZEN w Spacerze). Jedna rewizja. Siatkę dołącza geometry_import_world.",
                        {"path": _req("string", "plik .ZEN"), "offset": _opt("vec3", "przesunięcie"), "objects": _opt("boolean", "domyślnie true"), "waynet": _opt("boolean", "domyślnie true"),
                         "waypoint_prefix": _opt("string", "przedrostek nazw waypointów; wymagany, gdy nazwy się powtarzają")}),
        "world_asset_manifest": ("Wszystkie zasoby używane przez świat: modele, tekstury, dźwięki, efekty; z którego archiwum pochodzą i których brakuje. Wymaga asset_mount_game.",
                                 {"limit": _opt("integer", "maks. liczba pozycji, domyślnie 2000; brakujące są pierwsze")}),
        "vob_catalog": ("Katalog obiektów Spacera (vobcatalog_spacernet.txt): grupy i modele z ustawieniami kolizji. Każdy wpis ma gotowe parametry dla add_object.",
                        {"path": _req("string", "plik katalogu"), "group": _opt("string", "tylko ta grupa")}),
        "vob_catalog_export": ("Zapisuje modele wskazanych obiektów jako katalog Spacera w katalogu exports.",
                               {"output": _req("string", "ścieżka względna do katalogu exports, .txt"), "group": _req("string", "nazwa grupy (bez średnika)"), "ids": _req("array", "identyfikatory obiektów")}),
        "mod_list": ("Mody w instalacji gry: pliki .ini, archiwa .mod, świat startowy. Tylko odczyt.", {"game_dir": _opt("string", "katalog gry; domyślnie kopia testowa")}),
        "mod_build": ("Składa mod z zapisanego świata i dodatkowych zasobów: archiwum .mod i plik .ini dla GothicStartera, w exports/mods. Niczego nie instaluje w grze.",
                      {"name": _req("string", "nazwa moda (litery, cyfry, _ i -)"), "world": _req("string", "zapisany świat, np. path z save_world"), "files": _opt("array", "skompilowane zasoby do dołączenia (.TEX, .MRM, .WAV, .DAT...)"),
                       "title": _opt("string", "tytuł w GothicStarterze"), "version": _opt("string", "domyślnie 1.0"), "authors": _opt("string", "autorzy"), "description": _opt("string", "opis"),
                       "player": _opt("string", "instancja bohatera, domyślnie PC_HERO"), "world_path": _opt("string", "miejsce świata w Worlds, np. NewWorld\\\\NewWorld.zen, żeby zastąpić oryginalny"),
                       "allow_regional_light": _opt("boolean", "złóż mod mimo oświetlenia przeliczonego tylko regionalnie; domyślnie false")}),
        "light_presets_import_engine": ("Wczytuje presety świateł z LIGHTPRESETS.ZEN silnika (domyślnie z kopii gry) do biblioteki presetów sesji; potem light_preset_apply.",
                                        {"path": _opt("string", "inny plik LIGHTPRESETS.ZEN"), "overwrite": _opt("boolean", "nadpisz presety o tych samych nazwach")}),
        "light_presets_export_engine": ("Zapisuje presety sesji w formacie silnika (archiwum ZEN ASCII) w katalogu exports; nie zmienia plików gry.",
                                        {"name": _opt("string", "nazwa pliku w exports, domyślnie LIGHTPRESETS.ZEN")}),
        "camera_presets_import": ("Dodaje do świata kamery dialogowe silnika (DialogCams.zen, domyślnie z kopii gry) jako obiekty zCCSCamera, do edycji zwykłymi poleceniami; wygodnie w osobnym świecie (new_world). Zapis: camera_presets_export.",
                                  {"path": _opt("string", "inny plik kamer w formacie DialogCams.zen")}),
        "camera_presets_export": ("Zapisuje kamery zCCSCamera ze świata do pliku w formacie DialogCams.zen w katalogu exports i sprawdza go ponownym odczytem; nie zmienia plików gry.",
                                  {"ids": _opt("array", "kamery do zapisania; domyślnie wszystkie o nazwie zaczynającej się od DIALOGCAM"), "name": _opt("string", "nazwa pliku w exports, domyślnie DialogCams.zen")}),
        "camera_frame_from_view": ("Dodaje klatkę kluczową kamery fabularnej (zCCSCamera) z bieżącego widoku podglądu: pozycja i obrót kamery albo, z target=true, punkt, na który patrzy.",
                                   {"id": ID, "target": _opt("boolean", "klatka celu zamiast klatki pozycji"), "time": _opt("number", "czas klatki; domyślnie sekunda po poprzedniej"),
                                    "index": _opt("integer", "miejsce wstawienia (domyślnie na końcu)")}),
        "check_world_textures": ("Sprawdza, czy tekstury materiałów świata (i tekstury detali) istnieją w zamontowanym katalogu zasobów; wymaga asset_mount_game.",
                                 {"limit": _opt("integer", "limit listy brakujących (domyślnie 100)")}),
        "container_set_items": ("Ustawia zawartość skrzyni (oCMobContainer) jako listę przedmiotów; nazwy instancji sprawdzi check_spacer_rules po script_load_dir.",
                                {"id": ID, "items": _req("array", 'lista {"instance": "ITFO_APPLE", "count": 3} (count domyślnie 1); pusta lista czyści skrzynię')}),
        "move_object": ("Przesuwa obiekt.",
                        {"id": ID, "position": _req("vec3", "pozycja albo wektor przesunięcia"), "relative": _opt("boolean", "traktuj position jako przesunięcie"),
                         "with_children": _opt("boolean", "przesuń też potomków"), "keep_keyframes": _opt("boolean", "mover: jego klucze zostają na miejscu; tak przygotowuje się kolejny klucz dla mover_edit_key")}),
        "rotate_object": ("Obraca obiekt wokół osi świata. Uwaga: obrót movera (zCMover) obraca też jego klatki kluczowe wokół pozycji movera.", {"id": ID, "axis": _req("vec3", "oś obrotu"), "degrees": _req("number", "kąt w stopniach"),
                           "keep_keyframes": _opt("boolean", "mover: jego klucze zostają na miejscu; tak przygotowuje się kolejny klucz dla mover_edit_key")}),
        "delete_object": ("Usuwa obiekt.", {"id": ID, "recursive": _opt("boolean", "usuń także potomków")}),
        "convert_object": ("Zmienia klasę obiektu (VOb) i zachowuje identyfikator, pozycję oraz dzieci. Pola, których nowa klasa nie ma, "
                           "są odrzucane tylko po zgodzie allow_loss=true. Cofnięcie (undo) przywraca poprzednią klasę.",
                           {"id": ID, "type": _req("string", "nowa klasa, np. zCVobLight albo zCVob"),
                            "allow_loss": _opt("boolean", "zgoda na odrzucenie pól, których nowa klasa nie ma (domyślnie false)")}),
        "set_property": ("Ustawia pole obiektu: name, preset_name, visual, show_visual, cd_static, cd_dynamic, vob_static, position, rotation, bbox ({min,max} we współrzędnych świata) albo właściwość klasy (list_properties, list_classes).",
                         {"id": ID, "field": _req("string", "nazwa pola"), "value": _req("any", "nowa wartość")}),
        "copy_from_world": ("Kopiuje obiekty z innego pliku świata do bieżącego. Jedna rewizja.",
                            {"path": _req("string", "plik .ZEN ze źródłowymi obiektami"), "ids": _req("array", "identyfikatory obiektów w tamtym świecie"),
                             "offset": _opt("vec3", "przesunięcie kopii"), "parent_id": _opt("string", "rodzic w bieżącym świecie")}),
    },
    "scripts": {
        "spawn_groups": ("Grupy funkcji spawnu (zakładka Spawn Spacera) z pliku spawnlist_spacernet.txt (format SpacerNET: pierwsza linia nazwy grup rozdzielone ';', dalej 'grupa;funkcja'). Domyślny plik: katalog work programu.",
                         {"path": _opt("string", "inny plik, np. _work/tools/spawnlist_spacernet.txt kopii gry (względny od katalogu programu)")}),
        "spawn_group_set": ("Tworzy albo zastępuje grupę funkcji spawnu i zapisuje plik spawnlist_spacernet.txt.",
                            {"group": _req("string", "nazwa grupy (bez ';')"), "functions": _req("array", "nazwy funkcji skryptu, np. [\"STARTUP_NEWWORLD\"]"),
                             "path": _opt("string", "inny plik spawnlist_spacernet.txt")}),
        "spawn_group_delete": ("Usuwa grupę funkcji spawnu z pliku.", {"group": _req("string", "nazwa grupy"), "path": _opt("string", "inny plik spawnlist_spacernet.txt")}),
        "spawn_collect": ("Zakładka Spawn: uruchamia funkcje grupy (albo podane w functions) w VM skryptów i zwraca punkty otwartego świata z NPC i przedmiotami, które skrypt tam wstawia "
                          "(Wld_InsertNpc/Wld_InsertItem), z pozycjami. Wymaga script_load (GOTHIC.DAT). Nic nie zmienia; w grze wstawia engine_npc_spawn.",
                          {"group": _opt("string", "grupa z pliku spawnlist_spacernet.txt"), "functions": _opt("array", "funkcje do uruchomienia zamiast grupy"),
                           "dat": _opt("string", "plik .DAT ze skryptami"), "path": _opt("string", "inny plik spawnlist_spacernet.txt")}),
        "script_patch_dat": ("Zapis zmienionych pól instancji skryptu (np. efektu C_PARTICLEFX) do NOWEGO pliku .DAT w katalogu exports, bez kompilatora Daedalus: "
                             "podmienia liczby i teksty w konstruktorze instancji. Zweryfikowany maszyną wirtualną (script_instance na nowym pliku); pole nieprzypisywane "
                             "w konstruktorze albo prototyp nie są obsługiwane. Z new_instance tworzy nowy efekt wzorowany na instance (tu wolno zmienić każde pole). Plików gry nie zmienia; wynik trzeba skopiować do kopii testowej pod nazwą oryginału.",
                             {"instance": _req("string", "nazwa instancji, np. FIRE"), "overrides": _opt("object", "{POLE: wartość}: liczba całkowita, liczba albo tekst zależnie od pola; wymagane bez new_instance"),
                              "new_instance": _opt("string", "nazwa nowej instancji; instance jest wtedy tylko wzorem i się nie zmienia"),
                              "output": _opt("string", "nazwa nowego pliku w katalogu exports (domyślnie <plik>_<instancja>_patched.DAT)"),
                              "dat": _opt("string", "wczytany skrypt, domyślnie PARTICLEFX.DAT")}),
    },
    "waynet_basic": {
        "list_waypoints": ("Punkty WayNet.", {"name_contains": _opt("string", "fragment nazwy"), "limit": _opt("integer", "domyślnie 200")}),
        "get_waypoint": ("Punkt WayNet z listą sąsiadów.", {"name": _req("string", "nazwa punktu")}),
        "add_waypoint": ("Dodaje punkt WayNet. Bez name nazwa powstaje automatycznie (prefix + numer); connect_nearest łączy go z najbliższymi punktami.",
                         {"name": _opt("string", "unikalna nazwa; bez niej: prefix_001, prefix_002, ..."), "position": _req("vec3", "pozycja"), "direction": _opt("vec3", "kierunek"),
                          "prefix": _opt("string", "przedrostek automatycznej nazwy, domyślnie WP_ZB"),
                          "connect_nearest": _opt("integer", "połącz z tyloma najbliższymi punktami (0..8, domyślnie 0); każde połączenie to osobny krok undo"),
                          "max_distance": _opt("number", "z connect_nearest: nie łącz z punktami dalszymi niż tyle")}),
        "set_waypoint": ("Zmienia pole punktu WayNet (name, position, direction, water_depth, under_water, in_main_list).",
                         {"name": _req("string", "nazwa punktu"), "field": _req("string", "pole"), "value": _req("any", "nowa wartość")}),
        "remove_waypoint": ("Usuwa punkt WayNet razem z jego połączeniami.", {"name": _req("string", "nazwa punktu")}),
        "connect_waypoints": ("Łączy dwa punkty WayNet.", {"a": _req("string", "pierwszy punkt"), "b": _req("string", "drugi punkt")}),
        "disconnect_waypoints": ("Rozłącza dwa punkty WayNet.", {"a": _req("string", "pierwszy punkt"), "b": _req("string", "drugi punkt")}),
    },
    "preview": {
        "refresh_preview": ("Doprowadza podgląd w silniku do bieżącej rewizji. Proste zmiany są nanoszone na żywo (ułamek sekundy), pozostałe przez pełne wczytanie świata. Uruchamia grę w razie potrzeby.",
                            {"full": _opt("boolean", "wymuś pełne wczytanie świata")}),
        "engine_load_check": ("Sprawdza, czy silnik wczytuje zapisany plik ZEN bez błędów: uruchamia grę z włączonym dziennikiem i zwraca jego komunikaty Fault i Fatal oraz okna błędu. Zwykły podgląd ich nie pokazuje, bo bez dziennika gra je przemilcza, a u kogoś innego mogą zatrzymać ładowanie. ok=true tylko przy status=passed; status=unverified oznacza brak dowodu (np. dziennik silnika nie działa), a nie dobry świat. Wynik podaje SHA-256 sprawdzonego pliku. Oryginału nie zmienia. Zamyka podgląd; ok. minuty.",
                              {"path": _opt("string", "plik .ZEN; bez niego plik z ostatniego save_world albo open_world (przy niezapisanych zmianach: odmowa unsaved_changes)")}),
        "set_camera": ("Ustawia kamerę podglądu.", {"position": _req("vec3", "pozycja kamery"), "target": _req("vec3", "punkt, na który kamera patrzy")}),
        "move_camera": ("Porusza kamerą względem bieżącego widoku. Wszystkie parametry są opcjonalne i domyślnie równe 0.",
                        {"forward": _opt("number", "naprzód w poziomie (ujemne: wstecz), jednostki świata"), "right": _opt("number", "w prawo (ujemne: w lewo)"),
                         "up": _opt("number", "w górę (ujemne: w dół)"), "turn": _opt("number", "obrót w prawo w stopniach (ujemne: w lewo)"),
                         "tilt": _opt("number", "pochylenie w górę w stopniach (ujemne: w dół)")}),
        "focus_object": ("Ustawia kamerę tak, aby patrzyła na obiekt, z zadanego kierunku. Bez szukania widoku: do tego jest frame_view.",
                         {"id": ID, "distance": _opt("number", "odległość; domyślnie z rozmiaru obiektu"), "azimuth": _opt("number", "stopnie, domyślnie 45"),
                          "elevation": _opt("number", "stopnie, domyślnie 25")}),
        "screenshot": ("Zapisuje klatkę z silnika jako PNG i podaje, czy przedstawia bieżącą rewizję.", {"name": _opt("string", "nazwa pliku bez rozszerzenia")}),
        "set_resolution": ("Zmienia rozdzielczość klatek. Kończy działającą grę; nowa rozdzielczość obowiązuje od następnego refresh_preview.",
                           {"width": _req("integer", "szerokość w pikselach"), "height": _req("integer", "wysokość w pikselach")}),
    },
    "perception": {
        "observe": ("Klatka z opisem: plik PNG, parametry kamery, rozdzielczość, rewizje oraz lista obiektów widocznych w kadrze z identyfikatorami, udziałem w kadrze, prostokątem w pikselach i odległością.",
                    {"name": _opt("string", "nazwa pliku PNG bez rozszerzenia"), "columns": _opt("integer", "kolumny siatki próbek, domyślnie 96"),
                     "rows": _opt("integer", "wiersze siatki próbek, domyślnie 54"), "max_objects": _opt("integer", "ile obiektów wypisać, domyślnie 60")}),
        "pick": ("Co jest pod pikselem klatki: obiekt z identyfikatorem albo geometria świata z punktem, normalną i materiałem.",
                 {"x": _req("integer", "kolumna piksela"), "y": _req("integer", "wiersz piksela, 0 u góry"),
                  "filter": _opt("string", "tylko obiekty tego rodzaju (nazwy jak filter w find_objects, np. lights, triggers), także niewidoczne; zwraca wszystkie pod pikselem")}),
        "project_points": ("Gdzie na klatce leżą podane punkty świata (odwrotność pick).", {"points": _req("array", "lista punktów [[x,y,z], ...]")}),
        "object_visibility": ("Czy obiekt jest faktycznie widoczny z bieżącej kamery, czy zasłonięty albo poza kadrem. Mierzone na pikselach: klatka z obiektem i bez niego.", {"id": ID}),
        "measure_object": ("Rozmiar, orientacja i bryła obiektu odczytane z silnika.", {"id": ID}),
        "frame_view": ("Automatyczny kadr na obiekty albo obszar: próbuje kilku kierunków i wybiera ten, w którym cel jest najmniej zasłonięty. Ustawia kamerę.",
                       {"ids": _opt("array", "identyfikatory obiektów"), "box_min": _opt("vec3", "albo obszar: narożnik minimalny"), "box_max": _opt("vec3", "albo obszar: narożnik maksymalny"),
                        "azimuths": _opt("integer", "liczba kierunków do sprawdzenia, domyślnie 8")}),
        "camera_view": ("Ustawia kamerę podglądu tam, gdzie kamera fabularna jest w danej chwili (time) albo na danej klatce (key).",
                        {"id": ID, "time": _opt("number", "sekunda ujęcia"), "key": _opt("integer", "numer klatki pozycji od 0")}),
        "annotate_view": ("Zrzut z naniesionymi danymi świata: bryły obiektów z identyfikatorami, WayNet, freepointy, tory kamer i moverów, triggery, strefy, zasięgi świateł. Linie są widoczne przez ściany.",
                          {"layers": _opt("array", "bbox, waynet, freepoints, cameras, movers, triggers, lights, zones; domyślnie bbox i waynet"), "ids": _opt("array", "tylko te obiekty zamiast wszystkich brył"),
                           "radius": _opt("number", "promień od kamery, domyślnie 3000"), "labels": _opt("boolean", "podpisy, domyślnie true"), "name": _opt("string", "nazwa pliku PNG bez rozszerzenia")}),
        "preview_model": ("Renderuje model w silniku bez dodawania go do świata; zwraca PNG i rozmiary modelu.",
                          {"visual": _req("string", "nazwa modelu, np. NW_HARBOUR_BARREL_01.3DS"), "yaw": _opt("number", "obrót wokół pionu w stopniach"),
                           "name": _opt("string", "nazwa pliku PNG bez rozszerzenia")}),
        "evaluate_placement": ("Ocena miejsca dla modelu przed dodaniem go: podłoże i nachylenie, pozycja po postawieniu na podłożu, przecięcia z obiektami, odstępy od ścian, wysokość do sufitu.",
                               {"visual": _req("string", "nazwa modelu"), "position": _req("vec3", "proponowana pozycja; y służy jako punkt startu szukania podłoża"),
                                "yaw": _opt("number", "obrót wokół pionu w stopniach"), "snap_to_ground": _opt("boolean", "postaw na podłożu (domyślnie true)"),
                                "ignore_ids": _opt("array", "obiekty pomijane przy kolizjach, np. ten, który właśnie przestawiasz")}),
    },
    "geometry": {
        "geometry_open": ("Otwiera warsztat geometrii: ściany poziomu w postaci źródłowej, do edycji poleceniami geometry_*. Świat zmienia się dopiero po compile_geometry.",
                          {"empty": _opt("boolean", "zacznij od pustej geometrii zamiast od siatki otwartego świata"),
                           "sectors": _opt("boolean", "dołącz nazwy sektorów portalowych (domyślnie tylko ich liczba)")}),
        "compile_progress": ("Postęp trwającej kompilacji (etap, czas, pliki pośrednie, dziennik silnika). Nie czeka na kompilację i nie blokuje sesji: wywołaj z drugiego połączenia HTTP (przez stdio polecenia idą po kolei, więc tam zwróci stan dopiero po kompilacji).", {}),
        "operation_progress": ("Postęp trwającej długiej operacji (geometry_open: eksport siatki, odczyt OBJ; kompilacja: etap) z czasem całości i etapu oraz zakończonymi etapami. Nie czeka i nie blokuje sesji: wywołaj z drugiego połączenia HTTP.", {}),
        "compile_cancel": ("Przerywa trwającą kompilację (zamyka silnik gry); świat w sesji zostaje bez zmian, a kompilujące polecenie kończy się błędem compile_cancelled. Wywołaj z drugiego połączenia HTTP.", {}),
        "geometry_status": ("Stan warsztatu: liczba ścian, materiałów, liczba sektorów z portali (nazwy: sectors=true), bryła.",
                            {"sectors": _opt("boolean", "dołącz nazwy sektorów portalowych")}),
        "geometry_faces": ("Ściany warsztatu z materiałem, wierzchołkami, UV i stroną widoczną (facing). Bez filtra: wszystkie, stronicowane.",
                           {**_selection(), "limit": _opt("integer", "maks. 2000, domyślnie 100"), "offset": _opt("integer", "stronicowanie"),
                            "touching": _opt("boolean", "z bryłą box_min/box_max: ściany, które ją przecinają (domyślnie tylko leżące w całości w bryle; teren to duże trójkąty, więc małe pole bez touching zwraca 0 ścian)")}),
        "geometry_add_faces": ("Dodaje płaskie, wypukłe ściany. Każda: {material, vertices: [[x,y,z],...], facing: [x,y,z] strona widoczna, uv?: [[u,v],...], uv_scale?}. Bez uv: rzut płaski.",
                               {"faces": _req("array", "lista ścian")}),
        "geometry_add_box": ("Dodaje prostopadłościan. inward=true: ściany widoczne od środka (pomieszczenie), false: od zewnątrz (bryła).",
                             {"min": _req("vec3", "narożnik minimalny"), "max": _req("vec3", "narożnik maksymalny"), "material": _req("string", "materiał, np. OW_OLDCAMP_WALL_10"),
                              "inward": _opt("boolean", "ściany do środka"), "skip": _opt("array", "pominięte strony: -x +x -y +y -z +z"),
                              "materials": _opt("object", "inny materiał dla wybranych stron, np. {\"-y\": \"OW_SURFACE_GRASSSTONES_06\"}"),
                              "uv_scale": _opt("number", "jednostek świata na powtórzenie tekstury, domyślnie 256")}),
        "geometry_add_portal": ("Dodaje portal (parę ścian P:) w otworze między dwoma obszarami. front: nazwa sektora po stronie wskazanej przez facing, back: po drugiej; pusta nazwa = na zewnątrz. Sektor powstaje przy kompilacji.",
                                {"vertices": _req("array", "wierzchołki otworu"), "facing": _req("vec3", "kierunek w stronę obszaru front"),
                                 "front": _opt("string", "sektor, np. ROOM1; puste = zewnątrz"), "back": _opt("string", "sektor po drugiej stronie; puste = zewnątrz")}),
        "geometry_remove": ("Usuwa ściany wskazane przez ids, material albo bryłę box_min..box_max.", _selection()),
        "geometry_set_material": ("Zmienia materiał wskazanych ścian.",
                                  {"material": _req("string", "nowy materiał"), "ids": _opt("array", "identyfikatory ścian"), "from_material": _opt("string", "ściany o tym materiale"),
                                   "box_min": _opt("vec3", "ściany w całości w bryle: narożnik minimalny"), "box_max": _opt("vec3", "narożnik maksymalny"),
                                   "texture": _opt("string", "plik tekstury materiału, gdy inny niż <material>.TGA; pusty napis usuwa teksturę"),
                                   "properties": _opt("object", "właściwości materiału nadawane przy kompilacji: disable_collision, disable_lightmap, dont_collapse, force_occluder, ignore_sun, smooth_angle, texture_anim_fps, group, alpha_func 0..6, texture_scale i default_mapping [u,v], texture_anim_map_mode 0..1, texture_anim_map_dir [u,v], environment_mapping i _strength, wave_mode 0..7, wave_speed 0..3, wave_max_amplitude, wave_grid_size, detail_object i detail_object_scale")}),
        "geometry_set_uv": ("Ustawia UV wskazanych ścian: scale = nowy rzut płaski w tej skali, offset = przesunięcie [u,v].",
                            {**_selection(), "scale": _opt("number", "jednostek świata na powtórzenie tekstury"), "offset": _opt("array", "[u, v]")}),
        "geometry_map_uv": ("Narzędzia UV: planar (wspólny rzut), box (rzut wzdłuż osi), fit (dopasowanie do liczby powtórzeń), align (najdłuższa krawędź wzdłuż U), rotate, scale, flip, continue (przedłużenie mapowania ściany source, także za krawędź).",
                            {"mode": _req("string", "planar | box | fit | align | rotate | scale | flip | continue"), **_selection(),
                             "group": _opt("string", "selection (domyślnie: wszystkie ściany razem) albo face (każda osobno)"), "axis": _opt("string", "planar: x, y albo z; domyślnie średni kierunek ścian"),
                             "scale": _opt("number", "planar, box, align: jednostek świata na powtórzenie, domyślnie 256"), "repeat": _opt("array", "fit: [u, v] powtórzeń, domyślnie [1, 1]"),
                             "degrees": _opt("number", "rotate: kąt"), "factor": _opt("array", "scale: [u, v]"), "flip": _opt("string", "flip: u albo v"), "source": _opt("integer", "continue: identyfikator ściany wzorcowej")}),
        "geometry_import_world": ("Dołącza siatkę poziomu innego świata do warsztatu (Merge Mesh w Spacerze) razem z właściwościami materiałów. Świat zmieni się po compile_geometry.",
                                  {"path": _req("string", "plik .ZEN ze skompilowaną siatką"), "offset": _opt("vec3", "przesunięcie"), "yaw": _opt("number", "obrót w stopniach wokół początku układu"),
                                   "box_min": _opt("vec3", "tylko ściany w całości w bryle: narożnik minimalny"), "box_max": _opt("vec3", "narożnik maksymalny")}),
        "geometry_transform": ("Przesuwa, obraca wokół pionu i skaluje wskazane ściany.",
                               {**_selection(), "translate": _opt("vec3", "przesunięcie"), "yaw": _opt("number", "obrót w stopniach"),
                                "scale": _opt("number", "skala"), "pivot": _opt("vec3", "środek obrotu i skali; domyślnie środek zaznaczenia")}),
        "geometry_move_vertices": ("Przesuwa wierzchołki wskazane pozycją, we wszystkich ścianach naraz.",
                                   {"moves": _req("array", "lista {from: [x,y,z], to: [x,y,z]}"), "tolerance": _opt("number", "dopuszczalna odległość od from, domyślnie 0.5")}),
        "geometry_import_obj": ("Dodaje ściany z pliku Wavefront OBJ (nazwy materiałów z usemtl, tekstury z MTL).",
                                {"path": _req("string", "plik .obj"), "offset": _opt("vec3", "przesunięcie"), "scale": _opt("number", "skala"),
                                 "flip": _opt("boolean", "odwróć kolejność wierzchołków (pliki z programów 3D widoczne od złej strony)"),
                                 "material_map": _opt("object", "zamiana nazw materiałów: {nazwa w pliku: materiał w świecie}"),
                                 "default_material": _opt("string", "materiał ścian bez usemtl")}),
        "geometry_import_3ds": ("Dodaje ściany z pliku 3DS (zapis ZenBridge albo program 3D). Materiał ściany to nazwa grupy 3DS, po zamianie z material_map.",
                                {"path": _req("string", "plik .3ds"), "offset": _opt("vec3", "przesunięcie"), "scale": _opt("number", "skala"),
                                 "flip": _opt("boolean", "odwróć kolejność wierzchołków"),
                                 "material_map": _opt("object", "zamiana nazw materiałów: {nazwa w pliku: materiał w świecie}")}),
        "geometry_export_obj": ("Zapisuje warsztat jako OBJ + MTL w katalogu exports. Ponowny import odtwarza ściany, materiały i UV.",
                                {"output": _req("string", "ścieżka względna do katalogu exports, z rozszerzeniem .obj")}),
        "geometry_export_3ds": ("Zapisuje warsztat jako 3DS w katalogu exports, w układzie osi Gothica: do 3ds Max, Blendera albo oryginalnego Spacera. Ściany są trójkątne.",
                                {"output": _req("string", "ścieżka względna do katalogu exports, z rozszerzeniem .3ds")}),
        "geometry_validate": ("Sprawdza warsztat przed kompilacją: pary portali, nazwy sektorów, ściany bez pola, materiały bez tekstury.", {}),
        "geometry_undo": ("Cofa ostatnią zmianę warsztatu (nie świata).", {}),
        "geometry_discard": ("Zamyka warsztat bez kompilacji.", {}),
        "compile_geometry": ("Kompiluje warsztat oryginalnym silnikiem (siatka, BSP, portale i sektory, oświetlenie ze świateł świata) i podmienia geometrię świata. VOby i WayNet bez zmian. Jedna rewizja; undo przywraca poprzednią geometrię.",
                             {"lighting": _opt("string", "none, vertex, low (domyślnie), mid, hi"), "mode": _opt("string", "outdoor (domyślnie) albo indoor (świat bez nieba)"),
                              "timeout": _opt("integer", "limit czasu jednego etapu w silniku, sekundy; domyślnie dobierany do wielkości świata (co najmniej 900)")}),
        "compile_lighting": ("Przelicza oświetlenie statyczne skompilowanego świata oryginalnym silnikiem, ze świateł w bieżącej rewizji. Jedna rewizja.",
                             {"quality": _opt("string", "vertex, low (domyślnie), mid, hi"), "timeout": _opt("integer", "limit czasu, sekundy; domyślnie dobierany do wielkości świata (co najmniej 900)"),
                              "region": _opt("object", "pudło przeliczenia {center: [x, y, z], radius: r} albo {min: [x, y, z], max: [x, y, z]}: nowe światło tylko tam, z łagodnym przejściem w dotychczasowe na zewnątrz. Czasu nie skraca, bo silnik i tak liczy cały świat; chroni resztę świata przed zmianą. Wynik jest roboczy (lighting.final=false): przed wydaniem przelicz cały świat"),
                              "feather": _opt("number", "szerokość pasa przejściowego wokół regionu, domyślnie 400; 0 = ostra granica")}),
    },
    "engine_state": {
        "engine_object": ("Jak silnik widzi obiekt o danym identyfikatorze (klasa, pozycja, orientacja).", {"id": ID}),
        "engine_find": ("Obiekty o podanej nazwie w świecie wczytanym w silniku.", {"name": _req("string", "nazwa obiektu")}),
        "engine_waypoint": ("Jak silnik widzi punkt WayNet (pozycja, sąsiedzi).", {"name": _req("string", "nazwa punktu")}),
        "engine_live_find": ("Szuka obiektów po nazwie w żywym silniku, także NPC zespawnowanych w trakcie gry (tylko odczyt, bez odświeżania podglądu).", {"name": _req("string", "nazwa obiektu")}),
        "engine_spawn_state": ("Diagnostyka wstawiania NPC w silniku (tylko odczyt): wywołania CheckInsertNpcs, rozmiar listy spawnu, zasięgi.", {}),
    },
}

GROUP_DESCRIPTIONS = {
    "worldbuilder": "WorldBuilder (eksperymentalny): plan całej wyspy z ziarna, zastosowanie jedną rewizją, kontrola, przejścia w grze, biblioteka reguł",
    "session": "otwieranie, zapis, historia zmian, porównanie światów",
    "objects": "podstawowe operacje na obiektach świata",
    "waynet_basic": "podstawowe operacje na punktach WayNet",
    "preview": "podgląd w oryginalnym silniku i kamera",
    "perception": "rozumienie obrazu i przestrzeni: co widać, gdzie, czy coś się zmieści",
    "geometry": "geometria poziomu: edycja ścian, portale, kompilacja BSP i oświetlenia oryginalnym silnikiem",
    "engine_state": "porównanie danych świata z tym, co wczytał silnik",
    "simulation": "uruchamianie i odczyt zachowania w silniku: triggery, movery, dźwięki, cząsteczki, kamery fabularne, NPC",
    "queries": "zapytania backendu: przestrzenne, kolizje, WayNet, geometria, materiały, walidacja",
    "editing": "operacje masowe, hierarchia, prefaby, rozmieszczanie proceduralne, światła, materiały, UV",
    "assets": "katalog zasobów gry: modele, tekstury, archiwa VDF",
    "scripts": "skrypty Daedalus: symbole, instancje, zgodność świata ze skryptami",
    "exports": "zapis plików pomocniczych (prefaby, OBJ, tekstury) do katalogu exports",
    "helpers": "stan pomocniczy sesji: zaznaczenia i presety świateł",
}


def _backend_group(name):
    if name in backends.EXPORT:
        return "exports"
    if name.startswith("asset_") or name == "check_world_assets":
        return "assets"
    if name.startswith("script_") or name == "check_world_scripts":
        return "scripts"
    if name in backends.STATE or name in ("light_presets", "list_selections"):
        return "helpers"
    if name in backends.MUTATE:
        return "editing"
    return "queries"


def _convert_type(text):
    for prefix in ("vec3", "mat9"):
        if text.startswith(prefix):
            return prefix
    return text if text in _TYPES else "any"


class Registry:
    """Pełny katalog poleceń. Schematy backendu offline są pobierane przy pierwszym użyciu."""

    def __init__(self, offline_catalog):
        self._offline_catalog = offline_catalog
        self._commands = None

    def commands(self):
        if self._commands is None:
            out = {}
            for group, entries in ZENBRIDGE.items():
                for name, (text, params) in entries.items():
                    out[name] = {"group": group, "description": text, "params": params, "kind": "zenbridge"}
            for name, (_, text, params, _simulates) in backends.ENGINE.items():
                out[name] = {"group": "simulation", "description": text, "params": params, "kind": "engine"}
            exposed = backends.offline_exposed()
            for command in self._offline_catalog():
                name = command["name"]
                if name not in exposed:
                    continue
                params = {}
                for p in command.get("params", []):
                    if p["name"] == "session":
                        continue
                    params[p["name"]] = {"type": _convert_type(p["type"]), "required": bool(p.get("required")), "description": p.get("description", "")}
                text = command["description"]
                if name in backends.EXPORT:
                    text += " Ścieżka wyjściowa jest względna do katalogu exports."
                out[name] = {"group": _backend_group(name), "description": text, "params": params, "kind": "offline"}
            self._commands = out
        return self._commands

    def describe(self, group=None, command=None):
        commands = self.commands()
        if command is not None:
            if command not in commands:
                raise ZbError("unknown_command", "nieznane polecenie", {"command": command})
            entry = commands[command]
            return {"command": command, "group": entry["group"], "description": entry["description"], "params": entry["params"]}
        if group is not None:
            selected = [{"command": n, "description": e["description"], "params": e["params"]} for n, e in commands.items() if e["group"] == group]
            if not selected:
                raise ZbError("unknown_group", "nieznana grupa poleceń", {"group": group, "groups": sorted(GROUP_DESCRIPTIONS)})
            return {"group": group, "description": GROUP_DESCRIPTIONS.get(group, ""), "commands": selected}
        groups = {}
        for name, entry in commands.items():
            groups.setdefault(entry["group"], {})[name] = entry["description"]
        return {"command_count": len(commands),
                "groups": [{"group": g, "description": GROUP_DESCRIPTIONS.get(g, ""), "commands": groups[g]} for g in GROUP_DESCRIPTIONS if g in groups],
                "hint": "parametry: describe z polem group albo command"}


class Dispatcher:
    def __init__(self, core, on_shutdown=lambda: None, registry=None):
        self.core = core
        self.on_shutdown = on_shutdown
        self.registry = registry or Registry(lambda: core.offline.catalog())

    def handle(self, request, client="api"):
        """Przyjmuje {"command": str, "params": {...}, "id"?: any}; zawsze zwraca obiekt odpowiedzi. client trafia do dziennika zmian."""
        response = {}
        if isinstance(request, dict) and "id" in request:
            response["id"] = request["id"]
        self.core.begin_command()
        try:
            response["result"] = self._run(request)
            response["ok"] = True
        except ZbError as e:
            response["ok"] = False
            response["error"] = e.to_json()
        except Exception as e:  # błąd programu nie może zerwać kanału agenta
            response["ok"] = False
            response["error"] = {"code": "internal_error", "message": f"{type(e).__name__}: {e}", "details": {}}
        if isinstance(request, dict) and isinstance(request.get("command"), str) and request["command"] not in ("history_log", "status", "describe", "shutdown", "compile_progress", "compile_cancel", "operation_progress"):
            params = request.get("params") if isinstance(request.get("params"), dict) else {}
            error = None if response["ok"] else response["error"].get("code")
            self.core.record_journal(request["command"], params, client, response["ok"], error)
        return response

    def _spec(self, command):
        for entries in ZENBRIDGE.values():
            if command in entries:  # polecenia ZenBridge nie wymagają katalogu backendu
                return "zenbridge", entries[command][1]
        entry = self.registry.commands().get(command)
        if entry is None:
            raise ZbError("unknown_command", "nieznane polecenie; wywołaj describe", {"command": command})
        return entry["kind"], entry["params"]

    def _run(self, request):
        if not isinstance(request, dict) or not isinstance(request.get("command"), str):
            raise ZbError("invalid_request", 'żądanie musi mieć postać {"command": "...", "params": {...}}')
        command = request["command"]
        kind, spec = self._spec(command)
        params = request.get("params", {})
        if not isinstance(params, dict):
            raise ZbError("invalid_params", "params musi być obiektem")
        unknown = sorted(set(params) - set(spec))
        if unknown:
            raise ZbError("invalid_params", "nieznane parametry: " + ", ".join(unknown), {"unknown": unknown, "allowed": sorted(spec)})
        for name, rule in spec.items():
            if name not in params or params[name] is None:
                if rule["required"]:
                    raise ZbError("invalid_params", f"brak wymaganego parametru: {name}", {"param": name})
                continue
            if not _TYPES[rule["type"]](params[name]):
                raise ZbError("invalid_params", f"parametr {name} musi mieć typ {rule['type']}", {"param": name, "type": rule["type"]})
        arguments = {k: v for k, v in params.items() if v is not None}
        if kind == "offline":
            return self.core.backend_command(command, arguments)
        if kind == "engine":
            return self.core.engine_command(command, arguments)
        if command == "describe":
            return self.registry.describe(**arguments)
        if command == "shutdown":
            result = self.core.shutdown()
            self.on_shutdown()
            return result
        return getattr(self.core, command)(**arguments)
