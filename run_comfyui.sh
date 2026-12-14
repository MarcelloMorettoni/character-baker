#!/usr/bin/env bash
# Start ComfyUI for the character-baker workflows. Open http://127.0.0.1:8188
# Extra args pass through, e.g.  ./run_comfyui.sh --port 8190
cd "$(dirname "$0")"
source .venv/bin/activate
exec python ComfyUI/main.py --listen 127.0.0.1 --port 8188 "$@"
