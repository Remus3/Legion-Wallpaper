# FACE-BRINGUP bench - 2026-12-07

Summary: 4 SDXL anime checkpoints x 5 images x 2 parameter sets of masked FaceDetailer repair; outside-mask identity is perfect everywhere (0 changed pixels outside the mask), but no checkpoint clearly improves already-clean 2560x1440 faces and every run softens the face crop - PROVISIONAL WINNER: Illustrious-XL v2.0 at set B (guide 1024 / max 2048 / denoise 0.30); the operator pick (ROADMAP FACE-BRINGUP step 3) stays open.

## Setup

- Install: ComfyUI (official repo, git 237920d, 2026-12-06) in a py3.12 venv with torch 2.11.0+cu128 (sm_120 listed, RTX 5070 OK), at `<sidecar-drive>:\Sidecars\LW\ComfyUI` (outside the repo; `tools/lw_comfy.py comfy_dir()` resolves it, `$LW_COMFY_DIR` overrides). Chose git + venv + official cu128 wheels over the portable 7z: same upstream, no bundled interpreter, smallest supply-chain surface (ROADMAP step 1 preference).
- Custom nodes (git, depth 1): ComfyUI-Impact-Pack ae36fec, ComfyUI-Impact-Subpack b4bf952 (UltralyticsDetectorProvider; ultralytics 8.4.229), ComfyUI-FBCNN c737c93 (installed, not used in this bench).
- Detectors: `bbox/face_yolov8m.pt` (Bingsu/adetailer, Apache-2.0, copy of tools/models/yolo), `segm/Anzhc_Face_seg_640_v4_y11n.pt` and `segm/Anzhc_Eyes_seg_hd.pt` (Anzhc/Anzhcs_YOLOs, AGPL-3.0 - local use only, never redistributed).
- Server: headless, `--listen 127.0.0.1`, port from `lw_ports.next_free()`, CREATE_NO_WINDOW, stdin DEVNULL, whole run under the machine GPU mutex (`lw_g1_gate.gpu_lock`). Pattern borrowed from the TOW tree's launcher: reuse-if-healthy probe, poll-until-healthy with an alive check, hidden-process kwargs in one helper.
- Inputs: copies of `<slug>_finalinitial.png` (2560x1440) for 5 slugs from `images/5.Final Scratch`, chosen across face sizes from a face_yolov8m census of all 66 slugs: ahri-by-stellastria-dmbclo0-pre (face 715 px), riven-broken-blade-unbroken-will-by-vexxsoul-dm9po91-fullview (552), caitlyn-by-pebano1-dm9fw9z-fullview (312), fury-tempest-sona-by-ryoairtist-dm7ziam-pre (284), aidraw-2662100118-by-watercolornessie-dma7o8j-fullview (5 faces, 167). No pipeline file was written, approved or moved.
- Workflow (`tools/lw_comfy.facedetailer_workflow`): FaceDetailer, noise_mask on, seed 20261207, 24 steps, dpmpp_2m karras, cfg 5, bbox_dilation 10, crop_factor 2, feather 8; same positive/negative prompt for every model. Set A: guide 768 / max 1024 / denoise 0.35. Set B: guide 1024 / max 2048 / denoise 0.30 (the lw_comfy defaults).

## Checkpoints and licences (RESTORATION_PLAN 9 re-check)

- Animagine XL 4.0 opt (ADR-011 base; zero-download control, read in place via extra_model_paths.yaml) - CreativeML Open RAIL++-M.
- Illustrious-XL v2.0 (HF OnomaAIResearch, ungated) - card licence creativeml-openrail-m.
- NoobAI-XL v1.1 eps (HF Laxhar, ungated) - fair-ai-public-license-1.0-sd (derivative-share-alike terms; private use fine).
- WAI-illustrious-SDXL v17 (Civitai model 827184, public download, sha256 F116B0C7... matches the API) - Illustrious base; Civitai permissions: images commercial, derivatives allowed; inherits the Illustrious licence terms (not separately verified).
- Gated skips: none. Every download was public, no account or token used.

## Results

Metrics: G1 = `lw_final_pass.g1_verdict` on the full frame vs the input; G2 = outside-mask identity on the FaceDetailer mask dilated 8 px (`g2_verdict` outside arms + changed-pixel count outside); face lap = laplacian ratio on the mask bbox crop (1.0 = same sharpness, below = softer); face LPIPS = `.venv-metrics` fr_metrics on that crop (drift, lower = closer); eye conf delta = Anzhc Eyes seg mean confidence after minus before (log-only heuristic, AUDIT_GATES 3.5). Means over the 4 images with detectable eyes (aidraw: eyes under a visor, 0 detected). Vision reviewer (ADR-008) not available as a callable tool; replaced by a blind independent sub-agent review of shuffled face-crop sheets.

| set | checkpoint | G1 fail | G2 fail (leak px) | face lap | face LPIPS | eye conf delta | s/run |
|---|---|---|---|---|---|---|---|
| A 768/1024/0.35 | animagine-xl-4.0-opt | 1/5 | 0/5 (0 px) | 0.651 | 0.122 | -0.015 | 22 |
| A 768/1024/0.35 | Illustrious-XL-v2.0 | 1/5 | 0/5 (0 px) | 0.603 | 0.117 | -0.013 | 16 |
| A 768/1024/0.35 | NoobAI-XL-v1.1 | 1/5 | 0/5 (0 px) | 0.680 | 0.120 | -0.017 | 17 |
| A 768/1024/0.35 | WAI-illustrious-SDXL-v17 | 2/5 | 0/5 (0 px) | 0.649 | 0.118 | +0.004 | 16 |
| B 1024/2048/0.30 | animagine-xl-4.0-opt | 1/5 | 0/5 (0 px) | 0.688 | 0.052 | -0.050 | 62 |
| B 1024/2048/0.30 | Illustrious-XL-v2.0 | 1/5 | 0/5 (0 px) | 0.701 | 0.051 | -0.056 | 58 |
| B 1024/2048/0.30 | NoobAI-XL-v1.1 | 1/5 | 0/5 (0 px) | 0.696 | 0.050 | -0.054 | 59 |
| B 1024/2048/0.30 | WAI-illustrious-SDXL-v17 | 1/5 | 0/5 (0 px) | 0.723 | 0.049 | -0.050 | 58 |

Blind visual review (set A, rank-sum over 4 judgeable sheets, lower = better): Animagine 9, Illustrious v2.0 9, NoobAI 11, WAI 11. Best tile vs source: ahri neutral, caitlyn neutral-to-slightly-improved, sona worse (all four darken skin), riven neutral, aidraw not judgeable (every model opened the closed mouth). Defects seen: iris colour drift (Caitlyn green-hazel -> violet in 3 of 4; Riven magenta right iris on one model), whole-face tone shift (Sona), cheek-mark redraws.

Blind visual review (set B, re-shuffled labels, rank-sum): Illustrious v2.0 8, WAI 9, Animagine 11, NoobAI 12. Set B is visibly better than set A: no iris colour drift, scars and cheek marks hold, the four models are closer to a no-op; softness about the same; Sona skin still darkens on every model; no new defect class.

## Verdict

- Every run: 0 changed pixels outside the dilated mask (G2 outside identity holds, 40/40). The single G1 FAIL per set is face-softening (lap_ratio below the 0.95 floor) on the 715 px Ahri face; set A WAI also trips band_delta 4e-5 on aidraw.
- Face crops soften on every model (face lap 0.60-0.72); set B (less down-scaling of the crop, lower denoise) halves face LPIPS (0.12 -> 0.05) and removes the iris colour drift. Set B is the parameter set to carry forward.
- Provisional winner: Illustrious-XL v2.0 - best combined blind rank-sum over both sets (17 vs Animagine 20, WAI 20, NoobAI 23), metrics within noise of the others, and the most permissive licence of the Illustrious/NoobAI family (openrail-m card; NoobAI is fair-ai share-alike, WAI is a Civitai merge). Animagine XL 4.0 (ADR-011) is the runner-up and stays the zero-download fallback.
- No model clearly improved a face over the source on these already-clean finals; the face pass should run only on faces the eye checks flag, not on every face.

## Next step (exact)

1. Operator picks the checkpoint from the crop sheets (`<sidecar-drive>:\Sidecars\LW\Scratch\face-bringup\sheets*`); the pick goes in an ADR (ROADMAP step 3).
2. Before wiring into `tools/lw_final_pass.py`: add an iris-hue and skin-tone preservation check (mean hue/Lab delta inside the eye and face masks vs the input) and a face-crop laplacian floor to the per-edit G2, and gate the face pass to faces whose eye checks flag them (not every face), per the reviewer's findings. Small faces (< 200 px) and occluded eyes are skipped.
3. Then wire `lw_comfy.facedetailer_workflow` + `run_prompt` into `lw_final_pass.process_slug` behind a ComfyUI health probe (absent -> today's face_repair=skipped degraded mode), test-first, and run ROADMAP step 4 on the eye-flagged slugs.

## Face gating + per-edit guards (2026-12-07, ADR-014 Proposed)

Step 2 of the exact next step is built: `tools/lw_face_guard.py` (gate + guards + compose), `tools/lw_face_detect.py` (face_yolov8m conf 0.5 + Anzhc Eyes seg conf 0.25 on each 1.5x face crop, CPU, ComfyUI venv), `tools/lw_comfy.py` `server()` / `repair_faces()` (headless start/stop, GPU mutex held around the prompt only), wired into `lw_final_pass.face_pass` behind `config/final_pass.json` `face_repair.enabled` = false. Checkpoint pick recorded as `docs/adr/ADR-014-face-repair-checkpoint-illustrious-v2.md` (Proposed - pending operator ratification); flipping `enabled` is the ratification act.

Eye-check source: no eye check existed in code. Spec: `docs/research/AUDIT_GATES.md:331-336` (iris mirror similarity, specular count 1-4, "UNVALIDATED - log-only") and final-pass skill step 1.1; the vision gates (`tools/lw_pipeline.py:1745-1746`) carry only `vision-anat` / `anat_`. The checks were implemented from that spec, plus a slug-level `flag_slugs` hook in the config for operator / vision-reviewer eye flags.

Calibration on the 5 bench frames (the 4 eye-bearing faces the blind review judged clean are the only negatives; there are no known-bad positives yet):

- Spec rules as written flag all 4 clean faces: 0 highlights on dim stylised irises (caitlyn both eyes, ahri one eye; v max 0.78 / 0.46), mirror Pearson 0.08-0.27 on 3/4-view pairs. So only MORE than 4 highlights flags; 0 highlights and mirror < 0.3 are logged (`notes`). Result: 0 of 5 frames flagged; aidraw's 4 faces skipped (all < 200 px).
- Guards (thresholds in `lw_face_guard.py`): iris hue drift > 20 deg (circular, saturation-weighted, on the eye seg polygon); skin dE76 > 2.0 on skin-like pixels of face-minus-eyes (whole-mask dE diluted every darkening below 1.0); face-crop laplacian ratio < 0.85.
- Guards replayed on all 40 bench outputs (forced, gate bypassed): 39/40 reverted. Caught every set-A iris drift (caitlyn WAI 57/42 deg, NoobAI 26; riven Illustrious 20.8, WAI 30) and the set-A ahri skin darkening (skin dE 2.49-2.70 vs set B <= 1.46). Sona's visible darkening reads skin dE 0.39-1.41 - NOT caught (open). The single accept: set-A NoobAI riven (lap 0.878). face_lap reverts every set-B edit (0.66-0.79).

Live validation (scratch copies only, `<sidecar-drive>:\Sidecars\LW\Scratch\face-gating`; ComfyUI headless via `lw_comfy`, waited on the machine GPU mutex behind a first-pass upscale batch at 90-95 pct load):

- Gated run (config as it would ship once enabled): 5/5 `none_flagged`, ComfyUI never started, output == input on 5/5.
- Forced run (`flag_slugs` per slug, Illustrious-XL v2.0, set B, seed 20261207): ahri / caitlyn / sona / riven repaired then `all_reverted`, each on face_lap only (0.716 / 0.765 / 0.716 / 0.679 - identical to the bench set-B numbers, so the path is reproducible); iris deltas 0.4-11.3 deg, skin dE 0.39-1.30 all within bounds; leak_px 0, outside-identity px 0 and changed px 0 on 4/4; aidraw `none_flagged` (small faces). 59-139 s per slug.
- A re-check with a relative work dir found a real bug (ComfyUI runs with cwd = its install, so a relative `--input-directory` resolved there: LoadImage 400); dirs are now resolved absolute (regression test) and the re-check passed with the same numbers.

Verdict: the gate and guards work end to end and keep every clean bench face bit-identical. With face_lap at 0.85 a set-B FaceDetailer edit is never accepted, which matches the bench finding (no edit improved a clean face). What is still needed before step 4: real eye-flagged faces (an operator / vision `flag_slugs` list or a corpus census of `eye_specular_>4`) to calibrate the gate's recall and decide whether face_lap 0.85 is right for a face that is actually broken; Sona-type local darkening needs a local (not mean) skin measure.
