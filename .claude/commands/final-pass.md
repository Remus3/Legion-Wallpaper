---
description: Stage 3 final pass - masked anime-face/eye repair (ComfyUI headless with an illustration checkpoint; NEVER CodeFormer/GFPGAN on illustrations), debanding, and exact 2560x1440 conformance, gated by G1+G2 style checks. Use when images sit in 5.Final Scratch or the operator says "final pass".
---

> **SUBAGENT-FIRST (standing protocol).**
> 1. **Spec first:** a Plan/design subagent emits the per-image plan (detected faces/eyes, proposed repair masks, deband regions, resize op) BEFORE any pixel changes; verify it vs ground truth (`tools/lw_pipeline.py status`, `ops/runtime/pipeline_state.json`, actual detection crops) - never scaffold on assumptions.
> 2. **Start:** re-probe the live pipeline state, then act on the request as given. Do not stop to confirm intent; state the assumption. Only image approval waits for the operator.
> 3. **Workers:** for a large batch, split it into per-image worker sub-agents on disjoint slugs with one merger; a small batch needs none. A read-only `verifier` subagent gate before any "done" claim.
> 4. **Kit v10 (MAIN 0839):** no inline exception. The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it. See `CLAUDE.md` FLEET-COMMON banner.

Contract references: `docs/research/PIPELINE_STATE_MACHINE.md` (stage semantics 2.8), `docs/research/UPSCALE_TOOLCHAIN.md` (face-repair doctrine), `docs/research/CLEANING_INPAINT.md` (SD inpaint tier), `docs/research/AUDIT_GATES.md` (G1/G2 + 3.5 eye checks). Stage doctrine: polish only - eyes/irises/skin, banding/color, exact-dimension conformance. Diffusion inpainting CHANGES content, so this stage is always human-gated.

**HARD RULE: NEVER run CodeFormer or GFPGAN on illustrations.** They are photo-trained face restorers and harm illustrated faces (realistic noses pasted onto anime faces, horror-adjacent distortion). The correct approach is anime-trained detection + masked diffusion inpainting.

### 0. Preflight (mandatory, before touching any image)

1. Run: `python tools/lw_pipeline.py status`
   - If `tools/lw_pipeline.py` is missing or errors, STOP and report (single-writer rule).
2. Read the tail (last ~20 lines) of `PIPELINE_LOG.md` at the project root - prior REJECT notes on target slugs are the retry hints.
3. Targets: slugs in `images\5.Final Scratch\` (EDITING substate). Images in `images\4.Cleaning Done\` enter via `... lw_pipeline.py start-stage <slug>` (dry-run first) which creates `_finalinitial`.
4. Tooling readiness. If a tool is missing, install it by the `docs/RESTORATION_PLAN.md` checklist and go on; degrade only when the install fails:
   - **Face/eye detection:** anime-face-detector (mmdet/mmpose, 28 landmarks) in its venv, else the zero-dep fallback `lbpcascade_animeface` (OpenCV LBP cascade XML) with generous crops. Neither -> skip the face step for that slug and record it.
   - **ComfyUI headless:** installed outside the repo (`comfy_dir()` in `tools/lw_comfy.py`), driven over its HTTP API. Face repair runs only when `face_repair.enabled` in `config/final_pass.json` is true; it ships false until ADR-014 is ratified. While it is off, or if ComfyUI fails, skip face/eye repair and do the deband and conformance steps. Never substitute a photo face restorer.
   - **Metrics venv** (G1/G2 numbers) per RESTORATION_PLAN.md. Unavailable -> OpenCV-only checks + operator review flag.

### Driver

`python tools/lw_final_pass.py <slug> --work-dir <dir>` (or `--slugs-file <file>`; `--dry-run` first; `<dir>` from `python tools/lw_paths.py scratch <name>`) runs sections 1 to 5 for each slug: gated face repair, deband, conform, G1 and G2, `save-working`, and `submit` on PASS or FLAG. A FAIL is listed and not submitted. The sections below are its contract.

### 1. Masked face/eye repair (per slug, human-gated)

1. Detect anime faces; derive eye crops (landmarks if available, else upper-central face heuristic). Run the cheap eye checks (iris mirror-similarity, specular-highlight count 1-4, edge coherence) - log-only heuristics that PRIORITIZE which faces need repair.
2. For each region needing repair: build a tight mask (face or eye bbox, dilated ~8 px). **Never inpaint without a mask; never run a full-image diffusion pass.**
3. Inpaint the masked region via ComfyUI headless (illustration checkpoint, inpaint workflow, fixed seed recorded in params).
4. G2-style verification per masked edit: OUTSIDE the dilated mask SSIM >= 0.995 + mean abs diff <= 1/255 (hard); INSIDE the mask change-happened + the eye checks re-run (the repaired eye must not score worse than before).
5. Register each accepted repair: `... lw_pipeline.py save-working <slug> --from <path> --tool comfyui --params <json-with-checkpoint-seed-mask>`.

### 2. Debanding

- Detect banding in smooth regions (band edge density per AUDIT_GATES.md 3.3). Apply targeted debanding to affected regions only; verify DELTA mode: output band edge density <= input, and the fix must not blur detail elsewhere (outside-region identity like any masked edit).

### 3. Conformance to exactly 2560x1440

- Final geometry: exactly 2560x1440. If the working image is larger, ONE Lanczos downscale (this is the sanctioned second resample of the whole pipeline; there is no third). Never upscale here - if the image is smaller than 2560x1440, the first pass failed: reject back with a note instead of stretching.
- Format checks: PNG, sRGB, 8-bit.

### 4. G1 + G2 style gates

- G1 FR drift vs `_finalinitial` at common scale: MS-SSIM/LPIPS within the flag bands, laplacian ratio sane, halo detector clean, banding within the `tools/lw_g1_gate.py` thresholds.
- G2 masked-edit identity: every masked repair already verified in-line (section 1.4); re-assert the composite (all-edits-combined outside-union-of-masks identity).
- Log every metric to the manifest. Hard fail -> do not submit; loop or queue for the operator.

Any helper script authored here that spawns subprocesses MUST pass `creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)` (Legion focus-steal rule).

### 5. Submit for authorization

- `... lw_pipeline.py submit <slug>` -> `_finalneedauth.png`. Operator approves (-> `_finaldone` + move to `images\6.Final Done\`) or rejects with a note. This command never self-approves - diffusion output is always human-gated.

### 6. Log/state update + banner

1. Confirm `PIPELINE_LOG.md` gained the transition lines and `ops/runtime/pipeline_state.json` is fresh (re-run `... lw_pipeline.py scan` if in doubt).
2. Print the closing banner (one ASCII line):

```
LW FINAL PASS | processed=<n> faces-repaired=<r> debanded=<d> conformed=<c> | submitted=<k> gate-fail=<f> | next: approve/reject via lw_pipeline
```
