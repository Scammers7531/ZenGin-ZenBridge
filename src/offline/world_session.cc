#include "offline/world_session.hh"

#include "offline/class_properties.hh"
#include "offline/fingerprint.hh"
#include "offline/process.hh"
#include "offline/vob_types.hh"

#include <zenkit/Archive.hh>
#include <zenkit/Material.hh>
#include <zenkit/Stream.hh>
#include <zenkit/world/WayNet.hh>

#include <algorithm>
#include <cctype>
#include <cmath>
#include <fstream>
#include <set>
#include <sstream>
#include <system_error>

namespace zenbridge::offline {

using json = nlohmann::json;
using zenkit::VirtualObject;

namespace {

constexpr float kMaxCoordinate = 1.0e7f;
constexpr float kOrthoTolerance = 1.0e-3f;

const char* game_name(zenkit::GameVersion v) {
	switch (v) {
	case zenkit::GameVersion::GOTHIC_1: return "gothic1";
	case zenkit::GameVersion::GOTHIC_2: return "gothic2";
	default: return "unknown";
	}
}

json vec_json(const zenkit::Vec3& v) {
	return json::array({v.x, v.y, v.z});
}

// Macierz w porządku wierszowym: element (i, j) = columns[j][i].
json rotation_json(const zenkit::Mat3& m) {
	json out = json::array();
	for (int i = 0; i < 3; ++i) {
		for (int j = 0; j < 3; ++j) {
			out.push_back(m.columns[j][static_cast<unsigned>(i)]);
		}
	}
	return out;
}

std::string format_key(const zenkit::VirtualObject& obj) {
	std::ostringstream os;
	os.precision(3);
	os << std::fixed << vob_type_name(vob_type_of(obj)) << '|' << obj.vob_name << '|' << obj.position.x << ','
	   << obj.position.y << ',' << obj.position.z;
	return os.str();
}

size_t count_vobs(const std::vector<std::shared_ptr<VirtualObject>>& roots) {
	size_t n = 0;
	std::function<void(const VirtualObject&)> rec = [&](const VirtualObject& o) {
		++n;
		for (auto const& c : o.children) {
			if (c) rec(*c);
		}
	};
	for (auto const& r : roots) {
		if (r) rec(*r);
	}
	return n;
}

json creatable_types() {
	json out = json::array();
	for (int i = 0; i <= 43; ++i) {
		auto t = static_cast<zenkit::VirtualObjectType>(i);
		if (vob_type_is_creatable(t)) out.push_back(std::string(vob_type_name(t)));
	}
	return out;
}

std::string checked_name(const json& value, const char* field) {
	if (!value.is_string()) {
		throw OfflineError("invalid_params", std::string(field) + " musi być tekstem");
	}
	auto name = value.get<std::string>();
	if (name.size() > 255) {
		throw OfflineError("invalid_params", std::string(field) + " jest zbyt długi (maks. 255 bajtów)");
	}
	for (unsigned char c : name) {
		if (c < 0x20 || c == 0x7f) {
			throw OfflineError("invalid_params", std::string(field) + " zawiera znaki sterujące");
		}
	}
	return name;
}

void require_finite(const zenkit::Vec3& v, const char* what) {
	for (float f : {v.x, v.y, v.z}) {
		if (!std::isfinite(f) || std::fabs(f) > kMaxCoordinate) {
			throw OfflineError("invalid_params", std::string(what) + ": współrzędna poza zakresem lub nieskończona");
		}
	}
}

zenkit::Vec3 to_vec3(const std::array<float, 3>& a) {
	return zenkit::Vec3(a[0], a[1], a[2]);
}

zenkit::Mat3 to_mat3(const std::array<float, 9>& a) {
	zenkit::Mat3 m {};
	for (int i = 0; i < 3; ++i) {
		for (int j = 0; j < 3; ++j) {
			m.columns[j][static_cast<unsigned>(i)] = a[static_cast<size_t>(i * 3 + j)];
		}
	}
	return m;
}

void validate_rotation(const zenkit::Mat3& m) {
	// Sprawdza R^T R = I oraz det(R) = +1 (obrót właściwy, bez odbicia).
	for (int a = 0; a < 3; ++a) {
		for (int b = 0; b < 3; ++b) {
			float dot = 0;
			for (unsigned k = 0; k < 3; ++k) {
				dot += m.columns[a][k] * m.columns[b][k];
			}
			float expected = a == b ? 1.0f : 0.0f;
			if (!std::isfinite(dot) || std::fabs(dot - expected) > kOrthoTolerance) {
				throw OfflineError("invalid_rotation", "macierz obrotu nie jest ortonormalna");
			}
		}
	}
	const auto& c0 = m.columns[0];
	const auto& c1 = m.columns[1];
	const auto& c2 = m.columns[2];
	float det = c0.x * (c1.y * c2.z - c1.z * c2.y) - c1.x * (c0.y * c2.z - c0.z * c2.y) +
	            c2.x * (c0.y * c1.z - c0.z * c1.y);
	if (std::fabs(det - 1.0f) > kOrthoTolerance) {
		throw OfflineError("invalid_rotation", "macierz obrotu musi mieć wyznacznik +1");
	}
}

std::array<float, 3> array3(const json& j) {
	return {j[0].get<float>(), j[1].get<float>(), j[2].get<float>()};
}

} // namespace

json ChangeRecord::to_json() const {
	return json {{"operation", operation}, {"target", target}, {"field", field}, {"before", before}, {"after", after}};
}

// ---------------------------------------------------------------------------
// Otwieranie i indeksowanie
// ---------------------------------------------------------------------------

std::unique_ptr<zenkit::World> WorldSession::load_world(const std::filesystem::path& path,
                                                      zenkit::GameVersion& version) {
	std::error_code ec;
	if (!std::filesystem::is_regular_file(path, ec)) {
		throw OfflineError("file_not_found", "brak pliku świata", {{"path", path.string()}});
	}
	try {
		auto reader = zenkit::Read::from(path);
		auto world = std::make_unique<zenkit::World>();
		version = world->load(reader.get());
		return world;
	} catch (OfflineError&) {
		throw;
	} catch (std::exception const& e) {
		throw OfflineError("world_parse_failed", std::string("nie udało się odczytać świata: ") + e.what(),
		                   {{"path", path.string()}});
	}
}

std::unique_ptr<WorldSession> WorldSession::open(std::string session_id, const std::filesystem::path& path) {
	std::unique_ptr<WorldSession> s(new WorldSession());
	s->id_ = std::move(session_id);
	s->source_ = path;
	s->world_ = load_world(path, s->version_);
	s->assign_ids_from_scratch();
	return s;
}

void WorldSession::visit(
    const std::function<void(const VirtualObject&, const VirtualObject*, int)>& fn) const {
	std::function<void(const VirtualObject&, const VirtualObject*, int)> rec =
	    [&](const VirtualObject& o, const VirtualObject* parent, int depth) {
		    fn(o, parent, depth);
		    for (auto const& c : o.children) {
			    if (c) rec(*c, &o, depth + 1);
		    }
	    };
	for (auto const& r : world_->world_vobs) {
		if (r) rec(*r, nullptr, 0);
	}
}

std::string WorldSession::allocate_id() {
	return "vob:" + std::to_string(next_id_++);
}

void WorldSession::assign_ids_from_scratch() {
	id_of_.clear();
	retained_.clear();
	by_id_.clear();
	parent_of_.clear();
	next_id_ = 1;
	reindex();
}

void WorldSession::reindex() {
	by_id_.clear();
	parent_of_.clear();
	std::function<void(const std::shared_ptr<VirtualObject>&, const VirtualObject*)> rec =
	    [&](const std::shared_ptr<VirtualObject>& obj, const VirtualObject* parent) {
		    if (!obj) return;
		    if (id_of_.find(obj.get()) == id_of_.end()) {
			    id_of_[obj.get()] = allocate_id();
			    retained_.push_back(obj);
		    }
		    by_id_[id_of_[obj.get()]] = obj;
		    parent_of_[obj.get()] = parent;
		    for (auto const& c : obj->children) {
			    rec(c, obj.get());
		    }
	    };
	for (auto const& r : world_->world_vobs) {
		rec(r, nullptr);
	}
}

std::string WorldSession::id_of(const VirtualObject* obj) const {
	auto it = id_of_.find(obj);
	return it == id_of_.end() ? std::string() : it->second;
}

std::shared_ptr<VirtualObject> WorldSession::shared_object(const std::string& id) const {
	auto it = by_id_.find(id);
	if (it == by_id_.end()) {
		throw OfflineError("unknown_object", "nieznany identyfikator obiektu", {{"id", id}});
	}
	return it->second;
}

const VirtualObject& WorldSession::object(const std::string& id) const {
	return *shared_object(id);
}

void WorldSession::require_edit(const char* operation) const {
	if (!edit_active_) {
		throw OfflineError("no_edit_session",
		                   std::string("operacja wymaga aktywnej sesji edycji: ") + operation,
		                   {{"hint", "wywołaj begin_edit"}});
	}
}

void WorldSession::record(ChangeRecord change) {
	changes_.push_back(std::move(change));
}

json WorldSession::vob_json(const VirtualObject& obj, bool detailed) const {
	const VirtualObject* parent = nullptr;
	if (auto it = parent_of_.find(&obj); it != parent_of_.end()) parent = it->second;
	json out = {
	    {"id", id_of(&obj)},
	    {"name", obj.vob_name},
	    {"type", std::string(vob_type_name(vob_type_of(obj)))},
	    {"visual", (obj.visual && !obj.visual->name.empty()) ? json(obj.visual->name) : json(nullptr)},
	    {"position", vec_json(obj.position)},
	    {"show_visual", obj.show_visual},
	    {"children_count", obj.children.size()},
	    {"parent_id", parent ? json(id_of(parent)) : json(nullptr)},
	};
	if (detailed) {
		out["rotation"] = rotation_json(obj.rotation);
		out["cd_static"] = obj.cd_static;
		out["cd_dynamic"] = obj.cd_dynamic;
		out["vob_static"] = obj.vob_static;
		out["preset_name"] = obj.preset_name;
	}
	return out;
}

// ---------------------------------------------------------------------------
// Zapytania
// ---------------------------------------------------------------------------

json WorldSession::summary() const {
	size_t vobs = 0;
	visit([&](const VirtualObject&, const VirtualObject*, int) { ++vobs; });
	size_t points = world_->way_net ? world_->way_net->points.size() : 0;
	size_t edges = world_->way_net ? world_->way_net->edges.size() : 0;
	return json {
	    {"session", id_},
	    {"source", source_.string()},
	    {"game", game_name(version_)},
	    {"root_count", world_->world_vobs.size()},
	    {"vob_count", vobs},
	    {"waypoints", points},
	    {"waynet_edges", edges},
	    {"materials", world_->world_mesh.materials.size()},
	    {"in_edit", edit_active_},
	    {"pending_changes", changes_.size()},
	};
}

json WorldSession::find_vobs(std::optional<std::string> name_contains,
                             std::optional<std::string> type,
                             std::optional<std::string> visual_contains,
                             size_t limit) const {
	auto lower = [](std::string s) {
		for (auto& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
		return s;
	};
	std::optional<std::string> needle = name_contains ? std::optional(lower(*name_contains)) : std::nullopt;
	std::optional<std::string> vneedle = visual_contains ? std::optional(lower(*visual_contains)) : std::nullopt;
	if (type && !vob_type_from_name(*type)) {
		throw OfflineError("invalid_params", "nieznany typ VOb", {{"type", *type}});
	}

	json matches = json::array();
	size_t total = 0;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (needle && lower(o.vob_name).find(*needle) == std::string::npos) return;
		if (type && vob_type_name(vob_type_of(o)) != *type) return;
		if (vneedle && (!o.visual || lower(o.visual->name).find(*vneedle) == std::string::npos)) return;
		++total;
		if (matches.size() < limit) matches.push_back(vob_json(o, false));
	});
	return json {{"total_matches", total}, {"returned", matches.size()}, {"objects", matches}};
}

json WorldSession::hierarchy(std::optional<std::string> root_id, int max_depth) const {
	std::function<json(const VirtualObject&, int)> node = [&](const VirtualObject& o, int depth) {
		json n = vob_json(o, false);
		json kids = json::array();
		if (max_depth < 0 || depth < max_depth) {
			for (auto const& c : o.children) {
				if (c) kids.push_back(node(*c, depth + 1));
			}
		}
		n["children"] = kids;
		return n;
	};
	json roots = json::array();
	if (root_id) {
		roots.push_back(node(object(*root_id), 0));
	} else {
		for (auto const& r : world_->world_vobs) {
			if (r) roots.push_back(node(*r, 0));
		}
	}
	return json {{"max_depth", max_depth}, {"roots", roots}};
}

json WorldSession::get_object(const std::string& id) const {
	const auto& o = object(id);
	auto out = vob_json(o, true);
	if (o.visual) {
		out["visual_type"] = static_cast<int>(o.visual->type);
	}
	json props = json::object();
	for (auto const* p : class_properties_for(o)) props[p->name] = p->get(o);
	out["properties"] = props;
	out["has_ai"] = o.ai != nullptr;
	out["has_event_manager"] = o.event_manager != nullptr;
	return out;
}

json WorldSession::waynet_summary() const {
	const auto* wn = world_->way_net.get();
	size_t main_list = 0, fp_named = 0, wp_named = 0, isolated = 0;
	if (wn) {
		for (auto const& p : wn->points) {
			if (!p) continue;
			if (p->free_point) ++main_list;
			if (p->name.rfind("FP_", 0) == 0) ++fp_named;
			if (p->name.rfind("WP_", 0) == 0) ++wp_named;
			bool connected = false;
			for (auto const& e : wn->edges) {
				if (e.first == p || e.second == p) {
					connected = true;
					break;
				}
			}
			if (!connected) ++isolated;
		}
	}
	return json {
	    {"present", wn != nullptr},
	    {"waypoints", wn ? wn->points.size() : 0},
	    {"edges", wn ? wn->edges.size() : 0},
	    // Punkty z listy głównej pliku (numWaypoints). ZenKit nazywa je free_point, ale to NIE potwierdza,
	    // że są to freepointy Gothica (patrz freepoint_report).
	    {"main_list_points", main_list},
	    {"fp_named_waypoints", fp_named},
	    {"wp_named_waypoints", wp_named},
	    {"isolated_waypoints", isolated},
	};
}

json WorldSession::list_waypoints(bool main_list_only, size_t limit) const {
	json items = json::array();
	size_t total = 0;
	const auto* wn = world_->way_net.get();
	if (wn) {
		for (size_t i = 0; i < wn->points.size(); ++i) {
			const auto& p = wn->points[i];
			if (!p) continue;
			if (main_list_only && !p->free_point) continue;
			++total;
			if (items.size() >= limit) continue;
			size_t degree = 0;
			for (auto const& e : wn->edges) {
				if (e.first == p || e.second == p) ++degree;
			}
			items.push_back({
			    {"id", p->name},
			    {"name", p->name},
			    {"position", vec_json(p->position)},
			    {"direction", vec_json(p->direction)},
			    {"water_depth", p->water_depth},
			    {"under_water", p->under_water},
			    {"in_main_list", p->free_point},
			    {"edges", degree},
			});
		}
	}
	return json {{"total", total}, {"returned", items.size()}, {"items", items}};
}

json WorldSession::list_freepoints(size_t limit) const {
	json items = json::array();
	size_t total = 0;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (vob_type_of(o) != zenkit::VirtualObjectType::zCVobSpot) return;
		++total;
		if (items.size() >= limit) return;
		auto j = vob_json(o, false);
		j["fp_named"] = o.vob_name.rfind("FP_", 0) == 0;
		items.push_back(j);
	});
	return json {{"total", total}, {"returned", items.size()}, {"items", items},
	             {"definition", "VOby zCVobSpot (w Gothicu freepointy FP_*); zgodnie z dokumentacją ZenKit zCVobSpot jest odpowiednikiem freepointu"}};
}

json WorldSession::freepoint_report() const {
	size_t spots = 0, spots_fp = 0;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (vob_type_of(o) == zenkit::VirtualObjectType::zCVobSpot) {
			++spots;
			if (o.vob_name.rfind("FP_", 0) == 0) ++spots_fp;
		}
	});
	auto wn = waynet_summary();
	size_t wp_fp = wn["fp_named_waypoints"].get<size_t>();
	std::string verdict = "nierozstrzygnięte (brak danych FP_ w tym świecie)";
	if (spots_fp > 0 && wp_fp == 0) {
		verdict = "freepointy FP_* są VObami zCVobSpot; punkty WayNet to waypointy (zgodne z dokumentacją ZenKit)";
	} else if (wp_fp > 0 && spots_fp == 0) {
		verdict = "nazwy FP_* występują w WayNecie, nie w zCVobSpot; interpretacja wymaga ręcznej weryfikacji";
	} else if (wp_fp > 0 && spots_fp > 0) {
		verdict = "nazwy FP_* występują zarówno w zCVobSpot, jak i w WayNecie; interpretacja wymaga ręcznej weryfikacji";
	}
	return json {
	    {"vob_spots", spots},
	    {"vob_spots_fp_named", spots_fp},
	    {"waypoints", wn["waypoints"]},
	    {"waypoints_fp_named", wp_fp},
	    {"waypoints_wp_named", wn["wp_named_waypoints"]},
	    {"main_list_points", wn["main_list_points"]},
	    {"verdict", verdict},
	    {"status", "hipoteza: potwierdzenie wymaga prawdziwych światów (uruchom na kopii świata z gry)"},
	};
}

json WorldSession::list_properties(const std::string& id) const {
	const auto& o = object(id);
	json items = json::array();
	for (auto const* p : class_properties_for(o)) {
		items.push_back({{"name", p->name}, {"type", prop_kind_name(p->kind)}, {"class", p->owner_class},
		                 {"value", p->get(o)}});
	}
	return json {{"id", id}, {"type", std::string(vob_type_name(vob_type_of(o)))}, {"properties", items}};
}

json WorldSession::materials() const {
	json items = json::array();
	for (size_t i = 0; i < world_->world_mesh.materials.size(); ++i) {
		const auto& m = world_->world_mesh.materials[i];
		items.push_back({
		    {"index", i},
		    {"name", m.name},
		    {"texture", m.texture},
		    {"disable_collision", m.disable_collision},
		    {"disable_lightmap", m.disable_lightmap},
		    {"group", static_cast<int>(m.group)},
		});
	}
	return json {{"count", items.size()}, {"items", items}};
}

json WorldSession::geometry_summary() const {
	const auto& mesh = world_->world_mesh;
	json bbox = nullptr;
	if (!mesh.vertices.empty()) {
		zenkit::Vec3 lo = mesh.vertices.front();
		zenkit::Vec3 hi = lo;
		for (const auto& v : mesh.vertices) {
			lo = {std::min(lo.x, v.x), std::min(lo.y, v.y), std::min(lo.z, v.z)};
			hi = {std::max(hi.x, v.x), std::max(hi.y, v.y), std::max(hi.z, v.z)};
		}
		bbox = {{"min", vec_json(lo)}, {"max", vec_json(hi)}};
	}
	return json {
	    {"vertices", mesh.vertices.size()},
	    {"polygons", mesh.geometry.size()},
	    {"features", mesh.features.size()},
	    {"lightmaps", mesh.lightmaps.size()},
	    {"materials", mesh.materials.size()},
	    {"bounding_box", bbox},
	};
}

json WorldSession::validate() const {
	json issues = json::array();
	auto add = [&](const char* severity, const std::string& id, const std::string& msg) {
		issues.push_back({{"severity", severity}, {"id", id}, {"message", msg}});
	};
	std::set<std::string> seen;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		std::string id = id_of(&o);
		if (!seen.insert(id).second) add("error", id, "zduplikowany identyfikator");
		if (!by_id_.count(id)) add("error", id, "obiekt nie jest zindeksowany");
		for (float f : {o.position.x, o.position.y, o.position.z}) {
			if (!std::isfinite(f) || std::fabs(f) > kMaxCoordinate) {
				add("error", id, "pozycja poza zakresem lub nieskończona");
				break;
			}
		}
		try {
			validate_rotation(o.rotation);
		} catch (OfflineError const&) {
			add("error", id, "macierz obrotu nie jest poprawnym obrotem");
		}
		if (o.vob_name.empty()) add("warning", id, "pusta nazwa obiektu");
	});
	if (const auto* wn = world_->way_net.get()) {
		std::set<std::string> names;
		std::set<const zenkit::WayPoint*> known;
		for (auto const& p : wn->points) {
			if (!p) {
				add("error", "waynet", "pusty wskaźnik punktu");
				continue;
			}
			known.insert(p.get());
			if (p->name.empty()) add("error", "wp:?", "waypoint bez nazwy");
			else if (!names.insert(p->name).second) add("error", "wp:" + p->name, "zduplikowana nazwa waypointu");
			for (float f : {p->position.x, p->position.y, p->position.z}) {
				if (!std::isfinite(f) || std::fabs(f) > kMaxCoordinate) {
					add("error", "wp:" + p->name, "pozycja poza zakresem lub nieskończona");
					break;
				}
			}
		}
		std::set<std::pair<const zenkit::WayPoint*, const zenkit::WayPoint*>> seen;
		for (auto const& e : wn->edges) {
			if (!e.first || !e.second || !known.count(e.first.get()) || !known.count(e.second.get())) {
				add("error", "waynet", "krawędź wskazuje punkt spoza listy punktów");
				continue;
			}
			if (e.first == e.second) add("error", "wp:" + e.first->name, "krawędź łączy punkt z samym sobą");
			const zenkit::WayPoint* lo = e.first.get();
			const zenkit::WayPoint* hi = e.second.get();
			if (std::less<const zenkit::WayPoint*> {}(hi, lo)) std::swap(lo, hi);
			if (!seen.insert({lo, hi}).second) {
				add("warning", "wp:" + e.first->name, "zduplikowana krawędź do " + e.second->name);
			}
		}
	}
	bool ok = true;
	for (auto const& i : issues) {
		if (i["severity"] == "error") ok = false;
	}
	return json {{"ok", ok}, {"checked_objects", seen.size()}, {"issues", issues}};
}

// ---------------------------------------------------------------------------
// Sesja edycji
// ---------------------------------------------------------------------------

json WorldSession::begin_edit() {
	if (edit_active_) {
		throw OfflineError("edit_already_active", "sesja edycji jest już aktywna");
	}
	edit_active_ = true;
	changes_.clear();
	undo_.clear();
	return json {{"session", id_}, {"in_edit", true}};
}

json WorldSession::commit_edit() {
	require_edit("commit_edit");
	json report = json::array();
	for (auto const& c : changes_) report.push_back(c.to_json());
	size_t count = changes_.size();
	edit_active_ = false;
	changes_.clear();
	undo_.clear();
	return json {{"committed", true}, {"change_count", count}, {"changes", report}, {"validation", validate()}};
}

json WorldSession::rollback_edit() {
	require_edit("rollback_edit");
	size_t discarded = changes_.size();
	// Cofamy tylko operacje bieżącej sesji (od ostatniej), więc wcześniej zatwierdzone zmiany zostają.
	for (auto it = undo_.rbegin(); it != undo_.rend(); ++it) {
		(*it)();
		reindex();
	}
	undo_.clear();
	edit_active_ = false;
	changes_.clear();
	return json {{"rolled_back", true}, {"discarded_changes", discarded}};
}

json WorldSession::changes() const {
	json report = json::array();
	for (auto const& c : changes_) report.push_back(c.to_json());
	return json {{"in_edit", edit_active_}, {"changes", report}};
}

// ---------------------------------------------------------------------------
// Operacje edycji
// ---------------------------------------------------------------------------

WorldSession::Slot WorldSession::detach(const std::shared_ptr<VirtualObject>& obj) {
	Slot slot;
	const VirtualObject* parent = nullptr;
	if (auto it = parent_of_.find(obj.get()); it != parent_of_.end()) parent = it->second;
	auto& list = parent ? by_id_.at(id_of(parent))->children : world_->world_vobs;
	if (parent) slot.parent = by_id_.at(id_of(parent));
	auto pos = std::find_if(list.begin(), list.end(),
	                        [&](const std::shared_ptr<VirtualObject>& c) { return c.get() == obj.get(); });
	slot.index = static_cast<size_t>(pos - list.begin());
	if (pos != list.end()) list.erase(pos);
	return slot;
}

void WorldSession::attach(const std::shared_ptr<VirtualObject>& obj, const Slot& slot) {
	auto& list = slot.parent ? slot.parent->children : world_->world_vobs;
	auto index = std::min(slot.index, list.size());
	list.insert(list.begin() + static_cast<std::ptrdiff_t>(index), obj);
}

void WorldSession::push_field_undo(const std::shared_ptr<VirtualObject>& obj) {
	struct Fields {
		std::string name, preset;
		std::shared_ptr<zenkit::Visual> visual;
		std::string visual_name;
		bool show_visual, cd_static, cd_dynamic, vob_static;
		zenkit::Vec3 position;
		zenkit::Mat3 rotation;
	};
	Fields f {obj->vob_name, obj->preset_name, obj->visual, obj->visual ? obj->visual->name : std::string(),
	          obj->show_visual, obj->cd_static, obj->cd_dynamic, obj->vob_static, obj->position, obj->rotation};
	undo_.push_back([obj, f]() {
		obj->vob_name = f.name;
		obj->preset_name = f.preset;
		obj->visual = f.visual;
		if (obj->visual) obj->visual->name = f.visual_name;
		obj->show_visual = f.show_visual;
		obj->cd_static = f.cd_static;
		obj->cd_dynamic = f.cd_dynamic;
		obj->vob_static = f.vob_static;
		obj->position = f.position;
		obj->rotation = f.rotation;
	});
}

json WorldSession::set_property(const std::string& id, const std::string& field, const json& value) {
	require_edit("set_property");
	auto obj = shared_object(id);
	push_field_undo(obj);
	json before;
	if (field == "name") {
		before = obj->vob_name;
		obj->vob_name = checked_name(value, "name");
	} else if (field == "preset_name") {
		before = obj->preset_name;
		obj->preset_name = checked_name(value, "preset_name");
	} else if (field == "visual") {
		auto name = checked_name(value, "visual");
		if (name.empty()) {
			throw OfflineError("invalid_params", "visual nie może być pusty");
		}
		before = (obj->visual && !obj->visual->name.empty()) ? json(obj->visual->name) : json(nullptr);
		// Wizualizacje inne niż mesh mogą być współdzielone po duplikacji: zastępujemy je, nie edytujemy.
		if (!obj->visual || obj->visual->type != zenkit::VisualType::MESH) {
			auto v = std::make_shared<zenkit::VisualMesh>();
			v->type = zenkit::VisualType::MESH;
			obj->visual = v;
		}
		obj->visual->name = name;
	} else if (field == "show_visual" || field == "cd_static" || field == "cd_dynamic" || field == "vob_static") {
		if (!value.is_boolean()) {
			throw OfflineError("invalid_params", field + " musi być wartością logiczną");
		}
		bool v = value.get<bool>();
		bool& target = field == "show_visual" ? obj->show_visual
		             : field == "cd_static"   ? obj->cd_static
		             : field == "cd_dynamic"  ? obj->cd_dynamic
		                                      : obj->vob_static;
		before = target;
		target = v;
	} else if (field == "position") {
		if (!value.is_array() || value.size() != 3) {
			throw OfflineError("invalid_params", "position: wymagane 3 liczby");
		}
		auto p = to_vec3(array3(value));
		require_finite(p, "position");
		before = vec_json(obj->position);
		obj->position = p;
	} else if (field == "rotation") {
		if (!value.is_array() || value.size() != 9) {
			throw OfflineError("invalid_params", "rotation: wymagane 9 liczb (macierz 3x3, wierszami)");
		}
		std::array<float, 9> a {};
		for (size_t i = 0; i < 9; ++i) a[i] = value[i].get<float>();
		auto m = to_mat3(a);
		validate_rotation(m);
		before = rotation_json(obj->rotation);
		obj->rotation = m;
	} else if (const auto* prop = find_class_property(*obj, field)) {
		json old = prop->get(*obj);
		prop->set(*obj, value);
		json now = prop->get(*obj);
		undo_.push_back([obj, prop, old]() { prop->set(*obj, old); });
		record({"set_property", id, field, old, now});
		return json {{"id", id}, {"field", field}, {"before", old}, {"after", now}};
	} else {
		throw OfflineError("unknown_field", "nieobsługiwane pole", {{"field", field},
		    {"supported", json::array({"name", "preset_name", "visual", "show_visual", "cd_static", "cd_dynamic",
		                              "vob_static", "position", "rotation"})},
		    {"class_properties", [&] {
			    json names = json::array();
			    for (auto const* p : class_properties_for(*obj)) names.push_back(p->name);
			    return names;
		    }()}});
	}
	json after;
	if (field == "position") {
		after = vec_json(obj->position);
	} else if (field == "rotation") {
		after = rotation_json(obj->rotation);
	} else if (field == "visual") {
		after = obj->visual->name;
	} else if (field == "name") {
		after = obj->vob_name;
	} else if (field == "preset_name") {
		after = obj->preset_name;
	} else {
		after = value;
	}
	record({"set_property", id, field, before, after});
	return json {{"id", id}, {"field", field}, {"before", before}, {"after", after}};
}

json WorldSession::move_object(const std::string& id, const std::array<float, 3>& value, bool relative) {
	require_edit("move_object");
	auto obj = shared_object(id);
	push_field_undo(obj);
	zenkit::Vec3 before = obj->position;
	zenkit::Vec3 target = to_vec3(value);
	if (relative) {
		target = zenkit::Vec3(before.x + value[0], before.y + value[1], before.z + value[2]);
	}
	require_finite(target, "move_object");
	obj->position = target;
	record({"move_object", id, "position", vec_json(before), vec_json(target)});
	return json {{"id", id}, {"before", vec_json(before)}, {"after", vec_json(target)}};
}

json WorldSession::rotate_object(const std::string& id, const std::array<float, 3>& axis, double degrees) {
	require_edit("rotate_object");
	if (!std::isfinite(degrees) || std::fabs(degrees) > 360000.0) {
		throw OfflineError("invalid_params", "degrees: wartość poza zakresem");
	}
	double len = std::sqrt(double(axis[0]) * axis[0] + double(axis[1]) * axis[1] + double(axis[2]) * axis[2]);
	if (!(len > 1e-9)) {
		throw OfflineError("invalid_params", "oś obrotu nie może być zerowa");
	}
	double x = axis[0] / len, y = axis[1] / len, z = axis[2] / len;
	double rad = degrees * 3.14159265358979323846 / 180.0;
	double c = std::cos(rad), s = std::sin(rad), t = 1.0 - c;
	// Macierz Rodriguesa R_axis (w porządku wierszowym).
	double ra[3][3] = {
	    {t * x * x + c, t * x * y - s * z, t * x * z + s * y},
	    {t * x * y + s * z, t * y * y + c, t * y * z - s * x},
	    {t * x * z - s * y, t * y * z + s * x, t * z * z + c},
	};

	auto obj = shared_object(id);
	push_field_undo(obj);
	json before = rotation_json(obj->rotation);
	zenkit::Mat3 next {};
	for (int i = 0; i < 3; ++i) {
		for (int j = 0; j < 3; ++j) {
			double acc = 0;
			for (int k = 0; k < 3; ++k) {
				acc += ra[i][k] * static_cast<double>(obj->rotation.columns[j][static_cast<unsigned>(k)]);
			}
			next.columns[j][static_cast<unsigned>(i)] = static_cast<float>(acc);
		}
	}
	validate_rotation(next);
	obj->rotation = next;
	json after = rotation_json(next);
	record({"rotate_object", id, "rotation", before, after});
	return json {{"id", id}, {"before", before}, {"after", after}};
}

json WorldSession::add_object(const std::string& type,
                              const std::string& name,
                              const std::array<float, 3>& position,
                              const std::optional<std::array<float, 9>>& rotation,
                              const std::optional<std::string>& visual,
                              const std::optional<std::string>& parent_id,
                              const json& properties) {
	require_edit("add_object");
	auto vtype = vob_type_from_name(type);
	if (!vtype) {
		throw OfflineError("invalid_params", "nieznany typ VOb", {{"type", type}});
	}
	if (!vob_type_is_creatable(*vtype)) {
		throw OfflineError("unsupported_type", "tego typu nie można jeszcze utworzyć w interfejsie",
		                   {{"type", type}, {"creatable", creatable_types()}});
	}
	checked_name(json(name), "name");
	if (name.empty()) throw OfflineError("invalid_params", "name nie może być pusty");
	zenkit::Vec3 pos = to_vec3(position);
	require_finite(pos, "position");

	std::shared_ptr<VirtualObject> parent;
	if (parent_id) parent = shared_object(*parent_id);

	auto obj = create_vob(*vtype);
	obj->vob_name = name;
	obj->position = pos;
	if (rotation) {
		auto m = to_mat3(*rotation);
		validate_rotation(m);
		obj->rotation = m;
	}
	if (!properties.is_object()) {
		throw OfflineError("invalid_params", "properties musi być obiektem");
	}
	for (auto const& [key, value] : properties.items()) {
		const auto* prop = find_class_property(*obj, key);
		if (!prop) {
			throw OfflineError("unknown_property", "właściwość nie istnieje dla tej klasy",
			                   {{"property", key}, {"type", type}});
		}
		prop->set(*obj, value);
	}
	if (visual) {
		if (visual->empty()) throw OfflineError("invalid_params", "visual nie może być pusty");
		auto v = std::make_shared<zenkit::VisualMesh>();
		v->type = zenkit::VisualType::MESH;
		v->name = *visual;
		obj->visual = v;
		obj->show_visual = true;
	}

	if (parent) {
		parent->children.push_back(obj);
	} else {
		world_->world_vobs.push_back(obj);
	}
	std::string new_id = allocate_id();
	retained_.push_back(obj);
	id_of_[obj.get()] = new_id;
	reindex();
	undo_.push_back([this, obj]() { detach(obj); });
	json after = vob_json(*obj, true);
	record({"add_object", new_id, "", nullptr, after});
	return json {{"id", new_id}, {"object", after}};
}

json WorldSession::remove_object(const std::string& id, bool recursive) {
	require_edit("remove_object");
	auto obj = shared_object(id);
	if (!obj->children.empty() && !recursive) {
		throw OfflineError("object_has_children", "obiekt ma obiekty podrzędne; użyj recursive=true",
		                   {{"id", id}, {"children_count", obj->children.size()}});
	}
	json before = vob_json(*obj, true);
	size_t removed = 0;
	std::function<void(const VirtualObject&)> count = [&](const VirtualObject& o) {
		++removed;
		for (auto const& c : o.children) if (c) count(*c);
	};
	count(*obj);

	// Odłączenie od rodzica lub od korzeni świata; obiekt pozostaje w pamięci (retained_) do cofnięcia.
	auto slot = detach(obj);
	undo_.push_back([this, obj, slot]() { attach(obj, slot); });
	reindex();
	record({"remove_object", id, "", before, nullptr});
	return json {{"id", id}, {"removed_count", removed}};
}

std::shared_ptr<VirtualObject> WorldSession::deep_clone(const VirtualObject& src) {
	if (src.ai || src.event_manager) {
		throw OfflineError("duplicate_unsupported",
		                   "obiekt ma dane AI lub menedżera zdarzeń; duplikacja tych danych nie jest jeszcze obsługiwana",
		                   {{"name", src.vob_name}});
	}
	auto copy = clone_vob_shallow(src);
	if (!copy) {
		throw OfflineError("duplicate_unsupported", "nieznana klasa obiektu", {{"name", src.vob_name}});
	}
	copy->children.clear();
	// Wizualizacje mesh kopiujemy; pozostałe (w tym puste) są współdzielone, bo set_property
	// zastępuje wizualizacje niebędące meshem zamiast je edytować.
	if (src.visual && src.visual->type == zenkit::VisualType::MESH) {
		auto v = std::make_shared<zenkit::VisualMesh>();
		v->type = src.visual->type;
		v->name = src.visual->name;
		copy->visual = v;
	}
	for (auto const& child : src.children) {
		if (child) copy->children.push_back(deep_clone(*child));
	}
	return copy;
}

json WorldSession::duplicate_object(const std::string& id, const std::array<float, 3>& offset) {
	require_edit("duplicate_object");
	auto src = shared_object(id);
	zenkit::Vec3 off = to_vec3(offset);
	require_finite(off, "offset");

	auto clone = deep_clone(*src);
	clone->position = zenkit::Vec3(src->position.x + off.x, src->position.y + off.y, src->position.z + off.z);
	require_finite(clone->position, "duplicate position");

	const VirtualObject* parent = nullptr;
	if (auto it = parent_of_.find(src.get()); it != parent_of_.end()) parent = it->second;
	if (parent) {
		auto& siblings = const_cast<VirtualObject*>(parent)->children;
		siblings.push_back(clone);
	} else {
		world_->world_vobs.push_back(clone);
	}

	// Każdy węzeł poddrzewa dostaje nowy identyfikator.
	std::function<void(const std::shared_ptr<VirtualObject>&)> assign = [&](const std::shared_ptr<VirtualObject>& o) {
		retained_.push_back(o);
		id_of_[o.get()] = allocate_id();
		for (auto const& c : o->children) assign(c);
	};
	assign(clone);
	reindex();
	undo_.push_back([this, clone]() { detach(clone); });
	std::string new_id = id_of(clone.get());
	json after = vob_json(*clone, true);
	record({"duplicate_object", new_id, "", vob_json(*src, true), after});
	return json {{"id", new_id}, {"source_id", id}, {"object", after}};
}

// ---------------------------------------------------------------------------
// WayNet
// ---------------------------------------------------------------------------

std::shared_ptr<zenkit::WayPoint> WorldSession::find_waypoint(const std::string& name) const {
	if (world_->way_net) {
		for (auto const& p : world_->way_net->points) {
			if (p && p->name == name) return p;
		}
	}
	throw OfflineError("unknown_waypoint", "nieznany waypoint", {{"name", name}});
}

std::ptrdiff_t WorldSession::find_edge(const zenkit::WayPoint* a, const zenkit::WayPoint* b) const {
	if (!world_->way_net) return -1;
	auto const& edges = world_->way_net->edges;
	for (size_t i = 0; i < edges.size(); ++i) {
		if ((edges[i].first.get() == a && edges[i].second.get() == b) ||
		    (edges[i].first.get() == b && edges[i].second.get() == a)) {
			return static_cast<std::ptrdiff_t>(i);
		}
	}
	return -1;
}

namespace {
json waypoint_json(const zenkit::WayPoint& p) {
	return json {{"name", p.name}, {"position", vec_json(p.position)}, {"direction", vec_json(p.direction)},
	             {"water_depth", p.water_depth}, {"under_water", p.under_water}, {"in_main_list", p.free_point}};
}
} // namespace

json WorldSession::add_waypoint(const std::string& name, const std::array<float, 3>& position,
                                const std::array<float, 3>& direction, bool in_main_list) {
	require_edit("add_waypoint");
	checked_name(json(name), "name");
	if (name.empty()) throw OfflineError("invalid_params", "name nie może być pusty");
	auto pos = to_vec3(position);
	auto dir = to_vec3(direction);
	require_finite(pos, "position");
	require_finite(dir, "direction");
	if (world_->way_net) {
		for (auto const& p : world_->way_net->points) {
			if (p && p->name == name) {
				throw OfflineError("waypoint_exists", "waypoint o tej nazwie już istnieje", {{"name", name}});
			}
		}
	}
	bool created_net = false;
	if (!world_->way_net) {
		world_->way_net = std::make_shared<zenkit::WayNet>();
		created_net = true;
	}
	auto wp = std::make_shared<zenkit::WayPoint>();
	wp->name = name;
	wp->position = pos;
	wp->direction = dir;
	wp->water_depth = 0;
	wp->under_water = false;
	// ZenKit zapisuje w liście głównej tylko punkty z flagą; punkt bez krawędzi i bez flagi zginąłby przy zapisie.
	wp->free_point = in_main_list;
	world_->way_net->points.push_back(wp);
	undo_.push_back([this, wp, created_net]() {
		auto& pts = world_->way_net->points;
		pts.erase(std::remove(pts.begin(), pts.end(), wp), pts.end());
		if (created_net) world_->way_net.reset();
	});
	auto after = waypoint_json(*wp);
	record({"add_waypoint", "wp:" + name, "", nullptr, after});
	return json {{"name", name}, {"waypoint", after}};
}

json WorldSession::remove_waypoint(const std::string& name, bool remove_edges) {
	require_edit("remove_waypoint");
	auto wp = find_waypoint(name);
	auto& wn = *world_->way_net;
	std::vector<std::pair<size_t, std::pair<std::shared_ptr<zenkit::WayPoint>, std::shared_ptr<zenkit::WayPoint>>>> removed;
	for (size_t i = 0; i < wn.edges.size(); ++i) {
		if (wn.edges[i].first == wp || wn.edges[i].second == wp) removed.push_back({i, wn.edges[i]});
	}
	if (!removed.empty() && !remove_edges) {
		throw OfflineError("waypoint_has_edges", "waypoint ma krawędzie; użyj remove_edges=true",
		                   {{"name", name}, {"edges", removed.size()}});
	}
	json before = waypoint_json(*wp);
	for (auto it = removed.rbegin(); it != removed.rend(); ++it) {
		wn.edges.erase(wn.edges.begin() + static_cast<std::ptrdiff_t>(it->first));
	}
	auto pos = std::find(wn.points.begin(), wn.points.end(), wp);
	size_t index = static_cast<size_t>(pos - wn.points.begin());
	wn.points.erase(pos);
	undo_.push_back([this, wp, index, removed]() {
		auto& net = *world_->way_net;
		net.points.insert(net.points.begin() + static_cast<std::ptrdiff_t>(std::min(index, net.points.size())), wp);
		for (auto const& r : removed) {
			net.edges.insert(net.edges.begin() + static_cast<std::ptrdiff_t>(std::min(r.first, net.edges.size())), r.second);
		}
	});
	record({"remove_waypoint", "wp:" + name, "", before, nullptr});
	return json {{"name", name}, {"removed_edges", removed.size()}};
}

json WorldSession::set_waypoint(const std::string& name, const std::string& field, const json& value) {
	require_edit("set_waypoint");
	auto wp = find_waypoint(name);
	json before = waypoint_json(*wp);
	auto snapshot = *wp;
	if (field == "name") {
		auto n = checked_name(value, "name");
		if (n.empty()) throw OfflineError("invalid_params", "name nie może być pusty");
		if (n != wp->name) {
			for (auto const& p : world_->way_net->points) {
				if (p && p->name == n) throw OfflineError("waypoint_exists", "waypoint o tej nazwie już istnieje", {{"name", n}});
			}
		}
		wp->name = n;
	} else if (field == "position" || field == "direction") {
		if (!value.is_array() || value.size() != 3) {
			throw OfflineError("invalid_params", field + ": wymagane 3 liczby");
		}
		for (auto const& x : value) {
			if (!x.is_number()) throw OfflineError("invalid_params", field + ": wymagane liczby");
		}
		auto v = to_vec3(array3(value));
		require_finite(v, field.c_str());
		(field == "position" ? wp->position : wp->direction) = v;
	} else if (field == "water_depth") {
		if (!value.is_number_integer()) throw OfflineError("invalid_params", "water_depth musi być liczbą całkowitą");
		wp->water_depth = value.get<std::int32_t>();
	} else if (field == "under_water" || field == "in_main_list") {
		if (!value.is_boolean()) throw OfflineError("invalid_params", field + " musi być wartością logiczną");
		(field == "under_water" ? wp->under_water : wp->free_point) = value.get<bool>();
	} else {
		throw OfflineError("unknown_field", "nieobsługiwane pole waypointu",
		                   {{"field", field}, {"supported", json::array({"name", "position", "direction", "water_depth", "under_water", "in_main_list"})}});
	}
	undo_.push_back([wp, snapshot]() {
		wp->name = snapshot.name;
		wp->position = snapshot.position;
		wp->direction = snapshot.direction;
		wp->water_depth = snapshot.water_depth;
		wp->under_water = snapshot.under_water;
		wp->free_point = snapshot.free_point;
	});
	json after = waypoint_json(*wp);
	record({"set_waypoint", "wp:" + name, field, before, after});
	return json {{"name", wp->name}, {"before", before}, {"after", after}};
}

json WorldSession::connect_waypoints(const std::string& a, const std::string& b) {
	require_edit("connect_waypoints");
	auto pa = find_waypoint(a);
	auto pb = find_waypoint(b);
	if (pa == pb) throw OfflineError("invalid_params", "nie można połączyć punktu z samym sobą", {{"name", a}});
	if (find_edge(pa.get(), pb.get()) >= 0) {
		throw OfflineError("edge_exists", "krawędź już istnieje", {{"a", a}, {"b", b}});
	}
	world_->way_net->edges.emplace_back(pa, pb);
	undo_.push_back([this]() { world_->way_net->edges.pop_back(); });
	record({"connect_waypoints", "wp:" + a, "edge", nullptr, json::array({a, b})});
	return json {{"a", a}, {"b", b}, {"edges", world_->way_net->edges.size()}};
}

json WorldSession::disconnect_waypoints(const std::string& a, const std::string& b) {
	require_edit("disconnect_waypoints");
	auto pa = find_waypoint(a);
	auto pb = find_waypoint(b);
	auto idx = find_edge(pa.get(), pb.get());
	if (idx < 0) throw OfflineError("edge_not_found", "krawędź nie istnieje", {{"a", a}, {"b", b}});
	auto& edges = world_->way_net->edges;
	auto edge = edges[static_cast<size_t>(idx)];
	edges.erase(edges.begin() + idx);
	undo_.push_back([this, edge, idx]() {
		auto& e = world_->way_net->edges;
		e.insert(e.begin() + std::min<std::ptrdiff_t>(idx, static_cast<std::ptrdiff_t>(e.size())), edge);
	});
	record({"disconnect_waypoints", "wp:" + a, "edge", json::array({a, b}), nullptr});
	return json {{"a", a}, {"b", b}, {"edges", edges.size()}};
}

// ---------------------------------------------------------------------------
// Zapis eksperymentalny
// ---------------------------------------------------------------------------

json WorldSession::fingerprint_file(const std::filesystem::path& path) {
	zenkit::GameVersion version = zenkit::GameVersion::GOTHIC_2;
	auto world = load_world(path, version);
	return world_fingerprint(*world);
}

json WorldSession::save_experimental(const std::filesystem::path& output) {
	if (edit_active_) {
		throw OfflineError("edit_active", "zapis wymaga zatwierdzenia lub wycofania sesji edycji (commit_edit / rollback_edit)");
	}
	std::error_code ec;
	if (std::filesystem::exists(output, ec)) {
		throw OfflineError("output_exists", "plik wynikowy już istnieje; zapis nie nadpisuje plików",
		                   {{"output", output.string()}});
	}
	if (std::filesystem::weakly_canonical(output, ec) == std::filesystem::weakly_canonical(source_, ec)) {
		throw OfflineError("output_is_source", "zapis nie może nadpisać pliku źródłowego");
	}
	// Weryfikacja odbywa się w osobnym procesie; bez niej nie zapisujemy.
	if (verifier_.empty() || !std::filesystem::exists(verifier_, ec)) {
		throw OfflineError("verifier_unavailable",
		                   "brak programu weryfikującego (zenbridge-offline); zapis wymaga izolowanej weryfikacji",
		                   {{"verifier", verifier_.string()}});
	}
	// Nie zapisujemy stanu, który sam łamie niezmienniki.
	auto pre = validate();
	if (!pre["ok"].get<bool>()) {
		throw OfflineError("invalid_world", "stan świata w pamięci nie przechodzi walidacji", pre);
	}

	try {
		auto out = zenkit::Write::to(output);
		auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINARY);
		// Nie-właścicielski shared_ptr: świat pozostaje własnością sesji.
		std::shared_ptr<zenkit::Object> root(world_.get(), [](zenkit::Object*) {});
		ar->write_object(root, version_);
	} catch (std::exception const& e) {
		std::filesystem::remove(output, ec);
		throw OfflineError("write_failed", std::string("zapis nie powiódł się: ") + e.what());
	}

	// Ponowny odczyt w procesie potomnym: awaria odczytu nie zabija procesu ZenBridge.
	auto tmp = std::filesystem::path(output.string() + ".fingerprint.tmp");
	auto verifier_args = verifier_args_;
	verifier_args.push_back(output.string());
	auto proc = run_process(verifier_, verifier_args, tmp, verify_timeout_ms_);
	auto cleanup = [&]() {
		std::filesystem::remove(tmp, ec);
	};
	auto fail = [&](const char* code, const char* message, json details) {
		cleanup();
		std::filesystem::remove(output, ec);
		throw OfflineError(code, message, std::move(details));
	};
	if (!proc.started) {
		fail("verifier_unavailable", "nie udało się uruchomić weryfikatora; plik usunięto", {{"error", proc.error}});
	}
	if (proc.timed_out) {
		fail("verification_crashed", "weryfikator przekroczył limit czasu; plik usunięto",
		     {{"timeout_ms", verify_timeout_ms_}});
	}
	if (proc.crashed) {
		fail("verification_crashed", "odczyt zapisanego pliku zakończył się awarią procesu potomnego; plik usunięto",
		     {{"signal", proc.signal}, {"exit_code", proc.exit_code}});
	}
	if (proc.exit_code != 0) {
		fail("verification_failed", "weryfikator nie odczytał zapisanego pliku; plik usunięto",
		     {{"exit_code", proc.exit_code}});
	}

	json actual;
	try {
		std::ifstream in(tmp, std::ios::binary);
		actual = json::parse(in);
	} catch (std::exception const& e) {
		fail("verification_failed", "nie udało się odczytać odcisku świata; plik usunięto", {{"detail", e.what()}});
	}
	cleanup();

	json expected = world_fingerprint(*world_);
	json diffs = diff_fingerprints(expected, actual, 50);
	json summary = {{"vob_count", actual["vobs"].size()},
	                {"waypoints", actual["waypoints"].size()},
	                {"edges", actual["edges"].size()},
	                {"vertices", actual["mesh"]["vertices"]},
	                {"bsp_nodes", actual["bsp"]["nodes"]},
	                {"differences", diffs.size()}};
	if (!diffs.empty()) {
		std::filesystem::remove(output, ec);
		throw OfflineError("verification_failed", "zapisany świat różni się od stanu w pamięci; plik usunięto",
		                   {{"summary", summary}, {"differences", diffs}});
	}
	return json {
	    {"output", output.string()},
	    {"experimental", true},
	    {"integrity",
	     "po ponownym odczycie (osobny proces) zgodne: każdy VOb (typ, nazwa, transformacja, wizualizacja, flagi), "
	     "WayNet, siatka i BSP. NIE sprawdzono: pola specyficzne dla klas, dataRaw, zgodność bajtowa, odczyt w grze."},
	    {"verification", summary},
	};
}

// ---------------------------------------------------------------------------
// Porównanie światów (tylko odczyt)
// ---------------------------------------------------------------------------

json WorldSession::compare(const std::filesystem::path& a, const std::filesystem::path& b) {
	zenkit::GameVersion va_version = zenkit::GameVersion::GOTHIC_2;
	zenkit::GameVersion vb_version = zenkit::GameVersion::GOTHIC_2;
	auto wa = load_world(a, va_version);
	auto wb = load_world(b, vb_version);

	auto signatures = [](const zenkit::World& w) -> std::map<std::string, int> {
		std::map<std::string, int> sig;
		std::function<void(const VirtualObject&)> rec = [&](const VirtualObject& o) {
			sig[format_key(o)]++;
			for (auto const& c : o.children) if (c) rec(*c);
		};
		for (auto const& r : w.world_vobs) if (r) rec(*r);
		return sig;
	};
	auto sa = signatures(*wa);
	auto sb = signatures(*wb);

	json only_a = json::array(), only_b = json::array();
	for (auto const& [key, n] : sa) {
		int other = sb.count(key) ? sb.at(key) : 0;
		if (n > other) only_a.push_back({{"key", key}, {"count", n - other}});
	}
	for (auto const& [key, n] : sb) {
		int other = sa.count(key) ? sa.at(key) : 0;
		if (n > other) only_b.push_back({{"key", key}, {"count", n - other}});
	}

	size_t pa = wa->way_net ? wa->way_net->points.size() : 0;
	size_t pb = wb->way_net ? wb->way_net->points.size() : 0;
	size_t va = wa->world_mesh.vertices.size(), vb = wb->world_mesh.vertices.size();
	size_t ga = wa->world_mesh.geometry.size(), gb = wb->world_mesh.geometry.size();
	size_t ma = wa->world_mesh.materials.size(), mb = wb->world_mesh.materials.size();

	size_t na = count_vobs(wa->world_vobs), nb = count_vobs(wb->world_vobs);
	bool identical = only_a.empty() && only_b.empty() && pa == pb && va == vb && ga == gb && ma == mb;
	return json {
	    {"a", a.string()},
	    {"b", b.string()},
	    {"identical", identical},
	    {"vob_count", {{"a", na}, {"b", nb}}},
	    {"waypoints", {{"a", pa}, {"b", pb}}},
	    {"vertices", {{"a", va}, {"b", vb}}},
	    {"polygons", {{"a", ga}, {"b", gb}}},
	    {"materials", {{"a", ma}, {"b", mb}}},
	    {"only_in_a", only_a},
	    {"only_in_b", only_b},
	    {"note", "porównanie po typie, nazwie i pozycji (3 miejsca po przecinku); kolejność i dane pomocnicze nie są porównywane"},
	};
}

} // namespace zenbridge::offline
