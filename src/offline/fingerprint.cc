#include "offline/fingerprint.hh"

#include "offline/class_properties.hh"

#include "offline/vob_types.hh"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <functional>
#include <string>

namespace zenbridge::offline {

using json = nlohmann::json;
using zenkit::VirtualObject;

namespace {

// FNV-1a po bajtach float: odporny na zaokrąglenia tekstowe, deterministyczny.
uint64_t fnv_floats(const std::vector<zenkit::Vec3>& v) {
	uint64_t h = 1469598103934665603ULL;
	for (auto const& p : v) {
		for (float f : {p.x, p.y, p.z}) {
			uint32_t bits;
			std::memcpy(&bits, &f, sizeof bits);
			for (int i = 0; i < 4; ++i) {
				h ^= (bits >> (8 * i)) & 0xFFu;
				h *= 1099511628211ULL;
			}
		}
	}
	return h;
}

json vob_row(const VirtualObject& o) {
	json row = json::array();
	row.push_back(std::string(vob_type_name(vob_type_of(o))));
	row.push_back(o.vob_name);
	row.push_back(o.preset_name);
	row.push_back(o.visual ? o.visual->name : std::string());
	row.push_back(o.show_visual);
	row.push_back(o.cd_static);
	row.push_back(o.cd_dynamic);
	row.push_back(o.vob_static);
	row.push_back(o.position.x);
	row.push_back(o.position.y);
	row.push_back(o.position.z);
	for (int c = 0; c < 3; ++c) {
		for (unsigned r = 0; r < 3; ++r) row.push_back(o.rotation.columns[c][r]);
	}
	for (float f : {o.bbox.min.x, o.bbox.min.y, o.bbox.min.z, o.bbox.max.x, o.bbox.max.y, o.bbox.max.z}) row.push_back(f);
	row.push_back(o.children.size());
	// Właściwości specyficzne dla klasy (te same, które edytuje set_property).
	json props = json::object();
	for (auto const* cp : class_properties_for(o)) {
		if (!property_persistence_note(o, cp->name).empty()) continue; // wartość nie trafia do pliku
		props[cp->name] = cp->get(o);
	}
	row.push_back(std::move(props));
	return row;
}

const char* kRowFields[] = {"type", "name", "preset", "visual", "show_visual", "cd_static", "cd_dynamic", "vob_static",
                            "pos.x", "pos.y", "pos.z", "rot0", "rot1", "rot2", "rot3", "rot4", "rot5", "rot6", "rot7",
                            "rot8", "bb.min.x", "bb.min.y", "bb.min.z", "bb.max.x", "bb.max.y", "bb.max.z", "children", "props"};

} // namespace

json world_fingerprint(const zenkit::World& world) {
	json vobs = json::array();
	std::function<void(const VirtualObject&)> rec = [&](const VirtualObject& o) {
		vobs.push_back(vob_row(o));
		for (auto const& c : o.children) {
			if (c) rec(*c);
		}
	};
	for (auto const& r : world.world_vobs) {
		if (r) rec(*r);
	}

	// WayNet porównujemy kanonicznie (po nazwie): ZenKit przy zapisie i odczycie zmienia kolejność punktów
	// (najpierw lista główna, potem punkty z krawędzi), co nie zmienia sieci.
	json waypoints = json::array();
	json edges = json::array();
	if (world.way_net) {
		auto const& pts = world.way_net->points;
		for (auto const& p : pts) {
			waypoints.push_back(json::array({p->name, p->position.x, p->position.y, p->position.z, p->direction.x,
			                                 p->direction.y, p->direction.z, p->water_depth, p->under_water,
			                                 p->free_point}));
		}
		for (auto const& e : world.way_net->edges) {
			auto a = e.first ? e.first->name : std::string();
			auto b = e.second ? e.second->name : std::string();
			if (b < a) std::swap(a, b);
			edges.push_back(json::array({a, b}));
		}
		auto by_first = [](const json& x, const json& y) { return x.dump() < y.dump(); };
		std::sort(waypoints.begin(), waypoints.end(), by_first);
		std::sort(edges.begin(), edges.end(), by_first);
	}

	json materials = json::array();
	for (auto const& m : world.world_mesh.materials) {
		materials.push_back(json::array({m.name, m.texture, m.disable_collision, m.disable_lightmap, m.color.r, m.color.g,
		                                 m.color.b, m.color.a, m.smooth_angle, m.dont_collapse}));
	}

	// Przypisanie materiałów do wielokątów (FNV-1a po indeksach).
	uint64_t poly_hash = 1469598103934665603ULL;
	for (auto const& g : world.world_mesh.geometry) {
		for (int i = 0; i < 4; ++i) {
			poly_hash ^= (g.material >> (8 * i)) & 0xFFu;
			poly_hash *= 1099511628211ULL;
		}
	}

	// UV po rozwiązaniu cech wielokątów (FNV-1a po bitach float).
	uint64_t uv_hash = 1469598103934665603ULL;
	{
		auto const& m = world.world_mesh;
		auto mix = [&](uint32_t bits) {
			for (int i = 0; i < 4; ++i) {
				uv_hash ^= (bits >> (8 * i)) & 0xFFu;
				uv_hash *= 1099511628211ULL;
			}
		};
		for (auto const& g : m.geometry) {
			for (size_t i = 0; i < g.index_count; ++i) {
				size_t k = g.index_offset + i;
				if (k >= m.polygon_feature_indices.size()) continue;
				auto fi = m.polygon_feature_indices[k];
				if (fi >= m.features.size()) continue;
				uint32_t bu, bv;
				std::memcpy(&bu, &m.features[fi].texture.x, 4);
				std::memcpy(&bv, &m.features[fi].texture.y, 4);
				mix(bu);
				mix(bv);
			}
		}
	}

	return json {
	    {"vobs", vobs},
	    {"waypoints", waypoints},
	    {"edges", edges},
	    {"mesh", {{"vertices", world.world_mesh.vertices.size()},
	              {"vertex_hash", std::to_string(fnv_floats(world.world_mesh.vertices))},
	              {"polygons", world.world_mesh.geometry.size()},
	              {"polygon_material_hash", std::to_string(poly_hash)},
	              {"uv_hash", std::to_string(uv_hash)},
	              {"features", world.world_mesh.features.size()},
	              {"lightmaps", world.world_mesh.lightmaps.size()},
	              {"materials", materials}}},
	    {"bsp", {{"nodes", world.world_bsp_tree.nodes.size()},
	             {"leaves", world.world_bsp_tree.leaf_node_indices.size()},
	             {"polygon_indices", world.world_bsp_tree.polygon_indices.size()},
	             {"sectors", world.world_bsp_tree.sectors.size()}}},
	};
}

namespace {
bool json_close(const json& a, const json& b, double tol) {
	if (tol <= 0) return a == b;
	if (a.is_number() && b.is_number()) {
		double x = a.get<double>(), y = b.get<double>();
		return std::fabs(x - y) <= tol * (1.0 + std::max(std::fabs(x), std::fabs(y)));
	}
	if (a.is_array() && b.is_array()) {
		if (a.size() != b.size()) return false;
		for (size_t i = 0; i < a.size(); ++i) if (!json_close(a[i], b[i], tol)) return false;
		return true;
	}
	if (a.is_object() && b.is_object()) {
		if (a.size() != b.size()) return false;
		for (auto it = a.begin(); it != a.end(); ++it) {
			if (!b.contains(it.key()) || !json_close(it.value(), b[it.key()], tol)) return false;
		}
		return true;
	}
	return a == b;
}
} // namespace

json diff_fingerprints(const json& expected, const json& actual, size_t max_items, double float_tolerance) {
	json out = json::array();
	auto add = [&](const std::string& where, const json& e, const json& a) {
		if (out.size() < max_items) out.push_back({{"where", where}, {"expected", e}, {"actual", a}});
	};

	auto compare_lists = [&](const char* name, const json& e, const json& a) {
		if (!e.is_array() || !a.is_array()) {
			add(name, e, a);
			return;
		}
		if (e.size() != a.size()) add(std::string(name) + ".count", e.size(), a.size());
		size_t n = std::min(e.size(), a.size());
		for (size_t i = 0; i < n && out.size() < max_items; ++i) {
			if (json_close(e[i], a[i], float_tolerance)) continue;
			if (e[i].is_array() && a[i].is_array() && e[i].size() == a[i].size()) {
				for (size_t k = 0; k < e[i].size(); ++k) {
					if (!json_close(e[i][k], a[i][k], float_tolerance)) {
						std::string field = (std::string(name) == "vobs" && k < std::size(kRowFields))
						                        ? kRowFields[k]
						                        : std::to_string(k);
						add(std::string(name) + "[" + std::to_string(i) + "]." + field, e[i][k], a[i][k]);
					}
				}
			} else {
				add(std::string(name) + "[" + std::to_string(i) + "]", e[i], a[i]);
			}
		}
	};

	for (const char* key : {"vobs", "waypoints", "edges"}) {
		compare_lists(key, expected.value(key, json::array()), actual.value(key, json::array()));
	}
	for (const char* section : {"mesh", "bsp"}) {
		const json& e = expected.value(section, json::object());
		const json& a = actual.value(section, json::object());
		for (auto it = e.begin(); it != e.end(); ++it) {
			if (!a.contains(it.key()) || a[it.key()] != it.value()) {
				add(std::string(section) + "." + it.key(), it.value(), a.value(it.key(), json(nullptr)));
			}
		}
	}
	return out;
}

} // namespace zenbridge::offline
