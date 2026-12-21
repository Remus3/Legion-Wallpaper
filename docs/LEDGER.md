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

435. DONE **2026-12-21 (FLEET-KIT v40 adopted, MAIN ORDER 2026-12-20-1653; commit in this entry's commit).**
   Order verified against MAIN's committed outbox copy; the 25 bundle files + MANIFEST.json match both the order's
   hash list and MAIN's KIT-COMMIT 119adc64. Vendored with tools/lw_kit_adopt.py: 5 files changed (MANIFEST,
   fleet_checklist, fleet_claims, fleet_headless, fleet_identity), conformance() == []. FLEET-COMMON block, settings,
   hooks and workflows unchanged by the order. KIT_VERSION pins 39 -> 40 in three tests and lw_promise_probes.py; no
   other section 5 test shape in this tree. Two earlier attempts the same night (Maint-KitRollout, then the inbox
   responder) ended BLOCKED on the suite gate queue with no commit; the second left the vendored files uncommitted in
   the main checkout and a waiter still queued, although its ANSWER said the waiter was stopped, and the responder
   recorded the order as done. The suite ran on this commit after it was made; its counts are in the ANSWER to MAIN.

434. DONE **2026-12-20 (session 106 wrap: CI-106, DEPENDABOT-12-13, LANE-LAND, review tooling, queues cleared, clean-stage incident; docs-only).**
   CI-106: c7095ee green; 315fc62 ci 50696801606 + codeql 50696801678 + identity 50696801726 success (gh run list
   read back at /done). DEPENDABOT-12-13 via path B: 30ef368 (codeql-action 4.39.6), fa84916 (ruff 0.17.7, win32
   colorama pin kept); PRs 12/13 closed; machine-wide ruff still 0.17.3. New Dependabot PRs 14 (github-actions group)
   and 15 (pip group) opened 2026-12-20 - carried. LANE-LAND (LEDGER 428): 20261212 (lw_eye_census) + 20261219
   (intake refusals log) landed with 3 defect fixes (de967eb), main ff to e700058; 20261205 NOT landed (superseded by
   2c4fd32; branch kept); 20261212/20261219 refs prunable only with -D (20261219 checked out in lane-0) - recorded,
   not deleted. Review tooling LEDGER 429-433. Operator decisions: first-pass and clean queues cleared (black screen
   reached); undos Leona, Ahri (re-rejected by the operator), K/DA Ahri bodysuit (to cleaning, watermark); Xayah final
   rejected back to 5.Final Scratch; 38+1 first-pass rejects re-queued (unreject_list.txt in the LW scratch root);
   akali-sfw left rejected; dmy4kn1 re-cropped top-anchored, G1 PASS, operator decided. Operator rule: watermark at
   first pass = approve (cleaning removes it); reject at first pass only for upscale/crop problems.
   Cleaning run (progress cleaning-run.json read back): 822 processed, 740 nothing found + 15 inpainted to
   _cleanneedauth, 64 to the manual queue (31 centre overlay), 0 failed, 3436 s; NVIDIA driver 621.47 with CUDA.
   INCIDENT: the cleaning run moved _cleanneedauth images into rotation during all-stage review and the operator
   approved 30 by mistake; all 30 undone, plus 2 unlogged restored via reopen. Rule: never run a stage-moving pipeline
   job while the operator is clicking; review stage by stage. PIPE-SCAN-RACE hit again: 12 FileNotFoundError approves
   with no decision-log row (open defect: log the decision even when the scan crashes).
   In flight at /done: final pass on clean-approved slugs (driver final_driver.py, detached pythonw, progress
   final-run.json 75/803 at 18:38 local). Worktree reap: 2 removed, 1 kept (lane-0). Empty
   Worktree/review-stages folder removed (rmdir, empty). Full local suite was blocked repeatedly this session by
   another tree's exclusive suite overrun.

433. DONE **2026-12-20 (desktop approve/reject check: shortcuts work, repeats are the next stage; end-of-stage popup fixed; right-click Approve/Reject retired; commit in this entry's commit).**
   ASK (operator): "are the approve and reject shortcuts on the desktop working? I've seen repeated images that I just
   approved, and the right-click context menu for approve or reject isn't needed".
   READ (clean stage, 17:23-17:45 local): 305 clicks, all approve / kind=waiting / action=approve, 0 rejects, 0 none,
   0 refused, 0 errors; click to applied median 0.009 s, click to next picture median 1 s (log 1 s resolution), max 2 s;
   312 review picks, 312 distinct, 0 slug+stage shown again after its approval, 0 slugs decided twice, every row's
   slug = the picture on screen. Repeats: 310 of 312 shown clean candidates are byte-identical to the first-pass image
   approved earlier today (same picture, next stage), 2 differ (0.25 / 0.81 pct of pixels). The only same-stage repeat
   today: 16:14 local, end of the first-pass queue before 5e43e9b (3 no-op clicks on the last picture).
   FIX (tools/lw_wallpaper_rotate.py drain_queue): approving the last picture of a stage set the black screen but
   returned "decision recorded, advance failed" (popup); decision-only mode now treats (0, no pick) as stage done.
   MENU: LWApproveWallpaper / LWRejectWallpaper dropped from MENU; RETIRED_MENU keys are deleted by install and
   uninstall and are drift for --check. Desktop .lnk shortcuts unchanged (approve-current / reject-current).
   TESTS: tests/test_lw_wallpaper_review_mode.py::test_approving_the_last_picture_of_the_stage_goes_black_without_a_popup,
   tests/test_lw_shortcut_advance.py::test_install_removes_the_retired_approve_reject_menu_keys (+2 updated).
   No approval lost, none re-applied; no image decided by this work.

432. DONE **2026-12-20 (decision-only wallpaper mode works one stage at a time; commit in this entry's commit).**
   ORDER (operator): "in the future we do it by stages; reorient the image to pre-cleaning for this set of images;
   and when we run out, to a black screen or something noticeable, we can do the cleaning audit".
   CODE (tools/lw_wallpaper_rotate.py): `review-mode on [--stage first|clean|final|last]` (default: the stored
   stage, first the first time), `review-mode next-stage` (first -> clean -> final -> last -> first) and a
   right-click "Decision-only: next stage" entry; the mode label reads "Decision-only: first-pass (N left)" and is
   refreshed after every tick / Next / mode change. Tick, Next, the advance after a click and Previous show only
   that stage's waiting pictures. An empty stage sets a solid black PNG at the screen size (GetSystemMetrics,
   DPI-aware; fallback 2560x1440) written to ops/runtime/wallpaper_stage_done_<w>x<h>.png (untracked, never in
   the rotation folder); it stays until the stage changes, a picture of that stage arrives (then resumes) or the
   mode goes off. Approve / Reject on the black screen do nothing and pop nothing. Every mode change ticks at once,
   so an empty stage goes black immediately and off returns to the deck. The empty-queue popup is gone (the
   black screen is the signal); `status` names the stage, its count and "stage done: black screen".
   TESTS: tests/test_lw_wallpaper_review_mode.py rewritten RED first (15 errors: no screen_size), then green;
   test_lw_shortcut_advance menu labels gain the next-stage entry.
431. DONE **2026-12-20 (reject-shown --dry-run no longer refuses "milestone not preserved"; commit in this entry's commit).**
   ROOT CAUSE: cmd_reject_shown archives each unpreserved stale milestone into 9.Image Backup, then calls
   cmd_reopen, whose guard re-reads the backup from disk. In a dry run Ops.safe_copy only plans the copy, so the
   guard found nothing and refused. FIX: cmd_reopen takes `planned` (hashes the caller archived or plans to) and
   counts them as preserved; reject-shown passes its `kept` set. Sibling check: reject-shown is the only caller
   that archives before reopen. RED first: tests/test_lw_pipeline_reopen.py::
   test_reject_shown_dry_run_plans_the_backup_it_would_make (failed with the refusal), then green.
430. DONE **2026-12-20 (decision-only wallpaper mode + Leona approval undone; commit in this entry's commit).**
   UNDO (operator "undo last approval ; leona"): newest Leona approve = leona-by-stellastria-dm0rd6j-fullview,
   APPROVE_FIRST 2026-12-20T21:30:00Z (decision-log row; no other Leona approve near it). `lw_wallpaper_rotate.py
   undo <slug>` rc 0. READ BACK: 1.First Pass Scratch/<slug>/ holds _firstneedauth.png sha 4087237f..., _firstinitial
   sha 0cef08be..., manifest sha cbc6997b... (= the pre-approve "before" hashes), last transition SUBMIT; no
   2.First Pass Done folder. Not rejected; live wallpaper untouched by the undo.
   REVIEW MODE (operator "temporarily ; i would like to only be shown the backgrounds needing a decision"):
   `review-mode on|off|toggle|status` + right-click "Decision-only wallpapers: on/off" (label rewritten on
   toggle). State: ops/runtime/wallpaper_review_mode.json (atomic). On: tick / Next / advance-after-click pick
   only folders whose best picture is the stage needauth (classify_shown's "waiting" rule), stages last, final,
   clean, first, presort-recommended first, a missing rotation copy copied in (never overwritten, nothing
   deleted), a rotation copy with other bytes skipped; no repeat until all shown; Previous skips what no longer
   waits; empty queue leaves the picture and notices once. Off: deck untouched. Tests first:
   tests/test_lw_wallpaper_review_mode.py (8). Went live: install-menu, --check ok, mode ON, Next showed
   105-cleanup_finalneedauth.png. Waiting at turn-on: last 0, final 44, clean 1, first 560.
429. DONE **2026-12-20 (desktop approve / reject: click-captured, queued, silent, undoable; right-click Approve / Reject / Previous / Next; commit in this entry's commit).**
   Orders (operator, via coordinator, in sequence): advance after a decision; approve on a non-waiting picture only
   advances; reject on one moves it appropriately; no confirmation popup; a held never-processed First Pass source
   (dmy4kn1, aspect_crop_heavy) must leave the rotation when rejected; right-click Next / Previous; then, SUPERSEDING
   the 5 s refusal: no wait timer, the click decides what was ON SCREEN at the click (path + sha256), clicks queue in
   order, one advance at the end past every decided picture, every decision undoable, Approve / Reject in the menu.
   Live census (read only, 1486 root files): 903 needauth waiting (837 first, 3 clean, 63 final); 31 _firstinitial
   (14 never processed and held aspect_crop_heavy like dmy4kn1, 14 with unsubmitted workings, 3 after a reject);
   21 _firstdone; 17 _cleaninitial (9 lack a _firstinitial in the folder, only the backup original); 478 _cleandone
   (447 byte-identical pass-throughs); 3 _finaldone; 0 _lastdone; 1 operator file; 0 stale copies.
   Reject on a non-waiting picture (new `lw_pipeline reject-shown`): _<stage>done goes back to that stage's scratch
   (reopen; _lastdone uses the T7r demotion); _<stage>initial is the previous stage's output, so that stage;
   _firstinitial is the source itself and stays where it is. The REJECT transition carries params.hold:
   lw_wallpaper_sync leaves the slug out and retires its root copies until a later SUBMIT, and the exact rejected
   bytes stay out after that. Before a reopen every file it would drop is archived into 9.Image Backup under a `.N`
   name, which closes the "reopen refuses, no backup" case (20 of 21 _firstdone); a missing target _initial is
   restored from the backup by its manifest hash, else it refuses unchanged. A stale copy or the operator's own file
   is renamed into `_rejected\` under the wallpaper folder; a stale copy never decides the version that replaced it.
   Alternatives rejected: reopen with no archive (refuses for 20 of 21 _firstdone); Recycle Bin for root files
   (purgeable, the bytes may exist nowhere else); demoting a pass-through _cleandone to first (cleaning's verdict was
   the work rejected); holding every waiting-reject's fallback (not asked: only rejected ones are held).
   Queue: a click captures the screen and appends one row to ops/runtime/wallpaper_click_queue.jsonl, then takes the
   rotation lock (an OS handle lock beside the deck state, 60 s) and works every queued row in order; a click that
   cannot get the lock leaves its row for the next click or tick. Captured bytes must still match the pipeline file
   when worked, else that click fails (box). Undo: before any pipeline change every file of the slug (stage folder
   and backup) is hard-linked into images/_undo/<stamp>-<slug>/before; the decision row in
   ops/runtime/wallpaper_decisions.jsonl carries the file hashes before and after; `undo <slug|last>` refuses unless
   the slug is still exactly the "after" set, moves the after-state into the store (no delete) and moves the
   "before" folders back, then logs UNDO to PIPELINE_LOG. A set-aside is undone by renaming it back.
   Previous / Next: the deck state keeps the last 100 applied pictures ([name, size]) and a walk-back offset;
   Previous steps back, Next walks forward first, then resumes the deck; an entry whose file is gone or whose size
   changed is skipped; at the start Previous does nothing, silently. Menu: HKCU\Software\Classes\
   DesktopBackground\Shell\LWApproveWallpaper / LWRejectWallpaper / LWPreviousWallpaper / LWNextWallpaper, each a
   quoted pythonw command (no console), icons from imageres.dll; `install-menu [--check | --uninstall]`.
   Old behaviours that changed: the 5 s "just changed" refusal is gone; a click no longer reads the deck's
   last_shown to know what was clicked (it reads the screen and hashes it); approve/reject success opens no box;
   a decision no longer leaves the picture up; last_tick_utc is stamped to the millisecond; a scheduled tick first
   works any queued clicks. .lnk files: no change needed (same target and arguments, read back both).
   Tests: tests/test_lw_shortcut_advance.py (61: A, B, every C route with undo, held First Pass source, queue order,
   rotation race, double click, captured-differs, mismatch, E faults, Previous/Next, fake-hive menu, popups) RED
   first; 7 mutants killed (capture from deck state, no avoid, undo check off, no mismatch check, queue reversed,
   popup on success, history size check off), restored byte-exact; tests/test_w51_lw.py updated.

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

