# Bad-eye candidates in 5.Final Scratch - 2026-12-07

Summary: an eye census of the 66 `_finalinitial` frames in `images/5.Final Scratch` (face_yolov8m + Anzhc Eyes seg, then direct inspection of every face and eye crop) gives 4 strong and 6 weaker candidates for genuinely bad eyes. This is a FLAG list only (ADR-008): no slug was added to `config/final_pass.json` `flag_slugs`, nothing was approved, rejected, moved or written under `images/`. The 0.85 face-sharpness floor blocks a repair on all 5 tested true-defect faces (face_lap 0.65-0.81), and that is the right call today: set-B FaceDetailer at denoise 0.30 keeps the broken eye shape and only softens it.

## Method

- Input: `<slug>_finalinitial.png` (2560x1440, the face pass's input) for all 66 slugs, read in place, never written.
- Detection: `tools/lw_face_detect.py` under the ComfyUI venv on CPU (no GPU used), models from `<sidecar-drive>:\Sidecars\LW\ComfyUI\models\ultralytics`. 67 faces in 64 slugs; 105-cleanup and 280f have no face at conf 0.5.
- Cheap checks: `lw_face_guard.eye_check` on every face (AUDIT_GATES 3.5 as calibrated in LEDGER 412). 54 checkable faces; 6 skipped as small (< 200 px: 244f, meramora, 4 aidraw faces), 7 skipped as eyes_occluded (122, 225f, 259f, 261f, 262f, 281-cleanup, bayonetta-dm7iiug: all closed eyes on inspection, so the skip is right).
- Vision review: the repo has no callable vision reviewer (the ADR-008 path is `clamp_vision_audit` / `VISION_GATES` in `tools/lw_pipeline.py:1741-1760`, an annotate boundary, not a model call; the bench doc records the same). Replaced by direct inspection of a face crop plus a 2-3x eye zoom for every face >= 120 px (64 crops, 22 sheets), then a native-pixel eye zoom for the strong candidates. Scratch: `<sidecar-drive>:\Sidecars\LW\Scratch\eye-candidates\` (`det/`, `census.json`, `crops/`, `sheets/`, `eyes_native.png`).

## Candidates (FLAG only)

Face bbox is `[x0, y0, x1, y1]` in the 2560x1440 frame (face_yolov8m). Confidence = how sure the defect is real and not the art style.

| slug | face bbox | defect | confidence |
|---|---|---|---|
| anime-poster-of-soraka-from-league-of-legends-by-givemenine-dg8j | [822, 105, 1541, 999] | visible eye is a garbled copper/grey block: no round iris, no pupil, hair strokes fused into the iris; the seg model returned the same eye twice | high |
| 224f | [1211, 126, 1482, 406] | iris broken into smeared fragments, highlight is a blob, lower lid melts into the iris (upscale mush); second eye undetected | high |
| viego-the-king-by-slimshadywallpaper-dhawigh-pre | [1154, 317, 1424, 621] | both irises are jagged cyan crescents, no pupil and no round iris outline; reads as a generation artifact, not glow styling | medium-high |
| meramora-artwork-by-meramora-dm9c8hi-pre | [1222, 182, 1372, 330] | both irises filled with jagged white crown shapes, no pupil (150 px face: the gate skips it as small_face; third eye detection is a hair ornament) | medium-high |
| 221-cleanup | [248, 459, 625, 841] | shadowed left eye is a flat grey smear with no pupil next to a clean right eye | medium |
| queen-of-the-saltwind-by-rasrpunk-dmi98yq-fullview | [1017, 106, 1312, 405] | 3/4-view eye has no defined iris, two disconnected highlights on a brown smear | medium |
| 266f | [1460, 144, 2018, 693] | blue iris with an orange wedge bleeding from the lower-left lid line | low-medium |
| ahri-league-of-legends-by-khanzaaiart-dmbzcmq-pre | [849, 165, 1176, 494] | left iris pale with a dark notched blob across the pupil | low |
| 109-cleanup | [1199, 106, 1474, 399] | left eye dull grey vs golden-hazel right eye (may be lighting) | low |
| 32-cleanup | [734, 224, 1850, 1367] | iris is a noisy red burst texture (likely intended, behind glasses) | low |

Not candidates although a rule fired: 273f (eye_specular_5 / 9) and bamboo-gal-seraphine (eye_specular_5) are stylised glowing / sparkle irises, clean on inspection. Glowing-eye characters (aatrox, blood-moon-priestess-mel, 9-cleanup, viego-dgemoim, syndra x3) were judged intentional.

What this says about the cheap gate: the > 4 highlights rule flags 4 faces, of which 1 is a strong candidate (soraka poster), 1 weak (32-cleanup) and 2 false positives; it misses 224f, viego-king, 221-cleanup and queen (0 or 1 highlights). The logged `eye_specular_0` note fires on 34 of 54 checkable faces and `eye_mirror_low` on 16, so neither separates the defects either. Recall on these candidates comes only from the slug-level flag path for now.

## Does the 0.85 face-sharpness floor block repairs on the true defects?

Measured live, not assumed: `lw_final_pass.face_pass` forced via a per-run `flag_slugs` on scratch copies of the 5 eye-bearing candidates >= 200 px (soraka poster, 224f, viego-king, 221-cleanup, queen-of-the-saltwind), Illustrious-XL v2.0, set B (guide 1024 / max 2048 / denoise 0.30), seed 20261207, under the machine GPU mutex behind the running first-pass batch. Scratch: `...\Scratch\eye-candidates\repair\` (`result.json`, `before_after.png`).

| slug | face_lap | iris hue delta (deg) | skin dE | skin_tone_slope | verdict |
|---|---|---|---|---|---|
| 224f | 0.810 | 0.16 | 0.63 | n/a (too few skin blocks) | reverted, face_lap only |
| 221-cleanup | 0.729 | 1.79 / 0.13 | 0.43 | -0.041 | reverted, face_lap only |
| viego-the-king-...-dhawigh | 0.712 | 8.84 / 5.60 | 0.94 | +0.002 | reverted, face_lap only |
| anime-poster-of-soraka-... | 0.689 | 2.63 / 1.19 | 0.84 | -0.010 | reverted, face_lap only |
| queen-of-the-saltwind-... | 0.647 | 0.47 | 0.39 | -0.059 | reverted, face_lap only |

- Yes: 5/5 are reverted, each on face_lap alone (0.65-0.81, the same band as the bench's clean faces 0.66-0.79). Leak 0 px, changed px 0 on all 5.
- Inspection of the raw FaceDetailer output against the input (eye zooms) shows the defects are NOT repaired: the soraka iris block, the 224f fragments, the viego crescents and the queen smear all keep their shape, only softer. At denoise 0.30 the repair preserves structure by design, so it cannot redraw a broken eye. Blocking these edits loses nothing; lowering the floor would only buy softening.
- So 0.85 is not the binding question yet. A repair that can actually fix an eye needs a different edit (eye-region detailer on the Anzhc eye mask, or a higher denoise on the eye only); when that exists, the floor should be re-measured on the eye-repaired face, and face_lap should probably be read on the face minus the repaired eye region so a redrawn iris is not graded as whole-face softening. Not changed here.

## Next

- Operator (or a vision reviewer when one is callable) confirms or drops the 10 candidates; confirmed slugs go into `flag_slugs` by that act, not by this doc.
- Re-bench (ROADMAP FACE-BRINGUP step 4) on the confirmed set with an eye-targeted repair, then re-measure face_lap there.
