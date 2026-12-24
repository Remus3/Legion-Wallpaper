---
description: End-of-session ritual - auto-commit any pending changes, push, do the /wrap checks, then signal "ready for /clear" so the next session starts fresh without context bloat. Use when work is wrapped and you want a clean exit.
---

> **SUBAGENT-FIRST.** The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it (`CLAUDE.md` FLEET-COMMON banner).
> - Act on the request as given. Do not stop to confirm intent: state the assumption and go on; a real fork goes to an adjudicator and its call is recorded (FLEET-COMMON item 1).
> - Check the plan against ground truth (cited file:line, git, live state) before building on it.
> - Split the work across more sub-agents only when it has independent parts on disjoint files. Each builder then works in its own worktree and one agent merges.
> - Before a merge or a "done" claim on code, the read-only `verifier` agent re-checks it.

End the session cleanly so the next one starts with a fresh context window. Run all sections in order, quietly.

**Chat output (FLEET-COMMON item 5, MAIN FLEET-KIT v3, 2026-10-03):** /done prints ONE line and nothing else: `Done ritual complete, safe to clear` - or, if a step failed, the single failure that stopped it. No banner, no review, no recap, and NEVER the hand-off or a next-session prompt. Everything the old banner carried goes into the hand-off file and the commit.

**Session checklist (FLEET-COMMON item 13, MAIN FLEET-KIT v7, 2026-10-05):** /done is run UNPROMPTED once no checklist task remains - the session does not wait for the operator to type it. Pre-flight line: every checklist task done or carried into the hand-off (an open task goes into the hand-off's `CHECKLIST:` section as `  - <ID>: <task>`, which the next session's SessionStart hook `tools/lw_checklist.py session-start` prints). The hand-off gets the `SESSION: <n+1>` line from `tools/lw_next_session.py --write` (section 6), which stamps it - never count by hand.

**The order of this document is load-bearing (2026-09-07).** The gate that licenses the push is section 7, and it is the LAST act before the push. Everything authored - code, ROADMAP, LEDGER, WAKEUP_NOTES, the hand-off file - is committed BEFORE it, so the suite grades what ships. `tests/test_done_gate.py` pins this ordering.

### 0. Pre-flight check gate - catch breakage early (NOT the binding gate)

Versioning is cheap; lost work is not. The operator never passes up a commit + push. So the DEFAULT is: always commit + push when local checks are green. Do NOT leave authored work uncommitted at session end just because a change feels small or unfinished - if it passes its checks, it ships.

This run is a PRE-FLIGHT: it exists so a broken suite is found before you spend the session's tail writing docs. It licenses the commit in section 1 and nothing else. The run that licenses the PUSH is section 7, against the fully committed tree.

- Identify the files authored this session: `git -C "<repo>" status -s`.
- Run the cheap local gate on the touched surface:
  - `python -m ruff check .` (must report ALL CHECKS PASSED)
  - `python -m py_compile <each touched .py>` (syntax - silent-crash guard per CLAUDE.md hard rule)
  - Tier-1 test slice ONLY (MAIN REPO-REVIEW perf 2.2, 2026-10-09): the tests that cover the touched modules plus `python -m pytest tests/ -q --lf` (last-failed). NO full suite here: the ONE full run per committed tree is the section-7 binding gate (`done_gate.py bind`), and the hygiene guards (smart-quote / mojibake / U+2500) run inside that full suite and in CI's `check` job, so a separate hygiene run is gone.
  - `python tools/drift_guard.py` - per-session drift guard (doc budgets / command-doc SUBAGENT-FIRST parity / memory-index integrity / counted claims / untracked authored docs / cited-SHA resolvability). Exit 0 = clean. After a version bump pass the OLD version as argv[1] to sweep stale anchors.
- Ground truth, not memory (per CLAUDE.md "Verification tiers"): run the gate FRESH this turn, read the pass/fail counts you observe now, and `ls` any test file you cite as added - never carry forward a prior or subagent-reported green. If the work came from parallel slices, the `verifier` subagent's CONFIRM is the gate, not the slice agent's claim.
- GREEN: proceed to commit (section 1).
- RED: fix and re-run. If the failure is pre-existing and unrelated to this session's work, record it in the hand-off file and commit only the green-verified authored files - never commit over a regression you introduced.

### 1. Auto-commit any pending changes

**Race guards (FLEET-COMMON 16, MAIN FLEET-KIT v12, 2026-10-08):** every commit and push in this ritual runs through the kit's per-tree git lock - `python ops/fleet_kit/fleet_gitlock.py run --owner <id> -- git commit -F <msgfile>` and `python ops/fleet_kit/fleet_gitlock.py run --owner <id> -- git push origin <branch>` - and every WHOLE-suite run through the machine-wide suite gate - `python ops/fleet_kit/fleet_suite_gate.py run --owner <id> -- python -m pytest tests/ -q` (the section-7 binding gate runs its own suite check through it). `<id>` is your claim owner; the claims hook denies a bare `git commit` / `git push` / whole suite and its deny reason names the id to pass.

- `git -C "<repo>" status -s`
- If output is empty: skip to section 2.
- Otherwise:
  - **Audit before staging**: refuse to auto-commit any path matching `*SECRET*`, `*HANDSHAKE*`, `*PIVOT*`, `*REPLY*`, `*TOKEN*`, `*KEY*`, `.env*`, `local_paths.json`, or anything that looks like credentials. If matched: leave the file uncommitted, name it in the hand-off, and go on with the rest.
  - **Frozen-file guard**: the frozen list in `CLAUDE.md` is empty today. If it names a modified path, commit that path only with its recorded adjudicated grant.
  - Stage only the changes you authored this session (`git add <specific files>`). Do NOT use `git add -A` - accidentally commits .env / runtime junk.
  - Draft a one-line commit message summarising the session's work (1-2 sentences, "why" over "what"). If multiple distinct themes: list them as bullets in the body.
  - Commit through the git lock (`fleet_gitlock.py run --owner <id> -- git commit -F <msgfile>`), with NO Claude co-author trailer - the `Co-Authored-By: Claude ... <noreply@anthropic.com>` line is banned repo-wide (CLAUDE.md hard rule, operator policy 2026-06-03). `.githooks/commit-msg` -> `precommit_gate.py --message-file` strips it if the harness appends one anyway; do not add it back.
  - If pre-commit hooks fail: fix and create a new commit (never `--amend`).

Do NOT push here. The push is section 7, after everything else this session authors has been committed and graded.

### 2. Background tasks started this session

- List anything still running (background commands, agents, monitors).
- Stop only a monitor or watcher THIS session armed for itself (useless after /clear). NEVER stop, kill or restart a running agent or task to wrap up (FLEET-COMMON banner): record it, with its progress file `ops/loop/control/progress/<task>.json`, as an open item in the hand-off instead.

### 3. Servers this session changed

- If this session changed `tools/lw_rundash.py`, `tools/lw_monitor.py` or `tools/lw_httpd.py` and that server is running, restart it and run `python tools/lw_served_probe.py`: it must read `current`.

### 4. WAKEUP_NOTES update

- This is session history. The next session starts from `LW-NEXT-SESSION.txt` (section 6), so every open item goes there.
- Append a short entry (<=20 lines) describing this session's work: commits shipped, key decisions, what's next. Don't rewrite history; just append.
- Note explicitly any blockers or things tomorrow-you should NOT redo (e.g. "fix X already shipped in <sha> - don't re-investigate").

### 4b. Living-doc sync (ROADMAP / LEDGER / CLAUDE.md / README)

Update the living docs based on what shipped this session. These are surgical edits - never full rewrites.

**ROADMAP.md**
- Find any item that shipped this session: flip its status marker from open/in-flight to DONE and append the commit short-SHA in parentheses. (ASCII markers only - the repo hard rule forbids emoji status glyphs.)
- Add new open entries for anything that's now next or in-flight.
- Do NOT touch items that are already DONE or haven't been worked on.

**Per-item completion ledger -> `docs/LEDGER.md` (NOT CLAUDE.md)**
- Append the new item entry at the TOP of the `docs/LEDGER.md` body (newest-first), in the existing entry format, then run `python tools/lw_ledger.py rotate` (keeps the newest 20; older entries move to `docs/ledger/`).
- CLAUDE.md "Active priorities" is a STATIC POINTER - do NOT add item entries to CLAUDE.md (CI size-budgeted < 60KB).
- In CLAUDE.md touch only the `### Settled` summary or a one-line product reference when relevant - never the ledger.

**README.md**
- Update only if something structural changed (new capability, new component, new agent). Light-touch: one bullet or badge line at most.
- If nothing structural changed: skip entirely - don't update the README just to say you ran /done.

Commit all touched docs with a message like `docs: sync living docs - <session-topic>`. If none needed editing, skip the commit.

### 4c. WAKEUP_NOTES archiving

Keep WAKEUP_NOTES.md to last 2-3 full sessions only. Headless spawn overhead grows linearly with file size (each `claude --print` cold-loads it).

Run the auto-prune helper:

```
python "<repo>/scripts/wakeup_prune.py" --keep 3
```

This moves any session block past the 3 most recent into `docs/history_notes.md` (newest-first, atomic write). It is a no-op when WAKEUP_NOTES already has <=3 sessions, so always-safe to run. Add `--dry-run` first if you want to preview what would move.

Manual follow-ups (only if needed):
- Compaction rule for archive entries older than 5 sessions: compress to a 1-2 line bullet (date, commit SHA, theme). The auto-prune does NOT compact - it only moves. Compact by hand once entries get stale.
- Commit whatever it moved together with the section 4/4b docs - nothing may still be uncommitted when section 7 runs.

### 5. Memory updates

- List new/modified files under `%USERPROFILE%/.claude/projects/<repo-slug>/memory/` (`<repo-slug>` = the checkout path with each `:`, `\` and space turned into `-`) since session start.
- Confirm `MEMORY.md` indexes any new memories; add if missing.

### 6. Next-session prompt - compose it and persist it (ALWAYS - never skip)

**Worktree reap first (MAIN FLEET-KIT v22, 2026-10-25):** before the hand-off is written and before the /done commit, run the kit's reaper and record its one summary line (`reap: N removed, N kept, N listed ...`) in the hand-off. It removes only a linked worktree where nothing can be lost; every other one is LISTED with its reason and stays - never `--force`, never `git branch -D`.

```
python ops/fleet_kit/fleet_done.py reap --apply
```

The hand-off file `LW-NEXT-SESSION.txt` (repo root, with its Desktop shortcut) is the ONLY continuity (FLEET-COMMON item 5). Rewrite it HERE, before the gate, because it is tracked and must be graded with everything else.

**CARRY FORWARD - never drop un-acted work.** Read the CURRENT `LW-NEXT-SESSION.txt` first. Every item in it that this session did NOT act on goes into the new file, verbatim or tighter - including when this session started on a different ask and never touched them. Drop an item only when it was DONE this session (and name what was read back to prove it) or explicitly retracted. Then add what this session opened. Source the rest from ground truth this turn, not memory: the `WAKEUP_NOTES.md` "what's next" line (section 4), the top open `ROADMAP.md` item, any blocker or do-NOT-redo, and any running agent/task from section 2 with its progress file.

Keep it self-contained - the next session boots with zero context and starts from "continue" (work the file's next action) or from whatever the operator asks; either way it reads this file first. One tight block, no preamble:

```
NEXT SESSION
------------
Task: <the single next action>
Context: <key files / endpoints / live-state to probe first>
Acceptance: <how the next session knows it is done>
CHECKLIST:
  - <ID>: <imperative task, one line - the next session's checklist, in order>
Carried forward: <every un-acted item from the previous hand-off, one line each>
Do NOT redo: <anything shipped this session that still looks open>
```

Write it with the tool - never hand-write the path:

```
python tools/lw_next_session.py --write -
```

Pipe the block in on stdin (or `--write <file>`). Writing is UNCONDITIONAL - every session, green or red. The file is tracked, so commit it with the section 4/4b docs (moved off the Desktop 2026-09-06; the Desktop keeps a SHORTCUT `Desktop\LW-NEXT-SESSION.lnk`). The `LW-` prefix stays: the tool resolves and guards the target - an optional `ops/runtime/next_session_intent.json` may name a different file, but anything that is not a bare `LW-`-prefixed filename in the repo root falls back to `LW-NEXT-SESSION.txt`. Content must be 7-bit ASCII; the tool refuses non-ASCII.

**Operator asks are GENERATED, never typed (ingest P0-1, 2026-10-04).** `--write` replaces the hand-off's `Operator asks (generated by tools/lw_ops_tasks.py ...)` block with the engine's OPEN tasks. An ask the operator must act on (physical act, password, OAuth grant) is registered with `python tools/lw_ops_tasks.py request --cap ... --subject ... --reason ... --step ... --verify-json '[...]'` - a second request for the same (cap, subject) joins the open task - and it closes only when its check exits 0 (`done <id>`, or the responder tick's `verify_pending`). Never write an operator ask into the hand-off as prose.

**Hand-off archive (MAIN FLEET-KIT v31, FI-A15, 2026-11-14):** after the write and BEFORE the commit, run the kit's archive step; it applies only at 27648 B or more (else prints `archive skipped`), moving older STATE OBSERVED blocks to `docs/handoff-archive/`. Commit the hand-off together with any archive file it wrote.

```
python ops/fleet_kit/fleet_done.py archive --auto
```

NEVER print the block, or any next-session prompt, into chat. The file and its commit are the hand-off.

### 7. Binding gate - grade the tree that ships, then push

The gate that licenses the push, and the only one. Section 0 ran before the session's doc edits existed, so what it graded is not what ships.

**Nothing may be authored between this gate and the push.** Edit a file after binding and the receipt is void: commit the edit and bind again.

- Everything from sections 1 and 4-6 must already be committed. `git -C "<repo>" status -s` must print NOTHING.
- Bind the gate:

```
python tools/done_gate.py bind
```

  It refuses (exit 2) a dirty tree, or a tree that moved while the checks ran, and exits 1 when a check goes red. Only on exit 0 does it write `ops/runtime/done_gate.json` recording the graded sha. The checks are the section-0 set run against the committed tree: `ruff check .`, `tools/lw_suite.py -q` (the whole suite as two passes: xdist `-n auto --dist loadfile -m "not serial"`, then `-n0 -m serial`; RRF-2.1), `tools/drift_guard.py`.
- Push: `git -C "<repo>" log @{u}.. --oneline` to list what is going, then `python ops/fleet_kit/fleet_gitlock.py run --owner <id> -- git -C "<repo>" push origin <branch>`. No confirmation prompt - pushing is part of the exit ritual. If the push fails on a conflict or a hook, fix the cause and push again. Only a sign-in the session cannot do goes to the operator, through `tools/lw_ops_tasks.py`.
- Prove the pushed tree IS the graded tree:

```
python tools/done_gate.py verify-push
```

  It asks the REMOTE (`git ls-remote`, never the remote-tracking cache a failed push leaves stale) and refuses unless remote == HEAD == the graded sha.
- A refusal here is never cosmetic: it means something shipped ungraded - it is the one failure line /done prints.

### 7b. GitHub CI verification

- After the push lands, confirm CI goes green for the pushed SHA:
  - `gh run list --branch <branch> --limit 1` to find the run id (gh = `%ProgramFiles%/GitHub CLI/gh.exe`; use the absolute path in older shells).
  - Do NOT block on `gh run watch` (median ~165 s, MAIN REPO-REVIEW perf 2.2). Record the run id in the hand-off; the next session (or LW-CIWatchdog, when its HALT is lifted) reads the conclusion with `gh run view <run-id> --json conclusion`.
- Record the CI result (`green | red | pending`, pending + run id when not yet finished) in the hand-off file, not in chat.
- If CI goes RED on a real test/lint failure: the single failure line is `CI red: <job> - resolve before /clear`. The binding gate (section 7) should have caught it, so a red here usually means an env-only delta - investigate before declaring the session cleanly wrapped.
- Do NOT block /clear on flaky-infra red, but do NOT silently ignore a genuine failure either.

### 8b. Session-size check (folded from /wrap)

- Find the active session jsonl: `Get-ChildItem "%USERPROFILE%/.claude/projects/<repo-slug>/" -Filter "*.jsonl" | Sort-Object LastWriteTime -Descending | Select-Object -First 1 Name, @{N='MB';E={[math]::Round($_.Length/1MB,1)}}`
- > 10 MB: record "session file > 10 MB - /clear overdue" in the hand-off file.
- > 20 MB: record it in the hand-off file as urgent - at this size compaction is lossy and the model is already degraded.

### 9. Final line - nothing else

Board render (FLEET-COMMON item 18): only when the operator asked for the board, or `ops/status_board.json` holds `"opt_in": true`. Neither is the case by default, so skip it.

```
python ops/fleet_kit/fleet_board.py render --final --session <n>
```

Last act before the chat line (FLEET-COMMON item 15, MAIN FLEET-KIT v9, 2026-10-07): once the commit and the hand-off are READ BACK, write the kit's /done marker - the signal of record the Stop hook and status surfaces validate:

```
python ops/fleet_kit/fleet_done.py mark --session <n> --status done
```

`<n>` is this session's number (the `SESSION:` line before section 6 stamped n+1). A step that stopped the ritual calls it instead with `--status failed --reason "<step>"`. The marker reads HEAD and hashes the hand-off itself; any later commit or hand-off edit invalidates it, so nothing is committed after it.

Then print exactly one line:

```
Done ritual complete, safe to clear
```

If a step failed (commit blocked, gate refused, push failed, CI red on a real failure), print instead ONE line naming the failure that stopped it, and record the detail in the hand-off file. Never print a banner, a session review, the hand-off, or a next-session prompt.

### Safety rails

- NEVER force-push, NEVER use `--amend`, NEVER skip hooks (`--no-verify`).
- NEVER auto-commit secrets, frozen files, or runtime junk.
- NEVER run `/clear` from inside the skill - it's a Claude Code built-in handled by the harness, not the model. Just print the final line and let the operator type it.
- If git push needs a sign-in: register the ask with `tools/lw_ops_tasks.py`, record it in the hand-off and finish. Don't keep retrying.
