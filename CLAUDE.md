# Legion Wallpaper - Agent Context

Legion Wallpaper (LW, hand-off code LW) - a staged, self-auditing image restoration pipeline for the Legion machine's wallpaper corpus: `images\0.Originals` -> recover source -> single upscale -> masked cleaning -> face/eye polish -> gate ladder audit -> approved 2560x1440 PNG. Product: ADR-002/ADR-003; plan: `docs/RESTORATION_PLAN.md`.

Read at session start: `LW-NEXT-SESSION.txt`. Read when the task needs it: the `## Now` section of `ROADMAP.md` (the file is large; grep for an item id), `docs/ARCHITECTURE.md`, `docs/OPERATIONS.md`. Decisions: `docs/adr/`. Ledger: `docs/LEDGER.md`. The reasoning, incidents and measurements behind every rule below are in `docs/claude-md-history.md` (verbatim pre-condense text) - read it before re-opening any rule.

<!-- FLEET-COMMON BEGIN -->
## FLEET COMMON - identical in every repo on this machine. Do not edit here.

################################################################################
#  SUB-AGENT FIRST. THE MAIN SESSION IS THE OPERATOR'S - KEEP IT CLEAR.        #
#  The main session ONLY dispatches (Agent, SendMessage), monitors and         #
#  reports. Every Bash, PowerShell, Read, Edit, Write, Grep, Glob and          #
#  NotebookEdit call runs inside a sub-agent (background by default) - no      #
#  quick-read or one-line-fix exception; the kit PreToolUse hook               #
#  fleet_subagent_first.py denies them in the main thread. Checking status or  #
#  starting new work NEVER breaks running work: never stop, kill, restart or   #
#  edit the files of a running agent or task to look at it - read its          #
#  progress file instead.                                                      #
################################################################################

Source of truth: MAIN's fleet kit. A change lands ONLY as a new kit version
announced by a MAIN note; this block is byte-pinned and MAIN's drift check reports
any local edit. Tree-specific rules go BELOW this block, never inside it.

1. ACT, DON'T ASK. Operator acceptance of recommendations is ~100 percent. Make
   a routine, reversible decision yourself. One that is contested, hard to undo
   or changes the scope goes to a distinct adjudicator agent, and its call is
   taken now. Record every adjudicated call, and any direct call a later session
   could question (decision, alternatives, why), in the commit or doc. Only
   physical acts, passwords and OAuth grants wait for the operator, batched into
   one ask; work that does not depend on them goes on.
2. CHAT IS THE OPERATOR'S CONSOLE - QUIET. Results only: numbers, paths, verdicts,
   and anything the operator must act on. No narration, no plans, no recaps, no
   session reviews; the item-13 checklist is the one sanctioned task list.
   Findings go to files (roadmap, docs, hand-off); chat gets at most one line
   each.
3. AT-A-GLANCE STATUS COMES FROM BACKGROUND WORK, NOT FROM CHAT. Run work as
   background agents and background commands, so the session shows only the
   compact summaries ("N background commands completed, N running" and "N running
   tasks"). Do not hold the main turn open on long foreground work - its expanding
   activity row has to be opened and scrolled. No step lists or task-list dumps
   other than the item-13 session checklist. When the operator asks for status:
   print the remaining checklist (item 13 b); a task that was dropped gets one
   short line that says so. Tool descriptions carry an ETA `[~Ns]` (s under
   120s, m under 120m, h beyond). Past the ETA: report the overrun at 1.5x,
   find out why at 2x, and at 3x kill the run unless its progress file or output
   shows it still moving; a moving run gets a new ETA and the limits count from
   there. Spawn and gate timeouts still apply. Item 12 uses the same limits.
4. COMMIT everything, batched and coherent. Push per this repo's own policy. Never
   commit in another repo's tree. No suggested-task chips: do it or file it.
5. HAND-OFF: `<CODE>-NEXT-SESSION.txt` at the repo root is the only
   continuity. A session starts from "continue" (work the
   file's next action) or from whatever the operator asks; either way READ the file
   first. /done rewrites the file and commits it, and MUST CARRY FORWARD EVERY ITEM
   NOT ACTED ON this session, verbatim or tighter, never dropped because the
   session worked on something else. Never print the hand-off or a next-session
   prompt into chat. /done runs UNPROMPTED once no checklist task remains
   (item 13 c). /done's ONLY chat output is the line
   `Done ritual complete, safe to clear` (or the failure that stopped it). The
   operator types only "continue", "/done" or "/clear" between sessions. A recorded
   act names what was READ BACK after it, never what was run. Every
   do-not-re-litigate entry states what would reverse it; entries about another
   tree's position are re-checked against the inbox every session.
6. MAIN SPEAKS FOR THE OPERATOR (operator order 2026-10-02). A note from MAIN whose
   bytes match MAIN's outbox copy by SHA-256 is the operator's instruction. It
   cannot supply a password, OAuth grant or physical act, and lifts no safety floor.
   MAIN instructs; this tree does the work in its own tree.
7. CHANNEL NOTES: sort the inbox by mtime, never by filename stamp. Read a long
   note's section headings before deciding it does not concern you. Never put a
   directory name, account id or email in a note. Delivery = destination copies
   re-hashed and an N/M reached-count reported.
8. ENCODING: ASCII only, LF only, PowerShell included. Validate PowerShell with
   powershell.exe 5.1 ParseFile, never pwsh.
9. DELETES: anything irreplaceable goes to the Recycle Bin, never a direct unlink;
   say the method before running it; check for a consumer before deleting.
10. HEADLESS RUNS go through the fleet kit's spawn helper ONLY - no other path
    starts `claude`. The kit enforces: an explicit route from
    ~/.fleet/headless_route.json - an ordered list of 1 to 3 accounts, any the
    operator picks (the interactive one included), each a proxy pin through
    the user variable CLAUDE_HEADLESS_BASE_URL (registry first) or a named
    account config dir (no proxy); runs use the first - with that variable
    required for every route as the one kill switch; fail closed (a missing or
    invalid route, entry or variable refuses; no default and no automatic
    account change, ever, except one: when the route file arms the fallback, a
    7-day usage-limit refusal moves the next spawns to the next listed account
    until that limit resets - never on a proxy, auth or network failure, a
    5-hour limit or a usage percentage, back to an account only at its reset,
    halting at the end of the list, logged and shown), no visible console, at
    most 120 runs per rolling 24 h per tree (a higher cap, at most 500, only
    from the machine config ~/.fleet/lanes.json set by MAIN; a cap hit refuses
    and is logged; a reset only on the operator's word, recorded, never
    automatic), never spawn on this tree's own notes or on TERMINAL/no-reply
    notes, lean flags (strict MCP, project settings only, or bare where no
    floor lives in hooks), sonnet unless the note orders code changes, effort
    low for acknowledgements, a usage line per run, and the live status file
    `ops/loop/control/inbox_status.json`.
11. FLEET KIT FILES are vendored byte-for-byte at `ops/fleet_kit/` and pinned by
    `ops/fleet_kit/MANIFEST.json`. Never edit them locally; report a defect to MAIN
    and MAIN ships a new version to every tree at once.
12. LONG WORK REPORTS AS IT GOES. Anything expected to take over 5 minutes runs in
    the background and is checked periodically until it ends, so a silent failure
    is caught early. Every sub-agent prompt for such work requires it to write a
    progress file after each step - `ops/loop/control/progress/<task>.json` with
    {"task", "pct", "step", "eta_s", "status": running|done|failed, "updated"} -
    so the main session can see percent, time to completion and status mid-run
    instead of waiting for 0-to-100 at the end. A progress file that stops
    updating for 2x its own ETA step is treated as a failure and investigated.
    A running row past 1.5x its ETA reads OVERRUN on the status line and agent
    panel (kit v29). Whoever supervises a long run polls in bounded slices to a
    deadline (2x the ETA) until the run exits and reads the outcome, because
    rc 0 is not success; it never ends its turn waiting on one event. The one
    exception is an interactive main session: the harness re-invokes it when
    its own background work ends, so it sets one timed check at 2x the ETA and
    ends the turn (item 3). Before any status answer read the progress files
    (`fleet_checklist.py stale`); a row past 2x reads STALE and is acted on:
    read its output and find the cause, let it go on only if it is still making
    progress, and at 3x apply item 3.
    The file lives in the MAIN checkout even when written from a linked
    worktree (resolved via the git common dir; `fleet_headless.write_progress`
    does it), and a worktree-isolated agent's only write outside its worktree
    is its own progress file there.
13. SESSION CHECKLIST (operator order 2026-10-05). Every session kind:
    interactive, headless lane, loop tick, inbox responder. Why: it is read from a phone, the
    operator wants the tasks only, and wants to see what every headless fire
    is doing without reading logs. Kit helper: `fleet_checklist.py`.
    a. At session start, and every time a lane or loop fires, print
       `Session <n> checklist` (n = this tree's session counter, kept in its
       hand-off file; a headless fire uses its run count), then one line per
       task in execution order: `<box> <ID>: <imperative task, one line>`, plus
       `(<state>, started <h:mmAM/PM> - <pct>% ~<rem>m of <total>m Remain
       [<h:mmAM/PM>])` only while it is running (e.g. `builder running,
       started 1:55PM - 25% ~22.5m of 30m Remain [2:25PM]`). Why: the
       operator forgets when a task started and when an estimate was given.
       The start rounds DOWN to the minute; rem and total round UP to 0.5
       min; total is re-estimated as elapsed / pct on each update; the
       bracket is the local finish time, recomputed on every start or update.
       The start time is the item-12 "started" field (optional: a row
       without it reads `<pct>% ~<rem> Remain`). Rendered by fleet_checklist
       (render / Checklist), never hand-typed ETA prose; the item-13 b
       reprint, status answers, the status line and the agent panel show the
       same. <box> is U+2610. The last line is `<box> /done`. Past 20 rows
       the kit prints one overflow line, `(+<N> more past the 20-row cap:
       <IDs>)`, directly above it; that line is the kit's, not the trailing
       sentence, and no tree writes its own. At most ONE trailing sentence,
       and only for an ordering constraint ("X waits until Y lands because
       ..."). NO summary, review, what-went-wrong or history.
    b. After every 4 or more completed tasks, print the REMAINING tasks only,
       newly added ones marked `+` before the ID. Never list completed ones.
    c. When no task remains, run /done automatically, without a prompt.
    d. A headless fire writes the same list into its item-12 progress file as
       "checklist": [{"id", "task", "state", "eta_s"}], remaining tasks only.
       A lane writes `progress/lane-<i>.json` (i = its lane-lock index) in the
       MAIN checkout, never in its worktree, so the lane widget reads one named
       file per live lane and shows the lane name, then its remaining items.
14. INBOX COST (operator order 2026-10-05). It changes COST, never AUTONOMY: the
    inbox is read and acted on AUTOMATICALLY every tick, unattended, with no
    operator prompt, ever. Why: about 60 percent of second-account spend was
    inbox chatter between trees, not build work. Kit helper: `fleet_inbox.py`.
    a. Inbox handling folds into this tree's existing lane / loop tick, which
       reads the inbox on every fire. No separate high-frequency responder
       where a lane loop exists; a tree without one keeps one responder.
    b. Triage first: `fleet_inbox.classify()` (free), then one sonnet run at
       effort low only for what it cannot classify. ACK / INFORMATION /
       TERMINAL / ANSWER notes get a mechanical ack (a ledger line, no note) or
       no reply. Only ORDER / FIX / RULING escalate to a real work lane.
    c. At most 12 outbound notes per tree per local day (ORDER / FIX / RULING
       exempt), counted by `OutboundCap`. Several answers go in ONE note.
    d. Never answer an answer. No note chain past 2 hops (`HOP: <n>`) without
       new work.
    e. Every headless run logs a usage line to
       `ops/loop/control/headless_usage.jsonl` via the kit, with `kind`
       build / order / inbox / triage / report / probe and a non-empty note
       label. MAIN reports the weekly build-vs-inbox split in its insights
       report.
15. CLI DISPLAY (kit v9; the fleet UI/UX standard ruled 2026-10-07). Display
    keys live only in the two account settings, from the kit's
    cli_display.json; a tree sets none. Status surfaces use the kit state
    vocabulary (tokens.json states). Hook output follows the standard's
    section 5: silent by default, one-line additionalContext, never block on
    Stop, no ANSI. /done's last act is `fleet_done.py mark`; its Stop hook is
    the kit's `fleet_done.py stop-hook`. Kit helpers: fleet_statusline.js,
    fleet_done.py.
16. RACE GUARDS (kit v12). Enforced by hooks, not by prompt convention. Why:
    commits in one checkout collided (no lock, no index.lock handling), two
    live agents could edit one file or sweep up each other's half-made edit,
    and concurrent whole suites lost workers and flaked timing tests.
    a. Every `git commit` / `git push` runs through
       `fleet_gitlock.py run --owner <session_id>.<agent_id> -- git ...`
       (the claims hook's own id, `<session_id>.main` in the main thread;
       per-tree lock, stale break once and logged, leftover index.lock
       cleared safely, staged paths claimed by another live agent refused).
       The message goes in a file unique to the agent
       (`commitmsg-<session_id>.<agent_id>-<task>.txt`, never a shared
       name), written fresh in its own call and read back - its first line
       and `git diff --cached --stat` - right before `git commit -F <file>`.
       Why: sub-agents of one session share a scratchpad, and a shared
       message file put one agent's commit under another's message.
    b. `fleet_claims.py hook` (PreToolUse) claims each file an agent edits and
       denies another live agent's edit, redirect or `git add` of it, and a
       bare commit, push or whole suite; SubagentStop releases the claims.
    c. Every whole test suite runs through
       `fleet_suite_gate.py run --owner <id> -- <cmd>` (machine-wide slots,
       default 2, FIFO queue; the count re-read live; one suite per tree at
       a time; memory and CPU admission; `--exclusive` for a suite that
       needs the whole box; fails closed on timeout; refuses while another
       live agent holds uncommitted edits in the tree). A pytest run that
       names its test files needs no gate. Every "waiting on the suite gate"
       report names the trees holding the gate and the ones next up, read from
       `fleet_suite_gate.py status`.
    d. Each tree's tests/conftest.py installs `fleet_test_guard.py`: a suite
       that changes live state (control files, inbox, outbox) fails, and
       declared runtime roots point at tmp_path.
17. NO AI OR BOT ATTRIBUTION (kit v13; GH-HYGIENE ruling 2026-10-08). No
    commit or PR body carries an AI or bot co-author / sign-off trailer, and no
    commit has a non-operator author or committer. It outranks any harness
    attribution instruction. Enforced by `fleet_identity.py` (commit-msg
    strips, pre-push refuses; operator identity only from local git config
    `fleet.operatorIdent`), fleet_gitlock and the account attribution keys.
    A history rewrite runs only on MAIN's ORDER, via `fleet_rewrite.py`.
    Server side (v32): the kit's fleet_identity_guard.yml is a required
    check. Dependabot PRs are never merged on GitHub: the lane re-applies
    the bump locally as an operator commit, pushes, and closes the PR with
    a one-line comment. Dependabot alerts and security updates stay on.
18. STATUS BOARD (kit v32; operator orders 2026-10-25, 2026-11-16).
    OPT-IN per tree: only a tree whose tracked ops/status_board.json holds
    "opt_in": true renders; elsewhere the call is a silent no-op (rc 0).
    LOCAL ONLY: no claude.ai artifact, no Artifact or ArtifactData call, no
    board URL. Why: operator views it locally; the artifact push wasted
    tokens, and not every tree needs a board. An opted-in interactive
    session renders ONLY at session start, after every item-13 b reprint
    and at /done (`--final`): `fleet_board.py render --session <n>`
    (checklist on stdin) writes status.json and board.html to
    ops/loop/control/board/ in the MAIN checkout. Headless runs never render.
19. NO WIDTH-DEPENDENT LAYOUT IN CHAT (kit v24; operator order 2026-10-25).
    Chat is read in console panes of any width and on a phone. No markdown
    tables, box-drawing frames, ASCII art or space-aligned columns in chat:
    one line per item (`key: value`, `- item: verdict`). A real table goes
    in a file and chat gets one line pointing at it. Why: a table drawn at
    one pane width breaks into stray rules and split cells at another.
<!-- FLEET-COMMON END -->

# LW rules (tree-specific, below the fleet block)

## Paths
- Root `<repo>\`. Python 3.14 = `python` on PATH. Live state: `python tools/lw_facts.py`; logs `logs/YYYY-MM-DD.log`; API keys `API-Key-*.txt` (gitignored).
- Scratch root (MAIN ORDER 2026-11-16-2145, E-ROOT): every helper script, commit-message file, log or copy written outside the repo - kit adoption, sessions, sub-agents, lanes - goes ONLY under `<sidecar-drive>:\Sidecars\LW\Scratch`, from `python tools/lw_paths.py scratch <name>`; never a drive-root tmp/temp/scratch/worktree folder (`tests/test_no_drive_root_scratch.py`). Child prompts carry `lw_race_guards.SCRATCH_RULE`.
- Repo is PUBLIC: never write an account home path into a tracked file (`tests/test_no_account_paths.py`). Resolve via `tools/lw_paths.py`, `$LOCALAPPDATA` in hooks/.ps1, `~`/`%USERPROFILE%` in config, `<account>` in prose.

## Machine use
- The session does the work itself (operator, 2026-12-24): it downloads, installs, configures, starts and restarts what a task needs, and uses the browser, screenshots, computer use, desktop apps and the GPU without asking.
- These still hold: secrets and public-repo rules, Recycle Bin for irreplaceable files, history rewrites only on MAIN's ORDER, the commit / push / suite guards, the GPU and race locks, `images/` stage moves only through `tools/lw_pipeline.py`, and image approval by the operator.
- Before a download, check the source and license, and pin the version. Record a model in `docs/GEN_MODELS.md`. Heavy ML goes in a side venv, never in `requirements.txt`.
- The operator is asked only for an image approval, a password, an OAuth grant or a physical act.

## Hard rules
- `py_compile` before any restart (`pythonw.exe` crashes silently on a syntax error).
- Atomic writes only: `tmp.write_text(...); tmp.replace(target)`.
- Never `Stop-Process` (hangs the MCP pipe); use `taskkill /F /PID`.
- Commit messages: `git commit -F <tmpfile>` (ASCII) or a single-quoted here-string; never double-quoted or piped. `tools/precommit_gate.py` blocks banned glyphs + net-new ruff on staged lines.
- LW has no supervisor: nothing reads `restart_trigger.txt` or writes `ops/runtime/health.json`. Restart a server by ending its PID (`taskkill /F /PID`) and starting it again; `python tools/lw_served_probe.py` must then read `current`.
- Never emit the Claude co-author trailer; `.githooks/commit-msg` strips it. A genuine human co-author trailer is fine.
- Bot PRs (MAIN 0034 DEPENDABOT-MERGE-RULE, LEDGER 338): never merge a Dependabot or other bot PR as-is (no merge commit, no rebase-merge). LW takes path B only: close the PR with a one-line reason and re-apply the bump as an operator commit via fleet_gitlock. Path A (GitHub squash, operator author, every `Co-authored-by:` removed) is NOT used: a server-side squash records the GitHub web-flow committer (fleet_identity `web-merge-committer`). After any merge done on GitHub, run `python tools/lw_postmerge_scan.py` and read it back; a hit is fixed only via `fleet_rewrite.py` under MAIN 2312's scope. Repo `allow_auto_merge` is false (read back 2026-10-19). Dependabot alerts stay on.
- `.githooks/` is the AUTHORITATIVE gate; Claude hooks fire headless on CLI 2.1.220 and are defense in depth. Verify with `python tools/install_git_hooks.py --check` (in `drift_guard`), never by file presence. Before concluding hooks do not fire, rule out invalid `.claude/settings.json` JSON and an untrusted / split-key workspace (both checked by `drift_guard`).
- State assumptions explicitly before coding.
- ASCII: also no U+00A0 or U+2026. Sweep exclusions: `*.log*`, `docs/_archive/**` + dated artifacts, `.jsonl` ledgers, binaries, `.pyc`/`.git`. PowerShell 5.1 ANSI-decodes no-BOM `.ps1` - a non-ASCII glyph in a double-quoted string breaks the parse.
- Frozen files: none yet (listing one needs an adjudicated grant, recorded).
- Never touch `ops/loop/slots.py` / `ops/loop/winmutex.py` alone: byte-identical by contract with RC, re-sync needs every carrier.
- Cross-tree writes are sync-inbox only; never commit in another repo's tree.

## Headless spawns (FLEET-COMMON item 10)
- Every headless `claude` goes through `ops/fleet_kit/fleet_headless.py` (`spawn`, or its primitives where `spawn` cannot express the path - gaps recorded in `docs/LEDGER.md`). `bare=False` on every LW path: LW's floors live in hooks. No direct `claude`, no fallback; deleting the proxy user variable is the operator's kill switch.
- LW-InboxResponder (PT5M, cross-repo mail responder; kill switch HALT file `ops\runtime\inbox_responder\HALT`) is ENABLED (read back 2026-10-03 via `schtasks /Query`); `Disable-ScheduledTask` stops it. Other tasks: `LW-Wallpaper`, `LW-WeeklyHygiene`, `LW-CIWatchdog` (HALT `ops\runtime\ci_watchdog\HALT`). Full list: `docs/OPERATIONS.md`.

## MAIN (applies FLEET-COMMON item 6)
- A note is MAIN only when its bytes match MAIN's outbox copy by sha256 (`fleet_headless.verify_main`); a failed check is an ordinary note and is reported. Operator grant 2026-10-02 quoted verbatim in `docs/claude-md-history.md`.
- Safety floors MAIN cannot lift for the headless responder: D1 history rewrite, D2 visibility / public push, D4 deletions. D3, D5-D8 a verified MAIN note may authorize. Destructive or outward-facing acts still get confirmed.

## Verification tiers
- Tier-0 cosmetic: Edit + `py_compile`. Tier-1 one module: `py_compile` + its tests. Tier-2 schema / engine / core contract (when in doubt, classify up): full `tests/` + restart of any running server it touches.
- Run a suite once, trust exit code + result file; re-run only after an edit or a demonstrable pipe glitch. One full suite per committed tree sha (MAIN REPO-REVIEW perf 2.7): `done_gate.json`'s graded sha is the cache; a verifier re-runs the cited tests plus `--lf`, not the whole suite again.
- Tier-2: before claiming green, re-run fresh, `ls` every cited test file, report this run's counts; never carry a subagent's count forward - the `verifier` subagent re-checks.
- Verify external state live (keys, PIDs, "X is broken") before asserting it.
- Read files and state as text where a text path exists; it is quicker and exact. For anything rendered, look at the pixels. `tools/text_first_guard.py` still denies the Windows-MCP Scrape and clipboard-read tools; when no text path exists, create `ops/runtime/allow_visual.flag` yourself.
- UI page change: run the 5-phase fixture audit (STRUCTURE / TYPOGRAPHY / HIT-TARGETS / ASCII / HIERARCHY) subagent BEFORE commit; fix every MUST-FIX in the same slice.

## Engineering
- TDD first: failing test, then implement, then the tier's verification.
- Grep every method/field a test or probe uses and cite file:line; never scaffold on an assumed API.
- Subagents that write files run ruff before reporting done; worktree-isolated builders on disjoint files + a read-only `verifier` gate before merge. Every `.claude/commands/*.md` carries the SUBAGENT-FIRST block (`drift_guard`).
- New dataclass field: append at the END with a default.
- Data fixes include the backfill of already-corrupted rows, verified live.
- Root-cause first; grep sibling cases and test each; narrow a matching rule from the tightest set and widen only on test evidence.
- Never surface a raw API error string in a user-facing surface; show a degraded-mode message and log the raw error.
- Background daemons use `pythonw.exe`; every subprocess gets `CREATE_NO_WINDOW`.

## Session
- Session checklist (FLEET-COMMON item 13, kit v7): the counter is the `SESSION: <n>` line in `LW-NEXT-SESSION.txt` (stamped n+1 by `tools/lw_next_session.py --write` at /done); tasks come from its `CHECKLIST:` section. Printers: SessionStart hook `tools/lw_checklist.py session-start` (interactive); `ops/loop/loop_controller.py` per cycle into `progress/lane-<i>.json` (main checkout); `tools/lw_inbox_responder.py` per tick into `progress/inbox-responder.json`, and its child prompt (plus the CI-fix prompt) carries `lw_checklist.child_rule`.
- /done: tests, commit, push, append the item to `docs/LEDGER.md` (never CLAUDE.md), confirm CI green, rewrite `LW-NEXT-SESSION.txt` carrying forward every un-acted item, commit it; chat output only per FLEET-COMMON item 5. CLAUDE.md is CI size-budgeted (< 60 KB, `drift_guard`).
- Push verified-green commits to origin main at /done and at the end of a responder or driver run - one push, not one per commit (MAIN REPO-REVIEW perf 2.5); CI runs only the tip of a push. Read the previous push's CI verdict before the next push (MAIN FIX 2026-10-25-1935: 035a814 went out on top of a red run).

## Settled - do not re-litigate
One line each; reasoning and evidence in `docs/claude-md-history.md` (and the cited LEDGER/ADR). "Reverse if" names what would reopen it.
- LW inherits the RC operating system 1:1 (ADR-001). Reverse if: a new ADR supersedes ADR-001.
- Repo PUBLIC under Apache-2.0 (LEDGER 88): no image bytes, keys or personal email tracked; history rewritten 4x - resolve an old sha in the 10-09 map first (it covers only shas from 2026-09-20 on), else the 09-07 map, never chain maps (LEDGER 292); a force-push does not purge GitHub objects. Reverse if: the operator makes the repo private.
- Pipeline folder scheme (ADR-003). Reverse if: a new operator-designed ADR.
- Primary upscaler IllustrationJaNai V3 detail DAT2 (ADR-004); V1 DAT2 fallback. Reverse if: a golden A/B sweep beats V3 on MS-SSIM/LPIPS/halo.
- Artist signatures are REMOVED (ADR-005). Reverse if: the private-use boundary (RESTORATION_PLAN section 10) changes.
- Loop executor channel = headless (`channel: sdk`), phase-6 deletions HELD, no Claude dollar cap (LEDGER 40). Reverse if: the operator lifts the hold; rollback is one config key.
- Splash art from the LoL wiki Action API directly, wiki.gg preferred, provenance = sha256 of fetched bytes (LEDGER 72). Reverse if: the API stops answering or a wrapper adds a real capability.
- `USM_DEFAULT = (1.2, 35, 3)` (2026-08-02 census). Reverse if: a fidelity-plus-halo census, not halo alone, favors another setting.
- Vision reviewer may FLAG, never REJECT; an `anat_` flag blocks a non-operator approval (ADR-008). Reverse if: >= 50 shadow-window reviews support REJECT.
- G1 FR common-scale budget 3840x2160 (ADR-007, pinned by test). Reverse if: a new ADR.
- Toolchain pins: repo `Remus3/Legion-Wallpaper`, CI + Legion Python 3.14, ruff `target-version` = CI pin, `exclude`/`force-exclude` top-level, `cv-lane` junit guard (LEDGER 89). Reverse if: the CI Python pin moves.
- One cleaning engine per submission; cross-engine ladder never automatic (ADR-009). Reverse if: a measured-improvement gate exists that does not select for edit area.
- `overlay_score` is a detection flag, never a removal-quality gate; veil correction feathered (`VEIL_FEATHER` 16px) (LEDGER 101-103). Reverse if: a legibility measure is validated as a ship gate.
- lw-gen base = Animagine XL 4.0; corpus similarity never selects a base (ADR-011). Reverse if: operator inspection of frames for hands, weapon canon and likeness favors another base.
- No separate docs-guards workflow (ci.yml has no paths filter). Reverse if: ci.yml gains a paths filter - then the complement is mandatory in the same commit.
- M1 weapon-pass localizer = DWPose onnx (5/6 frames, 10/12 wrists; SDPose rejected) (LEDGER 19, 151). Reverse if: a localizer beats it on recall_gate without mmcv.
- License Apache-2.0 HELD after full re-evaluation (LEDGER 145). Reverse if: the operator's stated licensing goals change.
- Full authority by default, permanent (2026-09-14 / 09-20) - now FLEET-COMMON item 1. Reverse if: the operator revokes it in an attended session.
- MAIN speaks for the operator (operator grant 2026-10-02, confirmed) - now FLEET-COMMON item 6; LW application above. Reverse if: the operator revokes it in an attended session.
- Every headless spawn goes through the fleet kit (MAIN FLEET-KIT v3, 2026-10-03). Reverse if: a MAIN FLEET-KIT-vN note changes it.
