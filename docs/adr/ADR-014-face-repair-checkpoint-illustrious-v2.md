# ADR-014: Face-repair checkpoint = Illustrious-XL v2.0 (guide 1024 / max 2048 / denoise 0.30), Animagine XL 4.0 fallback

**Date:** 2026-12-07
**Status:** Proposed - pending operator ratification

## Context

ROADMAP FACE-BRINGUP step 3 needs one checkpoint for the stage-3 masked
face/eye repair (final pass, `tools/lw_comfy.py` FaceDetailer workflow,
ComfyUI headless at `<sidecar-drive>:\Sidecars\LW\ComfyUI`). The 2026-12-07
bench (`docs/research/2026-12-07-face-bringup-bench.md`, LEDGER 410) ran 4
SDXL anime checkpoints x 5 frames x 2 parameter sets of masked FaceDetailer:

- Outside-mask identity held on all 40 runs (0 changed px outside the mask).
- Set B (guide 1024 / max 2048 / denoise 0.30) halved face LPIPS against set A
  (0.12 -> 0.05) and removed the iris colour drift set A showed.
- Blind rank-sum of shuffled crop sheets over both sets (lower = better):
  Illustrious-XL v2.0 17, Animagine XL 4.0 20, WAI-illustrious v17 20,
  NoobAI-XL v1.1 23. Metrics within noise of each other.
- No checkpoint clearly improved an already-clean face; every run softens the
  face crop (face laplacian ratio 0.60-0.72) and darkens Sona's skin.

Alternatives considered:

- **Animagine XL 4.0 opt** - runner-up (rank 20); zero download (already the
  lw-gen base under ADR-011); CreativeML Open RAIL++-M.
- **WAI-illustrious-SDXL v17** - best face sharpness in set B (0.723) and rank
  20, but a Civitai merge whose licence is inherited, not separately verified.
- **NoobAI-XL v1.1 eps** - last in the blind ranking (23); fair-ai-public-
  license-1.0-sd share-alike terms.
- **CodeFormer / GFPGAN** - never; photo-trained face restorers are a hard
  exclusion on illustrations (final-pass skill, RESTORATION_PLAN 2.3).

## Decision

Proposed: the final-pass face repair uses **Illustrious-XL v2.0** at **guide
1024 / max 2048 / denoise 0.30** (bench set B, the `lw_comfy` defaults), fixed
seed recorded per edit. **Animagine XL 4.0 opt** is the fallback when the
Illustrious weight is absent. The pass ships behind
`config/final_pass.json` `face_repair.enabled` = false until the operator
ratifies this ADR; it runs only on faces the eye checks flag, and every face
edit passes the per-edit guards (iris hue, skin tone, face sharpness, outside-
mask identity) or is reverted.

Why: best combined blind rank, metrics within noise of the field, and the most
permissive licence (openrail-m card) of the Illustrious/NoobAI family.

Scope: this ADR does NOT touch ADR-011. The lw-gen generation base stays
Animagine XL 4.0; this decision covers only the stage-3 face-repair
checkpoint, a different job (masked low-denoise repair of an existing face,
not generation from a brief).

## Consequences

**Good:** One named checkpoint and parameter set for the face pass; a zero-
download fallback; repair limited to flagged faces with revert-on-fail guards,
so a clean face is never softened for nothing.
**Trade-off:** One more 6.9 GB weight in the sidecar store; the guards reject
most edits on clean faces by design (the bench showed softening on every run).
**Watch for:** the eye-check flag rules and the guard thresholds are
UNVALIDATED heuristics (AUDIT_GATES 3.5) until calibrated against operator
verdicts on real flagged faces.

**Reverse if:** the operator picks another checkpoint from the bench crop
sheets, or a re-bench on eye-flagged faces (ROADMAP FACE-BRINGUP step 4)
ranks another checkpoint above Illustrious-XL v2.0 by blind review with the
guards' accept rate no worse.
