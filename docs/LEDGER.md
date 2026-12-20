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

428. DONE **2026-12-20 (lane landing: lane-land-integration fast-forwarded onto main at e700058).**
   - Landed: lane/pipeline-build-20261212 (0de7638, eye-check census, patch-equal to ab00b65) and
     lane/pipeline-build-20261219 (c9f999a, intake refusals on disk, patch-equal to bd269cb), plus de967eb with 3 defect
     fixes found in review (census check_failed row instead of abort; a run that checked nothing exits 1 and writes no
     report; hash-equal refusal names its slug in intake_refusals.jsonl), tests written first and seen red.
   - Not landed: lane/pipeline-build-20261205 (5028f24 band guard), superseded by 2c4fd32 (LEDGER 408).
   - Verifier ruled LAND: full suite 5066 passed, 21 skipped, 1 failed; the one failure
     (test_launch_loop_direct_launch.py::test_the_script_is_ascii_and_lf) was a CRLF working copy in the integration
     worktree only: e700058:ops/loop/launch_loop.ps1 sha256 7e0f677a...f917b equals fa84916's, 6531 bytes, no CR, ASCII.
   - Main fast-forwarded fa84916 -> e700058 (no new merge commit; via fleet_gitlock). Read back in the main checkout:
     test_launch_loop_direct_launch.py + test_lw_eye_census.py + test_lw_pipeline*.py 189 passed.
   - Lane branch refs and the lane-0 worktree kept. Reverse if: a landed commit is reverted on main.

427. DONE **2026-12-20 (MAIN ORDER 2026-12-19-2046 FLEET-KIT v39 cumulative adopted; nightly Maint-KitRollout run).**
   Note sha256 3090ccda8d446cc88be1cb61cd397ae78fdb30de3daa02372c2db46f3f47fe53 (13217 bytes), verify_main MATCH.
   Vendored 25 files + MANIFEST.json byte-for-byte from the bundle (9 changed); MANIFEST sha256 5ab033e6...9bd013
   equals section 1; all 25 re-hashed, 0 mismatches. conformance() == [] (KIT_VERSION 39); FLEET-COMMON.md unchanged.
   KIT_VERSION pins 38 -> 39 in tests/test_fleet_kit_conformance.py, tests/test_headless_env.py,
   tests/test_promise_probe_fleet_kit.py, tools/lw_promise_probes.py; hand-off KIT line v39. No other section 5 shape
   turned red. Section 7 LW: KIT-PUBLIC-GIT closed - tools/lw_inbox_responder.py _bundle_at_kit_commit now calls
   fleet_headless.verify_kit_commit(main_outbox, commit, hashes, kit_dir="fleet-kit") and keeps LW's own
   listed-hash check (bundle_verified on the v39 bundle read back True); GATE-FIFO-WATCH closed - v39 suite-gate
   diff re-read once (exclusive budget only). Gated suite (fleet_suite_gate --deadline 1797763500,
   tools/lw_suite.py -q): rc 0, 4842 passed 18 skipped (parallel) + 211 passed 2 skipped (serial). Restart: no
   rotator / lane loop process running; responder ticks load v39 fresh. Prior push CI (dc9cdab): ci success.
   ANSWER (HOP 2): moon_sync_outbox/2026-12-20-0430-from-LW-ANSWER-to-MAIN-kit-v39-adopted.md.

426. DONE **2026-12-19 (MAIN DRIVE s93: SOURCE-UPGRADES, purchased re-sources, reopen archive fix 69a60a9).**
   reopen --source unlinked the carried _initial unchecked (6 of 25 live slugs had no backup copy); it now archives
   those bytes to Image Backup first (TDD, tests/test_lw_pipeline_reopen.py). 25 SOURCE_UPGRADE copies (art match
   eyeballed on all 30) reopened cleaning-done -> first and first-passed; 3 purchased clean originals likewise
   (dark-cosmic-ahri, mecha-ahri, yuumi-dmax7wo), G1 PASS. 5 slugs already at needauth left for the operator.
   One concurrent operator approve raced a save-working (retry passed; PIPE-SCAN-RACE). Operator APPROVE_FIRST
   logged, presort pairs 1: W51-LW-1 done. Review pages 928. CI 321fe08 green (carries 69a60a9). Local suite under
   the GPU batch: parallel 4842 passed 18 skipped; serial pass hit a timeout in the identity-history test, which
   passed alone (26 passed 1 skipped).

425. DONE **2026-12-19 (session 105 inbox triage: 6 unread MAIN items, all already enacted and answered; no new work).**
   verify_main MATCH on the 4 notes; both kit bundles (v37, v38) verified at KIT-COMMIT (bundle_verified True).
   v37 FIX 2026-12-07-2300: enacted-already (9f8986d, LEDGER 421), ANSWER 2026-12-08-0420 reached MAIN 1/1.
   W50 ORDER 2026-12-13-1546: enacted-already (4849817, LEDGER 422; W50-LW-3 BLOCKED, W50-LW-1 done-condition open),
   ANSWER 2026-12-13-1650 reached 1/1. v38 ORDER 2026-12-13-1550: enacted-already (ac8fa5b, LEDGER 423; MANIFEST
   version 38 byte-identical to the bundle, conformance() == [] read back), ANSWER 2026-12-14-0500 reached 1/1.
   W51 ORDER 2026-12-19-1044: enacted-already (bacadaf, LEDGER 424; code read back at tools/lw_wallpaper_rotate.py:462,
   tools/lw_review_queue.py:33, tools/lw_next_session.py:329, tools/lw_inbox_responder.py:704 and :761), ANSWER
   2026-12-19-1059 reached 1/1. No re-answer sent (OutboundCap untouched). Open, unchanged: W51-LW-1 operator click,
   W51-LW-2 pre-sort of 901 (about 5 h), W51-LW-4 next kit order, W50-LW-1 next batch, W50-LW-3 blocked (ROADMAP).
   Inbox marked seen via lw_facts --mark-inbox-seen. Prior push CI (bacadaf): ci, codeql, fleet-identity-guard success.

424. DONE **2026-12-19 (MAIN ORDER 2026-12-19-1044 Fleet Insights W51, 5 items; responder-authored; commit in this entry's commit).**
   Note sha256 35e1e720a047b1d9770d924e34fce8748520288fc10d51039207db8aec22c115 (3495 bytes), MAIN provenance MATCH.
   W51-1: lw_wallpaper_rotate approve-current / reject-current hand the shown slug to lw_pipeline as the operator;
   refused unless the screen shows the exact needauth bytes, and for 5 s after a rotation; the desktop is not advanced,
   so a double click decides nothing. install-shortcuts wrote two desktop shortcuts (targets read back). No live
   decision was made: the click is the operator's. Sibling fix: lw_wallpaper_sync ranked no _firstdone, so an approved
   first pass would have fallen back to its _firstinitial on the desktop. W51-2: review pages of 50 under
   ops/loop/control/review_queue/; the first-pass batch end runs scan + pages, pre-sort, scan + pages. Read back: 19
   pages, 901 rows, 901 needauth files. Pre-sort record still the 217 slugs of 12-07 (ROADMAP W51-LW-2). W51-3:
   hand-off WAITING line counted from disk by --write and the kit closeout. W51-4: the responder closes a
   responder-run row left running as done or failed. W51-5: the child prompt states RUN_TIMEOUT_S and a stop point
   300 s before it. Tests: tests/test_w51_lw.py.

423. DONE **2026-12-14 (MAIN ORDER 2026-12-13-1550 FLEET-KIT v38 cumulative adopted; nightly Maint-KitRollout run).**
   Note sha256 9dde8b6c17704205a5f0a8351d4d7a5197f4d6d020d964a8986489c5ccf9abab (10358 bytes), verify_main MATCH.
   Vendored 25 files + MANIFEST.json byte-for-byte from the bundle; MANIFEST sha256 22a3f201...ca02f equals section 1;
   all 25 re-hashed, 0 mismatches. conformance() == [] (KIT_VERSION 38); FLEET-COMMON.md unchanged, no re-embed.
   KIT_VERSION pins 37 -> 38 in tests/test_fleet_kit_conformance.py, tests/test_headless_env.py,
   tests/test_promise_probe_fleet_kit.py, tools/lw_promise_probes.py; hand-off KIT line restamped v38. No section 4
   lanes/claims/suite-gate/archive shape turned red. Gated suite (fleet_suite_gate --deadline 1797245100,
   tools/lw_suite.py -q): exit 0, 4820 passed 18 skipped (parallel) + 211 passed 2 skipped (serial). Section 6: no
   LW item. Restart: no rotator / lane loop process running; the responder ticks load v38 fresh. Prior push CI
   (4849817): ci success. ANSWER (HOP 2, terminal): moon_sync_outbox/2026-12-14-0500-from-LW-ANSWER-to-MAIN-kit-v38-adopted.md.

422. DONE **2026-12-13 (MAIN ORDER 2026-12-13-1546 Fleet Insights W50, 4 items; responder-authored; commit in this entry's commit).**
   Note sha256 1f19abd5fec1de8e340811b86684f1dd5c7d00e4df8093d3fde1ba039dd53881 (2283 bytes), verify_main MATCH
   (re-hashed by the responder run). ROADMAP rows W50-LW-1..4 filed before work.
   W50-LW-1 BUILT: lw_first_pass main (non-dry batch) calls lw_next_session.record_batch -> ops/runtime/last_batch.json
   plus a generated `LAST BATCH: first-pass <ts> PASS n FAIL n HELD n FLAG n (...)` line under SESSION; --write
   re-stamps it so /done keeps it. Done-condition (next batch) still open.
   W50-LW-2 DONE: `python tools/lw_presort.py agreement` pairs each operator APPROVE_<stage>/REJECT at or after a
   presort record's generated time with that row's bucket, rewrites ops/runtime/presort/decisions.jsonl, prints the
   agreement count. Read back live: agree 0 of 0 called pairs; pairs 0 (no operator decision since 12-07).
   W50-LW-3 BLOCKED: the `kit-rollout v<n>` usage row is written by MAIN's rollout spawner via the vendored kit with
   the label fixed before the child runs (v37 row: note `kit-rollout v37`, no steps); LW cannot relabel it without a
   kit edit (item 11). Unblocks: a kit post-run note hook or MAIN's spawner appending adoption_steps.json's summary.
   W50-LW-4 DONE: lw_inbox_responder.spawn passes return_stderr=True; on rc not 0 the disposition (= run-log reason)
   carries output_tail() (last 300 chars of stderr, else result, ASCII one line) and child_progress().
   Tests: tests/test_w50_lw.py (9). Suite via fleet_suite_gate + tools/lw_suite.py -q: exit 0, 4808 passed 18 skipped
   (parallel) + 211 passed 2 skipped (serial). A raw `pytest tests -q` through the gate exited 1 first: pytest-timeout
   in the serial-only tests/test_no_identity_enters_history.py (LEDGER 420), not a W50 change.

421. DONE **2026-12-08 (MAIN FIX 2026-12-07-2300 FLEET-KIT v37 cumulative adopted; nightly Maint-KitRollout run; responder-authored).**
   Note sha256 2e976503c6d27c0be0b9f4355073b58271e1e92aa4ad2a222804b289aeff9824 (9838 bytes), verify_main MATCH
   (re-hashed by the responder run). Vendoring commit 9f8986d; MANIFEST sha256 4aaaef00...cc152d2 equals section 1;
   conformance() == []; KIT_VERSION pins 36 -> 37 in tests/test_fleet_kit_conformance.py:36,
   tests/test_headless_env.py:84, tests/test_promise_probe_fleet_kit.py:40, tools/lw_promise_probes.py. Gated suite on
   9f8986d: exit 0, 4799 passed 18 skipped (parallel) + 211 passed 2 skipped (serial). CI on 9f8986d: ci success.
   ANSWER (HOP 2, terminal): moon_sync_outbox/2026-12-08-0420-from-LW-ANSWER-to-MAIN-kit-v37-adopted.md.

420. DONE **2026-12-07 (SERIAL-IDENTITY: tests/test_no_identity_enters_history.py moves to the -n0 serial pass; commit in this entry's commit).**
   Root cause (LEDGER 411/419): the history-delta arm test_no_blob_new_since_the_baseline_carries_a_pinned_identity
   walks the object database (~55 s alone); beside the GPU first-pass batch under xdist it ran past 2.5 min, its
   worker died and the xdist controller froze with idle workers, so done_gate bind hung. FIX: file-level
   `pytestmark = pytest.mark.serial` (the repo convention, as test_lw_httpd.py / test_gpu_mutex_wiring.py) and the
   file added to SERIAL_FILES in tests/test_pytest_parallel_config.py. TDD: SERIAL_FILES first -> RED
   test_serial_set_carries_the_mark; mark added -> 9 passed. File alone -n0: 26 passed 1 skipped in 54.6 s;
   --collect-only -m serial now lists its 27 ids. ruff clean. The binding gate graded it under the full suite.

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

