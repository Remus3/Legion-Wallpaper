# Test-First Spec-to-Ship Autopilot

> **SUBAGENT-FIRST.** The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it (`CLAUDE.md` FLEET-COMMON banner).
> - Act on the request as given. Do not stop to confirm intent: state the assumption and go on; a real fork goes to an adjudicator and its call is recorded (FLEET-COMMON item 1).
> - Check the plan against ground truth (cited file:line, git, live state) before building on it.
> - Split the work across more sub-agents only when it has independent parts on disjoint files. Each builder then works in its own worktree and one agent merges.
> - Before a merge or a "done" claim on code, the read-only `verifier` agent re-checks it.

Take a spec you already have, write its tests before any code, bring it to green and ship it. `/ship-batch` picks its own work from the roadmap; this command starts from a given spec.

1. **Pin the spec.** One paragraph: behavior, inputs, expected outputs, assumptions. Take expected numbers from a measurement or a primary source, never a guess.
2. **RED.** Write the tests in `tests/`. Prefer recomputing the expected value from the formula at several inputs over a pasted constant, and cover the boundary cases (minimum, maximum, zero, saturation). Do not assert that one entity scores above another; assert the computed value. Run them and confirm they fail for the stated reason.
3. **GREEN.** The smallest change that passes. Then the tier's check from `CLAUDE.md` "Verification tiers"; a whole suite runs through `fleet_suite_gate.py`. Do not weaken an assertion to get green. If the spec legitimately moves an older pin, change it deliberately and say so in the commit.
4. **Ship.** Steps 4 to 6 of `/ship-batch`.
