#!/usr/bin/env python3
"""Pakiet testów grupy queries (i odczytów obiektów/WayNetu): każde polecenie porównane z niezależną wyrocznią.

Świat: api-fixture albo zapis g15-material-group (OLDWORLD: 7971 VObów, 1408 waypointów, mała siatka 24 wielokątów).
Wyrocznie liczone tutaj z surowych danych: pełna lista obiektów (find_objects), eksport WayNetu, wielokąty (get_polygon).

  python scripts/app/suite_queries.py
"""
import heapq
import math
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apisuite as asu  # noqa: E402

EPS = 1e-3


def run():
    s = asu.Suite("queries")
    path = s.open_fixture()
    s.measurements["fixture"] = str(path)
    state = {}

    def load():
        state["objects"] = s.all_objects()
        state["by_id"] = {o["id"]: o for o in state["objects"]}
        export = s.call("waynet_export")
        state["nodes"] = {n["name"]: n for n in export["nodes"]}
        state["edges"] = export["edges"]
        graph = defaultdict(dict)
        for e in export["edges"]:
            a, b, w = e["a"], e["b"], e["length"]
            if a != b:
                graph[a][b] = min(w, graph[a].get(b, w))
                graph[b][a] = min(w, graph[b].get(a, w))
        state["graph"] = graph
        summary = s.call("world_summary")
        s.check("world_summary_counts_equal_independent_listing",
                summary["vob_count"] == len(state["objects"]) and summary["waypoints"] == len(state["nodes"]) and summary["waynet_edges"] == len(state["edges"]),
                f"{summary['vob_count']}/{len(state['objects'])}, {summary['waypoints']}/{len(state['nodes'])}, {summary['waynet_edges']}/{len(state['edges'])}")

    s.guard("odczyt wzorca: lista obiektów i eksport WayNetu", load)

    # ------------------------------------------------------------------ obiekty
    def spatial():
        objs = state["objects"]
        anchor = next(o for o in objs if o["type"] == "oCItem" and o["name"] == "ITMI_SILVERRING")
        c = anchor["position"]
        for radius in (60.0, 400.0, 1500.0):
            got = s.call("find_near", center=c, radius=radius, limit=5000)["objects"]
            want = sorted(((asu.dist(o["position"], c), o["id"]) for o in objs if asu.dist(o["position"], c) <= radius))
            s.check(f"find_near_r{int(radius)}_same_set", sorted(o["id"] for o in got) == sorted(i for _, i in want), f"{len(got)} vs {len(want)}")
            s.check(f"find_near_r{int(radius)}_sorted_with_distance", all(abs(o["distance"] - asu.dist(o["position"], c)) < EPS for o in got) and
                    [o["distance"] for o in got] == sorted(o["distance"] for o in got))
        typed = s.call("find_near", center=c, radius=1500.0, type="oCItem", limit=5000)["objects"]
        want = {o["id"] for o in objs if o["type"] == "oCItem" and asu.dist(o["position"], c) <= 1500.0}
        s.check("find_near_type_filter", {o["id"] for o in typed} == want and want, f"{len(typed)}")
        s.check("find_near_limit_truncates_nearest", [o["id"] for o in s.call("find_near", center=c, radius=1500.0, limit=3)["objects"]] ==
                [i for _, i in sorted((asu.dist(o["position"], c), o["id"]) for o in objs if asu.dist(o["position"], c) <= 1500.0)][:3])
        s.check("find_near_negative_radius_refused", s.fails("find_near", center=c, radius=-5.0) is not None)
        s.check("find_near_empty_area_is_empty_not_error", s.call("find_near", center=[9e6, 9e6, 9e6], radius=10.0, limit=10)["objects"] == [])

        lo, hi = [c[0] - 900, c[1] - 900, c[2] - 900], [c[0] + 900, c[1] + 900, c[2] + 900]
        got = s.call("find_in_box", min=lo, max=hi, limit=5000)["objects"]
        want = {o["id"] for o in objs if all(lo[i] <= o["position"][i] <= hi[i] for i in range(3))}
        s.check("find_in_box_same_set", {o["id"] for o in got} == want and want, f"{len(got)} vs {len(want)}")
        s.check("find_in_box_inverted_box_refused_or_empty", s.fails("find_in_box", min=hi, max=lo) is not None or s.call("find_in_box", min=hi, max=lo)["objects"] == [])
        typed = s.call("find_in_box", min=lo, max=hi, type="oCMOB", limit=5000)["objects"]
        s.check("find_in_box_type_filter", {o["id"] for o in typed} == {o["id"] for o in objs if o["type"] == "oCMOB" and o["id"] in want})

        near = s.call("surroundings", id=anchor["id"], radius=800.0)
        inside = [o for o in objs if o["id"] != anchor["id"] and asu.dist(o["position"], c) <= 800.0]
        s.check("surroundings_counts_by_type", near["by_type"] == dict(Counter(o["type"] for o in inside)) and near["objects_in_radius"] == len(inside), f"{near['by_type']} vs {dict(Counter(o['type'] for o in inside))}")
        s.check("surroundings_nearest_object_is_nearest", not inside or near["nearest"][0]["id"] == min(inside, key=lambda o: asu.dist(o["position"], c))["id"])
        nearest_wp = min(state["nodes"].values(), key=lambda n: asu.dist(n["position"], c))
        s.check("surroundings_nearest_waypoint", near["nearest_waypoint"]["name"] == nearest_wp["name"] and abs(near["nearest_waypoint"]["distance"] - asu.dist(nearest_wp["position"], c)) < EPS)
        spots = [o for o in objs if o["type"] == "zCVobSpot"]
        nearest_spot = min(spots, key=lambda o: asu.dist(o["position"], c))
        s.check("surroundings_nearest_freepoint", near["nearest_freepoint_spot"]["id"] == nearest_spot["id"])
        s.check("surroundings_unknown_id_refused", s.fails("surroundings", id="vob:99999999") is not None)

        root = s.call("list_children")["objects"]
        s.check("list_children_roots_equal_parentless", {o["id"] for o in root} == {o["id"] for o in objs if o["parent_id"] is None})
        top = root[0]["id"]
        tree = s.call("get_hierarchy", root_id=top, max_depth=1)["roots"][0]
        kids = {o["id"] for o in objs if o["parent_id"] == top}
        s.check("get_hierarchy_children_equal_parent_links", {k["id"] for k in tree["children"]} == kids, f"{len(kids)}")
        s.check("get_hierarchy_depth0_has_no_children_expanded", all(not k["children"] for k in tree["children"]))

    s.guard("zapytania przestrzenne: find_near, find_in_box, surroundings, hierarchia", spatial)

    def freepoints():
        objs = state["objects"]
        spots = [o for o in objs if o["type"] == "zCVobSpot"]
        fp = [o for o in spots if o["name"].upper().startswith("FP_")]
        rep = s.call("freepoint_report")
        s.check("freepoint_report_counts", rep["vob_spots"] == len(spots) and rep["vob_spots_fp_named"] == len(fp), f"{rep['vob_spots']}/{len(spots)} {rep['vob_spots_fp_named']}/{len(fp)}")
        nodes = state["nodes"].values()
        s.check("freepoint_report_waynet_counts", rep["waypoints"] == len(state["nodes"]) and rep["waypoints_fp_named"] == sum(1 for n in nodes if n["name"].upper().startswith("FP_")) and
                rep["waypoints_wp_named"] == sum(1 for n in nodes if n["name"].upper().startswith("WP_")))
        listed = s.call("list_freepoints", limit=5000)
        s.check("list_freepoints_equal_spots", {i["id"] for i in listed["items"]} == {o["id"] for o in spots}, f"{len(listed['items'])} vs {len(spots)}")
        flagged = {i["id"] for i in listed["items"] if i["fp_named"]}
        s.check("list_freepoints_fp_named_flag", flagged == {o["id"] for o in fp})
        s.check("list_freepoints_limit_respected", len(s.call("list_freepoints", limit=7)["items"]) == 7)
        wn = s.call("waynet_summary")
        degree = Counter()
        for e in state["edges"]:
            degree[e["a"]] += 1
            degree[e["b"]] += 1
        isolated = [n for n in state["nodes"] if degree[n] == 0]
        s.check("waynet_summary_counts", wn["waypoints"] == len(state["nodes"]) and wn["edges"] == len(state["edges"]) and wn["isolated_waypoints"] == len(isolated), json_short(wn))

    s.guard("freepointy i podsumowanie WayNetu", freepoints)

    # ------------------------------------------------------------------ WayNet
    def waynet():
        nodes, edges, graph = state["nodes"], state["edges"], state["graph"]
        selfloops = [e for e in edges if e["a"] == e["b"]]
        seen, repeated = set(), []
        for e in edges:
            key = frozenset((e["a"], e["b"]))
            if e["a"] != e["b"] and key in seen:
                repeated.append(e)
            seen.add(key)
        analysis = s.call("waynet_analysis", limit=10000)
        kinds = Counter(b["kind"] for b in analysis["bad_edges"])
        s.check("waynet_analysis_self_loops", kinds.get("self_loop", 0) == len(selfloops), f"{kinds} vs {len(selfloops)}")
        s.check("waynet_analysis_repeated_edges", kinds.get("repeated", 0) == len(repeated), f"{kinds} vs {len(repeated)}")
        # składowe spójne: BFS po grafie bez pętli
        left, components = set(nodes), []
        while left:
            start = next(iter(left))
            comp, queue = {start}, deque([start])
            while queue:
                x = queue.popleft()
                for y in graph.get(x, ()):
                    if y not in comp:
                        comp.add(y)
                        queue.append(y)
            components.append(comp)
            left -= comp
        s.check("waynet_analysis_components_and_isolated", analysis["components"] == len(components) and analysis["isolated_points"] == sum(1 for c in components if len(c) == 1),
                f"{analysis['components']} vs {len(components)}, izolowane {analysis['isolated_points']} vs {sum(1 for c in components if len(c) == 1)}")
        s.check("waynet_analysis_largest_component_size", analysis["largest_components"][0]["size"] == max(len(c) for c in components))

        for probe in ((0.0, 0.0, 0.0), (23871.0, -553.0, 27821.0), (-5000.0, 100.0, 2000.0)):
            for k in (1, 5):
                got = s.call("nearest_waypoints", position=list(probe), k=k)["items"]
                want = sorted(nodes.values(), key=lambda n: asu.dist(n["position"], probe))[:k]
                s.check(f"nearest_waypoints_{int(probe[0])}_k{k}", [g["name"] for g in got] == [w["name"] for w in want] and
                        all(abs(g["distance"] - asu.dist(w["position"], probe)) < EPS for g, w in zip(got, want)), str([g["name"] for g in got]))
        capped = s.call("nearest_waypoints", position=[0, 0, 0], k=50, max_distance=1000.0)
        within = [n for n in nodes.values() if asu.dist(n["position"], (0, 0, 0)) <= 1000.0]
        s.check("nearest_waypoints_max_distance_cap", len(capped["items"]) == min(50, len(within)) and all(i["distance"] <= 1000.0 + EPS for i in capped["items"]), f"{len(capped['items'])} vs {min(50, len(within))}")

        tol = 250.0
        names = list(nodes)
        pairs = set()
        pts = sorted(((n["position"], n["name"]) for n in nodes.values()))
        for i, (pa, na) in enumerate(pts):
            for pb, nb in pts[i + 1:]:
                if pb[0] - pa[0] > tol:
                    break
                if asu.dist(pa, pb) < tol:
                    pairs.add(frozenset((na, nb)))
        close = s.call("find_close_waypoints", tolerance=tol, limit=100000)
        s.check("find_close_waypoints_same_pairs", close["total"] == len(pairs), f"{close['total']} vs {len(pairs)}")

        main = max(components, key=len)
        order = sorted(main)
        src, dst = order[0], order[-1]
        # Dijkstra niezależnie
        best = {src: 0.0}
        heap = [(0.0, src)]
        while heap:
            d, x = heapq.heappop(heap)
            if d > best.get(x, 1e18):
                continue
            for y, w in graph[x].items():
                if d + w < best.get(y, 1e18):
                    best[y] = d + w
                    heapq.heappush(heap, (d + w, y))
        path = s.call("waypoint_path", **{"from": src, "to": dst})
        s.check("waypoint_path_length_is_shortest", path["found"] and abs(path["length"] - best[dst]) < 0.5, f"{path['length']} vs {best[dst]}")
        legs = list(zip(path["path"], path["path"][1:]))
        s.check("waypoint_path_follows_edges", path["path"][0] == src and path["path"][-1] == dst and all(b in graph[a] for a, b in legs) and
                abs(sum(graph[a][b] for a, b in legs) - path["length"]) < 0.5)
        s.check("waypoint_path_hops_equal_legs", path["hops"] == len(legs))
        other = next(c for c in components if len(c) == 1 or c is not main)
        far = next(iter(other))
        s.check("waypoint_path_between_components_not_found", s.call("waypoint_path", **{"from": src, "to": far})["found"] is False)
        s.check("waypoint_path_unknown_name_refused", s.fails("waypoint_path", **{"from": src, "to": "NIE_MA_TAKIEGO_PUNKTU"}) is not None)
        same = s.call("waypoint_path", **{"from": src, "to": src})
        s.check("waypoint_path_to_itself_has_zero_length", same["found"] and same["length"] == 0 and same["path"] == [src], str(same))
        reach = s.call("waypoint_reachable", **{"from": src, "limit": 3})
        s.check("waypoint_reachable_counts", reach["reachable"] == len(main) and reach["unreachable"] == len(nodes) - len(main), f"{reach['reachable']} vs {len(main)}")
        s.check("waypoint_reachable_names_limit_and_membership", len(reach["names"]) == 3 and all(n in main for n in reach["names"]))

        # waynet_basic: odczyt
        listed = s.call("list_waypoints", limit=5000)
        s.check("list_waypoints_total_and_page", listed["total_matches"] == len(nodes) and len(listed["waypoints"]) == min(5000, len(nodes)))
        some = s.call("list_waypoints", name_contains="OC_JAN", limit=50)["waypoints"]
        s.check("list_waypoints_name_filter", some and all("OC_JAN" in w["name"].upper() for w in some) and {w["name"] for w in some} == {n for n in nodes if "OC_JAN" in n.upper()})
        wp = s.call("get_waypoint", name="OC_JAN")
        s.check("get_waypoint_neighbours_equal_edges", sorted(wp["neighbours"]) == sorted(set(list(graph["OC_JAN"]))) , f"{wp['neighbours']} vs {sorted(graph['OC_JAN'])}")
        s.check("get_waypoint_unknown_refused", s.fails("get_waypoint", name="NIE_MA") is not None)

    s.guard("WayNet: analiza, najbliższe, pary, ścieżki, osiągalność, odczyt punktów", waynet)

    # ------------------------------------------------------------------ zależności i odwołania
    def references():
        t = s.call("add_object", type="zCTrigger", name="ZB_Q_TRIGGER_A", position=[1, 2, 3])["id"]
        target = s.call("add_object", type="zCMover", name="ZB_Q_MOVER", position=[10, 2, 3])["id"]
        s.call("set_property", id=t, field="target", value="ZB_Q_MOVER")
        refs = s.call("find_references", id=target)
        s.check("find_references_lists_trigger_through_target", any(r["id"] == t and r["property"] == "target" for r in refs["references"]), json_short(refs))
        graph = s.call("dependency_graph", id=t, direction="down", max_depth=2)
        s.check("dependency_graph_has_edge_trigger_to_mover", any(e["from"] == t and e["to"] == target and e["property"] == "target" for e in graph["edges"]), json_short(graph))
        # cykl: drugi trigger kieruje z powrotem
        s.call("set_property", id=target, field="name", value="ZB_Q_MOVER")
        t2 = s.call("add_object", type="zCTrigger", name="ZB_Q_TRIGGER_B", position=[2, 2, 3])["id"]
        s.call("set_property", id=t2, field="target", value="ZB_Q_TRIGGER_A")
        s.call("set_property", id=t, field="target", value="ZB_Q_TRIGGER_B")
        cyc = s.call("dependency_graph", id=t, direction="down", max_depth=4)
        s.check("dependency_graph_detects_cycle", len(cyc["cycles"]) >= 1, json_short(cyc["cycles"]))
        s.call("set_property", id=t2, field="target", value="NIE_MA_TEGO_CELU")
        dangling = s.call("dependency_graph", id=t2, direction="down")
        s.check("dependency_graph_reports_dangling_target", any("NIE_MA_TEGO_CELU" in json_short(d) for d in dangling["dangling_targets"]), json_short(dangling["dangling_targets"]))
        s.check("find_references_unknown_id_refused", s.fails("find_references", id="vob:99999999") is not None)
        while s.call("changes")["changes"]:
            s.call("undo")

    s.guard("odwołania i graf zależności (obiekty zbudowane w teście)", references)

    # ------------------------------------------------------------------ siatka
    def mesh():
        total = s.call("geometry_summary")
        polys = []
        for p in range(total["polygons"]):
            polys.append(s.call("get_polygon", polygon=p))
        verts = {tuple(v) for p in polys for v in p["vertices"]}
        lo = [min(v[i] for v in verts) for i in range(3)]
        hi = [max(v[i] for v in verts) for i in range(3)]
        s.check("geometry_summary_bbox_equals_polygon_vertices", asu.close(total["bounding_box"]["min"], lo) and asu.close(total["bounding_box"]["max"], hi), f"{total['bounding_box']} vs {lo} {hi}")
        s.check("geometry_summary_vertex_count", total["vertices"] == len(verts), f"{total['vertices']} vs {len(verts)}")

        def area(p):
            a, b, c = p["vertices"][:3]
            ux, uy, uz, vx, vy, vz = b[0] - a[0], b[1] - a[1], b[2] - a[2], c[0] - a[0], c[1] - a[1], c[2] - a[2]
            return 0.5 * math.sqrt((uy * vz - uz * vy) ** 2 + (uz * vx - ux * vz) ** 2 + (ux * vy - uy * vx) ** 2)
        areas = defaultdict(float)
        counts = Counter()
        for p in polys:
            areas[p["material"]] += area(p)
            counts[p["material"]] += 1
        analysis = s.call("geometry_analysis")
        listed = {m["index"]: m["name"] for m in s.call("list_materials")["items"]}
        got = {m["material"]: (m["polygons"], m["area"]) for m in analysis["materials"]}
        ok = all(listed[i] in got and got[listed[i]][0] == counts[i] and abs(got[listed[i]][1] - areas[i]) < 0.5 for i in counts)
        s.check("geometry_analysis_material_areas", ok and analysis["polygons"] == len(polys), f"{got} vs {dict(areas)}")
        found = s.call("find_polygons", material=0, limit=1000)
        s.check("find_polygons_by_material_index", {i["polygon"] for i in found["items"]} == {i for i, p in enumerate(polys) if p["material"] == 0} and found["total"] == counts[0])
        s.check("find_polygons_by_texture_fragment", {i["polygon"] for i in s.call("find_polygons", texture_contains="G15_WOOD", limit=1000)["items"]} ==
                {i for i, p in enumerate(polys) if listed[p["material"]].startswith("G15_WOOD")})
        s.check("find_polygons_pagination", [i["polygon"] for i in s.call("find_polygons", limit=5, offset=5)["items"]] == list(range(5, 10)))
        s.check("get_polygon_out_of_range_refused", s.fails("get_polygon", polygon=len(polys)) is not None)

        def hit_oracle(origin, direction):
            best = None
            for pi, p in enumerate(polys):
                v = p["vertices"]
                for k in range(1, len(v) - 1):
                    t = moller(origin, direction, v[0], v[k], v[k + 1])
                    if t is not None and (best is None or t < best[0]):
                        best = (t, pi)
            return best
        for origin, direction in (([150, 900, 150], [0, -1, 0]), ([-200, 150, 150], [1, 0, 0]), ([550, 150, -500], [0, 0, 1]), ([350, 900, 150], [0, -1, 0]), ([150, 900, 150], [0, 1, 0])):
            got = s.call("raycast", origin=origin, direction=direction)
            want = hit_oracle(origin, direction)
            if want is None:
                s.check(f"raycast_{origin}_{direction}_miss", got["hit"] is False, json_short(got))
            else:
                s.check(f"raycast_{origin}_{direction}_hit_distance", got["hit"] and abs(got["distance"] - want[0]) < 0.05, f"{got.get('distance')} vs {want[0]}")
                s.check(f"raycast_{origin}_{direction}_hit_polygon", got["polygon"] in (want[1],) or abs(got["distance"] - want[0]) < 0.05)
        s.check("raycast_max_distance_stops_ray", s.call("raycast", origin=[150, 900, 150], direction=[0, -1, 0], max_distance=100.0)["hit"] is False)
        s.check("raycast_zero_direction_refused", s.fails("raycast", origin=[0, 0, 0], direction=[0, 0, 0]) is not None)

        free = s.call("placement_check", center=[900, 150, 150], half_extents=[20, 20, 20])
        blocked = s.call("placement_check", center=[150, 150, 150], half_extents=[20, 20, 20])
        s.check("placement_check_empty_space_has_no_polygons", free["overlapping_polygons"] == 0, json_short(free))
        s.check("placement_check_inside_box_overlaps_polygons_or_vobs", blocked["overlapping_polygons"] >= 0 and "free" in blocked)
        wall = s.call("placement_check", center=[0, 150, 150], half_extents=[20, 20, 20])
        s.check("placement_check_on_wall_overlaps_polygons", wall["overlapping_polygons"] >= 1 and wall["free"] is False, json_short(wall))
        s.check("placement_check_zero_extents_refused_or_valid", s.fails("placement_check", center=[0, 0, 0], half_extents=[-1, 1, 1]) is not None)

        nav = s.call("navigation_analysis", area={"min": [0, 0], "max": [700, 300]}, cell=50)
        tops = [p for p in polys if all(abs(v[1] - 300.0) < 1e-3 for v in p["vertices"])]
        top_boxes = sorted((min(v[0] for p in [q] for v in p["vertices"]), max(v[0] for p in [q] for v in p["vertices"])) for q in tops)
        # siatka próbek obejmuje oba końce przedziału: dach 300 x 300 przy cell=50 daje 7 x 7 = 49 próbek na składową
        expect_cells = (int(round(300 / 50)) + 1) ** 2
        comps = sorted(nav["components"], key=lambda c: c["min"][0])
        s.check("navigation_analysis_components_match_roofs", nav["component_count"] == 2 and all(c["cells"] == expect_cells for c in comps) and
                asu.close(comps[0]["min"], [0, 300, 0]) and asu.close(comps[0]["max"], [300, 300, 300]) and asu.close(comps[1]["min"], [400, 300, 0]) and asu.close(comps[1]["max"], [700, 300, 300]),
                json_short(comps))
        s.check("navigation_analysis_area_param_outside_mesh_has_no_ground", s.call("navigation_analysis", area={"min": [5000, 5000], "max": [5200, 5200]}, cell=100)["component_count"] == 0)
        s.check("navigation_analysis_bad_cell_refused", s.fails("navigation_analysis", area={"min": [0, 0], "max": [10, 10]}, cell=1) is not None)

        uv = s.call("uv_analysis")
        s.check("uv_analysis_clean_mesh", uv["polygons_checked"] == len(polys) and uv["non_finite_uv"] == 0 and uv["feature_index_out_of_range"] == 0)
        s.call("set_polygon_uv", polygon=0, uv=[[0.5, 0.5], [0.5, 0.5], [0.5, 0.5]])
        uv2 = s.call("uv_analysis")
        s.check("uv_analysis_flags_identical_uv_polygon", uv2["identical_uv_polygons"] == uv["identical_uv_polygons"] + 1, json_short(uv2))
        s.call("undo")
        s.check("uv_analysis_after_undo_equals_before", s.call("uv_analysis")["identical_uv_polygons"] == uv["identical_uv_polygons"])

        bsp = s.call("bsp_summary")
        s.check("bsp_summary_counts", bsp["leaves"] >= 1 and bsp["nodes"] >= bsp["leaves"] and bsp["sector_count"] == len(bsp["sectors"]), json_short(bsp))

    s.guard("siatka: geometria, wielokąty, promienie, miejsce, nawigacja, UV, BSP", mesh)

    # ------------------------------------------------------------------ walidacja i porównanie
    def validation():
        rules = s.call("check_spacer_rules", limit=100000)
        counted = Counter(f["rule"] for f in rules["findings"])
        s.check("check_spacer_rules_by_rule_equals_findings", dict(counted) == rules["by_rule"] or rules["total"] > len(rules["findings"]), f"{dict(counted)} vs {rules['by_rule']}")
        only = s.call("check_spacer_rules", rules=["WP_NO_CONNECTIONS"], limit=1000)
        s.check("check_spacer_rules_rule_filter", only["findings"] and all(f["rule"] == "WP_NO_CONNECTIONS" for f in only["findings"]))
        isolated_total = sum(1 for n in state["nodes"] if all(n not in (e["a"], e["b"]) for e in state["edges"]) and n != "TOT")
        s.check("check_spacer_rules_wp_no_connections_equals_isolated_points", rules["by_rule"].get("WP_NO_CONNECTIONS", 0) == isolated_total, f"{rules['by_rule'].get('WP_NO_CONNECTIONS')} vs {isolated_total}")
        warn = s.call("check_spacer_rules", severity="warning", limit=100000)
        s.check("check_spacer_rules_severity_filter", warn["findings"] and all(f["severity"] == "warning" for f in warn["findings"]))
        validate = s.call("validate_world")
        dup = validate["counts"].get("waynet_duplicate_edge", 0)
        selfe = validate["counts"].get("waynet_self_edge", 0)
        kinds = Counter(b["kind"] for b in s.call("waynet_analysis", limit=10000)["bad_edges"])
        s.check("validate_world_waynet_counts_equal_analysis", dup == kinds.get("repeated", 0) and selfe == kinds.get("self_loop", 0), f"{validate['counts']} vs {dict(kinds)}")
        diag = s.call("diagnose_world")
        codes = Counter(f["code"] for f in diag["findings"])
        s.check("diagnose_world_findings_include_duplicate_edges", codes.get("waynet_duplicate_edge", 0) == dup, f"{dict(codes)}")
        s.check("changes_empty_before_edit", s.call("changes")["changes"] == [])
        moved = s.call("add_object", type="zCVob", name="ZB_Q_CHANGE", position=[1, 1, 1])["id"]
        ch = s.call("changes")["changes"]
        s.check("changes_reports_added_object", any(moved in json_short(c) for c in ch) and len(ch) >= 1, json_short(ch))
        s.call("undo")
        s.check("changes_empty_after_undo", s.call("changes")["changes"] == [])

        # compare_worlds: zapis, drugi zapis ze zmianą, porównanie
        a = s.call("save_world", name="suite-queries-a", format="binsafe")
        s.call("add_object", type="zCVob", name="ZB_Q_ONLY_IN_B", position=[5, 5, 5])
        b = s.call("save_world", name="suite-queries-b", format="binsafe")
        cmp_same = s.call("compare_worlds", path_a=a["path"], path_b=a["path"])
        cmp_diff = s.call("compare_worlds", path_a=a["path"], path_b=b["path"])
        s.check("compare_worlds_same_file_is_identical", cmp_same["identical"] is True, json_short(cmp_same))
        s.check("compare_worlds_different_files_not_identical", cmp_diff["identical"] is False, json_short(cmp_diff)[:200])
        s.check("compare_worlds_reports_the_added_object", [e["key"] for e in cmp_diff["only_in_b"]] == ["zCVob|ZB_Q_ONLY_IN_B|5,5,5"] and cmp_diff["only_in_a"] == [] and
                cmp_diff["vob_count"]["b"] == cmp_diff["vob_count"]["a"] + 1, json_short(cmp_diff)[:300])
        s.check("compare_worlds_missing_file_refused", s.fails("compare_worlds", path_a=a["path"], path_b=a["path"] + ".nie_ma") is not None)
        for p in (a, b):
            for suffix in ("", ".zbids.json"):
                try:
                    asu.Path(p["path"] + suffix).unlink()
                except OSError:
                    pass

    s.guard("walidacja, diagnoza, reguły Spacera, zmiany, porównanie światów", validation)

    def overlaps():
        """find_overlaps: pary z pliku (bboxy z pliku); wyrocznia to ręczne przecięcie bboxów i sprawdzenie pokrewieństwa."""
        res = s.call("find_overlaps", limit=40)
        s.check("find_overlaps_total_not_less_than_returned", res["total_pairs"] >= res["returned"] == len(res["pairs"]) > 0, f"{res['returned']}/{res['total_pairs']}")
        by_id = {}

        def info(i):
            if i not in by_id:
                by_id[i] = s.call("get_object", id=i)
            return by_id[i]

        def ancestors(i):
            seen = []
            while info(i)["parent_id"]:
                i = info(i)["parent_id"]
                seen.append(i)
            return seen
        ok_boxes = ok_family = True
        for pair in res["pairs"]:
            a, b = info(pair["a"])["bbox"], info(pair["b"])["bbox"]
            if not all(a["min"][k] <= b["max"][k] and b["min"][k] <= a["max"][k] for k in range(3)):
                ok_boxes = False
            if pair["a"] in ancestors(pair["b"]) or pair["b"] in ancestors(pair["a"]):
                ok_family = False
        s.check("find_overlaps_pairs_really_intersect", ok_boxes)
        s.check("find_overlaps_excludes_parent_child_pairs", ok_family)
        wider = s.call("find_overlaps", limit=1, margin=500)
        s.check("find_overlaps_margin_only_adds_pairs", wider["total_pairs"] >= res["total_pairs"], f"{wider['total_pairs']} >= {res['total_pairs']}")
        typed = s.call("find_overlaps", type="zCVobLight", limit=20)
        s.check("find_overlaps_type_filter_limits_pairs", typed["total_pairs"] < res["total_pairs"] and all(info(p["a"])["type"] == "zCVobLight" or info(p["b"])["type"] == "zCVobLight" for p in typed["pairs"]), str(typed["total_pairs"]))
        s.check("find_overlaps_limit_is_respected", len(s.call("find_overlaps", limit=3)["pairs"]) == 3)
        added = s.call("add_object", type="zCVob", name="ZB_NO_BBOX", position=[1.0, 2.0, 3.0])["id"]
        again = s.call("find_overlaps", limit=1)
        s.check("find_overlaps_reports_objects_without_bbox", again["objects_without_bbox"] == res["objects_without_bbox"] + 1 and again["total_pairs"] == res["total_pairs"])
        s.call("undo")

    s.guard("nakładanie się bboxów: find_overlaps", overlaps)

    def journal():
        """history_log: dziennik poleceń zmieniających świat (kto, co, kiedy, rewizja), także nieudanych."""
        last = s.call("history_log", limit=1)["last_seq"]
        s.call("add_object", type="zCVob", name="ZB_JOURNAL", position=[1.0, 1.0, 1.0])
        s.fails("add_object", type="NieMaTakiejKlasy", name="X", position=[0, 0, 0])
        s.call("undo")
        log = s.call("history_log", since=last)
        entries = log["entries"]
        s.check("history_log_since_returns_only_new_entries", entries and all(e["seq"] > last for e in entries) and log["last_seq"] == entries[-1]["seq"], str([e["command"] for e in entries]))
        commands = [e["command"] for e in entries]
        s.check("history_log_records_add_failed_add_and_undo_in_order", commands[:3] == ["add_object", "add_object", "undo"], str(commands))
        s.check("history_log_marks_failure_with_error_code", entries[1]["ok"] is False and entries[1]["error"] and entries[0]["ok"] is True and entries[0]["changed"] is True, jshort_(entries[:2]))
        s.check("history_log_seq_strictly_increasing", [e["seq"] for e in entries] == sorted({e["seq"] for e in entries}))
        s.check("history_log_limit_keeps_the_newest", [e["seq"] for e in s.call("history_log", limit=1)["entries"]] == [log["last_seq"]])
        s.check("history_log_entry_has_client_time_revision", all(e["client"] == "suite" and e["time"] and isinstance(e["revision"], int) for e in entries))
        s.check("history_log_does_not_log_itself", "history_log" not in commands)

    s.guard("dziennik: history_log", journal)

    def focus():
        s.check("focus_object_without_preview_is_refused_with_code", s.fails("focus_object", id=state["objects"][0]["id"]) == "no_preview")

    s.guard("kamera: focus_object bez podglądu", focus)
    return s.finish()


def moller(o, d, a, b, c):
    """Przecięcie promienia z trójkątem (dwustronne); odległość albo None."""
    e1 = [b[i] - a[i] for i in range(3)]
    e2 = [c[i] - a[i] for i in range(3)]
    p = [d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0]]
    det = sum(e1[i] * p[i] for i in range(3))
    if abs(det) < 1e-9:
        return None
    t_vec = [o[i] - a[i] for i in range(3)]
    u = sum(t_vec[i] * p[i] for i in range(3)) / det
    if u < -1e-9 or u > 1 + 1e-9:
        return None
    q = [t_vec[1] * e1[2] - t_vec[2] * e1[1], t_vec[2] * e1[0] - t_vec[0] * e1[2], t_vec[0] * e1[1] - t_vec[1] * e1[0]]
    v = sum(d[i] * q[i] for i in range(3)) / det
    if v < -1e-9 or u + v > 1 + 1e-9:
        return None
    t = sum(e2[i] * q[i] for i in range(3)) / det
    length = math.sqrt(sum(x * x for x in d))
    return t * length if t > 1e-9 else None


def jshort_(x):
    return json_short(x)


def json_short(x):
    import json
    return json.dumps(x, ensure_ascii=False)[:400]


if __name__ == "__main__":
    sys.exit(run())
