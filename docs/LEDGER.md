# Legion Wallpaper - Item Ledger

Append-only, newest-first per-item completion record. Kept OUT of `CLAUDE.md`
by design (CLAUDE.md has a hard per-turn auto-load size budget - never append
ledger entries there). Do not rewrite history - append each new item at the TOP
of the body below (newest-first, directly under the `---` rule), matching the
entry format documented here.

**Entry format** (one numbered block per completed item, numbering starts at 1
and only ever increases):

```
N. DONE **YYYY-MM-DD (short title; commit SHAs or "docs-only").** Body: what
   shipped, premise verification, how it was built (TDD RED-first evidence,
   worktree slices, verifier verdict), what was verified (suite counts, health
   checks), doc/roadmap syncs, and any FUTURE / do-not-redo notes.
```

Conventions carried from the format's origin: bold date+title lead; premise
VERIFIED/CORRECTED called out explicitly; verification evidence (test counts,
exit codes, health probes) stated, never implied; scope calls and rejected
alternatives logged so they are not re-litigated.

This file keeps the newest 20 entries. Older ones are per month under `docs/ledger/`
(index `docs/ledger/README.md`); `python tools/lw_ledger.py rotate` moves them, and a
rotation is a move, proven entry by entry. Item numbers never change.

Pointers: open work -> `ROADMAP.md` + `BACKLOG.md`; recent sessions ->
`WAKEUP_NOTES.md`; pruned ledger items + archived wakeups ->
`docs/history_notes.md`; decisions -> `docs/adr/`.

---

419. DONE **2026-12-07 (REVIEW-NITS: the 4 non-blocking findings of the 25cecca..HEAD adversarial review fixed root-cause-first, TDD; face repair stays default OFF; commit in this entry's commit).**
   (1) FACE-APPLIED PRESORT (closes LEDGER 416 OPEN). Root cause: with face repair applied, process_slug debands
   face_src, so presort's re-derive from _finalinitial missed mask_px and graded the face edit as an outside-mask
   change (RED: "21420 px vs recorded 18580"; finding said "flagged"). FIX lw_final_pass.face_mask_record
   (tools/lw_final_pass.py:509) records params.face_masks (key appended at END after tool_version, default None):
   face union (base64 zlib packbits + union_sha256 + union_px) and the deband mask as an XOR against
   process_array(_finalinitial)'s mask; both pack small (face-local); past FACE_MASK_RECORD_MAX 16000 chars (the
   save-working --params command line) no bits, error too_large. lw_presort.pinned_face_reference
   (tools/lw_presort.py:336) restores the exact mask (mask_px AND mask_sha256 required), checks union_sha256, and
   grades G2 with the union excluded as process_slug's composite check does (lw_final_pass.py:856): g2_ref takes
   the waiting pixels inside the union (lw_presort.py:374); G1 stays vs _finalinitial. Missing / too_large /
   tampered record -> needs-eye.
   (2) lw_face_guard.redraw_eyes none_flagged now returns eye_stage's full shape (union_mask zeros, union_px,
   target_px, leak_px 0; lw_face_guard.py:688); _eye_redraw_pass maps it to face_repair none_flagged
   (lw_final_pass.py:694). RED: KeyError 'leak_px' at lw_final_pass.py:630.
   (3) BAND-GUARD REBUILD. Root cause: the waiting bytes cannot tell a reverted region from a kept region whose
   dither moved no pixel (both equal the input); band_guard keeps the latter (zero delta is never bad,
   lw_final_pass.py:389 zones, :402-403 bad = d_e*S_ref > E_ref*d_S). FIX lw_presort._guard_kept_mask
   (lw_presort.py:300-334, keep rule :331) rebuilds the pre-guard output (deband16 + resize + quantize, as
   process_array) and keeps a region when the waiting bytes changed in it OR the pre-guard output equals the input
   there; recorded dither / noise_seed / highpass_iters must match. Stays independent of today's band_guard
   (LEDGER 411 tests green). RED fixture: reverted noisy-flat patch + 4 px quiet kept region, "21438 vs 21456".
   (4) load_face_config: a top level or face_repair section that is not a JSON object (list/str/int/null) fails
   closed - enabled False, cfg.config_error + stderr line, face_pass reason config_error (lw_final_pass.py:561).
   Sibling grep: same `(data or {}).get` shape in tools/lw_gen_weapon_assets.py:71 (not face config; untouched).
   TESTS: presort +6, final_pass +7 (+6 parametrized), face_guard +1; 1 assertion moved (tool_version is now
   second-to-last). RED first on all (fixture for (1) re-placed once so the XOR was non-empty). Module run 148
   passed. Mutants killed and restored byte-exact by sha: union exclusion off, keep = changed only, XOR -> OR,
   leak_px dropped, config guard off. ruff clean, py_compile ok, ASCII + LF.
   SUITE via fleet_suite_gate: parallel pass (4841 collected) 4816 passed 17 skipped in-run; worker gw4 died
   ("node down: Not properly terminated") inside tests/test_no_identity_enters_history.py::
   test_no_blob_new_since_the_baseline_carries_a_pinned_identity (history-wide blob sweep, 54.85s alone, runs >2.5
   min under -n 8 beside the first-pass GPU batch) and the xdist controller then deadlocked with all 8 workers idle
   (py-spy: dsession.loop_once queue.get) - 3 runs, same shape, the LEDGER 411 flake. The 8 stranded tests of that
   file re-run alone: 26 passed 1 skipped (whole file). Serial pass 185 passed 1 skipped, rc 0. Total 5009 passed 18
   skipped, 0 failed. Untouched by this change (committed blobs only); filed as a follow-up: the sweep needs to move
   to the serial set or get a per-worker memory/time bound.
   No image written, moved, approved, rejected or submitted; PIPELINE_LOG.md untouched (first-pass batch running).
   Reverse if: the mask_sha256 / face_masks contract changes - lw_final_pass and lw_presort move in one commit.

418. DONE **2026-12-07 (ADV-REVIEW 25cecca..HEAD: lw_presort --work-dir rmtree BLOCKER fixed; commit in this entry's commit).**
   FINDING (skeptic-confirmed, rung 4): `lw_presort.main` ran `shutil.rmtree(work)` on the operator-typed
   `--work-dir` itself, so a pre-existing directory and every file in it were deleted outright (no Recycle
   Bin, FLEET-COMMON item 9); probe: a sentinel file in the handed dir was gone after a 0-slug run. Two
   concurrent runs on the default scratch `presort/run` also swept each other's references.
   FIX: derived references go in a fresh `tempfile.mkdtemp(prefix="run-")` dir INSIDE the handed (or default
   scratch `presort`) dir, and only that run dir is removed. TEST: tests/test_lw_presort.py
   test_main_never_deletes_a_preexisting_work_dir_or_its_files - RED first (FileNotFoundError on the
   sentinel), then green; module tests 36 passed. Rest of the review: no other blocker (face_repair
   default-off traced and run end to end; no approve/reject path; hygiene sweep clean).

417. DONE **2026-12-07 (EYE-REDRAW: eye-only crop inpaint that actually redraws a broken eye, behind face_repair.eye_redraw = false; ADR-014 text updated, still Proposed; commit in this entry's commit).**
   PREMISE (LEDGER 415) VERIFIED: the face pass at 0.30 keeps broken eye shapes. Research (web, cited in
   docs/research/2026-12-07-eye-redraw.md) + 13 arms on scratch copies of the 10 FLAG candidates, Illustrious-XL v2.0,
   seed 20261207, ComfyUI headless under the GPU mutex (per slug, /free before release) beside a first-pass batch.
   ARMS: Impact MaskToSEGS+DetailerForEach eye pass 0.45/0.55/0.65 (shapes survive at <= 0.55, star irises at 0.65);
   + DifferentialDiffusion (byte-identical: Impact applies it already); face 0.30 -> eye chained (face softens, 81-144k px
   outside the eye change); colour tag read off the eye mask (wrong on 3/10, pushed red/blue irises); Fooocus inpaint
   patch (installed comfyui-inpaint-nodes 5b76817 + lllyasviel/fooocus_inpaint, ungated; noise + cyan blow-out on
   Illustrious, rejected); crop inpaint with core nodes 0.5/0.6/0.7/0.6@1536 (real redraws); hue lock. Not tested:
   ControlNet tile/lineart, IP-Adapter, NoobAI inpaint ControlNet (reasons in the doc). Gated skips: none.
   BLIND REVIEW (independent sub-agent, shuffled letters, key withheld) of E45/E55/E65p/PL60n/PL70n: only the crop
   inpaint fixed broken eyes (224f best, soraka poster), Impact arms "same" on broken eyes; every arm worse on most
   fine/mild eyes (mostly colour). Hue lock rejected as default after a live run: it rotates sclera/lid pixels (266f
   blue iris -> violet, green sclera) and makes the hue guard circular; WITHOUT it the iris-hue guard reverts 5 of the
   8 bad redraws and keeps both fixes.
   GATE: face-wide lap floor is the wrong gate (0.96-1.03 on every eye arm); eye-region laplacian too (clean redraws
   0.38-0.70 = the gaussian sigma-0.7 band). New eye_acutance_ratio (gradient / local range at the top 5 pct edges),
   floor 0.85: all 50 bench redraw composites >= 0.89; weak on blur (sigma 1.0/1.5/2.5 caught on 5/6/5 of 10) - said so.
   CODE: lw_comfy.eye_inpaint_workflow (core InpaintModelConditioning + DifferentialDiffusion + KSampler, denoise 0.6,
   range 0.3-0.8) + repair_eyes (GPU-mutex ACQUIRE_SITES entry added); lw_face_guard eye_redraw_mask / eye_crop_box /
   eye_crop_inputs / eye_paste (alpha ramp inside the region) / eye_acutance_ratio / guard_eye_edit / eye_targets /
   eye_stage / redraw_eyes / iris_hue_lock (opt-in); lw_final_pass face_pass eye_redraw branch (same degraded modes);
   config/final_pass.json eye_redraw false, eye_denoise 0.6 (file was clean in git status when edited). BUG FIX found
   live: two LW ComfyUI servers both took next_free(); the second died on bind while its health poll was answered by
   the FIRST - server() now probes and skips a port that already answers (explicit busy port -> ComfyError).
   TDD: face_guard +10 RED (8 AttributeError first batch, then acutance/crop/orchestrator), comfy +4 RED, final_pass +3
   RED, then green. The crop workflow replaced the Impact one after the bench; its tests were rewritten with it.
   Mutants killed (restored byte-exact by sha): eye floor off, hue-lock rotation 0, union = all targets (survived the
   first test set; new union test added, then killed), dilation 0, port probe off, eye denoise range check off.
   LIVE production path (redraw_eyes + repair_eyes, forced flags, lock off): 4 accepted (224f, soraka, 221, queen),
   5 reverted on iris hue, meramora skipped (small face); leak 0 and outside-region changes 0 on 10/10; reproduces
   the bench arm (109 hue 63.2/81.3 vs 63.5/83.7). 221 and queen pass although the blind review called them worse:
   operator confirmation (flag_slugs) stays mandatory; ADR-014 text says so.
   SUITE (fleet_suite_gate, own owner id): 4801 passed 19 skipped, 1 failed = test_docs_root_layout (the new doc was
   untracked; passes once staged) + serial 185 passed 1 skipped. After the lock-default change: face_guard + final_pass
   + comfy + gpu_mutex_wiring + docs layout + path-hygiene tests 282 passed (module run). Ruff clean.
   No pipeline image written, moved, approved or submitted; no image bytes or weights in the repo (synthetic fixtures).

416. DONE **2026-12-07 (FP-PROVENANCE: lw_final_pass records the submit-time mask hash, guard zone and tool identity; LEDGER 414 field gap; commit in this entry's commit).**
   FIX tools/lw_final_pass.py save_working_params (TDD), keys appended at the END with defaults: deband.mask_sha256 =
   sha256(np.packbits(output-scale bool mask)) - the exact field name + contract lw_presort.pinned_reference_and_mask
   already checks (None when a caller passes no mask array); deband.guard_zone = GUARD_ZONE (presort reads it, default
   2); params.tool_version = {git_sha: repo HEAD at run time via git rev-parse (CREATE_NO_WINDOW, None if git is
   unavailable), file_sha256: sha256 of lw_final_pass.py bytes (catches uncommitted edits)}, lru_cached per process.
   lw_presort untouched (it already honors mask_sha256 and guard_zone when recorded).
   RED first: 8 failed (7 final-pass: hash, hash after band_guard reverts, guard_zone, tool_version, git-absent
   degrade, no-mask default, process_slug save-working carries all three; 1 presort round trip: tool-recorded hash
   honored). Presort round trips also added: guarded record hash honored; same mask_px with different mask bytes ->
   needs-eye "mask_sha256 differs" (the px pin alone would pass). Then 86/86 green. Mutant (hash of ~mask) killed
   8 tests, restored byte-exact (sha256 read back). ruff clean, py_compile ok.
   SUITE: fleet_suite_gate first REFUSED (another agent's uncommitted test_lw_face_guard.py); retried in 60 s
   slices, then ran: 4967 passed, 19 skipped, rc 0 (tree included that agent's uncommitted face_guard edits).
   NO BACKFILL (by order): the 66 existing finals keep their manifests as written; presort's mask_px pin plus the
   reverted-region rule (LEDGER 414) covers them. No slug re-run, resubmitted, approved or moved.
   OPEN: with face_repair applied, process_array runs on the face-repaired array, so the recorded mask (and mask_px)
   describes face_src while presort re-derives from _finalinitial - such a slug reads needs-eye. Face repair ships
   OFF (ADR-014 Proposed); fix before ratification (record the face union or pin against face_src).
   Reverse if: the mask_sha256 contract changes in lw_presort - both sides must move in one commit.

415. DONE **2026-12-07 (EYE-CANDIDATES + SKIN-TONE local guard: LEDGER 412 gaps (a) and (b); commit in this entry's commit).**
   (a) FLAG LIST (ADR-008, nothing registered): docs/research/2026-12-07-bad-eye-candidates.md. Census of the 66
   5.Final Scratch _finalinitial frames (lw_face_detect on CPU, 67 faces / 64 slugs, eye_check on 54 checkable) plus
   direct inspection of 64 face + eye crops (no callable vision reviewer exists; lw_pipeline.py:1741-1760 is the
   clamp/annotate boundary only). Candidates: high soraka-poster (dg8j), 224f; medium-high viego-the-king (dhawigh),
   meramora (150 px, gate skips it); medium 221-cleanup, queen-of-the-saltwind; low 266f, ahri-khanzaa, 109-cleanup,
   32-cleanup. Cheap gate on this set: > 4 highlights flags 4 faces = 1 strong, 1 weak, 2 stylised false positives
   (273f, bamboo-seraphine); eye_specular_0 fires on 34/54, eye_mirror_low on 16/54 - neither separates defects.
   FLOOR CHECK, measured live: forced face_pass (Illustrious set B, GPU mutex, scratch copies) on the 5 eye-bearing
   candidates >= 200 px: 5/5 reverted on face_lap only (0.647-0.810), leak 0, changed 0. Raw FaceDetailer output
   keeps every broken eye shape, only softer (denoise 0.30 preserves structure), so the 0.85 floor loses nothing
   today; re-measure it once an eye-targeted repair exists (read face_lap minus the repaired eye region). Not changed.
   No flag_slugs edit, no approve/reject, nothing written under images/.
   (b) SKIN GUARD. Root cause (premise CORRECTED): the mean skin dE (lw_face_guard.skin_delta_e on skin_mask,
   tools/lw_face_guard.py:132-154 before this change) cannot see a tone COMPRESSION - the set-A Sona edits lift
   shadows and dim highlights with the mean held (mean dL -0.3..+0.4) - and skin_mask's hue <= 50 window drops
   Sona's pink skin at hue 340-360 (64 pct of her cheek pixels). Set-B Sona measured within the clean set-B band on
   every local measure tried (blurred Lab delta 2-98 pct equal to caitlyn's), so the catchable darkening is set A.
   FIX: skin_tone_slope() = slope of block-mean dL vs block-mean input L over smooth (grad < 4 L/px), skin-like
   (hue <= 50 or >= 320, v >= 0.2) face-box pixels, eyes excluded; FAIL below SKIN_TONE_SLOPE_MIN -0.065; the mean
   dE arm is unchanged (it still catches ahri set A, which the wrapped mask would have diluted to 1.4-1.7). Stable
   over block sizes /8../16 and gradient 3-4; without the smooth mask the separation is lost.
   TDD: 5 new tests on synthetic pink-ramp fixtures (no art bytes); RED 4 failed (3 AttributeError + the guard test
   with skin_de 0.108 and no skin_tone reason), then 27/27 green. Mutants killed: arm disabled (1 failed), hue wrap
   removed (3 failed); restored byte-exact (sha 6a0f62e7...). REPLAY all 40 bench outputs (forced face_stage):
   runs with no face accepted 39/40 before and after (the riven NoobAI set-A accept unchanged); runs with a skin
   reason 4 -> 8: + the 4 Sona set-A edits (slope -0.081/-0.091/-0.095/-0.157); every other run >= -0.049; set-B
   Sona +0.035..-0.012, not caught (indistinguishable from clean). Tier-1: fleet_suite_gate REFUSED (another live
   agent's uncommitted tools/lw_presort.py edits), module tests run directly: face_guard + final_pass + comfy +
   gpu_mutex_wiring + path-hygiene tests 219 passed. Ruff clean.

414. DONE **2026-12-07 (PRESORT-PIN: final re-check graded against the deband mask recorded at submit time; commit in this entry's commit).**
   ROOT CAUSE (LEDGER 411): _prep_final re-derived the G2 mask with TODAY's lw_final_pass.process_array; band_guard
   (2c4fd32) shrinks that mask, so every slug submitted before it read as a mask mismatch (105-cleanup 1.0459 vs
   0.9912) and the real 411 run needed an ad-hoc scratch driver pinning lw_final_pass to f218afa.
   PREMISE CHECK: manifests record no tool sha and no mask bytes; SAVE_WORKING params.deband records radius,
   range_max, smooth_var_thresh, dither, seed, mask_px, mask_pct and (since 2c4fd32) band_guard
   {regions, reverted_regions, reverted_px, global_fallback}. deband_mask / band_edge_map / _resize_mask are
   unchanged fb50c6f -> working tree (only deband16 and band_guard moved).
   FIX tools/lw_presort.py (TDD): recorded_final_params (the SAVE_WORKING whose sha256_out is the SUBMIT's
   sha256_in) + pinned_reference_and_mask: raw mask from the recorded radius / range_max, conform plan checked
   against the recorded resize op, a recorded guard revert removes the zone-2 regions whose waiting pixels equal
   the reference (global_fallback -> empty), then PINNED to the recorded mask_px (and mask_sha256 when present);
   a mismatch or missing params -> needs-eye "recorded deband mask not reproducible". process_array is no longer
   called (tool_output_reproduces dropped; rows carry mask_source "recorded" + mask_px).
   RED first: 6 new/changed tests failed, the key one with the exact 411 symptom ("mask_pct 0.0 vs recorded
   37.1875") under a mask-changing band_guard monkeypatch; then 27/27 green. Tier-1: fleet_suite_gate REFUSED
   (config/final_pass.json uncommitted by another live agent), so run directly: test_lw_presort + review_queue +
   3 path guards 121 passed (test_lw_final_pass skipped - file under another agent's edit). ruff clean, py_compile ok.
   Shadow rail unchanged (approve/reject/submit pins pass).
   REAL RUN with the current, band-guarded lw_final_pass and no pin, 58 min: 258 slugs - recommended 252,
   needs-eye 6, flagged 0 (first 186/3/0, clean 0/3/0, final 66/0/0); every final row mask_source recorded,
   105-cleanup G2 PASS at 38557 px, 281-cleanup 0 px. needs-eye = the same 6 as 411 (3 first-pass recorded FLAG
   band_delta 0.0504-0.0574; 3 clean passthroughs without a stage gate). Read back
   ops/runtime/presort/2026-12-07.json + review_queue.md top section. Nothing approved, rejected or submitted.
   FIELD GAP (later slice, lw_final_pass.py untouched here - another agent is editing it): save_working_params
   should also record (a) mask_sha256 = sha256(np.packbits(output-scale bool mask)) - presort already checks it
   when present (test pinned); (b) guard_zone (GUARD_ZONE; presort assumes 2, the 2c4fd32 value); (c) the tool
   identity (git sha or sha256 of lw_final_pass.py). Until then the pin is mask_px plus the reverted-region rule.
   Reverse if: lw_final_pass changes deband_mask itself - the mask_px pin then reads needs-eye and the record must
   carry the mask (gap a) instead.

413. DONE **2026-12-07 (HERMETIC-RQ: live review_queue.md vs the fleet_test_guard session snapshot; commit in this entry's commit).**
   ROOT CAUSE (premise CORRECTED): no test wrote the live ops/loop/control/review_queue.md. The kit's session-scoped
   _fleet_live_state_guard snapshots ops/loop/control by (size, mtime) and fails each xdist worker's session teardown
   when a watched file moves; lw_presort / lw_review_queue (operator-run, after a first-pass batch) rewrite that file on
   their own schedule, so one mid-suite rewrite = one ERROR per worker (8 at -n 8). REPRODUCED: a scratch loop
   rewriting the file with its own bytes every 0.2 s gave 2 ERRORs at -n 2 and 1 serially ("changed 1
   (ops/loop/control/review_queue.md)"). LATENT TWIN found by the RED arm: rq.OUT / lw_presort.REVIEW_MD defaulted to
   the live path in tests, so any default-path call would have overwritten the live page (the RED run did once; the
   page was re-rendered from live state by `python tools/lw_review_queue.py`, presort + ladder sections kept by splice).
   FIX (tests only; tools untouched): conftest extra_ignore adds ops/loop/control/review_queue.md (the
   headless_budget.json pattern the kit docstring prescribes), and protection moves to the writer in the one autouse
   _lw_live_state_redirect fixture: rq.OUT and lw_presort.REVIEW_MD -> tmp_path/control/review_queue.md, and
   Path.write_text / write_bytes / replace onto the live review_queue.md (or its .tmp sibling) raise. No assertion
   weakened. TEST: tests/test_hermetic_review_queue.py (5 arms: ignore glob present, both defaults under tmp_path,
   default-path main lands in tmp, a write onto the live path is refused before any byte lands). RED 4 failed + 1
   teardown error, then green. RACE PROOF: 4 runs (3 at -n 2, 1 serial) of the review-queue/presort/hermetic/redirect
   files under 199 live rewrites -> 0 errors; live sha unchanged across the green runs. Full suite via
   fleet_suite_gate: 4767 passed 19 skipped (parallel) + 184 passed 1 skipped (serial), rc 0. A first attempt hung
   after an xdist "node down" (gw7) at 99 pct under GPU load; same pre-existing flake as ops/runtime/suite_1223.txt.
   SIBLINGS: every other non-ignored ops/loop/control file was last written 2026-07-27..11-01 (loop controller
   artifacts directive.md / cycle.txt / budget.json / run_id.txt / truth_gate_claims.json, STOP sentinel) - dormant,
   left watched; ignore them only if the loop controller is re-armed. moon_sync_outbox stays watched (kit choice).

412. DONE **2026-12-07 (FACE-BRINGUP step 3 proposed + eye-check gating and per-face guards; ADR-014 Proposed; commit in this entry's commit).**
   ADR: docs/adr/ADR-014 (Proposed - pending operator ratification): face-repair checkpoint Illustrious-XL v2.0 at
   guide 1024 / max 2048 / denoise 0.30, Animagine XL 4.0 fallback; alternatives WAI / NoobAI / photo restorers (never);
   reverse if the operator picks another or a re-bench on eye-flagged faces ranks one higher. Does not touch ADR-011.
   EYE-CHECK SOURCE (premise CORRECTED): no eye check existed in code. Spec only: docs/research/AUDIT_GATES.md:331-336
   (log-only, unvalidated) + final-pass skill step 1.1; vision gates tools/lw_pipeline.py:1745-1746 hold only
   vision-anat / anat_. Implemented from the spec in tools/lw_face_guard.py, calibrated on the 4 bench faces judged
   clean: the spec rules flagged 4/4 (0 highlights on dim irises, mirror r 0.08-0.27 on 3/4 views), so only > 4
   highlights flags; 0 highlights + low mirror are logged. Slug-level operator / vision flags via config flag_slugs.
   Small faces (< 200 px) and no-eye faces skipped.
   GUARDS per face component (revert that face on fail): iris hue > 20 deg, skin dE76 > 2.0 on skin-like px, face-crop
   laplacian ratio < 0.85. Output composed from input + accepted components; outside-mask identity asserted in
   face_stage and re-checked in process_slug (composite_outside_px; a leak = G2 FAIL, no submit - tested).
   WIRING: lw_final_pass.face_pass behind config/final_pass.json face_repair.enabled = false (ships OFF; flipping it is
   the ratification act); degraded skips for disabled / comfyui_absent / checkpoint_absent / detect_failed /
   comfy_error / gpu_busy / conform_resample; raw errors only in error_log + stderr. tools/lw_face_detect.py (ComfyUI
   venv, CPU). lw_comfy.server() + repair_faces(): headless 127.0.0.1, CREATE_NO_WINDOW, taskkill /T on exit, GPU mutex
   around the prompt only (server spawned before the hold; added to test_gpu_mutex_wiring ACQUIRE_SITES after the
   census test caught the unwired cuda string - first suite run 1 failed, fixed). Never CodeFormer/GFPGAN.
   TDD: test_lw_face_guard.py RED (collection error), 22 green; lw_comfy +7 RED (6 failed) then green (19);
   lw_final_pass +13 RED (10 failed) then green (49). Mutants killed: compose-region, composite leak check, flag gate,
   face_lap, iris, skin; all restored byte-exact.
   VALIDATION (scratch copies of the 5 bench frames only; GPU mutex waited behind a live first-pass batch): gated run
   5/5 none_flagged, ComfyUI never started, output == input; forced run (flag_slugs) Illustrious set B: 4/4 eye-bearing
   faces all_reverted on face_lap only (0.716/0.765/0.716/0.679 = bench numbers), leak 0, changed px 0; guards replayed
   on all 40 bench outputs revert 39/40 and catch every set-A iris drift and the ahri set-A skin darkening; Sona's
   darkening (skin dE <= 1.41) NOT caught - open. Live re-check found a relative-work-dir bug (ComfyUI cwd = install,
   LoadImage 400); dirs now resolved absolute, regression test, re-check passed. Recorded in the bench doc.
   SUITE (fleet_suite_gate, this tree incl. another agent's uncommitted lw_presort edits): run 3 = 4762 passed 19 skipped
   + serial 184 passed 1 skipped, rc 0. Run 2 had 8 teardown errors from an external write to
   ops/loop/control/review_queue.md at 03:41 (concurrent presort/first-pass), not this change.
   NEXT: a real eye-flagged slug list to calibrate the gate's recall and face_lap for broken faces; a local skin measure.
   No pipeline image written, moved, approved or submitted; no weights or image bytes in the repo.

411. DONE **2026-12-07 (Phase A shadow pre-sort of the approval queues + ADR-009 ladder-candidates page; session 104 rulings R3/R5/R1).**
   Built TDD: tools/lw_presort.py (ecfbc37, path-hygiene fix 4281dcd) + tests/test_lw_presort.py (21 tests) + section
   splicing in tools/lw_review_queue.py (marked sections survive a queue re-render). Reviewers per waiting slug:
   integrity (needauth sha = SUBMIT sha256_out), recorded gate, gate re-run reproducing it (G1 first; G1+G2 final;
   global-filter + passthrough identity clean), format 2560x1440 8-bit RGB PNG, ADR-008 vision flags (anat_ forces
   flagged). FR in chunked .venv-metrics children, CREATE_NO_WINDOW. Never approves/rejects/submits/saves and never
   writes under images/: pinned by raising lw_pipeline entry points + guarded Popen + byte/mtime snapshot; both
   mutants (an approve call, an image touch) killed, source restored byte-exact. Final re-run reads needs-eye (not
   FAIL) when the deband mask differs from the recorded deband_mask_pct - the in-flight band-guard edit (2c4fd32)
   changed 105-cleanup's mask 1.0459 -> 0.9912 and turned G2 into a false FAIL in the pilot; the real run used a
   scratch driver pinning lw_final_pass to f218afa (the submitting version). Real run 59 min (GPU shared with the
   ComfyUI bench), intake running concurrently: 217 slugs read live - recommended 211, needs-eye 6, flagged 0
   (first 145/3/0, clean 0/3/0, final 66/0/0). needs-eye: 3 first-pass recorded+reproduced FLAG band_delta
   0.0504-0.0574; 3 clean passthroughs with no stage gate verdict on record. Read back:
   ops/runtime/presort/2026-12-07.json counts above; review_queue.md top section + "Ladder candidates" section (9 slugs,
   candidate path, verify numbers, save-working --tool lama --allow-ladder + submit --actor operator). Registered
   nothing. Reverse if: see ruling R3 (operator approves directly, or Phase B via a new ADR).

410. DONE **2026-12-07 (FACE-BRINGUP steps 1-2: ComfyUI cu128 install + 4-checkpoint face-repair bench; commit in this entry's commit).**
   INSTALL (outside the repo): ComfyUI git 237920d in a py3.12 venv, torch 2.11.0+cu128 (sm_120 OK on the RTX 5070),
   Impact Pack ae36fec + Impact Subpack b4bf952 (ultralytics 8.4.229) + ComfyUI-FBCNN c737c93, at
   <sidecar-drive>:\Sidecars\LW\ComfyUI (E: had 809 GB free, C: 42 GB). Detectors: face_yolov8m (Apache-2.0),
   Anzhc Face seg v4 + Eyes seg hd (AGPL-3.0, local use only). Animagine XL 4.0 read in place via extra_model_paths.
   Git + venv + official cu128 wheels chosen over the portable 7z (same upstream, smaller supply-chain surface).
   CHECKPOINTS (all public, no credentials, gated skips: none): Animagine XL 4.0 opt (control), Illustrious-XL v2.0
   (HF, openrail-m), NoobAI-XL v1.1 eps (HF, fair-ai-public-license-1.0-sd), WAI-illustrious-SDXL v17 (Civitai 827184,
   sha256 matches the API).
   BENCH: copies of 5 _finalinitial frames (face 715/552/312/284/167 px), masked FaceDetailer, fixed seed, 2 parameter
   sets x 4 models = 40 runs under the GPU mutex, headless localhost server, CREATE_NO_WINDOW. G2 outside-mask
   identity 40/40 (0 changed px outside the 8 px-dilated mask); G1 fails only on face softening of the 715 px face
   (lap_ratio 0.91-0.94 < 0.95), plus one set-A band_delta 4e-5. Set B (guide 1024 / max 2048 / denoise 0.30) halves
   face LPIPS (0.12 -> 0.05) and removed iris colour drift seen in set A. Blind independent sub-agent review of
   shuffled crop sheets: rank-sum over both sets Illustrious v2.0 17, Animagine 20, WAI 20, NoobAI 23; no model
   clearly improved an already-clean face; Sona skin darkens on every model.
   PICK (provisional, adjudicated here; operator pick + ADR = ROADMAP step 3): Illustrious-XL v2.0 at set B.
   Alternatives: Animagine (runner-up, zero-download fallback), WAI (best face lap 0.723 but Civitai merge),
   NoobAI (last visually). Why: best blind rank, metrics within noise, most permissive licence of the family.
   CODE: tools/lw_comfy.py (workflow builder, localhost server argv inside the LW port block, no-console popen
   kwargs, injectable submit-and-poll, comfy_dir() via lw_paths) + tests/test_lw_comfy.py (12), RED first
   (collection error, module absent), then green; ruff clean. NOT yet wired into lw_final_pass (next step in the
   bench doc: iris-hue / skin-tone / face-lap per-edit checks and eye-flag gating first, then wire test-first).
   Tier-1 gate run: 121 passed, 1 failed = tests/test_no_absolute_machine_paths.py on tools/lw_presort.py:359
   (commit ecfbc37, another agent's), not this change. Doc: docs/research/2026-12-07-face-bringup-bench.md.
   No pipeline image approved, moved or written; no weights or image bytes in the repo.

409. DONE **2026-12-07 (operator order: dedup + intake of 866 loose files in 0.Originals; docs-only, image data gitignored).**
   866 files (786 Riot CMS `<sha1>-WxH`, 80 DeviantArt). Read-only index first: 3541 stage files sha256,
   1956 manifest-recorded hashes, 754 manifest names, pHash/dHash corpus of 754 backup originals via
   lw_pipeline.backup_hash_corpus + lw_recover.consensus_match (accept 8 / review 14, the intake gate's own
   bands). Verdicts: 126 DUPLICATE to the Recycle Bin (VisualBasic SendToRecycleBin, 126/126 read back) -
   117 pHash near-match, 7 sha256 equal to a manifest hash, 1 manifest original_filename (re-download,
   same 1600x901), 1 within-0.Originals pHash (larger copy kept). 30 SOURCE_UPGRADE (pHash match but the
   Riot copy is >15 pct more pixels than the pipeline original, mostly vs 1163x687 DA previews) were NOT
   pruned: parked in `images/_source_upgrades/` with index.json (slug + dims) for a later
   `lw_pipeline reopen --to first --source`. False-positive check: 44 borderline (dist >= 6) and 36
   highest hue-divergence pairs viewed as contact sheets; 4 were skin variants/colorways at Hamming 4-8,
   overridden to KEEP and intaken with --allow-near-dup (override note in their manifests). FUTURE: the
   consensus band alone confuses prestige/colorway variants that share a composition.
   Intake: 710 of 710 via lw_pipeline intake (10-file dry-run reviewed first), 0 failed; 0.Originals = 0,
   first_scratch 151 -> 861, 710 INTAKE lines, scan anomalies 0; 26 near-dup review-band notes recorded.
   Recovery: 640 Riot slugs annotated (tier riot-site; Tier 0 vs Pictures/Found: 3 match, 10 review, 627
   none; Tier 1 n/a; Tier 2 SauceNAO skipped - Riot CMS is the source and quota is ~100/day). 30 DA
   token-uuid originals annotated with the decoded /deviation/<id> URL (no fetch). 40 DA previews via
   lw_recover_campaign: 29 fullviews fetched (quota-free), 1 fetch_failed, 10 to manual_queue.csv;
   matches.json merged to 81 records (41 prior kept). No code changed; no tests needed.
   Reverse if: the operator wants the 30 parked upgrades pruned instead of re-sourced.

408. DONE **2026-12-07 (FINAL-PASS 281-cleanup: lw_final_pass band guard, per session 104 ruling R4; 281 re-run PASS, submitted).**
   ROOT CAUSE (measured on 281-cleanup _finalinitial, re-run reproduced _finalworking_01 byte-exact): the 26 px deband
   mask sat in dark 1-level noise; the blue-noise dither made 3 new flat-step-flat runs (AUDIT_GATES 3.3 band edges,
   15801 vs 15798) and removed none, smooth count unchanged -> image band_delta +1.99e-06 > 0. Nothing in the tool
   checked the dithered result against the gate it must hold. Tool defect, as 109-cleanup in f218afa.
   FIX tools/lw_final_pass.py band_guard (TDD; RED = 9 new tests, 5 of them band_delta > 0 on synthetic 281 analogues):
   components of the mask dilated by GUARD_ZONE 2 px (the reach of one pixel change on the edge / smooth maps, so
   regions are additive); a region is kept only if dE * S_ref <= E_ref * dS (cannot raise density), else it takes the
   reference (input) pixels and leaves the mask; then an image-level band_delta check falls back to the reference
   outright if still > 0 (np.roll border wrap). Recorded per slug in save-working params deband.band_guard
   {regions, reverted_regions, reverted_px, global_fallback}. label_regions = numpy row-run union-find (no scipy).
   No seed change (seed-shopping rejected by R4). G1 not clamped or waived.
   SIBLING SWEEP (read-only process_array on all 66 _finalinitial): max band_delta 0.0 (was +1.99e-06), at least one
   region reverted on 66/66, global fallback 0; the near-misses yunara-by-pebano1-dm7zwfb-fullview and
   blood-moon-priestess-mel-by-aiaida-dmhckey-pre stay <= 0. The 65 already submitted are NOT re-run (they passed;
   reprocessing is the operator's call).
   RUN: 281-cleanup once -> only region reverted, output = _finalinitial pixels; G1 PASS (msssim 1.0, lpips 0.0,
   lap 1.0, halo 0, band_delta 0.0), G2 PASS (outside_max_abs 0, inside 0). SUBMITTED to _finalneedauth (actor
   tool:lw_final_pass; read back: PNG 2560x1440 8-bit type 2, no ancillary chunks; manifest SAVE_WORKING band_guard
   reverted_px 26; PIPELINE_LOG SAVE_WORKING/ANNOTATE/SUBMIT). _finalworking_01 kept. approve NOT run (operator only).
   TESTS: tests/test_lw_final_pass.py 36 passed; full suite via fleet_suite_gate 4859 passed, 19 skipped, 2 failed -
   test_no_absolute_machine_paths + test_no_drive_root_scratch on LEDGER 406 path strings (another agent's entry,
   fixed concurrently by 51c0965; the 3 path-guard files re-run after: 90 passed). ruff clean, py_compile ok.

407. DONE **2026-12-07 (KITROLL-RACE LW-side fix: responder holds rollout-claimed notes; commit in this entry's commit).**
   ROOT CAUSE: the tick's deliver() called claim_answer_channel(note, "child") and spawn() (which runs
   kit_adoption first) BEFORE kit v35 kit.spawn refused the run on the nightly rollout claim ("rollout-claim").
   The "child" claim stuck with no child answer in the outbox, so the rollout's own ANSWER was dropped by
   send_answers ("every part is owned by another channel") - the 2026-11-15/11-17 loss (FIX 2042 item 2, LEDGER 393).
   FIX tools/lw_inbox_responder.py: rollout_held(note) wraps fleet_inbox.rollout_claim_live(SELF_CODE, name)
   (kit v35, fail-open); deliver() removes held WORK/TRIAGE mail before within_budget and the RRF-2.8 claim:
   no claim, no adoption, no spawn, no budget slot, not marked seen; payload key rollout_held. Siblings: the
   only per-note spawn site is deliver() (inbox + triage both covered); ci_watchdog / lw_build_lane spawn
   build runs (kit-exempt), not notes. TDD: 5 cases in tests/test_inbox_responder_triage.py (held ORDER,
   held triage note, worked after claim ends, expired claim, claim on one note holds no other), 4 RED first.
   Tier-2 suite (fleet_suite_gate + lw_suite.py): parallel 4666 passed 2 failed 19 skipped, serial 183 passed;
   both failures are path-hygiene hits in docs/LEDGER.md 406 and docs/rulings/2026-12-07-session104-adjudication.md
   (commits 940abaa/51ed856 by another agent), not in this change. Kit side already shipped v35; no note sent.

406. DONE **2026-12-07 (E-ROOT-D4 executed per session 104 ruling R2; OPERATOR-CALLS bookkeeping R7).**
   Pre-delete re-hash of the 9 originals vs sidecar e-root-2026-11-16: 9/9 MATCH. drive-root folder tmp_kr, drive-root folder lwkit_tmp,
   drive-root folder tmp_lwdone, ho97.txt in the drive-root tmp folder sent to the Recycle Bin via Microsoft.VisualBasic.FileIO.FileSystem
   DeleteDirectory/DeleteFile SendToRecycleBin (no unlink). Read back: drive-root listing shows none of the 4;
   the drive-root tmp folder holds only main_inbox.txt (untouched). Wrote ops/runtime/s101-operator-calls.ok pointing at
   docs/rulings/2026-12-07-session104-adjudication.md. Reverse if: see ruling R2.

405. DONE **2026-12-07 (unattended housekeeping: CI-103, v36 inbox, LW-3-SCHED, WATCH-SWAP, KIT-PUBLIC-GIT, Cutover-E).**
   - CI-103 closed: origin/main = 25cecca (carries cd268f9 + 29bc073); ci push 2026-12-05 success, codeql + fleet-identity-guard
     success, scheduled ci 12-06/12-07 success (gh run list read back). PRs 10/11 CLOSED (gh pr list --state closed).
   - Inbox: both 2026-12-04-2105 MAIN notes verify_main True; v36 ORDER already answered (2026-12-05-0410, HOP 2, terminal)
     and W49 ANSWER 2126; both byte-present in MAIN's inbox (sha256 read back, 2/2). Marked seen (694).
   - LW-3-SCHED closed: headless_usage.jsonl kind=build note pipeline-build-slice 2026-12-05T03:39 rc 0; task Last Result 0,
     next 2026-12-12 03:37. Landing the lane/pipeline-build-* branch stays an attended act.
   - WATCH-SWAP: kit v36 fleet_watch.run_source still has no `prune` (tripwire green, 11 passed) - stays deferred.
     KIT-PUBLIC-GIT: v36 has no public verify_kit_commit (only fleet_headless.verify_main) - stays waiting.
   - Cutover-E: Disabled is expected (LEDGER 282/283/287, junction). tools/lw_facts.py EXPECTED_DISABLED now prints
     "(expected)" instead of an anomaly; other disabled tasks still flag. Reverse if: junction retired, task enabled/deleted.
     Tier-1: py_compile + tests/test_lw_facts_count_matches_roster.py 11 passed, ruff clean.

404. DONE **2026-12-04 (Session 103 /done: housekeeping push/prune/merge/commit + DEPENDABOT-10-11 path B).**
   979676b commits the session-102 /done docs (LEDGER 403, ledger rotate 380-383, WAKEUP, hand-off) found uncommitted.
   Path B (LEDGER 338): cd268f9 re-applies Dependabot PR 11 (codeql-action init/analyze 4.39.3 -> 4.39.5) and 29bc073
   PR 10 (numpy 2.5.5, ruff 0.17.6, opencv-python-headless 5.1.0.95); the bot regeneration dropped the win32-only
   colorama pin (via pytest) from the --universal lock - kept unchanged. Requirement tests 21 passed 1 skipped. Both PRs
   closed after the push with a one-line reason. Merge: no local branch held unmerged finished work; 5 fully merged
   branches deleted with git branch -d (fleet-kit-v7, ingest-lw-gates, ingest-lw-ops, lw/triage-wip-finish,
   wip/inbox-responder-triage); local dependabot/github_actions/github-actions-25c580fd63 (1 bot commit 2026-10-05, its
   PR long closed) kept - not mergeable as-is under the bot-PR rule, deletion left. fetch --prune; reap applied: 0
   removed, 0 kept, 0 listed (base main). Kit: MANIFEST version 35, conformance + promise-probe tests 6 passed. Inbox: 5
   MAIN notes (v34, v35, W49 ORDER) read, all answered earlier (outbox 2026-11-30-0830, 2026-12-04-0425,
   2026-12-04-2126), marked seen: 0 unread of 692. CI-102 closed: 18456be ci 47473267033 + codeql 47473267114 +
   fleet-identity-guard 47473267011 success. Pre-flight: ruff clean, drift_guard 0 breaches; the --lf cache was stale
   (names deleted files), so the binding gate full suite is the graded run.

403. DONE **2026-12-04 (Session 102 / inbox responder 236 /done: wrap of the W49 ORDER; docs-only).**
   Work commit 18456be (LEDGER 402) pushed by the responder; ANSWER 2026-12-04-2126 reached 1/1. CI-101 closed:
   session-101 tip 4689ba5 ci 46349711067 + fleet-identity-guard 46349711014 success, and e5c6088 (kit v35) ci
   47314893673 + codeql 47314893685 success, read back via gh run list. Pre-flight: ruff clean, drift_guard 0
   breaches; work-commit suite exit 0, 4845 passed, 20 skipped. Worktree reap: 0 removed, 0 kept, 0 listed.
   No restart_trigger.txt, no ops/runtime/health.json. Memory dir unchanged since 2026-11-17. Board render
   skipped (operator order 2026-11-17). Hand-off carries every session-101 item plus W49-QUEUE.

402. DONE **2026-12-04 (MAIN ORDER 2026-12-04-2105 fleet insights W49, 4 items; responder-authored).**
   Note sha256 95d6a870df8c4f0a9a670ead04dee4e99265b4e6552516340dc236c922f3ce5c, MAIN provenance MATCH (re-verified).
   W49-1: lw_kit_adopt times each step (timed/steps_summary: verify, copy, tests; closeout suite, commit); the
   responder prepends verify-bundle, writes ops/runtime/inbox_responder/adoption_steps.json, the child's progress row
   and a " | adoption steps ...; slowest <step> <s>" suffix on the usage-row note label (rollout-claim stem match,
   note_class and run_kind pinned unchanged by test). W49-2: answers_owed also lists every ANSWER whose bytes are
   missing at its destination inbox by sha256; ops/answers_superseded.json retires the 3 (kit v28/v30/v31 ORDER
   answers); --answers-owed reads 0 (3 with the file withheld). W49-3: closeout re-stamps the hand-off KIT line from
   the committed version and stages it; live KIT line v33 -> v35. W49-4: tools/lw_review_queue.py writes
   ops/loop/control/review_queue.md: 216 waiting (148 first, 65 final, 3 clean) with image path, last gate and
   approve/reject lines; queue < 100 is the operator's approvals (ROADMAP W49-QUEUE, hand-off W49-QUEUE).
   Tests: test_lw_kit_adopt_w49 (7), test_responder_adoption_steps (4), test_responder_answers_missing_at_dest (5),
   test_lw_review_queue (4).

401. DONE **2026-12-04 (MAIN ORDER 2026-12-03-1915 FLEET-KIT v35 cumulative adopted; nightly Maint-KitRollout run).**
   ORDER sha256 f55eb788af4bbe9b059f66d5537c96d626c90e557e4ae5047b02de780f8e9a73 (10399 B) MATCH MAIN outbox (verify_main
   True). ops/fleet_kit/ held v35 bytes from a prior partial run at start (all 26 files equal the bundle by sha256; the
   four pin moves 34 -> 35 sane) - built on, not re-vendored. MANIFEST.json sha256
   ae1af92205e0daa2f6e88fdc3ecf47d1693836624ac62ffc42fd89d8c65268c3 equals section 1; 25 files re-hashed OK;
   FLEET-COMMON.md unchanged (no re-embed); conformance() == []. Section 4 pins moved 34 -> 35:
   tests/test_fleet_kit_conformance.py, tests/test_headless_env.py, tests/test_promise_probe_fleet_kit.py,
   tools/lw_promise_probes.py. No refused-row, durations key-set, wait-line text, mid-line hop or rollout-claim test
   turned red. Suite via fleet_suite_gate --deadline: exit 0, 4825 passed, 20 skipped, 0 failed. Restart: no rotator /
   lane loop; the responder is a per-tick scheduled task and loads v35 on its next tick.

400. DONE **2026-11-30 (MAIN ORDER 2026-11-29-1808 FLEET-KIT v34 cumulative adopted; responder-authored).**
   ORDER sha256 cac69802739fdaca874fdfd4ec163ced558e38b08b730a93ba8ca85f0fe25fbf (8683 B) MATCH MAIN outbox (verify_main by
   the parent, re-hashed by the worker). ops/fleet_kit/ vendored byte for byte by tools/lw_kit_adopt.py; MANIFEST.json
   sha256 f5c1a58e6cbc56e0c8cb43cc7009a5d3bcbe58390df1b40f122eb7bd05860e4f equals section 1; FLEET-COMMON.md unchanged
   (no re-embed); conformance() == []. Section 4 pins moved 33 -> 34: tests/test_fleet_kit_conformance.py,
   tests/test_headless_env.py, tests/test_promise_probe_fleet_kit.py, tools/lw_promise_probes.py. No LW test pins
   INBOX_VERSION, the defect-report ACK, same-tree acquire, by-trailer or claims _words() - none changed. Suite via
   fleet_suite_gate: exit 0, 4825 passed, 19 skipped, 0 failed (624 s). Restart: no rotator / lane loop; the responder
   is a per-tick scheduled task and loads v34 on its next tick.

399. DONE **2026-11-29 (Session 101 /done: wrap of the W48 ORDER, popup fix, wallpaper sync, LW-3 schedule, degraded final pass, cleaning pass; docs-only).**
   Session 101 commits pushed in ONE /done push (the session-100 tip had never been pushed): 8a08d11 1b9500c 486eed8
   b037876 f6be583 872ee17 275487e dc6279d 263ab53 a63a276 4b9adc2 5d3ae80 fb50c6f f218afa 00b7397 plus this wrap.
   CI-100 closed: last pushed tip 5916128 read green (ci 46250522443, codeql 46250522574, fleet-identity-guard
   46250522457 success, read back via gh run list). Rows closed: POPUP-FIX 872ee17; ANSWERS-OWED 275487e
   (--answers-owed reads 0 at write time, LEDGER 392); WALLPAPER-SYNC 4b9adc2 (LEDGER 394/395; 18 _cleaninitial
   files wait on slugs still in cleaning scratch); KIT-LINE (hand-off KIT line stamped v33 from MANIFEST.json by
   486eed8). Rows advanced, still open: KITROLL-RACE kit side reported (LEDGER 393), LW-side fix open; LW-3-SCHED
   registered a63a276, first fire Sat 2026-12-05 03:37; FINAL-PASS degraded (LEDGER 397/398, 65 at _finalneedauth,
   281-cleanup G1 fail); CLEAN-REST pass (LEDGER 396); FACE-BRINGUP opened. Inbox: 4 session-start notes handled,
   marked seen (0 unread of 687). New: Dependabot PRs 10 and 11 OPEN on GitHub (carried as DEPENDABOT-10-11, path B).
   ROADMAP rows synced (WALLPAPER-SYNC, ANSWERS-OWED, final pass, cleaning remainder). Pre-flight: ruff clean,
   drift_guard 0 breaches. Binding gate: tools/done_gate.py bind (full suite via the suite gate) - counts in
   ops/runtime/done_gate.json and the /done report. Worktree reap: reap applied: 0 removed, 0 kept, 0 listed (base
   main). Memory dir unchanged since 2026-11-17. No restart_trigger.txt. CI for this push: pending (CI-101).
   First bind RED on 6752a28 (2 failed, 4640 passed, 19 skipped): an absolute sidecar path in LEDGER 398 (now
   <sidecar>) and a bare wall-clock bound in tests/test_responder_ends_on_child_done.py:56 (now fleet_test_guard.budget(5));
   both from earlier session 101 commits, fixed in the follow-up commit, cited tests 47 passed, then re-bound.

398. DONE **2026-11-29 (FINAL-DEGRADED: degraded final pass over the 66 cleaning-done slugs; 65 submitted, 1 gate-fail, faces-repaired=0; docs-only).**
   RULING (adjudicator, <sidecar>\Scratch\adjudicate-finalpass\ruling-2026-11-29.txt, operator away, FLEET-COMMON
   item 1): DECISION B - deband + exact 2560x1440 conform now, NO face/eye repair, face_repair recorded "skipped" per slug.
   ALTERNATIVES: A (provision ComfyUI + an inpaint checkpoint and run face repair now) - rejected: no ADR or plan names a
   checkpoint (UPSCALE_TOOLCHAIN 4, CLEANING_INPAINT mark it UNVERIFIED, a 5-image benchmark is mandated), ADR-011 says a
   likeness model pick needs operator inspection, 15-25 GB of downloads plus a licence re-check, and the output is human-gated
   at _finalneedauth either way. C (defer the whole pass) - rejected: final-pass.md 0.4 already sanctions the degraded path
   and deferring idles 66 slugs for no integrity gain. WHY B: the skill text authorizes it with no new decision; the human gate
   is unchanged; need for face repair is unproven on mostly official splash art. REVERSE IF: an ADR or operator note names the
   inpaint checkpoint before B starts (then run A in full). Later face pass = `reopen <slug> --to final` from _finalinitial,
   never from _finaldone (ROADMAP FACE-BRINGUP, 4 steps).
   PREFLIGHT: lw_pipeline status listed 66 CLEAN_DONE slugs stamped 2026-11-16 (LEDGER 379; re-derived live, list in
   <sidecar>\Scratch\final-degraded\slugs.txt); all 66 cleandone were already 2560x1440 RGB, so resize op = none on 66/66 (no
   resample at all). ComfyUI absent (no listener on 8188, no install) - verdict in the run log. PIPELINE_LOG tail: no REJECT
   notes on the targets.
   RUN (tool fb50c6f + fix f218afa, LEDGER 397): per slug start-stage dry run then execute, lw_final_pass, save-working
   --tool lw_final_pass, G1 + G2, annotate (gate "G1+G2", stage final), submit --actor tool:lw_final_pass. Pilot 3
   (105-cleanup, 107-cleanup, 109-cleanup): 105/107 PASS; 109 FAILED G2 inside_max_abs 8 > 4 - a tool bug (blur support 2r
   past the measured r window), fixed TDD in f218afa, 109 re-run -> PASS (its failed _finalworking_01 stays; submit took
   _02). 105/107 were made at fb50c6f (wider blur) and passed every gate incl. the inside bound; left as submitted. Rest 63
   at f218afa: 62 submitted. GATE-FAIL 1: 281-cleanup - G1 band_delta +1.99e-06 > 0 (deband mask 0.0007 pct, ~26 px; the
   dither left a few flat-step-flat runs); not submitted, no retry, _finalworking_01 waits in 5.Final Scratch for the operator
   (reject/re-run or accept the cleandone as-is).
   NUMBERS (66): PASS 65 / FLAG 0 / FAIL 1; deband mask > 0 on 66; min msssim 0.999879, max lpips 0.000472, max band_delta
   +1.99e-06 (281 only; every other <= 0), max inside change 2 levels, outside-mask max |diff| 0 on all.
   VERIFIED by re-reading the files: 65/65 _finalneedauth.png are PNG 2560x1440, bit depth 8, colour type 2, no ancillary
   chunks, PIL mode RGB; manifest face_repair=skipped on 66/66; PIPELINE_LOG has the SAVE_WORKING/ANNOTATE/SUBMIT lines.
   Read-only verifier subagent: CONFIRMED all six checks independently (formats, face_repair, verdicts, log lines, no
   _finaldone / APPROVE, 26 tests + ruff clean).
   approve NOT run - all 65 wait at _finalneedauth for the operator. Banner: LW FINAL PASS | processed=66 faces-repaired=0
   debanded=66 conformed=66 | submitted=65 gate-fail=1 | next: approve/reject via lw_pipeline.

397. DONE **2026-11-29 (lw_final_pass: degraded stage-3 tool, deband + exact conform; fb50c6f f218afa).**
   tools/lw_final_pass.py + tests/test_lw_final_pass.py (written first; RED = module missing, collection error; 26 passed
   after the f218afa regression test, RED there = max diff 8). Deband: 16-bit math, mask = every channel spans <= 3 levels
   over a radius-8 window AND within 8 px of an AUDIT_GATES 3.3 band edge (band_edge_map matches lw_g1_gate.banding_delta's
   density, pinned by a test); smoothing = two box passes of radius 4 (support == the measured window), feathered weight
   exactly 0 outside the mask. Export: blue-noise dither (high-pass white noise x32, rank-mapped, seed 20261129) only inside
   the mask; outside it the input pixels exactly. DECISION (measured): 2 high-pass iterations left band_delta +0.036 on the
   posterized test ramp, 32 give -0.0205, 64 converge to an ordered checkerboard; 32 kept so the gate band_delta <= 0 holds
   and the dither is still noise. Conform: exact target = no resample; larger 16:9 = ONE float Lanczos per channel; smaller
   or off-aspect = rejected, never stretched. PNG RGB 8-bit, no ancillary chunks, atomic tmp+replace. G1: DEFAULT
   thresholds with lap floor 0.95 (no upscale here, ADR-006 analogue) and band_delta > 0 a hard FAIL (same-scale, so the
   LEDGER 244 blindness does not apply); FR via lw_first_pass.run_fr_metrics. G2: lw_clean_pass masked_identity +
   outside_max_abs (max 0, SSIM >= 0.995, MAD <= 1) plus inside change <= 4. Subprocesses CREATE_NO_WINDOW; never approves
   (pinned by a test). ruff clean, py_compile ok.

396. DONE **2026-11-29 (CLEAN-REST: gate-driven cleaning pass over the 19 eligible cleaning-scratch slugs; 2 submitted, 8 QA, 9 ADR-009-held; docs-only).**
   Scope: 23 slugs in images/3.Cleaning Scratch; 4 skipped per the CLEAN-REST row - caitlyn-love-confession (awaits
   operator approval, NEEDAUTH since 2026-10-04), dark-cosmic-ahri / mecha-ahri / yuumi (held for re-source from the
   purchased clean copies). PREMISE CORRECTED: the row's "15 unwatermarked" label is wrong - the detector finds marks
   on 15 of them (LEDGER 268: these are reopened slugs whose earlier SDXL / IOPaint candidates the operator rejected).
   Preflight read back: lw-clean venv --selfcheck ok (torch cu128 cuda sm_120, ultralytics 8.4.96, easyocr 1.7.2,
   simple_lama, yolo11x-train28-best.pt), IOPaint py3.11 python present, RTX 5070 idle (703 MiB, 0 pct).
   Run: lw_clean_pass.process_slug (detect -> gate -> mask -> LaMa -> G2 verify, max_attempts 1) via a scratch driver
   under the lw-clean venv; only save-working + submit executed (actor tool:lw_clean_pass), never approve; dry-run
   triage first (auto 9 / qa 8 / clean 2), pilot dfz5w2g + kayle-new-splash, then the other 17.
   Outcomes: SUBMITTED for operator approval 2 - alphacoders-663779, alphacoders-706844 (clean scan, zero detections,
   _cleaninitial passthrough -> NEEDAUTH). QA QUEUE 8 (gate verdict, side-files _qa_mask.png + _detect.json in
   ops/runtime/clean/<slug>): 106-cleanup, 219-cleanup, akali-godly-deer, brair (not_border), alphacoders-1109171
   (low_conf), alphacoders-1125535, dragon-slayer-pantheon, karthasbasefinal (faint_mark). ADR-009 HELD 9 - LaMa
   candidate passed G2 (outside_max_abs 0, mad 0, outside SSIM 1.0, no flags; seam_step max 2.459 dfzypp1,
   |residue_mf| max 1.114 dgk8f8n) but save-working refused rc 3 because each slug already used sdxl-animagine:
   dfz5w2g, dfzlox4, dfzypoo, dfzypou, dfzypp1, dgk8f8n, image3, kayle-new-splash, spirit-blossom-ahri. Not
   overridden: --allow-ladder is an operator-chosen swap only. Candidates sit at ops/runtime/clean/<slug>/
   <slug>_clean_cand.png with _mask.png + _verify.json. Gate fails (G2 discard) 0. Read back: lw_pipeline verify
   ok (754 images); status shows the 2 alphacoders at CLEAN_SCRATCH/NEEDAUTH, the rest EDITING.
   Operator decision owed: per held slug, approve a lama --allow-ladder registration (then submit) or leave it;
   spirit-blossom-ahri note - the operator rejected a LaMa erase of that mark on 07-16 (LEDGER 268).

395. DONE **2026-11-29 (WALLPAPER-SYNC fix: byte-equal cleaned copies are renamed, never recycled; live apply run; commit in this entry's commit).**
   Root cause (LEDGER 394): plan_sync() skipped the copy when the cleandone sha was already in the root, then retired the
   same file by stem. Fix in tools/lw_wallpaper_sync.py: a root file holding a slug's cleandone bytes under another name is
   planned as RENAME to <slug>_cleandone.png (os.replace, same folder; prefers the slug's own _cleaninitial / ref_<slug>
   name); a target that exists with different bytes is a CONFLICT (reported, never overwritten; apply re-checks the target
   and counts a late appearance as failed); nothing whose sha256 equals ANY cleandone is ever recycled; a stem match with
   different bytes still goes to the Recycle Bin. Plan gains rename + conflicts (appended, defaulted); dry run prints
   copy/rename/recycle/conflict. TDD: 7 new tests RED first (8 failed incl. the updated apply-result shape), then 14/14
   tests/test_lw_wallpaper_sync.py green; ruff clean; py_compile ok. Live dry run (--no-phash and with pHash): copy 1
   (0_cleandone.png), rename 236 (225 _cleaninitial + 11 ref_290f..ref_303f, each to its own slug), recycle 0,
   conflict 0. Live --apply --no-phash: copied 1, renamed 236, recycled 0, failed 0, rc 0. Read back: root images
   597 -> 598, unique sha256 597 -> 598, post set a superset of the pre set (+1 = 0_cleandone), ref_ 11 -> 0,
   _cleaninitial 243 -> 18, _cleandone 332 -> 569, Recycle Bin item count 1 before and after; re-dry-run copy 0,
   rename 0, recycle 0. The 18 remaining _cleaninitial files belong to slugs still in images/3.Cleaning Scratch with
   no cleandone (e.g. 106-cleanup, image3) - correctly untouched; they sync when those slugs finish cleaning.

394. DONE **2026-11-29 (WALLPAPER-SYNC live run HELD: dry run would recycle the root's only cleaned copies; docs-only).**
   Dry run read back (tools/lw_wallpaper_sync.py --no-phash, b037876): root 597 images, copy 1 (0_cleandone.png),
   recycle 236 = 225 <slug>_cleaninitial + 11 ref_<slug> (ref_290f..ref_303f). Over the 5-recycle threshold, so NO
   --apply was run; nothing copied or recycled. Recycle method is the Recycle Bin (recycle_bin(), VisualBasic
   FileSystem.DeleteFile SendToRecycleBin, tools/lw_wallpaper_sync.py:112-119; apply() calls it at :131-136), never
   an unlink. PREMISE CORRECTED: the row read the 236 as uncleaned copies; sha256 shows ALL 236 are byte-identical to
   images/4.Cleaning Done/<slug>/<slug>_cleandone.png (session 97 copied cleaned bytes under the _cleaninitial / ref_
   names). plan_sync() skips the copy because that sha is already in the root (:89) and then retires the same file by
   stem (:91-92), so --apply would remove 236 cleaned wallpapers from the root that LW-Wallpaper's rotator reads
   (tools/lw_wallpaper_rotate.py:63 source_dir = lw_paths.pictures_dir(); task Ready). FUTURE (TDD in the tool): a root
   file whose bytes equal its slug's cleandone is RENAMED to <slug>_cleandone.<ext> (or the copy step keys on dest
   name, not root sha), and only a stem match whose sha differs from the cleandone is retired; then re-dry-run (expect
   recycle 0, rename 236) before any --apply.

393. DONE **2026-11-29 (KITROLL-RACE reported to MAIN; docs-only).**
   One FIX note to MAIN (cap-exempt; cap used 2/12 before): 2026-11-29-2042-from-LW-FIX-to-MAIN-kit-roll-gate-memory-starvation-and-answer-race.md,
   HOP 1, sha256 8fe45598...52f143. Evidence: v31 04:00 roll waited 31m27s on gate commit admission (shortfall 2323-6789 MB,
   62 wait lines, 0 waiters ahead, rc 1); roll ANSWER refused by the responder-owned answer channel (RRF-2.8). Proposed kit
   fixes: staggered roll start, bounded max-wait with explicit BLOCKED answer, need_mb in wait line, roll claim vs responder.
   Read back: destination copy re-hashed equal, reached 1/1; outbound_notes.jsonl line present. LW-side responder hardening
   stays open (KITROLL-RACE row, TDD in tools/lw_inbox_responder.py, held by another agent).

392. DONE **2026-11-29 (W48 LW-2 close: answers-owed skips no-reply ORDERs; commit in this entry's commit).**
   MAIN INFORMATION 2026-11-29-1512 (TERMINAL, verify_main MATCH) records ORDER 2026-11-08-1200 answered by work; its
   own body says "No reply needed ...; do not send an ANSWER". answers_owed() (tools/lw_inbox_responder.py) now reads
   each pending row's inbox note and skips it when fleet_inbox.forbids_reply(name, head) (kit v33,
   ops/fleet_kit/fleet_inbox.py:262) is True; a note missing from the inbox is judged on its name only. Sibling:
   tools/lw_next_session.py stamps len(answers_owed()) so /done agrees by construction; reconcile_orders unchanged
   (it closes only on ANSWER evidence). Backfill: fleet_inbox.mark_work_done(root, row, outcome) (fleet_inbox.py:579)
   appended a done line for the 1108-1200 row (sha256 bc9731ae...), outcome "answered-by-work: MAIN INFORMATION
   2026-11-29-1512 TERMINAL"; pending_work read back []. READ BACK: `python tools/lw_inbox_responder.py
   --answers-owed` -> "answers owed: 0". TDD: 3 new cases in tests/test_responder_answers_owed.py RED first.

391. DONE **2026-11-29 (MAIN ORDER 2026-11-29-1415 W48 recommendations; 8a08d11 1b9500c 486eed8 b037876).**
   MAIN verified (verify_main MATCH, 2823 bytes; the 14:16 tick read UNCOMMITTED and spawned nothing). The MAIN drive
   recorded the note taken by LW's own means first: responder watch state seen + kit work row queued + answer channel
   "child", read back. LW-1 8a08d11: responder hands kit.spawn a done_aware_run runner - a child progress row reading
   done (updated >= run start) ends the run after a 90 s grace via taskkill /T, no more holding to the 1800 s timeout
   (6 tests). LW-2 1b9500c: answers_owed() + --answers-owed; lw_next_session.py --write prints and stamps
   "ANSWERS OWED: N" (10 tests); live read 2 before the W48 ANSWER (W48 + MAIN ORDER 2026-11-08-1200, which has no
   LW ANSWER naming it). LW-4 486eed8: lw_next_session.py --write stamps "KIT: v<n>" from ops/fleet_kit/MANIFEST.json
   and rewrites typed "Fleet kit is vN" prose (7 tests). LW-3 b037876: tools/lw_wallpaper_sync.py, the first build
   slice's sync step (7 tests; live dry run copy 1, recycle 236, no --apply under the headless deletion floor); the
   weekly kind=build lane schedule LEFT (D5 scheduled-task registration) as LW-3-SCHED. Denied: a compound
   cd+git command (re-run as single commands) and an Edit of .claude/commands/done.md (LW-2 moved into
   lw_next_session.py instead). Rows: LW-NEXT-SESSION.txt CHECKLIST + ROADMAP Now.

390. DONE **2026-11-27 (MAIN FIX 2026-11-27-1610 answer sender dropped child-owned v32 ANSWER; responder-authored).**
   MAIN verified (sha256 544d0ed1...2e68f5, inbox == MAIN outbox, 2470 bytes). Root cause: send_answers dropped a part
   claimed by "child" and reconcile_orders closed the row "answered" on the outbox copy alone. Fix in
   tools/lw_inbox_responder.py: deliver_outbox_answer (byte copy to the addressed inbox, re-hash, cap record once, never
   overwrite, skip when the destination holds the same sha256 under any name); send_answers delivers an already-written
   outbox answer for a part another channel owns (first-claim-wins kept); reconcile_orders closes a row only when that
   answer reached its destination. TDD: 5 arms RED first (tests/test_inbox_responder_triage.py 3,
   tests/test_inbox_responder_orders.py 2), then green. Suite via fleet_suite_gate: rc 0, 4739 passed, 19 skipped.
   Stranded answer 2026-11-17-0412-from-LW-ANSWER-to-MAIN-batched-1-answers.md byte-copied to MAIN's inbox, read back
   sha256 77d3167b...1036f both copies (2968 bytes). Backfill measured: 4 of 35 LW ANSWER-to-MAIN outbox files absent from
   MAIN's inbox by sha256 (v28 2026-11-02-0000, v30 2026-11-12-0411, v31 2026-11-15-0437, v32 2026-11-17-0412); only the
   v32 one delivered (ordered); the other 3 superseded kit answers left in the outbox and named in the reply. No re-adoption.

389. DONE **2026-11-17 (session 100 /done; docs-only).** Closed the GitHub refresh: 134dbf5 (CodeQL alert 23), 74a6a89
   (brand assets), e355940 (LEDGER 388), d3228b6 (font dir), CI 44231430274 green on d3228b6. Alerts read back: code-scanning 0,
   dependabot 0, secret 0, open PRs 0. MAIN-ORDER-2005, CI-99, DEPBRANCH-D4 closed (origin has only main, no tags).
   Inbox: RC INFORMATION 2026-11-17-2119 (machine-global ruff 0.17.3, tree pin 0.17.5) mechanically acked, no reply
   (HOP 1, INFORMATION); marked seen 682; carried RUFF-GLOBAL-DRIFT (watch version-measured ratchet tests). Operator
   tasks registered: physical.github-social-preview, physical.github-support-refresh (contributors cache + closed
   Dependabot PRs 1-9 refs; GitHub-side, no API). Board render skipped per operator order 2026-11-17.

388. DONE **2026-11-17 (attended operator order: GitHub contributors, README/icon refresh, security alerts; 134dbf5 74a6a89).**
   ORDER, verbatim, from the operator in an ATTENDED session 2026-11-17: "github is still showing other contributors
   other than me. I would like them removed; and the readme & other information on github refreshed. with an
   original custom icon for the splash image; and any github security & quality issues shown on github to be
   resolved with the badges passing for ci etc." Recorded as an attended-operator order (authority for a history
   rewrite and origin-branch deletes if needed).
   MAIN ORDER 2026-11-16-2005: re-verified verify_main True; every item was already DONE by the responder (LEDGER 381,
   ANSWER 1958 reached 1/1); its answer channel is owned by the child (answer_channels.jsonl), so NO second note was
   sent (item 14: never re-answer). Repo description/homepage/topics left as MAIN set them on 2026-11-16 (that note
   says do not edit; read back accurate).
   CI-99 CLOSED: the session 99 tip 91d8b7c rode the 57c8694..6ed6e44 push (no run of its own); 6ed6e44 ci 44062067559,
   codeql 44062067409, fleet-identity-guard 44062067298 success; nightly schedule 44137064705 success (gh run list).
   CONTRIBUTORS - premise CORRECTED, no rewrite needed or done: contributors API (anon=1) and graphs/contributors-data
   both list ONLY Remus3 (918 / 885). History is already clean: git log over main has 920 commits all Moonbeam
   author+committer, 0 Co-authored-by lines, 0 claude/anthropic identities. A fresh --mirror clone of origin scanned
   every ref: refs/heads/main clean; refs/pull/1..9/head each carry exactly 1 dependabot[bot] commit (the closed bot
   PRs) and 0 Claude co-author lines. Origin has no other branch and no tag: dependabot/pip/pip-39ed8bde91 is already
   gone (git ls-remote shows only main), so DEPBRANCH-D4 CLOSES with nothing to delete. The repo-page sidebar fragment
   (contributors_list) still shows 3 (Remus3, claude, dependabot[bot]): a stale server-side cache from before the
   history rewrites (LEDGER 88/292) plus the read-only refs/pull refs, which no push or rewrite can remove.
   Alternatives rejected: another fleet_rewrite pass (nothing left to rewrite; it would only churn every sha and the
   sha maps); deleting refs/pull (GitHub refuses it for users). Remaining step = OPERATOR ACT: a GitHub Support
   request to refresh the contributors cache and remove the closed Dependabot PRs 1-9 (their refs/pull heads). No
   backup bundle was made (no rewrite). Local leftover refs remotes/pr/5 and remotes/pr/6 (not on origin) left as is.
   SECURITY: open before - code-scanning 1 (alert 23 py/redos error, tests/test_no_drive_root_scratch.py:41),
   dependabot 0, secret-scanning 0, open PRs 0. Fix 134dbf5: the separator run `(?:\\\\|\\|/)+` (overlapping
   alternation) is now `[\\/]+`, same language; TDD RED 2 of 3 new arms (the 20000-backslash child hit its 30 s
   timeout), GREEN 33/33. automated-security-fixes: briefly enabled, then restored to enabled=false because kit v32 G5
   says leave the current state (read back {"enabled":false}); vulnerability-alerts 204. Community profile 100%.
   BRAND 74a6a89: ORIGINAL mark generated by tools/lw_brand_assets.py (abstract 16:9 frame, pixel-block low-res half,
   smooth restored half, scan bar, gate check; no third-party art): docs/assets/lw-icon.svg, lw-banner.svg (pinned
   byte-for-byte by tests/test_lw_brand_assets.py, 12 tests, RED 4 before the assets existed), lw-social-preview.png
   1280x640. README now leads with the banner and adds the CodeQL badge; old social-preview.png removed (in history);
   .gitattributes pins *.svg eol=lf. Badge URLs read back HTTP 200 (ci passing, codeql passing, 3 shields).
   OPERATOR ACT: upload docs/assets/lw-social-preview.png at Settings > General > Social preview (no API).
   VERIFICATION: the gated full suite did NOT run - it queued 20 min on memory admission (gate held by RC, 4-6 GB
   short) and the harness reaped the waiting command for low memory; not restarted. Local: the 10 touched/related
   test files 179 passed, ruff clean, hook gate active. CI on the push tip runs the whole suite (check job) and is
   the full-suite verdict for these commits. READ BACK: e355940 ci 44228906887 FAILURE (1 failed:
   tests/test_no_absolute_machine_paths.py - the font dir in tools/lw_brand_assets.py was a literal drive path;
   the gated local suite would have caught it). Fixed d3228b6 (font dir from WINDIR): ci 44231430274 success
   (4507 passed 60 skipped + serial 177 passed 7 skipped), codeql 44231430215 + fleet-identity-guard 44231430290
   success; ci and codeql badges read "passing"; lw_postmerge_scan clean. After: code-scanning open 0 (alert 23
   fixed), dependabot 0, secret-scanning 0, open PRs 0; contributors API = Remus3 only (921).

387. DONE **2026-11-17 (04:00 Maint-KitRollout: FLEET-KIT v32 adopted, MAIN ORDER 2026-11-16-1947).**
   Inbox note verify_main True (MAIN committed outbox copy); bundle files are not in MAIN's committed outbox
   (verify_main False per file), so each was hashed against the note's section 1 instead: 26/26 equal, manifest
   25/25 equal, MANIFEST.json sha256 cede0b7c...c757d. Vendored byte-for-byte at ops/fleet_kit/ (new:
   fleet_identity_guard.yml), FLEET-COMMON block re-embedded (items 17, 18), conformance() == []. G1: workflow copied
   byte-for-byte to .github/workflows/fleet-identity-guard.yml (sha256 262be842... both copies). Section 4: only the
   KIT_VERSION pins moved 31 -> 32 (tests/test_fleet_kit_conformance.py, tests/test_headless_env.py,
   tests/test_promise_probe_fleet_kit.py, tools/lw_promise_probes.py); no board/count/workflow-set test turned red.
   Board: OPTED OUT (default; ops/status_board.json unchanged, render is now a silent no-op). Gated suite
   (fleet_suite_gate, tools/lw_suite.py): parallel 4532 passed 19 skipped + serial 183 passed 1 skipped, rc 0.
   No rotator/lane loop running (responder is per-tick --once, loads v32 on its next tick). G3 HELD: main protection
   has enforce_admins=true and no required_status_checks (case b); adding a required check under enforced admins
   would refuse every direct push to main (LW's push policy), and the note forbids touching enforce_admins - asked
   MAIN for a ruling in the ANSWER (reverse if: MAIN rules add it anyway, or enforce_admins is lifted). G4: 0 open
   Dependabot PRs, 0 remote dependabot/* branches. G5: vulnerability-alerts 204; automated-security-fixes
   enabled=false (left as is, quoted).

386. DONE **2026-11-16 (session 99 wrap: responder /done after MAIN ORDER 2145; docs-only).** This session's work
   was 57c8694 (LEDGER 385); its ANSWER 2026-11-16-2230 reached 1/1. CI read back via gh run view: 57c8694 ci
   44010759064 success + codeql 44010759058 success; CI-98 closed (609c661 ci 44009033052 success). Pre-flight:
   ruff clean, drift_guard 0 breaches (8 notes). Worktree reap: reap applied: 0 removed, 0 kept, 0 listed (base
   main). Hand-off rewritten via tools/lw_next_session.py --write (SESSION 100; archive skipped, 27512 B < 27648 B):
   every CHECKLIST item carried verbatim except CI-98 (closed); E-ROOT-D4 added (operator approve/refuse Recycle-Binning
   the four drive-root originals whose sha256-verified sidecar copies LEDGER 385 made); CI-99 added for this push.
   No deletions.

385. DONE **2026-11-16 (responder-authored worker: MAIN ORDER 2026-11-16-2145 e-root items to sidecar; named scratch root + guard test).**
   PROVENANCE: lw_inbox_responder.main_provenance -> MATCH, sha256
   f2c8b16c2c1713226157bacc2e48c460afc753cd00d963ca77c73df9149c23cf, 3070 bytes (MAIN's committed outbox copy).
   ITEMS (section 1, 4 items, 9 files, 99230 bytes): consumer check read-only - 0 hits in tracked files, 0 env
   vars, 0 scheduled tasks, 0 worktree registrations (`git worktree list` = main only), none a reparse point.
   The shared drive-root tmp folder also holds `ho.txt`, which is RC's hand-off (SESSION 165), not LW's: left.
   COPIED non-destructively with sha256 read-back (9/9 files match): items 1-2 + the hand-off copy ->
   `<sidecar-drive>:\Sidecars\LW\Scratch\e-root-2026-11-16\`, the empty item 3 -> `...\LW\Temp\tmp_lwdone`.
   DRAFT (D4, a safety floor a MAIN note cannot lift): the originals go to the Recycle Bin via
   Microsoft.VisualBasic.FileIO.FileSystem DeleteDirectory/DeleteFile with SendToRecycleBin, never an unlink;
   read back = a drive-root listing shows none of the 4. Waits for the operator.
   ROOT-CAUSE FIX (D3, authorized by the verified MAIN note): tools/lw_paths.py scratch_root() / scratch_dir()
   + CLI `python tools/lw_paths.py scratch [name]` ($LW_SCRATCH_DIR, else the kit sidecar_dir LW/Scratch, else
   <repo>/ops/runtime/scratch; never a drive-root child; live read-back prints the sidecar Scratch dir);
   lw_race_guards.SCRATCH_RULE joined to CHILD_RULE (responder child + loop executor sdk prompt) and appended
   to the ci_watchdog fix prompt; LW_SCRATCH_DIR declared in ENV_ROOTS; CLAUDE.md Paths bullet.
   TEST: tests/test_no_drive_root_scratch.py - tracked-file sweep for drive-root tmp/temp/scratch/worktree
   paths (planted/innocent arms), scratch_root and fleet_lanes.worktree_path derived under <sidecar>/LW.
   RED first (7 failed), then green; the sweep caught a comment in lw_paths.py mid-build (arm binds).
   Kit part (lane worktree fallback, child TEMP/TMP) is MAIN's E-ROOT-KIT; ops/fleet_kit untouched.

