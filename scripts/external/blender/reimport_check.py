"""Kontrola: ponowny import pliku 3DS przez importer Blendera 2.79 i zakresy obiektów w koordynatach świata."""
import bpy
import sys
import os

argv = sys.argv[sys.argv.index("--") + 1:]
path = os.path.abspath(argv[0])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.autodesk_3ds(filepath=path)
for ob in bpy.context.scene.objects:
    if ob.type != 'MESH':
        continue
    corners = [ob.matrix_world * v.co for v in ob.data.vertices]
    mn = [min(c[i] for c in corners) for i in range(3)]
    mx = [max(c[i] for c in corners) for i in range(3)]
    print("REIMPORT", ob.name, "min=", [round(v, 3) for v in mn], "max=", [round(v, 3) for v in mx], "rot_z=", round(ob.rotation_euler.z, 4), "loc=", [round(v, 3) for v in ob.location])
