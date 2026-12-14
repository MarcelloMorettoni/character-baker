#!/usr/bin/env bash
# Cancel ComfyUI work: empty the queue and interrupt the job that is running. ComfyUI keeps running.
# usage: ./cancel_jobs.sh [--server http://127.0.0.1:8188]
set -euo pipefail
SRV="http://127.0.0.1:8188"
[[ ${1:-} == --server ]] && SRV="${2:?}"
curl -sf -m 5 "$SRV/system_stats" >/dev/null || { echo "ComfyUI is not running at $SRV"; exit 0; }
q=$(curl -sf -m 10 "$SRV/queue")
running=$(python3 -c 'import json,sys; q=json.loads(sys.argv[1]); print(len(q["queue_running"]), len(q["queue_pending"]))' "$q")
read -r nrun npend <<<"$running"
curl -sf -m 10 -X POST -H 'Content-Type: application/json' -d '{"clear": true}' "$SRV/queue" >/dev/null
curl -sf -m 10 -X POST "$SRV/interrupt" >/dev/null
echo "removed $npend queued job(s), interrupted $nrun running job(s)"
