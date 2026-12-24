# /LW-Continue

> **SUBAGENT-FIRST.** The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it (`CLAUDE.md` FLEET-COMMON banner).
> - Act on the request as given. Do not stop to confirm intent: state the assumption and go on; a real fork goes to an adjudicator and its call is recorded (FLEET-COMMON item 1).
> - Check the plan against ground truth (cited file:line, git, live state) before building on it.
> - Split the work across more sub-agents only when it has independent parts on disjoint files. Each builder then works in its own worktree and one agent merges.
> - Before a merge or a "done" claim on code, the read-only `verifier` agent re-checks it.

Resume LW work after a `/clear`, crash, restart or new session.

1. Read `LW-NEXT-SESSION.txt`. Its `Task:` line and `CHECKLIST:` are the work.
2. Re-check anything the file says about live state before relying on it: `python tools/lw_facts.py`, `git log --oneline -10`, and the progress files for work that was still running.
3. Work the checklist in order. An item that waits on an operator act (an image approval, a password, a sign-in, something physical) does not hold up the ones after it: go to the next.
4. If the checklist is empty, take the first open item in `ROADMAP.md` `## Now`.
5. When nothing is left, run `/done`.
