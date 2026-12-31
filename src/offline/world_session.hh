// ZenBridge offline – sesja świata: odczyt przez ZenKit, identyfikatory VObów,
// zapytania, operacje edycji ze sesją i raportem zmian oraz zapis eksperymentalny.
#pragma once

#include "offline/errors.hh"

#include <zenkit/World.hh>
#include <zenkit/ModelAnimation.hh>
#include <zenkit/vobs/Light.hh>
#include <zenkit/vobs/VirtualObject.hh>

#include "offline/source_audit.hh"

#include <nlohmann/json.hpp>

#include <array>
#include <cstdint>
#include <filesystem>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <string>
#include <unordered_map>
#include <vector>

namespace zenbridge::offline {

/// Jeden wpis raportu zmian.
struct ChangeRecord {
	std::string operation;
	std::string target;
	std::string field;
	nlohmann::json before;
	nlohmann::json after;

	[[nodiscard]] nlohmann::json to_json() const;
};

/// Sesja jednego świata. Źródło jest tylko do odczytu; zmiany dotyczą pamięci.
/// Opcje kopiowania poddrzewa. Domyslne zachowuja dotychczasowe zachowanie (nazwy zrodla bez zmian).
struct DuplicateOptions {
	std::string name_mode = "keep";                 // keep | unique | prefix | map
	std::string name_prefix;                        // dla prefix: prefiks dodawany do kazdej nazwy wezla
	std::map<std::string, std::string> name_map;   // dla map: stara nazwa -> nowa (niemapowane -> unique)
	bool remap_references = false;                  // aktualizuj odwolania miedzy wezlami kopii
};

/// ZB-14: tekst z pliku (CP1250 albo UTF-8) -> UTF-8 na granicy API.
std::string text_from_engine(std::string_view raw);
/// ZB-14: UTF-8 z API -> bajty CP1250 zapisywane w świecie; false, gdy znaku nie ma w CP1250.
bool text_to_engine(std::string_view utf8, std::string& out);
/// Wszystkie teksty w wartości JSON jako bajty świata (CP1250). Tekst, który nie jest poprawnym UTF-8, jest już w tej postaci i zostaje.
/// Znak spoza CP1250: błąd invalid_params, a przy strict=false tekst zostaje bez zmian (do porównań, które wtedy po prostu nie trafią).
nlohmann::json text_in_engine_bytes(nlohmann::json value, bool strict = true);
/// ZB-14: zamienia wszystkie łańcuchy i klucze w odpowiedzi na poprawny UTF-8.
void sanitize_json_text(nlohmann::json& j);

class WorldSession {
public:
	/// Otwiera świat ZEN (tylko odczyt pliku). Rzuca OfflineError przy błędzie.
	static std::unique_ptr<WorldSession> open(std::string session_id, const std::filesystem::path& path);
	/// Tabela trwałych identyfikatorów VObów (<świat>.zbids.json) obok pliku ZEN. Plik ZEN nie jest zmieniany.
	[[nodiscard]] nlohmann::json id_table() const;
	/// Wynik ostatniego wczytania tabeli (dopasowane, niejednoznaczne, nieodnalezione). Null, gdy brak tabeli.
	[[nodiscard]] const nlohmann::json& id_report() const { return id_report_; }
	static std::filesystem::path id_table_path(const std::filesystem::path& world);

	/// Sesja na świecie zbudowanym w pamięci (bez pliku źródłowego); używana m.in. w testach.
	static std::unique_ptr<WorldSession> from_world(std::string session_id, std::unique_ptr<zenkit::World> world,
	                                                zenkit::GameVersion version = zenkit::GameVersion::GOTHIC_2);

	[[nodiscard]] const std::string& id() const noexcept { return id_; }
	[[nodiscard]] const std::filesystem::path& source() const noexcept { return source_; }
	[[nodiscard]] bool in_edit() const noexcept { return edit_active_; }

	// --- Zapytania (dozwolone zawsze) ---
	[[nodiscard]] nlohmann::json summary() const;
	[[nodiscard]] nlohmann::json find_vobs(std::optional<std::string> name_contains,
	                                       std::optional<std::string> type,
	                                       std::optional<std::string> visual_contains,
	                                       size_t limit, size_t offset = 0) const;
	[[nodiscard]] nlohmann::json hierarchy(std::optional<std::string> root_id, int max_depth) const;
	[[nodiscard]] nlohmann::json get_object(const std::string& id) const;
	[[nodiscard]] nlohmann::json waynet_summary() const;
	/// I04: dla nazw punktów spawnu (Wld_InsertNpc) zwraca {point, found, kind: waypoint|vob, id?, type?, position?}; nazwy bez
	/// rozróżniania wielkości liter (jak Upper() w Spacerze); najpierw waypointy WayNetu, potem VObe (freepointy to zCVobSpot).
	[[nodiscard]] nlohmann::json resolve_spawn_points(const std::vector<std::string>& names) const;
	[[nodiscard]] nlohmann::json list_waypoints(bool main_list_only, size_t limit, size_t offset = 0) const;
	/// Freepointy (VOby zCVobSpot, zwykle FP_*) oraz raport do potwierdzenia interpretacji na prawdziwych danych.
	[[nodiscard]] nlohmann::json list_freepoints(size_t limit) const;
	// --- Analiza WayNet (graf; nie nawigacja silnika) ---
	[[nodiscard]] nlohmann::json waynet_analysis(size_t limit) const;
	[[nodiscard]] nlohmann::json nearest_waypoints(const std::array<float, 3>& pos, size_t k, float max_distance) const;
	[[nodiscard]] nlohmann::json waypoint_path(const std::string& from, const std::string& to) const;
	[[nodiscard]] nlohmann::json waypoint_reachable(const std::string& from, size_t limit) const;
	[[nodiscard]] nlohmann::json waynet_export() const;
	/// Dodaje węzły i krawędzie z formatu `waynet_export` (atomowo, jeden krok undo); istniejące nazwy są pomijane lub błędem.
	nlohmann::json waynet_import(const nlohmann::json& data, bool skip_existing);
	[[nodiscard]] nlohmann::json freepoint_report() const;
	[[nodiscard]] nlohmann::json list_properties(const std::string& id) const;

	// --- Wyszukiwanie przestrzenne i analiza ---
	[[nodiscard]] nlohmann::json find_near(const std::array<float, 3>& center, float radius,
	                                       std::optional<std::string> type, size_t limit) const;
	[[nodiscard]] nlohmann::json find_in_box(const std::array<float, 3>& min, const std::array<float, 3>& max,
	                                         std::optional<std::string> type, size_t limit, bool intersect = false) const;
	[[nodiscard]] nlohmann::json surroundings(const std::string& id, float radius) const;
	[[nodiscard]] nlohmann::json geometry_analysis() const;
	/// Analiza współrzędnych tekstur: wartości nieskończone/NaN, skrajne, wielokąty o jednakowych UV (tylko odczyt).
	/// Progi raportu błędnych UV ze Spacera (UVReporterForm); domyślne wartości jak w MatManager.h.
	struct UvLimits {
		float min_area = 0.001f, max_area = 5.0f, max_stretch = 15.0f, max_angle_deg = 35.0f;
		bool ignore_no_collision = false;
	};
	[[nodiscard]] nlohmann::json uv_analysis(float extreme_limit, size_t limit, const std::optional<UvLimits>& spacer = std::nullopt) const;
	/// Promień względem trójkątów siatki świata (pełne przeszukanie; bez struktury przyspieszającej).
	/// solid_only: pomija materiały z wyłączoną kolizją (liście, trawa) — tak wyznaczamy podłoże.
	[[nodiscard]] nlohmann::json raycast(const std::array<float, 3>& origin, const std::array<float, 3>& direction,
	                                     float max_distance, bool solid_only = false) const;
	/// Pary VObów o nakładających się bboxach (z marginesem), bez par przodek-potomek.
	[[nodiscard]] nlohmann::json find_overlaps(std::optional<std::string> type, float margin, size_t limit,
										  std::optional<std::array<float, 3>> area_min = std::nullopt,
										  std::optional<std::array<float, 3>> area_max = std::nullopt) const;
	/// Kontrola miejsca na obiekt: podłoże pod środkiem, kolidujące VOby i wielokąty siatki w prostopadłościanie.
	[[nodiscard]] nlohmann::json placement_check(const std::array<float, 3>& center,
	                                             const std::array<float, 3>& half_extents) const;
	/// Opuszcza obiekt na podłoże (promień w dół); wymaga sesji edycji.
	nlohmann::json place_on_ground(const std::string& id, float offset_y, bool with_children, bool align_to_normal = false);
	/// Rozmieszcza obiekty na powierzchni siatki w obszarze (koło lub prostokąt XZ): promień w dół, ograniczenie nachylenia,
	/// minimalny odstęp, brak kolizji bbox z istniejącymi VObami, opcjonalne ustawienie wzdłuż normalnej i losowy obrót wokół osi Y.
	/// Deterministyczne dla danego ziarna. Atomowe (wymaga sesji edycji). dry_run=true tylko planuje pozycje.
	struct ScatterParams {
		std::string type, name_prefix, visual;
		std::optional<std::string> parent_id;
		nlohmann::json properties = nlohmann::json::object();
		std::array<float, 2> area_a {0, 0}, area_b {0, 0}; // koło: a=środek, b[0]=promień; prostokąt: a=min, b=max (XZ)
		bool circle = true;
		size_t count = 1;
		unsigned seed = 1;
		float min_spacing = 0, max_slope_deg = 35, offset_y = 0;
		std::array<float, 3> half_extents {0, 0, 0}; // połowy bboxa kandydata do testu kolizji (0 = pomiń)
		bool align_to_normal = false, random_yaw = true, dry_run = false;
		float min_radius = 0;                              // koło: pierścień (obozowisko wokół środka)
		bool face_center = false;                          // koło: obiekty zwrócone ku środkowi (kierunek "at")
		std::vector<std::array<float, 3>> avoid_discs;     // {x, z, promień}: zabronione dyski XZ (inne warstwy)
	};
	nlohmann::json scatter_objects(const ScatterParams& params);
	/// Proceduralne zaludnianie obszaru według reguł: warstwy (np. drzewa, krzaki, obozowisko) z zestawami zasobów (wagi),
	/// odstępami, nachyleniem, unikaniem innych warstw i pierścieniem wokół środka. Deterministyczne; dry_run planuje.
	/// Atomowe (jedno cofnięcie). Spec: patrz polecenie populate_region.
	nlohmann::json populate_region(const nlohmann::json& spec);
	/// Diagnostyka świata z propozycjami napraw: lista {severity, code, id, message, fix:{command, params, safe}|null}.
	/// Naprawy są poleceniami API (bez parametru session) do wykonania w sesji edycji (patrz repair_world).
	[[nodiscard]] nlohmann::json diagnose(bool check_ground, float waypoint_tolerance, size_t limit) const;
	/// Siatka dostępności terenu (próbkowanie XZ promieniami); definicja w world_navigation.cc.
	struct NavGrid;
	[[nodiscard]] NavGrid build_nav_grid(const std::array<float, 2>& amin, const std::array<float, 2>& amax, float cell, float max_slope_deg,
	                                     float max_step, float clearance, size_t levels) const;
	/// Analiza dostępności: składowe spójności, nieosiągalne obszary, punkty poza siatką, krawędzie WayNetu bez przejścia (tylko odczyt).
	[[nodiscard]] nlohmann::json navigation_analysis(const std::array<float, 2>& amin, const std::array<float, 2>& amax, float cell,
	                                                 float max_slope_deg, float max_step, float clearance, size_t levels, size_t limit) const;
	/// Proponuje waypointy i krawędzie WayNetu w obszarze; apply=true dodaje je (atomowo, wymaga sesji edycji).
	/// Dodaje waypointy i krawędzie jako jedną atomową operację (wymaga sesji edycji).
	nlohmann::json apply_waypoint_plan(const std::vector<std::pair<std::string, std::array<float, 3>>>& points,
	                                   const std::vector<std::pair<std::string, std::string>>& edges);
	nlohmann::json suggest_waypoints(const std::array<float, 2>& amin, const std::array<float, 2>& amax, float cell, float max_slope_deg,
	                                 float max_step, float clearance, size_t levels, float spacing, float link_distance, size_t max_links,
	                                 size_t min_component_cells, const std::string& name_prefix, size_t max_points, bool apply);
	/// Zestaw zmian A→B (format zenbridge-changeset-1): dodania, usunięcia, zmiany pól i właściwości, zmiany rodzica, WayNet.
	[[nodiscard]] static nlohmann::json changeset_create(const WorldSession& a, const WorldSession& b, bool include_waynet, double tolerance);
	/// Stosuje zestaw zmian w tej sesji (sesja edycji; atomowo, jedno cofnięcie). Konflikty: skip (raport) lub abort (nic nie zmienia).
	/// only: {indices?, kinds?, key_prefix?} wybiera podzbiór. dry_run planuje i cofa.
	nlohmann::json changeset_apply(const nlohmann::json& changeset, bool dry_run, const std::string& on_conflict, const nlohmann::json& only);
	/// Wykonuje fn jako jedną atomową operację (błąd/wyjątek cofa wszystko).
	nlohmann::json run_atomic(const std::function<nlohmann::json()>& fn);
	/// Wszystkie niepuste nazwy wizualizacji VOb wraz z liczbą użyć.
	[[nodiscard]] std::map<std::string, size_t> visual_names() const;
	/// Wizualizacje obiektow podzielone na: zwykle VObY (objects) i zrodla geometrii poziomu zCVobLevelCompo (level).
	/// Zrodla poziomu (np. NEWWORLD_PART_CITY_P01.3DS) sa wkompilowane w blok MeshAndBsp, wiec ich brak w zasobach nie blokuje.
	void visual_names_split(std::map<std::string, size_t>& objects, std::map<std::string, size_t>& level) const;

	// --- Zaznaczenia i operacje masowe (atomowe: błąd cofa całe wywołanie) ---
	nlohmann::json select_set(const std::string& name, const nlohmann::json& targets);
	[[nodiscard]] nlohmann::json selections() const;
	nlohmann::json delete_selection(const std::string& name);
	[[nodiscard]] std::vector<std::string> resolve_targets(const nlohmann::json& targets) const;
	/// Obiekty spełniające zapytanie (te same warunki co targets.query), stronami. Tylko odczyt.
	[[nodiscard]] nlohmann::json query_objects(const nlohmann::json& query, size_t limit, size_t offset) const;
	/// Nazwy filtrów zaznaczania zgodnych ze Spacerem (24 pozycje listy „Multi selection").
	[[nodiscard]] static std::vector<std::string> selection_filters();
	nlohmann::json bulk_set_property(const nlohmann::json& targets, const std::string& field, const nlohmann::json& value);
	nlohmann::json bulk_move(const nlohmann::json& targets, const std::array<float, 3>& offset);
	nlohmann::json bulk_reparent(const nlohmann::json& targets, const std::optional<std::string>& new_parent_id);
	nlohmann::json bulk_rename(const nlohmann::json& targets, const std::string& pattern, int start);
	/// Zmienia rodzica (pozycje są w przestrzeni świata, więc nie ulegają zmianie); new_parent_id puste = korzeń świata.
	nlohmann::json reparent_object(const std::string& id, const std::optional<std::string>& new_parent_id);
	/// Obiekty odwołujące się do nazwy obiektu przez tekstowe właściwości klas.
	[[nodiscard]] nlohmann::json find_references(const std::string& id) const;
	/// Zmienia nazwę; z update_references=true aktualizuje tylko właściwości wskazujące VOba (ZB-04); identyczny tekst w innych polach zostaje (raportowany w unchanged_text_matches). Odmawia, gdy nazwa nie jest unikalna.
	nlohmann::json rename_object(const std::string& id, const std::string& new_name, bool update_references);
	/// Tworzy zCVob-grupę w środku ciężkości obiektów i przenosi je pod nią.
	nlohmann::json group_objects(const nlohmann::json& targets, const std::string& name);
	/// Obraca grupy (obiekty i ich potomków) wokół punktu: pozycje i macierze obrotu.
	/// Powiela cele count razy: liniowo (offset * k) albo promieniście (obrót o k * degrees wokół pivot/axis). Atomowe.
	nlohmann::json array_objects(const nlohmann::json& targets, size_t count, const std::array<float, 3>& offset,
	                             const std::optional<std::array<float, 3>>& pivot, const std::array<float, 3>& axis, float degrees);
	nlohmann::json rotate_group(const nlohmann::json& targets, const std::array<float, 3>& pivot,
	                            const std::array<float, 3>& axis, double degrees);
	/// Wyszukuje i zamienia fragment tekstu w polu (name lub tekstowa właściwość klasy); dry_run tylko raportuje.
	nlohmann::json replace_in_property(const nlohmann::json& targets, const std::string& field, const std::string& find,
	                                   const std::string& replacement, bool dry_run);
	/// Kopiuje obiekty (z poddrzewami) z innej sesji do tej; nowe identyfikatory, opcjonalny rodzic i przesunięcie.
	nlohmann::json copy_objects_from(const WorldSession& source, const std::vector<std::string>& ids,
	                                 const std::optional<std::string>& parent_id, const std::array<float, 3>& offset);
		nlohmann::json bulk_remove(const nlohmann::json& targets, bool recursive);
	nlohmann::json bulk_duplicate(const nlohmann::json& targets, const std::array<float, 3>& offset);
	[[nodiscard]] nlohmann::json materials() const;
	[[nodiscard]] nlohmann::json geometry_summary() const;
	/// Drzewo BSP: liczba wezlow, lisci i sektorow (nazwa, liczba wezlow, liczba portali) - tylko odczyt.
	[[nodiscard]] nlohmann::json bsp_summary() const;
	[[nodiscard]] nlohmann::json bsp_locate(nlohmann::json const& positions) const;
	/// Graf zależności wyzwalaczy/moverów/masterów kodu po nazwach (pola target*, slaves) + odwołania do skryptów.
	[[nodiscard]] nlohmann::json dependency_graph(const std::optional<std::string>& root, const std::string& direction, size_t max_depth, size_t limit) const;
	/// Eksport siatki świata do nowego pliku Wavefront OBJ (tylko odczyt świata; bez nadpisywania).
	/// source=true: postac zrodlowa do ponownej kompilacji (bez wielokatow LOD, nazwy materialow bez prefiksu sektora S:<nazwa>_).
	[[nodiscard]] nlohmann::json export_mesh_obj(const std::filesystem::path& output, bool include_uv, bool include_normals,
	                                             bool source = false) const;
	/// Podmienia skompilowana geometrie swiata (MeshAndBsp: siatka, BSP i oryginalne bajty sekcji) na geometrie z innego pliku ZEN.
	nlohmann::json replace_world_geometry(const std::filesystem::path& path);
	[[nodiscard]] nlohmann::json validate() const;

	// --- Sesja edycji ---
	nlohmann::json begin_edit();
	nlohmann::json commit_edit();
	nlohmann::json rollback_edit();
	/// Cofa ostatnie kroki bieżącej sesji (krok = jedna operacja albo całe wywołanie masowe).
	nlohmann::json undo(size_t steps = 1);
	nlohmann::json redo(size_t steps = 1);
	[[nodiscard]] nlohmann::json changes() const;
	/// Znacznik historii do podglądu (dry-run) i transakcji wsadowych; wymaga aktywnej sesji edycji.
	[[nodiscard]] size_t history_mark() const;
	/// Wszystkie operacje od begin do end są jednym krokiem undo/redo (wsad z single_undo).
	/// Obiekty klas nieznanych ZenKit: pola i wartości z pliku BIN_SAFE razem ze zmianami tej sesji.
	[[nodiscard]] nlohmann::json unknown_objects() const;
	/// Obiekt klasy, którą zna silnik, a nie zna ZenKit (engine_classes). `fields` to pola archiwum silnika, np. {"reverbPreset": 5}.
	nlohmann::json add_engine_object(const std::string& type, const std::string& name, const std::array<float, 3>& position, const std::optional<std::array<float, 9>>& rotation, const std::string& visual,
	                                 const nlohmann::json& box, const std::string& parent_id, const nlohmann::json& fields);
	nlohmann::json remove_unknown_object(size_t object);
	nlohmann::json set_unknown_field(size_t object, const std::string& field, size_t occurrence, const nlohmann::json& value);
	void begin_undo_group();
	void end_undo_group() { active_group_ = 0; }
	/// Raport zmian wykonanych po znaczniku.
	[[nodiscard]] nlohmann::json changes_since(size_t mark) const;
	/// Cofa wszystkie operacje po znaczniku i usuwa je (także stos redo).
	void rollback_to(size_t mark);

	// --- Operacje edycji (wymagają aktywnej sesji edycji) ---
	nlohmann::json set_property(const std::string& id, const std::string& field, const nlohmann::json& value);
	/// Edycja materiału siatki świata (po indeksie z list_materials); obsługuje undo/redo.
	/// Szczegóły wielokąta: wierzchołki, UV, normalne, materiał (tylko odczyt).
	[[nodiscard]] nlohmann::json get_polygon(size_t polygon) const;
	/// Ustawia UV wielokąta (tablica [u,v] na wierzchołek); tworzy nowe cechy, więc nie zmienia innych wielokątów.
	nlohmann::json set_polygon_uv(size_t polygon, const std::vector<std::array<float, 2>>& uvs);
	/// Przesunięcie/skala/obrót UV wielu wielokątów wokół pivot (jedna operacja undo).
	nlohmann::json transform_uv(const std::vector<size_t>& polygons, const std::array<float, 2>& offset,
	                            const std::array<float, 2>& scale, float rotate_degrees, const std::array<float, 2>& pivot);
	/// Klatki kluczowe kamery fabularnej (zCCSCamera): dodanie/usunięcie przez odczyt-modyfikację-zapis właściwości (undo).
	nlohmann::json camera_add_frame(const std::string& id, bool target, const nlohmann::json& frame, std::optional<size_t> index);
	nlohmann::json camera_remove_frame(const std::string& id, bool target, size_t index);
	/// Wielokąty wg materiału (indeks) i/lub fragmentu nazwy tekstury; tylko odczyt.
	[[nodiscard]] nlohmann::json find_polygons(std::optional<size_t> material, const std::string& texture_contains, size_t limit, size_t offset) const;
	/// Przypisuje wielokątom inny materiał (jeden krok undo).
	nlohmann::json set_polygon_material(const std::vector<size_t>& polygons, size_t material);
	// --- Presety świateł (biblioteka po stronie ZenBridge; nie jest to plik presetów silnika) ---
	/// Referencje VObów do skryptów Daedalus (instancje przedmiotów/NPC, funkcje, efekty cząsteczkowe):
	/// lista {id, property, value, expect}; expect to klasa instancji (C_ITEM, C_NPC, C_PARTICLEFX) albo FUNCTION.
	[[nodiscard]] nlohmann::json script_references() const;
	/// Reguły kontroli świata jak w raporcie błędów Spacera (limit zgłoszeń zwracanych; liczby dotyczą wszystkich). Pusty lookup = bez
	/// reguł zależnych od skryptów; lookup(nazwa, rodzaj): rodzaj to C_ITEM, C_SFX, FUNCTION, FUNCTION_STATE (nazwa_S0..S4) albo SYMBOL.
	using ScriptLookup = std::function<bool(const std::string&, const std::string&)>;
	[[nodiscard]] nlohmann::json check_rules(const ScriptLookup& lookup, size_t limit, const std::function<bool(const std::string&)>& has_texture = {},
	                                         const std::function<bool(const std::string&)>& item_has_visual = {}) const;
	/// Stan sesji poza historią cofania (zaznaczenia, biblioteka presetów świateł) — do wsadów atomowych i dry-run.
	struct AuxState {
		std::map<std::string, std::vector<std::string>> selections;
		std::map<std::string, std::shared_ptr<zenkit::VLight>> light_presets;
	};
	[[nodiscard]] AuxState aux_snapshot() const;
	void aux_restore(const AuxState& state);
	[[nodiscard]] nlohmann::json light_presets() const;
	/// Tworzy preset z istniejącego światła (`from_id`) albo z wartości domyślnych + `overrides`.
	nlohmann::json light_preset_create(const std::string& name, const std::optional<std::string>& from_id, const nlohmann::json& overrides);
	nlohmann::json light_preset_set(const std::string& name, const std::string& field, const nlohmann::json& value);
	nlohmann::json light_preset_delete(const std::string& name);
	/// Odświeża preset z parametrów światła `from_id`.
	nlohmann::json light_preset_update_from_vob(const std::string& name, const std::string& from_id);
	/// Stosuje preset do świateł `ids` albo (puste) do wszystkich świateł używających tej nazwy presetu (jak Spacer).
	nlohmann::json light_preset_apply(const std::string& name, const std::vector<std::string>& ids);
	[[nodiscard]] nlohmann::json light_presets_export() const;
	nlohmann::json light_presets_import(const nlohmann::json& data, bool overwrite);
	nlohmann::json set_material(size_t index, const std::string& field, const nlohmann::json& value);
		nlohmann::json move_object(const std::string& id, const std::array<float, 3>& value, bool relative,
	                          bool with_children = false);
	/// Eksport poddrzewa jako prefabu (nowy plik ZEN) i import prefabu do świata.
	nlohmann::json export_prefab(const std::string& id, const std::filesystem::path& output, bool recenter);
	/// Eksport wielu obiektów (fragment świata) jako jeden prefab; zagnieżdżone obiekty wchodzą z przodkiem.
	nlohmann::json export_prefab(const std::vector<std::string>& ids, const std::filesystem::path& output, bool recenter);
	nlohmann::json import_prefab(const std::filesystem::path& path, std::optional<std::string> parent_id,
	                             const std::array<float, 3>& offset, const std::string& name_prefix = "", const std::string& name_conflict = "keep");
	nlohmann::json rotate_object(const std::string& id, const std::array<float, 3>& axis, double degrees);
	nlohmann::json add_object(const std::string& type,
	                          const std::string& name,
	                          const std::array<float, 3>& position,
	                          const std::optional<std::array<float, 9>>& rotation,
	                          const std::optional<std::string>& visual,
	                          const std::optional<std::string>& parent_id,
	                          const nlohmann::json& properties = nlohmann::json::object());
	/// Zmienia klasę VOba: identyfikator, pozycja, pola wspólne i poddrzewo zostają. Pola, których nowa klasa nie ma,
	/// wymagają allow_loss (błąd conversion_would_lose_fields z listą pól). Cofnięcie i ponowienie działają.
	nlohmann::json convert_object(const std::string& id, const std::string& new_type, bool allow_loss);

	// --- WayNet (punkty identyfikowane unikalną nazwą) ---
	nlohmann::json add_waypoint(const std::string& name, const std::array<float, 3>& position,
	                            const std::array<float, 3>& direction, bool in_main_list);
	nlohmann::json remove_waypoint(const std::string& name, bool remove_edges);
	nlohmann::json set_waypoint(const std::string& name, const std::string& field, const nlohmann::json& value);
	/// Zmienia prefiks nazw waypointów (atomowo; błąd przy kolizji nazw, nic nie zmienia).
	nlohmann::json rename_waypoints_prefix(const std::string& from_prefix, const std::string& to_prefix);
	/// Scala `drop` w `keep`: krawędzie `drop` przechodzą na `keep` (bez pętli i duplikatów), potem `drop` jest usuwany.
	nlohmann::json merge_waypoints(const std::string& keep, const std::string& drop);
	/// Pary waypointów bliżej niż `tolerance` (tylko odczyt).
	[[nodiscard]] nlohmann::json find_close_waypoints(float tolerance, size_t limit) const;
	nlohmann::json connect_waypoints(const std::string& a, const std::string& b);
	nlohmann::json disconnect_waypoints(const std::string& a, const std::string& b);
	nlohmann::json remove_object(const std::string& id, bool recursive);
	/// Opcje kopiowania poddrzewa (typ w zakresie przestrzeni nazw: GCC odrzuca domyślny argument z zagnieżdżonej struktury z inicjalizatorami).
	using DuplicateOptions = zenbridge::offline::DuplicateOptions;
	nlohmann::json duplicate_object(const std::string& id, const std::array<float, 3>& offset, const DuplicateOptions& options = {});

	// --- Zapis (EKSPERYMENTALNY, domyślnie wyłączony w interfejsie) ---
	/// `backup_dir` (opcjonalnie): przed zapisem plik źródłowy jest kopiowany do tego katalogu
	/// (`<nazwa>.<fnv1a64>.bak`) i weryfikowany sumą kontrolną FNV-1a 64 (wykrywa przypadkowe uszkodzenia, nie jest kryptograficzna).
	/// Zezwala na zapis mimo pominiętych nieznanych klas (utrata danych!). Domyślnie false.
	void set_allow_class_loss(bool allow) { allow_class_loss_ = allow; }
	[[nodiscard]] const std::vector<std::string>& unknown_classes() const noexcept { return unknown_classes_; }
	/// ZB-11: klasy z polami, których ZenKit nie odczytał; zapis je zgubi, dopóki allow_class_loss nie jest włączone.
	[[nodiscard]] const std::vector<std::string>& partial_classes() const noexcept { return partial_classes_; }
	/// A-02: czy plik źródłowy odczytano bez strat. Łączy komunikaty parsera (błędy i ostrzeżenia), klasy odczytane częściowo
	/// i niezależne porównanie surowych pól (source_audit). Wynik: ok, losses, accept_loss (skrót dokładnie tej listy strat).
	[[nodiscard]] nlohmann::json source_integrity() const;
	/// Świadoma zgoda na straty z source_integrity(). `token` musi być skrótem aktualnej listy; inna lista = odmowa.
	nlohmann::json accept_source_losses(const std::string& token);
	/// Rzuca OfflineError, gdy plik źródłowy ma niezaakceptowane straty. `purpose` trafia do komunikatu.
	void require_source_integrity(const std::string& purpose) const;
	/// Wynik audytu policzony już w procesie potomnym przy otwarciu (oszczędza drugi odczyt).
	void set_source_audit(nlohmann::json audit) { source_audit_ = std::move(audit); }
	/// Wczytuje plik, od razu zapisuje go w pamięci w tym samym formacie i porównuje surowe pola z oryginałem.
	static nlohmann::json audit_source(const std::filesystem::path& path);
	/// `ascii`=true: zapis w wariancie ASCII (VObe niespakowane jak w plikach Spacera; liczby zaokrąglone do 6 miejsc,
	/// weryfikacja z tolerancją 1e-5). Wymaga poprawki ZenKit 0004.
	/// Szybki eksport bieżącego stanu (także w trakcie edycji) do nowego pliku dla podglądu w silniku.
	/// Bez weryfikacji, kopii zapasowej i tabeli ID: to nie jest zapis świata.
	nlohmann::json export_preview(const std::filesystem::path& output);
	/// `during_edit`=true: zapisuje bieżący stan trwającej sesji edycji i niczego w niej nie zmienia (stos Undo/Redo zostaje).
	nlohmann::json save_experimental(const std::filesystem::path& output, std::filesystem::path backup_dir = {},
	                                 bool ascii = false, bool keep_failed = false, bool binsafe = true,
	                                 bool allow_mesh_reserialization = false, bool uncompiled = false, bool during_edit = false);

	/// `binsafe`=true: zapis w wariancie BIN_SAFE (format oryginalnych światów; enumy 32-bitowe, wartości zastane
	/// zachowane bez zmian). Nie łączy się z `ascii`.
	/// Program używany do weryfikacji zapisu w osobnym procesie (zenbridge-offline --fingerprint).
	void set_verifier(std::filesystem::path exe, unsigned timeout_ms = 120000,
	                  std::vector<std::string> args = {"--fingerprint"}) {
		verifier_ = std::move(exe);
		verify_timeout_ms_ = timeout_ms;
		verifier_args_ = std::move(args);
	}

	/// Limit pamięci (MB) procesu weryfikującego zapis; 0 = bez limitu.
	void set_child_memory_limit_mb(unsigned mb) { child_memory_mb_ = mb; }

	/// Odcisk świata z pliku (wywoływany w procesie weryfikującym).
	/// Odcisk bieżącego (edytowanego) stanu świata w pamięci.
	[[nodiscard]] nlohmann::json fingerprint() const;
	/// Włącza/wyłącza indeks siatki dla raycast na dużych siatkach (wyłączenie = pełne przeszukanie; do porównań i diagnostyki).
	void set_spatial_index(bool enabled) { use_grid_ = enabled; }
	/// Wstepna kontrola otwarcia w procesie potomnym: ten sam odczyt co open(), bez liczenia odcisku. Rzuca przy bledzie.
	static nlohmann::json check_file_loads(const std::filesystem::path& path);
	static nlohmann::json fingerprint_file(const std::filesystem::path& path);

	// --- Porównanie (tylko odczyt obu plików) ---
	static nlohmann::json compare(const std::filesystem::path& a, const std::filesystem::path& b);

private:
	WorldSession() = default;

	/// partial_classes: klasy, których obiekty ZenKit odczytał tylko częściowo (pola niezrozumiane są pomijane).
	static std::unique_ptr<zenkit::World> load_world(const std::filesystem::path& path, zenkit::GameVersion& version,
	                                                 std::vector<std::string>* unknown_classes = nullptr,
	                                                 std::vector<std::string>* partial_classes = nullptr,
		                                                 std::vector<std::string>* reader_errors = nullptr);
	void reindex();
	void index_subtree(const std::shared_ptr<zenkit::VirtualObject>& obj, const zenkit::VirtualObject* parent);
	void unindex_subtree(const zenkit::VirtualObject* obj);
	void assign_ids_from_scratch();
	/// ZB-15: world_sha256 = SHA-256 pliku, z ktorego czytamy; tabela z tym samym skrótem daje dopasowanie strukturalne.
	nlohmann::json apply_id_table(const nlohmann::json& table, const std::string& world_sha256 = {});
	nlohmann::json id_report_;
	[[nodiscard]] const zenkit::VirtualObject& object(const std::string& id) const;
	[[nodiscard]] std::shared_ptr<zenkit::VirtualObject> shared_object(const std::string& id) const;
	[[nodiscard]] std::string id_of(const zenkit::VirtualObject* obj) const;
	[[nodiscard]] nlohmann::json vob_json(const zenkit::VirtualObject& obj, bool detailed) const;
	void require_edit(const char* operation) const;
	void record(ChangeRecord change);
	std::string allocate_id();
	std::shared_ptr<zenkit::VirtualObject> deep_clone(const zenkit::VirtualObject& src);
	void visit(const std::function<void(const zenkit::VirtualObject&, const zenkit::VirtualObject*, int)>& fn) const;

	/// Miejsce obiektu w drzewie (rodzic lub null dla korzenia i indeks wśród rodzeństwa).
	struct Slot {
		std::shared_ptr<zenkit::VirtualObject> parent;
		size_t index = 0;
	};
	Slot detach(const std::shared_ptr<zenkit::VirtualObject>& obj);
	void attach(const std::shared_ptr<zenkit::VirtualObject>& obj, const Slot& slot);
	/// Zapamiętuje edytowalne pola obiektu i zwraca cofnięcie (używane przez set_property/move/rotate).
	/// Zapamiętane pola edytowalne obiektu (do cofania i ponawiania).
	struct FieldSnapshot {
		std::string name, preset;
		std::shared_ptr<zenkit::Visual> visual;
		std::string visual_name;
		bool show_visual = false, cd_static = true, cd_dynamic = true, vob_static = false;
		zenkit::Vec3 position;
		zenkit::Mat3 rotation;
		zenkit::AxisAlignedBoundingBox bbox;
		// Klatki kluczowe zCMover sa pozycjami w swiecie: przesuniecie VOba musi przesuwac je razem z nim.
		bool is_mover = false;
		std::vector<zenkit::AnimationSample> keyframes;
	};
	static FieldSnapshot capture_fields(const zenkit::VirtualObject& obj);
	static void apply_fields(zenkit::VirtualObject& obj, const FieldSnapshot& f);
	void push_field_op(const std::shared_ptr<zenkit::VirtualObject>& obj, const FieldSnapshot& before);
	/// Zwalnia obiekty o ID >= first_id, ktorych nie ma juz w swiecie (po cofnieciu zmian).
	void release_detached_from(std::uint64_t first_id);
	/// next_id_ w chwili begin_edit: granica dla zwalniania obiektow przy rollback_edit.
	std::optional<std::set<std::string>> visual_baseline_; ///< obiekty ze złą klasą wizualizacji zastane przed pierwszą edycją
	std::uint64_t edit_first_id_ = 1;
	Slot slot_of(const std::shared_ptr<zenkit::VirtualObject>& obj) const;
	void push_op(std::function<void()> undo, std::function<void()> redo);
	// Operacja zmieniająca siatkę lub materiały: oznacza wpis w historii, dzięki czemu undo/redo/rollback odwracają stan flagi.
	void push_mesh_op(std::function<void()> undo, std::function<void()> redo);
	// Czy bieżący stan (po wszystkich zastosowanych operacjach) różni się od pliku źródłowego w części siatki/BSP.
	bool mesh_changed() const;
	/// Zmieniona siatka, którą silnik wczytuje po ponownej serializacji: znane zmiany (materiały, UV) na skompilowanej sekcji silnika.
	bool mesh_edit_savable() const;
	/// Czy biezaca geometria pochodzi z replace_world_geometry (jej bajty sa oryginalnym zapisem silnika).
	bool mesh_replaced() const;
	void undo_all();
	[[nodiscard]] nlohmann::json changes_report(size_t* count = nullptr) const;
	/// Wykonuje `fn` atomowo: przy wyjątku cofa wszystkie operacje wykonane w ramach wywołania.
	template <class Fn> nlohmann::json atomically(Fn&& fn);
	[[nodiscard]] std::shared_ptr<zenkit::WayPoint> find_waypoint(const std::string& name) const;
	[[nodiscard]] std::ptrdiff_t find_edge(const zenkit::WayPoint* a, const zenkit::WayPoint* b) const;

	std::string id_;
	bool use_grid_ = true;
	struct TriGrid;
	[[nodiscard]] std::shared_ptr<TriGrid> build_grid() const;
	/// Leniwy indeks siatki trójkątów (XZ) dla raycast. Jest unieważniany przy każdej zmianie siatki (push_op, także undo/redo i podmiana geometrii).
	mutable std::shared_ptr<TriGrid> grid_;
	/// Klasy obiektów nieznane ZenKit przy odczycie: takie obiekty są pomijane i znikną przy zapisie.
	std::vector<std::string> unknown_classes_;
	// Identyfikatory znanych VOb-ów w kolejności preorder (jak w pliku źródłowym) i odpowiedni wykaz zapisu (G-07).
	std::vector<std::string> source_vob_ids_;
	[[nodiscard]] std::vector<std::string> vob_ids_preorder() const;
	/// ZB-11: klasy, których obiekty nie zostały odczytane w całości (nieznane pola znikną przy zapisie).
	std::vector<std::string> partial_classes_;
	/// Zmiany obiektów nieznanych klas w kolejności wykonania; nakładane na plik źródłowy przy zapisie i podglądzie.
	struct UnknownOp {
		enum class Kind { Edit, Insert, Remove };
		Kind kind = Kind::Edit;
		UnknownEdit edit;           // Edit
		std::string unit;           // Insert: archiwum z jednym obiektem
		std::ptrdiff_t parent = -1; // Insert: numer rodzica wśród znanych VOb-ów pliku źródłowego (-1 = korzeń)
		std::string cls;            // Insert: łańcuch klasy
		size_t removed = 0;         // Remove: numer jednostki
	};
	std::vector<UnknownOp> unknown_ops_;
	[[nodiscard]] std::set<std::string> unknown_class_set() const;
	void change_unknown(std::vector<UnknownOp> ops, std::vector<std::string> classes, ChangeRecord change);
	[[nodiscard]] std::string source_with_unknown_edits() const;
	nlohmann::json carry_unknown(const std::filesystem::path& work);
	/// Komunikaty parsera (ERROR i WARNING) poza tymi, które nie oznaczają żadnej straty.
	std::vector<std::string> reader_errors_;
	mutable nlohmann::json source_audit_;
	[[nodiscard]] std::function<bool(const zenkit::VirtualObject&)> object_filter(const nlohmann::json& query, bool& filtered) const;
	std::string accepted_losses_;
	/// Odrzuca plik pomocniczy (prefab, geometria), którego odczyt zgłosił straty.
	static void require_clean_read(const std::filesystem::path& path, const std::vector<std::string>& unknown, const std::vector<std::string>& partial,
	                               const std::vector<std::string>& errors, const std::string& purpose);
	bool allow_class_loss_ = false;
	std::map<std::string, std::shared_ptr<zenkit::VLight>> light_presets_;
	using UvEdits = std::vector<std::pair<size_t, std::vector<std::array<float, 2>>>>;
	nlohmann::json apply_uv_edits(const UvEdits& edits);
	std::filesystem::path source_;
	zenkit::GameVersion version_ = zenkit::GameVersion::GOTHIC_2;
	std::unique_ptr<zenkit::World> world_;
	// Trzyma żywe referencje do każdego obiektu zindeksowanego w sesji, aby adres wskaźnika
	// (klucz id_of_) nie mógł zostać ponownie użyty przez nowy obiekt.
	std::vector<std::shared_ptr<zenkit::VirtualObject>> retained_;
	std::unordered_map<const zenkit::VirtualObject*, std::string> id_of_;
	std::map<std::string, std::shared_ptr<zenkit::VirtualObject>> by_id_;
	std::unordered_map<const zenkit::VirtualObject*, const zenkit::VirtualObject*> parent_of_;
	/// Odchylenie macierzy obrotu obiektu przy pierwszej edycji w sesji (granica dla narastania błędu przy wielu edycjach).
	std::unordered_map<const zenkit::VirtualObject*, float> rotation_baseline_;
	uint64_t next_id_ = 1;
	std::filesystem::path verifier_;
	unsigned verify_timeout_ms_ = 120000;
	unsigned child_memory_mb_ = 0;
	std::vector<std::string> verifier_args_ = {"--fingerprint"};
	bool edit_active_ = false;
	// Ostatni zapis: czy sekcja MeshAndBsp została przepisana z oryginalnych bajtów (siatka nieedytowana).
	bool mesh_preserved_ = false;
	// Stan siatki ostatniego zapisu: "absent", "preserved", "replaced", "modified", "reserialized" lub "uncompiled" (patrz save_experimental).
	std::string mesh_state_ = "absent";
	// Stan siatki dla zapisu MeshAndBsp: trwałe zatwierdzone zmiany siatki i mutacja przerwana w połowie.
	bool mesh_committed_ = false;
	bool mesh_uncertain_ = false;
	bool mesh_replaced_committed_ = false;
	friend class MeshMutationGuard;
	// Operacje odwrotne bieżącej sesji edycji (wykonywane od końca przy rollback_edit).
	/// Operacje bieżącej sesji edycji; [0, cursor_) są zastosowane, reszta czeka na redo.
	struct Op {
		std::function<void()> undo;
		std::function<void()> redo;
		std::optional<ChangeRecord> change;
		unsigned group = 0;
		bool mesh = false; // operacja zmienia siatkę lub materiały
		bool mesh_replace = false; // operacja podmienia cala sekcje MeshAndBsp razem z jej bajtami
	};
	std::vector<Op> ops_;
	size_t cursor_ = 0;
	uint64_t pushes_ = 0;                 ///< licznik dodanych operacji; mówi, czy odrzucone polecenie zdążyło coś zmienić
	mutable std::map<size_t, uint64_t> pushes_at_mark_; ///< pushes_ z chwili history_mark, osobno dla każdego znacznika (podgląd bywa zagnieżdżony we wsadzie)
	bool keep_redo_ = false;              ///< atomically: pierwsza operacja odkłada unieważnione redo zamiast je usuwać
	std::vector<Op> kept_redo_;
	/// ZB-22: licznik ID z chwili zaznaczenia historii (history_mark); rollback_to przywraca go.
	mutable std::map<size_t, uint64_t> next_id_at_mark_;
	unsigned group_counter_ = 0;
	unsigned active_group_ = 0;
	std::map<std::string, std::vector<std::string>> selections_;
};

// Gdy mutacja siatki przerwie się przed zarejestrowaniem w historii, stan siatki jest nieznany:
// flaga mesh_uncertain_ wymusza zablokowanie zapisu z zachowaniem oryginalnego MeshAndBsp.
class MeshMutationGuard {
public:
	explicit MeshMutationGuard(WorldSession& session) : session_(session) {}
	MeshMutationGuard(const MeshMutationGuard&) = delete;
	MeshMutationGuard& operator=(const MeshMutationGuard&) = delete;
	~MeshMutationGuard() {
		if (!released_) session_.mesh_uncertain_ = true;
	}
	void release() { released_ = true; }

private:
	WorldSession& session_;
	bool released_ = false;
};

namespace testing {
/// Punkt wstrzyknięcia awarii dla testów zatwierdzania zapisu: zwraca false, aby symulować nieudany rename.
using CommitRenameHook = std::function<bool(const std::filesystem::path& from, const std::filesystem::path& to)>;
/// Ustawia (lub czyści przez nullptr) punkt wstrzyknięcia awarii. Używać wyłącznie w testach.
void set_commit_rename_hook(CommitRenameHook hook);
} // namespace testing

} // namespace zenbridge::offline
