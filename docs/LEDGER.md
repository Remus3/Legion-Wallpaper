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

398. DONE **2026-11-29 (FINAL-DEGRADED: degraded final pass over the 66 cleaning-done slugs; 65 submitted, 1 gate-fail, faces-repaired=0; docs-only).**
   RULING (adjudicator, E:\Sidecars\LW\Scratch\adjudicate-finalpass\ruling-2026-11-29.txt, operator away, FLEET-COMMON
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

384. DONE **2026-11-16 (session 98: interactive /done only; docs-only).** The operator typed /done at session start;
   no code, data or runtime change. CI-97 closed: the session 97 interactive /done push tip fb9c2b0 ran ci 44001876893
   success (read back via gh run list --branch main). Pre-flight: ruff clean, drift_guard 0 breaches, --lf via the suite
   gate. Scheduled task LW-Cutover-E read Disabled (expected, already in the hand-off context). Every other CHECKLIST
   item carried verbatim; CI-98 added for this push.

383. DONE **2026-11-16 (session 97: wallpaper folder rebuilt from cleaning-done; no repo code change, docs-only).**
   The desktop wallpaper folder <account>\Pictures (the LW-Wallpaper scheduled task runs tools\lw_wallpaper_rotate.py
   tick every 3 min, reads only the root, shuffles and shows each image once per cycle; the Windows slideshow stays off)
   was rebuilt. Before: 565 root images plus 136 in the _needauth_hold subfolder. 327 <slug>_cleandone.png were added from
   images\4.Cleaning Done; the other 242 were already in the root, byte-identical. 295 uncleaned root duplicates
   (_cleaninitial and ref_*_cleanup) and the 136 held candidates (each has an identical copy in images\1.First Pass
   Scratch) went to the Recycle Bin: 431 files, 0 failures. After: 597 images in the root, 0 in subfolders, 0 sha256
   duplicates, 0 pHash near-duplicates; the task is Ready and the rotator cycle holds all 597. OPEN: WALLPAPER-SYNC - no
   LW tool copies newly cleaned images into the wallpaper folder; build one TDD (rotator subcommand or a cleaning-done
   promotion step: copy <slug>_cleandone.png, Recycle-Bin the slug's uncleaned copy, dedupe sha256 + pHash). The MAIN
   ORDER 2026-11-16-2005 note is carried as MAIN-ORDER-2005 for the next session to verify and close; this /done
   did not act on it or mark it seen, the PT5M responder worked it concurrently and marked it seen (LEDGER 381, 382).
   CI-96 was closed by that responder wrap; read back again here (5bf0dcb ci 43924762164 failure, e76f1fc ci
   43999028949 success). Pre-flight --lf via suite gate: 4689 passed, 19 skipped, 1 setup/teardown error in
   tests/test_usm_fidelity_probe.py (passes 8/8 alone; load flake, watch).

382. DONE **2026-11-16 (session 97 wrap: CI-96 closed, DEPBRANCH-D4 opened; docs-only).**
   CI-96: the session 96 tip 5bf0dcb went red (ci 43804112760 and 43924762164, ModuleNotFoundError scipy in the veil
   pass4 tests); fixed by cd939e6 (LEDGER 381); e76f1fc ci 43999028949 + nightly 43999056088 success (read back via gh
   run list). Pre-flight: ruff clean, drift_guard 0 breaches, --lf via suite gate 1 passed. Inbox ORDER 2026-11-16-2005
   marked seen. Open: DEPBRANCH-D4 (operator delete/keep of origin dependabot/pip/pip-39ed8bde91). Next: FINAL-PASS.

381. DONE **2026-11-16 (MAIN ORDER 2026-11-16-2005 github refresh; responder-authored).**
   ORDER sha256 73cea377124580e819d98672c289655a1475056609ca66f88c656c9158c3789f MATCH MAIN outbox (3825 B). Item 3:
   cd939e6 scipy==1.18.1 hash-pinned in requirements.txt (cv-lane pin; tests/test_requirements_scipy.py, 2/4 fail on the
   old file). Item 4 path B: 9e6e10c ruff 0.17.5 (PR 9), d70d81e codeql-action 4.39.3 (PR 8); both PRs closed with
   'Applied locally as <sha>; closing.' and their dependabot/* branches deleted. Item 1: e76f1fc README rewrite, 4 badges
   HTTP 200, all repo-relative links resolve. Item 2 NA (ISSUE_TEMPLATE exists). Item 5: LW opts in to the status board;
   kit v32 not yet in the inbox (tree on v31). Suite via gate: exit 0, 4689 passed, 20 skipped. Pushed 5bf0dcb..e76f1fc;
   ci push 43999028949 success, nightly dispatch 43999056088 success (gh run watch rc 0). Left: dependabot/pip/pip-39ed8bde91
   (closed PR 7) still on origin - a deletion, DRAFT (D4).

380. DONE **2026-11-15 (session 96 wrap: CI-95, FIRSTPASS-HOLDS, GALLERYDL-CONFIG closed; docs-only).**
   CI-95: 2fbefc2 ci 43729919039 success (read back via gh run list before the session 96 push). FIRSTPASS-HOLDS: the
   4 alphacoders aspect holds approved and advanced to cleaning in c14f1fc (LEDGER 379). GALLERYDL-CONFIG restored
   (LEDGER 378). Session 96 shipped the DA logo veil from purchased clean pairs (LEDGER 370-377) and the operator's
   70-slug approval (LEDGER 379); kit v31 (323641d, LEDGER 378). Open: KITROLL-RACE - the v31 04:00 auto-roll starved
   31 min for suite memory admission and KITROLL-RESPONDER-RACE recurred; report to MAIN within the outbound cap.
   Next: CI-96, FINAL-PASS on the ~70 approved slugs, CLEAN-REST (22 cleaning-scratch slugs).

379. DONE **2026-11-15 (veil-finalize: operator order - 55 PICKS + 7 ladder + 4 manual veil slugs + 4 alphacoders holds approved as operator; docs-only).**
   OPERATOR ORDER (attended session 2026-11-15), verbatim: "they pass; process the rest; operator is not going to hand
   iopaint any; the 4 alpha coders aspects holds good. ... ladder allow". INTERPRETATION recorded: (1) the PICKS.md pick
   is the operator's choice on all 55 DA-veil slugs (pass 5 on 50; pass 4 on 284f, 286f, ahri-khanzaaiart, yunara,
   bayonetta-dm7iirw), incl. the 12 faint-residue slugs - no manual IOPaint will happen; (2) LADDER GRANT (operator,
   2026-11-15): --allow-ladder for the 7 ADR-009-refused veil slugs aidraw-2662100118, prestige-coven-xayah,
   syndra-coven, viego-the-king, aatrox (batches 1-2, LEDGER 371/372) and the-ruined-king-viego, fury-tempest-sona
   (batch 3, LEDGER 373); (3) the rest of the veil manual queue goes through the best automated method, never IOPaint;
   (4) the 4 alphacoders aspect holds take the crop the hold proposed.
   PICKS (55): PICKS.md commands verbatim (reject + submit --actor operator; PASS4 = save-working --from the pass-4
   working first), then approve --actor operator. Per slug read back: needauth sha256 == the picked working, cleandone
   sha256 == the picked working, last transition APPROVE_CLEAN actor=operator: 55 / 55.
   PASS 5 on 11 more (7 ladder + fantasy-design, 285f, ashe, 281-cleanup; scratch driver = the pass-5 driver, from each
   _cleaninitial, lw-clean venv, 4 workers): G2 outside 0 and the pass-5 mismatch rule (outside LaMa mask OR edge
   support) 0 px on 11 / 11; gate pass 9; resid fail 2 after the kappa-free retry (281-cleanup -0.027, fantasy-design
   -0.0255, mild over-removal) - viewed before | after on the ROI: veil and credit line gone, art intact, taken as the best
   automated outcome per the order. save-working --tool iopaint (--allow-ladder on the 7 granted) + submit + approve
   as operator; cand == needauth == cleandone sha256 11 / 11, actor=operator 11 / 11. ADJUDICATED: fantasy-design was
   refused by ADR-009 (prior engine clean-scan; not on the named 7) - --allow-ladder applied under order item 3 (process
   the rest, best automated method); alternative was leaving it in a manual queue the operator said will never be worked.
   Reverse if: the operator rejects that reading. ALPHACODERS (1109171, 1125535, 663779, 706844): lw_first_pass --batch
   --crop-overrides with the hold's own crop_box as offsets (top 78, top 109, left 245, top 60; dry run boxes matched),
   G1 pass 3 / flag 1 (1125535 cambi_delta 2.04 > 2), approve --actor operator (firstdone sha256 == needauth 4 / 4), then
   start-stage -> 3.Cleaning Scratch (cleaning pass not yet run on them); no Pictures _firstneedauth copy existed.
   NOT PROCESSED (not DA-veil or the method does not obviously apply; reported, not approved): caitlyn-love-confession
   (clean NEEDAUTH w0, operator-only original), purchased-pair slugs dark-cosmic-ahri, mecha-ahri, yuumi-dmax7wo (a clean
   purchased frame exists - re-source is the better path), and 15 veil-free EDITING w0 slugs (106/219-cleanup,
   akali-godly-deer, brair, dfz5w2g, dfzlox4, dfzypoo, dfzypou, dfzypp1, dgk8f8n, dragon-slayer-pantheon, image3,
   karthasbasefinal, kayle-new-splash, spirit-blossom-ahri). Next stage for the approved slugs: final pass (5.Final
   Scratch), not run for any slug yet - left as is.
   VERIFY: scan anomalies 1 -> 0 (SCRATCH_RESIDUE 259f: 4 operator hand-capture PNGs kept by GC; moved hash-verified to
   images/_operator_captures/259f/, gitignored); lw_pipeline verify ok (754 images). Hash audit of 1/2/3/4/5 stage
   folders before vs after: every pre-run image file still present by sha256 except 197 working/needauth files of the
   66 approved clean slugs (GC by design; candidates remain under ops/runtime/clean/<slug>/), 70 manifests updated, 0
   unexpected. Counts after: CLEAN_DONE 503 -> 569, clean NEEDAUTH 56 -> 1, clean EDITING 29 -> 22 (+4 alphacoders),
   first NEEDAUTH 148, first EDITING 7 -> 3. No code changed; no suite run (docs-only).

378. DONE **2026-11-15 (attended fleet-items run: FLEET-KIT v31 adopted, ANSWER, KIT-PUBLIC-GIT / PUBPATH-D1 / WATCH-SWAP checked, GALLERYDL-CONFIG restored, stale done-ritual row recycled).**
   MAIN ORDER 2026-11-14-0936 v31: inbox copy verify_main True (sha256 1296ada9...); bundle_verified True (KIT-COMMIT 8929738).
   tools/lw_kit_adopt.py adopt: ok, 25/25 sha256 equal section 1, conformance() == [], KIT_VERSION pins 30 -> 31 (4 files).
   /done command gains `fleet_done.py archive --auto` before the hand-off commit (archive skipped at 20521 B). MF-4: every
   agent file pins. The 04:00 Maint-KitRollout attempt failed (gate memory admission 31 min, no suite) and its ANSWER was
   refused by the sender (answer channel owned by the responder child - KITROLL-RESPONDER-RACE again). Gated suite this run
   (logs/kit-v31-suite-2.log): parallel 4502 passed 19 skipped + serial 183 passed 1 skipped, rc 0. ANSWER re-sent by hand.
   KIT-PUBLIC-GIT: v31 ships no public verify_kit_commit helper (grep of ops/fleet_kit: none) - stays on _git, carried.
   PUBPATH-D1: no MAIN note since LEDGER 324 changes the no-rewrite ruling (1223 W44: "No history rewrite") - HELD.
   WATCH-SWAP: tests/test_fleet_watch_swap_tripwire.py 3 passed (kit fleet_watch has no prune) - no swap.
   GALLERYDL-CONFIG: %APPDATA%/gallery-dl/config.json was absent; rebuilt from the gitignored API-Key-DeviantArt.txt
   (client-id/secret + original=false intermediary=true quality=100; no refresh-token, as before). Read back:
   lw_recover_campaign._assemble_config() sees deviantart; `gallery-dl -j` minted a public token and returned metadata.
   No operator ask needed. ops/loop/control/progress/done-ritual.json (untracked, silent since 2026-10-31, no reference)
   moved to the Recycle Bin (VisualBasic FileSystem.DeleteFile SendToRecycleBin).

377. DONE **2026-11-15 (veil-pass5: taller/wider credit box, membrane seam fix of every LaMa fill, contour profile subtraction, ring-hue metric; pass 5 as the next working on all 55 DA-veil slugs).**
   ORDER (operator review of pass 4): credit bottom-edge smudge (meramora, anime-poster-of-soraka, seraphine-by-pebano1),
   inkshadow top-left shadow + ghost lines, 122 ghosting (122_logo_1x.png frame 3 = the pass-4 column: faint outline
   lines on flat skin), hue step where the veil edge sits on background. ROOT CAUSES (measured): (1) credit font is not
   one size - the big font (A, meramora) reaches 63 px + ~3 px drop shadow under the logo foot (0.143 lh) where pass 4's
   box ended at 64 px, and its "(c)" sits ~0.72 lh from the centre where pass 4's reach was the seed's fixed 0.70; LaMa
   extended the cut glyphs (bottom smear, soraka's grey disc). (2)+(3) LaMa's ring fill comes back with a level /
   colour step at its seams - a GREEN deficit of 1-2 levels on the truth pairs (C ring a*/b* bias +0.79 / -0.67) the
   pre-pass does not have - plus a thin coherent edge profile; on 122 the lines sit at the ring seams (-4.75 / +3.5 px).
   NOT JPEG chroma blur (input chroma ratio steps within 2 px on A/B/C). FIX: tools/lw_veil_pass5.py (CREDIT_ROWS
   0.050-0.160, CREDIT_HALF floor 0.78; membrane_fill: harmonic correction from the capped, art-edge down-weighted
   boundary step; contour_profile_fix: per 32 px cell quadratic art + tent profile -5..+5 px, Tukey IRLS, 3x3 coherence
   median, cap 3 levels; seam_fix), lw_veil_credit.locate_credit(rows=, half=, seed_rows=) (defaults = pass 4; the
   reach is read in the text rows only - reading it in the taller box widened C to 1.05 lh, caught), clean_slug(pass5=True)
   / --pass5. METRIC tools/lw_veil_hue.py ring_hue_step (independent, output + coverage only): Spearman 0.986 / 0.994 /
   0.901 vs true ring chroma error on 18 injected tints per pair; veil-free floor p95 2.35 -> HUE_GATE 2.4 (reported).
   TRUTH full lane, pass 4 -> pass 5 (C held out; A/B LOO): edge +-3 ref px C 31.78 -> 32.07, A 26.96 -> 27.19, B
   30.91 -> 31.07 dB; ring deltaE C 3.04 -> 2.60; logo unchanged (36.19 -> 36.17); credit band PSNR lower (C 29.26 ->
   26.84: LaMa fills a larger box, no text on any). Rejected with numbers: wide profile (C 30.09), octant profile vs
   linear trend (C 29.59), local halo-gain refit, interior boundary harmonization (C logo 35.67), per-frame text
   detector (~15 / 55 misses). RUN 55 / 55 from source (6 workers): G2 outside 0, change_ssim max 0.871, resid
   -0.018..+0.013, gate pass 55 (pre-pass mismatch rule now outside LaMa mask OR edge support: 0 on 55); ghost lower on
   55 / 55 (median 0.53 -> 0.34), ring hue lower on 52 (median 0.97 -> 0.49), shading median 1.58 -> 1.33. VISUAL all
   55 at 3x: clean 38, faint border residue 12 (incl. 122 fainter, inkshadow top-left unchanged), worse than pass 4 5
   (credit box LaMa invention: 284f, 286f, ahri-khanzaaiart, yunara, bayonetta-dm7iirw), credit smudge 0; meramora /
   soraka / seraphine-by-pebano1 credit fixed. Saved as the next _cleanworking (dry then real, 55 rc 0); 246
   pre-existing scratch files byte-identical, 55 new = candidates, scan anomalies 0, nothing approved, never
   --allow-ladder. PICKS.md: PASS5 on 50, PASS4 on the 5 regressions. Tests tests/test_lw_veil_pass5.py (12,
   mutation-proven: 5 mutants). Doc docs/_archive/2026-11/VEIL_PASS5_2026-11-15.md.
   SUITE (fleet_suite_gate --exclusive, tools/lw_suite.py -q): parallel 4502 passed 19 skipped, serial 183 passed 1
   skipped, rc 0.
   OPEN: faint border lines on 12 (manual IOPaint); credit box could shrink on small-font lines with a reliable detector.

376. DONE **2026-11-15 (veil-pass4: static alpha field + shading metric + whole credit-line box; pass 4 as the next working on all 55 DA-veil slugs incl. 224f / bamboo-gal / 262f).**
   ORDER (operator, after pass 3): "still some off color on the veil - and the signature line needs work ... still
   after edit shading and inconsistency remaining"; follow-up: include 224f / bamboo-gal / 262f. ROOT CAUSES (purchased
   pairs at 2560, clean frame known, C held out): (1)+(2) ONE cause - the fill alpha is not a scalar: it falls top->foot
   (grid plane slope -0.033..-0.040 on A/B/C, field corr A-C 0.976, C rms vs A+B field 0.0033) and the per-frame fit
   reads it 4-11 pct low (kappa 1.040 / 1.111 / 1.084); a scalar inversion leaves top under / foot over and an e (W - J)
   tint on chromatic art. NOT chromatic (per-channel alpha within 1 pct; gains measured worse), NOT gamma (linear-light
   model rms 5.0 vs sRGB 3.5 on C, tone-dependent), no tone curve needed. (3) credit line = white fill alpha ~0.14-0.15
   + dark rim, FIXED row 0.06-0.13 logo heights under the logo, CENTRED; pass 3's seed+completion missed end glyphs and
   whole words. FIX (lw_clean_overlay PASS-4 block, lw_clean_iopaint --pass4, defaults = pass 3 byte for byte):
   pair_true_alpha_sums (builder) / build/save/load_pair_alpha_field / render_pair_ratio / pair_alpha_field_crop,
   remove_pair_edge + pair_ring_envelope(alpha_field=); tools/lw_veil_alpha_field.py builds
   ops/runtime/clean/da_veil_pair_alpha_field.npz (gitignored) from A+B ONLY (kappa mean 1.0758); tools/lw_veil_credit.py
   (row from the logo, half-width = the lane's own detection's farthest reach, mirrored, +0.12 lh; the whole box to
   LaMa). Rejected with numbers: per-glyph analytic de-blend (outline stays visible), glyph-support mask (fragments).
   METRIC tools/lw_veil_shading.py (independent; Lab plane+step across the contour per logo third): Spearman 0.91 / 0.96
   / 0.86 vs true LF deltaE on 15 injected candidates per pair; veil-free floor p95 3.17 -> SHADING_GATE 3.2 (reported).
   TRUTH C held out, full lane: logo 35.41 -> 36.19 dB, deltaE 1.86 -> 1.70 (floor 1.65), shading 1.43 -> 1.06, ghost
   0.33 -> 0.37; pre-pass LF error 1.83 -> 0.54. A not improved (lowest kappa). RUN 55 / 55 (5 workers): gates pass 55
   (5 via a kappa-free retry after a negative resid fail), outside_max_abs 0, ghost max 1.86; credit removed 55 / 55;
   border classes clean 34 / faint 20 / worse 1 (258-cleanup outline); saved as the next _cleanworking (dry run then
   real), 191 pre-existing scratch files byte-identical, 55 new = candidates, scan anomalies 0, NEEDAUTH kept, nothing
   approved, never --allow-ladder. PICKS.md: PASS4 on all 55 (+ manual IOPaint note on 258-cleanup, 224f, bamboo-gal,
   262f). Tests tests/test_lw_veil_pass4.py (12, mutation-proven). Doc docs/_archive/2026-11/VEIL_PASS4_2026-11-15.md.
   SUITE (fleet_suite_gate --exclusive, tools/lw_suite.py -q): parallel 4489 passed 19 skipped 1 failed
   (test_every_cited_docs_path_resolves: the new doc was not yet tracked) -> staged, that file re-run 3 passed;
   serial 183 passed 1 skipped.
   OPEN: local faint border lines (20 + 258-cleanup) - manual IOPaint or a local-patch lane; resid gate shares the
   edge-read bias (-0.01 on C).

375. DONE **2026-11-15 (veil-pass3: static edge correction + fine scale + bounded LaMa ring; pass 3 as the next working on 25 of the 26 non-clean DA-veil slugs).**
   ORDER (operator): one more pass for the border ghosting/artifacts, KEEP the NEEDAUTHs. ROOT CAUSES (measured on the
   purchased pairs at 2560, clean frame known): (1) TIP DOT = model fill ~0.7 px too far into the bay end (error -11..-16
   levels at sd +0.4..+1.7 px) -> dark px at the ring's inner edge, grown by LaMa; the true local edge offset is ~85 pct
   STATIC along the contour (LOO corr 0.86/0.87/0.90, p10/p90 -0.6/+0.8 ref px) and the per-frame field tracks it only at
   corr 0.66-0.79 - also the faint per-side line; (2) SCALE never refined (search steps 0.04): blood-moon at 1.08 vs a
   score peak at 1.065 (390 -> 495), fit dy/d0 at bounds; truth pairs peak at ~1.005; (3) BLOTCHES = LaMa in the 5 px ring
   along a shallow art edge smears colour tens of levels off the right pre-pass. FIX (lw_clean_overlay PASS-3 block,
   lw_clean_iopaint --pass3, default off = pass 2 byte for byte): static field (pair_true_edge_offsets builder-only,
   build/save/load_pair_edge_corr, render_pair_grid, pair_signed_distance(edge_corr=)), refine_pair_scale, ring fill
   clamped to pair_ring_envelope (edge +-0.75 px, halo +-50 pct, never narrower than pre-pass +-16 levels: tol 0 put
   261f's removed line back). tools/lw_veil_edge_corr.py builds ops/runtime/clean/da_veil_pair_edge_corr.npz (gitignored)
   from A+B ONLY (C held out). Found live: clean_slug shadowed `region` with the clamp map -> json.dumps crash; renamed.
   TRUTH full lane edge dB p2 -> p3: A 23.38 -> 26.93, B 29.94 -> 30.98, held-out C 29.19 -> 31.94, C1920 28.98 -> 31.60;
   C ghost 0.64 -> 0.38; costs: C logo -0.20 / C1920 -0.12 dB, A ghost 0.51 -> 0.63. PASS 3 (26): G2 outside 0 px 26/26,
   gate 25 pass (262f resid -0.028 not saved); visual vs pass 2: clean 7, faint line 15, still ghost 3 (224f, bamboo-gal,
   262f), worse in a patch 1 (261f); zero residue still NOT met on 19. No-save sample of 5 clean slugs: never worse (245f
   tip dot gone). STORAGE: save-working -> _cleanworking_02 x24 + blood-moon _01; 166 pre-existing scratch files sha256
   identical; scan anomalies 0; nothing approved, never --allow-ladder. Picks (gitignored)
   images/_veil_pairs/2026-11-15/PICKS.md: pass3 21, pass2 32, NEEDAUTH 2. TDD: tests/test_lw_veil_pass3.py (14; RED on
   the missing API first), mutation-proven (start-scale refine, zero field, no-op clamp, field not added, region shadow).
   Details: docs/_archive/2026-11/VEIL_PASS3_2026-11-15.md.

374. DONE **2026-11-15 (veil-pass2: border ghost root cause, edge-ghost metric, per-frame edge-profile fit; pass 2 as an ADDITIONAL candidate on 55 slugs; submit skips rejected workings).**
   ORDER (operator): one more pass on the DA-veil NEEDAUTHs for border ghosting / artifacts, KEEP the NEEDAUTHs.
   ROOT CAUSE (measured): purchased pairs A/B/C pushed through the real first-pass chain (veiled and clean preview ->
   IllustrationJaNai V3 + USM -> 2560) give lane-resolution truth. The veil edge there is ~1 px wide vs the matte's ~3 px
   ramp, 0.5-1 px OUTSIDE the matte contour, ~0.3-0.4 px off vertically, wobbles +-1 px per edge segment; the dark halo
   reaches ~20 px (black alpha 0.03-0.06 at 4-8 px) and was never inverted. Lane pre-pass residual +0.04-0.05 alpha on
   the edge, +0.01-0.02 just inside the ring, dark band outside it. Visual on the 55 current candidates: faint outline
   lines 55, dark blotch/dot at the left-arm tip 31, strong dark edge line 22.
   METRIC tools/lw_veil_ghost.py edge_ghost (per edge octant x side bin, smooth-art weighted MEDIAN of the high-pass,
   line_rms): injected errors on the truth pairs (shift/offset/halo/blur, 23 per pair) Spearman 0.92/0.98/0.95; veil-free
   floor (30 frames) median 0.19 p95 2.00 -> GHOST_LINE_GATE 2.0; halo statistic info only (floor p95 4.3); never calls a fit.
   FIX lw_clean_overlay PASS-2 EDGE PROFILE: sub-pixel signed distance, fit_pair_edge (dy, dx, d0, sigma, halo k/t;
   planar-art windows, robust log loss; a start-point "smoother half" found dy -0.03 for a true -0.4 and was replaced),
   pair_edge_offsets (per-pixel offset along the contour), remove_pair_edge (fill AND halo), ring from the fitted edge.
   overlay_prepass/clean_slug edge_fit=False default (byte-identical), --edge-fit. Truth pre-pass edge dB A 25.55->26.29,
   B 28.00->29.94, C 28.74->32.21; held-out C full lane at preview logo 34.34->34.78, edge 28.86->29.64, far unchanged.
   PASS 2 (55 = 54 NEEDAUTH + 225f): G2 outside 0 px 55/55; resid median +0.0007; ghost median 1.50 -> 0.54 (over gate
   15 -> 1); gate pass 53 (fail 262f resid -0.025, blood-moon ghost 2.12). Visual: 29 clean, 13 better but faint line,
   8 new LaMa ring blotch, 4 same/still ghost, 1 worse (blood-moon). STORAGE: save-working writes the next working beside
   a waiting needauth (lw_pipeline.py:1433; scan keeps NEEDAUTH, :467): 52 NEEDAUTH slugs carry _cleanworking_01 = pass 2,
   all 54 needauth files byte-identical after (sha256), scan anomalies 0; 225f saved + submitted. TRAP CLOSED: reject puts
   the needauth at max+1 ABOVE the pass-2 working; cmd_submit now skips REJECTed shas and refuses if all are rejected.
   Operator: approve keeps current; reject + submit takes pass 2. Nothing approved, never --allow-ladder.
   TDD: test_lw_veil_edge_profile.py (11, RED on missing API first), test_lw_veil_ghost.py (7), 2 submit cases in
   test_lw_pipeline_moves.py (RED first). OPEN: left-arm-tip dark dot (LaMa grows 2-3 dark pre-pass px at the ring's
   inner boundary), LaMa ring blotches at the right arm's bottom edge, faint top-edge line on ~13.
   Details: docs/_archive/2026-11/VEIL_PASS2_2026-11-15.md.

373. DONE **2026-11-15 (veil-gate: batch gate residual estimator replaced - colour matched filter on the pre-pass; batch 3 over 22 slugs).**
   DECISION (order, recorded): the gate must not grade the fitter with itself and must track ground truth on A/B/C.
   lw_clean_overlay.pair_residual_alpha: box high-pass (12 ref px) of the frame and of the veil signature
   r[(W - J)cov - J halo] (halo divided out at alpha_used), smooth-art weights 1/(art energy + 16), one r shared by
   R/G/B; never calls fit_pair_alpha / pair_veil_alpha_hat / _strips. pair_gate_frame: graded on the ALGEBRAIC pre-pass
   rebuilt from <slug>_iopaint_before.png, candidate-vs-pre-pass mismatch outside the LaMa mask must be 0 (post-LaMa
   read rejected: A -0.017, slope 0.74-0.87). A/B/C known errors (0, +-0.01, +-0.02, +-0.04; 21 candidates): new |err|
   median 0.0047 max 0.0069 (A -0.006, B +0.005, C +0.000 offsets; +-0.005 met on C only, missed by 0.002 on A/B);
   old step median 0.026 max 0.044 (A -0.026, B -0.009, C -0.043). 30 real arts x synthetic veil (300): new median
   0.0035 p95 0.019 max 0.027; old median 0.0125 p95 0.078. Threshold kept 0.02 = p95 of the new noise floor on 30
   veil-free / cleandone frames (16 veil-free max 0.0195). Batch 3 (15 batch-2 manual + 4 registration + 3 search-found;
   0 NEEDAUTH skipped): G2 outside 0 px 22/22 (281-cleanup no_op), gate 17 -> 15 NEEDAUTH, 2 ADR-009 refused
   (the-ruined-king-viego, fury-tempest-sona); manual 5 (225f -0.040, fantasy-design -0.026, 285f -0.025, ashe -0.023,
   281-cleanup). 225f caught. Nothing approved. tests/test_lw_veil_resid_gate.py (55). Details:
   docs/_archive/2026-11/VEIL_RESID_GATE_2026-11-15.md.

372. DONE **2026-11-15 (veil-alpha: per-frame amplitude + sub-pixel / own registration for the DA logo pair matte; batch 2 over 24 slugs).**
   lw_clean_overlay: fit_pair_alpha (zero-step fit, fill + PAIR_HALO halo model, strips 2-6 ref px both sides, smoother
   half of 15 ref px windows, bisection in PAIR_FIT_BOUNDS 0.03-0.30, clamped fit flagged), refine_pair_shift (integer
   grad-correlation grid + parabola), search_pair_registration (scale about frame centre x shift, 1/4 res);
   lw_clean_iopaint.overlay_prepass(pair_fit=True) + pair_registration (search wins at 1.25x template score; LaMa ring
   kept on the template registration); pair_fit=False = a2eb6c3 path byte for byte. Pairs A/B/C fit - oracle (W 245.1)
   +0.0039 / -0.0005 / -0.0035 (W255-equivalent vs cited 0.1435/0.1396/0.1406: +0.0006 / +0.0007 / -0.0043). Held-out C
   pre-pass 35.19 / 30.46 dB logo / edge (fixed 34.65 / 29.37); full lane 34.34 / 28.86 (fixed 34.38 / 28.89, within
   0.05 dB). The batch-1 step estimator is art-biased (-0.01..-0.04 on the purchased 2560 frames; fit -0.004). Batch 2
   (22 manual + 2 ladder slugs): G2 24/24 outside 0, gate 9 pass -> 6 NEEDAUTH, 3 ADR-009 refused; 15 manual; fits
   0.121-0.187 (median 0.154). 11 NEEDAUTH slugs with |resid| > 0.01 skipped (no clean re-submit). Registration
   "failures": 110-cleanup/122 were amplitude (1.12x zoom registered right); bamboo-gal (template dragged dx +30) and
   fantasy-design (1.2x zoom missed) fixed by own registration; 3 missed family members found (281-cleanup,
   258-cleanup, fury-tempest-sona). Nothing approved. tests/test_lw_veil_alpha_fit.py (29). Details:
   docs/_archive/2026-11/VEIL_ALPHA_FIT_2026-11-15.md.

371. DONE **2026-11-15 (veil-batch: pair-matte overlay lane over the DA logo-veil family in 3.Cleaning Scratch; docs-only).**
   Family by the lane's own presence gate (pair_veil_alpha_hat >= 0.05): 66 of 85 frames (0.088-0.223 vs -0.050..+0.034,
   no frame between); 3 purchased excluded, 63 run. Dry-run all, then clean_slug(overlay=True): 63 cleaned, G2 vs the
   original input 63/63 pass with 0 px changed outside pair coverage + LaMa mask. Batch gate (G2 + registration +
   |residual alpha| <= 0.02, the p75 of the estimator on veil-free frames): 37 pass -> 33 save-working + submit (NEEDAUTH,
   nothing approved), 4 refused by ADR-009 (prior engine; left for an operator --allow-ladder); 26 -> manual IOPaint queue
   (annotate --tool qa), 4 of them registration failures (110-cleanup, 122, bamboo-gal, fantasy-design). Finding: residual
   = frame veil step - 0.151 (median dev 0.002) -> the fixed pair alpha is the limit on upscaled firstdones; per-frame alpha
   is the next slice. Table + method: docs/_archive/2026-11/VEIL_BATCH_2026-11-15.md; crops + contact sheets gitignored
   under images/_veil_pairs/2026-11-15/batch/.

370. DONE **2026-11-15 (veil-wire: DA logo pair matte wired as the preferred veil path + LaMa edge ring; inpaint_lama mod-8 padding root cause; commit in this entry's commit).**
   Premise VERIFIED from docs/_archive/2026-11/VEIL_PAIR_RESULT_2026-11-15.md (149ce0d). Shipped: lw_clean_overlay
   save/load/register_pair_matte, pair_veil_alpha_hat/present, pair_edge_ring, remove_overlay(pair=); lw_clean_iopaint
   overlay_prepass(pair=, return_ring=) + clean_slug --overlay wiring (ring OR-ed after completion; collection seed
   dropped inside the logo box + PAIR_SEED_GUARD 12 ref px; credit line keeps its seed); tools/lw_veil_pair_matte.py
   builder. Asset ops/runtime/clean/da_veil_pair_matte.npz is GITIGNORED (third-party watermark derivative; numbers
   only: alpha 0.1511, W 245.1, 393x294 window shape), regenerated from pairs A+B by the builder. pair=None is the old
   path byte for byte. CORRECTED on the way: (1) a global strip-mean presence check read -0.03 on veiled C -> local
   median step (veiled A/B/C 0.123/0.142/0.112, clean -0.021/-0.013/-0.073, gate 0.05); (2) collection strokes in the
   algebra cost C 1.3 dB near the logo -> dropped when the pair is active; (3) ROOT CAUSE lw_clean_pass.inpaint_lama
   RESIZED simple-lama's mod-8-padded output, stretching every fill by up to 7 px on non-mod-8 ROIs -> crop; this made
   a 1-2 px ring cost 6 dB; earlier LaMa-lane numbers predate the fix. Held-out C (edge PSNR / edge hp-RMS / logo PSNR /
   residual alpha): input 24.71/5.00/21.59/0.151; old lane 21.76/8.70/23.36/0.039; new de-veil 29.37/5.09/34.65/0.0015;
   new full lane (ring 1/3) 28.89/5.74/34.38/0.0014; 0 changed px in the far region from pair+ring. Zero residue NOT
   reached: faint 1 px outline traces remain at 2x (operator crop images/_veil_pairs/2026-11-15/C_pairwire_logo_crop_*.png).
   TDD: tests/test_lw_veil_pair_matte.py (28) RED first (module missing), then green; mod8 test RED (270x401, 301x400)
   then green. Suite via fleet_suite_gate: parallel 4360 passed 19 skipped + serial 183 passed 1 skipped, rc 0 (first
   run RED only on test_docs_root_layout: the 149ce0d doc sat in docs/ root -> moved to docs/_archive/2026-11/).
   FUTURE: residual outline (step-based sub-pixel pair registration or halo term), grade on 2560 firstdones, re-run
   pre-fix LaMa-lane measurements, lw_clean_overlay_schedule still calls overlay_prepass without the pair.
   OPERATOR VERDICT 2026-11-15: PASS on images/_veil_pairs/2026-11-15/C_pairwire_logo_crop_input_prepass_lama_clean_2x.png
   (held-out C dmax7wo, full new lane; a2eb6c3), recorded in VEIL_PAIR_RESULT_2026-11-15.md "Operator verdict".

