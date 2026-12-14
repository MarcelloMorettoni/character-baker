#!/usr/bin/env bash
# Rebuild the character-baker ComfyUI setup from this repo. Safe to re-run: finished steps are
# skipped, and nothing that already exists is deleted.
#
#   ./setup.sh                    ComfyUI + custom nodes + Python env + workflows/examples
#   ./setup.sh --models all       ... and download the models (~52 GB; or qwen|trellis|ultratex|direct3d|zimage)
#   ./setup.sh --dry-run          print what would run, change nothing
#
# Needs: git, curl, uv (https://docs.astral.sh/uv/), an NVIDIA driver for CUDA 12.8, and Blender
# (path below) for the LODTailor / Bake Forger nodes.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

# ---- pins (what was tested on 2026-12-14) ----
COMFY_URL=https://github.com/comfyanonymous/ComfyUI.git
COMFY_SHA=e9046258e6b3b08f4b22e7b1cd6c99dca31b6d69   # master 2026-12-13 (needed for Direct3D-V3 1.1)
PYTHON=3.12.14                                       # uv-managed: ships Python.h for Triton
BLENDER=/data/blender/blender-5.2.0-linux-x64/blender  # baked into the 08 workflows
CUMESH_WHEEL=_wheels/cumesh-1.0-cp312-cp312-linux_x86_64.whl
CUMESH_URL=https://github.com/visualbruno/ComfyUI-Trellis2/raw/main/wheels/Linux/Torch291/cumesh-1.0-cp312-cp312-linux_x86_64.whl
TORCH_INDEX=https://download.pytorch.org/whl/cu128

# custom node dir | repo | commit (the creator's pins from the PixelArtistry installers)
NODES=(
  "WTiVo-WatertightVoxel-ComfyuiNode|Mstafa-awad/WTiVo-WatertightVoxel-ComfyuiNode|fb9e9ea6a7deec965d3a4bf43ba7a4a9ff3856f3"
  "ComfyUI-Mesh-Quad-Reconstruct|Mstafa-awad/ComfyUI-Mesh-Quad-Reconstruct|74048b3415537e26cc72b46b082a010cd0e357ce"
  "ComfyUI-Memory-Cleaner|Mstafa-awad/ComfyUI-Memory-Cleaner|3357282290278c96ffa0da180d43bc5eac5f2286"
  "LODTailor-The-Mesh-Trimmer-ComfyuiNode|Mstafa-awad/LODTailor-The-Mesh-Trimmer-ComfyuiNode|3d25b7d4aa382fa5dac210eb5d8d0eadc4a4f183"
  "LODTailor-Bake-Forger|Mstafa-awad/LODTailor-Bake-Forger|f13589c22558e3ca49dfa87dce709233eb3cc86b"
  "WTiVo-FastMergeByDistance|Mstafa-awad/WTiVo-FastMergeByDistance|5392949165ceed1e74448b1949d6e0dc9b34dd92"
  "comfyui_ultratex_modular|Mstafa-awad/UltraTex-ComfyUI-nodes|4dea3ff0c61e0ec0aa82808ffe2299f14089db92"
  "ComfyUI-GGUF|city96/ComfyUI-GGUF|4dfc025e4be06ba9c210bd1189546f7af67f445d"
)
# reference repos (not needed to run; used to rebuild the workflows with scripts/make_*.py)
REFS=(
  "_refs/PixelArtistry-Split-Character|pixelartistry/PixelArtistry-Split-Character|422748f89fbe3c77a024c9599e750fdda43508d3"
  "_refs/PixelArtistry-Animated-Characters|pixelartistry/PixelArtistry-Animated-Characters|72fe8c2d2c1c02db5dfdc41598bdeaf13cebecc6"
)

DRY=0 MODELS=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --models) MODELS="${2:?--models needs qwen|trellis|ultratex|direct3d|zimage|all}"; shift ;;
    -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

say() { printf '\n== %s\n' "$*"; }
run() { echo "+ $*"; [[ $DRY == 1 ]] || "$@"; }

checkout() { # dir url sha
  local dir=$1 url=$2 sha=$3
  if [[ -d $dir/.git ]]; then
    if [[ $(git -C "$dir" rev-parse HEAD) == "$sha" ]]; then echo "[ok]   $dir @ ${sha:0:9}"; return; fi
    echo "[move] $dir -> ${sha:0:9}"
    git -C "$dir" cat-file -e "$sha^{commit}" 2>/dev/null || run git -C "$dir" fetch -q origin
    run git -C "$dir" checkout -q "$sha"
  else
    run git clone -q "$url" "$dir"
    run git -C "$dir" checkout -q "$sha"
  fi
}

for tool in git curl uv; do
  command -v "$tool" >/dev/null || { echo "missing: $tool" >&2; exit 1; }
done

say "ComfyUI"
checkout ComfyUI "$COMFY_URL" "$COMFY_SHA"

say "Custom nodes"
[[ $DRY == 1 && ! -d ComfyUI ]] || run mkdir -p ComfyUI/custom_nodes
for n in "${NODES[@]}"; do
  IFS='|' read -r dir repo sha <<<"$n"
  checkout "ComfyUI/custom_nodes/$dir" "https://github.com/$repo.git" "$sha"
done

say "Reference repos"
for n in "${REFS[@]}"; do
  IFS='|' read -r dir repo sha <<<"$n"
  checkout "$dir" "https://github.com/$repo.git" "$sha"
done

say "Python $PYTHON venv (.venv)"
export UV_HTTP_TIMEOUT=600
if [[ -x .venv/bin/python ]]; then
  echo "[ok]   .venv exists ($(.venv/bin/python --version 2>&1))"
else
  run uv python install "$PYTHON"
  run uv venv -q --python-preference only-managed --python "$PYTHON" .venv
fi
if [[ ! -f $CUMESH_WHEEL ]]; then
  run mkdir -p _wheels
  run curl -sSLf -o "$CUMESH_WHEEL" "$CUMESH_URL"
fi
run env VIRTUAL_ENV="$ROOT/.venv" uv pip install -q -r requirements.lock.txt \
  --index-url "$TORCH_INDEX" --extra-index-url https://pypi.org/simple --index-strategy unsafe-best-match
run env VIRTUAL_ENV="$ROOT/.venv" uv pip install -q --no-deps "$CUMESH_WHEEL"

say "Workflows and example images"
U=ComfyUI/user/default
if [[ -L $U/workflows ]]; then
  echo "[ok]   $U/workflows -> $(readlink $U/workflows)"
else
  if [[ -d $U/workflows ]]; then  # workflows saved before this link existed: keep them
    run mv "$U/workflows" "workflows/_from_comfyui_$(date +%Y%m%d%H%M%S)"
  fi
  run mkdir -p "$U"
  run ln -s ../../../workflows "$U/workflows"
fi
run mkdir -p ComfyUI/input
EX=_refs/PixelArtistry-Split-Character/examples  # the creator's example character and parts
for f in "$EX"/*.png "$EX"/parts/*.png; do
  [[ -e $f ]] || continue
  [[ -e ComfyUI/input/$(basename "$f") ]] || run cp -p "$f" ComfyUI/input/
done

if [[ -n $MODELS ]]; then
  say "Models ($MODELS)"
  run scripts/download_models.sh "$MODELS"
fi

if [[ -f models.local.txt ]]; then
  say "Models stored elsewhere on this machine (models.local.txt)"
  run scripts/link_external_models.sh
fi

say "Checks"
if [[ -x $BLENDER ]]; then echo "[ok]   Blender: $BLENDER"
else echo "[warn] Blender not found at $BLENDER: install it there or rebuild the 08 workflows with"
     echo "       scripts/make_linux_workflows.py <upstream 08> workflows/PixelArtistry <your blender>"
fi
command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=name,driver_version --format=csv,noheader \
  || echo "[warn] nvidia-smi not found"
if [[ $DRY == 0 ]]; then
  .venv/bin/python - <<'EOF'
import torch, cumesh, triton
print(f"[ok]   torch {torch.__version__}, CUDA available: {torch.cuda.is_available()}, triton {triton.__version__}")
EOF
fi
[[ -n $MODELS ]] || echo "[info] models not downloaded: ./setup.sh --models all  (or scripts/download_models.sh)"
echo
echo "Done. Start ComfyUI with ./run_comfyui.sh and open http://127.0.0.1:8188"
