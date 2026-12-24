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

444. DONE **2026-12-24 (FLEET-KIT v42 adopted, MAIN ORDER 2026-12-24-0113; commit in this entry's commit).**
   Order verified against MAIN's committed outbox copy; the 25 bundle files + MANIFEST.json match both the order's hash
   list and MAIN's KIT-COMMIT 31d45fa9. Vendored with tools/lw_kit_adopt.py from v40 (v41 was never delivered): 3 files
   changed (FLEET-COMMON.md, MANIFEST.json, fleet_headless.py), conformance() == []. The rules block in CLAUDE.md is MAIN's
   text again. That replaces LW's local edits of 2026-12-24 (heading, source paragraph, item 1; LEDGER 442), as the order's
   section 3 rules; the dropped text is in 2401d96. The "Machine use" section below the block is unchanged and keeps the
   operator's words on installs, apps, computer use and the GPU. KIT_VERSION pins 40 -> 42 in three tests and
   lw_promise_probes.py; hand-off KIT line v42. No test pinned the old wording. No rotator or lane loop runs here, so
   nothing was restarted. Suite counts are in the ANSWER to MAIN.

443. DONE **2026-12-24 (SKILLS-UPGRADE: commands trimmed, driver tools named, ROADMAP and Gemini docs corrected; the commit of this entry).**
   Follows 442. Commands: retired `LW-Continue`, `ship-batch` and `test-first-autopilot`. No test, script, scheduled task or
   config starts them; they repeated the hand-off file's own instructions and `headless-upgrade` section 3. Two doc mentions
   were changed. `test-driven-development` stays: since 442 it holds LW's own rules. `gemini-headless-upgrade` and
   `orchestrated-run` are manual-only (`disable-model-invocation: true`), so a session cannot start the held loop by itself.
   Evidence that the executor's `/name` prompt still works: one kit spawn (kind probe, sonnet, low) of a manual-only probe
   command returned its marker and its argument, rc 0. `headless-upgrade` stays callable, because the operator may ask for a
   run in words. The four stage commands with a driver tool now name it. Restored to `headless-upgrade`: the ban on --amend,
   --no-verify, force-push and `git add -A`, and the limit to public sites or the operator's machines, both dropped in 442.
   CAVEMAN: the terse chat style is the operator's choice of 2026-06-27; a search of the ledger, history, memory and MAIN's
   docs found no later statement that drops it, so the memory and the two command lines are back. The loop prompts lost
   their "product not yet defined" slots. ROADMAP.md: 43 closed or superseded rows and 14 finished sub-rows moved verbatim to
   docs/_archive/2026-12/ROADMAP_CLOSED_2026-12-24.md (line-for-line check in the move); stale states corrected in the rows
   that stay. Tools, RED first: `lw_facts` no longer says "product TBD"; `lw_checklist` asks for a board render only in an
   opted-in tree. The citation guard's corpus gained three live docs; its floors did not move. The command
   count floor in tests/test_fleet_kit_v10_wiring.py went from 20 to 19 for the three retired files. The loop's hold and both
   HALT files are untouched.

442. DONE **2026-12-24 (PROMPT-AUDIT: instruction files rewritten for the current models; the commits of this entry).**
   Operator grant, 2026-12-24, quoted: "frozen edit allowed". Applied to: the FLEET-COMMON block in CLAUDE.md (heading,
   source paragraph, item 1) and its pin (ops/fleet_kit/FLEET-COMMON.md, two hashes in MANIFEST.json; KIT_VERSION stays
   40). No kit code, hook, permission rule or settings file was edited. A later kit adoption overwrites the block, so the
   lasting copy is the "Machine use" section below it. Also on the operator's words the same day ("be less restrictive on
   computer/machine usage"; "operator does not wish to do anything manually... you do it."): the session installs,
   configures and runs things itself; the operator keeps image approvals, passwords, OAuth grants and physical acts.
   Rewritten: all 22 commands, the verifier agent, the LW rules, OPERATIONS, ARCHITECTURE, GEN_MODELS. Moved verbatim:
   ROADMAP "Recently shipped" and docs/AGENTS.md to docs/_archive/2026-12/.
   DECISIONS: (1) the 2 HALT files (ci_watchdog, weekly_hygiene) stay: an explicit operator hold, and nothing waits on
   them; (2) the /gemini-headless-upgrade name stays because ops/loop/executor.py sends it; (3) the sub-agent-first banner
   stays because the kit hook enforces it; loosening is requested from MAIN; (4) the loop stays held (operator word of
   2026-09-16). Premise checks: health.json has no producer, restart_trigger.txt no reader, G1 thresholds read from
   tools/lw_g1_gate.py, task states read back with Get-ScheduledTask.

441. DONE **2026-12-21 (BASH-TEST-FIX + session 107 wrap; 8deea55 and the commit of this entry).**
   tests/test_hook_interpreter_resolves.py launched bare `bash`; CreateProcess resolves that to the WSL launcher in
   System32 (cold start over the 60 s limit), so one full run on aa94850 was red (1 failed, 5012 passed) and the next
   green (5013 passed, 18 skipped + serial 209 passed, 4 skipped). The test now launches the path shutil.which returns;
   a missing or broken bash still fails. Test-only. OPEN: 2 hook commands in .claude/settings.json also call bare `bash`;
   whether the harness can resolve them to WSL is not checked. Kit v40 is LEDGER 435 (aa94850, ci 50798544554 success).
   The undelivered 0720 "BLOCKED" answer to MAIN is retired in ops/answers_superseded.json: the 0621 "adopted" answer
   replaced it. Answers owed reads 0.
   First /done suite on 275dbd2 was red: 5015 passed, 18 skipped, then the serial pass stopped in
   test_lw_usm_halo_probe.py. Its worker waited on the GPU lock the detail-repair pilot held and hit the 120 s limit; the
   leftover worker was ended by hand. Not a code regression; carried as GPU-TEST-LOCK. The suite was rerun with the GPU free.

440. DONE **2026-12-21 (cleaning run on 38 slugs: 1 saved, 37 held; residue, detail and source surveys; no repo change).**
   Clean run (LW scratch clean-run-s107, results.jsonl): 38 first attempts, 26 slugs retried with narrower masks; saved 1
   (k-da-firestarter-akali dn5k457, low confidence, now at clean needauth), 37 held for letters left or art redrawn.
   Credit inversion (scratch clean-method): tests recover most of the art but leave faint letters; stopped early, unproven.
   Residue sweep (scratch residue-sweep): 50 records; 21 images in 4.Cleaning Done with severity 2-3 marks are neither
   in the final driver's skip.json nor finished, so they must be excluded before its targets are rebuilt.
   Residue fix (scratch residue-fix, decisions.md): 14 jobs prepared, 14 refused, 1 keep, 11 logo or copyright images for
   the operator; nothing run. Detail census (scratch detail-census): 85 images, 91 defects (70 eye, 11 residue, 6 hand,
   4 face). Detail-repair pilot (14 regions, 3 methods, 102 renders) finished 08:53, not yet reviewed; ADR-014 stays Proposed.

439. DONE **2026-12-21 (FINAL-RUN finished; crops and re-sourced first passes; no repo change).**
   FINAL-RUN: 780 slugs, 761 submitted, 19 rejected on the ICC check (final-run.json; LW scratch final-run results.jsonl).
   After a57467c the 19 were re-run: 19 of 19 submitted (scratch icc-fix). alphacoders 1226073 final PASS. 6 slugs in
   5.Final Scratch have no needauth. First pass: 10 directed crops submitted; 30 re-sourced slugs run, 29 PASS and
   submitted, alphacoders 420408 FAIL (lap_ratio 0.989 against a floor of 1). Operator "yes redo is ok" was applied to 18
   of 20 slugs; 1226073 and astronaut-heimerdinger kept their current source. Nothing was approved by a tool.
   Live needauth counts at this entry: first 39, clean 1, final 781, last 0.

438. DONE **2026-12-21 (ICC profiles judged by measurement; a57467c).**
   The final pass searched the profile for the bytes "sRGB"; v4 profiles store the name as UTF-16, so 19 real sRGB images
   were rejected. The first pass had the opposite fault: the upscale dropped a wide-gamut profile and kept its numbers.
   tools/lw_color.py runs a colour lattice through the profile: within one level of sRGB nothing changes, otherwise the
   image is converted; untagged CMYK and unreadable profiles are refused. First pass, final pass and presort use it.
   Suite on a57467c rc 0. OPEN: dd8uqtp was made before the fix and is slightly muted (operator question in the hand-off).

437. DONE **2026-12-20/21 (pipeline and test fixes; bc7f30a be94612 5d2e0c9 735ae61 829213c 5a69e58 81f15ce).**
   bc7f30a PIPE-SCAN-RACE: a folder moved mid-scan no longer costs an approve its decision row; the 12 rows missing from
   2026-12-20 were backfilled in wallpaper_decisions.jsonl (12 lines added against the backup, others unchanged).
   be94612: an explicitly replaced source beats an older fetched fullview (15 slugs had re-upscaled the old art).
   735ae61: reject-shown putting a source back is not recorded as an operator source swap.
   5a69e58 STATE-TMP-COLLISION: tools/lw_atomic.py gives each write its own temp file and retries sharing violations.
   81f15ce: `reopen --to first --source` works on an unsubmitted slug already in 1.First Pass Scratch.
   5d2e0c9: the review-mode off test counts the whole deck cycle (it failed about 16 percent of shuffles).
   829213c PS1-LF: .ps1 files check out as LF; 3 of 4 tracked scripts are still CRLF on disk in the main checkout.
   CI: 5a69e58 ci 50740361980 success, 81f15ce ci 50743340316 success.

436. DONE **2026-12-20 (Dependabot PRs 14 and 15, path B; 38a0668 85ccd8f).**
   38a0668 codeql-action 4.39.6 -> 4.39.7 (GHSA-r4rr-x8p7-qv2x); 85ccd8f pytest-xdist 3.9.0 and ruff 0.17.8, win32
   colorama pin kept. Both PRs read back CLOSED; 85ccd8f ci 50728853171 success.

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

