"""Build the Linux copies of workflow 08 from the upstream repo.

- Both: stale "widgets_values_named" removed so ComfyUI >= 0.4x uses the creator's settings.
- 08 (as published): Blender path set to this machine's Blender, example part loaded.
- 08_Linux_RemeshSolid: same, with WTiVo (Windows-only binaries) swapped in place for ComfyUI
  core's RemeshMesh in "solid" mode, the same CelloCut graph-cut WTiVo uses, mapped from
  WTiVo's settings: 1024 grid, fill 20, keep the largest part.

usage: python make_linux_workflows.py <upstream 08 json> <out dir> <blender path>

e.g. (from the repo root)
  python3 scripts/make_linux_workflows.py \
    _refs/PixelArtistry-Split-Character/workflows/PixelArtistry_08_Part_to_LowPoly_TRELLIS2_UltraTex.json \
    workflows/PixelArtistry /data/blender/blender-5.2.0-linux-x64/blender
"""
import copy
import json
import os
import sys

src, out_dir, blender = sys.argv[1:4]
wf = json.load(open(src, encoding="utf-8"))


def common(d):
    for n in d["nodes"]:
        # The upstream file carries a stale "widgets_values_named" copy (from workflow 05) that
        # newer ComfyUI frontends prefer over "widgets_values" (e.g. TRELLIS 1536 instead of 1024,
        # Pixal3D instead of TRELLIS.2). Drop it so the creator's real settings are used.
        n.pop("widgets_values_named", None)
        if n["type"] == "PrimitiveString" and "Blender path" in (n.get("title") or ""):
            n["widgets_values"] = [blender]
        if n["type"] in ("LODTailorTheMeshTrimmer", "LODTailorBakeForger"):
            n["widgets_values"][0] = blender
        if n["type"] == "LoadImage" and n["widgets_values"][0] == "your_part.png":
            n["widgets_values"][0] = "head.png"
    return d


def swap_wtivo(d):
    """Replace WTiVo with core RemeshMesh (solid mode); same mesh in, mesh out, same links."""
    wt = next(n for n in d["nodes"] if n["type"] == "WTiVoNativeMeshToMesh")
    res, _final, _pts, _eps, _feat, fill = wt["widgets_values"][:6]
    keep_largest = wt["widgets_values"][8] == "largest"
    wt["type"] = "RemeshMesh"
    wt["title"] = "3 · Remesh solid (Linux stand-in for WTiVo: same CelloCut graph cut)"
    wt["properties"] = {"Node name for S&R": "RemeshMesh"}
    # resolution, sign_mode, fill, qef, band, project_back, fix_poles, smooth_iters,
    # drop_small_components, precluster_max_verts
    wt["widgets_values"] = [res, "solid", fill, False, 1.0, 0.0, False, 0,
                            0.5 if keep_largest else 0.01, 20000000]
    return d


base = os.path.splitext(os.path.basename(src))[0]
os.makedirs(out_dir, exist_ok=True)
for name, d in ((base, common(copy.deepcopy(wf))),
                (base.replace("_08_", "_08_Linux_RemeshSolid_"), swap_wtivo(common(copy.deepcopy(wf))))):
    with open(os.path.join(out_dir, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)
    print("wrote", name)
