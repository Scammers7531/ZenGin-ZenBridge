// ZenBridge research prototype - NOT product code.
// zkprobe: checks what ZenKit can do with full compiled Gothic II worlds.
//
//   zkprobe stats <world.zen>
//   zkprobe roundtrip <in.zen> <out.zen> [binsafe|ascii|binary]
//
// roundtrip: load <in> with ZenKit, save unchanged to <out> (never the input path),
// load <out> again and compare the in-memory models field by field.
// A passing roundtrip only proves self-consistency of ZenKit; cross-check the files
// with bsdump (independent reader) and, if allowed, with the original engine/Spacer.

#include <zenkit/Archive.hh>
#include <zenkit/Logger.hh>
#include <zenkit/Stream.hh>
#include <zenkit/World.hh>
#include <zenkit/vobs/VirtualObject.hh>
#include <zenkit/world/WayNet.hh>

#include <chrono>
#include <cstring>
#include <filesystem>
#include <iostream>
#include <map>
#include <string>
#include <vector>

namespace fs = std::filesystem;

namespace {
	int g_warnings = 0, g_errors = 0;

	void install_logger() {
		zenkit::Logger::set(zenkit::LogLevel::WARNING, [](zenkit::LogLevel lvl, char const* name, char const* msg) {
			if (lvl == zenkit::LogLevel::ERROR) ++g_errors; else ++g_warnings;
			if (g_warnings + g_errors <= 20) std::cerr << "[zenkit " << name << "] " << msg << "\n";
		});
	}

	std::unique_ptr<zenkit::World> load_world(fs::path const& p, zenkit::GameVersion& ver, double& secs) {
		auto t0 = std::chrono::steady_clock::now();
		auto r = zenkit::Read::from(p);
		auto w = std::make_unique<zenkit::World>();
		ver = w->load(r.get());
		secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
		return w;
	}

	void walk(std::vector<std::shared_ptr<zenkit::VirtualObject>> const& v, int depth,
	          std::vector<std::pair<int, zenkit::VirtualObject const*>>& out) {
		for (auto& o : v) {
			out.emplace_back(depth, o.get());
			walk(o->children, depth + 1, out);
		}
	}

	template <typename T>
	bool bytes_eq(T const& a, T const& b) { return std::memcmp(&a, &b, sizeof(T)) == 0; }

	template <typename T>
	bool vec_eq(std::vector<T> const& a, std::vector<T> const& b) {
		return a.size() == b.size() && (a.empty() || std::memcmp(a.data(), b.data(), a.size() * sizeof(T)) == 0);
	}

	template <typename T>
	std::string first_diff(std::vector<T> const& a, std::vector<T> const& b) {
		std::string s = std::to_string(a.size()) + " vs " + std::to_string(b.size());
		size_t n = std::min(a.size(), b.size()), d = 0, first = SIZE_MAX;
		for (size_t i = 0; i < n; ++i)
			if (a[i] != b[i]) { ++d; if (first == SIZE_MAX) first = i; }
		if (first != SIZE_MAX)
			s += ", differing " + std::to_string(d) + ", first at " + std::to_string(first) + ": " +
			    std::to_string(a[first]) + " vs " + std::to_string(b[first]);
		return s;
	}

	// Names the fields that differ between two VObs (common zCVob part only).
	std::string vob_diff(zenkit::VirtualObject const* x, zenkit::VirtualObject const* y) {
		std::string s;
		auto add = [&](bool same, char const* n) { if (!same) { if (!s.empty()) s += ","; s += n; } };
		add(x->get_object_type() == y->get_object_type(), "type");
		add(x->vob_name == y->vob_name, "vob_name");
		add(x->preset_name == y->preset_name, "preset_name");
		add(bytes_eq(x->position, y->position), "position");
		add(bytes_eq(x->bbox, y->bbox), "bbox");
		add(bytes_eq(x->rotation, y->rotation), "rotation");
		add(x->children.size() == y->children.size(), "children");
		add(x->show_visual == y->show_visual, "show_visual");
		add(x->cd_static == y->cd_static && x->cd_dynamic == y->cd_dynamic, "cd");
		add(x->vob_static == y->vob_static, "vob_static");
		add(x->dynamic_shadows == y->dynamic_shadows, "dynamic_shadows");
		add(x->anim_mode == y->anim_mode, "anim_mode");
		add(x->bias == y->bias, "bias");
		add(x->ambient == y->ambient, "ambient");
		add(x->sleep_mode == y->sleep_mode, "sleep_mode");
		add((x->visual == nullptr) == (y->visual == nullptr), "visual_presence");
		if (x->visual && y->visual) {
			add(x->visual->name == y->visual->name, "visual_name");
			add(x->visual->type == y->visual->type, "visual_type");
		}
		return s;
	}

	struct Stats {
		size_t vobs = 0, roots = 0, max_depth = 0;
		std::map<int, size_t> by_type;
		size_t waypoints = 0, edges = 0;
		size_t vertices = 0, features = 0, polygons = 0, materials = 0, lightmaps = 0;
		size_t bsp_nodes = 0, bsp_leaves = 0, bsp_sectors = 0, bsp_light_points = 0;
	};

	Stats stats_of(zenkit::World const& w) {
		Stats s;
		std::vector<std::pair<int, zenkit::VirtualObject const*>> all;
		walk(w.world_vobs, 0, all);
		s.vobs = all.size();
		s.roots = w.world_vobs.size();
		for (auto& [d, o] : all) {
			s.max_depth = std::max<size_t>(s.max_depth, static_cast<size_t>(d));
			s.by_type[static_cast<int>(o->get_object_type())]++;
		}
		if (w.way_net) { s.waypoints = w.way_net->points.size(); s.edges = w.way_net->edges.size(); }
		s.vertices = w.world_mesh.vertices.size();
		s.features = w.world_mesh.features.size();
		s.polygons = w.world_mesh.polygons.material_indices.size();
		s.materials = w.world_mesh.materials.size();
		s.lightmaps = w.world_mesh.lightmaps.size();
		s.bsp_nodes = w.world_bsp_tree.nodes.size();
		s.bsp_leaves = w.world_bsp_tree.leaf_node_indices.size();
		s.bsp_sectors = w.world_bsp_tree.sectors.size();
		s.bsp_light_points = w.world_bsp_tree.light_points.size();
		return s;
	}

	void print_stats(Stats const& s) {
		std::cout << "  vobs_total " << s.vobs << " roots " << s.roots << " max_depth " << s.max_depth << "\n"
		          << "  waynet waypoints " << s.waypoints << " edges " << s.edges << "\n"
		          << "  mesh vertices " << s.vertices << " features " << s.features << " polygons " << s.polygons
		          << " materials " << s.materials << " lightmaps " << s.lightmaps << "\n"
		          << "  bsp nodes " << s.bsp_nodes << " leaves " << s.bsp_leaves << " sectors " << s.bsp_sectors
		          << " light_points " << s.bsp_light_points << "\n"
		          << "  vob_types(ObjectType id:count)";
		for (auto& [t, n] : s.by_type) std::cout << " " << t << ":" << n;
		std::cout << "\n";
	}

	int g_fail = 0;
	void check(char const* what, bool ok, std::string const& detail = {}) {
		std::cout << (ok ? "  PASS " : "  FAIL ") << what;
		if (!detail.empty()) std::cout << " (" << detail << ")";
		std::cout << "\n";
		if (!ok) ++g_fail;
	}

	void compare(zenkit::World const& a, zenkit::World const& b) {
		// Geometry
		auto& ma = a.world_mesh; auto& mb = b.world_mesh;
		check("mesh.vertices", vec_eq(ma.vertices, mb.vertices), std::to_string(ma.vertices.size()) + " vs " + std::to_string(mb.vertices.size()));
		check("mesh.features", vec_eq(ma.features, mb.features), std::to_string(ma.features.size()) + " vs " + std::to_string(mb.features.size()));
		check("mesh.polygons.material_indices", ma.polygons.material_indices == mb.polygons.material_indices);
		check("mesh.polygons.lightmap_indices", ma.polygons.lightmap_indices == mb.polygons.lightmap_indices);
		check("mesh.polygons.vertex_indices", ma.polygons.vertex_indices == mb.polygons.vertex_indices,
		      first_diff(ma.polygons.vertex_indices, mb.polygons.vertex_indices));
		check("mesh.polygons.feature_indices", ma.polygons.feature_indices == mb.polygons.feature_indices,
		      first_diff(ma.polygons.feature_indices, mb.polygons.feature_indices));
		check("mesh.polygons.flags", vec_eq(ma.polygons.flags, mb.polygons.flags));
		bool mats = ma.materials.size() == mb.materials.size();
		for (size_t i = 0; mats && i < ma.materials.size(); ++i)
			mats = ma.materials[i].name == mb.materials[i].name && ma.materials[i].texture == mb.materials[i].texture;
		check("mesh.materials (name, texture)", mats, std::to_string(ma.materials.size()) + " vs " + std::to_string(mb.materials.size()));
		check("mesh.lightmaps count", ma.lightmaps.size() == mb.lightmaps.size(),
		      std::to_string(ma.lightmaps.size()) + " vs " + std::to_string(mb.lightmaps.size()));
		check("mesh.name/bbox", ma.name == mb.name && bytes_eq(ma.bbox, mb.bbox));

		// BSP
		auto& ta = a.world_bsp_tree; auto& tb = b.world_bsp_tree;
		check("bsp.mode", ta.mode == tb.mode);
		check("bsp.polygon_indices", ta.polygon_indices == tb.polygon_indices);
		check("bsp.leaf_polygons", ta.leaf_polygons == tb.leaf_polygons);
		check("bsp.light_points", vec_eq(ta.light_points, tb.light_points));
		check("bsp.portal_polygon_indices", ta.portal_polygon_indices == tb.portal_polygon_indices);
		check("bsp.leaf_node_indices", ta.leaf_node_indices == tb.leaf_node_indices);
		bool nodes = ta.nodes.size() == tb.nodes.size();
		for (size_t i = 0; nodes && i < ta.nodes.size(); ++i) {
			auto& x = ta.nodes[i]; auto& y = tb.nodes[i];
			nodes = bytes_eq(x.plane, y.plane) && bytes_eq(x.bbox, y.bbox) && x.polygon_index == y.polygon_index &&
			    x.polygon_count == y.polygon_count && x.front_index == y.front_index && x.back_index == y.back_index &&
			    x.parent_index == y.parent_index;
		}
		check("bsp.nodes", nodes, std::to_string(ta.nodes.size()) + " vs " + std::to_string(tb.nodes.size()));
		bool sectors = ta.sectors.size() == tb.sectors.size();
		for (size_t i = 0; sectors && i < ta.sectors.size(); ++i)
			sectors = ta.sectors[i].name == tb.sectors[i].name && ta.sectors[i].node_indices == tb.sectors[i].node_indices &&
			    ta.sectors[i].portal_polygon_indices == tb.sectors[i].portal_polygon_indices;
		check("bsp.sectors", sectors);

		// VOb hierarchy
		std::vector<std::pair<int, zenkit::VirtualObject const*>> va, vb;
		walk(a.world_vobs, 0, va);
		walk(b.world_vobs, 0, vb);
		check("vobs.count", va.size() == vb.size(), std::to_string(va.size()) + " vs " + std::to_string(vb.size()));
		size_t diff = 0, first = SIZE_MAX;
		std::map<std::string, size_t> fields;
		for (size_t i = 0; i < std::min(va.size(), vb.size()); ++i) {
			auto& [da, x] = va[i]; auto& [db, y] = vb[i];
			auto d = vob_diff(x, y);
			if (da != db) d += d.empty() ? "depth" : ",depth";
			if (!d.empty()) {
				++diff;
				fields[d]++;
				if (first == SIZE_MAX) first = i;
			}
		}
		std::string detail;
		if (diff) {
			detail = "differing " + std::to_string(diff) + ", first at " + std::to_string(first) + " '" +
			    va[first].second->vob_name + "'; fields:";
			for (auto& [f, n] : fields) detail += " [" + f + "]x" + std::to_string(n);
		}
		check("vobs.hierarchy+common_fields (pre-order)", diff == 0 && va.size() == vb.size(), detail);

		// WayNet
		bool wn = (a.way_net == nullptr) == (b.way_net == nullptr);
		if (wn && a.way_net) {
			auto& pa = a.way_net->points; auto& pb = b.way_net->points;
			wn = pa.size() == pb.size();
			for (size_t i = 0; wn && i < pa.size(); ++i)
				wn = pa[i]->name == pb[i]->name && bytes_eq(pa[i]->position, pb[i]->position) &&
				    bytes_eq(pa[i]->direction, pb[i]->direction) && pa[i]->water_depth == pb[i]->water_depth &&
				    pa[i]->under_water == pb[i]->under_water && pa[i]->free_point == pb[i]->free_point;
			check("waynet.points", wn, std::to_string(pa.size()) + " vs " + std::to_string(pb.size()));
			auto& ea = a.way_net->edges; auto& eb = b.way_net->edges;
			bool ed = ea.size() == eb.size();
			for (size_t i = 0; ed && i < ea.size(); ++i)
				ed = ea[i].first->name == eb[i].first->name && ea[i].second->name == eb[i].second->name;
			check("waynet.edges", ed, std::to_string(ea.size()) + " vs " + std::to_string(eb.size()));
		} else {
			check("waynet.present", wn);
		}
	}

	zenkit::ArchiveFormat parse_format(std::string const& s) {
		if (s == "ascii") return zenkit::ArchiveFormat::ASCII;
		if (s == "binary") return zenkit::ArchiveFormat::BINARY;
		return zenkit::ArchiveFormat::BINSAFE;
	}
}

int main(int argc, char** argv) {
	install_logger();
	if (argc < 3) {
		std::cerr << "usage: zkprobe stats <world.zen> | zkprobe roundtrip <in.zen> <out.zen> [binsafe|ascii|binary]\n";
		return 2;
	}
	std::string cmd = argv[1];
	try {
		zenkit::GameVersion ver;
		double secs = 0;
		fs::path in = argv[2];
		auto world = load_world(in, ver, secs);
		std::cout << "file " << in.string() << "\n  load_ok game=" << (ver == zenkit::GameVersion::GOTHIC_1 ? "G1" : "G2")
		          << " seconds=" << secs << "\n";
		print_stats(stats_of(*world));

		if (cmd == "roundtrip") {
			if (argc < 4) { std::cerr << "missing output path\n"; return 2; }
			fs::path out = argv[3];
			if (fs::exists(in) && fs::exists(out) && fs::equivalent(in, out)) { std::cerr << "refusing to overwrite input\n"; return 2; }
			auto fmt = parse_format(argc > 4 ? argv[4] : "binsafe");
			{
				auto w = zenkit::Write::to(out);
				auto ar = zenkit::WriteArchive::to(w.get(), fmt);
				ar->write_object("%", world.get(), ver);
				ar->write_header();
			}
			std::cout << "  save_ok bytes=" << fs::file_size(out) << " (input " << fs::file_size(in) << ")\n";
			zenkit::GameVersion ver2;
			double secs2 = 0;
			auto world2 = load_world(out, ver2, secs2);
			std::cout << "  reload_ok game=" << (ver2 == zenkit::GameVersion::GOTHIC_1 ? "G1" : "G2") << "\n";
			print_stats(stats_of(*world2));
			compare(*world, *world2);
		}
		std::cout << "  zenkit_warnings " << g_warnings << " zenkit_errors " << g_errors << "\n";
		std::cout << (g_fail ? "RESULT FAIL " : "RESULT OK ") << g_fail << "\n";
		return g_fail ? 1 : 0;
	} catch (std::exception const& e) {
		std::cout << "  EXCEPTION " << e.what() << "\nRESULT FAIL\n";
		return 1;
	}
}
