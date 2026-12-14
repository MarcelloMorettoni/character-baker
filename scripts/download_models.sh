#!/usr/bin/env bash
# Download the models used by the PixelArtistry Split Character workflows.
# Resumable: re-run it any time, finished files are skipped.
#
#   scripts/download_models.sh qwen      # workflows 07 / 07b (part split, ~30 GB)
#   scripts/download_models.sh trellis   # workflow 08: TRELLIS.2 / Pixal3D / MoGe / BiRefNet
#   scripts/download_models.sh ultratex  # workflow 08: UltraTex texturing (FLUX.2 Klein GGUF + LoRAs)
#   scripts/download_models.sh direct3d  # Direct3D-V3 1.1 geometry refiner (~11 GB)
#   scripts/download_models.sh all       # everything above (the character pipeline)
#   scripts/download_models.sh zimage    # Z-Image Turbo (ComfyUI's built-in template; text -> image, ~21 GB)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
M="$ROOT/ComfyUI/models"
HF="https://huggingface.co"

get() { # folder file url
  local dir="$M/$1" out="$M/$1/$2"
  mkdir -p "$dir"
  if [[ -f "$out" ]]; then echo "[ok]   $1/$2"; return; fi
  echo "[get]  $1/$2"
  curl -sS -L --fail --retry 5 --retry-delay 5 -C - -o "$out.part" "$3"
  mv "$out.part" "$out"
}

qwen() {
  get diffusion_models qwen_image_2.1_int8_convrot.safetensors \
    "$HF/Comfy-Org/Qwen-Image-2.1/resolve/main/diffusion_models/qwen_image_2.1_int8_convrot.safetensors"
  get text_encoders qwen3vl_8b_int8_convrot.safetensors \
    "$HF/Comfy-Org/Qwen-Image-2.1/resolve/main/text_encoders/qwen3vl_8b_int8_convrot.safetensors"
  get vae qwen_image_2.1_vae_bf16.safetensors \
    "$HF/Comfy-Org/Qwen-Image-2.1/resolve/main/vae/qwen_image_2.1_vae_bf16.safetensors"
}

trellis() {
  get diffusion_models trellis_2_int8_convrot.safetensors \
    "$HF/Comfy-Org/TRELLIS.2/resolve/main/diffusion_models/trellis_2_int8_convrot.safetensors"
  get diffusion_models pixal3d_int8_convrot.safetensors \
    "$HF/Comfy-Org/Pixal3D/resolve/main/diffusion_models/pixal3d_int8_convrot.safetensors"
  get vae trellis_2_shape_vae_bf16.safetensors \
    "$HF/Comfy-Org/Pixal3D/resolve/main/vae/trellis_2_shape_vae_bf16.safetensors"
  get vae trellis_2_texture_vae_bf16.safetensors \
    "$HF/Comfy-Org/Pixal3D/resolve/main/vae/trellis_2_texture_vae_bf16.safetensors"
  get clip_vision dino_v3_L_naf_fp32.safetensors \
    "$HF/Comfy-Org/Pixal3D/resolve/main/clip_vision/dino_v3_L_naf_fp32.safetensors"
  get geometry_estimation moge_2_vitl_normal_fp16.safetensors \
    "$HF/Comfy-Org/MoGe/resolve/main/geometry_estimation/moge_2_vitl_normal_fp16.safetensors"
  get background_removal birefnet.safetensors \
    "$HF/Comfy-Org/BiRefNet/resolve/main/background_removal/birefnet.safetensors"
}

ultratex() {
  get diffusion_models flux-2-klein-base-9b-Q4_0.gguf \
    "$HF/unsloth/FLUX.2-klein-base-9B-GGUF/resolve/main/flux-2-klein-base-9b-Q4_0.gguf"
  get text_encoders Qwen3-8B-Q4_K_M.gguf \
    "$HF/unsloth/Qwen3-8B-GGUF/resolve/main/Qwen3-8B-Q4_K_M.gguf"
  get vae flux2-vae.safetensors \
    "$HF/Comfy-Org/flux2-dev/resolve/main/split_files/vae/flux2-vae.safetensors"
  # UltraTex LoRAs are hosted on ModelScope; both are named dit_lora.safetensors upstream.
  get loras ultratex_flux2.safetensors \
    "https://www.modelscope.ai/models/Yibo-Zhang/UltraTex/resolve/master/flux2/lora/dit_lora.safetensors"
  get loras ultratex_flux2_mr.safetensors \
    "https://www.modelscope.ai/models/Yibo-Zhang/UltraTex/resolve/master/flux2_mr/lora/dit_lora.safetensors"
  get ultratex ultratex_flux2_decoder.pt \
    "https://www.modelscope.ai/models/Yibo-Zhang/UltraTex/resolve/master/flux2/decoder.pt"
}

direct3d() {
  # Direct3D-V3 1.1: geometry refiner (coarse mesh + images -> detailed mesh), stages 512/1024/1536
  get clip_vision dino_v3_vit_h_bf16.safetensors \
    "$HF/Comfy-Org/Direct3D-v3/resolve/main/clip_vision/dino_v3_vit_h_bf16.safetensors"
  for r in 512 1024 1536; do
    get diffusion_models direct3d_v3_1.1_${r}_bf16.safetensors \
      "$HF/Comfy-Org/Direct3D-v3/resolve/main/diffusion_models/direct3d_v3_1.1_${r}_bf16.safetensors"
  done
}

zimage() {
  # Z-Image Turbo: fast text -> image, e.g. concept art / character sheets to feed workflow 07
  local B="$HF/Comfy-Org/z_image_turbo/resolve/main/split_files"
  get diffusion_models z_image_turbo_bf16.safetensors "$B/diffusion_models/z_image_turbo_bf16.safetensors"
  get text_encoders qwen_3_4b.safetensors "$B/text_encoders/qwen_3_4b.safetensors"
  get vae ae.safetensors "$B/vae/ae.safetensors"
}

case "${1:-all}" in
  qwen) qwen ;;
  trellis) trellis ;;
  ultratex) ultratex ;;
  direct3d) direct3d ;;
  zimage) zimage ;;
  all) qwen; trellis; ultratex; direct3d ;;
  *) echo "usage: $0 [qwen|trellis|ultratex|direct3d|zimage|all]"; exit 1 ;;
esac
echo "done."
