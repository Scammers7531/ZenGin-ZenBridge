"use strict";
// Zakładka Narzędzia: formularze z typowanymi polami dla operacji geometrii, edycji masowej, moverów, kamer, triggerów, scalania i modów.
// Każde narzędzie to wpis w tablicy; żaden nie wymaga wpisywania JSON ani nazwy polecenia. Pole ma rodzaj, a rodzaj sam się waliduje.
const FILTER_NAMES = { "": "— bez filtra —", items: "przedmioty", mobs: "moby", interactive_mobs: "moby interaktywne", lights: "światła", sounds: "dźwięki", particles: "cząsteczki", decals: "decale", triggers: "triggery",
  movers: "movery", freepoints: "freepointy", zones: "strefy", music_zones: "strefy muzyki", only_zcvob: "tylko zCVob", zcvob_and_mobs: "zCVob i moby", invisible: "bez wizualizacji", dynamic_collision: "z kolizją dynamiczną",
  without_movers: "bez moverów", vobs: "bez przedmiotów i moverów" };
// Wartość pola wpisana jako tekst: true i false, liczba albo tekst.
const typed = text => text === "true" ? true : text === "false" ? false : text !== "" && Number.isFinite(Number(text)) ? Number(text) : text;
const F = {
  scope: { key: "targets", kind: "scope", label: "Obiekty" }, faces: { kind: "faces", label: "Ściany" }, id: { key: "id", kind: "object", label: "Obiekt" },
  vec: (key, label, extra) => ({ key, kind: "vec3", label, ...extra }), num: (key, label, extra) => ({ key, kind: "number", label, ...extra }), int: (key, label, extra) => ({ key, kind: "number", whole: true, label, ...extra }),
  text: (key, label, extra) => ({ key, kind: "text", label, ...extra }), flag: (key, label) => ({ key, kind: "flag", label }), pick: (key, label, options, extra) => ({ key, kind: "choice", label, options, ...extra }),
  pair: (key, label, extra) => ({ key, kind: "list", count: 2, label, ...extra }), points: (key, label, extra) => ({ key, kind: "points", label, ...extra }),
};
const need = { need: true };
const OFFSET = F.vec("offset", "Przesunięcie"), UNCERTAIN = "Usuwa bezpowrotnie tylko w tej sesji: Cofnij przywraca.";
const TOOLS = {
  "Geometria: tworzenie": {
    "Prostopadłościan albo pokój": { command: "geometry_add_box", fields: [F.vec("min", "Narożnik najmniejszy", need), F.vec("max", "Narożnik największy", need), F.text("material", "Materiał", need), F.flag("inward", "Ściany do wewnątrz (pokój)"), F.num("uv_scale", "Jednostek na powtórzenie tekstury")] },
    "Wielokąt z punktów": { command: "geometry_add_faces", fields: [F.points("vertices", "Wierzchołki po kolei", need), F.text("material", "Materiał", need)], build: v => ({ faces: [{ material: v.material, vertices: v.vertices }] }) },
    "Portal między sektorami": { command: "geometry_add_portal", fields: [F.points("vertices", "Wierzchołki portalu", need), F.vec("facing", "Punkt po stronie przedniej", need), F.text("front", "Sektor po stronie przedniej (puste = na zewnątrz)"), F.text("back", "Sektor po stronie tylnej (puste = na zewnątrz)")] },
    "Import OBJ": { command: "geometry_import_obj", fields: [F.text("path", "Plik .obj", need), OFFSET, F.num("scale", "Skala"), F.flag("flip", "Odwróć ściany"), F.text("default_material", "Materiał domyślny")] },
    "Import 3DS": { command: "geometry_import_3ds", fields: [F.text("path", "Plik .3ds", need), OFFSET, F.num("scale", "Skala"), F.flag("flip", "Odwróć ściany")] },
    "Siatka z innego świata (Merge Mesh)": { command: "geometry_import_world", fields: [F.text("path", "Plik .ZEN", need), OFFSET, F.num("yaw", "Obrót w stopniach"), F.vec("box_min", "Tylko obszar: od"), F.vec("box_max", "Tylko obszar: do")] },
    "Eksport 3DS": { command: "geometry_export_3ds", fields: [F.text("output", "Nazwa pliku w exports, np. dom.3ds", need)] },
    "Eksport OBJ": { command: "geometry_export_obj", fields: [F.text("output", "Nazwa pliku w exports, np. dom.obj", need)] },
  },
  "Geometria: zmiana": {
    "Przesuń, obróć, skaluj": { command: "geometry_transform", fields: [F.faces, F.vec("translate", "Przesunięcie"), F.num("yaw", "Obrót w stopniach"), F.num("scale", "Skala"), F.vec("pivot", "Środek obrotu i skali")] },
    "Przesuń wierzchołek": { command: "geometry_move_vertices", fields: [F.vec("from", "Wierzchołek", need), F.vec("to", "Nowe miejsce", need), F.num("tolerance", "Tolerancja")], build: v => ({ moves: [{ from: v.from, to: v.to }], ...(v.tolerance !== undefined ? { tolerance: v.tolerance } : {}) }) },
    "Zmień materiał": { command: "geometry_set_material", fields: [F.faces, F.text("material", "Nowy materiał", need), F.text("texture", "Tekstura .TGA")] },
    "Właściwości materiału": { command: "geometry_set_material", fields: [F.text("material", "Materiał", need), F.pick("group", "Grupa", ["", "UNDEF", "METAL", "STONE", "WOOD", "EARTH", "WATER", "SNOW"]), F.flag("disable_collision", "Bez kolizji"), F.flag("disable_lightmap", "Bez mapy świateł"),
      F.num("alpha_func", "Przezroczystość: funkcja 0..6", { whole: true }), F.num("texture_anim_fps", "Klatek animacji na sekundę"), F.pair("texture_anim_map_dir", "Przesuwanie tekstury u, v"), F.num("environment_mapping_strength", "Siła odbić 0..1"), F.num("wave_mode", "Fale: tryb 0..7", { whole: true }), F.num("wave_speed", "Fale: szybkość 0..3", { whole: true }), F.num("wave_max_amplitude", "Fale: wysokość")],
      build: v => { const { material, ...p } = v; if (p.texture_anim_map_dir) p.texture_anim_map_mode = 1; if (p.environment_mapping_strength !== undefined) p.environment_mapping = p.environment_mapping_strength > 0; if (!Object.keys(p).length) throw new Error("Zmień co najmniej jedną właściwość."); return { material, from_material: material, properties: p }; } },
    "Usuń ściany": { command: "geometry_remove", fields: [F.faces], danger: "Usunąć wybrane ściany z warsztatu?" },
    "Sprawdź geometrię": { command: "geometry_validate", fields: [] },
    "Cofnij w warsztacie": { command: "geometry_undo", fields: [] },
    "Porzuć warsztat": { command: "geometry_discard", fields: [], danger: "Porzucić wszystkie zmiany w warsztacie geometrii?" },
  },
  "Geometria: UV": {
    "Rzut płaski": { command: "geometry_map_uv", fixed: { mode: "planar" }, fields: [F.faces, F.pick("axis", "Kierunek", { "": "średni kierunek ścian", x: "X", y: "Y (z góry)", z: "Z" }), F.num("scale", "Jednostek na powtórzenie")] },
    "Rzut na sześcian": { command: "geometry_map_uv", fixed: { mode: "box" }, fields: [F.faces, F.num("scale", "Jednostek na powtórzenie")] },
    "Dopasuj do powtórzeń": { command: "geometry_map_uv", fixed: { mode: "fit" }, fields: [F.faces, F.pair("repeat", "Powtórzenia u, v"), F.pick("group", "Licz dla", { "": "wszystkich razem", face: "każdej ściany osobno" })] },
    "Wyrównaj do krawędzi": { command: "geometry_map_uv", fixed: { mode: "align" }, fields: [F.faces, F.num("scale", "Jednostek na powtórzenie")] },
    "Obróć": { command: "geometry_map_uv", fixed: { mode: "rotate" }, fields: [F.faces, F.num("degrees", "Kąt w stopniach", need)] },
    "Skaluj": { command: "geometry_map_uv", fixed: { mode: "scale" }, fields: [F.faces, F.pair("factor", "Mnożnik u, v", need)] },
    "Odbij": { command: "geometry_map_uv", fixed: { mode: "flip" }, fields: [F.faces, F.pick("flip", "Oś", ["u", "v"])] },
    "Przedłuż z sąsiedniej ściany": { command: "geometry_map_uv", fixed: { mode: "continue" }, fields: [F.faces, F.int("source", "Numer ściany wzorcowej", need)] },
    "Raport błędów UV świata": { command: "uv_analysis", fixed: { spacer: {} }, fields: [] },
  },
  "Oświetlenie": {
    "Całego świata": { command: "compile_lighting", fields: [F.pick("quality", "Jakość", ["low", "mid", "hi", "vertex"])] },
    "Tylko tutaj (robocze)": { command: "compile_lighting", note: "Wynik jest roboczy. Przed wydaniem świata przelicz cały świat; zapis z zaznaczonym „wydanie” tego dopilnuje. Czasu nie skraca.", fields: [F.pick("quality", "Jakość", ["low", "mid", "hi", "vertex"]), F.vec("center", "Środek", need), F.num("radius", "Promień", need), F.num("feather", "Pas przejściowy (400)")],
      build: ({ center, radius, ...v }) => ({ ...v, region: { center, radius } }) },
    "Zapis wydania": { command: "save_world", fixed: { final: true }, fields: [F.text("name", "Nazwa zapisu", need)] },
  },
  "Wiele obiektów": {
    "Znajdź": { command: "query_objects", fields: [F.scope], build: v => { if (!v.targets.query) throw new Error("Wybierz zakres „według warunków”."); return { ...v.targets, limit: 500 }; } },
    "Przesuń": { command: "bulk_move", fields: [F.scope, F.vec("offset", "Przesunięcie", need)] },
    "Obróć grupę": { command: "rotate_group", fields: [F.scope, F.vec("pivot", "Środek obrotu", need), F.num("degrees", "Kąt w stopniach", need)], build: v => ({ ...v, axis: [0, 1, 0] }) },
    "Ustaw właściwość": { command: "bulk_set_property", fields: [F.scope, F.text("field", "Pole, np. cd_dynamic albo range", need), F.text("value", "Wartość", need)], build: v => ({ ...v, value: typed(v.value) }) },
    "Zamień tekst": { command: "replace_in_property", dry: true, fields: [F.scope, F.text("field", "Pole, np. name albo target", need), F.text("find", "Szukany tekst", need), F.text("replacement", "Zamiennik", { empty: true })] },
    "Nazwij według wzorca": { command: "bulk_rename", fields: [F.scope, F.text("pattern", "Wzorzec, np. LAMPA_{n:03}", need), F.int("start", "Pierwszy numer")] },
    "Powiel z przesunięciem": { command: "bulk_duplicate", fields: [F.scope, F.vec("offset", "Przesunięcie kopii", need)] },
    "Szereg kopii": { command: "array_objects", fields: [F.scope, F.int("count", "Liczba kopii", need), F.vec("offset", "Przesunięcie na kopię", need)] },
    "Krąg kopii": { command: "array_objects", fields: [F.scope, F.int("count", "Liczba kopii", need), F.vec("pivot", "Środek kręgu", need), F.num("degrees", "Kąt na kopię", need)] },
    "Zgrupuj": { command: "group_objects", fields: [F.scope, F.text("name", "Nazwa grupy", need)] },
    "Usuń": { command: "bulk_remove", fields: [F.scope, F.flag("recursive", "Razem z dziećmi")], danger: "Usunąć wszystkie wybrane obiekty?", note: UNCERTAIN },
    "Rozrzuć na terenie": { command: "scatter_objects", dry: true, fields: [F.text("type", "Klasa", { need: true, value: "zCVob" }), F.text("visual", "Model .3DS"), F.text("name_prefix", "Początek nazwy", need), F.int("count", "Liczba", need), F.vec("center", "Środek", need), F.num("radius", "Promień", need), F.num("min_spacing", "Najmniejszy odstęp"), F.num("max_slope_deg", "Największe nachylenie"), F.int("seed", "Ziarno losowania")],
      build: ({ center, radius, ...v }) => ({ ...v, area: { center: [center[0], center[2]], radius } }) },
  },
  "Obiekty silnika": {
    "Utwórz": { command: "add_engine_object", note: "Klasy, które zna Spacer, a których nie ma na liście „Nowy obiekt”.", fields: [F.pick("type", "Klasa", { zCTriggerTeleport: "teleport (zCTriggerTeleport)", zCZoneReverb: "strefa pogłosu (zCZoneReverb)", zCZoneReverbDefault: "domyślny pogłos (zCZoneReverbDefault)", oCMobItemSlot: "miejsce na przedmiot (oCMobItemSlot)", zCTouchDamage: "obrażenia od dotyku (zCTouchDamage)", zCTouchAnimate: "animacja od dotyku (zCTouchAnimate)", zCTouchAnimateSound: "animacja i dźwięk od dotyku (zCTouchAnimateSound)", zCMusicControler: "sterowanie muzyką (zCMusicControler)", zCZoneMusic: "strefa muzyki (zCZoneMusic)", oCDummyVobGenerator: "generator (oCDummyVobGenerator)", zCVobWaypoint: "obiekt waypointu (zCVobWaypoint)" }), F.text("name", "Nazwa"), F.vec("position", "Miejsce", need), F.vec("half_extents", "Połowa rozmiaru bryły"), F.text("visual", "Model .3DS")] },
    "Lista z polami": { command: "unknown_objects", fields: [], view: r => r.objects.length ? r.objects.map(o => "Nr " + o.object + ": " + o.class.split(":")[0] + " " + (o.name || "(bez nazwy)") + "\n   " + o.fields.filter(f => f.type !== "raw").map(f => f.field + " = " + JSON.stringify(f.value)).join(", ")).join("\n") : "Świat nie ma takich obiektów." },
    "Zmień pole": { command: "set_unknown_field", fields: [F.int("object", "Numer z listy", need), F.text("field", "Pole, np. triggerTarget", need), F.text("value", "Wartość", need)], build: v => ({ ...v, value: typed(v.value) }) },
    "Usuń": { command: "remove_unknown_object", fields: [F.int("object", "Numer z listy", need)], danger: "Usunąć ten obiekt razem z jego dziećmi?" },
  },
  "Movery i triggery": {
    "Klucz movera z bieżącego położenia": { command: "mover_edit_key", note: "Klucz powstaje tam, gdzie mover stoi. Najpierw przesuń go narzędziem „Przesuń mover, zostaw klucze”.", fields: [F.id, F.pick("op", "Działanie", { insert_after: "wstaw za", insert_before: "wstaw przed", overwrite: "nadpisz", clear: "usuń wszystkie" }), F.int("index", "Numer klucza (od 0)")] },
    "Przesuń mover, zostaw klucze": { command: "move_object", fixed: { keep_keyframes: true }, fields: [F.id, F.vec("position", "Nowe miejsce", need)] },
    "Ustaw mover na kluczu (podgląd)": { command: "engine_mover_goto", fields: [F.id, F.int("key", "Numer klucza (od 0)", need)], show: true, build: async v => { const o = await call("get_object", { id: v.id }); if (!o.name) throw new Error("Mover musi mieć nazwę."); return { name: o.name, key: v.key }; } },
    "Bryła triggera": { command: "trigger_volume", fields: [F.id, F.vec("center", "Środek"), F.vec("size", "Rozmiar", need)] },
    "Co zareaguje w tym miejscu": { command: "trigger_test", fields: [F.vec("position", "Miejsce", need), F.pick("actor", "Kto", { pc: "gracz", npc: "NPC", object: "obiekt" })] },
    "Kolejność zdarzeń": { command: "trigger_chain", fields: [F.id] },
  },
  "Kamera fabularna": {
    "Dodaj klatkę z widoku": { command: "camera_frame_from_view", fields: [F.id, F.num("time", "Czas w sekundach"), F.flag("target", "Klatka celu")] },
    "Pokaż ujęcie w chwili": { command: "camera_view", show: true, fields: [F.id, F.num("time", "Czas w sekundach", need)] },
    "Tor i kolizje": { command: "camera_path", fields: [F.id, F.int("samples", "Liczba próbek")] },
    "Zmień czas ujęcia": { command: "camera_retime", fields: [F.id, F.num("total_time", "Czas ujęcia w sekundach", need), F.pick("mode", "Rozkład klatek", { scale: "zachowaj proporcje", even: "równe odstępy", distance: "stała prędkość" })] },
  },
  "Świat w podglądzie": {
    "Mgła": { command: "engine_fog", fields: [F.flag("enabled", "Widoczna")], show: true, build: v => ({ enabled: !!v.enabled }) },
    "Trawa i krzaki": { command: "engine_vegetation", fields: [F.flag("visible", "Widoczna"), F.int("percent", "Jaką część ukryć, w procentach")], show: true, build: v => ({ ...v, visible: !!v.visible }) },
    "Zrzut z podpisami": { command: "annotate_view", annotated: true, fields: [{ key: "layers", kind: "many", label: "Warstwy", options: { bbox: "bryły", waynet: "WayNet", freepoints: "freepointy", cameras: "kamery", movers: "movery", triggers: "triggery", lights: "światła", zones: "strefy" } }, F.num("radius", "Promień od kamery")] },
  },
  "Światy i mody": {
    "Dołącz obiekty innego świata": { command: "merge_world", fields: [F.text("path", "Plik .ZEN", need), OFFSET, F.text("waypoint_prefix", "Przedrostek waypointów")] },
    "Porównaj ze światem": { command: "compare_with", fields: [F.text("path", "Plik .ZEN", need)] },
    "Lista zasobów świata": { command: "world_asset_manifest", assets: true, fields: [] },
    "Katalog obiektów Spacera": { command: "vob_catalog", fields: [F.text("path", "Plik vobcatalog_spacernet.txt", need), F.text("group", "Grupa")] },
    "Zapisz katalog z obiektów": { command: "vob_catalog_export", fields: [F.scope, F.text("group", "Grupa", need), F.text("output", "Nazwa pliku w exports, np. katalog.txt", need)],
      build: async ({ targets, ...v }) => ({ ...v, ids: targets.ids || (await call("query_objects", { query: targets.query || {}, limit: 1000 })).objects.map(o => o.id) }) },
    "Lista modów": { command: "mod_list", fields: [] },
    "Złóż mod": { command: "mod_build", fields: [F.text("name", "Nazwa", need), F.text("world", "Zapisany świat (.ZEN)", need), F.text("title", "Tytuł"), F.text("authors", "Autorzy"), F.text("version", "Wersja")] },
    "Odzyskaj przerwaną sesję": { command: "recover_session", fields: [F.flag("discard", "Porzuć niezapisane zmiany otwartego świata")] },
  },
};

const FIELD = {
  text(f) { const input = el("input", { type: "text", value: f.value || "" }); return { node: input, read: () => input.value.trim() || (f.empty ? "" : undefined) }; },
  number(f) {
    const input = el("input", { type: "text", inputMode: "decimal" });
    return { node: input, read: () => {
      const raw = input.value.trim().replace(",", ".");
      if (!raw) return undefined;
      const v = Number(raw);
      if (!Number.isFinite(v) || (f.whole && !Number.isInteger(v))) throw new Error(f.label + ": podaj liczbę" + (f.whole ? " całkowitą." : "."));
      return v;
    } };
  },
  flag() { const input = el("input", { type: "checkbox" }); return { node: input, read: () => input.checked || undefined }; },
  choice(f) {
    const input = el("select");
    for (const [value, label] of Array.isArray(f.options) ? f.options.map(o => [o, o || "—"]) : Object.entries(f.options)) input.append(el("option", { value, textContent: label }));
    return { node: input, read: () => input.value || undefined };
  },
  many(f) {
    const box = el("span"), inputs = Object.entries(f.options).map(([value, label]) => { const i = el("input", { type: "checkbox", value }); box.append(el("label", { className: "muted choice" }, i, label)); return i; });
    return { node: box, read: () => { const v = inputs.filter(i => i.checked).map(i => i.value); return v.length ? v : undefined; } };
  },
  list(f) { const input = el("input", { type: "text", placeholder: "u, v" }); return { node: input, read: () => input.value.trim() ? parseNumbers(input.value, f.count, f.label) : undefined }; },
  vec3(f) { const v = vectorInput(); return { node: v.node, read: () => v.input.value.trim() ? parseNumbers(v.input.value, 3, f.label) : undefined }; },
  points(f) {
    const rows = el("div"), add = value => { const v = vectorInput(), row = el("div", { className: "row" }, v.node, el("button", { textContent: "✕", title: "usuń punkt", onclick: () => row.remove() })); row.input = v.input; if (value) v.input.value = value; rows.append(row); };
    add(); add(); add();
    return { node: el("div", {}, rows, el("button", { textContent: "Dodaj punkt", onclick: () => add() })), read: () => {
      const points = [...rows.children].filter(r => r.input.value.trim()).map(r => parseNumbers(r.input.value, 3, f.label));
      if (points.length && points.length < 3) throw new Error(f.label + ": co najmniej trzy punkty.");
      return points.length ? points : undefined;
    } };
  },
  object() {
    const input = el("input", { type: "text", placeholder: "zaznacz obiekt albo wpisz id", value: selected || "" });
    input.dataset.object = "1";
    return { node: input, read: () => input.value.trim() || undefined };
  },
  scope() {
    const mode = el("select"), filter = el("select"), name = el("input", { placeholder: "nazwa zawiera" }), cls = el("input", { placeholder: "klasa, np. oCMobInter" }), visual = el("input", { placeholder: "model zawiera" }), radius = el("input", { placeholder: "promień od punktu patrzenia" });
    for (const [value, label] of [["one", "zaznaczony obiekt"], ["query", "według warunków"], ["list", "nazwane zaznaczenie"]]) mode.append(el("option", { value, textContent: label }));
    for (const [value, label] of Object.entries(FILTER_NAMES)) filter.append(el("option", { value, textContent: label }));
    const saved = el("input", { placeholder: "nazwa zaznaczenia" }), conditions = el("span", {}, filter, name, cls, visual, radius);
    const sync = () => { conditions.hidden = mode.value !== "query"; saved.hidden = mode.value !== "list"; };
    mode.onchange = sync; sync();
    return { node: el("div", { className: "wrap" }, mode, conditions, saved), read: () => {
      if (mode.value === "one") { if (!selected) throw new Error("Najpierw zaznacz obiekt."); return { ids: [selected] }; }
      if (mode.value === "list") { if (!saved.value.trim()) throw new Error("Podaj nazwę zaznaczenia."); return { selection: saved.value.trim() }; }
      const query = {};
      if (filter.value) query.filter = filter.value;
      if (name.value.trim()) query.name_contains = name.value.trim();
      if (visual.value.trim()) query.visual_contains = visual.value.trim();
      if (cls.value.trim()) { query.type = cls.value.trim(); query.derived = true; }
      if (radius.value.trim()) query.sphere = { center: lookPoint(), radius: parseNumbers(radius.value, 1, "Promień")[0] };
      if (!Object.keys(query).length) throw new Error("Podaj co najmniej jeden warunek; bez niego zmiana objęłaby cały świat.");
      return { query };
    } };
  },
  faces() {
    const mode = el("select"), material = el("input", { placeholder: "materiał" }), ids = el("input", { placeholder: "numery, np. 4, 5, 12" }), lo = vectorInput(), hi = vectorInput(), box = el("span", {}, "od ", lo.node, " do ", hi.node);
    for (const [value, label] of [["material", "z materiałem"], ["ids", "o numerach"], ["box", "w obszarze"], ["all", "wszystkie"]]) mode.append(el("option", { value, textContent: label }));
    const sync = () => { material.hidden = mode.value !== "material"; ids.hidden = mode.value !== "ids"; box.hidden = mode.value !== "box"; };
    mode.onchange = sync; sync();
    return { node: el("div", { className: "wrap" }, mode, material, ids, box), spread: true, read: () => {
      if (mode.value === "all") return { box_min: [-1e7, -1e7, -1e7], box_max: [1e7, 1e7, 1e7] };
      if (mode.value === "box") return { box_min: parseNumbers(lo.input.value, 3, "Obszar od"), box_max: parseNumbers(hi.input.value, 3, "Obszar do") };
      if (mode.value === "ids") { const v = ids.value.split(/[\s,;]+/).filter(Boolean).map(Number); if (!v.length || v.some(n => !Number.isInteger(n) || n < 0)) throw new Error("Numery ścian: liczby całkowite po przecinku."); return { ids: v }; }
      if (!material.value.trim()) throw new Error("Podaj materiał ścian.");
      return { material: material.value.trim() };
    } };
  },
};

function el(tag, props = {}, ...children) { const e = document.createElement(tag); Object.assign(e, props); e.append(...children); return e; }
function parseNumbers(text, count, label) {
  const values = text.trim().split(/[\s,;]+/).filter(Boolean).map(Number);
  if (values.length !== count || values.some(v => !Number.isFinite(v))) throw new Error(label + ": " + (count === 1 ? "podaj liczbę" : "podaj " + count + " liczby po przecinku") + ", z kropką dziesiętną.");
  return values;
}
function lookPoint() { if (!camera) throw new Error("Brak kamery: najpierw odśwież podgląd."); return camera.target.map(v => Math.round(v * 100) / 100); }
function vectorInput() {
  const input = el("input", { type: "text", placeholder: "x, y, z", size: 20 });
  const fill = work => () => run("Czytam położenie", async () => { input.value = (await work()).map(v => Math.round(v * 100) / 100).join(", "); });
  return { input, node: el("span", { className: "vector" }, input, el("button", { textContent: "◎", title: "punkt, na który patrzy kamera", onclick: fill(async () => lookPoint()) }),
    el("button", { textContent: "◆", title: "pozycja zaznaczonego obiektu", onclick: fill(async () => { if (!selected) throw new Error("Najpierw zaznacz obiekt."); return (await call("get_object", { id: selected })).position; }) })) };
}

let toolFields = [], toolNow = null;
function showTool() {
  toolNow = TOOLS[$("toolGroup").value][$("toolName").value];
  const form = $("toolForm");
  form.textContent = "";
  toolFields = toolNow.fields.map(f => {
    const field = FIELD[f.kind](f);
    form.append(el("div", { className: "field" }, el("label", { textContent: f.label + (f.need || ["scope", "faces", "object"].includes(f.kind) ? " *" : "") }), field.node));
    return { ...f, ...field };
  });
  $("toolNote").textContent = toolNow.note || "";
  $("toolPreview").hidden = !toolNow.dry && !toolNow.fields.some(f => f.kind === "scope" || f.kind === "faces");
  $("toolOut").textContent = "";
}
function readTool(only) {
  let values = {};
  for (const f of toolFields) {
    if (only && !only.includes(f.kind)) continue;
    const v = f.read();
    if (v === undefined) { if (f.need || f.kind === "object") throw new Error(f.label + ": to pole jest wymagane."); continue; }
    if (f.spread) values = { ...values, ...v }; else values[f.key] = v;
  }
  return values;
}
const readCall = async () => { const v = readTool(); return { ...(toolNow.fixed || {}), ...(toolNow.build ? await toolNow.build(v) : v) }; };
// Wynik czytelny dla człowieka: proste pola jako lista, reszta skrócona.
function showResult(result) {
  const lines = [];
  for (const [key, value] of Object.entries(result)) {
    const text = JSON.stringify(value);
    lines.push(key + ": " + (text.length > 600 ? (Array.isArray(value) ? value.length + " pozycji, pierwsze: " + JSON.stringify(value.slice(0, 5)) : text.slice(0, 600) + "…") : text));
  }
  $("toolOut").textContent = lines.join("\n");
}
async function showImage(name) {
  const img = $("frame");
  img.src = "/view.png?name=" + encodeURIComponent(name) + "&token=" + encodeURIComponent(token) + "&t=" + Date.now();
  img.style.display = "block"; $("placeholder").hidden = true;
}
$("toolGroup").onchange = () => { $("toolName").replaceChildren(...Object.keys(TOOLS[$("toolGroup").value]).map(n => el("option", { textContent: n }))); showTool(); };
$("toolName").onchange = showTool;
$("toolPreview").onclick = () => run("Sprawdzam, co się zmieni", async () => {
  if (toolNow.dry) { const r = await call(toolNow.command, { ...await readCall(), dry_run: true }); showResult(r); return "To tylko podgląd, nic nie zostało zmienione."; }
  if (toolFields.some(f => f.kind === "faces")) {
    const r = await call("geometry_faces", { ...readTool(["faces"]), limit: 500 });
    showResult({ "ścian": r.total_matches, "materiały": [...new Set(r.faces.map(f => f.material))], numery: r.faces.slice(0, 40).map(f => f.id) });
    return "Operacja obejmie ścian: " + r.total_matches + ".";
  }
  const targets = readTool(["scope"]).targets;
  const r = targets.query ? await call("query_objects", { query: targets.query, limit: 200 }) : targets.ids ? { total_matches: 1, objects: [await call("get_object", { id: targets.ids[0] })] } : { total_matches: "?", objects: [] };
  showResult({ "obiektów": r.total_matches, nazwy: r.objects.slice(0, 40).map(o => o.name || o.visual || o.type) });
  if (state.preview.state === "current" && r.objects.length) { const shot = await call("annotate_view", { ids: r.objects.map(o => o.id), layers: ["bbox"], radius: 100000, name: "gui-tool" }); if (shot.path) await showImage("gui-tool"); }
  return "Operacja obejmie obiektów: " + r.total_matches + ".";
});
$("toolRun").onclick = () => run($("toolName").value, async () => {
  const params = await readCall();
  if (toolNow.danger && !confirm(toolNow.danger)) return "Anulowano.";
  if (toolNow.assets) await ensureAssets();
  if (toolNow.annotated) params.name = "gui-tool";
  const result = await call(toolNow.command, params);
  if (toolNow.view) $("toolOut").textContent = toolNow.view(result); else showResult(result);
  if (toolNow.annotated) await showImage("gui-tool"); else if (toolNow.show) await grabFrameIfLive();
  if (selected) { try { await select(selected); } catch (e) { deselect(); } }
  if (result.changed === 0 || result.changed === false) return "Nic się nie zmieniło: nic nie pasowało do warunków albo wartości były już takie same.";
  const workshop = toolNow.command.startsWith("geometry_") && toolNow.command !== "geometry_validate";
  return "Gotowe: " + $("toolName").value + (workshop ? ". Świat zmieni się po kompilacji w zakładce Geometria." : result.changed || result.revision ? ". Odśwież podgląd, aby zobaczyć zmianę." : ".");
});
$("toolGroup").replaceChildren(...Object.keys(TOOLS).map(n => el("option", { textContent: n })));
$("toolGroup").onchange();
