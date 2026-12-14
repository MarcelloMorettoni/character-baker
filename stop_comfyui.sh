#!/usr/bin/env bash
# Stop the ComfyUI server started from this folder (./run_comfyui.sh or the run_*.sh scripts).
# Refuses while a job is running or queued; --force cancels the jobs first.
# usage: ./stop_comfyui.sh [--force]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
SRV="http://127.0.0.1:8188"

pids=()
for p in $(pgrep -f "^[^ ]*python[0-9.]* ComfyUI/main.py" || true); do  # servers started from this repo
  [[ $(readlink "/proc/$p/cwd" 2>/dev/null) == "$ROOT" ]] && pids+=("$p")
done
[[ ${#pids[@]} -gt 0 ]] || { echo "ComfyUI is not running from $ROOT"; exit 0; }

if q=$(curl -sf -m 5 "$SRV/queue"); then
  busy=$(python3 -c 'import json,sys; q=json.loads(sys.argv[1]); print(len(q["queue_running"])+len(q["queue_pending"]))' "$q")
  if [[ $busy -gt 0 ]]; then
    if [[ ${1:-} == --force ]]; then "$ROOT/cancel_jobs.sh"
    else echo "ComfyUI has $busy job(s) running or queued. Use --force to cancel them and stop."; exit 1
    fi
  fi
fi

echo "stopping ComfyUI (pid ${pids[*]})"
kill -TERM "${pids[@]}"
for _ in $(seq 30); do
  alive=0; for p in "${pids[@]}"; do kill -0 "$p" 2>/dev/null && alive=1; done
  [[ $alive == 0 ]] && { echo "stopped"; exit 0; }
  sleep 1
done
echo "still running after 30 s: kill -9 ${pids[*]}"; exit 1
