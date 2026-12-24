---
description: Reconcile every Markdown doc in the repo against a single source of canonical facts, fix cross-doc drift, refresh the README in its locked style, flag broken cross-references and orphaned/stale/deprecated .md files. Use when docs have drifted (test counts, versions, coverage) or after a run of sessions, before a doc audit, or when the operator asks to "sync all md".
---

> **SUBAGENT-FIRST.** The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it (`CLAUDE.md` FLEET-COMMON banner).
> - Act on the request as given. Do not stop to confirm intent: state the assumption and go on; a real fork goes to an adjudicator and its call is recorded (FLEET-COMMON item 1).
> - Check the plan against ground truth (cited file:line, git, live state) before building on it.
> - Split the work across more sub-agents only when it has independent parts on disjoint files. Each builder then works in its own worktree and one agent merges.
> - Before a merge or a "done" claim on code, the read-only `verifier` agent re-checks it.

The operator wants every `.md` in the repo to tell the **same story with the same numbers**. Docs drift: README says one test count, the product doc another, WAKEUP a third. This skill establishes canonical facts ONCE from authoritative sources, propagates them everywhere, refreshes the README in its locked style, and surfaces broken/orphaned docs - without rewriting history.

This is a **documentation-only** skill. It makes NO code changes, does NOT restart any LW service, does NOT touch `data/`.

**Args:**
- _(none)_ -> full reconcile, apply surgical edits, commit the docs touched, print report.
- `--dry-run` (or `preview`) -> report only, zero writes. Use first if unsure.
- `no-commit` -> apply the edits and leave them uncommitted.
- `readme` -> fast path: sections 1 + 4 + 6 + 10 only (just reconcile + rewrite the README).

Run sections in order. Surgical edits only - never full rewrites of anything except the README body (which has an explicit style contract in section 4).

---

### 1. Establish canonical facts (the whole point - do this first)

Read these authoritative sources and write the values down. Every doc must match THESE, not each other:

| Fact | Canonical source (read at runtime - never trust a doc) |
|---|---|
| Repo test count | `python -m pytest tests/ -q --co 2>$null` -> count collected; **collect, don't trust the doc** |
| Pipeline counts | `python tools/lw_pipeline.py status` and `ops/runtime/pipeline_state.json` |
| Scheduled tasks | `Get-ScheduledTask -TaskName 'LW-*'` |
| Ports | `tools/lw_ports.py` |
| Kit version | `ops/fleet_kit/MANIFEST.json` |
| Latest session + commits | `git -C "<repo>" log --oneline -15` + the top block of `WAKEUP_NOTES.md` + the highest-numbered item in `docs/LEDGER.md` |

Produce a **Canonical Facts table** in your working notes. This is the contract for sections 3-5.

### 2. Inventory the .md ecosystem

`Glob **/*.md`. Classify every hit into one bucket (exclude `python-embed/`, `node_modules/`, `.pytest_cache/`, site-packages - third-party):

- **LIVING - sync targets (surgical edits OK):** `README.md`, `CLAUDE.md` (only the one-line product reference + the `### Settled` summary - the "Active priorities" block is a static pointer, do NOT add items), `ROADMAP.md`, `BACKLOG.md`, `docs/ARCHITECTURE.md`, `docs/OPERATIONS.md`. A new living doc is added to this list.
- **APPEND-ONLY - never rewrite, never reflow:** `WAKEUP_NOTES.md` (append + prune via `scripts/wakeup_prune.py` only), `docs/history_notes.md`, everything under `docs/_archive/**`, `docs/adr/**` (ADRs are immutable - add a new ADR, never edit an old one), any dated artifact (`AUDIT_*`, `PHASE_*`, `*_2026-*`), `agents/**/charter.md`, `agents/**/reports/**`. **Only sync the living docs; never rewrite a ledger.**
- **FROZEN - do not edit (CLAUDE.md hard rule):** whatever is on the CLAUDE.md frozen list - read that list at runtime; do not assume. Read-only here.
- **INDEX:** `MEMORY.md` (index of memory files - one line per entry, <=150 chars, never write memory bodies into it) and the memory `*.md` under `%USERPROFILE%/.claude/projects/<repo-slug>/memory/` (`<repo-slug>` = the checkout path with each `:`, `\` and space turned into `-`).
- **SKILL/COMMAND specs:** `.claude/commands/*.md` (tracked - LW tracks `.claude/` in git) and the `tools/*.md` helper specs (the diagnose/caveman family) - including **this skill's own file** (see section 9 self-congruence).
- **CANDIDATE - unclassified:** anything else -> section 7 disposition.

### 3. Reconcile cross-cutting facts across LIVING docs

For every fact in the section 1 table, grep all LIVING docs for stale instances and replace with the canonical value. The usual offenders:

- **Test counts** - README ("N tests"). WAKEUP carries them too but is append-only - leave it.
- **Pipeline counts, task states, ports, kit version** - wherever a living doc cites them.

Rule: pick the phrasing already in the doc and swap only the number/version. Do not restructure sentences. If a doc rounds ("~3,000", "about two-thirds") keep the rounding unless it's now wrong.

### 4. README pass - locked style

The README keeps a fixed plain-English style. **Style contract:**

- Audience: a smart reader who is NOT this codebase's engineer. Prose paragraphs, not bullet dumps.
- Keep the current README's sections and order. Don't add sections.
- **No session changelog, no session ids, no commit SHAs, no enumerated "then we added X" history.** README describes the *current* system, not how it got here.
- Don't add tables beyond the ones it has.
- No deep cross-machine/topology specifics, no install steps - those live in CLAUDE.md / docs.
- Only the hard numbers update (tests / versions / product facts), pulled from section 1. Prose stays prose.
- "More" links must all resolve (section 6 verifies).

If the README's structural claims still match reality, only the numbers change. If something structural genuinely changed (a capability retired, a new top-level capability), update the one relevant sentence - minimally.

### 5. Per-doc congruence pass (LIVING only)

- **CLAUDE.md** - touch ONLY: (a) the one product reference line if VERSION/facts moved; (b) the `### Settled` summary if a decision changed. The "Active priorities" block is a STATIC POINTER - per-item completion entries go to `docs/LEDGER.md` (newest-first), NEVER into CLAUDE.md (CI size-budgeted < 60KB). Leave Topology / Paths / Hard rules / everything else alone.
- **ROADMAP.md** - Now+Next ledger, highest priority at TOP. Mark shipped items DONE + SHA; ensure the top reflects the latest session from section 1. Do not delete completed items (history lives elsewhere); do not rewrite older entries.
- **BACKLOG.md** - strike (`~~...~~`) anything that shipped this period with the SHA; don't reorder. BACKLOG stays aspirational.
- **docs/ARCHITECTURE.md / OPERATIONS.md** - **structural sync only.** Verify module map / endpoints / ports / task names against the actual code & CLAUDE.md. Update a line only if code changed it. These are not changelogs - don't add session notes.
- **MEMORY.md** - verify every linked memory file exists and each line is <=150 chars; if a LIVING doc fact contradicts a memory, check which one is right against the repo and correct the stale one (memory file and its index line together).
- **Lessons** - there is no `LESSONS.md`. The lesson surface is memory `feedback_*` entries plus any future dated lesson artifacts (append-only - do NOT rewrite). If a lesson schema doc ever diverges from the code that consumes it, report it - don't edit the dated artifact.

### 6. Cross-reference integrity

For every LIVING doc, extract every relative link `](path)` and every backticked file path, and verify the target exists.

- **Referenced-but-missing** -> report each (path, the doc(s) citing it). A missing ref that lives inside a session-ledger entry or other dated prose is history: report it, don't repoint it. For a missing ref in living prose: find where the target went (`git log --follow`, `docs/_archive/`), repoint or remove the reference, and list the change in the report.
- **Orphaned** -> a LIVING-looking doc that nothing links to and that isn't in the section 2 living set -> section 7.
- Broken anchors / renamed files -> list them.

### 7. Other .md - update / deprecate / complete

For each CANDIDATE (and any orphan from section 6), decide and report a disposition (then apply it):

- **Stale but live** -> reconcile facts (section 3) if it's effectively a living doc that escaped the section 2 list; recommend adding it to this skill's section 2 list.
- **Superseded / dead** -> move to `docs/_archive/YYYY-MM-DD-<reason>/` (**move, never delete**). Move it when nothing live refers to it, and list the move in the report.
- **Incomplete** (TODO/TBD/`<placeholder>`/empty sections) -> list the file + the gap; don't fabricate content to fill it.
- **Duplicate** (two docs claiming to be the source of truth for the same thing) -> name both, recommend which is canonical.

Never delete a `.md`. Quarantine is the only removal.

### 8. Append-only / history protection (hard invariant)

Before any write, re-confirm the target is in the LIVING set. If a fact is wrong in `WAKEUP_NOTES.md`, `docs/history_notes.md`, `docs/_archive/**`, an ADR, or any dated artifact: **do not fix it there.** History records what was true *then*. Note the discrepancy in the report and fix only the LIVING doc. The only sanctioned WAKEUP mutation is `python "<repo>/scripts/wakeup_prune.py" --keep 3` (idempotent; run only if WAKEUP has >3 sessions and the operator asked for a prune - otherwise just report the count).

### 9. Self-congruence

This command is one tracked file, `.claude/commands/sync-all-md.md`. If it is dirty and this pass did not edit it, diff it against HEAD and say so in the report.

### 10. Final report banner

Print exactly this shape:

```
==================================================================
  /sync-all-md - md congruence pass
==================================================================
  canonical facts    : tests=<n> pipeline=<...> tasks=<...> kit=<v>
  living docs edited : <list of files + one-line what-changed each>
  facts reconciled   : <N stale numbers/versions fixed across M docs>
  readme             : <numbers-only | +1 structural line | unchanged>
  broken refs        : <N>  (genuinely-missing only)
  orphans / stale    : <N flagged>  moved to archive: <N>
  history protected  : <N stale-in-ledger noted, not edited>
  self-congruence    : <committed clean | staged this pass | drift surfaced>
  commit             : <none | docs: sync living docs - <topic> (SHA)>
==================================================================
  Decisions taken: <broken-ref resolutions, archive moves, ...>
==================================================================
```

List the calls you made (broken references, archive moves, history discrepancies left alone) under the bottom rule. If `--dry-run`, every "edited"/"commit" line says `(preview)` and nothing was written.

### Safety rails

- Documentation only. NO code edits, NO `data/` writes, NO service restarts.
- Never rewrite history (WAKEUP / history_notes / _archive / ADRs / dated artifacts) - section 8 is non-negotiable.
- Never touch a CLAUDE.md frozen file.
- README: enforce the locked style contract; resist the urge to "polish" beyond fact reconciliation.
- Commit: stage only the explicit doc files you edited (list them by path), never `git add -A`/`.`. Conventional Commit subject (`docs: sync living docs - <topic>`) with NO Claude co-author trailer (banned repo-wide, CLAUDE.md hard rule; `.githooks/commit-msg` strips it). Never `--amend`, never force-push, never `--no-verify`.
- Every broken-reference fix and archive move is listed in the report with its reason.
- Preserve file encodings and line endings. Surgical edits - minimal diff.
