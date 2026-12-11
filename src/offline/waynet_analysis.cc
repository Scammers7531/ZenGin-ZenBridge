#include "offline/waynet_analysis.hh"

#include "offline/errors.hh"

#include <algorithm>
#include <cmath>
#include <map>
#include <queue>
#include <set>
#include <unordered_map>

namespace zenbridge::offline {
using json = nlohmann::json;
using zenkit::WayPoint;

namespace {
double dist(const WayPoint& a, const WayPoint& b) {
	double dx = double(a.position.x) - b.position.x, dy = double(a.position.y) - b.position.y,
	       dz = double(a.position.z) - b.position.z;
	return std::sqrt(dx * dx + dy * dy + dz * dz);
}
json vec(const zenkit::Vec3& v) { return json::array({v.x, v.y, v.z}); }

struct Graph {
	std::vector<const WayPoint*> nodes;
	std::unordered_map<const WayPoint*, size_t> index;
	std::vector<std::vector<size_t>> adj;
	std::multimap<std::string, size_t> by_name;

	explicit Graph(const zenkit::WayNet& net) {
		for (auto const& p : net.points) {
			if (!p || index.count(p.get())) continue;
			index[p.get()] = nodes.size();
			by_name.emplace(p->name, nodes.size());
			nodes.push_back(p.get());
		}
		adj.resize(nodes.size());
		for (auto const& e : net.edges) {
			if (!e.first || !e.second || e.first == e.second) continue;
			auto a = index.find(e.first.get());
			auto b = index.find(e.second.get());
			if (a == index.end() || b == index.end()) continue;
			adj[a->second].push_back(b->second);
			adj[b->second].push_back(a->second);
		}
	}
	size_t find(const std::string& name) const {
		auto it = by_name.find(name);
		if (it == by_name.end()) throw OfflineError("unknown_waypoint", "nieznany waypoint", {{"name", name}});
		return it->second;
	}
};
} // namespace

json analyze_waynet(const zenkit::WayNet& net, size_t limit) {
	Graph g(net);
	std::map<std::string, size_t> counts;
	for (auto const& p : net.points) {
		if (p) counts[p->name]++;
	}
	json duplicates = json::array();
	for (auto const& [n, c] : counts) {
		if (c > 1 && duplicates.size() < limit) duplicates.push_back({{"name", n}, {"count", c}});
	}
	size_t dup_total = 0;
	for (auto const& [n, c] : counts) dup_total += c > 1 ? 1 : 0;

	size_t null_edges = 0, self_loops = 0, repeated = 0, dangling = 0, zero_len = 0;
	std::set<std::pair<const WayPoint*, const WayPoint*>> seen;
	json bad = json::array();
	for (size_t i = 0; i < net.edges.size(); ++i) {
		auto const& e = net.edges[i];
		const char* kind = nullptr;
		if (!e.first || !e.second) {
			++null_edges;
			kind = "null";
		} else if (e.first == e.second) {
			++self_loops;
			kind = "self_loop";
		} else if (!g.index.count(e.first.get()) || !g.index.count(e.second.get())) {
			++dangling;
			kind = "dangling";
		} else {
			const WayPoint* lo = e.first.get();
			const WayPoint* hi = e.second.get();
			if (std::less<const WayPoint*> {}(hi, lo)) std::swap(lo, hi);
			if (!seen.insert({lo, hi}).second) {
				++repeated;
				kind = "repeated";
			} else if (dist(*e.first, *e.second) < 1e-6) {
				++zero_len;
				kind = "zero_length";
			}
		}
		if (kind && bad.size() < limit) {
			bad.push_back({{"index", i}, {"kind", kind}, {"a", e.first ? e.first->name : ""}, {"b", e.second ? e.second->name : ""}});
		}
	}

	// Składowe spójne (BFS po indeksach).
	std::vector<int> comp(g.nodes.size(), -1);
	std::vector<std::vector<size_t>> comps;
	for (size_t s = 0; s < g.nodes.size(); ++s) {
		if (comp[s] != -1) continue;
		int id = static_cast<int>(comps.size());
		comps.emplace_back();
		std::queue<size_t> q;
		q.push(s);
		comp[s] = id;
		while (!q.empty()) {
			auto u = q.front();
			q.pop();
			comps[static_cast<size_t>(id)].push_back(u);
			for (auto v : g.adj[u]) {
				if (comp[v] == -1) {
					comp[v] = id;
					q.push(v);
				}
			}
		}
	}
	std::vector<size_t> order(comps.size());
	for (size_t i = 0; i < order.size(); ++i) order[i] = i;
	std::sort(order.begin(), order.end(), [&](size_t a, size_t b) { return comps[a].size() > comps[b].size(); });
	json comp_json = json::array();
	size_t isolated = 0;
	for (auto const& c : comps) isolated += c.size() == 1 && g.adj[c[0]].empty() ? 1 : 0;
	for (size_t k = 0; k < order.size() && comp_json.size() < limit; ++k) {
		auto const& c = comps[order[k]];
		json names = json::array();
		for (size_t i = 0; i < c.size() && i < 10; ++i) names.push_back(g.nodes[c[i]]->name);
		comp_json.push_back({{"size", c.size()}, {"sample", names}});
	}
	return json {{"waypoints", net.points.size()}, {"edges", net.edges.size()},
	             {"duplicate_names", dup_total}, {"duplicates", duplicates},
	             {"null_edges", null_edges}, {"self_loops", self_loops}, {"repeated_edges", repeated},
	             {"dangling_edges", dangling}, {"zero_length_edges", zero_len}, {"bad_edges", bad},
	             {"isolated_points", isolated}, {"components", comps.size()}, {"largest_components", comp_json},
	             {"note", "analiza grafu, nie nawigacji ZenGin; znaczenie krawędzi w silniku niepotwierdzone"}};
}

json nearest_waypoints(const zenkit::WayNet& net, const std::array<float, 3>& pos, size_t k, float max_distance) {
	for (float c : pos) {
		if (!std::isfinite(c)) throw OfflineError("invalid_params", "pozycja musi być skończona");
	}
	std::vector<std::pair<double, const WayPoint*>> all;
	for (auto const& p : net.points) {
		if (!p) continue;
		double dx = double(p->position.x) - pos[0], dy = double(p->position.y) - pos[1], dz = double(p->position.z) - pos[2];
		double d = std::sqrt(dx * dx + dy * dy + dz * dz);
		if (max_distance >= 0 && d > max_distance) continue;
		all.push_back({d, p.get()});
	}
	size_t take = std::min(k, all.size());
	std::partial_sort(all.begin(), all.begin() + static_cast<std::ptrdiff_t>(take), all.end(),
	                  [](auto const& a, auto const& b) { return a.first < b.first; });
	json items = json::array();
	for (size_t i = 0; i < take; ++i) {
		items.push_back({{"name", all[i].second->name}, {"distance", all[i].first}, {"position", vec(all[i].second->position)}});
	}
	return json {{"total_in_range", all.size()}, {"returned", items.size()}, {"items", items}};
}

json waypoint_path(const zenkit::WayNet& net, const std::string& from, const std::string& to) {
	Graph g(net);
	size_t s = g.find(from), t = g.find(to);
	const double inf = 1e300;
	std::vector<double> d(g.nodes.size(), inf);
	std::vector<long> prev(g.nodes.size(), -1);
	using Item = std::pair<double, size_t>;
	std::priority_queue<Item, std::vector<Item>, std::greater<Item>> q;
	d[s] = 0;
	q.push({0, s});
	while (!q.empty()) {
		auto [du, u] = q.top();
		q.pop();
		if (du > d[u]) continue;
		if (u == t) break;
		for (auto v : g.adj[u]) {
			double nd = du + dist(*g.nodes[u], *g.nodes[v]);
			if (nd < d[v]) {
				d[v] = nd;
				prev[v] = static_cast<long>(u);
				q.push({nd, v});
			}
		}
	}
	if (d[t] >= inf) return json {{"found", false}, {"from", from}, {"to", to}};
	json names = json::array();
	for (long v = static_cast<long>(t); v != -1; v = prev[static_cast<size_t>(v)]) names.push_back(g.nodes[static_cast<size_t>(v)]->name);
	std::reverse(names.begin(), names.end());
	return json {{"found", true}, {"length", d[t]}, {"hops", names.size() - 1}, {"path", names}};
}

json waypoint_reachable(const zenkit::WayNet& net, const std::string& from, size_t limit) {
	Graph g(net);
	size_t s = g.find(from);
	std::vector<char> seen(g.nodes.size(), 0);
	std::queue<size_t> q;
	q.push(s);
	seen[s] = 1;
	size_t count = 0;
	json names = json::array();
	while (!q.empty()) {
		auto u = q.front();
		q.pop();
		++count;
		if (names.size() < limit) names.push_back(g.nodes[u]->name);
		for (auto v : g.adj[u]) {
			if (!seen[v]) {
				seen[v] = 1;
				q.push(v);
			}
		}
	}
	return json {{"from", from}, {"reachable", count}, {"unreachable", g.nodes.size() - count}, {"names", names}};
}

json export_waynet(const zenkit::WayNet& net) {
	json nodes = json::array(), edges = json::array();
	for (auto const& p : net.points) {
		if (!p) continue;
		nodes.push_back({{"name", p->name}, {"position", vec(p->position)}, {"direction", vec(p->direction)},
		                 {"in_main_list", p->free_point}, {"water_depth", p->water_depth}, {"under_water", p->under_water}});
	}
	for (auto const& e : net.edges) {
		if (!e.first || !e.second) continue;
		edges.push_back({{"a", e.first->name}, {"b", e.second->name}, {"length", dist(*e.first, *e.second)}});
	}
	return json {{"format", "zenbridge-waynet-1"}, {"nodes", nodes}, {"edges", edges}};
}

} // namespace zenbridge::offline
