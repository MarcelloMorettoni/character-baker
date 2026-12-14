#!/usr/bin/env bash
# Part image(s) -> textured low-poly GLB via the direct3d pipeline. ComfyUI must be running (./run_comfyui.sh).
# usage: ./run_direct3d.sh part.png [more.png ...] [--seed N]
D="$(cd "$(dirname "$0")" && pwd)"
exec "$D/.venv/bin/python" "$D/scripts/run_part.py" direct3d "$@"
