#!/usr/bin/env bash
# Part image(s) -> textured low-poly GLB via the direct3d pipeline. Starts ComfyUI if it is not running;
# Ctrl+C cancels the job. Stop ComfyUI afterwards with ./stop_comfyui.sh.
# usage: ./run_direct3d.sh part.png [more.png ...] [--seed N]
D="$(cd "$(dirname "$0")" && pwd)"
exec "$D/.venv/bin/python" "$D/scripts/run_part.py" direct3d "$@"
