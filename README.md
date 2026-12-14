# character-baker

Local ComfyUI setup for building game characters from images:

- the **PixelArtistry Split Character** workflows (upstream:
  github.com/pixelartistry/PixelArtistry-Split-Character, cloned to `_refs/` by `setup.sh`), adapted from the creator's Windows setup
  to this Ubuntu + RTX 4090 machine;
- a **Direct3D-V3** geometry-refine workflow built on top of them.

This folder is a local git repo. It tracks the scripts, workflows and the exact versions of everything; ComfyUI itself, the custom nodes, the Python env and the models
are rebuilt by `setup.sh` and are not in git.

## Start and stop

| Script | What it does |
|---|---|
| `./run_comfyui.sh` | Start ComfyUI in this terminal (Ctrl+C stops it). Open http://127.0.0.1:8188 → left sidebar → **Workflows** |
| `./run_original.sh part.png` | Part → textured low-poly with the original pipeline. Starts ComfyUI in the background if it isn't running |
| `./run_direct3d.sh part.png` | The same with the Direct3D-V3 refine |
| `./cancel_jobs.sh` | Empty the queue and interrupt the running job; ComfyUI keeps running |
| `./stop_comfyui.sh` | Stop the ComfyUI server (refuses while a job runs; `--force` cancels the jobs first) |

Ctrl+C in `run_original.sh` / `run_direct3d.sh` cancels that script's own job (it is interrupted in
ComfyUI too, not just abandoned). ComfyUI stays up for the next job.

| Workflow | What it does | Example input (in `ComfyUI/input`) | Time on the 4090 |
|---|---|---|---|
| PixelArtistry / `07b_Qwen21_Split_All_Parts` | Splits the whole character into body/head/loincloth/arm/leg in one run | `source_cyclops.png` | |
| PixelArtistry / `07_Qwen21_Split_Character_Part` | One part at a time; paste a prompt from `prompts/` | `example_head_crop.png` | 4 min first run, ~25 s after |
| PixelArtistry / `08_Linux_RemeshSolid_…` | **Use this one.** Part image → textured low-poly GLB (TRELLIS.2 → Quad Reconstruct → Remesh solid → LODTailor → Bake Forger → UltraTex) | `head.png`, `body.png`, … | 8–15 min |
| PixelArtistry / `08_Linux_Direct3D_…` | Same as above, with **Direct3D-V3** refining the TRELLIS.2 mesh before Quad Reconstruct. Outputs end in `_d3d` | `head.png`, `body.png`, … | ~16 min |
| PixelArtistry / `08_Part_to_LowPoly_…` | The creator's 08 as published; its WTiVo node fails on Linux (kept for reference) | | |
| CharacterBaker / `Part_TRELLIS2_to_Direct3DV3` | Part image → TRELLIS.2 shape → **Direct3D-V3 1.1** refine 512→1024→1536 → GLB (geometry only) | `head.png` | ~11 min |

Outputs: `ComfyUI/output/` (`split_parts/`, `3d/`, `ultratex/`).

### From the command line (no UI)

Two scripts run the part → low-poly pipeline on any part image (they start ComfyUI if needed):

```bash
./run_original.sh  ComfyUI/input/head.png          # 08_Linux_RemeshSolid
./run_direct3d.sh  ComfyUI/input/head.png          # 08_Linux_Direct3D
./run_direct3d.sh  head.png arm.png leg.png --seed 7   # several parts, own seed
```

They upload the image, queue the graph, wait, and print the output files. The graphs are API
exports in `workflows_api/`; after changing a workflow in the UI, re-export it there
(Workflow menu → Export (API), `part_to_lowpoly_original.json` / `part_to_lowpoly_direct3d.json`).
The creator's guide, settings table and troubleshooting are in the upstream README.

Render any GLB to a PNG sheet (front + 3/4 view) for a quick look:

```bash
/data/blender/blender-5.2.0-linux-x64/blender -b -P scripts/render_glb.py -- renders/out.png a.glb b.glb --clay
```

## Rebuild from scratch

On this machine or another Ubuntu box with an NVIDIA GPU, `git`, `curl` and
[uv](https://docs.astral.sh/uv/):

```bash
git clone https://github.com/MarcelloMorettoni/character-baker.git
cd character-baker
./setup.sh --models all
```

`setup.sh` is safe to re-run; it skips what is already in place. It:

- clones ComfyUI and the 8 custom nodes at the pinned commits;
- clones the creator's repos into `_refs/`;
- creates `.venv` (uv-managed Python 3.12.14) and installs `requirements.lock.txt`, the exact
  packages of the tested env (torch 2.9.1 + cu128), plus the CuMesh wheel from `_wheels/`;
- links `ComfyUI/user/default/workflows` → `workflows/` and copies the creator's example character
  and parts into `ComfyUI/input`;
- with `--models`, downloads the weights (`all`, or `qwen` | `trellis` | `ultratex` | `direct3d`; `zimage` adds Z-Image Turbo for ComfyUI's template;
  ~52 GB in total).

Use `./setup.sh --dry-run` to see the steps without running them. Blender is expected at
`/data/blender/blender-5.2.0-linux-x64/blender` (the path is stored in the 08 workflows; to use
another one, rebuild them with `scripts/make_linux_workflows.py`).

To update a pin (e.g. a newer ComfyUI): change the SHA in `setup.sh`, run it, test, then refresh
the lock with `VIRTUAL_ENV=.venv uv pip freeze | grep -v '^cumesh'` into `requirements.lock.txt`
(keep its header) and commit.

## Models stored elsewhere on this machine

`models.local.txt` (not in git) lists model files that live in other folders (other apps, Dropbox,
the DATA drive). `scripts/link_external_models.sh` (also run by `setup.sh`) symlinks each into
`ComfyUI/models/<folder>/external/`, so they show up in ComfyUI's loaders under `external/`
without being moved or copied. Add a line (`<folder><TAB><path>`) and re-run it to add more.

## Layout

```
character-baker/
├── setup.sh                  rebuild everything that is not in git (see above)
├── requirements.lock.txt     exact Python packages of the working env
├── run_comfyui.sh            start ComfyUI (127.0.0.1:8188)
├── run_original.sh           part image → low-poly, original pipeline (starts ComfyUI if needed)
├── run_direct3d.sh           part image → low-poly, with Direct3D-V3 refine
├── cancel_jobs.sh            empty the ComfyUI queue + interrupt the running job
├── stop_comfyui.sh           stop the ComfyUI server
├── workflows/                ComfyUI workflows, shown in its Workflows sidebar (linked from ComfyUI/user/default/workflows)
│   ├── PixelArtistry/        creator's 07, 07b, 08 + the Linux 08 and 08 + Direct3D versions
│   └── CharacterBaker/       standalone TRELLIS.2 → Direct3D-V3 test
├── workflows_api/            API exports of the two 08 Linux workflows (used by the run_ scripts)
├── .venv/                    uv-managed Python 3.12.14, torch 2.9.1 + CUDA 12.8, triton 3.5.1
├── ComfyUI/                  ComfyUI master (2026-12-13, after v0.48.2: needed for Direct3D-V3 1.1)
│   ├── custom_nodes/         MostAadTech 3D nodes, UltraTex, GGUF (pinned to the creator's commits)
│   ├── models/               all weights (~52 GB)
│   ├── input/                images ComfyUI loads (examples + your uploads)
│   └── output/               results (3d/, ultratex/, split_parts/)
├── prompts/                  Qwen part prompts from the creator
├── renders/                  PNG renders of results (local only)
├── scripts/
│   ├── download_models.sh        resumable: qwen | trellis | ultratex | direct3d | zimage | all
│   ├── make_linux_workflows.py   rebuilds the 08 copies from upstream
│   ├── make_direct3d_workflow.py builds the 08 + Direct3D and the standalone Direct3D workflows
│   ├── run_part.py               command-line runner behind run_original.sh / run_direct3d.sh
│   ├── link_external_models.sh   links the files in models.local.txt into ComfyUI/models
│   └── render_glb.py             Blender contact-sheet renderer
├── LICENSES/                 licenses of the third-party files included here
├── _wheels/                  prebuilt Linux CuMesh wheel (torch 2.9.1, cp312) from visualbruno/ComfyUI-Trellis2
├── _refs/                    creator's repos (cloned by setup.sh) + official Direct3D-V3 example workflow
└── logs/

Not in git (.gitignore): ComfyUI/, .venv*/, logs/, renders/, the cloned _refs repos.
```

## Differences from the creator's Windows setup (and why)

- **Stale settings in the upstream 08 JSON.** Each node stores its settings twice; the
  `widgets_values_named` copy is left over from the creator's workflow 05, and newer ComfyUI
  frontends read it first: TRELLIS at 1536 instead of 1024 (the README warns this stalls), Pixal3D
  instead of TRELLIS.2, Q6_K text encoder, 12 MR views, 4096 textures, a different image. The
  build script drops that copy so the creator's real settings apply.
- **WTiVo → RemeshMesh (solid).** WTiVo ships only Windows binaries (no source). ComfyUI core's
  `RemeshMesh` in `solid` mode runs the same CelloCut inside/outside graph cut, so it takes
  WTiVo's slot with its settings (1024 grid, fill 20, keep the largest part). Simply skipping the
  step broke the low-poly: LODTailor got a non-watertight mesh and returned 1,640 fragments.
  With Remesh solid the head comes out as a clean 4.3k-triangle textured low-poly
  (`renders/head_lowpoly_final_*.png`); about 170 small beard islands stay separate, so it is
  not fully watertight.
- **torch 2.9.1 instead of 2.8.** 2.8 was only needed for WTiVo's Windows build; the prebuilt
  Linux CuMesh wheel (Quad Reconstruct) exists for 2.9.1. CuMesh links CUDA 12, so stay on cu128
  even though ComfyUI prints a "CUDA below 13" warning.
- **uv-managed Python**, not Ubuntu's: UltraTex's Triton kernels compile at runtime and need
  `Python.h`, which the system Python lacks without `python3.12-dev`. The old venv is still at
  `.venv-systempython/` (5 GB, unused, not in git) and can be deleted.
- **Blender** path set to `/data/blender/blender-5.2.0-linux-x64/blender` (creator tested 5.2.2).
- **Fast Merge** uses its pure-Python weld (the native DLL is Windows-only).

## Direct3D-V3 notes

- It **refines** an existing mesh from a front image; it does not texture. Here it gets the
  TRELLIS.2 mesh and the same part image, in one graph, so the frames match.
- On the cyclops head it turned TRELLIS.2's fuzzy beard into sculpted strands and sharpened the
  wrinkles, eye, scar and ears (`renders/head_trellis2_vs_direct3d_clay.png`). Sides and back are
  softer: it only saw the front. The Conditioning node also takes left/back/right views.
- In the full 08 pipeline (`08_Linux_Direct3D`, `./run_direct3d.sh`) the refined mesh replaces the
  raw TRELLIS.2 mesh before Quad Reconstruct. On the cyclops head the final low-poly is about the
  same size (4.5k vs 4.3k triangles), but nose, lips, brow and ears read clearly in clay, and the
  beard is one coherent mass instead of jagged shards (`renders/head_final_original_vs_direct3d_*.png`,
  top = original, bottom = Direct3D). Total 15.5 min vs 8 min.
- The authors note that clay renders or normal maps work better as the front image than colour art.
- Models: Direct3D-V3 **1.1** bf16 (3 × 3 GB) + DINOv3 ViT-H. Settings from the official example
  (ComfyUI PR #18144): lcm, 15 steps, cfg 1, CFG Override 4 over 0.1–0.9.

## Credits and licenses

- Workflows 07, 07b and 08 (and the Linux / Direct3D versions derived from them) and the prompts
  are by PixelArtistry, MIT: `LICENSES/PixelArtistry-Split-Character.txt`. Their example
  character images are not redistributed here; `setup.sh` copies them from the creator's repo.
- `_wheels/cumesh-…whl`: CuMesh by Jianfeng Xiang, MIT (`LICENSES/CuMesh.txt`), Linux build from
  visualbruno/ComfyUI-Trellis2.
- `_refs/direct3d/direct3d_v3_refine_example.json`: the official example from ComfyUI (GPL-3.0).
- ComfyUI, the custom nodes and the models are fetched by `setup.sh` and keep their own licenses.
