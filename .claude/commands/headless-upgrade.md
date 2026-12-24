---
description: Long unattended LW run - pick ROADMAP work, build it in slices, verify, commit, push and hand off without operator input. Use when the operator starts an autonomous or overnight run.
---

> **SUBAGENT-FIRST.** The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it (`CLAUDE.md` FLEET-COMMON banner).
> - Act on the request as given. Do not stop to confirm intent: state the assumption and go on; a real fork goes to an adjudicator and its call is recorded (FLEET-COMMON item 1).
> - Check the plan against ground truth (cited file:line, git, live state) before building on it.
> - Split the work across more sub-agents only when it has independent parts on disjoint files. Each builder then works in its own worktree and one agent merges.
> - Before a merge or a "done" claim on code, the read-only `verifier` agent re-checks it.

The operator is away. Take the recommended option at every choice, record it, and go on. Any tool, CLI, MCP server, app, download or install that serves the task may be used, inside the locks and protections in `CLAUDE.md`. Work only on public sites and tools or the operator's own machines, and do nothing destructive to them.

Never `--amend`, `--no-verify`, force-push, `git add -A` or `Stop-Process`. Chat output is caveman ULTRA (operator default, `tools/caveman.md`); paths, commands, numbers and everything committed stay exact and in normal English. Answer an operator's question in plain English.

### 1. Baseline

- Read `LW-NEXT-SESSION.txt`, the "Settled" list in `CLAUDE.md`, and the `## Now` section of `ROADMAP.md`.
- `python tools/lw_facts.py` prints the live state: git, tasks, pipeline, inbox.
- `gh run list --branch main --limit 3`: fix a red run before starting anything new. `gh pr list`: reconcile open PRs (bot PRs by the rule in `CLAUDE.md`).
- `python ops/fleet_kit/fleet_done.py reap --apply` removes worktrees where nothing can be lost and lists the rest.
- Slice manifest: `python tools/slice_orchestrator.py resume` first. Slices that are not committed mean this is a resume: skip the committed ones and re-verify the rest. Otherwise `init --run-id <YYYY-MM-DD-NN> --head <sha>`. `init` refuses over unfinished slices; use `--force` only to discard them on purpose.

### 2. Slices

- Work one slice at a time unless there are independent slices on disjoint files that are each large enough to pay for a separate agent. The machine lane limits (`ops/fleet_kit/fleet_lanes.py`) cap how many run at once.
- `add` each slice with its real file list, then `claim --agent <id> --files <files> --slice <S>`, then `set --id <S> --status in_progress --agent <id>`. The `set` is refused without a claim that covers every declared file. `release --agent <id>` at the end.
- Status ladder: `in_progress` -> `verified` (the verifier returned CONFIRM) -> `committed --commit <sha>`. On REFUTE set `failed` and redo the slice; never merge a refuted one.
- Merge from the repo root with `git -C "<repo>" merge --no-ff <branch>`: the shell's directory persists between calls, and a merge run from a worktree lands on the wrong branch. The slice that others depend on merges first, the docs commit last.
- For a round of several slices, run `python tools/truth_gate.py --claims <claims.json>` before the commit. Exit 2 blocks the commit and lists the slices to redo.
- Bug and data slices follow `/root-cause-fix`.

### 3. Each slice

1. `python -m py_compile <touched>` and `python -m ruff check .`.
2. Run the tests for the tier (`CLAUDE.md` "Verification tiers"). A whole suite goes through `fleet_suite_gate.py`.
3. A UI slice needs a screenshot of the rendered page and the 5-phase fixture audit before the commit; fix every MUST-FIX in the same slice.
4. Stage only the files you wrote. Commit through `fleet_gitlock.py run --owner <id> -- git commit -F <msgfile>`.
5. Update the progress file `ops/loop/control/progress/<task>.json` (FLEET-COMMON item 12).

Push in batches of verified commits. Read the CI verdict of the previous push before the next one, and fix a red run first.

### 4. Research slices

When the task is to learn from another tool, a finding must say: what the mechanism is, how it works (request, formula, state machine), whether LW already has it (cite the file), where it would go, effort and risk, and a HIGH / MED / LOW verdict. Load the live page or run the tool rather than trusting its marketing text; run a downloaded program in an isolated scratch directory. Reimplement ideas in LW's own code; never copy unlicensed code. Give each research agent the "Settled" list so it does not reopen closed topics.

Build a HIGH finding in the run when it needs no new dependency or schema change. File the rest in `ROADMAP.md` or `BACKLOG.md`.

### 5. Messages and long runs

- An operator message that is a question gets an answer and the run goes on. A message that redirects the work changes the work. A message that says stop: finish or park the slice in flight, then run `/done`.
- State lives on disk (slice manifest, progress file, commits), so the run survives a crash or a compaction. Put long outputs in a file and cite the path.
- Keep a `ROADMAP.md` entry to its grammar: `id - title - state - next action - evidence link`. Detail goes in a dated file under `docs/`.
- When no work is left, run `/done`. The hand-off file is the only continuity.
