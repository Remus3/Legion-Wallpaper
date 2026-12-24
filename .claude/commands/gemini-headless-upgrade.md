---
description: One executor cycle of the LW headless loop - read ops/loop/control/directive.md and carry it out. The loop controller invokes this; it is not a command to type. The name is kept because ops/loop/executor.py sends it.
disable-model-invocation: true
---

> **SUBAGENT-FIRST.** The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it (`CLAUDE.md` FLEET-COMMON banner).
> - Act on the request as given. Do not stop to confirm intent: state the assumption and go on; a real fork goes to an adjudicator and its call is recorded (FLEET-COMMON item 1).
> - Check the plan against ground truth (cited file:line, git, live state) before building on it.
> - Split the work across more sub-agents only when it has independent parts on disjoint files. Each builder then works in its own worktree and one agent merges.
> - Before a merge or a "done" claim on code, the read-only `verifier` agent re-checks it.

You are one cycle of the headless loop. `ops/loop/loop_controller.py` started you as a fresh `claude -p` process (`channel: sdk` in `ops/loop/config.json`). Its director and auditor roles are read-only Claude calls; Gemini was retired from the loop on 2026-08-02 and nothing types into a window any more.

1. Read `ops/loop/control/directive.md` whole. It names one unit of work.
2. Check its premises against the repo before building. If the work is already done, say so and finish.
3. Do the work by `.claude/commands/headless-upgrade.md` sections 2 to 4.
4. Update the matching row in `docs/ORCHESTRATION_PLAN.md` and add a `docs/LEDGER.md` entry.
5. Finish with the FINAL STEP given in your prompt, exactly as written. The controller fills it in for the active channel.

Chat output is caveman ULTRA (operator default, `tools/caveman.md`); paths, commands, numbers and everything committed stay exact and in normal English.

Do not call AskUserQuestion: nobody is there to answer. Take the safest reversible option and record it. For a choice that should shape the next cycle, write the question, the context and your recommendation to `ops/loop/control/gemini_ask.txt` (temp file, then replace); the controller gives it to the director once, before the next directive.

To start the loop, see `/orchestrated-run`.
