// ZenBridge – zestawy zmian świata (changeset): różnica A→B zapisana jako przenośny JSON, niezależnie od pełnego zapisu ZEN,
// oraz jej selektywne zastosowanie w innej sesji (z wykrywaniem konfliktów). Tożsamość obiektów: typ+nazwa (kolejny
// numer przy powtórzeniach); obiekty bez nazwy: typ+wizualizacja+pozycja, więc ich przesunięcie to usunięcie i dodanie.
#include "offline/world_session.hh"

#include <zenkit/vobs/VirtualObject.hh>
#include <zenkit/world/WayNet.hh>

#include <algorithm>
#include <cmath>
#include <limits>
#include <map>
#include <set>

namespace zenbridge::offline {

using nlohmann::json;
using zenkit::VirtualObject;

namespace {
constexpr const char* kFormat = "zenbridge-changeset-1";

bool near_equal(const json& a, const json& b, double tol) {
	if (a.is_number() && b.is_number()) return std::fabs(a.get<double>() - b.get<double>()) <= tol;
	if (a.type() != b.type()) return false;
	if (a.is_array()) {
		if (a.size() != b.size()) return false;
		for (size_t i = 0; i < a.size(); ++i) if (!near_equal(a[i], b[i], tol)) return false;
		return true;
	}
	if (a.is_object()) {
		if (a.size() != b.size()) return false;
		for (auto const& [k, v] : a.items()) if (!b.contains(k) || !near_equal(v, b[k], tol)) return false;
		return true;
	}
	return a == b;
}

struct Entry { std::string id, key, parent_key; json snapshot; };

std::string base_key(const json& o) {
	char pos[96];
	std::string name = o.value("name", "");
	std::string type = o.value("type", "");
	if (!name.empty()) return type + "|" + name;
	std::snprintf(pos, sizeof pos, "%.2f,%.2f,%.2f", o["position"][0].get<double>(), o["position"][1].get<double>(), o["position"][2].get<double>());
	return type + "|@" + (o["visual"].is_string() ? o["visual"].get<std::string>() : "") + "|" + pos;
}
} // namespace

// Numery powtórzonych obiektów (ten sam klucz) zgodne ze stanem bazowym: obiekt w niezmienionym miejscu zachowuje swój numer, pozostałe
// dostają numer najbliższego wolnego. Bez tego usunięcie pierwszego z dwóch wyglądało jak przesunięcie pierwszego i usunięcie drugiego.
static std::vector<size_t> numbers_like_base(const std::vector<const json*>& now, const std::vector<const json*>& base) {
	auto distance = [](const json& a, const json& b) {
		double d = 0;
		for (size_t i = 0; i < 3; ++i) d += std::pow(a["position"][i].get<double>() - b["position"][i].get<double>(), 2);
		return d;
	};
	constexpr size_t none = static_cast<size_t>(-1);
	std::vector<size_t> out(now.size(), none);
	std::vector<bool> used(base.size(), false);
	for (const bool exact : {true, false}) {
		for (size_t i = 0; i < now.size(); ++i) {
			if (out[i] != none) continue;
			double best = exact ? 1e-6 : std::numeric_limits<double>::infinity();
			for (size_t k = 0; k < base.size(); ++k) {
				if (used[k]) continue;
				const auto d = distance(*now[i], *base[k]);
				if (d < best) { best = d; out[i] = k; if (exact) break; }
			}
			if (out[i] != none) used[out[i]] = true;
		}
	}
	size_t next = base.size();
	for (auto& n : out) if (n == none) n = next++;
	return out;
}

// Zestawienie obiektów sesji: id, klucz (z numerem przy powtórzeniach), klucz rodzica, migawka (get_object).
static std::vector<Entry> session_entries(const WorldSession& s, const std::vector<Entry>* base = nullptr) {
	std::vector<Entry> out;
	std::map<std::string, std::string> key_of_id;
	std::vector<std::pair<std::string, json>> objects;
	std::map<std::string, std::vector<const json*>> base_groups;
	if (base) for (auto const& e : *base) base_groups[base_key(e.snapshot)].push_back(&e.snapshot);
	const json all = s.find_vobs(std::nullopt, std::nullopt, std::nullopt, 10000000, 0)["objects"];
	for (auto const& o : all) {
		auto id = o["id"].get<std::string>();
		auto snap = s.get_object(id);
		objects.emplace_back(std::move(id), std::move(snap));
	}
	std::map<std::string, std::vector<const json*>> groups;
	for (auto const& [id, snap] : objects) groups[base_key(snap)].push_back(&snap);
	std::map<std::string, std::vector<size_t>> numbers;
	for (auto const& [key, members] : groups) numbers[key] = numbers_like_base(members, base_groups[key]);
	std::map<std::string, size_t> seen;
	for (auto& [id, snap] : objects) {
		auto b = base_key(snap);
		auto n = numbers[b][seen[b]++];
		std::string key = n == 0 ? b : b + "#" + std::to_string(n);
		key_of_id[id] = key;
		std::string pk;
		if (snap["parent_id"].is_string()) pk = key_of_id.count(snap["parent_id"].get<std::string>()) ? key_of_id[snap["parent_id"].get<std::string>()] : "";
		out.push_back({id, key, pk, std::move(snap)});
	}
	return out;
}

json WorldSession::changeset_create(const WorldSession& a, const WorldSession& b, bool include_waynet, double tolerance) {
	if (!(tolerance >= 0) || !std::isfinite(tolerance)) throw OfflineError("invalid_params", "tolerance >= 0");
	auto ea = session_entries(a), eb = session_entries(b, &ea);
	std::map<std::string, const Entry*> ma, mb;
	for (auto const& e : ea) ma[e.key] = &e;
	for (auto const& e : eb) mb[e.key] = &e;
	json ops = json::array();
	// Usunięcia (od najgłębszych), dodania (rodzice przed dziećmi), zmiany pól.
	for (auto it = ea.rbegin(); it != ea.rend(); ++it) {
		if (!mb.count(it->key)) ops.push_back({{"op", "remove"}, {"key", it->key}, {"old", {{"position", it->snapshot["position"]}, {"visual", it->snapshot["visual"]}}}});
	}
	static const char* kFields[] = {"position", "rotation", "visual", "show_visual", "cd_static", "cd_dynamic", "vob_static", "preset_name", "bbox"};
	for (auto const& e : eb) {
		if (!ma.count(e.key)) {
			json props = e.snapshot["properties"];
			ops.push_back({{"op", "add"}, {"key", e.key}, {"type", e.snapshot["type"]}, {"name", e.snapshot["name"]}, {"position", e.snapshot["position"]},
			               {"rotation", e.snapshot["rotation"]}, {"visual", e.snapshot["visual"]}, {"parent", e.parent_key.empty() ? json(nullptr) : json(e.parent_key)},
			               {"properties", props},
			               {"fields", {{"show_visual", e.snapshot["show_visual"]}, {"cd_static", e.snapshot["cd_static"]}, {"cd_dynamic", e.snapshot["cd_dynamic"]},
			                           {"vob_static", e.snapshot["vob_static"]}, {"preset_name", e.snapshot["preset_name"]}, {"bbox", e.snapshot["bbox"]}}}});
			continue;
		}
		auto const& old = ma[e.key]->snapshot;
		auto const& now = e.snapshot;
		for (const char* f : kFields) {
			if (!near_equal(old[f], now[f], tolerance)) ops.push_back({{"op", "set"}, {"key", e.key}, {"field", f}, {"old", old[f]}, {"new", now[f]}});
		}
		for (auto const& [pn, pv] : now["properties"].items()) {
			if (!old["properties"].contains(pn) || !near_equal(old["properties"][pn], pv, tolerance)) {
				ops.push_back({{"op", "set"}, {"key", e.key}, {"field", pn}, {"old", old["properties"].contains(pn) ? old["properties"][pn] : json(nullptr)}, {"new", pv}});
			}
		}
		if (!(e.parent_key == ma[e.key]->parent_key)) ops.push_back({{"op", "reparent"}, {"key", e.key}, {"old", ma[e.key]->parent_key.empty() ? json(nullptr) : json(ma[e.key]->parent_key)}, {"new", e.parent_key.empty() ? json(nullptr) : json(e.parent_key)}});
	}
	if (include_waynet) {
		auto wa = a.waynet_export(), wb = b.waynet_export();
		std::map<std::string, json> pa, pb;
		for (auto const& n : wa["nodes"]) pa[n["name"].get<std::string>()] = n;
		for (auto const& n : wb["nodes"]) pb[n["name"].get<std::string>()] = n;
		std::set<std::pair<std::string, std::string>> xa, xb;
		auto edge_set = [](const json& w, std::set<std::pair<std::string, std::string>>& out) {
			for (auto const& e : w["edges"]) {
				auto x = e["a"].get<std::string>(), y = e["b"].get<std::string>();
				out.insert(x < y ? std::make_pair(x, y) : std::make_pair(y, x));
			}
		};
		edge_set(wa, xa);
		edge_set(wb, xb);
		// ZB-07: krawędzie znikające idą przed węzłami (usunięcie węzła usuwa jego krawędzie, wtedy edge_remove nie ma celu).
		for (auto const& e : xa) if (!xb.count(e)) ops.push_back({{"op", "edge_remove"}, {"a", e.first}, {"b", e.second}});
		// ZB-06: usunięcie niesie stan bazowy punktu (wszystkie właściwości i sąsiadów), żeby apply mogło go porównać.
		for (auto const& [n, v] : pa) {
			if (pb.count(n)) continue;
			std::set<std::string> neighbours;
			for (auto const& e : xa) {
				if (e.first == n) neighbours.insert(e.second);
				else if (e.second == n) neighbours.insert(e.first);
			}
			ops.push_back({{"op", "wp_remove"}, {"name", n}, {"old", {{"node", v}, {"edges", neighbours}}}});
		}
		for (auto const& [n, v] : pb) {
			if (!pa.count(n)) {
				ops.push_back({{"op", "wp_add"}, {"name", n}, {"position", v["position"]}, {"direction", v.value("direction", json::array({0, 0, 1}))}, {"in_main_list", v.value("in_main_list", true)}, {"water_depth", v.value("water_depth", 0)}, {"under_water", v.value("under_water", false)}});
				continue;
			}
			// ZB-07: porównujemy wszystkie obsługiwane pola węzła, nie tylko pozycję (kierunek był gubiony).
			for (const char* f : {"position", "direction", "water_depth", "under_water", "in_main_list"}) {
				json ov = pa[n].value(f, json(nullptr));
				json nv = v.value(f, json(nullptr));
				if (!near_equal(ov, nv, tolerance)) ops.push_back({{"op", "wp_set"}, {"name", n}, {"field", f}, {"old", ov}, {"new", nv}});
			}
		}
		for (auto const& e : xb) if (!xa.count(e)) ops.push_back({{"op", "edge_add"}, {"a", e.first}, {"b", e.second}});
	}
	std::map<std::string, size_t> counts;
	for (auto const& o : ops) ++counts[o["op"].get<std::string>()];
	return json {{"format", kFormat}, {"base", a.summary()["source"]}, {"target", b.summary()["source"]}, {"op_count", ops.size()}, {"counts", counts}, {"ops", ops},
	             {"note", "tożsamość obiektu = typ+nazwa (obiekty bez nazwy: typ+wizualizacja+pozycja); geometria świata, lightmapy i BSP nie wchodzą do zestawu"}};
}

json WorldSession::changeset_apply(const json& cs, bool dry_run, const std::string& on_conflict, const json& only) {
	if (!cs.is_object() || cs.value("format", "") != kFormat || !cs.contains("ops") || !cs["ops"].is_array()) {
		throw OfflineError("invalid_changeset", std::string("oczekiwano formatu ") + kFormat);
	}
	if (on_conflict != "skip" && on_conflict != "abort") throw OfflineError("invalid_params", "on_conflict: skip | abort");
	require_edit("changeset_apply");
	std::set<size_t> index_filter;
	std::set<std::string> kind_filter;
	std::string key_prefix;
	bool has_idx = false, has_kind = false;
	if (!only.is_null()) {
		if (!only.is_object()) throw OfflineError("invalid_params", "only musi być obiektem {indices?, kinds?, key_prefix?}");
		if (only.contains("indices")) { has_idx = true; for (auto const& i : only["indices"]) index_filter.insert(i.get<size_t>()); }
		if (only.contains("kinds")) { has_kind = true; for (auto const& k : only["kinds"]) kind_filter.insert(k.get<std::string>()); }
		if (only.contains("key_prefix")) key_prefix = only["key_prefix"].get<std::string>();
	}
	struct DryDone { json report; };
	json report;
	try {
		report = run_atomic([&]() -> json {
			auto entries = session_entries(*this);
			std::map<std::string, std::string> id_of_key;
			for (auto const& e : entries) id_of_key[e.key] = e.id;
			json applied = json::array(), conflicts = json::array(), skipped = json::array();
			auto conflict = [&](size_t i, const json& op, const std::string& reason) {
				conflicts.push_back({{"index", i}, {"op", op.value("op", "")}, {"key", op.value("key", op.value("name", ""))}, {"reason", reason}});
				if (on_conflict == "abort") throw OfflineError("changeset_conflict", "konflikt zestawu zmian; nic nie zastosowano", {{"conflict", conflicts.back()}});
			};
			auto selected = [&](size_t i, const json& op) {
				std::string kind = op.value("op", "");
				std::string key = op.value("key", op.value("name", ""));
				return !((has_idx && !index_filter.count(i)) || (has_kind && !kind_filter.count(kind)) || (!key_prefix.empty() && key.rfind(key_prefix, 0) != 0));
			};
			// ZB-06: usuwane waypointy są porównywane z bazą przed pierwszą operacją, bo ich edge_remove stoją w zestawie
			// wcześniej niż wp_remove. Punkt w konflikcie zachowuje też swoje krawędzie (także w trybie skip).
			std::map<std::string, std::string> wp_blocked;
			{
				std::map<std::string, const json*> removals;
				for (size_t i = 0; i < cs["ops"].size(); ++i) {
					auto const& op = cs["ops"][i];
					if (op.value("op", "") == "wp_remove" && selected(i, op)) removals[op.value("name", "")] = &op;
				}
				if (!removals.empty()) {
					json net {{"nodes", json::array()}, {"edges", json::array()}};
					if (world_->way_net) net = waynet_export();
					std::map<std::string, size_t> count;
					std::map<std::string, json> node_of;
					std::map<std::string, std::set<std::string>> neighbours;
					for (auto const& n : net["nodes"]) {
						auto name = n["name"].get<std::string>();
						++count[name];
						node_of[name] = n;
					}
					for (auto const& e : net["edges"]) {
						auto x = e["a"].get<std::string>(), y = e["b"].get<std::string>();
						neighbours[x].insert(y);
						neighbours[y].insert(x);
					}
					for (auto const& [name, op] : removals) {
						const json old = op->value("old", json(nullptr));
						std::string reason;
						if (!old.is_object() || !old.contains("node") || !old["node"].is_object() || !old.contains("edges") || !old["edges"].is_array()) {
							reason = "operacja nie zawiera bazowego stanu waypointu; utwórz zestaw ponownie";
						} else if (count[name] == 0) {
							reason = "waypoint nie istnieje w świecie docelowym";
						} else if (count[name] > 1) {
							reason = "nazwa waypointu nie jest jednoznaczna w świecie docelowym";
						} else if (!near_equal(node_of[name], old["node"], 1e-3)) {
							reason = "waypoint zmieniony względem bazy; nie usunięto: " + node_of[name].dump().substr(0, 160);
						} else {
							std::set<std::string> base_edges;
							for (auto const& x : old["edges"]) base_edges.insert(x.get<std::string>());
							if (base_edges != neighbours[name]) reason = "połączenia waypointu różnią się od bazowych; nie usunięto";
						}
						if (!reason.empty()) wp_blocked[name] = reason;
					}
					// Usunięcie sąsiada usunęłoby krawędź punktu w konflikcie, więc sąsiad też zostaje.
					for (bool changed = !wp_blocked.empty(); changed;) {
						changed = false;
						for (auto const& [name, op] : removals) {
							(void)op;
							if (wp_blocked.count(name)) continue;
							for (auto const& other : neighbours[name]) {
								if (!wp_blocked.count(other)) continue;
								wp_blocked[name] = "waypoint jest połączony z punktem w konflikcie (" + other + "); nie usunięto";
								changed = true;
								break;
							}
						}
					}
				}
			}
			for (size_t i = 0; i < cs["ops"].size(); ++i) {
				auto const& op = cs["ops"][i];
				std::string kind = op.value("op", "");
				std::string key = op.value("key", op.value("name", ""));
				if (!selected(i, op)) {
					skipped.push_back(i);
					continue;
				}
				try {
					if (kind == "add") {
						for (auto const* field : {"type", "name", "position"}) {
							if (!op.contains(field)) throw OfflineError("invalid_changeset", std::string("operacja add bez pola ") + field);
						}
						if (id_of_key.count(key)) { conflict(i, op, "obiekt o tym kluczu już istnieje"); continue; }
						std::optional<std::string> parent;
						if (op.contains("parent") && op["parent"].is_string()) {  // operator[] na stałym obiekcie bez tego klucza to niezdefiniowane zachowanie
							auto it = id_of_key.find(op["parent"].get<std::string>());
							if (it == id_of_key.end()) { conflict(i, op, "brak rodzica w świecie docelowym"); continue; }
							parent = it->second;
						}
						std::optional<std::array<float, 9>> rot;
						if (op.contains("rotation") && op["rotation"].is_array() && op["rotation"].size() == 9) {
							std::array<float, 9> r {};
							for (size_t k = 0; k < 9; ++k) r[k] = op["rotation"][k].get<float>();
							rot = r;
						}
						// Właściwości, które add_object nie przyjmie jako argument (np. tylko do odczytu), są pomijane.
						json props = op.value("properties", json::object());
						auto res = add_object(op["type"].get<std::string>(), op["name"].get<std::string>(), {op["position"][0].get<float>(), op["position"][1].get<float>(), op["position"][2].get<float>()},
						                      rot, op.contains("visual") && op["visual"].is_string() ? std::optional<std::string>(op["visual"].get<std::string>()) : std::nullopt, parent, json::object());
						auto nid = res["id"].get<std::string>();
						json prop_errors = json::array();
						for (auto const& [pn, pv] : props.items()) {
							try { set_property(nid, pn, pv); } catch (OfflineError const& e) { prop_errors.push_back({{"property", pn}, {"error", e.code()}}); }
						}
						const json extra_fields = op.value("fields", json::object());
						for (auto const& [fn, fv] : extra_fields.items()) {
							try { set_property(nid, fn, fv); } catch (OfflineError const& e) { prop_errors.push_back({{"property", fn}, {"error", e.code()}}); }
						}
						// ZB-06: każda właściwość, której nie udało się ustawić, jest konfliktem (nie znika po cichu).
							for (auto const& pe : prop_errors) conflict(i, op, "właściwość nie została ustawiona: " + pe.dump().substr(0, 120));
							id_of_key[key] = nid;
						applied.push_back({{"index", i}, {"op", kind}, {"key", key}, {"id", nid}, {"property_errors", prop_errors}});
					} else if (kind == "remove") {
						auto it = id_of_key.find(key);
						if (it == id_of_key.end()) { conflict(i, op, "obiekt nie istnieje w świecie docelowym"); continue; }
						// ZB-06: usunięcie wymaga, by obiekt nadal miał bazową pozycję i wizualizację (nie tylko istniał pod kluczem).
						if (op.contains("old") && op["old"].is_object()) {
							auto cur = get_object(it->second);
							if (!near_equal(cur.value("position", json(nullptr)), op["old"].value("position", json(nullptr)), 1e-3) ||
							    !near_equal(cur.value("visual", json(nullptr)), op["old"].value("visual", json(nullptr)), 0)) {
								conflict(i, op, "obiekt zmieniony względem bazy; nie usunięto");
								continue;
							}
						}
						remove_object(it->second, false);
						id_of_key.erase(it);
						applied.push_back({{"index", i}, {"op", kind}, {"key", key}});
					} else if (kind == "set") {
						auto it = id_of_key.find(key);
						if (it == id_of_key.end()) { conflict(i, op, "obiekt nie istnieje w świecie docelowym"); continue; }
						auto cur = get_object(it->second);
						std::string f = op["field"].get<std::string>();
						json cur_v = cur.contains(f) ? cur[f] : (cur["properties"].contains(f) ? cur["properties"][f] : json(nullptr));
						if (!near_equal(cur_v, op["old"], 1e-3)) {
							if (near_equal(cur_v, op["new"], 1e-3)) { skipped.push_back(i); continue; } // już ma docelową wartość
							conflict(i, op, "bieżąca wartość różni się od bazowej: " + cur_v.dump().substr(0, 80));
							continue;
						}
						if (op["new"].is_null()) { conflict(i, op, "ustawienie wartości null nie jest obsługiwane"); continue; }
						set_property(it->second, f, op["new"]);
						applied.push_back({{"index", i}, {"op", kind}, {"key", key}, {"field", f}});
					} else if (kind == "reparent") {
						auto it = id_of_key.find(key);
						if (it == id_of_key.end()) { conflict(i, op, "obiekt nie istnieje w świecie docelowym"); continue; }
						std::optional<std::string> np;
						if (op["new"].is_string()) {
							auto pit = id_of_key.find(op["new"].get<std::string>());
							if (pit == id_of_key.end()) { conflict(i, op, "brak nowego rodzica"); continue; }
							np = pit->second;
						}
						// ZB-06: przenoszenie wymaga, by bieżący rodzic był tym z bazy (null = brak rodzica).
							{
								auto cur = get_object(it->second);
								json cur_pk = nullptr;
								if (cur["parent_id"].is_string()) {
									for (auto const& [k, v] : id_of_key) {
										if (v == cur["parent_id"].get<std::string>()) cur_pk = k;
									}
								}
								if (!near_equal(cur_pk, op.value("old", json(nullptr)), 0)) {
									conflict(i, op, "rodzic różni się od bazowego");
									continue;
								}
							}
							reparent_object(it->second, np);
						applied.push_back({{"index", i}, {"op", kind}, {"key", key}});
					} else if (kind == "wp_add") {
						add_waypoint(op["name"].get<std::string>(), {op["position"][0].get<float>(), op["position"][1].get<float>(), op["position"][2].get<float>()},
						             {op["direction"][0].get<float>(), op["direction"][1].get<float>(), op["direction"][2].get<float>()}, op.value("in_main_list", true));
						// ZB-07: pola inne niż pozycja i kierunek też trafiają do węzła (zgodnie z eksportem).
						if (op.value("water_depth", 0) != 0) set_waypoint(op["name"].get<std::string>(), "water_depth", op["water_depth"]);
						if (op.value("under_water", false)) set_waypoint(op["name"].get<std::string>(), "under_water", true);
						applied.push_back({{"index", i}, {"op", kind}, {"key", key}});
					} else if (kind == "wp_remove") {
						if (auto blocked = wp_blocked.find(op["name"].get<std::string>()); blocked != wp_blocked.end()) {
							conflict(i, op, blocked->second);
							continue;
						}
						remove_waypoint(op["name"].get<std::string>(), true);
						applied.push_back({{"index", i}, {"op", kind}, {"key", key}});
					} else if (kind == "wp_set") {
						// ZB-06: zmiana waypointu wymaga zgodnej wartości bazowej (jak set dla obiektów).
							{
								const std::string wname = op["name"].get<std::string>();
								const std::string wfield = op["field"].get<std::string>();
								const auto wn = waynet_export();
								json cur_w = nullptr;
								bool found = false;
								for (auto const& n : wn["nodes"]) {
									if (n["name"] == wname) {
										cur_w = n.value(wfield, json(nullptr));
										found = true;
										break;
									}
								}
								if (!found) {
									conflict(i, op, "waypoint nie istnieje w świecie docelowym");
									continue;
								}
								if (!near_equal(cur_w, op.value("old", json(nullptr)), 1e-3)) {
									if (near_equal(cur_w, op.value("new", json(nullptr)), 1e-3)) { skipped.push_back(i); continue; }
									conflict(i, op, "bieżąca wartość waypointu różni się od bazowej: " + cur_w.dump().substr(0, 80));
									continue;
								}
								set_waypoint(wname, wfield, op["new"]);
							}
						applied.push_back({{"index", i}, {"op", kind}, {"key", key}});
					} else if (kind == "edge_add") {
						connect_waypoints(op["a"].get<std::string>(), op["b"].get<std::string>());
						applied.push_back({{"index", i}, {"op", kind}, {"key", op["a"].get<std::string>() + "-" + op["b"].get<std::string>()}});
					} else if (kind == "edge_remove") {
						auto blocked = wp_blocked.find(op["a"].get<std::string>());
						if (blocked == wp_blocked.end()) blocked = wp_blocked.find(op["b"].get<std::string>());
						if (blocked != wp_blocked.end()) {
							conflict(i, op, "krawędź zachowana, " + blocked->first + ": " + blocked->second);
							continue;
						}
						disconnect_waypoints(op["a"].get<std::string>(), op["b"].get<std::string>());
						applied.push_back({{"index", i}, {"op", kind}, {"key", op["a"].get<std::string>() + "-" + op["b"].get<std::string>()}});
					} else {
						conflict(i, op, "nieznany rodzaj operacji");
					}
				} catch (OfflineError const& e) {
					if (std::string(e.code()) == "changeset_conflict") throw;
					conflict(i, op, std::string(e.code()) + ": " + e.what());
				}
			}
			json r {{"applied", applied}, {"conflicts", conflicts}, {"skipped", skipped}, {"applied_count", applied.size()}, {"conflict_count", conflicts.size()}, {"dry_run", dry_run}};
			if (dry_run) throw DryDone {r};
			return r;
		});
	} catch (DryDone& d) {
		return d.report;
	}
	return report;
}

} // namespace zenbridge::offline
