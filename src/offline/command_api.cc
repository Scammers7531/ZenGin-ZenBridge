#include "offline/command_api.hh"
#include "offline/model_import.hh"

#include "offline/errors.hh"
#include "offline/vob_types.hh"
#include "offline/class_properties.hh"
#include "offline/process.hh"

#include <chrono>
#include <cstdio>
#include <random>
#include <algorithm>
#include <cstdlib>
#include <cctype>
#include <set>
#include <fstream>

namespace zenbridge::offline {

using json = nlohmann::json;

namespace {

constexpr const char* kApiVersion = "0.1.0";
constexpr int kProtocol = 1;

const char* type_label(ParamType t) {
	switch (t) {
	case ParamType::String: return "string";
	case ParamType::Number: return "number";
	case ParamType::Integer: return "integer";
	case ParamType::Boolean: return "boolean";
	case ParamType::Vec3: return "vec3 [x,y,z]";
	case ParamType::Mat9: return "mat9 [9 liczb, macierz 3x3 wierszami]";
	case ParamType::Object: return "object";
	case ParamType::Any: return "any";
	}
	return "any";
}

bool matches(const json& v, ParamType t) {
	switch (t) {
	case ParamType::String: return v.is_string();
	case ParamType::Number: return v.is_number();
	case ParamType::Integer: return v.is_number_integer();
	case ParamType::Boolean: return v.is_boolean();
	case ParamType::Vec3:
		return v.is_array() && v.size() == 3 && std::all_of(v.begin(), v.end(), [](const json& x) { return x.is_number(); });
	case ParamType::Mat9:
		return v.is_array() && v.size() == 9 && std::all_of(v.begin(), v.end(), [](const json& x) { return x.is_number(); });
	case ParamType::Object: return v.is_object();
	case ParamType::Any: return true;
	}
	return false;
}

json spec_json(const CommandSpec& spec) {
	json params = json::array();
	for (auto const& p : spec.params) {
		params.push_back({{"name", p.name}, {"type", type_label(p.type)}, {"required", p.required},
		                  {"description", p.description}});
	}
	return json {{"name", spec.name},
	             {"description", spec.description},
	             {"params", params},
	             {"requires_edit_session", spec.requires_edit_session},
	             {"experimental", spec.experimental}};
}

// ZB-09: odpowiedź błędu niesie identyfikator żądania, inaczej klient nie może jej dopasować do wywołania.
json attach_id(json response, const json& request) {
	if (request.is_object() && request.contains("id")) response["id"] = request["id"];
	return response;
}

json error_response(const std::string& command, const std::string& code, const std::string& message, json details) {
	return json {{"ok", false},
	             {"command", command},
	             {"error", {{"code", code}, {"message", message}, {"details", std::move(details)}}}};
}

ParamSpec req(std::string name, ParamType t, std::string desc) {
	return {std::move(name), t, true, std::move(desc)};
}
ParamSpec opt(std::string name, ParamType t, std::string desc) {
	return {std::move(name), t, false, std::move(desc)};
}

std::array<std::array<float, 2>, 2> nav_area(const Params& p) {
	auto const& area = p.raw("area");
	if (!area.is_object()) throw OfflineError("invalid_params", "area musi być obiektem {min:[x,z], max:[x,z]}");
	std::array<std::array<float, 2>, 2> out {};
	int i = 0;
	for (const char* key : {"min", "max"}) {
		if (!area.contains(key) || !area[key].is_array() || area[key].size() != 2 || !area[key][0].is_number() || !area[key][1].is_number())
			throw OfflineError("invalid_params", std::string("area.") + key + " musi być [x,z]");
		out[static_cast<size_t>(i++)] = {area[key][0].get<float>(), area[key][1].get<float>()};
	}
	return out;
}
// N15: bounding box wizualizacji w przestrzeni obiektu (MRM statyczny albo hierarchia modelu). Gdy zasobu
// nie ma albo nie da się go odczytać, zwraca null, a nowy obiekt zostaje bez bbox (jak dotąd).
json visual_object_bbox(CommandApi& api, const std::string& visual) {
	try {
		auto res = api.assets().resolve_visual(visual);
		if (res["found"].is_null()) return nullptr;
		std::string mrm = res["found"].get<std::string>();
		if (mrm.size() >= 4 && (mrm.substr(mrm.size() - 4) == ".MDM" || mrm.substr(mrm.size() - 4) == ".MDL")) mrm = mrm.substr(0, mrm.size() - 4) + ".MDH";
		const bool is_model = mrm.size() >= 4 && mrm.substr(mrm.size() - 4) == ".MDH";
		if (!is_model && (mrm.size() < 4 || mrm.substr(mrm.size() - 4) != ".MRM")) return nullptr;
		const auto info = api.assets().info(mrm);
		const json mesh = is_model ? info["hierarchy"] : info["mesh"];
		if (!mesh.is_object() || !mesh.contains("bbox_min") || !mesh.contains("bbox_max")) return nullptr;
		return json {{"min", mesh["bbox_min"]}, {"max", mesh["bbox_max"]}};
	} catch (const OfflineError&) {
		return nullptr;
	}
}

std::vector<CommandSpec> build_commands() {
	std::vector<CommandSpec> c;
	auto add = [&](std::string name, std::string desc, std::vector<ParamSpec> params, bool edit, bool experimental,
	               std::function<json(CommandApi&, const Params&)> fn) {
		c.push_back({std::move(name), std::move(desc), std::move(params), edit, experimental, std::move(fn)});
	};
	const auto S = ParamType::String;
	const auto N = ParamType::Number;
	const auto I = ParamType::Integer;
	const auto B = ParamType::Boolean;
	const auto V = ParamType::Vec3;
	const auto M = ParamType::Mat9;
	const auto A = ParamType::Any;
	const auto O = ParamType::Object;

	add("capabilities", "Wykaz poleceń z parametrami i flagami.", {}, false, false,
	    [](CommandApi& api, const Params&) { return api.catalog(); });

	add("batch", "Wykonuje listę poleceń. atomic=true (z session) cofa wszystko po pierwszym błędzie; dry_run=true tylko raportuje zmiany.",
	    {req("commands", A, "Tablica żądań {command, params}"), opt("stop_on_error", B, "Zatrzymaj po błędzie (domyślnie true)"),
	     opt("atomic", B, "Wszystko albo nic (wymaga session i aktywnej sesji edycji)"),
	     opt("session", S, "Sesja dla atomic/dry_run"), opt("single_undo", B, "Cały wsad atomowy to jeden krok undo (domyślnie: jeden krok na polecenie)"), opt("dry_run", B, "Wykonaj i cofnij, zwracając planowane zmiany")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.run_batch(p.raw("commands"), p.boolean("stop_on_error", true), p.boolean("atomic", false),
		                         p.opt_str("session"), p.boolean("dry_run", false), p.boolean("single_undo", false));
	    });

	add("journal", "Dziennik wykonanych poleceń zmieniających stan (do odtworzenia przez replay).", {opt("session", S, "Filtr sesji")},
	    false, false, [](CommandApi& api, const Params& p) {
		    json items = json::array();
		    for (auto const& r : api.journal()) {
			    if (p.has("session") && !(r.contains("params") && r["params"].value("session", "") == p.str("session"))) continue;
			    items.push_back(r);
		    }
		    // ZB-10: replayable=false, gdy po zapisie w dzienniku cofnieto zmiany (undo/redo/rollback_edit);
	    // wtedy dziennik nie opisuje stanu i nie wolno go traktowac jak kopii zapasowej.
	    return json {{"count", items.size()}, {"requests", items}, {"replayable", api.journal_complete()}};
	    });

	add("replay", "Odtwarza zapisane żądania (np. z dziennika) w podanej sesji, w aktywnej sesji edycji.",
	    {req("session", S, "Sesja docelowa"), req("requests", A, "Tablica żądań"), opt("atomic", B, "Wszystko albo nic (domyślnie true)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    json cmds = json::array();
		    if (!p.raw("requests").is_array()) throw OfflineError("invalid_params", "requests musi być tablicą");
		    for (auto r : p.raw("requests")) {
			    if (r.is_object() && r.contains("params") && r["params"].is_object() && r["params"].contains("session")) {
				    r["params"]["session"] = p.str("session");
			    }
			    cmds.push_back(r);
		    }
		    return api.run_batch(cmds, true, p.boolean("atomic", true), p.str("session"), false);
	    });

	add("describe_command", "Szczegóły polecenia z automatycznie zbudowanym przykładem żądania.",
	    {req("name", S, "Nazwa polecenia")}, false, false, [](CommandApi& api, const Params& p) {
		    for (auto const& c : api.commands()) {
			    if (c.name != p.str("name")) continue;
			    json example = json::object();
			    for (auto const& ps : c.params) {
				    if (!ps.required) continue;
				    switch (ps.type) {
				    case ParamType::String: example[ps.name] = ps.name == "session" ? "ses_<epoka>_1" : "<tekst>"; break;
				    case ParamType::Number: example[ps.name] = 1.0; break;
				    case ParamType::Integer: example[ps.name] = 1; break;
				    case ParamType::Boolean: example[ps.name] = true; break;
				    case ParamType::Vec3: example[ps.name] = json::array({0, 0, 0}); break;
				    case ParamType::Mat9: example[ps.name] = json::array({1, 0, 0, 0, 1, 0, 0, 0, 1}); break;
				    case ParamType::Object: example[ps.name] = json::object(); break;
				    case ParamType::Any: example[ps.name] = nullptr; break;
				    }
			    }
			    auto spec = spec_json(c);
			    spec["example_request"] = json {{"protocol", 1}, {"command", c.name}, {"params", example}};
			    spec["supports_dry_run"] = c.requires_edit_session;
			    return spec;
		    }
		    throw OfflineError("unknown_command", "nieznane polecenie", {{"command", p.str("name")}});
	    });

	add("list_classes", "Klasy VOb możliwe do utworzenia przez add_object. Bez name: lista klas z liczbą właściwości; z name: właściwości klasy (nazwa, rodzaj, wartość początkowa).",
	    {opt("name", S, "Nazwa klasy, np. zCMover; bez niej zwracana jest lista wszystkich")}, false, false, [](CommandApi&, const Params& p) {
		    auto describe = [](zenkit::VirtualObjectType type, bool with_properties) {
			    auto obj = create_vob(type);
			    json entry = {{"name", std::string(vob_type_name(type))}};
			    json props = json::array();
			    if (obj) {
				    for (auto const* cp : class_properties_for(*obj)) {
					    json item = {{"name", cp->name}, {"kind", prop_kind_name(cp->kind)}, {"declared_in", cp->owner_class}};
					    try {
						    item["initial"] = cp->get(*obj);
					    } catch (std::exception const&) {
					    }
					    props.push_back(std::move(item));
				    }
			    }
			    entry["property_count"] = props.size();
			    if (with_properties) entry["properties"] = std::move(props);
			    return entry;
		    };
		    if (p.has("name")) {
			    auto type = vob_type_from_name(p.str("name"));
			    if (!type) throw OfflineError("invalid_params", "nieznany typ VOb", {{"type", p.str("name")}});
			    if (!vob_type_is_creatable(*type)) throw OfflineError("unsupported_type", "tego typu nie można jeszcze utworzyć w interfejsie", {{"type", p.str("name")}});
			    return describe(*type, true);
		    }
		    json classes = json::array();
		    for (int i = 0; i <= 43; ++i) {
			    auto type = static_cast<zenkit::VirtualObjectType>(i);
			    if (vob_type_is_creatable(type)) classes.push_back(describe(type, false));
		    }
		    return json {{"classes", classes}, {"count", classes.size()}};
	    });

	add("backend_info", "Opis backendu i kontraktu: wersja kontraktu, funkcje dostępne i zarezerwowane dla backendu natywnego.", {},
	    false, false, [](CommandApi& api, const Params&) {
		    json features = json::object();
		    for (auto const& c : api.commands()) features[c.name] = true;
		    // ZB-30: lista eksperymentalnych poleceń wynika z rejestru (flaga experimental), a nie z ręcznego wykazu.
		    json experimental = json::array();
		    for (auto const& c : api.commands()) {
			    if (c.experimental) experimental.push_back(c.name);
		    }
		    return json {
		        {"backend", "offline"},
		        {"contract_version", "1.0-draft"},
		        {"id_formats", json::array({"vob:N", "wp:<nazwa>", "mat:<indeks>"})},
		        {"features", features},
		        // Zarezerwowane nazwy dla backendu natywnego (ZenGin). Offline NIE implementuje ich i nie udaje ich działania:
		        // wywołanie zwraca błąd unsupported_by_backend.
		        {"reserved_native_commands", json::array({"camera_get", "camera_set", "screenshot", "pick_object", "select_in_view",
		                                                  "live_world_attach", "render_info"})},
		        {"experimental_commands", experimental},
		        {"notes", json::array({"offline: pliki .ZEN i archiwa VDF/MOD, bez gry",
		                               "native: podgląd 3D, kamera, zaznaczanie i zrzuty wymagają ZenGin (nie zaimplementowano)"})}};
	    });

	add("open_world", "Otwiera świat ZEN w trybie tylko do odczytu i zwraca identyfikator sesji.",
	    {req("path", S, "Ścieżka do pliku .ZEN"),
	     opt("isolated_check", B, "Najpierw odczytaj plik w procesie potomnym z limitem czasu (domyślnie true, gdy dostępny weryfikator)")},
	    false, false,
	    [](CommandApi& api, const Params& p) {
		    auto& s = api.open_session(p.str("path"), p.boolean("isolated_check", true));
		    auto out = s.summary();
		    out["id_table"] = s.id_report();
		    return out;
	    });

	add("close_world", "Zamyka sesję świata.", {req("session", S, "Identyfikator sesji")}, false, false,
	    [](CommandApi& api, const Params& p) {
		    api.close_session(p.str("session"));
		    return json {{"closed", p.str("session")}};
	    });

	add("source_integrity", "Czy plik źródłowy świata odczytano bez strat: błędy parsera, klasy odczytane częściowo i niezależne porównanie surowych pól. Przy stratach podaje ich listę i skrót accept_loss.",
	    {req("session", S, "Identyfikator sesji")}, false, false, [](CommandApi& api, const Params& p) { return api.session(p).source_integrity(); });

	add("unknown_objects", "Obiekty klas, których ZenKit nie zna (np. zCZoneReverb, zCTriggerTeleport): klasa, nazwa, pozycja i wszystkie pola z typami, prosto z pliku BIN_SAFE.",
	    {req("session", S, "Identyfikator sesji")}, false, false, [](CommandApi& api, const Params& p) { return api.session(p).unknown_objects(); });

	add("add_engine_object", "Dodaje obiekt klasy, którą zna silnik i Spacer, a nie zna add_object: zCZoneReverb, zCZoneReverbDefault, zCZoneMusic, zCTriggerTeleport, zCTouchDamage, zCTouchAnimate, zCTouchAnimateSound, zCMusicControler, oCMobItemSlot, oCDummyVobGenerator, zCVobWaypoint. Pola i wartości początkowe pochodzą z silnika. Taki obiekt widać w unknown_objects.",
	    {req("session", S, "Identyfikator sesji"), req("type", S, "Klasa z listy w opisie"), opt("name", S, "Nazwa obiektu"), req("position", V, "Pozycja"), opt("rotation", M, "Macierz obrotu 3x3 wierszami"),
	     opt("visual", S, "Model, np. dla oCMobItemSlot"), opt("half_extents", V, "Połowy rozmiarów bryły (zasięg strefy albo triggera); bez nich bryła z modelu, a bez modelu punkt"),
	     opt("parent_id", S, "Obiekt nadrzędny; musi być już w otwartym pliku"), opt("fields", O, "Pola archiwum silnika, np. {\"reverbPreset\": 5}; nazwy i typy pokazuje unknown_objects")},
	    true, false, [](CommandApi& api, const Params& p) {
		    const auto visual = p.opt_str("visual").value_or("");
		    json box = nullptr;
		    if (p.has("half_extents")) {
			    const auto h = p.vec3("half_extents", {});
			    if (!(h[0] >= 0 && h[1] >= 0 && h[2] >= 0)) throw OfflineError("invalid_params", "half_extents: liczby nieujemne");
			    box = {{"min", {-h[0], -h[1], -h[2]}}, {"max", h}};
		    } else if (!visual.empty()) {
			    box = visual_object_bbox(api, visual);
		    }
		    return api.session(p).add_engine_object(p.str("type"), p.opt_str("name").value_or(""), p.vec3("position", {}), p.mat9("rotation"), visual, box, p.opt_str("parent_id").value_or(""),
		                                            p.object_or_empty("fields"));
	    });

	add("remove_unknown_object", "Usuwa obiekt nieznanej klasy razem z jego dziećmi. Odmawia, gdy odwołuje się do niego inny obiekt.",
	    {req("session", S, "Identyfikator sesji"), req("object", I, "Numer obiektu z unknown_objects")}, true, false, [](CommandApi& api, const Params& p) {
		    if (p.integer("object", 0) < 0) throw OfflineError("invalid_params", "object: liczba nieujemna");
		    return api.session(p).remove_unknown_object(static_cast<size_t>(p.integer("object", 0)));
	    });

	add("set_unknown_field", "Zmienia pole obiektu nieznanej klasy. Typ pola jest brany z pliku i sprawdzany; dane surowe (raw) nie mogą zmienić długości. Pole position przesuwa obiekt razem z bryłą.",
	    {req("session", S, "Identyfikator sesji"), req("object", I, "Numer obiektu z unknown_objects"), req("field", S, "Nazwa pola albo position"), req("value", A, "Nowa wartość"),
	     opt("occurrence", I, "Które wystąpienie pola o tej nazwie (domyślnie 0)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    const auto object = p.integer("object", 0), occurrence = p.integer("occurrence", 0);
		    if (object < 0 || occurrence < 0) throw OfflineError("invalid_params", "object i occurrence: liczby nieujemne");
		    return api.session(p).set_unknown_field(static_cast<size_t>(object), p.str("field"), static_cast<size_t>(occurrence), p.raw("value"));
	    });

	add("accept_source_losses", "Świadoma zgoda na utratę dokładnie tych danych, które wymienia source_integrity. Bez niej zapis, podgląd, kompilacja i kopiowanie są odrzucane.",
	    {req("session", S, "Identyfikator sesji"), req("accept_loss", S, "Skrót accept_loss z source_integrity albo z błędu odmowy")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).accept_source_losses(p.str("accept_loss")); });

	add("world_summary", "Liczności i stan sesji.", {req("session", S, "Identyfikator sesji")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).summary(); });

	add("find_vobs", "Wyszukuje VOby po fragmencie nazwy, typie i wizualizacji.",
	    {req("session", S, "Identyfikator sesji"), opt("name_contains", S, "Fragment nazwy (bez wielkości liter)"),
	     opt("type", S, "Dokładna nazwa typu VOb, np. zCVob"), opt("visual_contains", S, "Fragment nazwy wizualizacji"),
	     opt("limit", I, "Maksymalna liczba zwracanych obiektów (domyślnie 100, maks. 1000)"),
	     opt("offset", I, "Liczba pominiętych wyników (stronicowanie)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    auto limit = static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 100), 1, 1000));
		    auto offset = static_cast<size_t>(std::max<int64_t>(p.integer("offset", 0), 0));
		    return api.session(p).find_vobs(p.opt_str("name_contains"), p.opt_str("type"), p.opt_str("visual_contains"),
		                                    limit, offset);
	    });

	add("query_objects", "Wyszukuje obiekty tymi samymi warunkami, które przyjmują operacje masowe w targets.query, więc wynik można obejrzeć przed zmianą. query: name_contains, name_regex, type, types, derived (z klasami pochodnymi), filter (24 filtry Spacera), visual_contains, visual_regex, has_children, contains_item (przedmiot w skrzyni), where [{field, op, value}], box, sphere, top_level_only, expect_count.",
	    {req("session", S, "Identyfikator sesji"), req("query", O, "Warunki; filter: all, without_movers, without_waypoints, items, vobs, points, freepoints, mobs, dynamic_collision, interactive_mobs, lights, sounds, without_particles, invisible, without_decals, without_decals_and_particles, decals, particles, triggers, zones, music_zones, only_zcvob, zcvob_and_mobs, movers"),
	     opt("limit", I, "Maksymalna liczba zwracanych obiektów (domyślnie 100, maks. 1000)"), opt("offset", I, "Liczba pominiętych wyników")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).query_objects(p.raw("query"), static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 100), 1, 1000)),
		                                        static_cast<size_t>(std::max<int64_t>(p.integer("offset", 0), 0)));
	    });

	add("get_hierarchy", "Hierarchia VObów (drzewo) od korzeni lub wskazanego obiektu.",
	    {req("session", S, "Identyfikator sesji"), opt("root_id", S, "Identyfikator węzła początkowego"),
	     opt("max_depth", I, "Maksymalna głębokość; -1 = bez ograniczenia (domyślnie 3)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).hierarchy(p.opt_str("root_id"), static_cast<int>(p.integer("max_depth", 3)));
	    });

	add("get_object", "Szczegóły obiektu: pozycja, obrót, flagi i wizualizacja.",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator obiektu, np. vob:12")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).get_object(p.str("id")); });

	add("waynet_summary", "Liczności WayNet: punkty, freepointy, krawędzie.", {req("session", S, "Identyfikator sesji")},
	    false, false, [](CommandApi& api, const Params& p) { return api.session(p).waynet_summary(); });

	add("list_waypoints", "Lista punktów WayNet (opcjonalnie tylko freepointy).",
	    {req("session", S, "Identyfikator sesji"), opt("main_list_only", B, "Tylko punkty z listy głównej pliku (flaga free_point w ZenKit)"),
	     opt("limit", I, "Maksymalna liczba zwracanych punktów (domyślnie 200)"), opt("offset", I, "Liczba pominiętych wyników")},
	    false, false, [](CommandApi& api, const Params& p) {
		    auto limit = static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 200), 1, 5000));
		    auto offset = static_cast<size_t>(std::max<int64_t>(p.integer("offset", 0), 0));
		    return api.session(p).list_waypoints(p.boolean("main_list_only", false), limit, offset);
	    });

	add("list_freepoints", "Freepointy: VOby zCVobSpot (zwykle FP_*).",
	    {req("session", S, "Identyfikator sesji"), opt("limit", I, "Maksymalna liczba wyników (domyślnie 200)")}, false,
	    false, [](CommandApi& api, const Params& p) {
		    auto limit = static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 200), 1, 5000));
		    return api.session(p).list_freepoints(limit);
	    });

	add("freepoint_report", "Zlicza FP_* w zCVobSpot i w WayNecie, aby potwierdzić interpretację freepointów na danych.",
	    {req("session", S, "Identyfikator sesji")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).freepoint_report(); });

	add("list_properties", "Właściwości klasy obiektu (nazwa, typ, wartość) edytowalne przez set_property.",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator obiektu")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).list_properties(p.str("id")); });

	add("bsp_summary", "Drzewo BSP swiata: wezly, liscie i sektory (nazwa, wezly, portale). Z locate: dla podanych punktow liść BSP i sektory (diagnostyka reguły STATIC_LIGHT_NO_PORTAL).",
	    {req("session", S, "Identyfikator sesji"), opt("locate", A, "Lista punktów [[x, y, z], ...]: w odpowiedzi pole locate z liściem i sektorami każdego punktu")}, false, false,
	    [](CommandApi& api, const Params& p) {
		    json out = api.session(p).bsp_summary();
		    if (p.has("locate")) {
			    if (!p.raw("locate").is_array()) throw OfflineError("invalid_params", "locate musi być tablicą punktów");
			    out["locate"] = api.session(p).bsp_locate(p.raw("locate"));
		    }
		    return out;
	    });

	add("list_materials", "Materiały świata (z siatki geometrii).", {req("session", S, "Identyfikator sesji")}, false,
	    false, [](CommandApi& api, const Params& p) { return api.session(p).materials(); });

	add("geometry_summary", "Liczności geometrii i ograniczający prostopadłościan.",
	    {req("session", S, "Identyfikator sesji")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).geometry_summary(); });

	add("export_mesh_obj", "Eksportuje siatkę świata do NOWEGO pliku Wavefront OBJ (nie zmienia świata; nie nadpisuje plików).",
	    {req("session", S, "Identyfikator sesji"), req("output", S, "Ścieżka nowego pliku .obj"),
	     opt("uv", B, "Dołącz UV (domyślnie true)"), opt("normals", B, "Dołącz normalne (domyślnie true)"),
	     opt("source", B, "Postać źródłowa do ponownej kompilacji: bez wielokątów LOD, nazwy materiałów bez prefiksu sektora S:<nazwa>_ (domyślnie false)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).export_mesh_obj(p.str("output"), p.boolean("uv", true), p.boolean("normals", true), p.boolean("source", false));
	    });

	add("replace_world_geometry", "Podmienia skompilowaną geometrię świata (MeshAndBsp: siatka, BSP, lightmapy) na geometrię z innego pliku ZEN, bajt w bajt. VOby i WayNet bez zmian; jeden krok undo.",
	    {req("session", S, "Identyfikator sesji"), req("source", S, "Plik .ZEN ze skompilowaną geometrią (zapis oryginalnego silnika)")},
	    true, false, [](CommandApi& api, const Params& p) { return api.session(p).replace_world_geometry(p.str("source")); });

	add("dependency_graph", "Graf zależności: wyzwalacze, movery, mastery kodu i filtry wiadomości łączone nazwami (target*, slaves), cykle, cele bez obiektu, odwołania do skryptów (tylko odczyt).",
	    {req("session", S, "Identyfikator sesji"), opt("id", S, "Obiekt początkowy (domyślnie cały świat)"),
	     opt("direction", S, "both | down | up (domyślnie both)"), opt("max_depth", I, "Głębokość od obiektu (domyślnie 10)"),
	     opt("limit", I, "Maks. liczba krawędzi (domyślnie 2000)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).dependency_graph(p.has("id") ? std::optional<std::string>(p.str("id")) : std::nullopt,
		                                           p.has("direction") ? p.str("direction") : std::string("both"),
		                                           static_cast<size_t>(std::clamp<int64_t>(p.integer("max_depth", 10), 1, 1000)),
		                                           static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 2000), 1, 100000)));
	    });

	add("validate_world", "Sprawdza niezmienniki: identyfikatory, pozycje, macierze obrotu, nazwy.",
	    {req("session", S, "Identyfikator sesji")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).validate(); });

	add("begin_edit", "Rozpoczyna sesję edycji (wymagana przez polecenia zmieniające).",
	    {req("session", S, "Identyfikator sesji")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).begin_edit(); });

	add("commit_edit", "Zatwierdza sesję edycji i zwraca raport zmian.", {req("session", S, "Identyfikator sesji")},
	    true, false, [](CommandApi& api, const Params& p) { return api.session(p).commit_edit(); });

	add("rollback_edit", "Wycofuje sesję edycji: cofa operacje tej sesji; wcześniej zatwierdzone zmiany zostają.",
	    {req("session", S, "Identyfikator sesji")}, true, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).rollback_edit(); });

	add("undo", "Cofa ostatnie kroki (jedno wywołanie zbiorcze = jeden krok) w bieżącej sesji edycji.",
	    {req("session", S, "Identyfikator sesji"), opt("steps", I, "Liczba kroków (domyślnie 1)")}, true, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).undo(static_cast<size_t>(p.integer("steps", 1))); });

	add("redo", "Ponawia cofnięte kroki w bieżącej sesji edycji.",
	    {req("session", S, "Identyfikator sesji"), opt("steps", I, "Liczba kroków (domyślnie 1)")}, true, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).redo(static_cast<size_t>(p.integer("steps", 1))); });

	add("changes", "Raport zmian bieżącej sesji edycji.", {req("session", S, "Identyfikator sesji")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).changes(); });

	add("set_property", "Ustawia pole obiektu: wspólne (name, preset_name, visual, show_visual, cd_static, cd_dynamic, vob_static, position, rotation) lub właściwość klasy (list_properties).",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator obiektu"), req("field", S, "Nazwa pola"),
	     req("value", A, "Nowa wartość")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).set_property(p.str("id"), p.str("field"), p.raw("value"));
	    });

	add("move_object", "Przesuwa obiekt do pozycji lub o wektor.",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator obiektu"),
	     req("position", V, "Pozycja lub przesunięcie"), opt("relative", B, "true = przesunięcie względne"),
	     opt("with_children", B, "true = przesuń też potomków (pozycje są w przestrzeni świata)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).move_object(p.str("id"), p.vec3("position", {}), p.boolean("relative", false),
		                                         p.boolean("with_children", false));
	    });

	add("asset_mount", "Montuje archiwum VDF/MOD lub katalog z zasobami do katalogu zasobów (kolejne nadpisują wcześniejsze).",
	    {req("path", S, "Plik VDF/MOD lub katalog"), opt("priority", I, "Priorytet (wyższy wygrywa; domyślnie 0, remis: późniejsze montowanie)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.assets().mount(p.str("path"), static_cast<int>(std::clamp<int64_t>(p.integer("priority", 0), -1000000, 1000000)));
	    });

	add("asset_mount_game", "Montuje zasoby instalacji Gothica: archiwa Data/*.vdf, potem Data/*.mod (wszystkie, także dodatku Noc Kruka: *_Addon.vdf) i luźne pliki z _work/Data, w kolejności rosnącego priorytetu (tylko odczyt).",
	    {req("game_dir", S, "Katalog gry (zawierający Data) albo sam katalog Data"), opt("order", S, "Kolejność archiwów: mtime (domyślnie, jak silnik — hipoteza) | name"),
	     opt("include_loose", B, "Montuj też podkatalogi _work/Data poza Worlds i Meshes, które ZenBridge nadpisuje (domyślnie true)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    namespace fs = std::filesystem;
		    std::error_code ec;
		    fs::path dir = p.str("game_dir");
		    if (!fs::is_directory(dir, ec)) throw OfflineError("file_not_found", "katalog nie istnieje", {{"game_dir", dir.string()}});
		    auto ieq = [](std::string a, std::string b) {
			    for (auto* s : {&a, &b}) std::transform(s->begin(), s->end(), s->begin(), [](unsigned char ch) { return static_cast<char>(std::tolower(ch)); });
			    return a == b;
		    };
		    fs::path data = dir;
		    if (!ieq(dir.filename().string(), "data")) {
			    data.clear();
			    for (auto const& e : fs::directory_iterator(dir, ec)) if (e.is_directory(ec) && ieq(e.path().filename().string(), "data")) { data = e.path(); break; }
		    }
		    if (data.empty()) throw OfflineError("file_not_found", "nie znaleziono katalogu Data", {{"game_dir", dir.string()}});
		    auto order = p.opt_str("order").value_or("mtime");
		    if (order != "mtime" && order != "name") throw OfflineError("invalid_params", "order: mtime | name");
		    std::vector<fs::path> vdf, mod;
		    for (auto const& e : fs::directory_iterator(data, ec)) {
			    if (!e.is_regular_file(ec)) continue;
			    auto ext = e.path().extension().string();
			    if (ieq(ext, ".vdf")) vdf.push_back(e.path());
			    else if (ieq(ext, ".mod")) mod.push_back(e.path());
		    }
		    auto sorter = [&](std::vector<fs::path>& v) {
			    std::sort(v.begin(), v.end(), [&](fs::path const& a, fs::path const& b) {
				    if (order == "mtime") {
					    std::error_code e1, e2;
					    auto ta = fs::last_write_time(a, e1), tb = fs::last_write_time(b, e2);
					    if (ta != tb) return ta < tb;
				    }
				    return a.filename().string() < b.filename().string();
			    });
		    };
		    sorter(vdf);
		    sorter(mod);
		    json mounted = json::array(), failed = json::array(), loose_skipped = json::array();
		    int priority = 0;
		    auto mount_one = [&](const fs::path& path) {
			    try {
				    auto r = api.assets().mount(path, priority);
				    mounted.push_back({{"path", path.filename().string()}, {"priority", priority}, {"archive_files", r["archive_files"]}});
				    ++priority;
			    } catch (OfflineError const& e) {
				    // Union.vdf (dodatek Union, nie zasób gry) jest skompresowany, a ZenKit w tej wersji takich VDF nie czyta: to nie awaria.
				    if (std::string(e.what()).find("compressed VDF") != std::string::npos) {
					    loose_skipped.push_back(path.filename().string() + " (skompresowany VDF, ZenKit go nie czyta; nie zawiera zasobów świata)");
				    } else {
					    failed.push_back({{"path", path.filename().string()}, {"error", e.code()}, {"message", e.what()}});
				    }
			    }
		    };
		    for (auto const& v : vdf) mount_one(v);
		    for (auto const& m : mod) mount_one(m);
		    if (p.boolean("include_loose", true)) {
			    fs::path loose = data.parent_path();
			    for (const char* part : {"_work", "data"}) {
				    fs::path next;
				    for (auto const& e : fs::directory_iterator(loose, ec)) if (e.is_directory(ec) && ieq(e.path().filename().string(), part)) { next = e.path(); break; }
				    loose = next;
				    if (loose.empty()) break;
			    }
			    // Luźne pliki są mapowane w pamięci, a system nie pozwala nadpisać zmapowanego pliku. Worlds (podgląd, wynik kompilacji)
			    // i Meshes (siatka wejściowa kompilatora) to katalogi robocze, które ZenBridge sam nadpisuje, więc ich nie montujemy.
			    // Podkatalogi montujemy osobno: nazwy zasobów są płaskie (bez ścieżki), więc wynik jest taki sam.
			    if (!loose.empty()) {
				    for (auto const& e : fs::directory_iterator(loose, ec)) {
					    if (!e.is_directory(ec)) continue;
					    auto name = e.path().filename().string();
					    if (ieq(name, "worlds") || ieq(name, "meshes")) {
						    loose_skipped.push_back("_work/Data/" + name + " (katalog roboczy ZenBridge, nadpisywany przy podglądzie i kompilacji)");
						    continue;
					    }
					    mount_one(e.path());
				    }
			    }
		    }
		    if (mounted.empty()) throw OfflineError("file_not_found", "w Data nie ma archiwów VDF/MOD", {{"data", data.string()}});
		    return json {{"data", data.string()}, {"order", order}, {"mounted", mounted}, {"failed", failed}, {"skipped", loose_skipped}, {"entries", api.assets().stats()["entries"]},
		                 {"note", "kolejność ładowania archiwów w silniku (czas modyfikacji, później = wyższy priorytet) to hipoteza; luźne pliki _work/Data mają najwyższy priorytet"}};
	    });

	add("asset_stats", "Statystyki katalogu zasobów (liczba wpisów, rozszerzenia).", {}, false, false,
	    [](CommandApi& api, const Params&) { return api.assets().stats(); });

	add("asset_list", "Wyszukuje zasoby po fragmencie nazwy i/lub rozszerzeniu.",
	    {opt("contains", S, "Fragment nazwy"), opt("extension", S, "Rozszerzenie, np. TEX"), opt("limit", I, "Limit (domyślnie 100)"),
	     opt("offset", I, "Liczba pominiętych wyników")},
	    false, false, [](CommandApi& api, const Params& p) {
		    auto limit = static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 100), 1, 5000));
		    auto offset = static_cast<size_t>(std::max<int64_t>(p.integer("offset", 0), 0));
		    return api.assets().list(p.opt_str("contains").value_or(""), p.opt_str("extension").value_or(""), limit, offset);
	    });

	add("asset_info", "Informacje o zasobie; dla TEX/MRM/MDL także dane odczytane przez ZenKit.",
	    {req("name", S, "Nazwa zasobu")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.assets().info(p.str("name")); });

	add("asset_export", "Eksportuje zasób do NOWEGO pliku: TEX -> TGA, MRM -> OBJ, inne: surowe bajty.",
	    {req("name", S, "Nazwa zasobu"), req("output", S, "Nowa ścieżka pliku"), opt("mip_level", I, "Poziom mipmapy tekstury (0 = największy)")},
	    false, true, [](CommandApi& api, const Params& p) {
		    auto lvl = p.integer("mip_level", 0);
		    if (lvl < 0 || lvl > 31) throw OfflineError("invalid_params", "mip_level poza zakresem 0..31");
		    return api.assets().export_asset(p.str("name"), p.str("output"), static_cast<std::uint32_t>(lvl));
	    });

	add("asset_mounts", "Zamontowane archiwa z priorytetami.", {}, false, false,
	    [](CommandApi& api, const Params&) { return api.assets().mounts(); });

	add("asset_duplicates", "Nazwy dostarczane przez wiele archiwów: zwycięzca, nadpisane, różnice rozmiarów.",
	    {opt("limit", I, "Limit (domyślnie 100)")}, false, false, [](CommandApi& api, const Params& p) {
		    return api.assets().duplicates(static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 100), 1, 5000)));
	    });

	add("asset_compare", "Porównuje dwa zamontowane archiwa (indeksy z asset_mounts).",
	    {req("a", I, "Indeks archiwum A"), req("b", I, "Indeks archiwum B"), opt("limit", I, "Limit próbek (domyślnie 50)")}, false, false,
	    [](CommandApi& api, const Params& p) {
		    auto a = p.integer("a", -1), b = p.integer("b", -1);
		    if (a < 0 || b < 0) throw OfflineError("invalid_params", "indeksy muszą być >= 0");
		    return api.assets().compare_archives(static_cast<size_t>(a), static_cast<size_t>(b),
		                                         static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 50), 1, 5000)));
	    });

	add("asset_extract", "Wypakowuje zasoby do katalogu (płaskie nazwy, bez nadpisywania, limit plików).",
	    {req("directory", S, "Katalog docelowy"), opt("contains", S, "Fragment nazwy"), opt("extension", S, "Rozszerzenie"),
	     opt("max_files", I, "Limit plików (domyślnie 100)")},
	    false, true, [](CommandApi& api, const Params& p) {
		    return api.assets().extract(p.opt_str("contains").value_or(""), p.opt_str("extension").value_or(""), p.str("directory"),
		                                static_cast<size_t>(std::clamp<int64_t>(p.integer("max_files", 100), 1, 10000)));
	    });

	add("asset_dependencies", "Tekstury używane przez MRM/MDM/MDL i ich dostępność w katalogu.",
	    {req("name", S, "Nazwa zasobu")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.assets().dependencies(p.str("name")); });

	add("asset_thumbnail", "Miniatura tekstury (TGA) do NOWEGO pliku.",
	    {req("name", S, "Nazwa tekstury"), req("output", S, "Nowy plik .tga"), opt("max_size", I, "Maks. bok (domyślnie 64)")}, false, true,
	    [](CommandApi& api, const Params& p) {
		    return api.assets().thumbnail(p.str("name"), static_cast<std::uint32_t>(std::clamp<int64_t>(p.integer("max_size", 64), 0, 100000)), p.str("output"));
	    });

	add("asset_create_archive", "EKSPERYMENTALNIE tworzy NOWE archiwum VDF z zawartości katalogu.",
	    {req("source_dir", S, "Katalog z plikami"), req("output", S, "Nowy plik .vdf"), opt("gothic1", B, "Sygnatura Gothic 1 (domyślnie Gothic 2)")},
	    false, true, [](CommandApi&, const Params& p) {
		    return AssetCatalog::create_archive(p.str("source_dir"), p.str("output"), p.boolean("gothic1", false));
	    });

	add("asset_resolve", "Zamienia nazwę wizualizacji VOb (np. .3DS) na nazwę zasobu w katalogu (heurystyka).",
	    {req("visual", S, "Nazwa wizualizacji")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.assets().resolve_visual(p.str("visual")); });

	add("check_world_assets", "Sprawdza, czy wizualizacje VOb świata istnieją w zamontowanym katalogu zasobów.",
	    {req("session", S, "Identyfikator sesji"), opt("limit", I, "Limit list (domyślnie 100)")}, false, false,
	    [](CommandApi& api, const Params& p) {
		    if (api.assets().empty()) throw OfflineError("catalog_empty", "najpierw zamontuj zasoby (asset_mount)");
		    auto limit = static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 100), 1, 5000));
		    // ZB-24: brak zasobu wizualizacji obiektu blokuje. Zrodla geometrii poziomu (zCVobLevelCompo, np. *_PART_*.3DS)
		    // sa wkompilowane w MeshAndBsp i ich brak nie blokuje; sa raportowane osobno w level_compo_sources.
		    std::map<std::string, size_t> objects, level;
		    api.session(p).visual_names_split(objects, level);
		    auto res = api.assets().check_visuals(objects, limit);
		    auto lc = api.assets().check_visuals(level, limit);
		    res["level_compo_sources"] = {{"distinct", lc["distinct_visuals"]}, {"found", lc["found"]}, {"missing", lc["missing"]},
		                                  {"missing_list", lc["missing_list"]},
		                                  {"note", "zrodla geometrii poziomu (zCVobLevelCompo) sa w bloku MeshAndBsp; brak plikow 3DS nie blokuje"}};
		    return res;
	    });

	add("set_material", "Edytuje materiał siatki świata (indeks z list_materials). Pola: name, texture, color, smooth_angle, group, flagi, mapowanie i animacja tekstury (texture_scale, texture_anim_fps, texture_anim_map_mode 0..1, texture_anim_map_dir), alpha_func 0..6, odbicia (environment_mapping, _strength), fale (wave_mode 0..7, wave_speed 0..3, wave_max_amplitude, wave_grid_size), detail_object i jego skala.",
	    {req("session", S, "Identyfikator sesji"), req("index", I, "Indeks materiału"), req("field", S, "Pole"), req("value", A, "Wartość")},
	    true, false, [](CommandApi& api, const Params& p) {
		    auto index = p.integer("index", -1);
		    if (index < 0) throw OfflineError("invalid_params", "index musi być >= 0");
		    return api.session(p).set_material(static_cast<size_t>(index), p.str("field"), p.raw("value"));
	    });

	add("camera_add_frame", "Dodaje klatkę kluczową do kamery fabularnej (zCCSCamera): pozycji (target=false) lub celu (target=true).",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator kamery"), req("frame", O, "Klatka: position [x,y,z], time, roll_angle, fov_scale, motion_type..., tension, bias, continuity, time_scale"),
	     opt("target", B, "true = klatki celu (domyślnie false)"), opt("index", I, "Pozycja wstawienia (domyślnie na końcu)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    std::optional<size_t> idx;
		    if (p.has("index")) {
			    auto i = p.integer("index", -1);
			    if (i < 0) throw OfflineError("invalid_params", "index musi być >= 0");
			    idx = static_cast<size_t>(i);
		    }
		    return api.session(p).camera_add_frame(p.str("id"), p.boolean("target", false), p.raw("frame"), idx);
	    });

	add("camera_remove_frame", "Usuwa klatkę kluczową kamery fabularnej.",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator kamery"), req("index", I, "Indeks klatki"), opt("target", B, "true = klatki celu")},
	    true, false, [](CommandApi& api, const Params& p) {
		    auto i = p.integer("index", -1);
		    if (i < 0) throw OfflineError("invalid_params", "index musi być >= 0");
		    return api.session(p).camera_remove_frame(p.str("id"), p.boolean("target", false), static_cast<size_t>(i));
	    });

	add("get_polygon", "Szczegóły wielokąta siatki: wierzchołki, UV, normalne, materiał (tylko odczyt).",
	    {req("session", S, "Identyfikator sesji"), req("polygon", I, "Indeks wielokąta")}, false, false,
	    [](CommandApi& api, const Params& p) {
		    auto i = p.integer("polygon", -1);
		    if (i < 0) throw OfflineError("invalid_params", "polygon musi być >= 0");
		    return api.session(p).get_polygon(static_cast<size_t>(i));
	    });

	add("set_polygon_uv", "Ustawia UV wielokąta (tablica [u,v] na wierzchołek); tworzy nowe cechy, nie zmienia innych wielokątów.",
	    {req("session", S, "Identyfikator sesji"), req("polygon", I, "Indeks wielokąta"), req("uv", A, "Tablica [u,v]")},
	    true, false, [](CommandApi& api, const Params& p) {
		    auto i = p.integer("polygon", -1);
		    if (i < 0) throw OfflineError("invalid_params", "polygon musi być >= 0");
		    std::vector<std::array<float, 2>> uvs;
		    for (auto const& x : p.raw("uv")) {
			    if (!x.is_array() || x.size() != 2 || !x[0].is_number() || !x[1].is_number()) throw OfflineError("invalid_params", "uv: tablica par [u,v]");
			    uvs.push_back({x[0].get<float>(), x[1].get<float>()});
		    }
		    return api.session(p).set_polygon_uv(static_cast<size_t>(i), uvs);
	    });

	add("transform_uv", "Przesunięcie, skala i obrót UV wielu wielokątów wokół pivot (jedna operacja undo).",
	    {req("session", S, "Identyfikator sesji"), req("polygons", A, "Tablica indeksów wielokątów"), opt("offset", A, "[du,dv] (domyślnie [0,0])"),
	     opt("scale", A, "[su,sv] (domyślnie [1,1])"), opt("rotate_degrees", N, "Obrót (domyślnie 0)"), opt("pivot", A, "[u,v] (domyślnie [0,0])")},
	    true, false, [](CommandApi& api, const Params& p) {
		    std::vector<size_t> polys;
		    for (auto const& x : p.raw("polygons")) {
			    if (!x.is_number_integer() || x.get<int64_t>() < 0) throw OfflineError("invalid_params", "polygons: nieujemne liczby całkowite");
			    polys.push_back(x.get<size_t>());
		    }
		    auto pair = [&](const char* key, std::array<float, 2> def) {
			    if (!p.has(key)) return def;
			    auto const& v = p.raw(key);
			    if (!v.is_array() || v.size() != 2 || !v[0].is_number() || !v[1].is_number()) throw OfflineError("invalid_params", std::string(key) + ": para liczb");
			    return std::array<float, 2> {v[0].get<float>(), v[1].get<float>()};
		    };
		    return api.session(p).transform_uv(polys, pair("offset", {0, 0}), pair("scale", {1, 1}),
		                                       static_cast<float>(p.has("rotate_degrees") ? p.number("rotate_degrees") : 0.0), pair("pivot", {0, 0}));
	    });

	add("find_polygons", "Wielokąty siatki wg indeksu materiału i/lub fragmentu nazwy tekstury (tylko odczyt, stronicowanie).",
	    {req("session", S, "Identyfikator sesji"), opt("material", I, "Indeks materiału"), opt("texture_contains", S, "Fragment nazwy tekstury"),
	     opt("limit", I, "Limit (domyślnie 100)"), opt("offset", I, "Przesunięcie")},
	    false, false, [](CommandApi& api, const Params& p) {
		    std::optional<size_t> mat;
		    if (p.has("material")) {
			    auto m = p.integer("material", -1);
			    if (m < 0) throw OfflineError("invalid_params", "material musi być >= 0");
			    mat = static_cast<size_t>(m);
		    }
		    return api.session(p).find_polygons(mat, p.opt_str("texture_contains").value_or(""),
		                                        static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 100), 1, 5000)),
		                                        static_cast<size_t>(std::max<int64_t>(p.integer("offset", 0), 0)));
	    });

	add("set_polygon_material", "Przypisuje wskazanym wielokątom inny materiał (jeden krok undo).",
	    {req("session", S, "Identyfikator sesji"), req("polygons", A, "Tablica indeksów wielokątów"), req("material", I, "Indeks materiału")},
	    true, false, [](CommandApi& api, const Params& p) {
		    std::vector<size_t> polys;
		    for (auto const& x : p.raw("polygons")) {
			    if (!x.is_number_integer() || x.get<int64_t>() < 0) throw OfflineError("invalid_params", "polygons: nieujemne liczby całkowite");
			    polys.push_back(x.get<size_t>());
		    }
		    auto m = p.integer("material", -1);
		    if (m < 0) throw OfflineError("invalid_params", "material musi być >= 0");
		    return api.session(p).set_polygon_material(polys, static_cast<size_t>(m));
	    });

	add("waynet_analysis", "Analiza grafu WayNet: duplikaty nazw, błędne krawędzie, punkty izolowane, składowe spójne.",
	    {req("session", S, "Identyfikator sesji"), opt("limit", I, "Limit list (domyślnie 50)")}, false, false,
	    [](CommandApi& api, const Params& p) {
		    return api.session(p).waynet_analysis(static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 50), 1, 5000)));
	    });

	add("nearest_waypoints", "k najbliższych waypointów do pozycji.",
	    {req("session", S, "Identyfikator sesji"), req("position", V, "Pozycja"), opt("k", I, "Liczba (domyślnie 5)"),
	     opt("max_distance", N, "Maks. odległość")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).nearest_waypoints(p.vec3("position", {}), static_cast<size_t>(std::clamp<int64_t>(p.integer("k", 5), 1, 1000)),
		                                            static_cast<float>(p.has("max_distance") ? p.number("max_distance") : -1.0));
	    });

	add("waypoint_path", "Najkrótsza ścieżka po krawędziach WayNet między dwoma waypointami (Dijkstra).",
	    {req("session", S, "Identyfikator sesji"), req("from", S, "Nazwa początkowa"), req("to", S, "Nazwa docelowa")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).waypoint_path(p.str("from"), p.str("to")); });

	add("waypoint_reachable", "Waypointy osiągalne z podanego punktu.",
	    {req("session", S, "Identyfikator sesji"), req("from", S, "Nazwa początkowa"), opt("limit", I, "Limit nazw (domyślnie 100)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).waypoint_reachable(p.str("from"), static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 100), 1, 100000)));
	    });

	add("waynet_export", "Dane WayNet (węzły, krawędzie, długości) dla wizualizacji; opcjonalnie do NOWEGO pliku JSON.",
	    {req("session", S, "Identyfikator sesji"), opt("output", S, "Nowy plik .json")}, false, false,
	    [](CommandApi& api, const Params& p) {
		    auto data = api.session(p).waynet_export();
		    if (auto out = p.opt_str("output")) {
			    std::error_code ec;
			    if (std::filesystem::exists(*out, ec)) throw OfflineError("output_exists", "plik już istnieje", {{"output", *out}});
			    std::ofstream f(*out);
			    if (!f) throw OfflineError("write_failed", "nie można utworzyć pliku", {{"output", *out}});
			    f << data.dump(1);
			    return json {{"output", *out}, {"nodes", data["nodes"].size()}, {"edges", data["edges"].size()}};
		    }
		    return data;
	    });

	add("rename_waypoints_prefix", "Zmienia prefiks nazw waypointów (atomowo, z kontrolą kolizji).",
	    {req("session", S, "Identyfikator sesji"), req("from_prefix", S, "Obecny prefiks"), req("to_prefix", S, "Nowy prefiks")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).rename_waypoints_prefix(p.str("from_prefix"), p.str("to_prefix"));
	    });

	add("merge_waypoints", "Scala waypoint drop w keep: przenosi krawędzie i usuwa drop (atomowo).",
	    {req("session", S, "Identyfikator sesji"), req("keep", S, "Punkt zachowany"), req("drop", S, "Punkt usuwany")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).merge_waypoints(p.str("keep"), p.str("drop"));
	    });

	add("find_close_waypoints", "Pary waypointów położone bliżej niż tolerance (kandydaci na duplikaty; tylko odczyt).",
	    {req("session", S, "Identyfikator sesji"), opt("tolerance", N, "Odległość (domyślnie 1.0)"), opt("limit", N, "Maks. liczba par (domyślnie 100)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).find_close_waypoints(static_cast<float>(p.has("tolerance") ? p.number("tolerance") : 1.0),
		                                              p.has("limit") ? static_cast<size_t>(p.number("limit")) : 100);
	    });

	add("light_presets", "Biblioteka presetów świateł ZenBridge (z liczbą świateł używających presetu i nazwami użytymi bez presetu).",
	    {req("session", S, "Identyfikator sesji")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).light_presets(); });

	add("light_preset_create", "Tworzy preset światła z istniejącego światła (from_id) lub z wartości domyślnych i overrides.",
	    {req("session", S, "Identyfikator sesji"), req("name", S, "Nazwa presetu"), opt("from_id", S, "Światło wzorcowe"),
	     opt("overrides", O, "Pola presetu (range, color [r,g,b,a], light_type, quality, is_static, ...)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).light_preset_create(p.str("name"), p.opt_str("from_id"), p.has("overrides") ? p.raw("overrides") : json(nullptr));
	    });

	add("light_preset_set", "Zmienia pole presetu światła (nie zmienia istniejących świateł; użyj light_preset_apply).",
	    {req("session", S, "Identyfikator sesji"), req("name", S, "Nazwa presetu"), req("field", S, "Pole"), req("value", A, "Wartość")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).light_preset_set(p.str("name"), p.str("field"), p.raw("value"));
	    });

	add("light_preset_delete", "Usuwa preset z biblioteki (światła zachowują swoje wartości i nazwę presetu).",
	    {req("session", S, "Identyfikator sesji"), req("name", S, "Nazwa presetu")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).light_preset_delete(p.str("name")); });

	add("light_preset_from_vob", "Odświeża preset z parametrów wskazanego światła.",
	    {req("session", S, "Identyfikator sesji"), req("name", S, "Nazwa presetu"), req("from_id", S, "Światło wzorcowe")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).light_preset_update_from_vob(p.str("name"), p.str("from_id")); });

	add("light_preset_apply", "Stosuje preset do wskazanych świateł (ids) albo, bez ids, do wszystkich świateł, których właściwość klasy preset ma nazwę tego presetu (to nie to samo co pole obiektu preset_name); zapisuje tę nazwę w świetle; z undo.",
	    {req("session", S, "Identyfikator sesji"), req("name", S, "Nazwa presetu"), opt("ids", A, "Identyfikatory świateł (puste = wszystkie używające presetu)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    std::vector<std::string> ids;
		    if (p.has("ids")) {
			    for (auto const& x : p.raw("ids")) {
				    if (!x.is_string()) throw OfflineError("invalid_params", "ids: tablica tekstów");
				    ids.push_back(x.get<std::string>());
			    }
		    }
		    return api.session(p).light_preset_apply(p.str("name"), ids);
	    });

	add("light_presets_export", "Eksportuje bibliotekę presetów (JSON zenbridge-light-presets-1); z path zapisuje do NOWEGO pliku.",
	    {req("session", S, "Identyfikator sesji"), opt("path", S, "Nowy plik JSON")}, false, false,
	    [](CommandApi& api, const Params& p) {
		    auto data = api.session(p).light_presets_export();
		    if (auto path = p.opt_str("path")) {
			    std::error_code ec;
			    if (std::filesystem::exists(*path, ec)) throw OfflineError("output_exists", "plik już istnieje; nie nadpisuję", {{"path", *path}});
			    std::ofstream f(*path, std::ios::binary);
			    if (!f) throw OfflineError("write_failed", "nie można zapisać pliku", {{"path", *path}});
			    f << data.dump(1);
			    return json {{"path", *path}, {"presets", data["presets"].size()}};
		    }
		    return data;
	    });

	add("light_presets_import", "Importuje presety (data lub plik path, format zenbridge-light-presets-1); atomowo.",
	    {req("session", S, "Identyfikator sesji"), opt("data", O, "Dane eksportu"), opt("path", S, "Plik JSON"), opt("overwrite", B, "Nadpisz istniejące (domyślnie false)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    json data;
		    if (p.has("data")) {
			    data = p.raw("data");
		    } else if (auto path = p.opt_str("path")) {
			    std::ifstream f(*path);
			    if (!f) throw OfflineError("file_not_found", "nie znaleziono pliku", {{"path", *path}});
			    try {
				    data = json::parse(f);
			    } catch (json::exception const& e) {
				    throw OfflineError("invalid_params", std::string("niepoprawny JSON: ") + e.what());
			    }
		    } else {
			    throw OfflineError("invalid_params", "wymagane data albo path");
		    }
		    return api.session(p).light_presets_import(data, p.boolean("overwrite", false));
	    });

	add("waynet_import", "Dodaje węzły i krawędzie z danych zenbridge-waynet-1 (obiekt data lub plik path).",
	    {req("session", S, "Identyfikator sesji"), opt("data", O, "Dane waynet_export"), opt("path", S, "Plik JSON z waynet_export"),
	     opt("skip_existing", B, "Pomijaj istniejące nazwy (domyślnie false = błąd)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    json data;
		    if (p.has("data")) {
			    data = p.raw("data");
		    } else if (auto path = p.opt_str("path")) {
			    std::ifstream f(*path);
			    if (!f) throw OfflineError("file_not_found", "nie znaleziono pliku", {{"path", *path}});
			    try {
				    data = json::parse(f);
			    } catch (std::exception const& e) {
				    throw OfflineError("invalid_json", std::string("niepoprawny JSON: ") + e.what());
			    }
		    } else {
			    throw OfflineError("invalid_params", "wymagane data lub path");
		    }
		    return api.session(p).waynet_import(data, p.boolean("skip_existing", false));
	    });

	add("raycast", "Promień względem siatki świata: najbliższe trafienie (odległość, punkt, normal zwrócona ku promieniowi, polygon_normal z danych świata, front_face, materiał).",
	    {req("session", S, "Identyfikator sesji"), req("origin", V, "Początek promienia"), req("direction", V, "Kierunek"),
	     opt("max_distance", N, "Maks. odległość (domyślnie 100000)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).raycast(p.vec3("origin", {}), p.vec3("direction", {}),
		                                  static_cast<float>(p.has("max_distance") ? p.number("max_distance") : 100000.0));
	    });

	add("find_overlaps", "Pary VObów o nakładających się bboxach (bez par przodek-potomek).",
	    {req("session", S, "Identyfikator sesji"), opt("type", S, "Ogranicz do klasy"), opt("margin", N, "Margines"), opt("area_min", V, "Początek obszaru: pary, w których przynajmniej jeden VOb przecina obszar (opcjonalnie)"),
		     opt("area_max", V, "Koniec obszaru (wymagany razem z area_min)"),
	     opt("limit", I, "Limit par (domyślnie 100)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    auto limit = static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 100), 1, 5000));
		    std::optional<std::array<float, 3>> area_min, area_max;
			    if (p.has("area_min")) area_min = p.vec3("area_min", {});
			    if (p.has("area_max")) area_max = p.vec3("area_max", {});
			    return api.session(p).find_overlaps(p.opt_str("type"), static_cast<float>(p.has("margin") ? p.number("margin") : 0.0), limit, area_min, area_max);
	    });

	add("placement_check", "Czy w prostopadłościanie jest miejsce: podłoże, kolidujące VOby i wielokąty. free: brak wielokątów i VObów z włączoną kolizją (obiekt poziomu, dźwięki, światła i strefy nie blokują).",
	    {req("session", S, "Identyfikator sesji"), req("center", V, "Środek"), req("half_extents", V, "Połowy rozmiarów")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).placement_check(p.vec3("center", {}), p.vec3("half_extents", {}));
	    });

	add("model_preview", "Podgląd modelu PRZED umieszczeniem (tylko odczyt, nic nie zapisuje): bbox zasobu MRM po obrocie i przesunięciu, brakujące tekstury, kolizje z VObami i wielokątami oraz podłoże w sesji. ready=true tylko gdy nic nie koliduje i wszystkie tekstury są dostępne.",
	    {req("session", S, "Identyfikator sesji"), req("visual", S, "Nazwa wizualizacji, np. NW_CITY_TABLE_PEASANT_01.3DS"),
	     req("position", V, "Pozycja obiektu"), opt("rotation", M, "Macierz obrotu 3x3 jak w get_object (domyślnie jednostkowa)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    auto res = api.assets().resolve_visual(p.str("visual"));
		    if (res["found"].is_null()) throw OfflineError("asset_not_found", "brak zasobu dla wizualizacji", {{"visual", p.str("visual")}});
		    std::string mrm = res["found"].get<std::string>();
		    const std::string dependency_asset = mrm; // zależności (tekstury) czytamy z oryginalnego zasobu (MRM/MDM/MDL)
		    // Model animowany: bbox leży w hierarchii (.MDH), którą mają zarówno osobne pliki MDM+MDH, jak i spakowany MDL.
		    if (mrm.size() >= 4 && (mrm.substr(mrm.size() - 4) == ".MDM" || mrm.substr(mrm.size() - 4) == ".MDL")) mrm = mrm.substr(0, mrm.size() - 4) + ".MDH";
		    const bool is_model = mrm.size() >= 4 && mrm.substr(mrm.size() - 4) == ".MDH";
		    if (!is_model && (mrm.size() < 4 || mrm.substr(mrm.size() - 4) != ".MRM")) throw OfflineError("unsupported_asset", "podgląd bbox jest dostępny dla MRM (statyczne wizualizacje .3DS) i modele animowane (.MDS, .MDL, .ASC)", {{"asset", mrm}});
		    auto info = api.assets().info(mrm);
		    // MDL: bbox z hierarchii modelu (zapisany w pliku), bez liczby wierzchołków siatki.
		    json mesh = is_model ? json {{"bbox_min", info["hierarchy"]["bbox_min"]}, {"bbox_max", info["hierarchy"]["bbox_max"]}, {"vertices", nullptr},
		                                 {"sub_meshes", nullptr}}
		                         : info["mesh"];
		    auto pos = p.vec3("position", {});
		    auto rot = p.mat9("rotation");
		    std::array<float, 9> m = rot ? *rot : std::array<float, 9> {1, 0, 0, 0, 1, 0, 0, 0, 1};
		    std::array<float, 3> lo {mesh["bbox_min"][0].get<float>(), mesh["bbox_min"][1].get<float>(), mesh["bbox_min"][2].get<float>()};
		    std::array<float, 3> hi {mesh["bbox_max"][0].get<float>(), mesh["bbox_max"][1].get<float>(), mesh["bbox_max"][2].get<float>()};
		    // Punkt w swiecie = pozycja + lokalny * M (wiersze M to osie prawo/gora/przod, jak w vob_info).
		    std::array<float, 3> wmin {1e30f, 1e30f, 1e30f}, wmax {-1e30f, -1e30f, -1e30f};
		    json corners = json::array();
		    for (int c = 0; c < 8; ++c) {
			    std::array<float, 3> l {(c & 1) ? hi[0] : lo[0], (c & 2) ? hi[1] : lo[1], (c & 4) ? hi[2] : lo[2]};
			    std::array<float, 3> w {pos[0], pos[1], pos[2]};
			    // Macierz zapisana wierszami jak w get_object: kolumny sa osiami (prawo/gora/przod), wiec swiat = pozycja + M * lokalny.
			    for (int i = 0; i < 3; ++i) for (int j = 0; j < 3; ++j) w[i] += m[static_cast<size_t>(i * 3 + j)] * l[j];
			    for (int j = 0; j < 3; ++j) { wmin[j] = (std::min)(wmin[j], w[j]); wmax[j] = (std::max)(wmax[j], w[j]); }
			    corners.push_back({w[0], w[1], w[2]});
		    }
		    // Pudelko do placement_check: podstawa stoi na podlozu, 2 jednostki tolerancji, zeby trojkaty terenu pod obiektem nie liczyly sie jako kolizja.
		    std::array<float, 3> pmin {wmin[0], wmin[1] + 2.0f, wmin[2]};
		    std::array<float, 3> center {(pmin[0] + wmax[0]) * 0.5f, (pmin[1] + wmax[1]) * 0.5f, (pmin[2] + wmax[2]) * 0.5f};
		    std::array<float, 3> half {(wmax[0] - pmin[0]) * 0.5f, (wmax[1] - pmin[1]) * 0.5f, (wmax[2] - pmin[2]) * 0.5f};
		    json placement = api.session(p).placement_check(center, half);
		    json deps = api.assets().dependencies(dependency_asset);
		    bool ready = placement["colliding_vobs"].get<size_t>() == 0 && placement["overlapping_polygons"].get<size_t>() == 0 && deps["missing"].get<size_t>() == 0;
		    return json {{"asset", mrm}, {"position", {pos[0], pos[1], pos[2]}}, {"rotation", m},
		                 {"local_bbox", {{"min", {lo[0], lo[1], lo[2]}}, {"max", {hi[0], hi[1], hi[2]}}}},
		                 {"world_bbox", json {{"min", {wmin[0], wmin[1], wmin[2]}}, {"max", {wmax[0], wmax[1], wmax[2]}}, {"corners", corners}}},
		                 {"mesh", {{"vertices", mesh["vertices"]}, {"sub_meshes", mesh["sub_meshes"]}}},
		                 {"textures", deps}, {"placement", placement}, {"ready", ready},
		                 {"note", "bbox AABB z obróconego pudełka (przybliżenie); kolizje i wielokąty jak w placement_check"}};
	    });

	add("place_on_ground", "Opuszcza obiekt na geometrię pod nim, opcjonalnie wyrównując go do nachylenia podłoża.",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator obiektu"), opt("offset_y", N, "Wysokość nad podłożem"),
	     opt("with_children", B, "Przesuń też potomków"),
	     opt("align_to_normal", B, "Obróć obiekt tak, by jego oś góry była normalną podłoża; kierunek patrzenia zostaje (domyślnie false; nie łączyć z with_children)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).place_on_ground(p.str("id"), static_cast<float>(p.has("offset_y") ? p.number("offset_y") : 0.0),
		                                          p.boolean("with_children", false), p.boolean("align_to_normal", false));
	    });

	add("export_prefab", "EKSPERYMENTALNY eksport poddrzewa VOb do nowego pliku ZEN (prefab); wymaga enabled=true.",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Korzeń poddrzewa"), req("output", S, "Nowy plik .ZEN"),
	     req("enabled", B, "Musi być true"), opt("recenter", B, "Przesuń korzeń do początku układu (domyślnie true)")},
	    false, true, [](CommandApi& api, const Params& p) {
		    if (!p.boolean("enabled", false)) {
			    throw OfflineError("experimental_disabled", "eksport prefabu jest eksperymentalny i domyślnie wyłączony");
		    }
		    return api.session(p).export_prefab(p.str("id"), p.str("output"), p.boolean("recenter", true));
	    });

	add("export_region_prefab", "EKSPERYMENTALNY eksport fragmentu świata (cele: ids | selection | query z box/sphere) do jednego nowego pliku ZEN (prefab); wymaga enabled=true.",
	    {req("session", S, "Identyfikator sesji"), req("targets", O, "Cele (ids | selection | query)"), req("output", S, "Nowy plik .ZEN"),
	     req("enabled", B, "Musi być true"), opt("recenter", B, "Przesuń do początku układu (środek XZ, najniższe Y; domyślnie true)")},
	    false, true, [](CommandApi& api, const Params& p) {
		    if (!p.boolean("enabled", false)) {
			    throw OfflineError("experimental_disabled", "eksport prefabu jest eksperymentalny i domyślnie wyłączony");
		    }
		    auto& s = api.session(p);
		    return s.export_prefab(s.resolve_targets(p.raw("targets")), p.str("output"), p.boolean("recenter", true));
	    });

	add("import_prefab", "Importuje prefab (plik ZEN) do świata; opcjonalnie pod wskazanym rodzicem i z przesunięciem.",
	    {req("session", S, "Identyfikator sesji"), req("path", S, "Plik prefabu"), opt("parent_id", S, "Rodzic (domyślnie korzeń)"),
	     opt("offset", V, "Przesunięcie prefabu"), opt("name_prefix", S, "Prefiks dodawany do nazw importowanych obiektów"),
	     opt("name_conflict", S, "Kolizja nazw z istniejącymi obiektami: keep (domyślnie) | rename | error; odwołania wewnątrz prefabu są przepisywane")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).import_prefab(p.str("path"), p.opt_str("parent_id"), p.vec3("offset", {0.0f, 0.0f, 0.0f}),
		                                        p.opt_str("name_prefix").value_or(""), p.opt_str("name_conflict").value_or("keep"));
	    });

	add("rotate_object", "Obraca obiekt wokół osi świata o kąt w stopniach.",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator obiektu"),
	     req("axis", V, "Oś obrotu (zostanie znormalizowana)"), req("degrees", N, "Kąt w stopniach")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).rotate_object(p.str("id"), p.vec3("axis", {}), p.number("degrees"));
	    });

	add("add_object", "Dodaje obiekt VOb dowolnej obsługiwanej klasy (oCNpc wymaga npc_instance), z opcjonalnymi właściwościami klasy.",
	    {req("session", S, "Identyfikator sesji"), req("type", S, "Nazwa typu VOb"), req("name", S, "Nazwa obiektu"),
	     req("position", V, "Pozycja"), opt("rotation", M, "Macierz obrotu 3x3 wierszami"),
	     opt("visual", S, "Nazwa pliku mesh (np. wizualizacja)"), opt("parent_id", S, "Rodzic w hierarchii"),
	     opt("properties", O, "Właściwości klasy, np. {\"range\": 500} (patrz list_properties)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    auto properties = p.object_or_empty("properties");
		    // N15: bez jawnego bbox nowy obiekt z wizualizacją dostaje bbox z modelu (bbox 0,0,0 psuł find_overlaps).
		    if (const auto visual = p.opt_str("visual"); visual && properties.is_object() && !properties.contains("bbox")) {
			    if (auto box = visual_object_bbox(api, *visual); !box.is_null()) properties["bbox"] = box;
		    }
		    return api.session(p).add_object(p.str("type"), p.str("name"), p.vec3("position", {}), p.mat9("rotation"),
		                                     p.opt_str("visual"), p.opt_str("parent_id"), properties);
	    });

	add("diagnose_world", "Diagnostyka świata z propozycjami napraw (pole fix = polecenie do wykonania; safe=true oznacza naprawę bez utraty informacji).",
	    {req("session", S, "Identyfikator sesji"), opt("check_ground", B, "Sprawdź podłoże pod każdym obiektem (wolniejsze)"),
	     opt("waypoint_tolerance", N, "Odległość uznawana za bliskie waypointy (domyślnie 1.0)"), opt("limit", I, "Limit zgłoszeń (domyślnie 200)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).diagnose(p.boolean("check_ground", false), static_cast<float>(p.number("waypoint_tolerance", 1.0)),
		                                   static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 200), 1, 100000)));
	    });

	add("repair_world", "Stosuje naprawy z diagnose_world atomowo (w sesji edycji). Domyślnie tylko naprawy bezpieczne; codes zawęża do wybranych kodów.",
	    {req("session", S, "Identyfikator sesji"), opt("codes", A, "Lista kodów zgłoszeń do naprawy (domyślnie wszystkie z naprawą)"),
	     opt("include_unsafe", B, "Zastosuj także naprawy niebezpieczne (safe=false)"), opt("dry_run", B, "Tylko plan zmian"),
	     opt("waypoint_tolerance", N, "Tolerancja bliskich waypointów (domyślnie 1.0)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    auto& s = api.session(p);
		    auto diag = s.diagnose(false, static_cast<float>(p.number("waypoint_tolerance", 1.0)), 100000);
		    std::set<std::string> codes;
		    if (p.has("codes")) {
			    if (!p.raw("codes").is_array()) throw OfflineError("invalid_params", "codes musi być tablicą");
			    for (auto const& c : p.raw("codes")) if (c.is_string()) codes.insert(c.get<std::string>());
		    }
		    bool unsafe = p.boolean("include_unsafe", false);
		    json cmds = json::array();
		    std::set<std::string> touched; // punkty WayNet już użyte w naprawie (łańcuch A-B-C nie może scalić B dwa razy)
		    for (auto const& f : diag["findings"]) {
			    if (f["fix"].is_null()) continue;
			    if (f["fix"]["command"] == "merge_waypoints") {
				    auto keep = f["fix"]["params"]["keep"].get<std::string>(), drop = f["fix"]["params"]["drop"].get<std::string>();
				    if (touched.count(keep) || touched.count(drop)) continue;
				    touched.insert(keep);
				    touched.insert(drop);
			    }
			    if (!codes.empty() && !codes.count(f["code"].get<std::string>())) continue;
			    if (!unsafe && !f["fix"]["safe"].get<bool>()) continue;
			    json params = f["fix"]["params"];
			    params["session"] = p.str("session");
			    cmds.push_back({{"command", f["fix"]["command"]}, {"params", params}});
		    }
		    // Naprawy mogą się wykluczać (np. scalanie tego samego punktu); wsad atomowy cofa całość przy pierwszym błędzie.
		    auto res = api.run_batch(cmds, true, true, p.str("session"), p.boolean("dry_run", false), true); // jedna naprawa świata = jedno cofnięcie
		    res["planned_fixes"] = cmds.size();
		    return res;
	    });

	add("array_objects", "Powiela obiekty count razy: liniowo (offset) albo promieniście (pivot, axis, degrees); cele także z filtrem przestrzennym query.box/sphere. Atomowe.",
	    {req("session", S, "Identyfikator sesji"), req("targets", O, "Cele (ids | selection | query z box/sphere/top_level_only)"),
	     req("count", I, "Liczba kopii (1..1000)"), opt("offset", V, "Przesunięcie na kopię (tryb liniowy)"),
	     opt("pivot", V, "Punkt obrotu (tryb promienisty)"), opt("axis", V, "Oś obrotu (domyślnie [0,1,0])"), opt("degrees", N, "Kąt na kopię (tryb promienisty)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    std::optional<std::array<float, 3>> pivot;
		    if (p.has("pivot")) pivot = p.vec3("pivot", {0, 0, 0});
		    return api.session(p).array_objects(p.raw("targets"), static_cast<size_t>(std::max<int64_t>(p.integer("count", 1), 0)),
		                                        p.vec3("offset", {0, 0, 0}), pivot, p.vec3("axis", {0, 1, 0}), static_cast<float>(p.number("degrees", 0.0)));
	    });

	add("scatter_objects", "Rozmieszcza obiekty na powierzchni siatki w obszarze: nachylenie, odstęp, kolizje, wyrównanie do normalnej; deterministyczne (seed). dry_run tylko planuje.",
	    {req("session", S, "Identyfikator sesji"), req("type", S, "Nazwa typu VOb"), req("name_prefix", S, "Prefiks nazw (dodawany _N)"),
	     req("count", I, "Liczba obiektów (1..20000)"), req("area", O, "{center:[x,z], radius} albo {min:[x,z], max:[x,z]}"),
	     opt("seed", I, "Ziarno losowania (domyślnie 1)"), opt("min_spacing", N, "Minimalny odstęp w XZ"),
	     opt("max_slope_deg", N, "Maksymalne nachylenie terenu w stopniach (domyślnie 35)"), opt("offset_y", N, "Wysokość nad powierzchnią"),
	     opt("half_extents", V, "Połowy bboxa kandydata do testu kolizji z VObami z włączoną kolizją i z przedmiotami (domyślnie bez testu)"),
	     opt("align_to_normal", B, "Oś góry = normalna powierzchni (domyślnie false)"), opt("random_yaw", B, "Losowy obrót wokół osi góry (domyślnie true)"),
	     opt("visual", S, "Wizualizacja"), opt("parent_id", S, "Rodzic"), opt("properties", O, "Właściwości klasy"), opt("dry_run", B, "Tylko plan, bez zmian")},
	    true, false, [](CommandApi& api, const Params& p) {
		    WorldSession::ScatterParams sp;
		    sp.type = p.str("type");
		    sp.name_prefix = p.str("name_prefix");
		    sp.count = static_cast<size_t>(std::max<int64_t>(p.integer("count", 1), 0));
		    sp.seed = static_cast<unsigned>(p.integer("seed", 1));
		    sp.min_spacing = static_cast<float>(p.number("min_spacing", 0.0));
		    sp.max_slope_deg = static_cast<float>(p.number("max_slope_deg", 35.0));
		    sp.offset_y = static_cast<float>(p.number("offset_y", 0.0));
		    sp.half_extents = p.vec3("half_extents", {0, 0, 0});
		    sp.align_to_normal = p.boolean("align_to_normal", false);
		    sp.random_yaw = p.boolean("random_yaw", true);
		    sp.dry_run = p.boolean("dry_run", false);
		    sp.visual = p.opt_str("visual").value_or("");
		    sp.parent_id = p.opt_str("parent_id");
		    sp.properties = p.object_or_empty("properties");
		    auto const& area = p.raw("area");
		    auto num2 = [&](const char* key, std::array<float, 2>& out) {
			    if (!area.contains(key) || !area[key].is_array() || area[key].size() != 2 || !area[key][0].is_number() || !area[key][1].is_number())
				    throw OfflineError("invalid_params", std::string("area.") + key + " musi być [x,z]");
			    out = {area[key][0].get<float>(), area[key][1].get<float>()};
		    };
		    if (!area.is_object()) throw OfflineError("invalid_params", "area musi być obiektem");
		    if (area.contains("center")) {
			    num2("center", sp.area_a);
			    if (!area.contains("radius") || !area["radius"].is_number()) throw OfflineError("invalid_params", "area.radius jest wymagane");
			    sp.area_b = {area["radius"].get<float>(), 0};
			    sp.circle = true;
		    } else {
			    num2("min", sp.area_a);
			    num2("max", sp.area_b);
			    sp.circle = false;
		    }
		    return api.session(p).scatter_objects(sp);
	    });

	add("navigation_analysis", "Analiza dostępności terenu w prostokącie XZ: spójne obszary, nachylenie, wysokość przejścia, przeszkody VOb, pokrycie WayNetem, krawędzie bez przejścia. Ograniczenia analizy offline w polu limitations (tylko odczyt).",
	    {req("session", S, "Identyfikator sesji"), req("area", O, "{min:[x,z], max:[x,z]}"), opt("cell", N, "Rozmiar próbki (domyślnie 100, min 10)"),
	     opt("max_slope_deg", N, "Maks. nachylenie (domyślnie 45)"), opt("max_step", N, "Maks. różnica wysokości między próbkami (domyślnie 50)"),
	     opt("clearance", N, "Min. wolna wysokość nad podłożem (domyślnie 180)"), opt("levels", I, "Liczba poziomów podłoża w kolumnie 1..4 (domyślnie 1)"),
	     opt("limit", I, "Maks. liczba pozycji list (domyślnie 100)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    auto a = nav_area(p);
		    return api.session(p).navigation_analysis(a[0], a[1], static_cast<float>(p.number("cell", 100.0)), static_cast<float>(p.number("max_slope_deg", 45.0)),
		                                              static_cast<float>(p.number("max_step", 50.0)), static_cast<float>(p.number("clearance", 180.0)),
		                                              static_cast<size_t>(std::clamp<int64_t>(p.integer("levels", 1), 1, 4)),
		                                              static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 100), 1, 10000)));
	    });

	add("suggest_waypoints", "Proponuje waypointy i krawędzie WayNetu w obszarze na podstawie dostępności terenu; apply=true dodaje je (sesja edycji). Domyślnie tylko propozycja.",
	    {req("session", S, "Identyfikator sesji"), req("area", O, "{min:[x,z], max:[x,z]}"), opt("name_prefix", S, "Prefiks nazw (domyślnie WP_AUTO)"),
	     opt("spacing", N, "Odstęp punktów (domyślnie 400)"), opt("link_distance", N, "Maks. długość krawędzi (domyślnie 1.6 * spacing)"),
	     opt("max_links", I, "Maks. krawędzi z nowego punktu (domyślnie 4)"), opt("cell", N, "Rozmiar próbki (domyślnie 100)"),
	     opt("max_slope_deg", N, "Maks. nachylenie (domyślnie 45)"), opt("max_step", N, "Maks. stopień (domyślnie 50)"),
	     opt("clearance", N, "Min. wolna wysokość (domyślnie 180)"), opt("levels", I, "Poziomy podłoża 1..4 (domyślnie 1)"),
	     opt("min_component_cells", I, "Pomijaj spójne obszary mniejsze niż tyle próbek (domyślnie 6)"),
	     opt("max_points", I, "Maks. liczba punktów (domyślnie 500)"), opt("apply", B, "Dodaj propozycję do świata (domyślnie false)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    auto a = nav_area(p);
		    float spacing = static_cast<float>(p.number("spacing", 400.0));
		    return api.session(p).suggest_waypoints(
		        a[0], a[1], static_cast<float>(p.number("cell", 100.0)), static_cast<float>(p.number("max_slope_deg", 45.0)),
		        static_cast<float>(p.number("max_step", 50.0)), static_cast<float>(p.number("clearance", 180.0)),
		        static_cast<size_t>(std::clamp<int64_t>(p.integer("levels", 1), 1, 4)), spacing,
		        static_cast<float>(p.number("link_distance", 1.6 * spacing)), static_cast<size_t>(std::max<int64_t>(p.integer("max_links", 4), 0)),
		        static_cast<size_t>(std::max<int64_t>(p.integer("min_component_cells", 6), 0)), p.opt_str("name_prefix").value_or("WP_AUTO"),
		        static_cast<size_t>(std::max<int64_t>(p.integer("max_points", 500), 0)), p.boolean("apply", false));
	    });

	add("populate_region", "Proceduralne zaludnianie obszaru według reguł: warstwy (las, krzaki, obozowisko) z zestawami zasobów i wagami, odstępami, nachyleniem, unikaniem innych warstw, pierścieniem wokół środka. Deterministyczne (seed); dry_run planuje; jedno cofnięcie.",
	    {req("session", S, "Identyfikator sesji"),
	     req("area", O, "{center:[x,z], radius, min_radius?} albo {min:[x,z], max:[x,z]}"),
	     req("layers", A, "Warstwy kolejno: {name, count, assets:[{visual, weight?, properties?}], type?, min_spacing?, max_slope_deg?, half_extents?, offset_y?, align_to_normal?, random_yaw?, face_center?, min_radius?, avoid?:[{layer, distance}], parent_id?, properties?}"),
	     opt("seed", I, "Ziarno (domyślnie 1)"), opt("dry_run", B, "Tylko plan, bez zmian")},
	    true, false, [](CommandApi& api, const Params& p) {
		    json spec {{"area", p.raw("area")}, {"layers", p.raw("layers")}, {"seed", p.integer("seed", 1)}, {"dry_run", p.boolean("dry_run", false)}};
		    return api.session(p).populate_region(spec);
	    });

	add("import_obj_model", "EKSPERYMENTALNY import samodzielnego modelu OBJ do NOWEGO pliku MSH (nie dotyka świata); weryfikacja odczytem ZenKit. Sprawdzone w grze: gra czyta MSH w efektach cząsteczkowych (shpMesh_S), a zwykły obiekt świata potrzebuje MRM (sam MSH daje pusty obiekt). Wymaga enabled=true.",
	    {req("path", S, "Plik OBJ"), req("output", S, "Nowy plik .MSH"), req("enabled", B, "Musi być true"),
	     opt("scale", N, "Mnożnik współrzędnych (np. 100: metry -> jednostki Gothica; domyślnie 1)"), opt("z_up", B, "OBJ z osią Z do góry (Blender)"),
	     opt("flip_v", B, "Odwróć V (domyślnie true)"), opt("flip_winding", B, "Odwróć kolejność wierzchołków"),
	     opt("center_xz", B, "Wyśrodkuj XZ i opuść najniższy punkt na Y=0"), opt("default_texture", S, "Tekstura domyślna (puste = NAZWA_MATERIAŁU.TGA)"),
	     opt("textures", O, "{nazwa materiału OBJ: PLIK.TGA}"), opt("mesh_name", S, "Nazwa siatki w pliku")},
	    false, true, [](CommandApi&, const Params& p) {
		    if (!p.boolean("enabled", false)) throw OfflineError("experimental_disabled", "import modelu jest eksperymentalny i domyślnie wyłączony");
		    ObjImportParams ip;
		    ip.scale = static_cast<float>(p.number("scale", 1.0));
		    ip.z_up = p.boolean("z_up", false);
		    ip.flip_v = p.boolean("flip_v", true);
		    ip.flip_winding = p.boolean("flip_winding", false);
		    ip.center_xz = p.boolean("center_xz", false);
		    ip.default_texture = p.opt_str("default_texture").value_or("");
		    ip.textures = p.object_or_empty("textures");
		    ip.mesh_name = p.opt_str("mesh_name").value_or("");
		    return import_obj_to_msh(p.str("path"), p.str("output"), ip);
	    });

	add("changeset_create", "Zestaw zmian A->B (format zenbridge-changeset-1): dodania, usunięcia, zmiany pól/właściwości, rodzica i WayNetu między dwiema sesjami; opcjonalnie zapis do NOWEGO pliku JSON (output). Tylko odczyt światów.",
	    {req("base_session", S, "Sesja bazowa (A)"), req("target_session", S, "Sesja docelowa (B)"), opt("include_waynet", B, "Uwzględnij WayNet (domyślnie true)"),
	     opt("tolerance", N, "Tolerancja liczb przy porównaniu (domyślnie 0.001)"), opt("output", S, "Nowy plik .json (bez nadpisywania)"),
	     opt("preview_limit", I, "Ile operacji zwrócić w odpowiedzi, gdy output podano (domyślnie 50)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    auto fa = api.session_map().find(p.str("base_session")), fb = api.session_map().find(p.str("target_session"));
		    if (fa == api.session_map().end()) throw OfflineError("unknown_session", "nieznana sesja bazowa", {{"session", p.str("base_session")}});
		    if (fb == api.session_map().end()) throw OfflineError("unknown_session", "nieznana sesja docelowa", {{"session", p.str("target_session")}});
		    auto cs = WorldSession::changeset_create(*fa->second, *fb->second, p.boolean("include_waynet", true), p.number("tolerance", 0.001));
		    if (auto out = p.opt_str("output")) {
			    std::filesystem::path path(*out);
			    std::error_code ec;
			    if (std::filesystem::exists(path, ec)) throw OfflineError("output_exists", "plik zestawu zmian już istnieje; nie nadpisujemy", {{"output", *out}});
			    std::ofstream f(path, std::ios::binary);
			    if (!f) throw OfflineError("write_failed", "nie można utworzyć pliku zestawu zmian", {{"output", *out}});
			    f << cs.dump(1);
			    f.close();
			    if (!f) { std::filesystem::remove(path, ec); throw OfflineError("write_failed", "zapis zestawu zmian nie powiódł się"); }
			    auto limit = static_cast<size_t>(std::max<int64_t>(p.integer("preview_limit", 50), 0));
			    json preview = json::array();
			    for (size_t i = 0; i < cs["ops"].size() && i < limit; ++i) preview.push_back(cs["ops"][i]);
			    cs["ops"] = preview;
			    cs["output"] = *out;
			    cs["ops_truncated_in_response"] = cs["op_count"].get<size_t>() > limit;
		    }
		    return cs;
	    });

	add("changeset_apply", "Stosuje zestaw zmian (changeset: obiekt albo plik path) w sesji edycji: atomowo, jedno cofnięcie, wykrywanie konfliktów (skip | abort), wybór podzbioru (only), dry_run.",
	    {req("session", S, "Sesja docelowa (z aktywną sesją edycji)"), opt("changeset", O, "Zestaw zmian"), opt("path", S, "Plik JSON z zestawem zmian"),
	     opt("dry_run", B, "Tylko raport (zmiany są cofane)"), opt("on_conflict", S, "skip (domyślnie) | abort"),
	     opt("only", O, "{indices?:[...], kinds?:[add|remove|set|reparent|wp_add|wp_remove|wp_set|edge_add|edge_remove], key_prefix?}")},
	    true, false, [](CommandApi& api, const Params& p) {
		    json cs;
		    if (p.has("changeset")) cs = p.raw("changeset");
		    else if (auto path = p.opt_str("path")) {
			    std::error_code ec;
			    if (!std::filesystem::is_regular_file(*path, ec) || std::filesystem::file_size(*path, ec) > 256ull * 1024 * 1024) throw OfflineError("invalid_params", "brak pliku zestawu zmian albo jest zbyt duży");
			    std::ifstream f(*path, std::ios::binary);
			    cs = json::parse(f, nullptr, false);
			    if (cs.is_discarded()) throw OfflineError("invalid_changeset", "plik nie jest poprawnym JSON");
		    } else throw OfflineError("invalid_params", "podaj changeset albo path");
		    return api.session(p).changeset_apply(cs, p.boolean("dry_run", false), p.opt_str("on_conflict").value_or("skip"), p.has("only") ? p.raw("only") : json(nullptr));
	    });

	add("generate_model", "EKSPERYMENTALNE generowanie prostych modeli (box/floor/platform, wall z otworem, stairs, ramp, cylinder) do NOWEGO pliku OBJ i opcjonalnie MSH; jednostki jak w spec (cm). OBJ nadaje się do warsztatu geometrii; MSH: gra czyta MSH w efektach cząsteczkowych (shpMesh_S), a zwykły obiekt świata potrzebuje MRM. Wymaga enabled=true.",
	    {req("spec", O, "{shape, wymiary..., material?, uv_scale?, texture?}"), req("output", S, "Nowy plik .obj"), req("enabled", B, "Musi być true"),
	     opt("msh_output", S, "Nowy plik .msh (import wygenerowanego OBJ)")},
	    false, true, [](CommandApi&, const Params& p) {
		    if (!p.boolean("enabled", false)) throw OfflineError("experimental_disabled", "generowanie modeli jest eksperymentalne i domyślnie wyłączone");
		    return generate_model(p.raw("spec"), p.str("output"), p.opt_str("msh_output").value_or(""));
	    });

	add("find_near", "VOby w promieniu od punktu, posortowane od najbliższego (z polem distance).",
	    {req("session", S, "Identyfikator sesji"), req("center", V, "Środek"), req("radius", N, "Promień"),
	     opt("type", S, "Typ VOb"), opt("limit", I, "Maks. wyników (domyślnie 100)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    auto limit = static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 100), 1, 5000));
		    return api.session(p).find_near(p.vec3("center", {}), static_cast<float>(p.number("radius")),
		                                    p.opt_str("type"), limit);
	    });

	add("find_in_box", "VOby w prostopadłościanie osiowym [min, max] (domyślnie środek obiektu; intersect=true: bbox przecina prostopadłościan).",
	    {req("session", S, "Identyfikator sesji"), req("min", V, "Narożnik min"), req("max", V, "Narożnik max"), opt("intersect", B, "Dopasuj bbox przecinający prostopadłościan zamiast pozycji (domyślnie false)"),
	     opt("type", S, "Typ VOb"), opt("limit", I, "Maks. wyników (domyślnie 100)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    auto limit = static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 100), 1, 5000));
		    return api.session(p).find_in_box(p.vec3("min", {}), p.vec3("max", {}), p.opt_str("type"), limit, p.boolean("intersect", false));
	    });

	add("surroundings", "Otoczenie obiektu: liczności po typach, najbliższe obiekty, waypoint i freepoint.",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator obiektu"),
	     opt("radius", N, "Promień (domyślnie 500)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    float radius = p.has("radius") ? static_cast<float>(p.number("radius")) : 500.0f;
		    return api.session(p).surroundings(p.str("id"), radius);
	    });

	add("uv_analysis", "Analiza UV siatki: wartości NaN/skrajne, wielokąty o jednakowych UV, błędne indeksy cech (tylko odczyt).",
	    {req("session", S, "Identyfikator sesji"), opt("extreme_limit", N, "Próg skrajnej wartości UV (domyślnie 1000)"),
	     opt("limit", I, "Maks. liczba przykładów (domyślnie 50)"),
	     opt("spacer", O, "Raport błędnych UV z kryteriami Spacera: {min_area 0.001, max_area 5, max_stretch 15, max_angle_deg 35, ignore_no_collision false}; {} = wartości domyślne")},
	    false, false, [](CommandApi& api, const Params& p) {
		    std::optional<WorldSession::UvLimits> spacer;
		    if (p.has("spacer")) {
			    auto const& s = p.raw("spacer");
			    if (!s.is_object()) throw OfflineError("invalid_params", "spacer musi być obiektem");
			    spacer.emplace();
			    for (auto const& [key, value] : s.items()) {
				    float* target = key == "min_area" ? &spacer->min_area : key == "max_area" ? &spacer->max_area : key == "max_stretch" ? &spacer->max_stretch : key == "max_angle_deg" ? &spacer->max_angle_deg : nullptr;
				    if (key == "ignore_no_collision" && value.is_boolean()) spacer->ignore_no_collision = value.get<bool>();
				    else if (target && value.is_number() && value.get<double>() >= 0) *target = value.get<float>();
				    else throw OfflineError("invalid_params", "spacer: nieznane pole albo niepoprawna wartość", {{"field", key}});
			    }
		    }
		    return api.session(p).uv_analysis(static_cast<float>(p.has("extreme_limit") ? p.number("extreme_limit") : spacer ? 5000.0 : 1000.0),
		                                      static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 50), 1, 1000)), spacer);
	    });

	add("geometry_analysis", "Analiza siatki świata: pole powierzchni, materiały, portale, wielokąty zdegenerowane i błędne.",
	    {req("session", S, "Identyfikator sesji")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).geometry_analysis(); });

	add("select", "Zapisuje nazwane zaznaczenie. targets: {ids:[...]} | {selection:\"nazwa\"} | {query:{warunki jak w query_objects}}.",
	    {req("session", S, "Identyfikator sesji"), req("name", S, "Nazwa zaznaczenia"), req("targets", O, "Cele")},
	    false, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).select_set(p.str("name"), p.raw("targets"));
	    });

	add("list_selections", "Lista zaznaczeń sesji.", {req("session", S, "Identyfikator sesji")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).selections(); });

	add("delete_selection", "Usuwa zaznaczenie.", {req("session", S, "Identyfikator sesji"), req("name", S, "Nazwa")}, false,
	    false, [](CommandApi& api, const Params& p) { return api.session(p).delete_selection(p.str("name")); });

	add("bulk_set_property", "Ustawia to samo pole na wielu obiektach (atomowo: błąd cofa całość).",
	    {req("session", S, "Identyfikator sesji"), req("targets", O, "Cele (ids | selection | query)"),
	     req("field", S, "Pole"), req("value", A, "Wartość")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).bulk_set_property(p.raw("targets"), p.str("field"), p.raw("value"));
	    });

	add("bulk_move", "Przesuwa wiele obiektów o wektor (atomowo).",
	    {req("session", S, "Identyfikator sesji"), req("targets", O, "Cele"), req("offset", V, "Przesunięcie")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).bulk_move(p.raw("targets"), p.vec3("offset", {}));
	    });

	add("reparent_object", "Zmienia rodzica obiektu (bez zmiany pozycji w przestrzeni świata); bez new_parent_id = korzeń świata.",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator obiektu"), opt("new_parent_id", S, "Nowy rodzic")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).reparent_object(p.str("id"), p.opt_str("new_parent_id"));
	    });

	add("bulk_reparent", "Zmienia rodzica wielu obiektów (atomowo: błąd cofa całość); bez new_parent_id = korzeń świata.",
	    {req("session", S, "Identyfikator sesji"), req("targets", O, "Cele (ids | selection | query)"), opt("new_parent_id", S, "Nowy rodzic")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).bulk_reparent(p.raw("targets"), p.opt_str("new_parent_id"));
	    });

	add("bulk_rename", "Nadaje nazwy wielu obiektom według wzorca z {n} albo {n:0W}, numeracja od start, w kolejności celów (atomowo, bez zmiany odwołań).",
	    {req("session", S, "Identyfikator sesji"), req("targets", O, "Cele (ids | selection | query)"), req("pattern", S, "Wzorzec, np. ZB_{n:03}"),
	     opt("start", I, "Pierwszy numer (domyślnie 1)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).bulk_rename(p.raw("targets"), p.str("pattern"),
		                                      static_cast<int>(std::clamp<int64_t>(p.integer("start", 1), 0, 999999999)));
	    });

	add("find_references", "Obiekty odwołujące się do nazwy obiektu przez tekstowe właściwości klas (np. target).",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator obiektu")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).find_references(p.str("id")); });

	add("rename_object", "Zmienia nazwę obiektu; update_references=true aktualizuje odwołania (atomowo).",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator obiektu"), req("new_name", S, "Nowa nazwa"),
	     opt("update_references", B, "Aktualizuj odwołania (domyślnie true)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).rename_object(p.str("id"), p.str("new_name"), p.boolean("update_references", true));
	    });

	add("group_objects", "Grupuje obiekty pod nowym zCVob w ich środku ciężkości (atomowo).",
	    {req("session", S, "Identyfikator sesji"), req("targets", O, "Cele"), req("name", S, "Nazwa grupy")}, true, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).group_objects(p.raw("targets"), p.str("name")); });

	add("rotate_group", "Obraca obiekty wraz z potomkami wokół punktu i osi świata (atomowo).",
	    {req("session", S, "Identyfikator sesji"), req("targets", O, "Cele"), req("pivot", V, "Punkt obrotu"),
	     req("axis", V, "Oś obrotu"), req("degrees", N, "Kąt w stopniach")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).rotate_group(p.raw("targets"), p.vec3("pivot", {}), p.vec3("axis", {}), p.number("degrees"));
	    });

	add("replace_in_property", "Znajdź i zamień tekst w polu (name lub tekstowa właściwość klasy); dry_run tylko raportuje zmiany.",
	    {req("session", S, "Identyfikator sesji"), req("targets", O, "Cele"), req("field", S, "Pole"), req("find", S, "Szukany tekst"),
	     req("replacement", S, "Zamiennik"), opt("dry_run", B, "Tylko podgląd zmian (domyślnie false)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).replace_in_property(p.raw("targets"), p.str("field"), p.str("find"), p.str("replacement"),
		                                              p.boolean("dry_run", false));
	    });

	add("copy_objects", "Kopiuje obiekty z poddrzewami z innej sesji (source_session) do sesji docelowej.",
	    {req("session", S, "Sesja docelowa"), req("source_session", S, "Sesja źródłowa"), req("ids", A, "Tablica id w źródle"),
	     opt("parent_id", S, "Rodzic w celu"), opt("offset", V, "Przesunięcie kopii")},
	    true, false, [](CommandApi& api, const Params& p) {
		    auto const& ids = p.raw("ids");
		    if (!ids.is_array()) throw OfflineError("invalid_params", "ids musi być tablicą tekstów");
		    std::vector<std::string> v;
		    for (auto const& i : ids) {
			    if (!i.is_string()) throw OfflineError("invalid_params", "ids musi zawierać teksty");
			    v.push_back(i.get<std::string>());
		    }
		    auto it = api.session_map().find(p.str("source_session"));
		    if (it == api.session_map().end()) throw OfflineError("unknown_session", "nieznana sesja źródłowa", {{"session", p.str("source_session")}});
		    return api.session(p).copy_objects_from(*it->second, v, p.opt_str("parent_id"), p.vec3("offset", {0.0f, 0.0f, 0.0f}));
	    });

	add("bulk_remove", "Usuwa wiele obiektów (atomowo).",
	    {req("session", S, "Identyfikator sesji"), req("targets", O, "Cele"), opt("recursive", B, "Usuń poddrzewa")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).bulk_remove(p.raw("targets"), p.boolean("recursive", false));
	    });

	add("bulk_duplicate", "Duplikuje wiele obiektów z przesunięciem (atomowo).",
	    {req("session", S, "Identyfikator sesji"), req("targets", O, "Cele"), opt("offset", V, "Przesunięcie kopii")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).bulk_duplicate(p.raw("targets"), p.vec3("offset", {0, 0, 0}));
	    });

	add("add_waypoint", "Dodaje waypoint WayNet (nazwa musi być unikalna).",
	    {req("session", S, "Identyfikator sesji"), req("name", S, "Unikalna nazwa, np. WP_TEST_01"),
	     req("position", V, "Pozycja"), opt("direction", V, "Kierunek (domyślnie [1,0,0])"),
	     opt("in_main_list", B, "Zapisz w liście głównej pliku (domyślnie true)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).add_waypoint(p.str("name"), p.vec3("position", {}), p.vec3("direction", {1, 0, 0}),
		                                       p.boolean("in_main_list", true));
	    });

	add("remove_waypoint", "Usuwa waypoint; z remove_edges=true także jego krawędzie.",
	    {req("session", S, "Identyfikator sesji"), req("name", S, "Nazwa waypointu"),
	     opt("remove_edges", B, "Usuń także krawędzie punktu")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).remove_waypoint(p.str("name"), p.boolean("remove_edges", false));
	    });

	add("set_waypoint", "Zmienia pole waypointu (name, position, direction, water_depth, under_water, in_main_list).",
	    {req("session", S, "Identyfikator sesji"), req("name", S, "Nazwa waypointu"), req("field", S, "Pole"),
	     req("value", A, "Nowa wartość")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).set_waypoint(p.str("name"), p.str("field"), p.raw("value"));
	    });

	add("connect_waypoints", "Dodaje krawędź WayNet między dwoma waypointami.",
	    {req("session", S, "Identyfikator sesji"), req("a", S, "Nazwa pierwszego punktu"), req("b", S, "Nazwa drugiego punktu")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).connect_waypoints(p.str("a"), p.str("b"));
	    });

	add("disconnect_waypoints", "Usuwa krawędź WayNet między dwoma waypointami.",
	    {req("session", S, "Identyfikator sesji"), req("a", S, "Nazwa pierwszego punktu"), req("b", S, "Nazwa drugiego punktu")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).disconnect_waypoints(p.str("a"), p.str("b"));
	    });

	add("convert_object", "Zmienia klasę VOba (identyfikator, pozycja i poddrzewo zostają). Pola, których nowa klasa nie ma, wymagają allow_loss=true.",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator obiektu"), req("type", S, "Nowa nazwa typu VOb"),
	     opt("allow_loss", B, "Zgoda na odrzucenie pól, których nowa klasa nie ma (domyślnie false)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).convert_object(p.str("id"), p.str("type"), p.boolean("allow_loss", false));
	    });

	add("remove_object", "Usuwa obiekt (i jego poddrzewo, gdy recursive=true).",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator obiektu"),
	     opt("recursive", B, "Usuń także obiekty podrzędne")},
	    true, false, [](CommandApi& api, const Params& p) {
		    return api.session(p).remove_object(p.str("id"), p.boolean("recursive", false));
	    });

	add("duplicate_object", "Duplikuje obiekt wraz z poddrzewem w tym samym rodzicu, z przesunięciem. Domyślnie nazwy kopii są takie jak źródła (dotychczasowe zachowanie).",
	    {req("session", S, "Identyfikator sesji"), req("id", S, "Identyfikator obiektu"),
	     opt("offset", V, "Przesunięcie kopii (domyślnie [0,0,0])"),
	     opt("name_mode", S, "keep (domyślnie: nazwy bez zmian) | unique (nazwa_1, nazwa_2...) | prefix (name_prefix + nazwa) | map (name_map; niemapowane -> unique)"),
	     opt("name_prefix", S, "Prefiks nazw dla name_mode=prefix"),
	     opt("name_map", O, "Mapa stara nazwa -> nowa dla name_mode=map"),
	     opt("remap_references", B, "Czy odwołania tekstowe między wezlami kopii (np. target) wskazują nowe nazwy (domyślnie false)")},
	    true, false, [](CommandApi& api, const Params& p) {
		    WorldSession::DuplicateOptions options;
		    if (auto mode = p.opt_str("name_mode")) options.name_mode = *mode;
		    if (auto prefix = p.opt_str("name_prefix")) options.name_prefix = *prefix;
		    if (p.has("name_map")) {
			    auto const& map = p.raw("name_map");
			    if (!map.is_object()) throw OfflineError("invalid_params", "name_map musi być obiektem stara->nowa");
			    for (auto const& [from, to] : map.items()) {
				    if (!to.is_string()) throw OfflineError("invalid_params", "name_map: wartości muszą być tekstami", {{"key", from}});
				    options.name_map[from] = to.get<std::string>();
			    }
		    }
		    options.remap_references = p.boolean("remap_references", false);
		    return api.session(p).duplicate_object(p.str("id"), p.vec3("offset", {0.0f, 0.0f, 0.0f}), options);
	    });

	add("export_preview", "Szybki eksport bieżącego stanu świata (także w trakcie sesji edycji) do NOWEGO pliku dla podglądu w silniku. Bez weryfikacji i bez tabeli ID; to nie jest zapis świata.",
	    {req("session", S, "Identyfikator sesji"), req("output", S, "Nowa ścieżka pliku .ZEN podglądu")}, false, false,
	    [](CommandApi& api, const Params& p) { return api.session(p).export_preview(p.str("output")); });

	add("save_experimental", "EKSPERYMENTALNY zapis do NOWEGO pliku (przez plik tymczasowy, weryfikacja w osobnym procesie). Domyślnie wyłączony; wymaga enabled=true.",
	    {req("session", S, "Identyfikator sesji"), req("output", S, "Nowa ścieżka pliku .ZEN"),
	     req("enabled", B, "Musi być true, aby zapis został wykonany"),
	     opt("backup_dir", S, "Katalog kopii zapasowej pliku źródłowego (kopia obowiązkowa; domyślnie zenbridge_backups obok pliku wynikowego)"),
	     opt("format", S, "binsafe (domyślnie; BIN_SAFE jak oryginalne światy; wartości zastane zachowane), binary (format BINARY ZenKit; bez nagłówka BIN_SAFE) albo ascii (eksperymentalne; liczby zaokrąglone do 6 miejsc)"),
	     opt("allow_class_loss", B, "Zezwól na zapis bez obiektów nieznanych klas, których nie da się zachować bajt w bajt (zmieniona struktura świata, format inny niż BIN_SAFE); obiekty nieznanych klas z pliku BIN_SAFE są zachowywane bez tej zgody. Domyślnie false"),
	     opt("keep_failed", B, "Przy niezgodnym odczycie zachowaj plik jako <output>.verification_failed do diagnozy (domyślnie false; błąd zawiera differences_by_field i listę różnic z typem/nazwą obiektu)"),
	     opt("during_edit", B, "Zapisz bieżący stan trwającej sesji edycji bez jej zatwierdzania; historia undo i redo zostaje. Domyślnie false (otwarta sesja edycji blokuje zapis)"),
	     opt("uncompiled", B, "Zapisz sam świat VObów bez siatki i BSP (jak SAVE_ZEN_UC w Spacerze; plik wczytywany dalej przez geometry_open i compile_geometry). Domyślnie false"),
	     opt("allow_mesh_reserialization", B, "Zgoda na zapis siatki/BSP w postaci niesprawdzonej w grze (zmieniona siatka w ASCII lub BINARY, świat bez skompilowanej sekcji silnika). Świat bez siatki, z niezmienioną siatką albo ze zmienionymi materiałami i UV w BIN_SAFE zapisuje się bez zgody; domyślnie false")},
	    false, true, [](CommandApi& api, const Params& p) {
		    if (!p.boolean("enabled", false)) {
			    throw OfflineError("experimental_disabled", "zapis jest eksperymentalny i domyślnie wyłączony");
		    }
		    api.session(p).set_allow_class_loss(p.boolean("allow_class_loss", false));
		    std::filesystem::path bd;
		    if (p.has("backup_dir")) bd = p.str("backup_dir");
		    auto fmt = p.opt_str("format").value_or("binsafe");
		    if (fmt != "binary" && fmt != "binsafe" && fmt != "ascii") throw OfflineError("invalid_params", "format: binary, binsafe albo ascii");
		    return api.session(p).save_experimental(p.str("output"), bd, fmt == "ascii", p.boolean("keep_failed", false), fmt == "binsafe",
		                                            p.boolean("allow_mesh_reserialization", false), p.boolean("uncompiled", false),
		                                            p.boolean("during_edit", false));
	    });

	add("script_load", "Wczytuje symbole skryptów Daedalus z jednego lub wielu plików .DAT (path albo paths; GOTHIC.DAT, PARTICLEFX.DAT, ...); pliki są dodawane do już wczytanych (ta sama ścieżka zastępuje). Tylko odczyt.",
	    {opt("path", S, "Ścieżka do pliku .DAT"), opt("paths", A, "Tablica ścieżek .DAT (wszystkie albo żaden)")}, false, false, [](CommandApi& api, const Params& p) {
		    std::vector<std::string> paths;
		    if (p.has("paths")) {
			    if (!p.raw("paths").is_array()) throw OfflineError("invalid_params", "paths musi być tablicą tekstów");
			    for (auto const& x : p.raw("paths")) {
				    if (!x.is_string()) throw OfflineError("invalid_params", "paths musi zawierać teksty");
				    paths.push_back(x.get<std::string>());
			    }
		    }
		    if (p.has("path")) paths.push_back(p.str("path"));
		    if (paths.empty() || paths.size() > 32) throw OfflineError("invalid_params", "podaj path albo paths (1..32 plików)");
		    std::vector<ScriptCatalog> loaded; // najpierw wszystkie, potem dodanie: błąd nie zostawia częściowego stanu
		    for (auto const& path : paths) loaded.push_back(ScriptCatalog::load(path));
		    json items = json::array();
		    for (auto& c : loaded) { items.push_back(c.summary()); api.add_script(std::move(c)); }
		    json out = items.back(); // zgodność wsteczna: podsumowanie ostatniego pliku na najwyższym poziomie
		    out["loaded"] = items;
		    out["loaded_files"] = api.scripts().size();
		    return out;
	    });

	add("script_load_dir", "Wczytuje wszystkie znane pliki skryptów .DAT z katalogu (GOTHIC, PARTICLEFX, VISUALFX, FIGHT, MENU, SFX, MUSIC, CAMERA, SVM, TEXT — te, które istnieją).",
	    {req("dir", S, "Katalog z plikami .DAT (np. _work/data/scripts/_compiled)")}, false, false, [](CommandApi& api, const Params& p) {
		    static const char* kNames[] = {"GOTHIC.DAT", "PARTICLEFX.DAT", "VISUALFX.DAT", "FIGHT.DAT", "MENU.DAT", "SFX.DAT", "MUSIC.DAT", "CAMERA.DAT", "SVM.DAT", "TEXT.DAT"};
		    std::filesystem::path dir = p.str("dir");
		    std::error_code ec;
		    if (!std::filesystem::is_directory(dir, ec)) throw OfflineError("file_not_found", "katalog nie istnieje", {{"dir", dir.string()}});
		    std::vector<ScriptCatalog> loaded;
		    json missing = json::array();
		    for (auto const* n : kNames) {
			    // Nazwy plików na dysku mogą mieć inną wielkość liter.
			    std::filesystem::path found;
			    for (auto const& e : std::filesystem::directory_iterator(dir, ec)) {
				    auto fn = e.path().filename().string();
				    std::transform(fn.begin(), fn.end(), fn.begin(), [](unsigned char ch) { return static_cast<char>(std::toupper(ch)); });
				    if (fn == n) { found = e.path(); break; }
			    }
			    if (found.empty()) { missing.push_back(n); continue; }
			    loaded.push_back(ScriptCatalog::load(found));
		    }
		    if (loaded.empty()) throw OfflineError("file_not_found", "w katalogu nie ma znanych plików .DAT", {{"dir", dir.string()}});
		    json items = json::array();
		    for (auto& c : loaded) { items.push_back(c.summary()); api.add_script(std::move(c)); }
		    return json {{"loaded", items}, {"not_found", missing}, {"loaded_files", api.scripts().size()}};
	    });

	add("script_list", "Lista wczytanych plików skryptów (.DAT).", {}, false, false, [](CommandApi& api, const Params&) {
		    json items = json::array();
		    for (auto const& c : api.scripts()) items.push_back(c.summary());
		    return json {{"loaded_files", items.size()}, {"files", items}};
	    });

	add("script_unload", "Zwalnia wczytane skrypty: wskazany plik (path) albo wszystkie.",
	    {opt("path", S, "Plik .DAT do zwolnienia (domyślnie wszystkie)")}, false, false, [](CommandApi& api, const Params& p) {
		    if (!p.has("path")) { api.clear_scripts(); return json {{"loaded_files", 0}}; }
		    // Zwolnienie jednej ścieżki: przeładowanie pozostałych (katalogi nie mają usuwania pojedynczego).
		    auto target = std::filesystem::path(p.str("path")).lexically_normal().string();
		    std::vector<std::filesystem::path> keep;
		    bool found = false;
		    for (auto const& c : api.scripts()) {
			    if (c.path().lexically_normal().string() == target) found = true; else keep.push_back(c.path());
		    }
		    if (!found) throw OfflineError("not_loaded", "ten plik nie jest wczytany", {{"path", p.str("path")}});
		    api.clear_scripts();
		    for (auto const& k : keep) api.add_script(ScriptCatalog::load(k));
		    return json {{"loaded_files", api.scripts().size()}};
	    });

	add("script_find", "Wyszukuje symbole skryptów we wszystkich wczytanych plikach .DAT: instancje klasy (np. C_NPC, C_ITEM, C_PARTICLEFX), funkcje itd. (wymaga script_load).",
	    {opt("class_name", S, "Klasa instancji, np. C_ITEM"), opt("type", S, "Typ symbolu: INSTANCE, FUNCTION, CLASS, ..."),
	     opt("name_contains", S, "Fragment nazwy (bez wielkości liter)"), opt("limit", I, "Limit (domyślnie 100, maks. 5000)"),
	     opt("offset", I, "Pominięte wyniki")},
	    false, false, [](CommandApi& api, const Params& p) {
		    if (api.scripts().empty()) throw OfflineError("scripts_not_loaded", "najpierw wywołaj script_load");
		    auto limit = static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 100), 1, 5000));
		    auto offset = static_cast<size_t>(std::max<int64_t>(p.integer("offset", 0), 0));
		    size_t matched = 0;
		    json items = json::array();
		    for (auto const& c : api.scripts()) {
			    auto r = c.find(p.opt_str("class_name").value_or(""), p.opt_str("type").value_or(""), p.opt_str("name_contains").value_or(""), offset + limit, 0);
			    matched += r["matched"].get<size_t>();
			    for (auto it : r["items"]) { it["source"] = c.path().filename().string(); items.push_back(std::move(it)); }
		    }
		    json page = json::array();
		    for (size_t i = offset; i < items.size() && page.size() < limit; ++i) page.push_back(items[i]);
		    return json {{"matched", matched}, {"items", page}, {"files", api.scripts().size()}};
	    });

	add("script_instance", "Wartości pól instancji skryptu (przedmiot, NPC, efekt PFX itd.) z konstruktora w maszynie wirtualnej ZenKit; w procesie potomnym. Szuka w wczytanych .DAT (opcjonalnie dat = nazwa pliku).",
	    {req("name", S, "Nazwa instancji, np. ITMW_1H_SWORD_01 albo FIREPFX"), opt("dat", S, "Nazwa lub ścieżka pliku .DAT, gdy instancja występuje w kilku")},
	    false, false, [](CommandApi& api, const Params& p) {
		    if (api.scripts().empty()) throw OfflineError("scripts_not_loaded", "najpierw wywołaj script_load");
		    return api.run_script_instance(p.str("name"), p.opt_str("dat").value_or(""));
	    });

	add("script_collect_spawns", "Zakładka Spawn (I04): uruchamia wskazane funkcje skryptu (np. STARTUP_NEWWORLD, INIT_*) w VM i zbiera wywołania Wld_InsertNpc/Wld_InsertItem zamiast je wykonywać, jak hak SpacerNET. Wynik: punkty (waypointy i freepointy) z listą NPC i przedmiotów. Tylko odczyt; w procesie potomnym.",
	    {req("functions", A, "Nazwy funkcji do uruchomienia (np. [\"STARTUP_NEWWORLD\"])"), opt("session", S, "Sesja świata: punkty dostają pozycje (waypoint albo VOb o tej nazwie)"), opt("dat", S, "Nazwa lub ścieżka pliku .DAT (domyślnie pierwszy zawierający wszystkie funkcje)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    if (api.scripts().empty()) throw OfflineError("scripts_not_loaded", "najpierw wywołaj script_load");
		    std::vector<std::string> functions;
		    if (!p.raw("functions").is_array()) throw OfflineError("invalid_params", "functions musi być tablicą tekstów");
		    for (auto const& x : p.raw("functions")) {
			    if (!x.is_string() || x.get<std::string>().empty()) throw OfflineError("invalid_params", "functions musi zawierać niepuste teksty");
			    functions.push_back(x.get<std::string>());
		    }
		    auto out = api.run_script_spawns(functions, p.opt_str("dat").value_or(""));
		    if (p.has("session")) {
			    // Pozycje punktów z otwartego świata (waypoint WayNetu albo VOb o tej nazwie, np. zCVobSpot).
			    std::vector<std::string> names;
			    for (auto const& e : out["points"]) names.push_back(e["point"].get<std::string>());
			    auto resolved = api.session(p).resolve_spawn_points(names);
			    size_t missing = 0;
			    for (size_t i = 0; i < out["points"].size(); ++i) {
				    for (auto const& [k, v] : resolved[i].items()) if (k != "point") out["points"][i][k] = v;
				    if (!resolved[i]["found"].get<bool>()) ++missing;
			    }
			    out["points_missing_in_world"] = missing;
		    }
		    return out;
	    });

	add("script_instance_to_daedalus", "Generuje tekst instancji Daedalus (.d) z pól instancji odczytanych z VM, z opcjonalnymi nadpisaniami (overrides) — do edycji PFX/przedmiotów/NPC poza grą.",
	    {req("name", S, "Nazwa instancji źródłowej"), opt("new_name", S, "Nazwa generowanej instancji (domyślnie ta sama)"),
	     opt("overrides", O, "Pola do zmiany: {NAZWAPOLA: wartość}; typ musi zgadzać się z odczytanym")},
	    false, false, [](CommandApi& api, const Params& p) {
		    if (api.scripts().empty()) throw OfflineError("scripts_not_loaded", "najpierw wywołaj script_load");
		    auto inst = api.run_script_instance(p.str("name"));
		    auto fields = inst["fields"];
		    auto ov = p.object_or_empty("overrides");
		    for (auto const& [key, value] : ov.items()) {
			    auto name = key;
			    std::transform(name.begin(), name.end(), name.begin(), [](unsigned char ch) { return static_cast<char>(std::toupper(ch)); });
			    if (!fields.contains(name)) throw OfflineError("unknown_field", "instancja nie ma takiego pola", {{"field", key}});
			    auto const& cur = fields[name];
			    bool same = (cur.is_string() && value.is_string()) || (cur.is_number_integer() && value.is_number_integer()) ||
			                (cur.is_number_float() && value.is_number()) || (cur.is_array() && value.is_array() && cur.size() == value.size());
			    if (!same) throw OfflineError("invalid_params", "typ lub rozmiar wartości nie zgadza się z polem", {{"field", key}, {"current", cur}});
			    fields[name] = value;
		    }
		    auto quote = [](const std::string& s) {
			    std::string o = "\"";
			    for (char ch : s) { if (ch == '"') o += "\\\""; else o += ch; }
			    return o + "\"";
		    };
		    auto lit = [&](const json& v) {
			    if (v.is_string()) return quote(v.get<std::string>());
			    if (v.is_number_integer()) return std::to_string(v.get<long long>());
			    char buf[64];
			    std::snprintf(buf, sizeof buf, "%g", v.get<double>());
			    std::string s = buf;
			    if (s.find('.') == std::string::npos && s.find('e') == std::string::npos) s += ".0";
			    return s;
		    };
		    auto new_name = p.opt_str("new_name").value_or(inst["name"].get<std::string>());
		    std::string text = "INSTANCE " + new_name + " (" + inst["class"].get<std::string>() + ")\n{\n";
		    for (auto const& [field, value] : fields.items()) {
			    if (value.is_array()) {
				    for (size_t i = 0; i < value.size(); ++i) text += "\t" + field + "[" + std::to_string(i) + "] = " + lit(value[i]) + ";\n";
			    } else {
				    text += "\t" + field + " = " + lit(value) + ";\n";
			    }
		    }
		    text += "};\n";
		    return json {{"name", new_name}, {"class", inst["class"]}, {"fields", fields}, {"daedalus", text},
		                 {"note", "pola funkcyjne (indeksy symboli) są pominięte w znaczeniu: wpisane jako liczby; sprawdź przed kompilacją"}};
	    });

	add("check_world_scripts", "Sprawdza referencje świata do skryptów: instancje przedmiotów/NPC, funkcje wyzwalaczy i obiektów, efekty PFX (wymaga script_load).",
	    {req("session", S, "Identyfikator sesji"), opt("limit", I, "Limit zgłoszeń (domyślnie 200)")}, false, false,
	    [](CommandApi& api, const Params& p) {
		    if (api.scripts().empty()) throw OfflineError("scripts_not_loaded", "najpierw wywołaj script_load");
		    auto limit = static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 200), 1, 100000));
		    auto refs = api.session(p).script_references();
		    json missing = json::array();
		    size_t checked = 0, missing_total = 0;
		    for (auto const& r : refs) {
			    ++checked;
			    auto name = r["value"].get<std::string>();
			    auto expect = r["expect"].get<std::string>();
			    bool ok;
			    if (expect == "FUNCTION") {
				    ok = api.scripts_have_function(name);
			    } else if (expect == "FUNCTION_STATE") {
				    ok = false;
				    for (const char* suffix : {"_S0", "_S1", "_S2", "_S3", "_S4"}) ok = ok || api.scripts_have_function(name + suffix) || api.scripts_have_symbol(name + suffix);
			    } else {
				    ok = api.scripts_have_instance_of(name, expect);
			    }
			    if (!ok) {
				    ++missing_total;
				    if (missing.size() < limit) missing.push_back(r);
			    }
		    }
		    return json {{"checked", checked}, {"missing_count", missing_total}, {"missing", missing}, {"script_files", api.scripts().size()},
		                 {"note", "sprawdzane we wszystkich wczytanych plikach .DAT; efekty C_PARTICLEFX są w PARTICLEFX.DAT, więc załaduj też ten plik (script_load_dir)"}};
	    });

	add("check_spacer_rules", "Kontrola świata jak raport błędów Spacera II (wszystkie działające reguły Spacera: nazwy, strefy domyślne, skrzynie i klucze, dźwięki, wyzwalacze, światła, WayNet, materiały siatki). Reguły zależne od skryptów działają po script_load_dir, brakujące tekstury po asset_mount_game; not_covered mówi, co pominięto.",
	    {req("session", S, "Identyfikator sesji"), opt("limit", I, "Limit zwracanych zgłoszeń (domyślnie 300); liczby by_rule dotyczą wszystkich"),
	     opt("severity", S, "Tylko ta waga: critical | warning | info"), opt("rules", A, "Tylko te reguły: tablica nazw, np. [\"BAD_TRIGGER\",\"SOUNDNAME\"]"),
	     opt("item_visuals", B, "Sprawdź też ITEM_NO_VISUAL: uruchamia konstruktor każdej użytej instancji przedmiotu (wolniejsze; domyślnie false)")},
	    false, false, [](CommandApi& api, const Params& p) {
		    auto limit = static_cast<size_t>(std::clamp<int64_t>(p.integer("limit", 300), 1, 100000));
		    WorldSession::ScriptLookup lookup;
		    if (!api.scripts().empty()) {
			    lookup = [&api](const std::string& name, const std::string& kind) {
				    if (kind == "C_ITEM" || kind == "C_SFX") return api.scripts_have_instance_of(name, kind);
				    if (kind == "FUNCTION") return api.scripts_have_function(name);
				    if (kind == "FUNCTION_STATE") {
					    for (const char* suffix : {"_S0", "_S1", "_S2", "_S3", "_S4"}) {
						    if (api.scripts_have_function(name + suffix) || api.scripts_have_symbol(name + suffix)) return true;
					    }
					    return false;
				    }
				    return api.scripts_have_symbol(name);
			    };
		    }
		    // Filtr po wadze i regułach stosujemy po zebraniu wszystkich, żeby liczby by_rule były pełne.
		    std::function<bool(const std::string&)> has_texture, item_has_visual;
		    if (api.assets().stats()["entries"].get<size_t>() > 0) {
			    has_texture = [&api](const std::string& texture) {
				    const auto stem = texture.substr(0, texture.rfind('.'));
				    return api.assets().has(stem + "-C.TEX") || api.assets().has(stem + ".TEX");
			    };
		    }
		    std::map<std::string, bool> visuals; // konstruktor instancji działa w osobnym procesie, więc każdą sprawdzamy raz
		    if (p.boolean("item_visuals", false)) {
			    if (!lookup) throw OfflineError("scripts_not_loaded", "item_visuals wymaga wczytanych skryptów (script_load_dir)");
			    item_has_visual = [&api, &visuals](const std::string& instance) {
				    auto it = visuals.find(instance);
				    if (it == visuals.end()) {
					    auto fields = api.run_script_instance(instance, "")["fields"];
					    const bool found = fields.contains("VISUAL") && fields["VISUAL"].is_string() && !fields["VISUAL"].get<std::string>().empty();
					    it = visuals.emplace(instance, found).first;
				    }
				    return it->second;
			    };
		    }
		    auto result = api.session(p).check_rules(lookup, 100000, has_texture, item_has_visual);
		    auto severity = p.opt_str("severity");
		    std::set<std::string> rules;
		    if (p.has("rules")) {
			    auto const& raw = p.raw("rules");
			    if (!raw.is_array()) throw OfflineError("invalid_params", "rules musi być tablicą nazw reguł");
			    for (auto const& r : raw) if (r.is_string()) rules.insert(r.get<std::string>());
		    }
		    if (severity && *severity != "critical" && *severity != "warning" && *severity != "info") throw OfflineError("invalid_params", "severity: critical | warning | info");
		    json kept = json::array();
		    json by_rule = json::object();
		    size_t total = 0;
		    json by_severity = {{"critical", 0}, {"warning", 0}, {"info", 0}};
		    for (auto const& f : result["findings"]) {
			    if (severity && f["severity"] != *severity) continue;
			    if (!rules.empty() && !rules.count(f["rule"].get<std::string>())) continue;
			    ++total;
			    by_rule[f["rule"].get<std::string>()] = by_rule.value(f["rule"].get<std::string>(), 0) + 1;
			    by_severity[f["severity"].get<std::string>()] = by_severity[f["severity"].get<std::string>()].get<size_t>() + 1;
			    if (kept.size() < limit) kept.push_back(f);
		    }
		    return json {{"total", total}, {"returned", kept.size()}, {"by_severity", by_severity}, {"by_rule", by_rule}, {"findings", kept},
		                 {"script_rules", result["script_rules"]}, {"not_covered", result["not_covered"]}};
	    });

	add("compare_worlds", "Porównuje dwa światy (tylko odczyt): typy, nazwy, pozycje, WayNet, geometria.",
	    {req("path_a", S, "Pierwszy plik .ZEN"), req("path_b", S, "Drugi plik .ZEN")}, false, false,
	    [](CommandApi&, const Params& p) {
		    return WorldSession::compare(p.str("path_a"), p.str("path_b"));
	    });

	return c;
}

} // namespace

CommandApi::CommandApi() : commands_(build_commands()) {
	auto self = current_executable_path();
	if (self.filename().string().rfind("zenbridge-offline", 0) == 0) verifier_ = self;
	if (const char* env = std::getenv("ZENBRIDGE_CHILD_MEMORY_MB")) child_memory_mb_ = static_cast<unsigned>(std::strtoul(env, nullptr, 10));
}

json CommandApi::catalog() const {
	json list = json::array();
	for (auto const& spec : commands_) list.push_back(spec_json(spec));
	return json {{"api_version", kApiVersion}, {"protocol", kProtocol}, {"commands", list}};
}

void CommandApi::add_script(ScriptCatalog c) {
	auto key = c.path().lexically_normal().string();
	for (auto& e : scripts_) {
		if (e.path().lexically_normal().string() == key) { e = std::move(c); return; }
	}
	scripts_.push_back(std::move(c));
}

bool CommandApi::scripts_have_function(const std::string& name) const {
	return std::any_of(scripts_.begin(), scripts_.end(), [&](ScriptCatalog const& c) { return c.has_function(name); });
}

bool CommandApi::scripts_have_symbol(const std::string& name) const {
	return std::any_of(scripts_.begin(), scripts_.end(), [&](ScriptCatalog const& c) { return c.has_symbol(name); });
}

bool CommandApi::scripts_have_instance_of(const std::string& name, const std::string& class_name) const {
	return std::any_of(scripts_.begin(), scripts_.end(), [&](ScriptCatalog const& c) { return c.has_instance_of(name, class_name); });
}

json CommandApi::run_script_instance(const std::string& name, const std::string& dat) {
	// Wybór pliku .DAT: wskazany albo pierwszy zawierający instancję o tej nazwie (każdy plik to osobna VM).
	const ScriptCatalog* chosen = nullptr;
	for (auto const& c : scripts_) {
		if (!dat.empty()) {
			if (c.path().filename().string() == std::filesystem::path(dat).filename().string()) { chosen = &c; break; }
		} else if (c.has_instance(name)) { chosen = &c; break; }
	}
	if (!chosen) throw OfflineError("script_instance_not_found", "żaden wczytany plik .DAT nie zawiera tej instancji", {{"name", name}, {"dat", dat}});
	std::error_code ec;
	if (verifier_.empty() || !std::filesystem::exists(verifier_, ec)) {
		throw OfflineError("verifier_unavailable", "uruchomienie VM wymaga procesu potomnego (zenbridge-offline)", {{"verifier", verifier_.string()}});
	}
	auto tmp = std::filesystem::temp_directory_path(ec) / ("zenbridge_script_" + epoch_ + "_" + std::to_string(next_session_++) + ".json");
	auto proc = run_process(verifier_, {"--script-instance", chosen->path().string(), name}, tmp, open_timeout_ms_, std::uint64_t(child_memory_mb_) << 20);
	json out;
	{
		std::ifstream in(tmp);
		std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
		out = json::parse(text, nullptr, false);
	}
	std::filesystem::remove(tmp, ec);
	if (!proc.started) throw OfflineError("verifier_unavailable", "nie udało się uruchomić procesu potomnego");
	if (proc.timed_out || proc.crashed) {
		throw OfflineError("script_vm_error", proc.timed_out ? "VM skryptów przekroczyła limit czasu" : "VM skryptów zakończyła się awarią (plik .DAT uszkodzony?)",
		                   {{"name", name}, {"timed_out", proc.timed_out}, {"crashed", proc.crashed}});
	}
	if (out.is_discarded() || !out.is_object()) throw OfflineError("script_vm_error", "nieczytelna odpowiedź procesu potomnego", {{"exit_code", proc.exit_code}});
	if (out.contains("error")) {
		throw OfflineError(out["error"].value("code", "script_vm_error"), out["error"].value("message", "błąd"), out["error"].value("details", json::object()));
	}
	return out;
}

json CommandApi::run_script_spawns(const std::vector<std::string>& functions, const std::string& dat) {
	// Wybór pliku .DAT: wskazany albo pierwszy zawierający wszystkie funkcje (Wld_InsertNpc leży w GOTHIC.DAT).
	const ScriptCatalog* chosen = nullptr;
	for (auto const& c : scripts_) {
		if (!dat.empty()) {
			if (c.path().filename().string() == std::filesystem::path(dat).filename().string()) { chosen = &c; break; }
		} else if (std::all_of(functions.begin(), functions.end(), [&](const std::string& f) { return c.has_function(f); })) { chosen = &c; break; }
	}
	if (!chosen) throw OfflineError("script_function_not_found", "żaden wczytany plik .DAT nie zawiera wszystkich wskazanych funkcji", {{"functions", functions}, {"dat", dat}});
	std::error_code ec;
	if (verifier_.empty() || !std::filesystem::exists(verifier_, ec)) {
		throw OfflineError("verifier_unavailable", "uruchomienie VM wymaga procesu potomnego (zenbridge-offline)", {{"verifier", verifier_.string()}});
	}
	std::string joined;
	for (auto const& f : functions) joined += (joined.empty() ? "" : ",") + f;
	auto tmp = std::filesystem::temp_directory_path(ec) / ("zenbridge_spawns_" + epoch_ + "_" + std::to_string(next_session_++) + ".json");
	auto proc = run_process(verifier_, {"--script-spawns", chosen->path().string(), joined}, tmp, open_timeout_ms_, std::uint64_t(child_memory_mb_) << 20);
	json out;
	{
		std::ifstream in(tmp);
		std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
		out = json::parse(text, nullptr, false);
	}
	std::filesystem::remove(tmp, ec);
	if (!proc.started) throw OfflineError("verifier_unavailable", "nie udało się uruchomić procesu potomnego");
	if (proc.timed_out || proc.crashed) {
		throw OfflineError("script_vm_error", proc.timed_out ? "VM skryptów przekroczyła limit czasu (pętla w funkcji?)" : "VM skryptów zakończyła się awarią (plik .DAT uszkodzony?)",
		                   {{"functions", functions}, {"timed_out", proc.timed_out}, {"crashed", proc.crashed}});
	}
	if (out.is_discarded() || !out.is_object()) throw OfflineError("script_vm_error", "nieczytelna odpowiedź procesu potomnego", {{"exit_code", proc.exit_code}});
	if (out.contains("error")) {
		throw OfflineError(out["error"].value("code", "script_vm_error"), out["error"].value("message", "błąd"), out["error"].value("details", json::object()));
	}
	out["dat"] = chosen->path().filename().string();
	return out;
}

WorldSession& CommandApi::open_session(const std::filesystem::path& path, bool isolated_check) {
	std::error_code ec;
	if (max_world_bytes_ > 0 && std::filesystem::exists(path, ec)) {
		auto sz = std::filesystem::file_size(path, ec);
		if (!ec && sz > max_world_bytes_) {
			throw OfflineError("file_too_large", "plik świata przekracza limit rozmiaru (set_max_world_bytes)",
			                   {{"bytes", sz}, {"limit", max_world_bytes_}});
		}
	}
	std::error_code ec0;
	bool want_check = isolated_check && std::filesystem::exists(path, ec0);
	if (want_check && require_isolation_ && (verifier_.empty() || !std::filesystem::exists(verifier_, ec0))) {
		throw OfflineError("verifier_unavailable", "brak programu weryfikującego; izolowany odczyt jest wymagany (set_require_isolation)",
		                   {{"verifier", verifier_.string()}});
	}
	if (want_check && !verifier_.empty() && !std::filesystem::exists(verifier_, ec0)) {
		throw OfflineError("verifier_unavailable", "wskazany program weryfikujący nie istnieje", {{"verifier", verifier_.string()}});
	}
	json child_audit = nullptr; // niezależna kontrola pól pliku źródłowego (A-02)
	auto stamp_size = want_check ? std::filesystem::file_size(path, ec0) : 0;
	auto stamp_time = want_check ? std::filesystem::last_write_time(path, ec0) : std::filesystem::file_time_type {};
	// Obcięte pliki ZEN potrafią zawiesić odczyt w ZenKit (pętla na końcu pliku), a uszkodzone mogą zakończyć proces
	// awarią, więc przed odczytem w procesie głównym sprawdzamy plik w procesie potomnym z limitem czasu.
	if (isolated_check && !verifier_.empty() && std::filesystem::exists(verifier_, ec) && std::filesystem::exists(path, ec)) {
		auto tmp = std::filesystem::temp_directory_path(ec) / ("zenbridge_open_" + epoch_ + "_" + std::to_string(next_session_) + ".tmp");
		// Sprawdzamy tylko, czy plik się wczytuje; pełny odcisk (--fingerprint) kosztował ok. 30 s na NEWWORLD i nie był czytany.
		auto proc = run_process(verifier_, {"--check-load", path.string()}, tmp, scaled_timeout_ms(open_timeout_ms_, path), std::uint64_t(child_memory_mb_) << 20);
		// Komunikat procesu potomnego (przyczyna z ZenKit albo brak pliku) zamiast ogólnego zgadywania o uszkodzeniu.
		std::string child_code;
		std::string child_message;
		child_audit = nullptr;
		{
			std::ifstream in(tmp);
			std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
			auto parsed = json::parse(text, nullptr, false);
			if (!parsed.is_discarded() && parsed.is_object() && parsed.contains("error")) {
				child_code = parsed["error"].value("code", std::string());
				child_message = parsed["error"].value("message", std::string());
			} else if (!parsed.is_discarded() && parsed.is_object() && parsed.contains("losses")) {
				child_audit = std::move(parsed);
			}
		}
		std::filesystem::remove(tmp, ec);
		if (!proc.started) {
			throw OfflineError("verifier_unavailable", "nie udało się uruchomić procesu weryfikującego; odczyt świata zablokowany",
			                   {{"verifier", verifier_.string()}});
		}
		if (proc.timed_out || proc.crashed || proc.exit_code != 0) {
			if (!proc.timed_out && !proc.crashed && child_code == "file_not_found") {
				throw OfflineError("file_not_found", "brak pliku świata", {{"path", path.string()}});
			}
			std::string message;
			if (proc.timed_out) {
				message = "odczyt świata przekroczył limit czasu (plik prawdopodobnie uszkodzony lub obcięty)";
			} else if (proc.crashed) {
				message = "odczyt świata zakończył się awarią procesu potomnego (plik prawdopodobnie uszkodzony)";
			} else {
				message = child_message.empty() ? "odczyt świata w procesie potomnym nie powiódł się (kod " + std::to_string(proc.exit_code) + ")"
				                                 : child_message + " (plik prawdopodobnie uszkodzony lub obcięty)";
			}
			throw OfflineError("world_parse_failed", message,
			                   {{"path", path.string()}, {"timed_out", proc.timed_out}, {"crashed", proc.crashed}, {"exit_code", proc.exit_code}, {"reason", child_message}});
		}
	}
	std::string id = "ses_" + epoch_ + "_" + std::to_string(next_session_++);
	auto s = WorldSession::open(id, path);
	if (want_check) {
		// Plik nie mógł się zmienić między sprawdzeniem w procesie potomnym a odczytem w procesie głównym.
		std::error_code e2;
		if (std::filesystem::file_size(path, e2) != stamp_size || std::filesystem::last_write_time(path, e2) != stamp_time) {
			throw OfflineError("file_changed_during_open", "plik zmienił się w trakcie otwierania; spróbuj ponownie", {{"path", path.string()}});
		}
	}
	if (!verifier_.empty()) s->set_verifier(verifier_);
	if (!child_audit.is_null()) s->set_source_audit(std::move(child_audit));
	s->set_child_memory_limit_mb(child_memory_mb_);
	auto [it, inserted] = sessions_.emplace(id, std::move(s));
	return *it->second;
}

void CommandApi::close_session(const std::string& id) {
	if (sessions_.erase(id) == 0) {
		throw unknown_session_error(id);
	}
}

std::string CommandApi::make_epoch() {
	std::random_device rd;
	char buf[16];
	std::snprintf(buf, sizeof buf, "%08x", static_cast<unsigned>(rd() ^ (static_cast<unsigned>(std::chrono::steady_clock::now().time_since_epoch().count()) * 2654435761u)));
	return buf;
}

OfflineError CommandApi::unknown_session_error(const std::string& id) const {
	bool stale = id.rfind("ses_", 0) == 0 && id.rfind("ses_" + epoch_ + "_", 0) != 0;
	json details {{"session", id}};
	if (stale) details["stale_session"] = true;
	return OfflineError("unknown_session",
	                    stale ? "identyfikator sesji pochodzi z innego procesu (po restarcie procesu roboczego sesje przepadają); otwórz świat ponownie"
	                          : "nieznana sesja",
	                    details);
}

WorldSession& CommandApi::session(const Params& params) {
	auto id = params.str("session");
	auto it = sessions_.find(id);
	if (it == sessions_.end()) {
		throw unknown_session_error(id);
	}
	return *it->second;
}

json CommandApi::execute(const json& request) {
	json response = execute_unchecked(request);
	sanitize_json_text(response); // ZB-14: odpowiedź zawsze w poprawnym UTF-8, także przy nazwach z CP1250
	return response;
}

json CommandApi::execute_unchecked(const json& request) {
	std::string command;
	try {
		if (!request.is_object() || !request.contains("command") || !request["command"].is_string()) {
			throw OfflineError("invalid_request", "żądanie musi być obiektem z polem \"command\"");
		}
		command = request["command"].get<std::string>();
		if (request.contains("protocol")) {
			// Zgodność: ta sama wersja główna (1.x). Starsze/nowsze główne wersje są odrzucane jawnie.
			auto pv = request["protocol"];
			std::string text = pv.is_string() ? pv.get<std::string>() : (pv.is_number() ? std::to_string(pv.get<int>()) : "");
			if (text.empty() || text.substr(0, text.find('.')) != std::to_string(kProtocol)) {
				throw OfflineError("unsupported_protocol", "nieobsługiwana wersja protokołu",
				                   {{"requested", pv}, {"supported", std::to_string(kProtocol) + ".x"}});
			}
		}
		json params_json = request.value("params", json::object());
		if (!params_json.is_object()) {
			throw OfflineError("invalid_params", "pole \"params\" musi być obiektem");
		}

		auto it = std::find_if(commands_.begin(), commands_.end(), [&](const CommandSpec& s) { return s.name == command; });
		if (it == commands_.end()) {
			static const char* reserved[] = {"camera_get", "camera_set", "screenshot", "pick_object", "select_in_view",
			                                 "live_world_attach", "render_info"};
			for (auto const* r : reserved) {
				if (command == r) {
					throw OfflineError("unsupported_by_backend",
					                   "polecenie jest zarezerwowane dla backendu natywnego (ZenGin); backend offline go nie obsługuje",
					                   {{"command", command}, {"backend", "offline"}});
				}
			}
			throw OfflineError("unknown_command", "nieznane polecenie", {{"command", command}});
		}
		const CommandSpec& spec = *it;

		// Walidacja: parametry nieznane, brakujące i błędnych typów.
		for (auto const& [key, value] : params_json.items()) {
			auto p = std::find_if(spec.params.begin(), spec.params.end(), [&](const ParamSpec& s) { return s.name == key; });
			if (p == spec.params.end()) {
				throw OfflineError("unknown_param", "nieznany parametr", {{"param", key}, {"command", command}});
			}
			if (!matches(value, p->type)) {
				throw OfflineError("invalid_params", "parametr ma niewłaściwy typ",
				                   {{"param", key}, {"expected", type_label(p->type)}});
			}
		}
		for (auto const& p : spec.params) {
			if (p.required && !params_json.contains(p.name)) {
				throw OfflineError("invalid_params", "brak wymaganego parametru", {{"param", p.name}});
			}
		}

		Params params(params_json);
		bool dry_run = request.value("dry_run", false);
		json result;
		json dry_changes;
		if (dry_run) {
			static const std::set<std::string> no_dry = {"commit_edit", "rollback_edit", "undo", "redo", "batch", "replay"};
			if (!spec.requires_edit_session || no_dry.count(command) || !params_json.contains("session")) {
				throw OfflineError("dry_run_unsupported", "dry_run dotyczy poleceń zmieniających obiekty w sesji edycji",
				                   {{"command", command}});
			}
			auto& sess = session(params);
			size_t mark = sess.history_mark(); // błąd no_edit_session, gdy sesja edycji nie jest aktywna
			try {
				result = spec.handler(*this, params);
				dry_changes = sess.changes_since(mark);
			} catch (...) {
				sess.rollback_to(mark);
				throw;
			}
			sess.rollback_to(mark);
		} else {
			result = spec.handler(*this, params);
		}

		json response = {{"ok", true}, {"command", command}, {"protocol", kProtocol}, {"result", result}};
		if (request.contains("id")) response["id"] = request["id"];
		if (dry_run) {
			response["dry_run"] = true;
			response["planned_changes"] = dry_changes;
			response["note"] = "dry_run: zmiany zostały wykonane i natychmiast cofnięte; stos redo został wyczyszczony";
		} else {
			// ZB-10: sterowanie sesja i historia nie sa zmianami danych; nie wchodza do dziennika.
			if (command == "undo" || command == "redo" || command == "rollback_edit") journal_complete_ = false;
			// Wycofane polecenia nie zostają w dzienniku: inaczej rósł bez końca z każdym cofniętym wsadem.
			if ((command == "begin_edit" || command == "commit_edit" || command == "rollback_edit") && params_json.contains("session") && params_json["session"].is_string()) {
				const auto sid = params_json["session"].get<std::string>();
				if (command == "begin_edit") {
					journal_edit_mark_[sid] = journal_.size();
				} else {
					auto mark_it = journal_edit_mark_.find(sid);
					if (command == "rollback_edit" && mark_it != journal_edit_mark_.end()) {
						auto from = journal_.begin() + static_cast<std::ptrdiff_t>(std::min(mark_it->second, journal_.size()));
						journal_.erase(std::remove_if(from, journal_.end(), [&](const json& r) {
							return r.contains("params") && r["params"].is_object() && r["params"].value("session", json(nullptr)) == json(sid);
						}), journal_.end());
					}
					if (mark_it != journal_edit_mark_.end()) journal_edit_mark_.erase(mark_it);
				}
			}
			if (spec.requires_edit_session) {
				response["note"] = "polecenie zmienia stan w sesji edycji; zatwierdź commit_edit, aby zachować raport";
			}
			const bool control = command == "begin_edit" || command == "commit_edit" || command == "rollback_edit"
			                     || command == "undo" || command == "redo";
			if (!control && (spec.requires_edit_session || command == "begin_edit") && params_json.contains("session")) {
				journal_.push_back(request);
			}
		}
		return response;
	} catch (OfflineError const& e) {
		return attach_id(error_response(command, e.code(), e.what(), e.details()), request);
	} catch (json::exception const& e) {
		return attach_id(error_response(command, "invalid_params", "niepoprawny typ wartości", {{"detail", e.what()}}), request);
	} catch (std::exception const& e) {
		return attach_id(error_response(command, "internal_error", e.what(), json::object()), request);
	}
}

json CommandApi::run_batch(const json& commands, bool stop_on_error, bool atomic, const std::optional<std::string>& session_id,
                           bool dry_run, bool single_undo) {
	if (single_undo && !atomic) throw OfflineError("invalid_params", "single_undo wymaga atomic=true");
	if (!commands.is_array()) throw OfflineError("invalid_params", "commands musi być tablicą żądań");
	if (commands.size() > 10000) throw OfflineError("invalid_params", "zbyt wiele poleceń w jednym wsadzie (max 10000)");
	size_t mark = 0;
	WorldSession::AuxState aux;
	if (atomic || dry_run) {
		if (!session_id) throw OfflineError("invalid_params", "atomic i dry_run wymagają parametru session");
		auto it = sessions_.find(*session_id);
		if (it == sessions_.end()) throw unknown_session_error(*session_id);
		mark = it->second->history_mark();
		aux = it->second->aux_snapshot(); // zaznaczenia i biblioteka presetów świateł są poza historią cofania
		// Wsad atomowy obejmuje wyłącznie zmiany w jednej sesji. Polecenia, które zamykają sesję, otwierają nowe,
		// zapisują na dysk lub zmieniają stan poza sesją, nie dają się cofnąć, więc odrzucamy cały wsad przed wykonaniem.
		static const std::set<std::string> kNotUndoable = {"close_world", "open_world", "asset_mount", "asset_mount_game", "asset_extract", "asset_export",
		                                                   "asset_create_archive", "asset_thumbnail", "export_prefab", "export_region_prefab", "export_mesh_obj", "import_obj_model", "generate_model", "changeset_create", "save_experimental", "export_preview",
			                                                   // ZB-03: zapisy plikow poza sesja (tryb bez zapisu nie moze ich wykonac)
			                                                   "light_presets_export", "waynet_export",
		                                                   // sterowanie historią i sesją edycji: wsad atomowy sam nią zarządza
		                                                   "begin_edit", "commit_edit", "rollback_edit", "undo", "redo",
		                                                   // globalny stan API
		                                                   "script_load", "script_load_dir", "script_unload"};
		for (size_t i = 0; i < commands.size(); ++i) {
			auto const& c = commands[i];
			if (!c.is_object() || !c.contains("command") || !c["command"].is_string()) {
				throw OfflineError("invalid_params", "każde polecenie wsadu atomowego musi być obiektem z tekstowym polem command", {{"index", i}});
			}
			auto name = c["command"].get<std::string>();
			bool undoable = !kNotUndoable.count(name);
			if (undoable) {
				auto spec = std::find_if(commands_.begin(), commands_.end(), [&](const CommandSpec& x) { return x.name == name; });
				if (spec != commands_.end() && spec->experimental) undoable = false;
			}
			if (!undoable) {
				throw OfflineError("not_allowed_in_atomic_batch", "polecenie nie może być wykonane w atomowym wsadzie ani w dry_run (zmienia stan poza cofanymi zmianami sesji)",
				                   {{"index", i}, {"command", name}});
			}
			if (c.contains("params") && c["params"].is_object() && c["params"].contains("session") && c["params"]["session"] != *session_id) {
				throw OfflineError("cross_session_in_atomic_batch", "w atomowym wsadzie wszystkie polecenia muszą dotyczyć sesji wsadu",
				                   {{"index", i}, {"batch_session", *session_id}, {"command_session", c["params"]["session"]}});
			}
		}
	}
	json results = json::array();
	long failed = -1;
	size_t journal_before = journal_.size();
	// Strażnik przywracania (ZB-02): każdy wyjątek poza zatwierdzonym wynikiem cofa zmiany wsadu, stan pomocniczy
	// i dziennik. Jeśli samo przywracanie się nie uda, sesja zostaje unieważniona, bo jej stan jest nieznany.
	struct BatchRestore {
		std::function<void()> fn;
		bool armed = false;
		~BatchRestore() {
			if (armed && fn) {
				try { fn(); } catch (...) {}
			}
		}
	} restore;
	if (atomic || dry_run) {
		restore.fn = [this, session_id, mark, aux, journal_before]() {
			auto it = sessions_.find(*session_id);
			if (it == sessions_.end()) return;
			try {
				it->second->rollback_to(mark);
				it->second->aux_restore(aux);
				journal_.resize(journal_before);
			} catch (...) {
				sessions_.erase(it);
			}
		};
		restore.armed = true;
	}
	// Jeden krok undo dla całego wsadu. Grupa jest zamykana na każdej drodze wyjścia, także po wyjątku.
	struct UndoGroup {
		CommandApi& api;
		const std::optional<std::string>& id;
		bool open = false;
		void close() {
			if (!open) return;
			open = false;
			if (auto it = api.sessions_.find(*id); it != api.sessions_.end()) it->second->end_undo_group();
		}
		~UndoGroup() { close(); }
	} undo_group {*this, session_id};
	if (single_undo) {
		sessions_.at(*session_id)->begin_undo_group();
		undo_group.open = true;
	}
	for (size_t i = 0; i < commands.size(); ++i) {
		auto const& c = commands[i];
		const bool nested = c.is_object() && c.contains("command") && c["command"].is_string() &&
			(c["command"].get<std::string>() == "batch" || c["command"].get<std::string>() == "replay");
		if (nested) {
			results.push_back(error_response("batch", "nested_batch", "zagnieżdżone wsady nie są dozwolone", json::object()));
			if (failed < 0) failed = static_cast<long>(i);
		} else {
			auto r = execute(c);
			if (!r["ok"].get<bool>() && failed < 0) failed = static_cast<long>(i);
			results.push_back(std::move(r));
		}
		if (failed >= 0 && (stop_on_error || atomic)) break;
	}
	undo_group.close();
	json out {{"executed", results.size()}, {"failed_index", failed >= 0 ? json(failed) : json(nullptr)}, {"results", results}};
	// Sesję wyszukujemy ponownie (żaden wskaźnik nie jest trzymany między poleceniami).
	WorldSession* sess = nullptr;
	if (atomic || dry_run) {
		auto it = sessions_.find(*session_id);
		if (it == sessions_.end()) throw OfflineError("session_lost", "sesja wsadu zniknęła w trakcie wykonania");
		sess = it->second.get();
	}
	if (sess) {
		if (dry_run) {
			out["planned_changes"] = sess->changes_since(mark);
			sess->rollback_to(mark);
			sess->aux_restore(aux);
			journal_.resize(journal_before);
			out["rolled_back"] = true;
			out["dry_run"] = true;
		} else if (atomic && failed >= 0) {
			sess->rollback_to(mark);
			sess->aux_restore(aux);
			journal_.resize(journal_before);
			out["rolled_back"] = true;
		} else {
			out["rolled_back"] = false;
		}
	}
	restore.armed = false;
	return out;
}

json CommandApi::execute_line(std::string_view line) {
	json request;
	try {
		request = json::parse(line);
	} catch (json::parse_error const& e) {
		return error_response("", "invalid_json", "nie udało się odczytać JSON", {{"detail", e.what()}});
	}
	return execute(request);
}

} // namespace zenbridge::offline
