"""Reassemble split-character parts (workflow 07b → 08) into one character GLB.

usage:
  blender -b -P scripts/assemble_parts.py -- spec.json out.glb

spec.json (pixel boxes are in the ORIGINAL full character image):
  {
    "center_x": 510,                      # the character's mirror line, in pixels
    "body":  {"glb": ".../body.glb", "box": [x0, y0, x1, y1]},
    "parts": [
      {"name": "head", "glb": ".../head.glb", "box": [x0, y0, x1, y1]},
      {"name": "arm",  "glb": ".../arm.glb",  "box": [...], "mirror": true}
    ]
  }

Each box is the part's silhouette in the original image (find it from the part's
Qwen output: foreground bbox / scale + crop offset). The body mesh defines the
pixel → world mapping; every part is scaled uniformly and moved onto its box,
centred in depth on the body geometry it replaces. The body faces fully inside
a part are deleted so the two do not overlap. "mirror" adds a copy on the other
side of center_x (one arm and one leg are enough, like the creator says).
"""
import json
import math
import sys

import bmesh
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
spec = json.load(open(argv[0]))
out_glb = argv[1]

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def import_joined(path, name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    # drop empties/parents so the transform can be applied cleanly
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    for o in new:
        if o.name in bpy.data.objects and o is not obj and o.type != "MESH":
            bpy.data.objects.remove(o)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.name = name
    return obj


def bbox(obj):
    vs = [obj.matrix_world @ v.co for v in obj.data.vertices]
    lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    return lo, hi


def fix_winding(obj):
    """Make faces point outward (signed volume > 0), e.g. after a mirror."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    vol = 0.0
    for f in bm.faces:
        vs = [v.co for v in f.verts]
        for i in range(1, len(vs) - 1):
            vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
    if vol < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.to_mesh(obj.data)
    bm.free()


body = import_joined(spec["body"]["glb"], "body")
blo, bhi = bbox(body)
bx0, by0, bx1, by1 = spec["body"]["box"]
kx = (bhi.x - blo.x) / (bx1 - bx0)
kz = (bhi.z - blo.z) / (by1 - by0)


def px_to_world(px, py):
    return blo.x + (px - bx0) * kx, bhi.z - (py - by0) * kz


def depth_center(x0, x1, z0, z1):
    ys = [v.co.y for v in body.data.vertices if x0 <= v.co.x <= x1 and z0 <= v.co.z <= z1]
    if not ys:
        return (blo.y + bhi.y) / 2
    return (min(ys) + max(ys)) / 2


placed = []  # (obj, lo, hi) of every part in world space
cx_world = px_to_world(spec["center_x"], 0)[0]
for p in spec["parts"]:
    obj = import_joined(p["glb"], p["name"])
    x0, z1 = px_to_world(p["box"][0], p["box"][1])
    x1, z0 = px_to_world(p["box"][2], p["box"][3])
    lo, hi = bbox(obj)
    s = math.sqrt(((x1 - x0) / (hi.x - lo.x)) * ((z1 - z0) / (hi.z - lo.z)))
    pc = (lo + hi) / 2
    target = Vector(((x0 + x1) / 2, depth_center(x0, x1, z0, z1), (z0 + z1) / 2))
    for v in obj.data.vertices:
        v.co = (v.co - pc) * s + target
    obj.data.update()
    placed.append((obj, *bbox(obj)))
    print(f"[part] {p['name']}: scale {s:.3f}, box x {x0:.3f}..{x1:.3f} z {z0:.3f}..{z1:.3f}")
    if p.get("mirror"):
        twin = obj.copy()
        twin.data = obj.data.copy()
        sc.collection.objects.link(twin)
        for v in twin.data.vertices:
            v.co.x = 2 * cx_world - v.co.x
        twin.data.update()
        fix_winding(twin)
        obj.name, twin.name = p["name"] + "_A", p["name"] + "_B"
        placed.append((twin, *bbox(twin)))

# delete body faces that lie fully inside a part (shrunk a little, so the seams stay covered)
bm = bmesh.new()
bm.from_mesh(body.data)
shrink = spec.get("shrink", 0.06)
kill = set()
for obj, lo, hi in placed:
    d = (hi - lo) * shrink
    a, b = lo + d, hi - d
    a.y, b.y = lo.y, hi.y
    for f in bm.faces:
        if all(a.x <= v.co.x <= b.x and a.y <= v.co.y <= b.y and a.z <= v.co.z <= b.z for v in f.verts):
            kill.add(f)
print(f"[body] removing {len(kill)} of {len(bm.faces)} faces hidden by parts")
bmesh.ops.delete(bm, geom=list(kill), context="FACES")
bm.to_mesh(body.data)
bm.free()

# stand the character on the ground, centred
allb = [bbox(o) for o in sc.objects if o.type == "MESH"]
lo = Vector((min(b[0].x for b in allb), min(b[0].y for b in allb), min(b[0].z for b in allb)))
hi = Vector((max(b[1].x for b in allb), max(b[1].y for b in allb), max(b[1].z for b in allb)))
shift = Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
for o in sc.objects:
    if o.type == "MESH":
        for v in o.data.vertices:
            v.co += shift
        o.data.update()

bpy.ops.object.select_all(action="DESELECT")
bpy.ops.export_scene.gltf(filepath=out_glb, export_format="GLB")
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in sc.objects if o.type == "MESH")
print("wrote", out_glb, "objects:", [o.name for o in sc.objects if o.type == "MESH"], "triangles:", tris)
