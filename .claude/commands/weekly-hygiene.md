---
description: Weekly light maintenance pass - WAKEUP/doc-overhead relocate-only trim, memory staleness scan, and session-start anomaly triage. Lighter than /sync-all-md (which it explicitly defers). Use on a weekly cadence or when the operator asks to "run weekly hygiene".
---

> **SUBAGENT-FIRST.** The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it (`CLAUDE.md` FLEET-COMMON banner).
> - Act on the request as given. Do not stop to confirm intent: state the assumption and go on; a real fork goes to an adjudicator and its call is recorded (FLEET-COMMON item 1).
> - Check the plan against ground truth (cited file:line, git, live state) before building on it.
> - Split the work across more sub-agents only when it has independent parts on disjoint files. Each builder then works in its own worktree and one agent merges.
> - Before a merge or a "done" claim on code, the read-only `verifier` agent re-checks it.

The operator wants a LIGHT, recurring hygiene pass that keeps the hot docs and
memory honest without the cost of a full doc reconcile. This is NOT /sync-all-md
(that is a separate, heavier pass - see the DEFER list below). Run the sections
in order, make only the relocate-only / low-risk edits autonomously, and settle
each judgment call yourself, recording the call and the reason in the report.

This pass is documentation + memory hygiene. It makes NO code changes, does NOT
restart any LW service, and does NOT touch `data/`.

**Args:**
- _(none)_ -> run all sections, apply the edits, print report. Commit the doc trims when green.
- `--dry-run` (or `preview`) -> report only, zero writes.

### 1. WAKEUP_NOTES trim (relocate-only)

Keep the last 2-3 sessions at full fidelity in `WAKEUP_NOTES.md`; relocate older
session blocks verbatim to `docs/history_notes.md`. Do NOT rewrite or summarize
the relocated text.

GOTCHA: the wakeup prune splits sessions on the `---` separator. A /done that
appended a session WITHOUT the separator makes `--check` silently under-count and
WAKEUP grow unbounded - normalize separators first.

### 2. Doc-overhead trim (relocate-only)

`CLAUDE.md` is CI size-budgeted (< 60KB) and auto-loaded every turn. Verify no
per-item ledger entries leaked into it - those belong in `docs/LEDGER.md`
(append-only, newest-first). Relocate any stray ledger/wakeup detail out of
CLAUDE.md; touch CLAUDE.md itself ONLY for rule / frozen-list / Settled changes.

### 3. Memory staleness scan

Scan `%USERPROFILE%\.claude\projects\<repo-slug>\memory\` (`<repo-slug>` = the checkout path with each `:`, `\` and space turned into `-`) for
facts that reference removed or changed infra (e.g. a retired service or
endpoint, an old machine/topology, a stale file:line). For each suspect:
- HIGH confidence + low blast radius (names retired infra) -> update the file AND
  its `MEMORY.md` index line, ASCII-clean.
- Anything else -> check it against the repo or the live machine, then update it or leave it
  and say which. Copy the file to the scratch root before editing.

Memory lives OUTSIDE the repo (no git) - these edits are not committed. Verify a
claim live before editing.

### 4. Session-start anomaly triage

Re-read the session-start anomaly summary, or run `python tools/lw_facts.py`.
Classify each anomaly EXPECTED vs ACTIONABLE:
- EXPECTED (known-normal anomalies for this machine's current setup) -> note it,
  no action.
- ACTIONABLE (e.g. a Legion scheduled task `last_result != 0`) -> investigate
  root cause and fix + test it. A HALT file is an operator switch: leave it.

List what was found and what was done.

### DEFER (do NOT do in this pass)

- Full `/sync-all-md` doc reconcile (run it as its own pass when docs have drifted).
- `BACKLOG.md` edits (aspirational, read-on-demand).
- Any git-history rewrite of dated artifacts (AUDIT_*/PHASE_*).

### Output

Print a tight report: what was relocated or fixed and committed, each call made and
why, and what was deferred. If doc
trims were made and local checks are green, commit them (relocate-only, stage
just the touched docs - never `git add -A`) and push.
