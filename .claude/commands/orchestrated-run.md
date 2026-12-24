---
description: Prepare and start the LW headless loop (ops/loop/loop_controller.py) on a multi-session program of work.
disable-model-invocation: true
---

# orchestrated-run

> **SUBAGENT-FIRST.** The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it (`CLAUDE.md` FLEET-COMMON banner).
> - Act on the request as given. Do not stop to confirm intent: state the assumption and go on; a real fork goes to an adjudicator and its call is recorded (FLEET-COMMON item 1).
> - Check the plan against ground truth (cited file:line, git, live state) before building on it.
> - Split the work across more sub-agents only when it has independent parts on disjoint files. Each builder then works in its own worktree and one agent merges.
> - Before a merge or a "done" claim on code, the read-only `verifier` agent re-checks it.

Prepare and start the headless loop on a multi-session program of work. `ops/loop/loop_controller.py` runs it: a read-only Claude director writes one directive per cycle, a fresh `claude -p` executor carries it out, and a read-only Claude auditor scores the diff. `docs/ORCHESTRATION_PLAN.md` is the work list.

ARGS (optional): the themes for this run. Default: the open items in `ROADMAP.md` `## Now` and `## Open items - High priority`.

## Steps

1. Collect the open candidates for the themes from `ROADMAP.md`, `BACKLOG.md` and `docs/LEDGER.md`. Leave out anything closed or on the "Settled" list in `CLAUDE.md`.
2. Order them by value and by how safely they run unattended. One session is one cycle. Image approvals are the operator's, so they go in the EXCLUDED section.
3. Write the sessions into the table at the top of `docs/ORCHESTRATION_PLAN.md` (ID, title, status, commit, notes). The director sees only the first `PLAN_CTX_CAP` bytes of the file, so open rows stay at the top.
4. In `ops/loop/config.json` set `max_cycles` to at least the number of sessions and make `directive_suffix` describe this run. It still carries the text of the run it was last used for.
5. Check that the config parses, the touched files compile and the suite is green. Commit and push.
6. Launch, once the operator has started a loop run (LW's loop is on hold by the operator's word of 2026-09-16, `WAKEUP_NOTES.md` top; steps 1 to 5 need no word): `powershell -NoProfile -ExecutionPolicy Bypass -File ops/loop/launch_loop.ps1 -Mode live`. `-Mode dry` tests the plumbing with no model calls.
7. Read `ops/loop/control/controller.log` and confirm a fresh `loop start dry_run=False` line.

The loop ends on NO_WORK, `max_cycles`, a hang past `cycle_deadline_sec`, two cycles with no new commit, or a file at `ops/loop/control/STOP`. It does not use this window.
