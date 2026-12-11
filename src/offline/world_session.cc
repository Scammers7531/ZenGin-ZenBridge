#include "offline/world_session.hh"

#include "offline/vob_types.hh"

#include <zenkit/Archive.hh>
#include <zenkit/Material.hh>
#include <zenkit/Stream.hh>
#include <zenkit/world/WayNet.hh>

#include <algorithm>
#include <cctype>
#include <cmath>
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
	out["has_ai"] = o.ai != nullptr;
	out["has_event_manager"] = o.event_manager != nullptr;
	return out;
}

json WorldSession::waynet_summary() const {
	const auto* wn = world_->way_net.get();
	size_t free_points = 0;
	if (wn) {
		for (auto const& p : wn->points) {
			if (p && p->free_point) ++free_points;
		}
	}
	return json {
	    {"present", wn != nullptr},
	    {"waypoints", wn ? wn->points.size() : 0},
	    {"free_points", free_points},
	    {"edges", wn ? wn->edges.size() : 0},
	};
}

json WorldSession::list_waypoints(bool free_points_only, size_t limit) const {
	json items = json::array();
	size_t total = 0;
	const auto* wn = world_->way_net.get();
	if (wn) {
		for (size_t i = 0; i < wn->points.size(); ++i) {
			const auto& p = wn->points[i];
			if (!p) continue;
			if (free_points_only && !p->free_point) continue;
			++total;
			if (items.size() >= limit) continue;
			items.push_back({
			    {"id", "wp:" + std::to_string(i)},
			    {"name", p->name},
			    {"position", vec_json(p->position)},
			    {"direction", vec_json(p->direction)},
			    {"water_depth", p->water_depth},
			    {"under_water", p->under_water},
			    {"free_point", p->free_point},
			});
		}
	}
	return json {{"total", total}, {"returned", items.size()}, {"items", items}};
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
	} else {
		throw OfflineError("unknown_field", "nieobsługiwane pole", {{"field", field},
		    {"supported", json::array({"name", "preset_name", "visual", "show_visual", "cd_static", "cd_dynamic",
		                              "vob_static", "position", "rotation"})}});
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
                              const std::optional<std::string>& parent_id) {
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
// Zapis eksperymentalny
// ---------------------------------------------------------------------------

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
	{
		auto out = zenkit::Write::to(output);
		auto ar = zenkit::WriteArchive::to(out.get(), zenkit::ArchiveFormat::BINARY);
		// Nie-właścicielski shared_ptr: świat pozostaje własnością sesji.
		std::shared_ptr<zenkit::Object> root(world_.get(), [](zenkit::Object*) {});
		ar->write_object(root, version_);
	}

	// Weryfikacja: ponowny odczyt pliku wynikowego i porównanie liczności.
	json verified;
	{
		zenkit::GameVersion reread_version = version_;
		auto reread = load_world(output, reread_version);
		size_t vobs = count_vobs(reread->world_vobs);
		size_t points = reread->way_net ? reread->way_net->points.size() : 0;
		size_t expected_vobs = 0;
		visit([&](const VirtualObject&, const VirtualObject*, int) { ++expected_vobs; });
		size_t expected_points = world_->way_net ? world_->way_net->points.size() : 0;
		verified = {{"vob_count", vobs}, {"waypoints", points},
		            {"expected_vob_count", expected_vobs}, {"expected_waypoints", expected_points}};
		if (vobs != expected_vobs || points != expected_points) {
			std::filesystem::remove(output, ec);
			throw OfflineError("verification_failed", "ponowny odczyt nie zgadza się z pamięcią; plik usunięto",
			                   verified);
		}
	}
	return json {
	    {"output", output.string()},
	    {"experimental", true},
	    {"integrity", "liczba VObów i punktów WayNet zgodna po ponownym odczycie; pełna zgodność bajtowa NIE jest sprawdzona"},
	    {"verification", verified},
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
