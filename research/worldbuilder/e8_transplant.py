#!/usr/bin/env python3
"""E8: budynek z OLDWORLD przeniesiony do nowego świata razem z obiektami, WayNetem, sektorem i materiałami.

Fragment wybiera algorytm: sektor łączący się tylko z zewnętrzem, niezbyt duży, z obiektami w środku. Teren pod nim i dookoła nie jest kopiowany.
"""
import json
import math
import sys
import time

from e2_island import GAME, Run, shot
from wb.client import ROOT, ApiError, ZenBridge
from wb.knowledge import split_material
from wb.mesh import Mesh, clip, footprint_planes, newell, subtract_prism
from pathlib import Path

WORLD = Path(GAME).parents[2] / "sandbox/worlds/extracted-gothicvdfs/Worlds_Addon/_WORK/DATA/WORLDS/OLDWORLD/OLDWORLD.ZEN"
GROUND = ("GRASS", "GROUND", "WASTELAND", "TRANS", "PATH", "MOUNTAIN", "ROCK", "FOREST", "GREENSTONES", "DIRT", "SNOW")
MARGIN = 140.0


def pages(zb, command, key, **params):
    out, offset = [], 0
    while True:
        page = zb.call(command, limit=1000, offset=offset, **params)
        out += page[key]
        offset += len(page[key])
        if not page["has_more"]:
            return out


def sector_boxes(zb):
    """Prostopadłościany sektorów z siatki skompilowanej (materiały S:<sektor>_)."""
    obj = ROOT / "sandbox/zenbridge/exports/wb-sectors.obj"
    zb.call("export_mesh_obj", output=obj.name, normals=False, uv=False)
    verts, boxes, sector, links = [], {}, None, {}
    try:
        with open(obj, encoding="latin-1") as f:
            for line in f:
                if line.startswith("v "):
                    verts.append(tuple(map(float, line.split()[1:4])))
                elif line.startswith("usemtl"):
                    kind, sector, _ = split_material(line.split(None, 1)[1].strip())
                    if kind == "P":
                        links.setdefault(sector[0], set()).add(sector[1])
                        links.setdefault(sector[1], set()).add(sector[0])
                    sector = sector if kind == "S" else None
                elif sector and line.startswith("f "):
                    for c in line.split()[1:]:
                        p = verts[int(c.split("/")[0]) - 1]
                        lo, hi = boxes.setdefault(sector, ([math.inf] * 3, [-math.inf] * 3))
                        for a in range(3):
                            lo[a], hi[a] = min(lo[a], p[a]), max(hi[a], p[a])
    finally:
        obj.unlink(missing_ok=True)
        obj.with_suffix(".mtl").unlink(missing_ok=True)
    return boxes, links


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    run = Run("e8")
    with ZenBridge() as zb:
        try:
            zb.call("open_world", path=str(WORLD), discard=True)
            boxes, links = sector_boxes(zb)
            objects = pages(zb, "find_objects", "objects")
            net = zb.call("waynet_export")
            choices = []
            for name, (lo, hi) in boxes.items():
                size = [hi[a] - lo[a] for a in range(3)]
                if links.get(name) != {""} or max(size[0], size[2]) > 1700 or size[1] > 800:
                    continue
                inside = [o for o in objects if all(lo[a] - 20 <= o["position"][a] <= hi[a] + 20 for a in range(3)) and o["type"] != "zCVobLevelCompo"]
                sky = zb.call("raycast", origin=[(lo[0] + hi[0]) / 2 + 3, hi[1] + 1500, (lo[2] + hi[2]) / 2 + 3], direction=[0, -1, 0])
                if sky["hit"] and sky["point"][1] < hi[1] + 600:
                    choices.append((len(inside), name, lo, hi, inside))
            choices.sort(key=lambda c: -c[0])
            run.data["candidates"] = [(c[1], c[0]) for c in choices]
            run.check("fragment_found", bool(choices), run.data["candidates"][:8])
            count, name, lo, hi, inside = choices[0]
            box = [lo[0] - MARGIN, lo[1] - 60, lo[2] - MARGIN], [hi[0] + MARGIN, hi[1] + 500, hi[2] + MARGIN]
            planes = [(1, 0, 0, box[1][0]), (-1, 0, 0, -box[0][0]), (0, 1, 0, box[1][1]), (0, -1, 0, -box[0][1]), (0, 0, 1, box[1][2]), (0, 0, -1, -box[0][2])]
            zb.call("geometry_open")
            faces = pages(zb, "geometry_faces", "faces", box_min=box[0], box_max=box[1], touching=True)
            materials = {m["name"].upper(): m for m in zb.call("list_materials")["items"]}
            part, dropped = Mesh(), 0
            for f in faces:
                if f["material"].upper() == "GHOSTOCCLUDER" or (f["facing"] and f["facing"][1] > 0.35 and any(w in f["material"].upper() for w in GROUND) and min(p[1] for p in f["vertices"]) < lo[1] + 60):
                    dropped += 1
                    continue
                rest = ([tuple(p) for p in f["vertices"]], [tuple(t) for t in f["uv"]])
                for plane in planes:
                    rest = clip(*rest, plane, keep_inside=True)
                    if rest is None:
                        break
                if rest and sum(c * c for c in newell(rest[0])) > 1e-4:
                    part.faces.append((f["material"], *rest))
            ids = {o["id"] for o in inside}
            roots = [o["id"] for o in inside if o["parent_id"] not in ids]
            waypoints = [n for n in net["nodes"] if all(box[0][a] - 150 <= n["position"][a] <= box[1][a] + 150 for a in range(3))]
            names = {w["name"] for w in waypoints}
            edges = [(e["a"], e["b"]) for e in net["edges"] if e["a"] in names and e["b"] in names]
            shift = [-(lo[0] + hi[0]) / 2, -lo[1] + 12, -(lo[2] + hi[2]) / 2]
            run.data["fragment"] = {"sector": name, "faces": len(part.faces), "ground_faces_left_behind": dropped, "objects": count, "roots": len(roots), "waypoints": len(waypoints), "edges": len(edges), "size": [round(hi[a] - lo[a]) for a in range(3)]}
            types = {}
            for o in inside:
                types[o["type"]] = types.get(o["type"], 0) + 1
            zb.call("geometry_discard")

            zb.call("new_world", name=f"wbe8-{int(time.time())}", discard=True)
            ground = Mesh()
            for i in range(12):
                for k in range(12):
                    x, z = -3600 + i * 600, -3600 + k * 600
                    ground.poly("OW_SURFACE_GRASSSTONES_06", [(x, 0, z), (x + 600, 0, z), (x + 600, 0, z + 600), (x, 0, z + 600)], (0, 1, 0), 1377.0)
            subtract_prism(ground, footprint_planes(0, 0, (hi[0] - lo[0]) / 2 - 10, (hi[2] - lo[2]) / 2 - 10, 0))
            ground.faces += [(m, [tuple(p[a] + shift[a] for a in range(3)) for p in pts], uv) for m, pts, uv in part.faces]
            zb.call("geometry_open", empty=True)
            new = [{"material": m, "vertices": [list(p) for p in pts], "uv": [list(t) for t in uv]} for m, pts, uv in ground.faces]
            bad = 0
            for i in range(0, len(new), 500):
                try:
                    zb.call("geometry_add_faces", faces=new[i:i + 500])
                except ApiError:
                    for f in new[i:i + 500]:  # pojedynczo: skrawki po cięciu bywają zbyt cienkie dla kontroli wypukłości
                        try:
                            zb.call("geometry_add_faces", faces=[f])
                        except ApiError:
                            bad += 1
            run.data["faces_refused_by_workshop"] = bad
            fields = ("disable_collision", "disable_lightmap", "dont_collapse", "ignore_sun", "smooth_angle", "texture_anim_fps", "group", "alpha_func", "environment_mapping", "environment_mapping_strength", "wave_mode", "wave_speed")
            for m in sorted({f[0] for f in ground.faces}):
                source = materials.get(m.upper())
                if source and not m.startswith("P:"):
                    zb.call("geometry_set_material", material=m, from_material=m, texture=source["texture"], properties={k: source[k] for k in fields})
            copied = zb.call("copy_from_world", path=str(WORLD), ids=roots, offset=shift)
            ops = [{"op": "wp_add", "name": w["name"], "position": [w["position"][a] + shift[a] for a in range(3)], "direction": w["direction"], "in_main_list": True, "water_depth": 0, "under_water": False} for w in waypoints]
            ops += [{"op": "edge_add", "a": a, "b": b} for a, b in edges]
            if ops:
                zb.call("changeset_apply", changeset={"format": "zenbridge-changeset-1", "base": "a", "target": "b", "op_count": len(ops), "ops": ops}, on_conflict="abort")
            zb.call("add_object", type="zCVobStartpoint", name="START", position=[13.0, 100.0, -2000.0])
            here = pages(zb, "find_objects", "objects")
            now = {}
            for o in here:
                now[o["type"]] = now.get(o["type"], 0) + 1
            now.pop("zCVobStartpoint", None)
            run.check("objects_copied_by_class", all(now.get(t, 0) >= n for t, n in types.items()), f"{types} -> {now}")
            run.data["copy"] = {k: v for k, v in copied.items() if not isinstance(v, (list, dict))}
            report = zb.call("compile_geometry", lighting="low", timeout=3600)
            run.data["compile"] = {"seconds": report["seconds"], "sectors": report["compiled"]["sectors"], "lightmaps": report["compiled"]["lightmaps"], "polygons": report["compiled"]["polygons"]}
            run.check("sector_survives", name in {s["name"] for s in report["compiled"]["sectors"]}, report["compiled"]["sectors"])
            saved = zb.call("save_world", name=f"WB_E8_{int(time.time())}")
            zb.call("open_world", path=saved["path"], discard=True)
            zb.call("refresh_preview")
            reach = max(hi[0] - lo[0], hi[2] - lo[2]) / 2 + 700
            for label, x, z in (("1_south_west", -reach, -reach), ("2_north_east", reach, reach)):
                shot(run, zb, label, [x, 480, z], [0, 170, 0])
            shot(run, zb, "3_inside", [-(hi[0] - lo[0]) * 0.28, 190, -(hi[2] - lo[2]) * 0.28], [(hi[0] - lo[0]) * 0.3, 90, (hi[2] - lo[2]) * 0.3])
        except ApiError as e:
            run.check("scenario_completed", False, f"{e} {json.dumps(e.details, ensure_ascii=False)[:1500]}")
    return run.finish()


if __name__ == "__main__":
    sys.exit(main())
