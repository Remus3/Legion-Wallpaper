# Ship Legion Wallpaper Batch (one pass)

> **SUBAGENT-FIRST.** The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it (`CLAUDE.md` FLEET-COMMON banner).
> - Act on the request as given. Do not stop to confirm intent: state the assumption and go on; a real fork goes to an adjudicator and its call is recorded (FLEET-COMMON item 1).
> - Check the plan against ground truth (cited file:line, git, live state) before building on it.
> - Split the work across more sub-agents only when it has independent parts on disjoint files. Each builder then works in its own worktree and one agent merges.
> - Before a merge or a "done" claim on code, the read-only `verifier` agent re-checks it.

Take the next batch from `ROADMAP.md`, build it, prove it, ship it and hand off, in one pass.

1. **Pick.** The item the operator named, else the first open item in `ROADMAP.md` `## Now`, else `## Open items - High priority`. State the scope and assumptions. Check the item is still open: the ledger and git may already show it shipped.
2. **Build.** Only this batch, no drive-by refactoring. Tests first. Runtime files that something else reads are written to a temp file and then replaced. `.py` and `.md` files are ASCII with LF endings.
3. **Prove.** The tests for the touched modules until green, then the tier's check from `CLAUDE.md` "Verification tiers". A whole suite runs through `fleet_suite_gate.py`.
4. **Ship.** `python -m py_compile` and `python -m ruff check .` on the change, then commit through `fleet_gitlock.py` with a conventional subject, e.g. `feat(<area>): <batch>`. Push per `CLAUDE.md` "Session".
5. **Check it live.** If the batch touched a server (`tools/lw_rundash.py`, `tools/lw_monitor.py`, `tools/lw_httpd.py`) that is running, restart it and compare `python tools/lw_served_probe.py` with HEAD. If it touched a scheduled task, run the task once and read its record with `python tools/lw_job_health.py`.
6. **Record.** Update the `ROADMAP.md` item and add a `docs/LEDGER.md` entry with the commit and the test counts you saw. Run `/done` if this was the whole unit of work.
