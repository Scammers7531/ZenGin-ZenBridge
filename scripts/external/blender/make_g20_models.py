"""G-20: generuje pliki 3DS zewnętrznym programem (Blender 2.79, wbudowany eksporter Autodesk 3DS) i zapisuje
oczekiwaną geometrię, żeby test ZenBridge porównał wynik importu z tym, co zostało wyeksportowane.

Uruchomienie (bez interfejsu):
  blender.exe -b --factory-startup -P make_g20_models.py -- <katalog_wyjściowy>

Wynik:
  <katalog>/g20_tower.3ds, <katalog>/g20_mixed.3ds, <katalog>/g20_expected.json

Przypadki:
  - G20_TOWER: prostopadłościan 4 x 4 x 3 m (oś Z w górę), materiał G20_STONE, UV na każdej ścianie (1 jednostka = 1 m).
  - G20_PYRAMID: ostrosłup 2 x 2 x 2 m z transformacją obiektu (przesunięcie, obrót 30 stopni wokół Z, skala 1.5),
    materiał G20_WOOD; oczekiwana pozycja liczona z macierzy świata Blendera.

Kod pisany w składni Pythona 3.5 (Blender 2.79), bez f-stringów.
"""
import bpy
import bmesh
import json
import math
import sys
import os

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not argv:
    raise SystemExit("podaj katalog wyjściowy po '--'")
out_dir = os.path.abspath(argv[0])
os.makedirs(out_dir, exist_ok=True)

scene = bpy.context.scene


def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color
    return mat


def box_faces():
    # kolejność wierzchołków 0..7 i ściany (CCW od zewnątrz)
    return [
        (0, 3, 2, 1), (4, 5, 6, 7),  # dół, góra
        (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
    ]


def add_uv(me):
    me.uv_textures.new("UVMap")  # w Blenderze 2.79 warstwa UV powstaje przez uv_textures; dane pętli w uv_layers
    layer = me.uv_layers[0]
    for poly in me.polygons:
        n = poly.normal
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if abs(n.z) > 0.5:
                u, v = co.x, co.y
            elif abs(n.x) > 0.5:
                u, v = co.y, co.z
            else:
                u, v = co.x, co.z
            layer.data[li].uv = (u, v)
    return layer


def link(name, me, location=(0, 0, 0), rotation_z=0.0, scale=1.0):
    ob = bpy.data.objects.new(name, me)
    ob.location = location
    ob.rotation_euler = (0.0, 0.0, rotation_z)
    ob.scale = (scale, scale, scale)
    scene.objects.link(ob)
    return ob


stone = material("G20_STONE", (0.6, 0.6, 0.6))
wood = material("G20_WOOD", (0.5, 0.3, 0.1))

# 1) wieża: prostopadłościan 4 x 4 x 3 m, bez transformacji obiektu
x0, y0, z0, x1, y1, z1 = 0.0, 0.0, 0.0, 4.0, 4.0, 3.0
verts = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
me_tower = bpy.data.meshes.new("G20_TOWER")
me_tower.from_pydata(verts, [], box_faces())
me_tower.update(calc_edges=True)
me_tower.materials.append(stone)
add_uv(me_tower)
tower = link("G20_TOWER", me_tower)

# 2) ostrosłup: baza 2 x 2 m, wysokość 2 m; obiekt przesunięty, obrócony i przeskalowany
h = 2.0
pyr_verts = [(-1.0, -1.0, 0.0), (1.0, -1.0, 0.0), (1.0, 1.0, 0.0), (-1.0, 1.0, 0.0), (0.0, 0.0, h)]
pyr_faces = [(0, 3, 2, 1), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
me_pyr = bpy.data.meshes.new("G20_PYRAMID")
me_pyr.from_pydata(pyr_verts, [], pyr_faces)
me_pyr.update(calc_edges=True)
me_pyr.materials.append(wood)
add_uv(me_pyr)
pyramid = link("G20_PYRAMID", me_pyr, location=(10.0, -5.0, 0.5), rotation_z=math.radians(30.0), scale=1.5)

scene.update()

expected = {"units": "metry Blendera (1 jednostka = 1 m); współrzędne świata po transformacji obiektu", "objects": []}
for ob in (tower, pyramid):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    tris = []
    area = 0.0
    for f in bm.faces:
        pts = [ob.matrix_world * v.co for v in f.verts]
        area += f.calc_area() * (ob.matrix_world.to_scale().x ** 2)
        tris.append([[round(p.x, 6), round(p.y, 6), round(p.z, 6)] for p in pts])
    bm.free()
    xs = [p[0] for t in tris for p in t]
    ys = [p[1] for t in tris for p in t]
    zs = [p[2] for t in tris for p in t]
    expected["objects"].append({
        "name": ob.name,
        "material": me.materials[0].name,
        "triangles": len(tris),
        "area_m2": round(area, 6),
        "bbox_min": [round(min(xs), 6), round(min(ys), 6), round(min(zs), 6)],
        "bbox_max": [round(max(xs), 6), round(max(ys), 6), round(max(zs), 6)],
        "triangle_points": tris,
    })

# Wariant "zapieczone transformacje": wierzchołki już w świecie, macierz obiektu tożsamościowa.
# Taki plik ma każdy przepływ pracy z "Apply transforms" przed eksportem i jest jednoznaczny dla każdego czytnika 3DS.
pyr_world_verts = [tuple(pyramid.matrix_world * v.co) for v in me_pyr.vertices]
me_baked = bpy.data.meshes.new("G20_PYRAMID_BAKED")
me_baked.from_pydata(pyr_world_verts, [], pyr_faces)
me_baked.update(calc_edges=True)
me_baked.materials.append(wood)
add_uv(me_baked)
baked = link("G20_PYRAMID_BAKED", me_baked)
scene.update()
baked_entry = {"name": baked.name, "material": wood.name, "triangles": 6, "file": "g20_applied.3ds",
               "bbox_min": [round(min(v[i] for v in pyr_world_verts), 6) for i in range(3)],
               "bbox_max": [round(max(v[i] for v in pyr_world_verts), 6) for i in range(3)],
               "note": "wierzchołki w świecie, macierz obiektu tożsamościowa"}
for entry in expected["objects"]:
    entry.setdefault("file", "g20_mixed.3ds")

# eksport 1: wieża + ostrosłup z macierzą obiektu (zapis Blendera: wierzchołki w świecie + XFORM)
for ob in scene.objects:
    ob.select = ob.name in ("G20_TOWER", "G20_PYRAMID")
path = os.path.join(out_dir, "g20_mixed.3ds")
bpy.ops.export_scene.autodesk_3ds(filepath=path, use_selection=True)

# eksport 2: wieża + ostrosłup z zapieczonymi transformacjami
for ob in scene.objects:
    ob.select = ob.name in ("G20_TOWER", "G20_PYRAMID_BAKED")
applied = os.path.join(out_dir, "g20_applied.3ds")
bpy.ops.export_scene.autodesk_3ds(filepath=applied, use_selection=True)
expected["objects"].append(baked_entry)

# eksport 3: wieża osobno (test pojedynczego obiektu)
for ob in scene.objects:
    ob.select = ob.name == "G20_TOWER"
bpy.ops.export_scene.autodesk_3ds(filepath=os.path.join(out_dir, "g20_tower.3ds"), use_selection=True)

with open(os.path.join(out_dir, "g20_expected.json"), "w", encoding="utf-8") as fh:
    json.dump(expected, fh, indent=1)

print("G20_OK", out_dir, os.path.getsize(path), os.path.getsize(applied))
