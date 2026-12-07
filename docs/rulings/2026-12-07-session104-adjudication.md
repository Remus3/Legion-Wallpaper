# Session 104 adjudication - pending operator calls (2026-12-07)

Adjudicator: distinct adjudicator agent (FLEET-COMMON item 1). Operator away; standing order:
self-adjudicate and proceed. Sources read: CLAUDE.md, LW-NEXT-SESSION.txt (SESSION 104),
ADR-002, ADR-008, ADR-009, ROADMAP autonomy-phases-bc and clean-566-disposition, LEDGER 385,
393-404, tools/lw_pipeline.py (assert_approval_allowed, --allow-ladder, --actor).

Boundaries applied (operator autonomy does not lift them): the Settled entries in CLAUDE.md
stand unless their reverse condition is met; ADR-008 (an anat_ flag blocks any non-operator
approval); image quality approvals are the operator's aesthetic call - no ADR permits a
non-operator approval today (ADR-002 autonomy ladder is at Phase A shadow; promotion needs
>= 50 operator-reviewed images, ROADMAP autonomy-phases-bc "never skip the ladder"); the
2026-08-22 `tool:auto-approve` disposition was a one-time operator call, not a standing grant;
D1 / D2 / D4 floors stand.

## R1. ADR-009 ladder: --allow-ladder on the 9 held LaMa candidates (CLEAN-REST, OPERATOR-CALLS 1)

Slugs: dfz5w2g, dfzlox4, dfzypoo, dfzypou, dfzypp1, dgk8f8n, image3, kayle-new-splash,
spirit-blossom-ahri.

- DECISION: NO --allow-ladder from any non-operator actor. Do not register the candidates as
  workings. Instead stage them view-only: the executor adds a "ladder candidates" section to
  ops/loop/control/review_queue.md listing, per slug, the current sdxl working, the LaMa
  candidate path (ops/runtime/clean/<slug>/<slug>_clean_cand.png), its _verify.json numbers,
  and the exact two operator commands (save-working --tool <lama tool> --allow-ladder, then
  submit). The operator's one decision per slug then costs one line.
- ALTERNATIVES: (a) pass --allow-ladder now and submit all 9 to NEEDAUTH (the operator still
  approves) - rejected: ADR-009 makes the engine choice an operator act asked once per engine,
  and the operator's recorded per-engine verdicts include "swap LaMa erase -> SDXL" and a
  direct LaMa reject on spirit-blossom-ahri (07-16, LEDGER 268); a non-operator
  --allow-ladder would reverse an operator verdict. (b) Leave the candidates unlisted -
  rejected: wastes the already-spent GPU pass and leaves the operator no cheap path.
- WHY: ADR-009 is Settled; its reverse condition (a measured-improvement gate that does not
  select for edit area) is NOT met - G2 proves outside-mask identity, not improvement.
- REVERSE IF: the operator names slugs (or the whole set) for --allow-ladder, or an ADR lands
  a measured-improvement gate per the ADR-009 reverse condition.

## R2. E-ROOT-D4: Recycle-Bin the 4 E: drive-root originals

Items: drive-root folder tmp_kr (7 files), drive-root folder lwkit_tmp (1 file), drive-root folder tmp_lwdone (empty), ho97.txt in the drive-root tmp folder
(that file only).

- CONSUMER CHECK (re-run by this adjudicator 2026-12-07, read-only): sha256 of all 9 originals
  re-hashed against <sidecar-drive>:\Sidecars\LW\Scratch\e-root-2026-11-16 - 9/9 MATCH;
  tmp_lwdone empty, its copy dir exists at ...\LW\Temp\tmp_lwdone; `git grep` hits only
  tests/test_no_drive_root_scratch.py, where the names are negative-fixture string literals
  for the guard (not a consumer); 0 environment variables; 0 scheduled tasks naming them;
  `git worktree list` = the repo plus lane-0 under Sidecars (neither under these paths);
  drive-root folder tmp_kr is not a reparse point.
- DECISION: PROCEED. Recycle Bin is recoverable and every byte has a verified second copy,
  so the D4 concern (irreplaceable loss) does not arise. Method exactly as LEDGER 385:
  Microsoft.VisualBasic.FileIO.FileSystem DeleteDirectory / DeleteFile with
  UIOption.OnlyErrorDialogs and RecycleOption.SendToRecycleBin - never an unlink. Executor
  re-hashes the 9 files immediately before (abort on any DIFF), sends the 4 items, then reads
  back a drive-root listing (and the drive-root tmp folder) showing none of the 4. Leave the drive-root tmp folder itself and
  main_inbox.txt in it (not LW's) untouched.
- ALTERNATIVES: (a) keep holding for the operator - rejected: a recoverable, fully copied
  delete is exactly the class item 1 says to decide now; (b) direct unlink - rejected (item 9).
- REVERSE IF: the pre-delete re-hash shows any DIFF, a new consumer appears, or the operator
  restores the items from the Recycle Bin.

## R3. Approval queues: 148 first-pass, 65 final, 3 cleaning submissions (OPERATOR-CALLS 3, FIRSTPASS-QUEUE, FINAL-PASS, W49-QUEUE)

- DECISION: NO approve or reject by any non-operator actor. Authorized instead: a Phase A
  SHADOW pre-sort. The executor builds (TDD) an independent automated multi-reviewer pre-sort
  that writes, for every waiting slug, a recommendation in {recommended, needs-eye, flagged}
  into a new top section of ops/loop/control/review_queue.md and a machine record
  ops/runtime/presort/<date>.json. Reviewers: (1) re-run the stage's deterministic gates
  (G1, plus G2 for final) on the submitted file and require the recorded verdict to
  reproduce; (2) any existing vision-reviewer FLAG (ADR-008, FLAG-only); (3) format
  conformance (2560x1440 RGB for final). "recommended" requires all reviewers PASS and no
  flag; any anat_ flag forces "flagged". The pre-sort never calls approve / reject / submit
  (pinned by a test, as lw_final_pass does), and every operator decision is later scored
  against its shadow recommendation - that is the Phase A calibration data the ADR-002
  ladder needs.
- ALTERNATIVES: (a) auto-approve the gate-clean subset as `tool:auto-approve` - rejected: no
  ADR permits it at Phase A and the 2026-08-22 precedent was a one-time operator call;
  (b) do nothing until the operator sits - rejected: the pre-sort cuts the sitting cost
  and starts the shadow record.
- WHY: approvals are the operator's aesthetic call; the pre-sort changes queue order and
  evidence only.
- REVERSE IF: the operator approves directly (the queue simply shrinks), or the ADR-002
  ladder reaches Phase B (>= 50 operator-reviewed shadow images, >= 95 pct agreement, zero
  false approves) via a new ADR.
- W49-QUEUE stays open: its done condition (< 100 waiting) is the operator's sitting.
- FIRSTPASS-QUEUE: the ~/Pictures copy removal on promotion stays as written (fires per slug
  only after an operator approve).

## R4. 281-cleanup final gate-fail (FINAL-PASS)

- DECISION: no accept-as-is (that is an aesthetic approval - operator only). Treat the fail
  as a tool defect, as 109-cleanup was in f218afa: the executor fixes lw_final_pass TDD so
  that when the dithered region would leave band_delta > 0 it falls back to the input pixels
  for that region (deband skipped there, recorded in the manifest), then re-runs 281-cleanup
  once and submits to _finalneedauth only on a full G1 + G2 PASS. _finalworking_01 is kept.
  G1's FAIL is never clamped or waived.
- ALTERNATIVES: (a) leave it waiting for the operator - rejected: the cause is a measured tool
  edge (26 px mask, flat-step-flat runs), not a judgement; (b) re-run with another dither seed
  - rejected: seed-shopping a gate is selection, not a fix.
- REVERSE IF: the operator rejects the approach or accepts the cleandone as-is.

## R5. Cleaning submissions alphacoders-663779, alphacoders-706844, caitlyn-love-confession

- DECISION: covered by R3 - into the pre-sort, operator approves. No non-operator approve.
- REVERSE IF: as R3.

## R6. PUBPATH-D1

- DECISION: stays HELD. D1 (history rewrite) is a floor; MAIN PUBREPO ruled no rewrite
  (LEDGER 324/378). Nothing in this session changes it.
- REVERSE IF: a new MAIN ORDER via fleet_rewrite.py, or the operator orders the purge.

## R7. OPERATOR-CALLS bookkeeping

- DECISION: items 1 and 2 are answered by R1 and R2; item 3 is answered "operator-only, shadow
  pre-sort staged" by R3/R4/R5. The executor writes ops/runtime/s101-operator-calls.ok naming
  this file, and carries the approval sitting itself (W49-QUEUE, FIRSTPASS-QUEUE, FINAL-PASS)
  forward as operator-only rows.
- REVERSE IF: the operator answers any item differently; the operator's word replaces the
  ruling for that item.
