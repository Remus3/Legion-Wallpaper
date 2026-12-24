---
description: Stage 2 cleaning pass - watermark/artifact removal via the detect -> gate -> mask -> LaMa inpaint -> verify loop with a hard outside-mask identity assertion; gate rejects fall back to the human QA queue (IOPaint web UI). NEVER inpaint without a mask. Use when images sit in 3.Cleaning Scratch or the operator says "cleaning pass".
---

> **SUBAGENT-FIRST (standing protocol).**
> 1. **Spec first:** a Plan/design subagent emits the per-image plan (detections found, proposed masks, inpaint engine) BEFORE any pixel changes; verify it vs ground truth (`tools/lw_pipeline.py status`, `ops/runtime/pipeline_state.json`, the actual detection overlays) - never scaffold on assumptions.
> 2. **Start:** re-probe the live pipeline state, then act on the request as given. Do not stop to confirm intent; state the assumption. Only image approval waits for the operator.
> 3. **Workers:** for a large batch, split it into per-image worker sub-agents on disjoint slugs with one merger; a small batch needs none. A read-only `verifier` subagent gate before any "done" claim.
> 4. **Kit v10 (MAIN 0839):** no inline exception. The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it. See `CLAUDE.md` FLEET-COMMON banner.

Contract references: `docs/research/CLEANING_INPAINT.md` (stack + install), `docs/research/AUDIT_GATES.md` (G2 gate, 1.3 + 3.4), `docs/research/PIPELINE_STATE_MACHINE.md` (T2/T3/T4). Stage doctrine: SCALPEL, not sledgehammer - masked inpainting only, no full-image regeneration, ever. **NEVER inpaint without a mask.**

### 0. Preflight (mandatory, before touching any image)

1. Run: `python tools/lw_pipeline.py status`
   - If `tools/lw_pipeline.py` is missing or errors, STOP and report (single-writer rule).
2. Read the tail (last ~20 lines) of `PIPELINE_LOG.md` at the project root - prior REJECT notes on target slugs are the retry hints.
3. Targets: slugs in `images\3.Cleaning Scratch\` (EDITING substate). Images still in `images\2.First Pass Done\` enter via `... lw_pipeline.py start-stage <slug>` (dry-run first) which creates `_cleaninitial`.
4. Tooling readiness. If a tool is missing, install it by the `docs/RESTORATION_PLAN.md` checklist and go on (IOPaint only at the pinned version below); degrade only when the install fails:
   - **Detection + inpaint venv:** `%SystemDrive%\Tools\lw-clean\venv` (torch cu128 + ultralytics + easyocr + simple-lama-inpainting + opencv-python). Missing -> detection degrades to the cheap high-pass corner/edge pre-filter + operator eyeballing; inpainting is unavailable -> queue images for the human QA route instead.
   - **Watermark detector weights:** anti-watermark YOLO weights (e.g. joycaption-watermark-detection yolo11x) downloaded per RESTORATION_PLAN.md. Missing -> OCR-only detection (EasyOCR) + template sweep.
   - **Human QA fallback:** IOPaint 1.6.0 under `%LOCALAPPDATA%\Python\pythoncore-3.11-64\python.exe` (verified live 2026-08-22). Unavailable -> rejects queue as manifest notes until it is back.
   - **IOPaint upstream risk (LW-IOPAINT-RISK, MAIN W44 2026-10-31):** IOPaint is archived upstream (MAIN-reported: no fixes since 2025-04; PyPI's newest release is still 1.6.0, read 2026-10-31). PINNED: `iopaint==1.6.0` on that py3.11 install (torch 2.11.0+cu128), read back with `pip show iopaint` 2026-10-31. Never `pip install -U iopaint`; a reinstall is `python -m pip install iopaint==1.6.0`. FALLBACK when IOPaint will not start or breaks on a dependency: run the same LaMa model headless from the lw-clean venv with an operator-supplied box - `lw_clean_iopaint.py <slug> --region x0,y0,x1,y1` (repeat per mark; same masked LaMa, same outside-mask identity check) - and if that venv is down too, the reject stays queued as a manifest note (never an unmasked inpaint).
   - **QA slider (LW-QA-SLIDER):** `python tools/lw_qa_slider.py [--slug <slug>]` writes `ops/runtime/review/qa_slider.html` - one NEEDAUTH item, `_<stage>initial` (N-1) against `_<stage>needauth` (N) in one box with a drag divider, newest gate audit beside it; `--list` prints the queue. Read-only.

### Driver

Run `tools/lw_clean_pass.py` with the lw-clean venv's python: `<slug>` or `--all-scratch`, `--dry-run` first (detect and gate only). It does sections 1 to 3, writes its files to `ops/runtime/clean/`, and PRINTS the `save-working` and `submit` commands; it changes no pipeline state, so look at the result and then run the printed commands. The sections below are its contract.

### 1. DETECT (per slug, on the current working image)

- Run the watermark detector (YOLO, imgsz=1024) + EasyOCR text detection over the FULL image - never assume fixed watermark positions (the corpus's confirmed class is baked-in artist-credit strips, e.g. bottom-edge text, mixed latin + CJK).
- Corner/center-bottom template sweep against the known wallpaper-site watermark library.
- Cheap high-pass pre-filter (deviation from 9px median) as a hint layer only - it fires on fine art detail; it is a pre-filter, not a decider.
- OPERATOR REVIEW SEEDS come first: if `ops/runtime/clean/<slug>/<slug>_review_seeds.json` exists (written by `python tools/lw_review_threads.py seed-mask <slug>` from marks the operator placed on the review bench and promoted), every seed box is a confirmed residue ROI - the operator's eye found it, so it is never down-ranked by a detector score and "no detections" is NOT a valid outcome for that slug. A seed is a locator: build the complete mask around it (dark outline included), then answer the mark's thread with the after crop (`lw_review_threads.py answer`).
- No detections (and no review seeds) -> record "clean scan" in the manifest and skip to section 5 (an image can legitimately need zero cleaning).

### 2. GATE the detections

- Confident text/logo detections (detector confidence >= 0.5 AND OCR corroboration or template hit) -> proceed to mask.
- Low-confidence or art-vs-watermark ambiguity -> HUMAN QA QUEUE: do not guess. Queue the image for the operator with detection overlays.

### 3. MASK -> INPAINT -> VERIFY loop (per detection region)

1. **Mask:** build a white-on-black PNG mask from the detection boxes, dilated ~8 px. The mask is saved next to the working file (scratch side-files are protected from GC by FM-13).
2. **Inpaint:** LaMa via simple-lama-inpainting (primary batch engine) - masked region ONLY. LaMa does not hallucinate new content, which keeps the audit story simple. Large reconstructions (missing content) are NOT this stage - defer to /final-pass masked repair.
3. **Verify (G2 gate, hard):**
   - OUTSIDE the dilated mask: SSIM >= 0.995 AND mean abs diff <= 1/255 - the identity assertion. Any violation = pipeline bug (full-image pass slipped through) - HARD FAIL, discard the output.
   - INSIDE the mask: change-happened check (SSIM vs original patch <= 0.90, else the inpaint no-opped - fail); text-residue check = re-inpaint matched filter `residue_mf` (strokes from the pre-clean image inside each detected box; |median| > 3.0 levels = flag `residue_mf`, failed probe = flag `residue_mf_error`; the OCR+MSER fail arm was retired in R2b, LEDGER 270); seam check (`seam_step` contour-normal step > bar = flag; ring SSIM is info only since R3b).
4. Verify pass -> register: `... lw_pipeline.py save-working <slug> --from <path> --tool lama --params <json-with-mask-bbox>`.
5. Verify fail -> human QA queue (ONE attempt: `max_attempts` defaults to 1, and
   a repeat attempt recomputes bit-identical pixels).
6. **ONE ENGINE PER SUBMISSION (ADR-009).** Do NOT answer a REJECT by climbing
   the lama -> sdxl -> iopaint ladder: measured over the whole cleaning stage, a
   second engine won 0 of the 3 adjudicated slugs, sdxl lost seam to lama in
   14/15, and iopaint's seam wins are bought by repainting 2.66x the area (all 9
   rejected). `save-working` REFUSES a second engine on a slug (exit 3) unless
   `--allow-ladder` is passed; the engines stay available for an explicit,
   operator-chosen swap. Evidence: `docs/_archive/2026-08/CLEAN_LADDER_DECISION_2026-08-12.md`.

Any helper script authored here that spawns subprocesses MUST pass `creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)` (Legion focus-steal rule).

### 4. Human QA queue fallback (gate rejects + ambiguous detections)

- Start the IOPaint web UI for hand-drawn masks: `& "$env:LOCALAPPDATA\Python\pythoncore-3.11-64\python.exe" -m iopaint start --model=lama --device=cuda --port=8080` and point the operator at `http://127.0.0.1:8080`. (Verified live 2026-08-22; the constant is `IOPAINT_LAUNCH` in `tools/lw_clean_iopaint.py`.)
- Operator saves the hand-fixed result; adopt it via `... lw_pipeline.py save-working <slug> --adopt`. The G2 verify (section 3.3) still runs on adopted files - the outside-mask assertion uses the hand-drawn mask.

### 5. Submit for authorization

- `... lw_pipeline.py submit <slug>` -> `_cleanneedauth.png`. Operator approves (`approve <slug>` -> `_cleandone` + move to `images\4.Cleaning Done\`) or rejects with a note. This command never self-approves.

### 6. Log/state update + banner

1. Confirm `PIPELINE_LOG.md` gained the transition lines and `ops/runtime/pipeline_state.json` is fresh (re-run `... lw_pipeline.py scan` if in doubt).
2. Print the closing banner (one ASCII line):

```
LW CLEANING | scanned=<n> clean=<c> inpainted=<i> qa-queued=<q> gate-fail=<f> | submitted=<k> | next: approve/reject via lw_pipeline
```

## Failure catalogue

Every rule above traces to a real failure. Each row cites the LEDGER item that recorded it; `drift_guard` checks this table exists and that every cited item is real (`tools/lw_failure_catalogue.py`). Add a row when a new failure teaches a rule.

| Symptom | Cause | How it was caught | Fix | LEDGER |
|---|---|---|---|---|
| Operator rejected the LaMa erase and the block-SDXL fill. | LaMa blurs a content-bearing mark; a dilated-box SDXL mask regenerates too much and leaves a hard seam. | Operator review of the 21 auto-cleaned slugs. | Both recorded as Do-not-redo; the work moved to mask-quality R&D. | LEDGER 27 |
| Art with a stray "@" glyph went to auto-clean. | A bare "@" sat in both watermark token lists, so a lone OCR glyph counted as a handle. | Live detection on staged originals, using the real OCR strings. | Removed bare "@"; a handle now needs "@" plus 2 or more characters (_HANDLE_RE). | LEDGER 28 |
| A dark-edge ghost survived the inpaint. | The mask covered the white fill but not the mark's dark outline. | Emulating the operator's piece-by-piece IOPaint edits in a scratch probe. | lw_clean_iopaint builds a complete mask that includes the dark outline; pure Dekel algebra parked as capped. | LEDGER 29, 30 |
| Retry attempt 2 never beat attempt 1. | _auto_inpaint built mask and base once, so attempt 2 recomputed identical pixels. | lw_clean_retry_probe compared workings by sha256, not by filename. | max_attempts cut from 2 to 1 and pinned by a RED-first test. | LEDGER 90 |
| A suite run deleted 91 of Pillow's 103 files in the lw-clean venv. | ultralytics AUTOINSTALL ran pip install pi-heif on corrupt bytes, replacing Pillow. | Subprocess logger tracing, after it first looked like antivirus damage. | YOLO_AUTOINSTALL=false in conftest and lw_clean_pass; venv rebuilt from a freeze. | LEDGER 90 |
| One overlay frame never cleared under either lane. | best_shift registered translation only; the mark arrived at 1.12x scale. | A template-scale sweep over every flagged slug. | best_registration adds scale for removal only; the gate is left unscaled. | LEDGER 99 |
| Region-lane masks covered a median 47.6% of the ROI and blurred whole crops. | The 25% coverage refusal only ran inside an `if faint and` branch. | Operator rejected all 87 automated candidates. | Coverage guard applied to every lane and shared with stale-candidate deletion. | LEDGER 123 |
| The claim of zero detector false positives was overturned. | In-art text (a jersey name, a lore line, a motto) was flagged as a watermark. | Four operator review rounds on the held queue. | 7 slugs approved unedited; detection became the named open problem. | LEDGER 91, 123 |
| The credit-line fill flattened artwork inside the mask. | glyph_mask took the top high-pass slice, which on busy art is the art's own sharpest pixels. | A vision pass followed by per-blob damage measurement. | escaped_ink() removes ink that continues outside the box; the mask can only shrink. | LEDGER 139 |
| A globally filtered hand-clean passed save-working silently. | save-working ran no image check, and every cleaning check was masked or local. | A dry run on slug 259f (halo 0.3897) returned rc=0. | A G1 numpy GLOBAL_FILTER flag at save-working; it flags and never rejects. | LEDGER 135 |
| A localized change outside the mask passed G2 verify. | The outside-identity arm was two frame means (ssim, mad), blind to one changed block. | The fault-proven gate board planted a 32x32 block: BROKEN 0/12. | Strict arm outside_max_abs == 0 (the composite is byte-identical outside the mask). | LEDGER 244 |
| A crashed residue probe read as "no residue". | `except Exception: residue = False` in the live verify. | Gate board review of the residue row. | probe_residue returns (None, ExcType); verify flags residue_probe_error. | LEDGER 244 |
