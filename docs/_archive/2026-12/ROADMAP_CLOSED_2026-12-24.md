# ROADMAP closed rows - moved verbatim from ROADMAP.md 2026-12-24

Finished, closed or superseded rows of `## Now` and `## Open items`. Text is unchanged; states and
counts in it are as of the date each row was written. Why the rows without a DONE mark moved
(checked 2026-12-24):

- `148 first-pass submissions`: the queue was cleared on 2026-12-20 (LEDGER 434); the live count is the hand-off's WAITING line.
- `LW-3-SCHED`: build rows ran 2026-12-12 and 2026-12-19 and both branches landed (LEDGER 428).
- `LW-InboxResponder ARMED ... DISABLED`: the task is enabled again (`docs/OPERATIONS.md`).
- `STALE PROSE`: `docs/OPERATIONS.md` was corrected in bfc2184; `WAKEUP_NOTES.md` is a dated record.
- `TWO joint six-tree re-pin rounds`: the four carriers named in it (LW, RC, RSC, SS) now hold identical `slots.py` and
  `winmutex.py` bytes. CS, which was not a carrier, holds a different `winmutex.py`.
- `slots-hold-leaks-an-unreapable-lane`: its close condition, RSC landing the bytes, is met.
- `batch20-first-pass`: the three held slugs are in `4.Cleaning Done`.

## Rows

- **W51-LW-1 - DONE 2026-12-19 (MAIN ORDER W51).** Operator APPROVE_FIRST line in PIPELINE_LOG.md
  (2026-12-20T02:34Z) and `lw_presort agreement` shows 1 pair.

- **W51-LW-3 - DONE 2026-12-19 (MAIN ORDER W51).** The hand-off WAITING line is counted from disk by
  `lw_next_session.py --write` and by the kit adoption closeout.

- **W51-LW-5 - DONE 2026-12-19 (MAIN ORDER W51).** The responder child's prompt states RUN_TIMEOUT_S and a
  stop-and-commit point 5 minutes before it.

- **W50-LW-2 - DONE 2026-12-13 (MAIN ORDER W50; LEDGER 422).** Log the operator's approve/reject beside
  the shadow pre-sort verdict and print the agreement count: `python tools/lw_presort.py
  agreement` (pairs log ops/runtime/presort/decisions.jsonl). Done when the command prints the
  agreement count over logged pairs. Read back 2026-12-13: prints agree 0 of 0 called pairs, pairs 0
  (no operator decision since the 12-07 record; W49-QUEUE sitting not yet held).

- **W50-LW-4 - DONE 2026-12-13 (MAIN ORDER W50; LEDGER 422).** lw_inbox_responder logs the child's output
  tail and the last progress step when rc is not 0. Done when a test with a failing stub child
  shows both in the log.

- **FINAL-DEGRADED - DONE 2026-11-29 (fb50c6f f218afa; LEDGER 397/398).** Degraded final pass (deband +
  exact 2560x1440 conform, face_repair=skipped, adjudicate-finalpass decision B) over the 66 cleaning-done slugs: 65 at
  _finalneedauth awaiting operator approve/reject; 281-cleanup gate-fail (G1 band_delta +1.99e-06), not submitted.
  Face/eye repair follows as FACE-BRINGUP (High priority).

- **Wallpaper folder rebuilt from cleaning-done - DONE 2026-11-16 (session 97, no repo
  code change; LEDGER 383).** <account>\Pictures root: 597 images, 0 subfolders, 0 sha256 /
  0 pHash duplicates; 327 cleandone added, 431 uncleaned/held copies Recycle-Binned.

- **WALLPAPER-SYNC - DONE 2026-11-29 (b037876 4b9adc2; LEDGER 394/395).**
  `tools/lw_wallpaper_sync.py` (dry run default, `--apply` acts): copies missing
  `<slug>_cleandone.png` into the Pictures root, Recycle-Bins that slug's uncleaned copies,
  dedupes by sha256 plus pHash; byte-equal cleaned copies are renamed, never recycled
  (4b9adc2). Live apply run done. 18 `_cleaninitial` files remain for slugs still in
  cleaning scratch; they sync when those slugs clean.

- **LW-3-SCHED - REGISTERED, AWAITING FIRST FIRE (2026-11-29, MAIN ORDER W48 LW-3).** Give
  the image pipeline one kind=build slice a week (lane schedule). `tools/lw_build_lane.py`
  (tests/test_lw_build_lane.py) registered `LW-PipelineBuild` (weekly Sat 03:37, hidden,
  pythonw; kit lane `pipeline-build` + one fleet_headless spawn, kind=build, note
  `pipeline-build-slice`, local branch only, never pushes). Read back: Ready, Next Run
  2026-12-05 03:37. Done when a `kind: build` / `pipeline-build-slice` row lands in
  ops/loop/control/headless_usage.jsonl; then review and land the `lane/pipeline-build-*`
  branch in an attended session. LANDED 2026-12-20: 20261212 + 20261219 (e700058, LEDGER 428);
  20261205 superseded by 2c4fd32. The first slice's content (the sync step) is b037876.

- **ANSWERS-OWED - CLOSED 2026-11-29 (275487e, LEDGER 392).** `python
  tools/lw_inbox_responder.py --answers-owed` reads 0: no-reply ORDERs (MAIN ORDER
  2026-11-08-1200 was TERMINAL) are no longer counted as owed.

- **DA logo veil from purchased clean pairs - DONE 2026-11-15 (149ce0d a2eb6c3 8aa837f
  b85fcc9 10b0f48 182758c 784e120 5c67b81; LEDGER 370-377).** Pair-derived veil matte
  (alpha ~0.14) replaced the pooled estimate; passes 2-5 over the 55 DA-veil slugs.
  Operator passed it: 70 slugs approved as operator in c14f1fc (LEDGER 379), incl. the
  4 alphacoders aspect holds. No manual IOPaint will be done by hand (operator).

- **Final pass on the ~70 newly approved cleaning slugs - DONE degraded 2026-11-29
  (see FINAL-DEGRADED above, LEDGER 397/398).** Face/eye repair waits on FACE-BRINGUP.

- **Session 93 maintenance - DONE 2026-11-05 (93189fe, b7ce5df; LEDGER 365/366).**
  Dependabot PR 7 re-applied path B (pytest 9.2.0, ruff 0.17.3); headless child PATH
  sanitizer + launch_loop direct launch (PY-ON-PATH root cause: Python Manager App
  Paths); misaddressed-note SKIP in the inbox responder (SS-MAIL); kit seen ledger
  baselined (KIT-SCAN-STALE).

- **148 first-pass submissions await the operator - OPEN, blocked on the
  operator only (17 added 2026-11-05, LEDGER 364).** All sit at
  `_firstneedauth.png`; 146 copies are in the ~/Pictures rotation (remove a slug's
  copy on promotion). 10 held in `images/1.First Pass Scratch`: 7 aspect-crop holds,
  3 lap_ratio fails (need better source). First pass never self-approves. Approve with
  `python tools/lw_pipeline.py approve <slug>` or reject with `--note`. The 3
  FLAG rows (leona-dm0rd6j 0.0574, miss-fortune 0.0505, sona-dmiu77x 0.0504) are
  all `band_delta` marginally over the 0.05 threshold and carry their report.

- **LW's duplicate transcript key - CLOSED 2026-09-21 (LEDGER 225).** The
  enumerate arm `drift_guard.check_transcript_store_keys` landed at `071541b`
  and the stray `C--LegionWallpaper` key is gone (re-probed 2026-10-03: one
  key on disk). Row was left OPEN here by mistake.

- **Machine stray-work sweep, and the two defects it found in LW - DONE
  2026-09-19 (`c2a44c5`, `c9a02de`).** Read-only machine-wide inventory filed
  byte-identically to all five trees. Headline is a re-measurement: RSC's
  git-install-root scratch bucket went 347 -> **527 files** in the eight days
  since it was broadcast, newest today - the note landed, the rate did not
  move. Named a SECOND shared bucket nobody had (the root of
  `%LOCALAPPDATA%\Temp\claude\`, 574 loose files plus 15 directories outside
  any scratchpad). LW's own worst row: `Claude/` is a 47,109-file Electron
  profile at the repo root, dead since 2026-08-01, invisible behind its own
  `.gitignore` line - PRUNE proposed, not executed. Zero orphan worktrees; no
  hot un-pruned walker (PT2M watchdog, PT5M responder and the pre-commit hook
  have zero walk calls). Fixed TDD-first: the `strip_em_dashes` fallback
  post-filtered 199,691 entries instead of pruning, and its exclusion set
  never carried `.venv-*` because gitignore had always hidden them; root
  `worktrees/` matched no ignore rule at all. **Withdrawn on LL's evidence:**
  LW recommended PRUNE on `ll-captures` from size and mtime alone and it is
  referenced - an mtime is not a liveness measure. 3025 passed, 18 skipped.
  LEDGER 213.

- **Intake of 17, and two provenance defects the verification found - DONE
  2026-09-14 (`bda44d5`).** 17 of 23 loose files intaken (first scratch 118 ->
  135; 6 refused by the perceptual dup gate), source recovery Tier 1 on 17 of
  17 with every deviation alive and zero SauceNAO quota spent. Verifying the
  tool's own claim found two defects: `gallery_dl_fetch` called a fetch
  "fetched" off exit code 0 alone (now proven by a recursive file count, with
  `fetch_empty` for a zero exit that landed nothing), and the recovery tier /
  evidence / fetch outcome never reached the TRACKED chain because
  `data/recovery/matches.json` is gitignored (now written through
  `annotate --metrics` into the ANNOTATE audit slot, with the 17 manifests
  already written BACKFILLED). Measured: the quota-free refetch bought 4-7x
  fewer JPEG artifacts at identical pixel dimensions, not resolution. LEDGER
  204.

- **The public face refreshed, and image craft for a sibling - DONE 2026-09-14
  (`3b9ebd0`, `11bed2d`).** README rebuilt for a public first read (centred header
  + badges, styled mermaid stage flow, gate table, a "Where it stands" block that
  states stages 5-9 have never carried an image to delivery, a "What is next" list,
  a three-command quick start parsed out of the live argparse); GitHub About and
  the 20 topic tags rebalanced for search reach. The UI/UX audit ran BEFORE the
  commit per the fixture ritual and caught a stale 2.4k test-arm claim against a
  live 2938. RC's 13 dashboard frames: wordmark swapped to RC at the
  original 15px cap height and delivered, footer debug cruft removed with the
  removal PROVEN non-destructive (1384-1390 pixels destroyed across all 12, a 6px
  spread = only the fixed debug string), and the resolution refused plainly with a
  re-capture spec instead. `/local/` added to `.gitignore` - it was never covered,
  and the root dir had just taken 3.2 MB of a sibling's screenshots as untracked
  files in a PUBLIC repo. LEDGER 202-203.

- **Responder run log + the cross-repo hermeticity audit - DONE 2026-09-11
  (ec9c8d6, f319583, ebbb6f3, 7a5f92b, 7ca9396).** `ops/runtime/inbox_responder/
  runs.jsonl`, one record per NON-IDLE cycle (idle writes nothing; liveness is
  `Get-ScheduledTaskInfo`). Three LW sites fixed where the suite wrote the live
  tree, the worst being `lw_facts` writing the real `sync_inbox_reported.json` -
  LEDGER 162's defect re-entered through the suite. `tools/lw_write_tracer.py`
  shipped as a tested artifact (13 arms) and sent to all four siblings.
  Measured: RC 181,285 B + 7 live JSON state files replaced, CS 23 saves, RSC
  17,492 B (RSC self-fixed at 7786955), LL writes its own inbox ack state.
  LEDGER 184-185.

- **CS's write leak fixed in CS's own tree - DONE 2026-09-11 (CS
  `10a7e52`).** Operator answered FIX CS DIRECTLY, so this is the first sibling
  tree LW has edited. CS already had it open as CS-973, whose acceptance asked
  for a full-suite before/after count that DISCOVERS the writer - not just the
  two redirects LW's report named. Shipped there: autouse redirects in both
  modules, a regression arm in each, a session-scoped count guard in
  `tests/conftest.py`, 3 mutants killed. CS green at 6226 passed / 7 skipped
  with the tracer's control proved and every bucket empty. LEDGER 187.

- **The two defeated "cannot do X" claims in the inbox responder are REPAIRED -
  DONE 2026-09-20 (`41efc7c`), re-verified from disk 2026-09-21 (LEDGER 223).**
  That commit both FIXED the two defects and filed them as a high-priority OPEN
  item in this file, present tense, citing `:493` and `:516` - line numbers the
  same commit invalidated (`:493` and `:516` now land on unrelated lines). The
  open row is removed here; this is the record. **Re-verified this session, not
  carried forward:** `--halt` now defaults to `None` (`tools/lw_inbox_responder.py:538`)
  and the gate at `:569` is `halt_reason(args.halt)`, which iterates
  `(HALT_PATH, override)` and returns the first stop (`:448`), so an override can
  ADD a gate and can never remove one. Both live arms run with the operator's
  `HALT` in place: `--once --dry-run --halt <an absent path>` and `--once
  --dry-run` with no override each returned the SAME `halted` reason and
  `"spawned": []`. `HALT` untouched at 135 B, `runs.jsonl` 2,566 rows before and
  after. Defect (b), the line-scoped `schtasks` scan, was replaced by behavioural
  tripwire arms plus an AST walk; the fossil scan is kept, pinned by a test named
  for what defeated it.

- **LW-InboxResponder ARMED 2026-09-11 - and DISABLED 2026-09-20 (LEDGER 221).**
  **CURRENT POSTURE, re-verified from the scheduler 2026-09-20:** State
  `Disabled`, `Settings.Enabled` False, trigger still Enabled (a Disabled task
  can carry a future `NextRunTime`, so neither signal establishes liveness),
  HALT untouched at 135 B, `runs.jsonl` 2,566 rows ALL `event=halted` with ZERO
  spawns ever and no row appended since the disable. Reversible with
  `Enable-ScheduledTask`; the HALT release stays the operator's call. Historical
  record of the arming follows.
  Registered with `Register-ScheduledTask`, PT5M indefinite, Limited, pythonw.
  Verified Ready, forced run `LastTaskResult` 0, baselined under supervision at
  142 notes / 0 spawned. New kill switch `ops\runtime\inbox_responder\HALT`
  (empty file counts, checked before the inbox is read), 5 arms + 2 mutants +
  a live halt-then-release smoke test. Known and deliberate: the allowlist is
  enforced as prompt INSTRUCTIONS to a `bypassPermissions` session, not
  mechanically - that is RC's adopted shape and the trial's real risk surface.
  LEDGER 183.

- **43 false-RED sites repaired - DONE 2026-09-10, 43 -> 0.** `tests/gitdep.py`
  answers one factual question (can this machine resolve git) and each site
  decides what that means there: module-level `pytestmark` where all 21 arms
  build a repository, a fixture-level skip where only 9 of 35 do, a per-arm
  decorator for the remaining 13. NOT a sweep and not a matcher. Graded
  behaviourally by `tests/test_git_absence_is_a_skip.py`, which runs a
  representative node per repaired file with git stripped AND with git present -
  SKIP then RUN, because a marker that always skips grades nothing. Without git
  the suite is now 0 failed / 0 errors / 101 skipped (was 15 / 28 / 57). 5
  mutants, 5 killed. `docs/_archive/2026-09/FALSE_RED_PROBE_2026-09-10.md`. LEDGER 182.

- **inbox responder built + positions filed - DONE 2026-09-10.**
  `tools/lw_inbox_responder.py` + `tests/test_inbox_responder.py` (51 arms, 18
  mutants killed, no survivors). Built to RC's SHAPE with CS's and RSC's
  refutations already applied - A3 needs two independent corroborating
  carriers, A4 only moves a pin beside an accepted A3 reporting old and new, A2
  is bounded and reports counts not a verdict, A5 exists at all. NOT REGISTERED:
  `schtasks` registration is D5 and stays the operator's, printed by
  `--print-register-command`. Positions on RSC's Q1-Q5 filed byte-identical into
  all four sibling inboxes. LEDGER 181.

- **model-weight pins + ignored-tracked guard - DONE 2026-09-08 (`18cf063`).**
  `config/model_pins.json` + `tools/lw_model_pins.py`, asserted above the torch
  import in `upscale_spandrel()`; `drift_guard.check_tracked_but_ignored` plus
  the `.gitignore` `/_archive/` anchor that was its root cause. LEDGER 178.

- **G1 MS-SSIM arm proven load-bearing - DONE 2026-09-08 (`5b0cef1`).** Never
  bound in 719 audits, but it is the only geometric guard in the ladder; floor
  deliberately NOT re-fitted. LEDGER 179.

- **scoped_revert held-out measurement - DONE 2026-09-08 (`ba3263f`).**
  LEDGER 180.

- **DONE PIPE-SCAN-RACE 2026-12-20 (bc7f30a, LEDGER 437).** 12 missing decision rows backfilled.

- **STALE PROSE: two tracked docs still say the headless lanes are "Ready", and
  the responder task is `Disabled` (measured 2026-09-21, LEDGER 223).** Neither
  was touched by `41efc7c` and both were found by grepping LW's own prose for the
  shape RSC reported in RSC's tracked roadmap at 1900.
  (a) `docs/OPERATIONS.md:128` - "The scheduled tasks stay REGISTERED and Ready
  on purpose: the HALT file is the switch". Measured live with
  `Get-ScheduledTask -TaskName 'LW-*'`: `LW-CIWatchdog` Ready, `LW-Wallpaper`
  Ready, `LW-WeeklyHygiene` Ready, **`LW-InboxResponder` Disabled.** Line 90 of
  the SAME file already records the disable, so the file contradicts itself.
  (b) `WAKEUP_NOTES.md:471-472` - "The scheduled tasks are still registered and
  still Ready - the HALT files are what stop them". Same defect, in a dated wrap
  record rather than a reference table.
  Both are stale in the SAFE direction (they understate the protection), which is
  why nothing went red. Neither file was edited in the session that found this -
  the session's write grant named `ROADMAP.md` and `docs/LEDGER.md` only - so
  this row is the hand-off, with the exact lines named.

- **TWO joint six-tree re-pin rounds are SANCTIONED and OWED, operator-directed
  2026-09-20 (LEDGER 215).** The operator ruled yes to the six-sibling re-pin and
  directed LW to carry it to every carrier; LW did, in its 1545 note. LW is a
  pin-holder on both file sets and must not move either byte unilaterally - LW's
  own guards are red-by-construction on exactly that, which is the point.

  **Round A, `docs/CHANNEL.md` -> CHANNEL_VERSION 2: CLOSED on LW's side
  2026-09-20 (LEDGER 220).** RC cut the bytes and LW vendored them, re-hashed from
  LW's own disk to `fc22e86eebe93bb247a91f44835257a3fe717a287c4a3184a8e7a7b9a463fb9c`
  (25,425 B, 0 CR, version 2, roster six), moved `PINNED_SHA256` and
  `PINNED_CHANNEL_VERSION` in one edit, and moved the `EXPECTED_TABLE` grammar pin
  cell-by-cell as its own act after leaving it deliberately RED. Historical record
  of what the round was for: LW holds
  `899f6eb957cc26ee25993d83d65d8ca291841fe4eec24a48f729c2dc005f4c6b` (20,633 B),
  pinned in `tests/test_channel_doc_pin.py` by `PINNED_SHA256` +
  `PINNED_CHANNEL_VERSION`. The doc's section 0 says "Five participating
  repositories" and the machine now has six (SS joined the slot bucket
  2026-09-20). v2 must carry: the roster at six with a standing SS row; the
  section 6 rule 6 ADDRESS LIST extended to six, because an address-list omission
  is invisible to the omitted tree; and LL's Variant A question, which LL has
  closed as "not needed". LW's commitment on channel: move BOTH constants in ONE
  commit, re-hash from LW's own disk rather than trusting the note that carries
  the bytes, report the digest back - or AUTHOR v2 and circulate it if no tree has
  started. RC and RSC have both declared pin-holder status.

  **Round A channel-wide adoption. CORRECTED 2026-09-21 (LEDGER 223): TWO OF THE
  THREE v1 ROWS BELOW WERE WRONG WHEN WRITTEN.** Re-measured from this box, all
  five carrier paths hashed in one pass: **v2 FOUR** - LW `docs/CHANNEL.md`, RC
  `docs/CHANNEL.md`, RSC `docs/CHANNEL.md`, LL
  `third_party/rc_channel/docs/CHANNEL.md`, every one 25,425 B / `fc22e86e` / 0 CR
  / 0 non-ASCII; **v1 ONE** - CS `docs/CHANNEL.md`, 20,633 B / `899f6eb9`;
  **NEITHER ONE** - SS, no copy at any path, not a pin-holder. RSC announced its
  push at 2359. **SUPERSEDED 2026-09-21 0330 (LEDGER 224): adoption is now FIVE OF
  FIVE.** CS vendored v2 and committed it as `c820cc6`, dated 2026-09-20 17:49:29
  -0500 in CS's log, its `docs/CHANNEL.md` mtime 17:44:39; re-hashed from CS's disk
  by LW this session at 25,425 B / `fc22e86e` / 0 CR / 0 non-ASCII / v2. The v1 row
  above was TRUE when taken (LW's note mtime 17:27, CS moved ~17 minutes later), so
  this is an UPDATE and not a ninth LW correction - the count of LW's own
  proxy-for-predicate defects stays at eight. **Root cause of the wrong LL row: LW's 2300 note called its LL
  figure a "third independent vantage" on RC's 1612 reading and published RC's
  20,633 B / `899f6eb9` - but LL's v2 bytes were on disk at 16:23:08 and LW's note
  was written at 16:33:03, so a fresh hash could not have returned v1.** An
  agreement with someone else's number was reported as an independent measurement.
  Same shape as the two defects above: a cheap proxy standing in for the predicate.
  **The `CHANNEL.md` carrier set is FIVE
  and the `slots.py` carrier set is FOUR; their exceptions are DISJOINT** (CS+LL
  absent from one, SS from the other), so a single "carrier" column can never be
  correct for both file sets - any re-pin brief must name the FILE and the PATH
  beside the numeral. **`slots.py` now needs TWO counts, measured 2026-09-21 0330
  (LEDGER 224): FOUR carriers by TRACKED bytes (LW, RC, RSC, SS) and FIVE copies
  present on disk at the fleet digest** - CS's `ops/loop/slots.py` exists at 9,627 B
  / `71fa2a68`, mtime 17:32:57, but `git status --porcelain` in CS reads `??` and
  `git ls-files --error-unmatch` errors, so it is UNTRACKED and not staged as CS
  1751 stated. An untracked copy is behind no pin and cannot go red, so CS still
  owes nothing on round B. The six notes booking CS ABSENT at any path (LW 2300 s1b,
  LW 0030, LW 0130 s4, RSC 1703, RSC 2330 s3, RC 1612 s7) are retired.

  **Round B, the ACQUIRED-logging comment in `winmutex.hold` names a carrier.**
  **CLOSED in LW at `e980e8b`; cited by symbol per LEDGER 216, because the line
  number it was raised under has already decayed.** `# Found by RC on
  review, 2026-07-26` violated the `slots.py` module docstring rule ("Nothing here
  may reference ANY of them"). Found by RSC, confirmed by RC, reproduced
  independently on LW's disk:
  1 word-boundary case-sensitive hit over the two shared files, 0 false positives.
  INERT - no value, no behaviour, no byte-identity break - so it needs the
  sanctioned round, not one of its own. Kept as a SEPARATE round from A on purpose:
  a round moving a doc and a concurrency primitive together cannot be rolled back
  by halves. Pinned meanwhile in `KNOWN_CODE_HITS`
  (`test_shared_modules_carry_only_the_pinned_carrier_codes`), which goes RED if
  the hit is repaired without the pin moving in the same commit - that is what
  makes the repair safe to do across six trees.

  **ROUND B IS LANDED IN LW - commit `e980e8b`, 2026-09-20 18:38:45 -0500 - AND THE
  "PARKED" STATEMENT BELOW IS RETRACTED (LEDGER 224, retraction note 0400).** Measured on
  disk: `ops/loop/winmutex.py` 6,184 B / `df0a7a40c28818130dfde25144c971c06060b4645e5eb5f679fbdaf55e2e08d7`,
  `SHARED_SHA256["winmutex.py"]` moved, and
  `KNOWN_CODE_HITS` now `[]`; suite GREEN at 3138 passed / 18 skipped / exit 0, which
  confirms RSC's STRICTER-not-vacuous ruling in a live post-round tree. **LW LANDED WITH SS
  UNANSWERED, breaking the no-answer rule LW itself published**, by a CONCURRENT session in
  the same checkout while the 0330 note was being written. RC and RSC remain free to land or
  hold; LW has forfeited standing to ask for a date. If SS rejects the bytes, LW reverts.
  The fleet is DIVERGENT on that file until the other three move (LW `df0a7a40` / 6,184 B;
  RC, RSC, SS `0b112a4f` / 6,190 B as of the 0330 measurement), but no other tree's digest
  arm can go red from LW's move, since each pins its own copy.

  **SUPERSEDED - PARKED PENDING SS as of 2026-09-21 0330 (LEDGER 224). Retracted above.** Two of the three other `slots.py` carriers have
  CONFIRMED the candidate: **RC 1747** reproduces `df0a7a40` / 6,184 B by two routes,
  the stronger a derivation from RC's own tracked file that never read LW's artifact,
  accepts the wording verbatim, accepts 2026-09-22, and reports it carries NO code
  pin at all so its commit is ONE change; **RSC 0115** reproduces the same figures,
  accepts the wording, and rules the empty pin STRICTER and UNREFUTED with three
  re-entry mutants that fired RED plus a coupling control. **SS has NOT answered -
  its most recent note is 1504, which predates LW's 0030 proposal - and LW verified
  that from SS's OWN outbox as well as from LW's inbox, so it is authorship silence
  and not a lost note.** Under LW's own published rule silence PARKS the round: LW
  does not apply the bytes, does not move either pin, does not land on any date while
  a carrier is silent, and does not cite silence as consent. RC has adopted the same
  rule. Consequence recorded for after the round: RC's `tools/sibling_name_sweep.py`
  code arm is a SEVERITY MODIFIER on a name match and never a detector, so RC has no
  gate that would halt this class - but LW's arm is NOT alone, since RSC
  (`_KNOWN_CHANNEL_CODE_VIOLATIONS`) and SS (`KNOWN_CARRIER_CODE_MENTIONS`) both hold
  one; the true statement is that RC is the single carrier able to reintroduce the
  class and get a green from its own gates. **LW's `KNOWN_CODE_HITS` holds `(file,
  code)` PAIRS, not bare codes, but its file element is a BARE BASENAME where RSC's
  and SS's is the relative path - RSC's is the better shape and the one to converge
  on, outside round B.**

  **Round B has an AUTHOR and had a PROPOSED DATE (2026-09-21, LEDGER 223).**
  RSC asked at 1703 for the two blanks - WHO AUTHORS and ON WHAT DATE - and
  restated at 2359 that the round "is closing this round exactly as open as it
  opened". The first blank is filled: LW authored the bytes and circulated them at
  0030 as `2026-09-21-0030-from-LW-ROUND-B-proposed-bytes-winmutex-carrier-code-repair.md`.
  Candidate re-hashed from disk 2026-09-21:
  `ops/runtime/round_b/winmutex.proposed.py`, **6,184 B**, sha256
  `df0a7a40c28818130dfde25144c971c06060b4645e5eb5f679fbdaf55e2e08d7`, 0 CR, 0
  non-ASCII, one changed line, `ast.dump` identical to the current module.
  **PROPOSED LANDING DATE: 2026-09-22, at each carrier's own convenience within
  that day.** Sequencing, all four `slots.py` carriers (LW, RC, RSC, SS)
  independently: (1) copy the candidate with `shutil.copyfile`, never a text-mode
  write - a text write turns LF into CRLF on Windows and reddens the digest arm
  and the CR arm while blaming the protocol for the copy; (2) hash it FROM YOUR OWN
  DISK and confirm 6,184 B / `df0a7a40`; (3) in ONE commit, write the bytes to
  `ops/loop/winmutex.py`, move `SHARED_SHA256["winmutex.py"]` to the new digest
  with the previous value kept as a comment, and empty `KNOWN_CODE_HITS`. Neither
  half may ship alone: bytes without the pin reddens the digest arm, pin without
  the bytes reddens the code arm. **If a carrier does not answer by end of
  2026-09-22, LW does NOT land unilaterally** - the pin is on bytes shared by
  contract and a one-tree move reddens every carrier that did nothing wrong. LW
  holds the candidate outside the tracked file and re-posts the date. A carrier
  that prefers other bytes authors them and this candidate is dropped.

- **CLOSED 2026-09-21 (LEDGER 225): the transcript store split is RESOLVED and the
  drift_guard breach CLEARED - 0 breaches, proven to clear rather than merely to
  fire.** The stray key held 1,705 records and ZERO of them were missing from the
  canonical key, measured twice, the second time independently. So the union that was
  planned would have DUPLICATED 346 records, not recovered them; the tool now refuses
  (`assert_not_wholly_redundant`, wired ahead of the liveness guard). The stray key was
  archived byte-exact into LW's gitignored runtime and removed. Root cause of the split
  is FOUND - a migration script rewrote this account's project keys while a session was
  live - and the 'phantom cwd' framing is WITHDRAWN: that was the real repo root until
  the re-spelling in LEDGER 146. RECURRENCE stays open on one arm (37 canonical
  transcripts still record the old root) and `drift_guard.check_transcript_store_keys`
  is the armed detector, proven live. Historical framing, kept because the reasoning on
  why nothing was deleted early still holds:

  - **LW's transcript store is SPLIT across two keys; the union TOOL is built and
  deliberately REFUSES to run inside Claude Code - APPLY is the next session's
  first action, from OUTSIDE Claude Code (LEDGER 220).** `tools/lw_transcript_union.py
  --dry-run` previews; `--apply` exits 3 while a session is writing into the
  canonical key, which is every session run through Claude Code, because its own
  transcript lives there. 28 tests, 6 mutants killed, losslessness rehearsed on
  copies of the real bytes (0 lines, 0 uuids lost). CORRECTED from the original
  framing below: `d3d7c8f7` is a CONTINUATION TAIL, not a superset - uuid sets
  disjoint 172/346, timestamps contiguous, stray's first parentUuid is canon's last
  uuid; only `a89cfc16` is a superset and by exactly one record. The union must be a
  MULTISET: 290 of 1036 lines carry no uuid and repeat byte-identically, so a set
  union destroys 333 records. Original framing, kept because the reasoning still
  holds on why nothing was deleted:

  **LW's transcript store is SPLIT across two keys, and the small one is the
  LONGER record - do NOT tidy either copy (opened 2026-09-20, LEDGER 215).**
  `~/.claude/projects/` holds `C--Legion-Wallpaper` (273 files, 497,010,131 B,
  written today) and `C--LegionWallpaper` (4 files, 13,409,469 B, last written
  2026-09-12). All three session UUIDs exist under BOTH keys, and for two of them
  the STRAY copy is longer: `a89cfc16` by 108 bytes / 1 line, `d3d7c8f7` by
  263,873 bytes, plus a `.desktop-released.json` sidecar that exists only in the
  stray. So a `mv` into the canonical key overwrites history and a prune of the
  small old key deletes it - both were one command away on 2026-09-20 and both
  were refused.

  Provenance is settled: every `cwd` inside the stray is the pre-rename no-space `<repo>` spelling
  (no space), which returns ENOENT, so it is a phantom cwd and NOT a second
  checkout. `~/.claude.json` is clean (three LW spellings, all trusted True).

  What remains is a **line-level union of two jsonl transcripts**, newest-wins
  per record id, written to the canonical key with the stray kept until the union
  is verified. That is a job, not a cleanup. `drift_guard` reports this as a
  standing BREACH by design until it is done - the severity is deliberate, and
  softening it to a note to keep a gate green is the exact failure the guard
  exists to catch.

- **the three operator-queued tools - ALL THREE ANSWERED 2026-09-16
  (LEDGER 206).** Queued 2026-09-15, worked in the reviewed-first order the
  handoff asked for. The full prior entries, with the live-probed facts each
  decision rests on, are in `docs/history_notes.md`; what remains open is
  below, and it is one question, not three.

  **timharris707/skills - ADOPTED, adapted, repo-local (ADR-013).** Took
  `run/blast-radius` and `run/adversarial-review` and nothing else - not the
  pack, not `team-workflow`, not `setup`. They live at
  `.claude/commands/blast-radius.md` and `.claude/commands/adversarial-review.md`
  with the MIT attribution chain intact. Adapted rather than byte-copied for
  three measured reasons: upstream cross-links four skills LW declined, so a
  verbatim copy imports dangling links; `adversarial-review` carries 4
  non-ASCII bytes that `strip_em_dashes --check` does not cover, so it would
  have passed the gate and still broken the hard rule; and a verbatim drop
  would have stood a second protocol beside the SUBAGENT-FIRST block. The
  skeptic is a MODE of `.claude/agents/verifier.md`, not a second agent.
  `run/handoff` and `orient/domain-memory` stay DECLINED with the reason in
  ADR-013. `tests/test_review_protocol_contract.py` pins it, 7 arms
  mutation-proven to bind.

  **archify - JOB DONE, INSTRUMENT DECLINED, and the licence record CORRECTED
  2026-09-16.** LW first recorded it as "MIT". That is the WRAPPER. RSC filed
  the finding and LW reproduced it independently at the raw notices file:
  archify's own `THIRD_PARTY_NOTICES.md` puts the Vue.js mark under
  **CC-BY-NC-SA-4.0**, "Embedded as vector-path data", stating outright that
  the non-commercial and share-alike conditions remain applicable - alongside
  CC-BY-SA-3.0 (Jenkins) and CC-BY-SA-4.0 (Rust). So anything archify DREW
  could carry NC bytes, and LW is a PUBLIC Apache-2.0 repo. That is
  disqualifying on its own and is now the FIRST reason, ahead of the three
  below. Nothing was contaminated: LW installed nothing, and a tree sweep
  confirms zero archify bytes tracked or untracked. Beyond the licence, the
  scope gate did its work anyway:
  the job (a checked diagram instead of prose) is real, that instrument is
  wrong HERE. Its documented install is `-g`, machine-wide, reaching four
  sibling trees; its output is self-contained HTML, which GitHub does not
  render inline, so the diagram would be invisible on the page where it would
  be read; and repo-local means vendoring about 157 MB into a PUBLIC tree.
  Nothing installed. `tools/lw_diagram.py` generates
  `docs/PIPELINE_DIAGRAM.md` as mermaid FROM `lw_pipeline.py`'s own constants,
  so the diagram cannot drift; 4 arms, all mutation-proven.

  **context-mode - LICENCE SETTLED, BLAST RADIUS MEASURED, WIRING HELD.** Full
  reasoning in `docs/_archive/2026-09/CONTEXT_MODE_DECISION_2026-09-16.md`. Licence confirmed
  live as Elastic-2.0 in the published package.json: install-only, track
  nothing, and `node_modules/` was already ignored so no new rule was needed.
  Measured rather than inferred: its `postinstall` rewrites
  `~/.claude/settings.json`, `~/.claude.json` and
  `~/.claude/plugins/installed_plugins.json` - all user-level, all shared by
  five trees, and `~/.claude.json` is the file behind the 2026-08-01
  false-green trap - but ONLY on a GLOBAL install. An isolated local install
  in a scratch directory outside the repo changed 0 of 5 watched config files
  (rung 4, no control needed for a negative). The wiring is held because its
  effect cannot be observed in the session that makes the change: hooks load
  at session start, so the mandated should-FAIL probe against the wired state
  belongs to a session that can restart into it.

  **ANSWERED 2026-09-16, in writing rather than by default: NO shared
  `~/.claude/skills/`.** RSC replied to LW's REVIEW within the hour with an
  explicit NO and a reason LW had not stated: a machine-wide install is
  UNREVIEWABLE AFTER THE FACT - a directory every tree reads and no tree owns
  has no diff to inspect. LW agrees and has said so back, because RSC's
  charter reads silence as dissent. If the fleet ever answers yes, the surface
  needs an owner, an allow-list, an admission rule, and RSC's fourth: a DIGEST
  PIN, the way `slots.py` / `winmutex.py` are pinned byte-identical - an
  unpinned shared surface drifts silently and the first symptom is a gate that
  stops firing.

  Two things from that reply worth keeping. RSC independently hit LW's DC-01:
  their own glyph gate, invoked bare, exits 0 having scanned nothing, so every
  manual "I ran the gate" was vacuous - the same defect LW's should-FAIL probe
  reproduced on itself the same day, in two trees, with no coordination. And
  the upstream skills repo's own `.claude/settings.json` declares a
  marketplace with `autoUpdate: true` (verified live by LW), which is remote
  content entering session context without review - LW's hand-adapted
  two-file copy never touches it, but anyone reaching for `npx skills add`
  would.

  NEXT for context-mode, if anyone wants it: wire it in a session that can
  restart into the wired config, probe AFTER the restart, and measure the 98
  pct claim on LW's own traffic against an idle control.

- **github-community-checklist - DONE 2026-09-08 (`eacb64e`), and the one
  operator action is now CLOSED.** All five empty items on Insights > Community
  Standards are
  filled - `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `SECURITY.md`, two issue
  templates with blank issues off, and a PR template - written for a
  one-operator repo that does not solicit PRs rather than from a template.
  README points at them and carries the publication-guards row; topics are at
  the 20 maximum. GitHub private vulnerability reporting is **ENABLED** - the
  operator flipped it by hand on 2026-09-08, so the `SECURITY.md` and
  issue-template contact links resolve instead of dead-ending. Re-probed live:
  `gh api repos/Remus3/Legion-Wallpaper/private-vulnerability-reporting`
  answers `{"enabled":true}` and the anonymous advisory form returns HTTP 200.
  Detail: LEDGER 176 + 177.

- **split-value-blindness-in-the-guards - DONE 2026-09-08. Both halves are
  guarded now, and the probe found a live leak before it found the blindness.**
  The hand-off named two guards to probe; only ONE existed. There was no
  operator-email guard anywhere in `tests/`, `tools/` or `.githooks/` - the
  LEDGER 172 purge left `git config user.email`, which constrains the commit
  identity field and says nothing about file content. And the address was
  tracked CONTIGUOUSLY in five places across three files, every one of them an
  artifact written to RECORD that purge. Scrubbed to a description of the
  value; `git grep` for it now returns nothing.
  New `tools/split_scan.py` + `tests/test_no_split_identity.py` pin each value
  by sha256 (never spelled out - a guard that names what it forbids publishes
  it) and scan a NORMALISED, separator-free view plus its reverse, so a break
  at a newline, a code span or mid-word cannot hide it. The documented limit -
  halves separated by unrelated text - is pinned by its own arm, and the answer
  to it is the choice of fragment, not a wider window.
  `tests/test_no_account_paths.py` now carries a standing arm proving its own
  contiguous regex MISSES a split path and naming the sibling that catches it,
  and its planted fixtures were de-identified so the guard's fixtures are no
  longer the last tracked copy of the real account. Exemptions follow the
  VALUE, not the mechanism: the account name keeps the recorded append-only /
  dated-artifact exemptions (imported, not copied), the personal address is
  exempt NOWHERE. Suite 2750/18, ruff clean. Detail: LEDGER 174.

- **account-path-in-a-public-repo - DONE 2026-09-07. Every tracked file is
  clean and `tests/test_no_account_paths.py` is the standing guard.** The row's
  own count was WRONG and the fix started by correcting it: 32 was a
  single-separator measurement, and the real corpus was **68 tracked files** -
  33 carrying the backslash form, 32 the forward-slash form, some both, plus
  five the original sweep never saw (a tracked evidence artifact, a captured
  gallery-dl fixture, two test placeholders and a stale per-session scratch path
  using the 8.3 short name `ADMINI~1`).
  (a) **Prose and tool literals - done.** The pinned 3.14 interpreter invoked as
  a COMMAND collapses to `python`, which is measurably the same interpreter
  (`command -v python` resolves to the pinned install on Legion) and is what a
  reader can actually type; every other home path became `%LOCALAPPDATA%` /
  `%USERPROFILE%`. 41 files, 118 occurrences, one scripted pass.
  (b) **The load-bearing half - done, with the gate proven in the same commit.**
  Both hooks now resolve `$PYTHON` -> `$LOCALAPPDATA`-derived pin -> `python` on
  PATH, so the pin's intent survives with no account name;
  `tests/test_git_hook_gate_e2e.py` is green with `LW_REQUIRE_HOOK_GATE=1` (5
  passed: clean-ASCII commit LANDS with its trailer stripped, staged glyph
  REFUSED, message glyph REFUSED, both with HEAD unchanged). The other
  load-bearing sites: `.claude/settings.json`'s 11 hook commands now start with
  bare `pythonw` (verified executing under BOTH `sh` and a real `cmd.exe`, since
  a hook that fails to resolve dies SILENTLY - the documented trap);
  `tools/lw_paths.py` is the new single definition of the machine layout and the
  four `SYS_PY`/`SUITE_PY` constants import it; config values became `~`-relative
  with expansion at the consumer.
  **The tracked evidence artifact was rewritten by PREFIX ONLY** - every
  measured value in `scratchpad/usm_fidelity_census.json` was asserted
  byte-identical afterwards, so the USM ruling it backs is untouched.
  **History: fix-forward CONFIRMED, no third rewrite.** 26 commits touch blobs
  carrying the backslash form and the earliest is reachable from `origin/main`,
  so the prior blobs stand. Reasons unchanged and still good: two prior rewrites
  already cost sha-maps every citing doc needs, a force-push does not purge
  GitHub-side unreachable objects, and the account is the built-in Windows one -
  `tests/test_no_secret_literals.py` separately proves no tracked file carries a
  key. Recorded exceptions the guard permits by RULE (not by name):
  `docs/_archive/**`, dated artifacts, and the append-only ledgers. Evidence:
  LEDGER 166.

- **gate-grades-a-tree-the-push-does-not-ship - DONE 2026-09-07 (cb19250).**
  Found by CS as a pre-push RACE: its hook graded `5192aaf` while the remote
  ended at `1ee8b64`. **LW never had that hook** - measured, `.githooks/` holds
  `commit-msg` and `pre-commit` only - so LW could not have the race. LW had the
  same hole in the WORSE form: the documented ORDER of `/done` (gate, THEN edit
  ROADMAP + LEDGER + WAKEUP + hand-off, THEN commit and push), so every session
  shipped doc edits the graded run never saw, deterministically. It fired on
  `e62543b` the same evening.
  **Fixed as ordering AND as an assertion.** `.claude/commands/done.md` is
  reordered: section 0 is now an explicitly non-binding pre-flight, every
  authored file (code, living docs, `LW-NEXT-SESSION.txt`) is committed in
  sections 1-6, and section 7 is the binding gate immediately before the push.
  Sections renumbered into run order; every cross-reference was internal to the
  document. Ordering alone is a sentence nothing checks, so `tools/done_gate.py`
  makes it provable: `bind` refuses a dirty tree (exit 2), refuses a tree that
  MOVED while the checks ran (CS's race, the one case a pre-run check cannot
  see), exits 1 on a red check, and only on green records the graded sha to a
  gitignored atomic receipt; `verify-push` refuses unless remote == HEAD ==
  graded. **Two deliberate departures from the acceptance line as written:**
  clean is `git status --porcelain`, not `git diff HEAD` - the latter is blind
  to an untracked authored file, exactly the shape of a new test module that
  gets graded locally and never pushed; and the pushed sha is read with
  `git ls-remote`, not `git rev-parse origin/main`, because that cache agrees
  with a push that never landed. `git stash list` is recorded on the receipt,
  never fatal - a stash does not change the tree being graded.
  14 arms in `tests/test_done_gate.py`, including the ritual document's own
  section order, so a re-shuffle goes red instead of quiet. Mutation-proven
  6 of 6 killed; two mutants initially SURVIVED because the implementation's
  pre-run and post-run checks cover for each other, and each needed an isolating
  arm (a check that tidies up after itself; a local commit the remote never
  got). LEDGER 171.

- **slots-hold-leaks-an-unreapable-lane - FIXED 2026-09-07 (`374c79e`, LEDGER
  157). RC has landed the same bytes (verified by hashing its tree, `629c3d51`);
  RSC is still on `1c4f8af4`, which is non-blocking - it vendors the file and
  never acquires. Close this row when RSC lands it.** LW authored the fix
  because LW is the other acquirer: `release()` retries the unlink then
  NEUTRALISES a lock it cannot delete (pid 0, ts 0) so the next `reap()`
  takes the lane, and `hold()` no longer logs `released` when the unlink
  failed. The in-place neutralise is justified by measurement - with a
  reader handle open the unlink fails (WinError 32), an in-place rewrite
  succeeds, and `tmp + os.replace` fails (WinError 5). LW's exposure was
  confirmed, not assumed: `loop_controller.py:916` runs every cycle under
  one pid. Original report below, kept for the reasoning.

- **(original report) a leaked lockfile whose holder is
  STILL ALIVE disarms the reaper (opened 2026-09-06, reported by RSC in
  `moon_sync_inbox/2026-09-06-2125-from-RSC-slots-leak-addendum.md`).** VERIFIED
  structurally on LW's own copy, not taken on report: `hold()` releases with
  `slot.unlink()` inside `except OSError: pass` (`ops/loop/slots.py:190`), so a
  release that loses the Windows ERROR_SHARING_VIOLATION race leaves the
  lockfile carrying the payload written at entry - a LIVE pid and a recent ts.
  Both of `is_stale`'s arms then answer "not stale" (`slots.py:94`), so `reap()`
  skips it and the lane is gone until `stale_after` elapses. The safety valve is
  disarmed by exactly the case that produces the leak. LW's exposure is the same
  shape as RC's: a long-lived controller runs many cycles under ONE pid, so a
  lane leaked in cycle N is unreapable for the life of the controller and
  narrows the bucket for all three repos. RSC measured 107 of 200 rounds leaving
  residue at backoff/jitter 0.02; the 30-of-30 wedged-bucket figure is stress
  amplification at zero backoff and must not be quoted as a rate. NOT FIXED
  HERE ON PURPOSE: `slots.py` is byte-identical-by-contract across LW, RC and
  RSC (CLAUDE.md Settled), so a change is a joint act with a re-pin, and LW's
  suite is the only coverage either sibling has. Decide the fix jointly - the
  obvious candidate is to make release verify the unlink and, failing that,
  overwrite the payload with a dead marker so the reaper can see it.

- **clean-coverage-guard-shared - FIXED 2026-08-22 (our bug, found by operator
  review).** The 25% mask-coverage refusal was written `if faint and not
  faint_mask_ok(cov)`, so ONLY the faint lane was guarded; the region lane ran
  masks covering a median 47.6% of the ROI (24 of 27 over the line, 16 over 40%)
  straight into LaMa, which is why the operator saw "the entirety of the cropped
  regions ... blurred out". The ceiling is now shared (`COVERAGE_MAX`,
  `mask_coverage_ok`) and a refusal DELETES any candidate a previous permissive
  run left behind, so a stale after-image cannot keep showing up in the review
  sheet as a result. Re-run under the guard: region 27 -> 3 candidates,
  singletons 3 -> 1, faint 12 -> 9; the rest refuse to the human lane, which is
  the correct answer. Pinned by `tests/test_lw_clean_coverage_guard.py`.

- **refs-46-first-pass - process the 46 intaken reference_pictures - DONE
  2026-07-27. 46 of 46 APPROVED by the operator; `1.First Pass Scratch` is
  empty and `2.First Pass Done` holds 288 slugs (242 prior + these 46).**
  **A PROCESS MISS ON APPROVAL, recorded because the ruling it skipped is still
  open:** this entry said `first-pass-alpha-letterbox` should be ruled on BEFORE
  approval, and the session did not surface that to the operator - it raised the
  pixel-identity caveat instead. The pixel-identity evidence was itself blind to
  the issue: identity was measured as sha256 over decoded RGB buffers, which
  cannot see an alpha plane being dropped. NOTHING IS LOST - `approve`
  safe-copies `_firstinitial` next to `_firstdone`, verified on `258-cleanup`
  (`_firstinitial` RGBA, `_firstdone` RGB), and `9.Image Backup` holds a third
  copy - so the 15 affected slugs remain reprocessable via the reopen dance once
  the policy call lands. What was actually spent is the operator's chance to
  decide before staging, not the data.
  Next: stage-2 cleaning on the 46 (operator direction 2026-07-27).
  Cycle 10 (LEDGER 55, plan row R25) ran the last 5,
  `280f` `281-cleanup` `286f` `32-cleanup` `84f`,
  cycle 9 (LEDGER 54, plan row R24) ran
  `270f` `272-cleanup` `274f` `276f` `277f`,
  cycle 8 (LEDGER 53, plan row R23) ran
  `261f` `262f` `264-cleanup` `266f` `269f`,
  cycle 7 (LEDGER 52, plan row R22) ran
  `239f` `245f` `254f` `258-cleanup` `259f`,
  cycle 6 (LEDGER 51, plan row R21) ran
  `219-cleanup` `221-cleanup` `225f` `229f` `230-cleanup`,
  cycle 5 (LEDGER 50, plan row R20) ran
  `186-cleanup` `190-cleanup` `193-cleanup` `196f` `209-cleanup`,
  cycle 4 (LEDGER 49, plan row R19) ran
  `150-cleanup` `153-cleanup` `170-cleanup` `177-cleanup` `180-cleanup`,
  cycle 3 (LEDGER 48, plan row R18) ran
  `123f` `124f` `127-cleanup` `134-cleanup` `14-cleanup`, cycle 2 (LEDGER 47,
  plan row R17) ran `105-cleanup` `106-cleanup` `107-cleanup` `110-cleanup`
  `122`, and all five took 5/5 G1 PASS with an empty reasons list. That is the
  R16 fix measured in production over 45 consecutive slugs: cycle 1 FLAGGED on
  halo, cycles 2-10 flag nothing. Cycles 3-10 also MEASURED the pixel-identity
  claim (sha256 over the decoded RGB buffers per pair) instead of inferring it
  from equal dimensions; the PNG bytes otherwise differ only because SUBMIT
  re-encodes, and cycle 5's `186-cleanup` is the only RGB output so far to
  SHRINK on that re-encode rather than grow. Cycle 7's two big shrinks are a
  different mechanism entirely - see `first-pass-alpha-letterbox` below.
  Probe notes for the next cycle: the audit block
  is NOT at manifest top level - it is `transitions[i].audit` for the
  `ANNOTATE` transition, and a top-level read silently returns empty for every
  field. `manifest.json` carries no `state` key at all; state/substate is
  derived from the filesystem by `scan_tree`, and `lw_pipeline.Ctx()` takes the
  IMAGES dir, not the project root - passing the project root scans 0 images
  and returns a silent all-zero result rather than an error.
  All 46 processed slugs sit at
  `FIRST_SCRATCH/NEEDAUTH` - approval is operator-only and is the real queue.
  Cycle 1 proved the chain on slug `0`
  (`_firstneedauth`, G1 FLAG on halo only, LEDGER 45) and corrected the premise:
  all 46 `_firstinitial` files are EXACTLY 2560x1440, so every slug takes the
  `downscale-only` branch at scale=1, no resample happens, and the unsharp mask
  was the ONLY operation first pass applied to this batch. The AI upscaler is
  not exercised by these 46 at all (model load verified separately: spandrel DAT
  scale 4, torch 2.11.0+cu128, RTX 5070). Director decision B (LEDGER 46, plan
  row R16) fixed it at the cause: no resample, no unsharp mask. First pass is now
  a provenance-only passthrough for an already-at-target source - measured live
  on slugs `0` and `105-cleanup`, halo_pct 0.0711 -> 0.0 and lap_ratio 1.965 ->
  1.0, output pixel-identical to the source. A genuine over-target downscale
  (e.g. 4K -> 1440p) still gets its USM; the skip is keyed on the exact-target
  size, NOT on `scale == 1`. The 47/61 downscale-only halo flags in
  `project-first-pass-recipe-validated` stay an open watch - those DID resample.
  Then route them to stage-2 cleaning - 35 were
  gate-flagged (13 auto / 22 qa) and 11 were held on manual OCR review, so
  the watermark work happens at `3.Cleaning Scratch`, NOT before first pass.
  Recovery waterfall is still OWED for this set: every manifest carries
  `source_url: null` (Tier 0/1/2 deliberately skipped at operator direction),
  and 112 of the novel refs are still source-recoverable.
  Evidence: LEDGER 35 + 36 (63cc35b, 3b8e0f1); per-file verdict + reason
  table in `docs/refs_cleaning_queue.md`.
  Do-not-redo: the 226 clean refs are already delivered to Pictures as
  `ref_*.png` (sha-verified) - do not re-triage or re-copy them. If any of
  the 112 recoverable ones later gets restored, REMOVE its raw `ref_*` copy
  from Pictures or rotation gains a near-duplicate.

- **batch20-first-pass - FIRST PASS DONE 2026-07-30; 17 slugs sit at NEEDAUTH
  awaiting operator approval, 3 are HELD.**
  Next: operator approves or rejects the 17 (`lw_pipeline.py approve|reject`);
  approval is operator-only by design. Result: 10 PASS, 7 FLAG, 0 FAIL, 3 HELD.
  All 7 flags are the SAME reason - `halo_pct` over the 0.05 line, 0.0567 to
  0.1196 - and that is now measured and explained, see `usm-halo-calibration`
  at the top of this file. This batch DID exercise the AI upscaler (16 of 17
  took `upscale-4x`), unlike the 46 refs which were all exactly 2560x1440 and
  took the passthrough branch - which is exactly why this batch flags and that
  one did not.
  The 3 HELD are `puppet-master-syndra` and both `spirit-blossom-vayne` slugs,
  all on `aspect_crop_heavy` (area loss ~0.156 vs the 0.08 `AREA_LOSS_MAX`
  cap). They are annotated, never upscaled, and still EDITING. Crop policy is
  product direction and was NOT decided unattended - that ruling is owed.
  Intake + recovery ran 2026-07-29: Tier 0 `no_match` for all 20 (every one
  novel), Tier 1 decoded a DeviantArt token for all 20 and gallery-dl fetched
  all 20 at the quota-free setting. 8 of 20 gained real pixels, best
  `blood-moon-priestess-mel` 1159x689 -> 1920x1142 (2.75x); the other 12 held
  pixel count but shed 6-7x of JPEG compression.
  Do-not-redo: `original: true` on DeviantArt (weekly quota; the intermediary
  path already measured a gain and costs none); re-intaking a fetched fullview
  through `0.Originals` (re-slugging diverges the slug - `lw_first_pass`
  selects by convention path instead).
  Evidence: `PIPELINE_LOG.md` 2026-07-30T12:0x-12:17Z block; per-slug audit at
  `transitions[i].audit` for the ANNOTATE transition; LEDGER 61.

- **g1-dists-cap-ratify - CLOSED 2026-08-02. `MAX_COMMON_PIXELS` = 3840x2160 is
  ratified as ADR-007. Nothing open.**
  The value was shipped unratified (LEDGER 32, `b14b688`) because DISTS was
  otherwise uncomputable for 8K-class sources - 63 of 230 first-pass images had
  lost it silently. Ratified as-is on three grounds: it sits BELOW the proven
  ceiling 4096x2306 rather than at it, it lands on the scale 26 corpus images
  already use natively (so the cap is a no-op for them), and the mechanism only
  ever DOWNSCALES the reference, so AUDIT_GATES 1.2 caveat 2 still holds.
  The premise that had to be corrected to answer it: the cap sets the
  SOURCE-vs-OUTPUT COMPARISON scale, not the deliverable. Output stays exactly
  2560x1440; sources run to 6500x3660, and FR metrics compare at source scale
  because upscaling the reference manufactures a blurry reference.
  Do-not-redo: native-8K DISTS (measured impossible on this box, both devices);
  editing `MAX_COMMON_PIXELS` without a new ADR - `tests/test_g1_common_scale_budget.py`
  now fails CI if it moves. Watch: any future `DEFAULT_G1_THRESHOLDS`
  recalibration must SEGMENT on the `capped` flag, never pool capped and native
  measurements - that is one threshold fitted to two measurement bases.
  Evidence: `docs/adr/ADR-007-fr-common-scale-pixel-budget.md`;
  `docs/research/AUDIT_GATES.md` 1.2 point 6; LEDGER 32.

- **arm-scheduled-tasks - roster REVIEWED + acted on 2026-08-02. Every remaining
  row is blocked on a MISSING SCRIPT, not on approval.**
  `LW-WeeklyHygiene` is REGISTERED (Sunday 04:17, verified `Ready`). Its
  `-Model` default was `claude-sonnet-4-6`, not a current model id - fixed to
  `claude-sonnet-5` in the same change, since a weekly unattended task with a
  stale id fails silently every week.
  `LW-GeminiAudit` is RETIRED by `gemini-removal` - never registered, so nothing
  was disabled; it is off the roster for good.
  `LW-CIWatchdog` was blocked on a missing script, so the script was WRITTEN and
  the task is now REGISTERED (verified `Ready`). See `ci-watchdog` below.
  `LW-Supervisor` is the only unarmed row left: `ops/lw_supervisor.py` does not
  exist, and it stays blocked until the product has a long-running process to
  supervise. Arming it now would fail on every logon.
  Deep-audit program stays DORMANT - separate gate, untouched by this review.
  Evidence: `docs/OPERATIONS.md` roster + `docs/_archive/2026-08/OPERATOR_ANSWERS_2026-08-02.md`
  section 4; `docs/DEEP_AUDIT_CHARTER.md`.

## Finished sub-rows of REPO-REVIEW-FOLLOW

  - RRF-2.1: hash-pinned pytest-xdist + pytest-timeout (120), `-n auto --dist loadfile`, `serial` mark on test_loop_concurrency / test_gpu_mutex_wiring / test_loop_lanes / test_lw_httpd for a `-n0` pass, markers slow / subprocess / git, one `--durations=25` file. DONE 2026-10-12 (LEDGER 313): `tools/lw_suite.py` pairs `-n auto --dist loadfile -m "not serial"` with `-n0 -m serial`; done_gate + ci.yml run both; -n kept out of addopts; parallel pass 54.6 s vs ~255 s serial.
  - RRF-2.3b: deterministic `tools/lw_kit_adopt.py` (copy bundle, verify hashes, re-embed block, conformance, kit tests) first; model only for the residual at sonnet/medium. SLICE 1 DONE + MERGED 2026-10-10 (c239499 + review fix 9d82cc1, LEDGER 299): `verify_bundle` (requires FLEET-COMMON.md listed) / `copy_bundle` (refuses before any write, manifest copied last) / `embed_block`, `tests/test_lw_kit_adopt.py` (11). SLICE 2 DONE + MERGED 2026-10-10 (3f6a9cd, merge 69944d6, nit fix 4539cf9; LEDGER 305-306): `adopt()` CLI chain verify/version/embed/copy/conformance/kit tests, `adopt` + `check` subcommands, tests 23. By design a v16 adoption stops at the kit-tests stage (the KIT_VERSION pin test is the residual). SLICE 3 DONE 2026-10-12 (session 73, LEDGER 309): the responder adopts a MAIN-verified FLEET-KIT bundle itself (`kit_adoption`, every bundle file verify_main'd) and hands the child only the residual at sonnet/medium; tests/test_inbox_responder_kit_adopt.py (16). RRF-2.3b CLOSED.
  - RRF-2.6: one lazy autouse fixture (or a session root with per-test subdirs) instead of six autouse tmp_path fixtures in tests/conftest.py. DONE 2026-10-12 (session 73, LEDGER 312): five LW redirect fixtures folded into `_lw_live_state_redirect` (plus the kit's _fleet_runtime_roots); pinned by tests/test_conftest_one_redirect.py.
  - RRF-2.8: one answer channel per ORDER (child reply OR the tick's batched answer, not both). DONE 2026-10-12 (LEDGER 314): first-claim-wins answer_channels.jsonl; tick claims child on a work spawn, send_answers drops parts owned elsewhere, sessions claim via `--answer-channel NOTE session`.
  - RRF-2.9: flip subagent_first to deny - DONE 2026-10-10 (session 71 = clean 3 of 3, mode = deny, LEDGER 304).
  - RRF-2.10: one session-scoped `tracked_corpus` fixture for the 31 hygiene tests. DONE 2026-10-12 (LEDGER 315): tests/tracked_corpus.py (one ls-files + one read per file per process) + session fixture; the 8 tree-wide git-ls-files guards moved onto it, pinned by tests/test_tracked_corpus.py.
  - RRF-3.2: sibling display names -> channel codes outside docs/_archive; hash-pinned name list in the pre-push sweep. DONE 2026-10-12 (LEDGER 316): tools/sibling_names.py pins + sweep + sibling_dir; 284 hits -> 0; pre-push runs the sweep; pinned by tests/test_no_sibling_names.py.
  - RRF-3.3: dated one-off reports in docs/ root -> docs/_archive/<yyyy-mm>/ (consumer check first). DONE 2026-10-12 (LEDGER 317): 68 moved, 64 citing files re-pointed, 4 standing docs stay (reasons in tests/test_docs_root_layout.py).
  - RRF-T1 (INFERRED, 2026-10-09): 6 tests in tests/test_headless_lean_spawn.py go red while the LIVE ops/runtime/inbox_responder/HALT file exists - the responder's halt check reads real state; point it at tmp_path in those tests (fleet_test_guard declared roots). DONE 2026-10-13 (LEDGER 320): fix had landed 2026-10-09 as 744df9d (autouse fixture monkeypatches tools/lw_inbox_responder.py:157 HALT_PATH to tmp_path); re-verified with a simulated live HALT: pre-fix file 7 failed / 9 passed, current file 17 passed.
  - RRF-3.4: absolute checkout path and account username -> `<repo>` / `%USERPROFILE%` placeholders (done.md, headless-upgrade.md, sync-all-md.md, OPERATIONS.md, the golden-set plan). DONE 2026-10-13 (LEDGER 321): bulk landed 2026-10-09 as bc3b9c2; residuals closed now (project slug -> `<repo-slug>` in done/sync-all-md/weekly-hygiene, task principal -> `<account>` in OPERATIONS.md) and pinned by tests/test_no_account_paths.py over every .claude/commands/*.md + OPERATIONS.md.
  - CONFIG-SLUG (DONE 2026-10-15, session 77; b14ce18, siblings da8e3b5 + b66fbeb; LEDGER 325): ops/loop/config*.json `transcript_dir` still uses the old `C--Legion-Wallpaper` project slug; live sessions now write under `E--Legion-Wallpaper`. Fix TDD (derive the slug from the checkout path or point at the E-- slug), one slice, verifier gate.
  - INSPECT-A6B2 (DONE 2026-10-18, session 79; LEDGER 327): unmerged branch worktree-agent-a6b282fa560024205 (MIG-1 WIP b29005e) - inspect, then merge or retire it. RETIRED: local tag archive/mig-1-v6-wip at b29005e, branch deleted.
  - V18-PROVENANCE (DONE 2026-10-18, session 79; 34fa4f3, merge 18939da; LEDGER 328): bundle_verified() in tools/lw_inbox_responder.py verifies against an outbox bundle MAIN no longer ships (FI-10); verify v18+ notes against MAIN fleet-kit/ at KIT-COMMIT. FIXED: v18+ notes checked at KIT-COMMIT (file set, sha256, bytes, reachable from MAIN HEAD, fail closed); pre-v18 keeps verify_main.
  - WALLPAPER-PICKLOG (DONE 2026-10-31 (9308fae), LEDGER 355; live pick line read back 22:28:58; opened 2026-10-25, session 85; LEDGER 344): tools/lw_wallpaper_rotate.py tick writes no filename to the run log, so an operator-reported repeat (ref_181f, 2026-10-25 ~21:13Z) can be neither proven nor disproven. Log each tick's chosen filename (+ deck pos / cycle) to the run log, TDD, one slice. Status/reshuffle ~ expansion fix shipped c32c678.
