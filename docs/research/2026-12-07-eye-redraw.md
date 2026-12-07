# Eye redraw for broken anime eyes - 2026-12-07

Summary: an eye-only crop inpaint (eye region upscaled to 1024 px, soft mask, core InpaintModelConditioning + DifferentialDiffusion, Illustrious-XL v2.0 at denoise 0.6) is the only recipe of 13 tried that actually REDRAWS a structurally broken eye (224f and the soraka poster fixed in blind review); it makes fine or mildly flawed eyes worse, and the iris-hue guard (no hue lock) reverts 5 of those 8 - so it ships as `face_repair.eye_redraw` (default OFF, ADR-014 still Proposed) for operator-confirmed broken eyes only.

## Why (LEDGER 415)

The ADR-014 face pass (FaceDetailer, denoise 0.30) keeps every broken eye's shape, only softer, and all 5 true-defect repairs reverted on the 0.85 face-sharpness floor. A redraw needs its own edit on the eye and its own gate.

## Research (web, cited)

- Impact Pack detailer behaviour (guide_size scales the crop so the bbox reaches it, capped by max_size; force_inpaint; noise_mask_feather already applies differential diffusion): https://raw.githubusercontent.com/ltdrdata/ComfyUI-extension-tutorials/Main/ComfyUI-Impact-Pack/tutorial/detailers.md . Confirmed locally: adding a DifferentialDiffusion node in front of DetailerForEach gave byte-identical output.
- ADetailer default denoise 0.4; eye masks from landmarks or a seg model: https://raw.githubusercontent.com/Bing-su/adetailer/main/README.md . Anzhc Eyes seg (installed, AGPL-3.0, local use) masks the eye opening only, so the mask is dilated to take in lids and lashes: https://huggingface.co/Anzhc/Anzhcs_YOLOs . Eye-detailer users report "a face in the eye" at denoise 0.5 without an inpaint model: https://civarchive.com/models/334668/eye-detailersegmentation-adetailer
- Fooocus inpaint patch for any non-distilled SDXL checkpoint: https://github.com/Acly/comfyui-inpaint-nodes (GPL-3.0) + https://huggingface.co/lllyasviel/fooocus_inpaint (ungated). Installed and tested; rejected (below).
- NoobAI inpainting ControlNet (fair-ai licence, 4.66 GB, ungated mirror https://huggingface.co/Acly/NoobAI-Inpainting ; users report colour shift) and xinsir union/tile (https://huggingface.co/xinsir/controlnet-union-sdxl-1.0 , Apache-2.0): not tested - the crop inpaint already redraws structure, and a lineart/canny map taken from a broken eye feeds the broken outline back as the constraint (inference, no source found).
- IP-Adapter: SDXL vit-h (https://github.com/cubiq/ComfyUI_IPAdapter_plus) is trained on SDXL base, no Illustrious evidence; kataragi/Noob_ipadapter (https://huggingface.co/kataragi/Noob_ipadapter) has no documented ComfyUI loading. Not tested; colour is handled by the hue lock instead.
- Colour: Danbooru eye-colour tags (https://danbooru.donmai.us/wiki_pages/tag_group:eyes_tags); post-hoc colour match (KJNodes ColorMatch, https://comfyui-wiki.com/en/custom-nodes/ComfyUI-KJNodes/nodes/color-match). Tested a tag read off the eye mask: harmful. Tested a numpy hue lock (the ColorMatch idea, hue only): harmful as the default (below).
- Sampler: Animagine 4 card (Euler a, 25-28 steps, CFG 5): https://huggingface.co/cagliostrolab/animagine-xl-4.0 ; Illustrious guide CFG 3-7: https://tensor.art/articles/831123524065191393 . Used dpmpp_2m karras 28 steps CFG 5 (the bench sampler).
- Gated or credentialed: none. Only Civitai pages refused automated fetch (civarchive mirrors read instead).

## Setup

- Inputs: scratch copies of the 10 FLAG candidates of `2026-12-07-bad-eye-candidates.md` (`<slug>_finalinitial.png` read from `images/5.Final Scratch`, never written). Detections reused from that census (face_yolov8m + Anzhc Eyes seg on the face crop).
- ComfyUI headless at `<sidecar-drive>:\Sidecars\LW\ComfyUI` via `lw_comfy.server`, machine GPU mutex held per slug, `/free` before release (a first-pass batch shared the GPU throughout). Illustrious-XL v2.0, seed 20261207. Scratch: `<sidecar-drive>:\Sidecars\LW\Scratch\eye-redraw\` (`r1`, `r2`, `r3i`, `r3c`, `live`, `blind`, `*_scores.txt`).
- Redraw region: each eye mask dilated by 0.2 x its longer box side. Composite: input outside the region, bit for bit (asserted on every run: 0 px).
- Scores per composite: iris hue delta (deg, before and after the hue lock), eye-region laplacian ratio, eye-region edge acutance ratio (new), face-crop laplacian (old floor), skin dE.

## Recipes tried

| arm | method | denoise | redraws structure? | colour | verdict |
|---|---|---|---|---|---|
| E45 / E55 / E65 | Impact MaskToSEGS + DetailerForEach on the eye mask, guide 768 / max 1536, crop 3 | 0.45 / 0.55 / 0.65 | 0.45-0.55: small (shapes survive); 0.65: invents star irises | 109 left iris drifts 27-51 deg (low-saturation iris) | blind: mostly "same", never "better" on a broken eye; worse on fine eyes at 0.65 |
| E55c / E65c | as above + colour tag from the eye mask | 0.55 / 0.65 | as above | tag wrong on 3/10 (109 hazel read "red", 266f "red", 32 red iris read "blue") - pushed red / blue irises | rejected |
| E55cdd | + DifferentialDiffusion node | 0.55 | identical bytes to E55c | - | no-op (Impact already applies it) |
| F30E55c | FaceDetailer 0.30 then eye detailer chained | 0.30 + 0.55 | as E55 | - | rejected: face softens, 81-144k px changed outside the eye, eye acutance/lap lowest of all arms |
| E55p / E65p | Impact eye pass, eye-only prompt | 0.55 / 0.65 | as E55 / E65 | 0.65 drifts | blind: E65p mostly worse |
| FI60 / FI75t / FI90t | crop inpaint + Fooocus patch (+ telea pre-fill) | 0.6 / 0.75 / 0.9 | yes, but | cyan / saturated blow-out, mask-shaped boxes | rejected: patch incompatible with Illustrious |
| PL60 (r2) | crop inpaint, no patch, colour tag | 0.6 | yes | wrong tags gave blue irises | rejected (tag) |
| PL50n / PL60n / PL70n | crop inpaint, core nodes, eye-only prompt, no tag | 0.5 / 0.6 / 0.7 | YES - real redraw | drifts toward the scene palette (violet) on fine eyes | PL60n chosen (no lock; the iris-hue guard reverts the drifts) |
| PL60n + lock | as PL60n + iris hue lock | 0.6 | yes | lock rotates sclera and lids too (266f blue iris -> violet, green sclera; 32 red -> orange) and makes the hue guard circular | lock rejected as default (opt-in only) |
| PL60n15 | as PL60n, crop long side 1536 | 0.6 | yes, busier lashes | drifts | no gain for 2x pixels |

Chosen recipe (code: `lw_face_guard.redraw_eyes` + `lw_comfy.eye_inpaint_workflow` / `repair_eyes`, wired as `face_repair.eye_redraw`): eye masks dilated 0.2; crop 3x the region's longer side, Lanczos up to 1024 px long side (multiples of 8); mask Lanczos-scaled and blurred 6 px; core `InpaintModelConditioning` (noise_mask) + `DifferentialDiffusion` + `KSampler` dpmpp_2m karras, 28 steps, cfg 5, denoise 0.6, prompt "masterpiece, best quality, very aesthetic, absurdres, close-up, detailed eyes, beautiful eyes, black pupils, eyelashes, clean lineart" + the bench negative; Lanczos down; paste with an alpha ramp INSIDE the region (eroded 3 px, blurred 3 px, zero outside); guard (no hue lock). One headless server per flagged face, GPU mutex around the prompt only.

## Gates

- Face-wide laplacian floor (0.85): wrong gate for an eye edit - the eye is a few percent of the face crop (face lap 0.96-1.03 on every eye arm whatever the eye looked like).
- Eye-region laplacian ratio: also wrong for a redraw. It reads a clean cel-shaded redraw of a noisy broken eye as softer: 0.38-0.70 on the redraws the blind review called fixes (224f PL60n 0.62, 221 0.38-0.57), the same band as a real gaussian blur (sigma 0.7: 0.25-0.64). Kept in the report, log-only.
- Eye-region edge ACUTANCE ratio (new, `lw_face_guard.eye_acutance_ratio`): median of gradient / local 5x5 grey range over the top 5 pct gradient pixels. Contrast-invariant; removing mush does not lower it. All 50 redraw composites of the chosen family and the Impact arms read >= 0.89; floor 0.85. Honest limit: a weak blur detector - it catches a sigma 1.0 / 1.5 / 2.5 gaussian blur of the eye region on 5 / 6 / 5 of the 10 frames. It guards against a blurry redraw, not a wrong one.
- Iris hue <= 20 deg (saturation-weighted circular mean on the eye mask, before vs after), NO hue lock. On the PL60n composites the guard reverts 109 (63/84 deg), 266f (72), 32 (28), ahri (18/35), viego (15/27) - 5 of the 8 the blind review called worse, all for colour - and keeps 224f (5) and soraka (4/5); 221 (15), queen (10) and meramora (9) pass although judged worse. With the opt-in lock (`iris_hue_lock`) every redraw passes by construction and the colours go wrong (the eye mask holds sclera and lid makeup, so the rotation recolours them): first live run, `live_lock/`.

## Before/after verdicts

Blind review: one independent sub-agent, shuffled letters per sheet, key held back (`blind_KEY.json`), candidates E45, E55, E65p, PL60n, PL70n (no hue lock), 10 sheets. Plus my own inspection.

| slug | REF (blind) | E45 | E55 | PL60n | PL70n | live production path guard (no lock) |
|---|---|---|---|---|---|---|
| 224f | broken | same | same | **better** (round iris + pupil, best) | better, oversaturated | accepted (hue 4.3, acut 0.90) |
| anime-poster-of-soraka | broken | same | same | **better**, colour changed | better, violet | accepted (hue 1.2/0.7, acut 0.92) |
| 266f | broken (orange wedge) | same (best tie) | same (best tie) | worse (spiky lashes) | mixed | reverted (hue 66.6) |
| 221-cleanup | mildly flawed | same, best | worse | worse (blurrier, big sclera) | worse | accepted (hue 15.6/4.4, acut 0.90) |
| queen-of-the-saltwind | mildly flawed | worse (least) | worse | worse (pink artifact) | worse | accepted (hue 11.4, acut 0.90) |
| meramora (150 px face) | mildly flawed | slightly worse | same, best | worse | worse | skipped (small_face) |
| ahri-khanzaa | mildly flawed | same, best | same, best | worse (violet) | worse | reverted (hue 18.3/33.4) |
| 109-cleanup | fine | same, best | same, best | worse (violet) | worse | reverted (hue 63.2/81.3) |
| 32-cleanup | fine | worse | worse | worse | worse | reverted (hue 29.5) |
| viego-the-king | fine | same | same | worse (dark blue) | same | reverted (hue 14.5/27.4) |

Live production path (`lw_face_guard.redraw_eyes` + `lw_comfy.repair_eyes`, core nodes, lock off, forced flags, `live/result.json`): 4 accepted (224f, soraka, 221, queen), 5 reverted on iris hue (109, 266f, 32, ahri, viego), meramora skipped (150 px face); leak 0 px and outside-region changes 0 px on all 10; 24-92 s per slug including a server start. The core `InpaintModelConditioning` graph reproduces the bench arm (109 hue deltas 63.2/81.3 vs 63.5/83.7 through the custom-node wrapper, which calls the same core encode). So the shipped gate keeps both real fixes, reverts 5 of 8 bad redraws, and lets 2 bad ones through (221, queen): operator confirmation stays mandatory.

Reading: no recipe both fixes broken eyes and leaves fine ones alone. The conservative Impact pass (E45/E55) is a near no-op; the crop inpaint redraws, which is what a broken eye needs and what a fine eye must never get. The reviewer judged 221 and queen "mildly flawed", where the bad-eye census had them medium.

## Decision

- Ship the crop inpaint as `face_repair.eye_redraw` (default false, behind `enabled`, ADR-014 Proposed): run it only on faces the operator confirms broken (`flag_slugs`), never on the cheap specular flag alone. ADR-014 text updated with the recipe.
- Guards: iris hue + eye acutance (hue lock off); outside-region identity asserted; leak_px counts edits outside every target region.
- Not done: ControlNet tile at low strength (colour/layout hold), IP-Adapter from the clean eye, NoobAI inpaint ControlNet, multi-seed pick. Next: operator verdicts on the PL60n + lock crops of 224f / soraka / 266f, then a seed sweep on confirmed-broken eyes only.
