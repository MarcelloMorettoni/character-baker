"""Build the Direct3D-V3 workflows from PixelArtistry workflow 08 (Linux RemeshSolid version).

  full        PixelArtistry 08 with Direct3D-V3 1.1 inserted between the TRELLIS.2 shape decode and
              "1 · Quad Reconstruct": part image -> TRELLIS.2 -> Direct3D refine -> watertight
              high-poly -> LODTailor low-poly -> Bake Forger -> UltraTex -> final GLB.
              Every other node and setting is the creator's; output names get a "_d3d" suffix.
  standalone  only the TRELLIS.2 shape stages + Direct3D refine (geometry test, saves raw + refined).

Direct3D settings are the official ComfyUI example's: lcm, 15 steps, cfg 1 + CFG Override 4 over
0.1-0.9, 512 -> 1024 -> 1536, then Remesh 1536 solid + Decimate 2M.

usage: python make_direct3d_workflow.py full|standalone <workflow 08 json> <d3d example json> <out>

e.g. (from the repo root)
  W=workflows/PixelArtistry/PixelArtistry_08_Linux_RemeshSolid_Part_to_LowPoly_TRELLIS2_UltraTex.json
  python3 scripts/make_direct3d_workflow.py full $W _refs/direct3d/direct3d_v3_refine_example.json \
    workflows/PixelArtistry/PixelArtistry_08_Linux_Direct3D_Part_to_LowPoly_TRELLIS2_D3D_UltraTex.json
  python3 scripts/make_direct3d_workflow.py standalone $W _refs/direct3d/direct3d_v3_refine_example.json \
    workflows/CharacterBaker/CharacterBaker_Part_TRELLIS2_to_Direct3DV3.json
"""
import copy
import json
import sys

mode, wf08_path, example_path, out_path = sys.argv[1:5]
assert mode in ("full", "standalone")
w08 = json.load(open(wf08_path, encoding="utf-8"))
ex = json.load(open(example_path, encoding="utf-8"))

decode = next(n for n in w08["nodes"] if n["type"] == "VaeDecodeShapeTrellis")
links08 = {l[0]: l for l in w08["links"]}
by_id08 = {n["id"]: n for n in w08["nodes"]}

if mode == "full":
    keep = set(by_id08)
else:  # every ancestor of the raw-mesh decode node
    keep, stack = set(), [decode["id"]]
    while stack:
        nid = stack.pop()
        if nid in keep:
            continue
        keep.add(nid)
        for i in by_id08[nid].get("inputs", []):
            if i.get("link") is not None:
                stack.append(links08[i["link"]][1])
nodes = [copy.deepcopy(by_id08[i]) for i in sorted(keep)]
links = [copy.deepcopy(l) for l in w08["links"] if l[1] in keep and l[3] in keep]
link_ids = {l[0] for l in links}
for n in nodes:
    n.pop("widgets_values_named", None)
    for o in n.get("outputs", []):
        o["links"] = [x for x in (o.get("links") or []) if x in link_ids]
by_id = {n["id"]: n for n in nodes}
groups = copy.deepcopy(w08.get("groups", [])) if mode == "full" else []

# front image for Direct3D = the cropped image TRELLIS.2 conditions on
trellis_cond = next(n for n in nodes if n["type"] == "Trellis2Conditioning")
img_link = next(links08[i["link"]] for i in trellis_cond["inputs"] if i["name"] == "image")
img_src = (img_link[1], img_link[2])
bg_model = next(n for n in nodes if n["type"] == "LoadBackgroundRemovalModel")

# ---- Direct3D-V3 nodes from the official example, ids/links shifted ----
OFF = 5000
ex_keep = {"CLIPVisionLoader", "UNETLoader", "Direct3DV3Conditioning", "CFGOverride", "KSampler",
           "Direct3DV3UpsampleStage", "Direct3DV3Decode", "RemeshMesh", "DecimateMesh", "SaveGLB",
           "ModelAttentionBackend"}
ex_nodes = [copy.deepcopy(n) for n in ex["nodes"] if n["type"] in ex_keep]
ex_ids = {n["id"] for n in ex_nodes}
ex_links = [copy.deepcopy(l) for l in ex["links"] if l[1] in ex_ids and l[3] in ex_ids]
ex_link_ids = {l[0] for l in ex_links}
if mode == "full":  # below the TRELLIS.2 shape group, left of nothing else
    x0, y0 = -900, 2400
else:
    x0 = max(n["pos"][0] + n["size"][0] for n in nodes) + 300
    y0 = min(n["pos"][1] for n in nodes)
ex_minx = min(n["pos"][0] for n in ex_nodes)
ex_miny = min(n["pos"][1] for n in ex_nodes)
d3d_save = "3d/PixelArtistry_part_direct3d" if mode == "full" else "3d/CharacterBaker_direct3d_refined"
for n in ex_nodes:
    n["id"] += OFF
    n["pos"] = [n["pos"][0] - ex_minx + x0, n["pos"][1] - ex_miny + y0]
    for i in n.get("inputs", []):
        if i.get("link") is not None:
            i["link"] = i["link"] + OFF if i["link"] in ex_link_ids else None
    for o in n.get("outputs", []):
        o["links"] = [x + OFF for x in (o.get("links") or []) if x in ex_link_ids]
    n.pop("widgets_values_named", None)
    t, wv = n["type"], n.get("widgets_values")
    if t == "CLIPVisionLoader":
        wv[0] = "dino_v3_vit_h_bf16.safetensors"
    if t == "UNETLoader":
        res = next(r for r in ("1536", "1024", "512") if r in wv[0])
        wv[0] = f"direct3d_v3_1.1_{res}_bf16.safetensors"
        n["title"] = f"Load Direct3D-V3 1.1 {res}"
    if t == "SaveGLB":
        wv[0] = d3d_save
        n["title"] = "Direct3D-refined mesh (saved to output/3d)"
for l in ex_links:
    l[0] += OFF
    l[1] += OFF
    l[3] += OFF
nodes += ex_nodes
links += ex_links
by_id.update({n["id"]: n for n in ex_nodes})
next_link = max(l[0] for l in links) + 1
next_id = max(by_id) + 1


def connect(src_id, src_slot, dst_id, dst_name):
    global next_link
    dst = by_id[dst_id]
    inp = next(i for i in dst["inputs"] if i["name"] == dst_name)
    if inp.get("link") is not None:  # rewire: drop the old link
        old = next(l for l in links if l[0] == inp["link"])
        links.remove(old)
        by_id[old[1]]["outputs"][old[2]]["links"].remove(old[0])
    typ = by_id[src_id]["outputs"][src_slot]["type"]
    links.append([next_link, src_id, src_slot, dst_id, dst["inputs"].index(inp), typ])
    inp["link"] = next_link
    by_id[src_id]["outputs"][src_slot].setdefault("links", []).append(next_link)
    next_link += 1


def add(type_, pos, inputs, outputs, widgets=None, title=None, size=(320, 120)):
    global next_id
    n = {"id": next_id, "type": type_, "pos": pos, "size": list(size), "flags": {}, "order": 0,
         "mode": 0, "inputs": [{"name": a, "type": b, "link": None} for a, b in inputs],
         "outputs": [{"name": a, "type": b, "links": []} for a, b in outputs],
         "properties": {"Node name for S&R": type_}}
    if widgets is not None:
        n["widgets_values"] = widgets
    if title:
        n["title"] = title
    nodes.append(n)
    by_id[next_id] = n
    next_id += 1
    return n["id"]


cond = next(n for n in ex_nodes if n["type"] == "Direct3DV3Conditioning")["id"]
# mask of the cropped image (the cropped image has a black background, so re-run BiRefNet on it)
rb = add("RemoveBackground", [x0 - 380, y0 + 600], [("bg_removal_model", "BACKGROUND_REMOVAL"),
         ("image", "IMAGE")], [("mask", "MASK")], [1024], "Mask of the cropped part (for Direct3D)")
connect(bg_model["id"], 0, rb, "bg_removal_model")
connect(img_src[0], img_src[1], rb, "image")
connect(img_src[0], img_src[1], cond, "front_image")
connect(rb, 0, cond, "front_mask")
connect(decode["id"], 0, cond, "mesh")

if mode == "full":
    # Direct3D's final mesh replaces the raw TRELLIS.2 mesh as input to "1 · Quad Reconstruct"
    last = next(n for n in ex_nodes if n["type"] == "DecimateMesh")["id"]
    quad = next(n for n in nodes if n["type"] == "MeshReconstructWithQuad")["id"]
    connect(last, 0, quad, "mesh")
    for n in nodes:  # keep the original's outputs apart from this variant's
        if n["type"] in ("Save3DAdvanced", "SaveGLB", "SaveImage") and n["id"] < OFF:
            n["widgets_values"][0] += "_d3d"
    note = ("## Direct3D-V3 refine (added by Character Baker)\n"
            "The raw TRELLIS.2 mesh goes through Direct3D-V3 1.1 (512 → 1024 → 1536, same front "
            "image) before **1 · Quad Reconstruct**. Everything else is the creator's workflow 08.\n\n"
            "Sharper sculpted detail on the side the image shows; sides/back stay softer. "
            "Adds ~10 min. To compare, run the original `PixelArtistry_08_Linux_RemeshSolid` "
            "workflow on the same image: its outputs have no `_d3d` suffix.")
    nid = add("MarkdownNote", [x0 - 380, y0], [], [], [note], "About the Direct3D step",
              size=(340, 560))
    xs = [by_id[i]["pos"][0] for i in [nid, rb] + [n["id"] for n in ex_nodes]]
    xe = [by_id[i]["pos"][0] + by_id[i]["size"][0] for i in [nid, rb] + [n["id"] for n in ex_nodes]]
    ys = [by_id[i]["pos"][1] for i in [nid, rb] + [n["id"] for n in ex_nodes]]
    ye = [by_id[i]["pos"][1] + by_id[i]["size"][1] for i in [nid, rb] + [n["id"] for n in ex_nodes]]
    groups.append({"title": "Character Baker · Direct3D-V3 refine (TRELLIS.2 mesh → sharper mesh)",
                   "bounding": [min(xs) - 30, min(ys) - 70, max(xe) - min(xs) + 60,
                                max(ye) - min(ys) + 100],
                   "color": "#3f789e", "font_size": 24, "flags": {}})
else:
    raw = add("SaveGLB", [x0 - 250, y0 + 1100], [("mesh", "MESH")], [],
              ["3d/CharacterBaker_trellis2_raw", ""], "Raw TRELLIS.2 mesh (before Direct3D)")
    connect(decode["id"], 0, raw, "mesh")
    add("MarkdownNote", [x0, y0 - 420], [], [], [
        "## Character Baker · TRELLIS.2 → Direct3D-V3 refine\n"
        "Left: the TRELLIS.2 shape stages from PixelArtistry workflow 08 (same settings, part image "
        "in **Load Image**). Right: Direct3D-V3 1.1 refines that mesh with the same front image, "
        "512 → 1024 → 1536 (official example settings: lcm, 15 steps, CFG Override 4 over 0.1–0.9)."
        "\n\nOutputs in `output/3d/`: `CharacterBaker_trellis2_raw_*.glb` and "
        "`CharacterBaker_direct3d_refined_*.glb`.\n\n"
        "Direct3D-V3 recovers geometry the image shows as shape; detail that is only painted colour "
        "is mostly lost (normal maps or clay renders work best as the front image). "
        "Geometry only: for the textured low-poly use the PixelArtistry 08 + Direct3D workflow."],
        "About this workflow", size=(700, 260))

out = {"last_node_id": next_id - 1, "last_link_id": next_link - 1, "nodes": nodes, "links": links,
       "groups": groups, "config": {}, "extra": copy.deepcopy(w08.get("extra", {})) if mode == "full"
       else {}, "version": 0.4}
json.dump(out, open(out_path, "w", encoding="utf-8"), indent=1)
print(f"wrote {out_path}: {len(nodes)} nodes, {len(links)} links")
