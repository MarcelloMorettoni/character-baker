#!/usr/bin/env bash
# Make model files stored elsewhere on this machine show up in ComfyUI, without moving them.
# Reads models.local.txt (lines: "<ComfyUI model folder><TAB><absolute file path>", # comments)
# and symlinks each file into ComfyUI/models/<folder>/external/. Safe to re-run.
#   scripts/link_external_models.sh [list file]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LIST="${1:-$ROOT/models.local.txt}"
[[ -f $LIST ]] || { echo "no list at $LIST"; exit 0; }
n=0 miss=0
while IFS=$'\t' read -r folder path; do
  [[ -z ${folder// } || $folder == \#* ]] && continue
  if [[ ! -f $path ]]; then echo "[missing] $path"; miss=$((miss+1)); continue; fi
  dir="$ROOT/ComfyUI/models/$folder/external"
  mkdir -p "$dir"
  ln -sfn "$path" "$dir/$(basename "$path")"
  n=$((n+1))
done < "$LIST"
echo "linked $n file(s) into ComfyUI/models/*/external/ ($miss missing)"
