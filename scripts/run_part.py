"""Run "part image -> textured low-poly" on the running ComfyUI server, without the UI.

  original   PixelArtistry 08 (Linux RemeshSolid): TRELLIS.2 -> watertight -> low-poly -> UltraTex
  direct3d   the same, with Direct3D-V3 refining the TRELLIS.2 mesh first (~10 min more)

The graphs are API exports of the two workflows in workflows/PixelArtistry/,
stored in workflows_api/. If you change a workflow in the UI, re-export it there
(Workflow menu -> Export (API)) so the script picks up the change.

usage: python scripts/run_part.py original|direct3d IMAGE [IMAGE ...] [--seed N] [--server URL]
"""
import argparse
import json
import pathlib
import sys
import time
import uuid

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
GRAPHS = {"original": ROOT / "workflows_api/part_to_lowpoly_original.json",
          "direct3d": ROOT / "workflows_api/part_to_lowpoly_direct3d.json"}

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
ap.add_argument("pipeline", choices=GRAPHS)
ap.add_argument("images", nargs="+", type=pathlib.Path, help="part image(s), e.g. a 07 split")
ap.add_argument("--seed", type=int, help="override every sampler seed (default: the workflow's)")
ap.add_argument("--server", default="http://127.0.0.1:8188")
args = ap.parse_args()
srv = args.server.rstrip("/")

try:
    requests.get(f"{srv}/system_stats", timeout=5).raise_for_status()
except requests.RequestException:
    sys.exit(f"ComfyUI is not answering at {srv}. Start it first: {ROOT}/run_comfyui.sh")

template = json.loads(GRAPHS[args.pipeline].read_text())
client = str(uuid.uuid4())
for img in args.images:
    if not img.is_file():
        sys.exit(f"no such image: {img}")
    with img.open("rb") as f:
        up = requests.post(f"{srv}/upload/image", files={"image": (img.name, f, "image/png")},
                           data={"overwrite": "true"}, timeout=60)
    up.raise_for_status()
    name = up.json()["name"] if not up.json().get("subfolder") else \
        f'{up.json()["subfolder"]}/{up.json()["name"]}'

    graph = json.loads(json.dumps(template))
    for node in graph.values():
        if node["class_type"] == "LoadImage":
            node["inputs"]["image"] = name
        if args.seed is not None:
            for k in ("seed", "noise_seed"):
                if isinstance(node["inputs"].get(k), int):
                    node["inputs"][k] = args.seed

    r = requests.post(f"{srv}/prompt", json={"prompt": graph, "client_id": client}, timeout=60)
    if r.status_code != 200:
        sys.exit(f"ComfyUI refused the graph:\n{json.dumps(r.json(), indent=1)[:4000]}")
    pid = r.json()["prompt_id"]
    print(f"[{args.pipeline}] {img.name}: queued {pid}", flush=True)

    t0 = time.time()
    while True:
        time.sleep(5)
        h = requests.get(f"{srv}/history/{pid}", timeout=30).json().get(pid)
        if h and h.get("status", {}).get("completed") is not None:
            break
        if h and h.get("status", {}).get("status_str") == "error":
            break
        print(f"\r  running {int(time.time() - t0) // 60}:{int(time.time() - t0) % 60:02d}",
              end="", flush=True)
    print()
    st = h["status"]
    if st.get("status_str") != "success":
        errs = [m for m in st.get("messages", []) if m[0] == "execution_error"]
        msg = errs[0][1] if errs else st
        sys.exit(f"  FAILED after {time.time() - t0:.0f}s: {json.dumps(msg, indent=1)[:4000]}")
    print(f"  done in {time.time() - t0:.0f}s, outputs in {ROOT}/ComfyUI/output:")
    seen = set()
    for out in h.get("outputs", {}).values():
        for items in out.values():
            if not isinstance(items, list):
                continue
            for it in items:
                if isinstance(it, dict) and it.get("filename") and it.get("type") == "output":
                    p = f'{it.get("subfolder", "")}/{it["filename"]}'.lstrip("/")
                    if p not in seen:
                        seen.add(p)
                        print(f"    {p}")
