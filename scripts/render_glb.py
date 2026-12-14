"""Render GLB files to a PNG contact sheet with Blender (headless).

usage:
  blender -b -P scripts/render_glb.py -- out.png file1.glb [file2.glb ...] [--clay]

Each GLB gets a front view and a three-quarter view side by side, one row per file.
--clay ignores textures and renders a grey clay material (shows geometry detail).
"""
import math
import os
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
clay = "--clay" in argv
argv = [a for a in argv if a != "--clay"]
out_png, files = argv[0], argv[1:]
RES = 640


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in {
        e.identifier for e in sc.render.bl_rna.properties["engine"].enum_items} else "BLENDER_EEVEE"
    sc.render.resolution_x = sc.render.resolution_y = RES
    sc.render.film_transparent = False
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.82, 0.82, 0.84, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    sc.world = world
    return sc


def render_views(path, tag):
    sc = reset()
    bpy.ops.import_scene.gltf(filepath=path)
    meshes = [o for o in sc.objects if o.type == "MESH"]
    if clay:
        mat = bpy.data.materials.new("clay")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (0.6, 0.6, 0.62, 1)
        bsdf.inputs["Roughness"].default_value = 0.7
        for o in meshes:
            o.data.materials.clear()
            o.data.materials.append(mat)
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center, size = (lo + hi) / 2, max(hi - lo)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = size * 1.15
    sc.collection.objects.link(cam)
    sc.camera = cam
    for i, ang in enumerate((0, 35)):
        a = math.radians(ang)
        lamp = bpy.data.objects.new(f"sun{i}", bpy.data.lights.new(f"sun{i}", "SUN"))
        lamp.data.energy = 3.0
        lamp.rotation_euler = (math.radians(50), 0, math.radians(30 + ang))
        sc.collection.objects.link(lamp)
    outs = []
    for name, ang in (("front", 0), ("34", 35)):
        a = math.radians(ang)
        # glTF imports Y-up as Blender Z-up; the model's front faces -Y in Blender
        cam.location = center + Vector((math.sin(a), -math.cos(a), 0)) * size * 3
        cam.rotation_euler = (math.radians(90), 0, a)
        p = f"{out_png}.{tag}_{name}.png"
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        outs.append(p)
    return outs


rows = [render_views(f, str(i)) for i, f in enumerate(files)]
# stitch into one sheet
sheet = bpy.data.images.new("sheet", RES * 2, RES * len(rows))
px = [0.0] * (RES * 2 * RES * len(rows) * 4)
for r, row in enumerate(rows):
    for c, p in enumerate(row):
        img = bpy.data.images.load(p)
        src = list(img.pixels)
        y_off = (len(rows) - 1 - r) * RES
        for y in range(RES):
            d = ((y_off + y) * RES * 2 + c * RES) * 4
            s = y * RES * 4
            px[d:d + RES * 4] = src[s:s + RES * 4]
        os.remove(p)
sheet.pixels = px
sheet.filepath_raw = out_png
sheet.file_format = "PNG"
sheet.save()
print("wrote", out_png, "rows:", [os.path.basename(f) for f in files])
