"""Write a small ComfyUI workflow that only shows results: the source image and
a row of Load 3D viewers (no generation; open it and look, nothing to run).

usage:
  python make_viewer_workflow.py out.json "Title" source.png "Main|3d/main.glb" ["Label|3d/part.glb" ...]

GLB paths are relative to ComfyUI/input (Load 3D lists input/3d).
"""
import json
import sys

out, title, source, main, *parts = sys.argv[1:]
nodes, nid = [], 0


def node(ntype, pos, size, widgets, outputs, title=None, props=None):
    global nid
    nid += 1
    n = {"id": nid, "type": ntype, "pos": pos, "size": size, "flags": {}, "order": nid - 1,
         "mode": 0, "inputs": [], "outputs": outputs,
         "properties": {"Node name for S&R": ntype, "cnr_id": "comfy-core", **(props or {})},
         "widgets_values": widgets}
    if title:
        n["title"] = title
    nodes.append(n)


def load3d(label, path, pos, size):
    outs = [{"name": k, "type": t, "links": None} for k, t in (
        ("image", "IMAGE"), ("mask", "MASK"), ("mesh_path", "STRING"), ("normal", "IMAGE"),
        ("camera_info", "LOAD3D_CAMERA"), ("recording_video", "VIDEO"), ("model_3d", "FILE_3D"))]
    node("Load3D", pos, size, [path, "upload3dmodel", "uploadExtraResources", "clear", "", 1024, 1024],
         outs, title=label, props={"Resource Folder": ""})


note = (f"## {title}\n\nNothing to run: this workflow only **shows** results.\n\n"
        "Drag inside a 3D view to orbit, scroll to zoom, right-drag to pan. "
        "**Open in 3D Viewer** (on each node) opens it full screen.\n\n"
        "Files: `ComfyUI/input/3d/` (copies of the outputs in `ComfyUI/output/3d/`).")
node("MarkdownNote", [0, 0], [520, 260], [note], [], title="Read me")
node("LoadImage", [0, 300], [520, 820], [source, "image"],
     [{"name": "IMAGE", "type": "IMAGE", "links": None}, {"name": "MASK", "type": "MASK", "links": None}],
     title="Source image")
label, path = main.split("|", 1)
load3d(label, path, [560, 0], [900, 1120])
x, y = 1500, 0
for i, p in enumerate(parts):
    label, path = p.split("|", 1)
    load3d(label, path, [x + (i % 2) * 470, y + (i // 2) * 570], [450, 550])

wf = {"last_node_id": nid, "last_link_id": 0, "nodes": nodes, "links": [], "groups": [],
      "config": {}, "extra": {"ds": {"scale": 0.6, "offset": [40, 40]}}, "version": 0.4}
json.dump(wf, open(out, "w"), indent=2)
print("wrote", out, len(nodes), "nodes")
