#include "offline/fingerprint.hh"

#include "offline/class_properties.hh"

#include "offline/vob_types.hh"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <string>
#include <string_view>
#include <vector>

#include <zenkit/Stream.hh>
#include <zenkit/Archive.hh>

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

// Strumieniowy skrót FNV-1a 64 po surowych bajtach.
struct Hasher {
	uint64_t h = 1469598103934665603ULL;
	void bytes(const void* data, size_t n) {
		auto const* p = static_cast<const unsigned char*>(data);
		for (size_t i = 0; i < n; ++i) {
			h ^= p[i];
			h *= 1099511628211ULL;
		}
	}
	template <class T> void pod(const T& v) { bytes(&v, sizeof v); }
	void str(const std::string& s) {
		pod(static_cast<uint64_t>(s.size()));
		bytes(s.data(), s.size());
	}
	template <class T> void vec(const std::vector<T>& v) {
		pod(static_cast<uint64_t>(v.size()));
		if (!v.empty()) bytes(v.data(), v.size() * sizeof(T));
	}
	std::string hex() const {
		char buf[17];
		std::snprintf(buf, sizeof buf, "%016llx", static_cast<unsigned long long>(h));
		return buf;
	}
};

// Skrót pełnej serializacji VObu (bez dzieci) przez ZenKit: obejmuje wszystkie pola zapisywane do pliku,
// także te spoza rejestru właściwości (NPC: talenty, przedmioty, slot-y; pola wizualizacji itp.).
std::string vob_raw_hash(const VirtualObject& o) {
	try {
		std::vector<std::byte> buf;
		auto w = zenkit::Write::to(&buf);
		auto archive = zenkit::WriteArchive::to(w.get(), zenkit::ArchiveFormat::BINARY);
		archive->write_object("v", &o, zenkit::GameVersion::GOTHIC_2);
		// Nagłówek archiwum zawiera datę zapisu, więc do skrótu wchodzi tylko treść po nagłówku.
		std::string_view all(reinterpret_cast<const char*>(buf.data()), buf.size());
		size_t body = 0;
		if (auto pos = all.find("objects"); pos != std::string_view::npos) {
			if (auto end = all.find("END\n\n", pos); end != std::string_view::npos) body = end + 5;
		}
		Hasher hs;
		hs.bytes(buf.data() + body, buf.size() - body);
		return hs.hex();
	} catch (std::exception const& e) {
		return std::string("err:") + e.what();
	}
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
	row.push_back(vob_raw_hash(o));
	return row;
}

const char* kRowFields[] = {"type", "name", "preset", "visual", "show_visual", "cd_static", "cd_dynamic", "vob_static",
                            "pos.x", "pos.y", "pos.z", "rot0", "rot1", "rot2", "rot3", "rot4", "rot5", "rot6", "rot7",
                            "rot8", "bb.min.x", "bb.min.y", "bb.min.z", "bb.max.x", "bb.max.y", "bb.max.z", "children", "props", "raw"};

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
		// Klucz sortowania (tekst JSON) liczymy raz na element, a nie przy każdym porównaniu.
		auto sort_by_text = [](json& list) {
			std::vector<std::pair<std::string, json>> keyed;
			keyed.reserve(list.size());
			for (auto& item : list) keyed.emplace_back(item.dump(), std::move(item));
			std::sort(keyed.begin(), keyed.end(), [](auto const& x, auto const& y) { return x.first < y.first; });
			list = json::array();
			for (auto& kv : keyed) list.push_back(std::move(kv.second));
		};
		sort_by_text(waypoints);
		sort_by_text(edges);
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

	// Pełne skróty siatki i drzewa BSP.
	std::string mesh_full, geometry_full, lightmaps_full, features_full, indices_full, bsp_full;
	{
		auto const& m = world.world_mesh;
		Hasher a;
		a.str(m.name);
		a.pod(m.alpha_test);
		a.pod(m.bbox.min); a.pod(m.bbox.max);
		for (auto const& mat : m.materials) {
			a.str(mat.name); a.pod(mat.group); a.pod(mat.color); a.pod(mat.smooth_angle); a.str(mat.texture); a.pod(mat.texture_scale);
			a.pod(mat.texture_anim_fps); a.pod(mat.texture_anim_map_mode); a.pod(mat.texture_anim_map_dir);
			a.pod(mat.disable_collision); a.pod(mat.disable_lightmap); a.pod(mat.dont_collapse); a.str(mat.detail_object);
			a.pod(mat.detail_object_scale); a.pod(mat.force_occluder); a.pod(mat.environment_mapping);
			a.pod(mat.environment_mapping_strength); a.pod(mat.wave_mode); a.pod(mat.wave_speed); a.pod(mat.wave_max_amplitude);
			a.pod(mat.wave_grid_size); a.pod(mat.ignore_sun); a.pod(mat.alpha_func); a.pod(mat.default_mapping);
		}
		mesh_full = a.hex();
		Hasher g;
		for (auto const& p : m.geometry) {
			g.pod(p.material); g.pod(p.lightmap); g.pod(p.index_count); g.pod(p.index_offset); g.pod(p.plane_distance); g.pod(p.plane_normal);
			auto const& f = p.flags;
			uint32_t packed = f.is_portal | (f.is_occluder << 2) | (f.is_sector << 3) | (f.should_relight << 4) | (f.is_outdoor << 5) |
			                  (f.is_ghost_occluder << 6) | (f.is_dynamically_lit << 7) | (static_cast<uint32_t>(static_cast<uint16_t>(f.sector_index)) << 8) |
			                  (static_cast<uint32_t>(f.is_lod) << 24) | (static_cast<uint32_t>(f.normal_axis) << 25);
			g.pod(packed);
		}
		geometry_full = g.hex();
		Hasher f;
		for (auto const& ft : m.features) { f.pod(ft.texture); f.pod(ft.light); f.pod(ft.normal); }
		features_full = f.hex();
		Hasher ix;
		ix.vec(m.polygon_vertex_indices);
		ix.vec(m.polygon_feature_indices);
		indices_full = ix.hex();
		Hasher lm;
		for (auto const& l : m.lightmaps) {
			lm.pod(l.normals[0]); lm.pod(l.normals[1]); lm.pod(l.origin);
			if (l.image) {
				// Skrót surowych bajtów wszystkich poziomów mipmap: dokładniejszy niż skrót obrazu po dekodowaniu DXT
				// i bez kosztu dekodowania (na NEWWORLD dekodowanie zajmowało 21 z 28 s odcisku).
				lm.pod(l.image->width()); lm.pod(l.image->height());
				lm.pod(static_cast<std::uint32_t>(l.image->format()));
				const std::uint32_t levels = l.image->mipmaps();
				lm.pod(levels);
				for (std::uint32_t level = 0; level < levels; ++level) lm.vec(l.image->data(level));
			} else {
				lm.pod(0u);
			}
		}
		lightmaps_full = lm.hex();
		auto const& b = world.world_bsp_tree;
		Hasher bs;
		if (!b.nodes.empty()) bs.pod(static_cast<int>(b.mode)); // pusty BSP ma niezainicjowany tryb
		for (auto const& n : b.nodes) {
			bs.pod(n.plane); bs.pod(n.bbox.min); bs.pod(n.bbox.max); bs.pod(n.polygon_index); bs.pod(n.polygon_count);
			bs.pod(n.front_index); bs.pod(n.back_index); bs.pod(n.parent_index); bs.pod(n.lod);
		}
		bs.vec(b.polygon_indices);
		bs.vec(b.leaf_polygons);
		bs.vec(b.light_points);
		bs.vec(b.portal_polygon_indices);
		bs.vec(b.leaf_node_indices);
		for (auto const& sc : b.sectors) { bs.str(sc.name); bs.vec(sc.node_indices); bs.vec(sc.portal_polygon_indices); }
		bsp_full = bs.hex();
	}

	// Diagnostyka (tylko z ZENBRIDGE_FP_DEBUG=1): skroty czesci mesh_full_hash na stderr, bez zmiany wyniku.
	if (std::getenv("ZENBRIDGE_FP_DEBUG")) {
		auto const& m = world.world_mesh;
		Hasher hd;
		hd.str(m.name);
		hd.pod(m.alpha_test);
		hd.pod(m.bbox.min); hd.pod(m.bbox.max);
		std::fprintf(stderr, "FPDBG header name=%s alpha_test=%d bbox_hash=%s\n", m.name.c_str(), (int)m.alpha_test, hd.hex().c_str());
		std::fprintf(stderr, "FPDBG bbox min=%.9g %.9g %.9g max=%.9g %.9g %.9g\n", m.bbox.min.x, m.bbox.min.y, m.bbox.min.z,
		             m.bbox.max.x, m.bbox.max.y, m.bbox.max.z);
		for (size_t i = 0; i < m.materials.size(); ++i) {
			auto const& mat = m.materials[i];
			auto part = [&](const char* label, auto&& fn) {
				Hasher h; fn(h);
				std::fprintf(stderr, "FPDBG mat=%zu %s=%s\n", i, label, h.hex().c_str());
			};
			part("name", [&](Hasher& h) { h.str(mat.name); });
			part("group", [&](Hasher& h) { h.pod(mat.group); });
			part("color", [&](Hasher& h) { h.pod(mat.color); });
			part("smooth", [&](Hasher& h) { h.pod(mat.smooth_angle); });
			part("texture", [&](Hasher& h) { h.str(mat.texture); });
			part("texture_scale", [&](Hasher& h) { h.pod(mat.texture_scale); });
			part("anim", [&](Hasher& h) { h.pod(mat.texture_anim_fps); h.pod(mat.texture_anim_map_mode); h.pod(mat.texture_anim_map_dir); });
			part("flags", [&](Hasher& h) { h.pod(mat.disable_collision); h.pod(mat.disable_lightmap); h.pod(mat.dont_collapse); h.str(mat.detail_object); });
			part("detail_scale", [&](Hasher& h) { h.pod(mat.detail_object_scale); });
			part("occluder_env", [&](Hasher& h) { h.pod(mat.force_occluder); h.pod(mat.environment_mapping); h.pod(mat.environment_mapping_strength); });
			part("wave", [&](Hasher& h) { h.pod(mat.wave_mode); h.pod(mat.wave_speed); h.pod(mat.wave_max_amplitude); h.pod(mat.wave_grid_size); });
			part("misc", [&](Hasher& h) { h.pod(mat.ignore_sun); h.pod(mat.alpha_func); h.pod(mat.default_mapping); });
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
	              {"mesh_full_hash", mesh_full},
	              {"geometry_full_hash", geometry_full},
	              {"features_full_hash", features_full},
	              {"indices_full_hash", indices_full},
	              {"lightmaps_full_hash", lightmaps_full},
	              {"materials", materials}}},
	    {"bsp", {{"nodes", world.world_bsp_tree.nodes.size()},
	             {"leaves", world.world_bsp_tree.leaf_node_indices.size()},
	             {"polygon_indices", world.world_bsp_tree.polygon_indices.size()},
	             {"sectors", world.world_bsp_tree.sectors.size()},
	             {"full_hash", bsp_full}}},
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

void keep_stored_bits(json& fingerprint) {
	for (auto& row : fingerprint.at("vobs")) {
		for (auto& item : row) {
			if (!item.is_object()) continue;
			if (auto it = item.find("sprite_camera_facing_mode"); it != item.end()) *it = it->get<std::int64_t>() & 3;
		}
	}
}

json diff_fingerprints(const json& expected, const json& actual, size_t max_items, double float_tolerance) {
	json out = json::array();
	auto add = [&](const std::string& where, const json& e, const json& a, const json& who = nullptr) {
		if (out.size() >= max_items) return;
		json item = {{"where", where}, {"expected", e}, {"actual", a}};
		if (!who.is_null()) item["object"] = who;
		out.push_back(std::move(item));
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
						json who = nullptr;
						if (std::string(name) == "vobs" && e[i].size() > 3) who = {{"type", e[i][0]}, {"name", e[i][1]}, {"visual", e[i][3]}};
						add(std::string(name) + "[" + std::to_string(i) + "]." + field, e[i][k], a[i][k], who);
					}
				}
			} else {
				add(std::string(name) + "[" + std::to_string(i) + "]", e[i], a[i]);
			}
		}
	};

	// Skrót serializacji VObu jest bitowo dokładny, więc przy porównaniu z tolerancją (zapis tekstowy ASCII) go pomijamy.
	auto strip_raw = [&](json list) {
		if (float_tolerance > 0 && list.is_array()) {
			for (auto& row : list) if (row.is_array() && !row.empty() && row.back().is_string()) row.erase(row.size() - 1);
		}
		return list;
	};
	compare_lists("vobs", strip_raw(expected.value("vobs", json::array())), strip_raw(actual.value("vobs", json::array())));
	for (const char* key : {"waypoints", "edges"}) {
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
