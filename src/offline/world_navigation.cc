// ZenBridge – analiza dostępności terenu i propozycje waypointów (backend offline).
// Siatka próbek XZ + promienie w dół/górę po siatce świata. To przybliżenie: nie zna fizyki silnika, woda, drabin, skoków,
// drzwi, ruchomych obiektów ani flag wielokątów; wyniki są hipotezą, nie gwarancją przejścia NPC.
#include "offline/world_session.hh"

#include <zenkit/vobs/VirtualObject.hh>
#include <zenkit/world/WayNet.hh>

#include <algorithm>
#include <cmath>
#include <map>
#include <queue>
#include <set>

namespace zenbridge::offline {

using nlohmann::json;
using zenkit::VirtualObject;

struct WorldSession::NavGrid {
	struct Cell {
		float x = 0, y = 0, z = 0, ny = 0, clearance = 0;
		bool walkable = false, blocked = false;
		int comp = -1;
	};
	float x0 = 0, z0 = 0, step = 0;
	size_t nx = 0, nz = 0, levels = 1;
	std::vector<Cell> cells; // [(iz*nx+ix)*levels + level]; level 0 = najwyższa powierzchnia
	std::vector<char> present;
	size_t cell_count_present = 0, no_ground = 0, steep = 0, low_clearance = 0, vob_blocked = 0;
	Cell& at(size_t ix, size_t iz, size_t l) { return cells[(iz * nx + ix) * levels + l]; }
	const Cell& at(size_t ix, size_t iz, size_t l) const { return cells[(iz * nx + ix) * levels + l]; }
	bool has(size_t ix, size_t iz, size_t l) const { return present[(iz * nx + ix) * levels + l] != 0; }
	[[nodiscard]] bool usable(size_t ix, size_t iz, size_t l) const { return has(ix, iz, l) && at(ix, iz, l).walkable && !at(ix, iz, l).blocked; }
};

namespace {
struct NavParams {
	std::array<float, 2> min {0, 0}, max {0, 0};
	float cell = 100, max_slope_deg = 45, max_step = 50, clearance = 180;
	size_t levels = 1;
};

void check_nav(const NavParams& p) {
	for (float f : {p.min[0], p.min[1], p.max[0], p.max[1], p.cell, p.max_slope_deg, p.max_step, p.clearance}) {
		if (!std::isfinite(f)) throw OfflineError("invalid_params", "wartości liczbowe muszą być skończone");
	}
	if (!(p.max[0] > p.min[0]) || !(p.max[1] > p.min[1])) throw OfflineError("invalid_params", "obszar: max musi być > min (XZ)");
	if (!(p.cell >= 10)) throw OfflineError("invalid_params", "cell >= 10");
	if (p.max_slope_deg < 0 || p.max_slope_deg > 89) throw OfflineError("invalid_params", "max_slope_deg 0..89");
	if (p.max_step < 0 || p.clearance < 0) throw OfflineError("invalid_params", "max_step i clearance >= 0");
	if (p.levels < 1 || p.levels > 4) throw OfflineError("invalid_params", "levels 1..4");
}
} // namespace

WorldSession::NavGrid WorldSession::build_nav_grid(const std::array<float, 2>& amin, const std::array<float, 2>& amax, float cell,
                                                   float max_slope_deg, float max_step, float clearance, size_t levels) const {
	NavParams np;
	np.min = amin; np.max = amax; np.cell = cell; np.max_slope_deg = max_slope_deg; np.max_step = max_step; np.clearance = clearance; np.levels = levels;
	check_nav(np);
	if (world_->world_mesh.vertices.empty()) throw OfflineError("no_geometry", "świat nie ma geometrii siatki");
	double nxd = std::ceil((double(amax[0]) - amin[0]) / cell) + 1, nzd = std::ceil((double(amax[1]) - amin[1]) / cell) + 1;
	if (nxd * nzd > 160000.0) {
		throw OfflineError("region_too_large", "za dużo próbek (max 160000 kolumn); zmniejsz obszar lub zwiększ cell",
		                   {{"columns", nxd * nzd}, {"limit", 160000}});
	}
	NavGrid g;
	g.x0 = amin[0]; g.z0 = amin[1]; g.step = cell;
	g.nx = static_cast<size_t>(nxd); g.nz = static_cast<size_t>(nzd); g.levels = levels;
	g.cells.assign(g.nx * g.nz * levels, {});
	g.present.assign(g.nx * g.nz * levels, 0);
	float top = -1e30f;
	for (auto const& v : world_->world_mesh.vertices) top = std::max(top, v.y);
	top += 10.0f;
	const float cos_slope = std::cos(max_slope_deg * 3.14159265f / 180.0f);
	// Przeszkody: statyczne VOby z wizualizacją, wyższe niż próg wejścia.
	std::vector<zenkit::AxisAlignedBoundingBox> blockers;
	visit([&](const VirtualObject& o, const VirtualObject*, int) {
		if (!o.cd_static || !o.show_visual || !o.visual || o.visual->name.empty()) return;
		auto const& b = o.bbox;
		if (!(b.max.x > b.min.x) || !(b.max.y > b.min.y) || !(b.max.z > b.min.z)) return;
		if (!std::isfinite(b.min.x) || !std::isfinite(b.max.x) || !std::isfinite(b.min.y) || !std::isfinite(b.max.y)) return;
		if (b.max.y - b.min.y < max_step) return;
		blockers.push_back(b);
	});
	for (size_t iz = 0; iz < g.nz; ++iz) {
		for (size_t ix = 0; ix < g.nx; ++ix) {
			float x = g.x0 + static_cast<float>(ix) * cell, z = g.z0 + static_cast<float>(iz) * cell;
			float y0 = top;
			bool any = false;
			for (size_t l = 0; l < levels; ++l) {
				auto hit = raycast({x, y0, z}, {0, -1, 0}, 1.0e7f, true);
				if (!hit["hit"].get<bool>()) break;
				any = true;
				auto& c = g.at(ix, iz, l);
				g.present[(iz * g.nx + ix) * levels + l] = 1;
				++g.cell_count_present;
				c.x = x; c.z = z;
				c.y = static_cast<float>(hit["point"][1].get<double>());
				double ny = hit["normal"][1].get<double>();
				if (ny < 0) ny = -ny; // normalna zwrócona ku promieniowi (z góry)
				c.ny = static_cast<float>(ny);
				auto up = raycast({x, c.y + 1.0f, z}, {0, 1, 0}, 1.0e5f, true);
				c.clearance = up["hit"].get<bool>() ? static_cast<float>(up["distance"].get<double>()) + 1.0f : 1.0e5f;
				bool slope_ok = c.ny >= cos_slope, clear_ok = c.clearance >= clearance;
				for (auto const& b : blockers) {
					if (x >= b.min.x && x <= b.max.x && z >= b.min.z && z <= b.max.z && c.y >= b.min.y - 1.0f && c.y + max_step < b.max.y) {
						c.blocked = true;
						++g.vob_blocked;
						break;
					}
				}
				if (!slope_ok) ++g.steep;
				if (!clear_ok) ++g.low_clearance;
				c.walkable = slope_ok && clear_ok;
				y0 = c.y - 1.0f; // kolejna powierzchnia pod tą
			}
			if (!any) ++g.no_ground;
		}
	}
	// Składowe spójności (8 sąsiadów, różnica wysokości <= max_step).
	int comp = 0;
	for (size_t iz = 0; iz < g.nz; ++iz)
		for (size_t ix = 0; ix < g.nx; ++ix)
			for (size_t l = 0; l < levels; ++l) {
				if (!g.usable(ix, iz, l) || g.at(ix, iz, l).comp >= 0) continue;
				std::queue<std::array<size_t, 3>> q;
				q.push({ix, iz, l});
				g.at(ix, iz, l).comp = comp;
				while (!q.empty()) {
					auto [cx, cz, cl] = q.front();
					q.pop();
					float cy = g.at(cx, cz, cl).y;
					for (int dz = -1; dz <= 1; ++dz)
						for (int dx = -1; dx <= 1; ++dx) {
							if (!dx && !dz) continue;
							long nxl = static_cast<long>(cx) + dx, nzl = static_cast<long>(cz) + dz;
							if (nxl < 0 || nzl < 0 || nxl >= static_cast<long>(g.nx) || nzl >= static_cast<long>(g.nz)) continue;
							for (size_t nl = 0; nl < levels; ++nl) {
								auto ux = static_cast<size_t>(nxl), uz = static_cast<size_t>(nzl);
								if (!g.usable(ux, uz, nl) || g.at(ux, uz, nl).comp >= 0) continue;
								if (std::fabs(g.at(ux, uz, nl).y - cy) > max_step) continue;
								g.at(ux, uz, nl).comp = comp;
								q.push({ux, uz, nl});
							}
						}
				}
				++comp;
			}
	return g;
}

namespace {
// Najbliższa użyteczna komórka dla punktu świata (poziom wybierany wg najmniejszej różnicy wysokości).
const WorldSession::NavGrid::Cell* nearest_cell(const WorldSession::NavGrid& g, float x, float y, float z, float max_dy) {
	long ix = std::lround((x - g.x0) / g.step), iz = std::lround((z - g.z0) / g.step);
	const WorldSession::NavGrid::Cell* best = nullptr;
	float bd = 1e30f;
	for (long dz = -1; dz <= 1; ++dz)
		for (long dx = -1; dx <= 1; ++dx) {
			long cx = ix + dx, cz = iz + dz;
			if (cx < 0 || cz < 0 || cx >= static_cast<long>(g.nx) || cz >= static_cast<long>(g.nz)) continue;
			for (size_t l = 0; l < g.levels; ++l) {
				if (!g.usable(static_cast<size_t>(cx), static_cast<size_t>(cz), l)) continue;
				auto const& c = g.at(static_cast<size_t>(cx), static_cast<size_t>(cz), l);
				float dy = std::fabs(c.y - y);
				if (dy > max_dy) continue;
				float d = (c.x - x) * (c.x - x) + (c.z - z) * (c.z - z) + dy * dy;
				if (d < bd) { bd = d; best = &c; }
			}
		}
	return best;
}

// Czy odcinek (a->b) da się przejść po siatce: każda próbka ma użyteczną komórkę o zbliżonej wysokości.
bool segment_walkable(const WorldSession::NavGrid& g, const std::array<float, 3>& a, const std::array<float, 3>& b, float max_step) {
	float len = std::hypot(b[0] - a[0], b[2] - a[2]);
	size_t n = std::max<size_t>(1, static_cast<size_t>(std::ceil(len / (g.step * 0.5f))));
	float prev_y = a[1];
	int comp = -2;
	for (size_t i = 0; i <= n; ++i) {
		float t = static_cast<float>(i) / static_cast<float>(n);
		float x = a[0] + (b[0] - a[0]) * t, z = a[2] + (b[2] - a[2]) * t, y = a[1] + (b[1] - a[1]) * t;
		// Początek to waypoint, a te leżą zwykle 50 nad podłożem: pierwsza próbka tylko sprowadza wysokość do podłoża.
		auto const* c = nearest_cell(g, x, std::min(prev_y, y) + std::fabs(prev_y - y) / 2, z, i == 0 ? std::max(150.0f, max_step * 3) : max_step * 2 + g.step);
		if (!c) return false;
		if (i > 0 && std::fabs(c->y - prev_y) > max_step * 2) return false;
		if (comp == -2) comp = c->comp;
		else if (c->comp != comp) return false;
		prev_y = c->y;
	}
	return true;
}
} // namespace

json WorldSession::navigation_analysis(const std::array<float, 2>& amin, const std::array<float, 2>& amax, float cell, float max_slope_deg,
                                       float max_step, float clearance, size_t levels, size_t limit) const {
	auto g = build_nav_grid(amin, amax, cell, max_slope_deg, max_step, clearance, levels);
	struct Comp { size_t cells = 0; float lo[3] = {1e30f, 1e30f, 1e30f}, hi[3] = {-1e30f, -1e30f, -1e30f}; std::vector<std::string> wps; };
	std::map<int, Comp> comps;
	size_t usable = 0;
	for (size_t iz = 0; iz < g.nz; ++iz)
		for (size_t ix = 0; ix < g.nx; ++ix)
			for (size_t l = 0; l < g.levels; ++l) {
				if (!g.usable(ix, iz, l)) continue;
				++usable;
				auto const& c = g.at(ix, iz, l);
				auto& k = comps[c.comp];
				++k.cells;
				float p[3] = {c.x, c.y, c.z};
				for (int i = 0; i < 3; ++i) { k.lo[i] = std::min(k.lo[i], p[i]); k.hi[i] = std::max(k.hi[i], p[i]); }
			}
	json off_grid = json::array(), blocked_edges = json::array(), cross = json::array();
	size_t wp_in_region = 0;
	std::map<const zenkit::WayPoint*, int> wp_comp;
	if (world_->way_net) {
		for (auto const& wp : world_->way_net->points) {
			if (!wp) continue;
			auto const& p = wp->position;
			if (p.x < amin[0] || p.x > amax[0] || p.z < amin[1] || p.z > amax[1]) continue;
			++wp_in_region;
			auto const* c = nearest_cell(g, p.x, p.y, p.z, std::max(150.0f, max_step * 3));
			if (!c) {
				if (off_grid.size() < limit) off_grid.push_back({{"waypoint", wp->name}, {"position", {p.x, p.y, p.z}}});
				continue;
			}
			wp_comp[wp.get()] = c->comp;
			comps[c->comp].wps.push_back(wp->name);
		}
		for (auto const& e : world_->way_net->edges) {
			if (!e.first || !e.second) continue;
			auto ia = wp_comp.find(e.first.get()), ib = wp_comp.find(e.second.get());
			if (ia == wp_comp.end() || ib == wp_comp.end()) continue;
			if (ia->second != ib->second) {
				if (cross.size() < limit) cross.push_back({{"a", e.first->name}, {"b", e.second->name}, {"component_a", ia->second}, {"component_b", ib->second}});
			} else {
				auto const& a = e.first->position;
				auto const& b = e.second->position;
				if (!segment_walkable(g, {a.x, a.y, a.z}, {b.x, b.y, b.z}, max_step) && blocked_edges.size() < limit) {
					blocked_edges.push_back({{"a", e.first->name}, {"b", e.second->name}});
				}
			}
		}
	}
	json comp_list = json::array(), uncovered = json::array();
	std::vector<std::pair<int, Comp*>> sorted;
	for (auto& [id, k] : comps) sorted.push_back({id, &k});
	std::sort(sorted.begin(), sorted.end(), [](auto const& a, auto const& b) { return a.second->cells > b.second->cells || (a.second->cells == b.second->cells && a.first < b.first); });
	for (auto const& [id, k] : sorted) {
		json item {{"component", id}, {"cells", k->cells}, {"area", static_cast<double>(k->cells) * cell * cell},
		           {"min", {k->lo[0], k->lo[1], k->lo[2]}}, {"max", {k->hi[0], k->hi[1], k->hi[2]}}, {"waypoints", k->wps.size()}};
		if (comp_list.size() < limit) comp_list.push_back(item);
		if (k->wps.empty() && k->cells >= 4 && uncovered.size() < limit) uncovered.push_back(item);
	}
	return json {{"grid", {{"columns", g.nx * g.nz}, {"nx", g.nx}, {"nz", g.nz}, {"cell", cell}, {"levels", levels}}},
	             {"surfaces", g.cell_count_present}, {"walkable_cells", usable}, {"no_ground_columns", g.no_ground},
	             {"too_steep", g.steep}, {"low_clearance", g.low_clearance}, {"blocked_by_vob", g.vob_blocked},
	             {"components", comp_list}, {"component_count", comps.size()}, {"uncovered_components", uncovered},
	             {"waypoints_in_region", wp_in_region}, {"waypoints_off_grid", off_grid},
	             {"edges_between_components", cross}, {"edges_not_walkable", blocked_edges},
	             {"limitations", "analiza offline: próbkowanie siatki świata promieniami; nie uwzględnia wody, drabin, skoków, drzwi, ruchomych obiektów, "
	                             "flag wielokątów ani prawdziwej fizyki NPC (hipoteza); krawędzie między składowymi mogą być poprawne (drabina, skok)"}};
}

json WorldSession::suggest_waypoints(const std::array<float, 2>& amin, const std::array<float, 2>& amax, float cell, float max_slope_deg,
                                     float max_step, float clearance, size_t levels, float spacing, float link_distance, size_t max_links,
                                     size_t min_component_cells, const std::string& name_prefix, size_t max_points, bool apply) {
	if (apply) require_edit("suggest_waypoints");
	if (!(spacing >= cell) || !std::isfinite(spacing)) throw OfflineError("invalid_params", "spacing >= cell");
	if (!(link_distance >= spacing) || !std::isfinite(link_distance)) throw OfflineError("invalid_params", "link_distance >= spacing");
	if (max_links < 1 || max_links > 16) throw OfflineError("invalid_params", "max_links 1..16");
	if (max_points < 1 || max_points > 5000) throw OfflineError("invalid_params", "max_points 1..5000");
	if (name_prefix.empty() || name_prefix.size() > 60) throw OfflineError("invalid_params", "name_prefix: 1..60 znaków");
	auto g = build_nav_grid(amin, amax, cell, max_slope_deg, max_step, clearance, levels);
	struct Node { std::array<float, 3> pos; int comp; std::string name; bool existing; };
	std::vector<Node> nodes;
	std::set<std::string> used_names;
	if (world_->way_net) {
		for (auto const& wp : world_->way_net->points) {
			if (!wp) continue;
			used_names.insert(wp->name);
			auto const& p = wp->position;
			if (p.x < amin[0] - link_distance || p.x > amax[0] + link_distance || p.z < amin[1] - link_distance || p.z > amax[1] + link_distance) continue;
			auto const* c = nearest_cell(g, p.x, p.y, p.z, std::max(150.0f, max_step * 3));
			nodes.push_back({{p.x, p.y, p.z}, c ? c->comp : -1, wp->name, true});
		}
	}
	size_t existing = nodes.size();
	// Rozmiary składowych: pomijamy zbyt małe wysepki.
	std::map<int, size_t> sizes;
	for (auto const& c : g.cells) if (c.walkable && !c.blocked && c.comp >= 0) ++sizes[c.comp];
	// Punkt na innym piętrze nie zajmuje miejsca: przy levels > 1 pomijamy węzły, których różnica wysokości nie może być pochyłością
	// (większa niż wolna wysokość i niż wzniesienie dopuszczalnego stoku na tym odcinku).
	const float slope_rise = std::tan(max_slope_deg * 3.14159265f / 180.0f);
	auto near_any = [&](float x, float y, float z) {
		for (auto const& n : nodes) {
			float dx = n.pos[0] - x, dz = n.pos[2] - z;
			if (dx * dx + dz * dz >= spacing * spacing) continue;
			if (levels > 1 && std::fabs(n.pos[1] - y) > std::max({clearance, max_step, std::hypot(dx, dz) * slope_rise})) continue;
			return true;
		}
		return false;
	};
	auto interior = [&](size_t ix, size_t iz, size_t l) {
		auto const& c = g.at(ix, iz, l);
		for (int dz = -1; dz <= 1; ++dz)
			for (int dx = -1; dx <= 1; ++dx) {
				long cx = static_cast<long>(ix) + dx, cz = static_cast<long>(iz) + dz;
				if (cx < 0 || cz < 0 || cx >= static_cast<long>(g.nx) || cz >= static_cast<long>(g.nz)) return false;
				bool ok = false;
				for (size_t nl = 0; nl < g.levels; ++nl)
					if (g.usable(static_cast<size_t>(cx), static_cast<size_t>(cz), nl) && g.at(static_cast<size_t>(cx), static_cast<size_t>(cz), nl).comp == c.comp &&
					    std::fabs(g.at(static_cast<size_t>(cx), static_cast<size_t>(cz), nl).y - c.y) <= max_step) ok = true;
				if (!ok) return false;
			}
		return true;
	};
	size_t skipped_small = 0;
	bool capped = false;
	for (int pass = 0; pass < 2 && !capped; ++pass) {
		for (size_t iz = 0; iz < g.nz && !capped; ++iz)
			for (size_t ix = 0; ix < g.nx && !capped; ++ix)
				for (size_t l = 0; l < g.levels; ++l) {
					if (!g.usable(ix, iz, l)) continue;
					auto const& c = g.at(ix, iz, l);
					if (sizes[c.comp] < min_component_cells) { if (pass == 0) ++skipped_small; continue; }
					if (pass == 0 && !interior(ix, iz, l)) continue;
					if (near_any(c.x, c.y, c.z)) continue;
					if (nodes.size() - existing >= max_points) { capped = true; break; }
					char buf[32];
					size_t idx = nodes.size() - existing + 1;
					std::string nm;
					do {
						std::snprintf(buf, sizeof buf, "%04zu", idx++);
						nm = name_prefix + "_" + buf;
					} while (used_names.count(nm));
					used_names.insert(nm);
					nodes.push_back({{c.x, c.y, c.z}, c.comp, nm, false});
				}
	}
	// Krawędzie: każdy nowy punkt łączymy z najbliższymi (w tej samej składowej, odcinek przechodni), unikając duplikatów.
	std::set<std::pair<std::string, std::string>> have;
	if (world_->way_net)
		for (auto const& e : world_->way_net->edges)
			if (e.first && e.second) { have.insert({e.first->name, e.second->name}); have.insert({e.second->name, e.first->name}); }
	json points = json::array(), edges = json::array();
	// Gra ustawia waypoint nad podłożem na wysokość podłoże + 50 (zCWaypoint::CorrectHeight, promień w dół od punktu). Punkt leżący
	// dokładnie na podłożu bywa przez zaokrąglenie pod nim i wtedy spada na niższą powierzchnię, dlatego od razu podajemy + 50.
	constexpr float kEngineWaypointHeight = 50.0f;
	auto placed = [&](const std::array<float, 3>& p) { return std::array<float, 3> {p[0], p[1] + kEngineWaypointHeight, p[2]}; };
	std::vector<std::pair<std::string, std::string>> new_edges;
	for (size_t i = existing; i < nodes.size(); ++i) {
		auto const& a = nodes[i];
		points.push_back({{"name", a.name}, {"position", placed(a.pos)}, {"component", a.comp}});
		std::vector<std::pair<float, size_t>> cand;
		for (size_t j = 0; j < nodes.size(); ++j) {
			if (j == i || nodes[j].comp != a.comp || nodes[j].comp < 0) continue;
			if (!nodes[j].existing && j > i) continue; // krawędź nowy-nowy powstaje przy późniejszym z pary
			float d = std::hypot(nodes[j].pos[0] - a.pos[0], nodes[j].pos[2] - a.pos[2]);
			if (d <= link_distance) cand.push_back({d, j});
		}
		std::sort(cand.begin(), cand.end());
		size_t made = 0;
		for (auto const& [d, j] : cand) {
			if (made >= max_links) break;
			if (have.count({a.name, nodes[j].name})) continue;
			if (!segment_walkable(g, a.pos, nodes[j].pos, max_step)) continue;
			have.insert({a.name, nodes[j].name});
			have.insert({nodes[j].name, a.name});
			new_edges.push_back({a.name, nodes[j].name});
			edges.push_back({{"a", a.name}, {"b", nodes[j].name}, {"length", d}});
			++made;
		}
	}
	json applied = nullptr;
	if (apply) {
		std::vector<std::pair<std::string, std::array<float, 3>>> pts;
		for (size_t i = existing; i < nodes.size(); ++i) pts.push_back({nodes[i].name, placed(nodes[i].pos)});
		applied = apply_waypoint_plan(pts, new_edges);
	}
	size_t isolated = 0;
	{
		std::set<std::string> linked;
		for (auto const& [a, b] : new_edges) { linked.insert(a); linked.insert(b); }
		for (size_t i = existing; i < nodes.size(); ++i) if (!linked.count(nodes[i].name)) ++isolated;
	}
	return json {{"proposed_waypoints", points}, {"proposed_edges", edges}, {"count", points.size()}, {"existing_in_range", existing},
	             {"capped", capped}, {"skipped_small_component_cells", skipped_small}, {"proposed_isolated_points", isolated},
	             {"applied", applied}, {"dry_run", !apply},
	             {"limitations", "propozycja z analizy offline (próbkowanie siatki świata): bez wody, drabin, skoków, drzwi i ruchomych obiektów; "
	                             "kierunek punktów domyślny; wymaga przeglądu w grze (hipoteza)"}};
}

} // namespace zenbridge::offline
