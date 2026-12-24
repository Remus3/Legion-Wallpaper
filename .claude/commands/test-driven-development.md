---
name: test-driven-development
description: LW's test rules on top of the usual red-green-refactor cycle. Use when implementing logic, fixing a bug or changing behavior in this repo.
---

> **SUBAGENT-FIRST.** The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it (`CLAUDE.md` FLEET-COMMON banner).
> - Act on the request as given. Do not stop to confirm intent: state the assumption and go on; a real fork goes to an adjudicator and its call is recorded (FLEET-COMMON item 1).
> - Check the plan against ground truth (cited file:line, git, live state) before building on it.
> - Split the work across more sub-agents only when it has independent parts on disjoint files. Each builder then works in its own worktree and one agent merges.
> - Before a merge or a "done" claim on code, the read-only `verifier` agent re-checks it.

Write a failing test, make it pass with the smallest change, then clean up. For a bug, the first test reproduces the report (`/root-cause-fix` adds the sibling sweep and the data backfill). Documentation and pure configuration changes need no new test.

What this repo adds:

- **See it fail for the right reason.** A test that passes on its first run proves nothing. Mutate the code, or revert the fix, to prove that a guard binds; restore the file byte for byte and compare the sha256.
- **Hermetic.** Tests use `tmp_path` and injected state. They never read `~/.claude`, the registry or the live `images/` tree, and `tests/conftest.py` fails a suite that changes live control files.
- **Windows and Linux.** CI runs on Linux. Check `os.name` before any Windows-only call.
- **Real code over mocks.** Stub only what is slow, external or nondeterministic: models, the network, the clock. A stubbed method reached through the class needs `@staticmethod`.
- **Check the API first.** Grep every method and field a test uses before writing against it.
- **Subprocesses** pass `creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)`.
- **Names and assertions.** The test name states the behavior. Assert the result, not the calls that led to it.
- **Heavy dependencies.** torch and open_clip are absent in CI, and cv2 exists only in its own CI lane. Import them lazily and stub them in tests.

Run the tests for the module you changed; the tier in `CLAUDE.md` "Verification tiers" says when a whole suite is due, and it runs through `python ops/fleet_kit/fleet_suite_gate.py run --owner <id> -- python tools/lw_suite.py -q`. Do not repeat a run with no change in between.
