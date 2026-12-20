# Legion Wallpaper - Operations Reference

_Living document. Full ops command set for Legion sessions. Product TBD - the
generic conventions below are live now; product-specific commands land here as
the product ships._

---

## Python interpreter

Canonical interpreter (the ONLY one to use for LW work):

```
python
```

Bare `py` is BANNED on every Legion runnable/doc surface: PEP 514 resolves it
to a pymanager runtime (`AppData\Local\Python\pythoncore-3.14-64`) with ZERO
third-party packages, so a launcher-spelled pytest run silently executes a
pytest-less interpreter (a past incident on this machine zeroed a test suite).
Always spell the canonical absolute path (quoted) in commands, hooks, docs, and
scheduled tasks. Guard test: not yet written - add `tests/test_bare_py_ban.py`
(the test suite exists as of 2026-07-17; the guard file is still absent).

Use `pythonw.exe` for background daemons and hooks (no console window). Use
`python.exe` for scripts that need stdout.

---

## Quick health check

```powershell
# Full health JSON (TBD until a producer exists - see docs/ARCHITECTURE.md)
python -c "import json; print(json.dumps(json.loads(open(r'ops/runtime/health.json').read()), indent=2))"

# Log tail (today)
python -c "import time; from pathlib import Path; print(Path('logs/'+time.strftime('%Y-%m-%d')+'.log').read_text(encoding='utf-8',errors='replace')[-4000:])"
```

HTTP health endpoints: the two read-only servers each expose `/api/health` -
run dashboard on `127.0.0.1:8900` (`tools/lw_rundash.py`) and pipeline monitor
on `127.0.0.1:8901` (`tools/lw_monitor.py`). Both are started on demand, not
supervised; the product's own health producer is still TBD.

---

## Restart LW

**Normal restart** (supervisor picks up within ~5s - supervisor is TBD, not yet
written or registered):

```
echo restart > restart_trigger.txt
```

**Verify:** read `ops/runtime/health.json` - confirm new `pid`, `alive=true`,
`last_reload_ok=true`. A restart without this read-back does not count as
verified.

**Hard fallback** (if the supervisor is also dead):

```powershell
taskkill /F /PID <pid>        # never Stop-Process - hangs MCP pipe
schtasks /Run /TN "LW-Supervisor"   # NOT YET REGISTERED - see roster below
```

**Do NOT use** `Stop-Process` or a restart .bat from an interactive shell - use
`taskkill /F /PID`.

---

## Scheduled tasks (Legion)

Naming convention: every LW scheduled task is named `LW-*`. **Four are
registered**: `LW-Wallpaper` (2026-07-18), `LW-WeeklyHygiene` and
`LW-CIWatchdog` (both 2026-08-02), and `LW-InboxResponder` (2026-09-11, **DISABLED 2026-09-20** - see its row).
A fifth, `LW-PipelineBuild`, was registered 2026-11-29 (MAIN ORDER W48 LW-3) - see its row.
Only `LW-Supervisor` is unarmed, and it is
blocked on a MISSING SCRIPT rather than on operator approval - the roster review
of 2026-08-02 settled the approvals. Do not register a row whose target file
does not exist: an armed task pointing at a missing script fails on every
trigger, silently, forever.

| Task | Trigger | Context | Description | Status |
|---|---|---|---|---|
| `LW-Wallpaper` | At logon + time trigger, repeat PT3M | <account> / LeastPrivilege | Runs `pythonw.exe tools/lw_wallpaper_rotate.py tick` - desktop wallpaper deck rotator, every image once before any repeat (LEDGER 34); each tick first syncs the best version of every library slug into the wallpaper root (`lw_wallpaper_sync.plan_library`, up to 40 copies per tick, `sync_library` in tools/lw_wallpaper_config.json) | REGISTERED 2026-07-18. Carries no `<Hidden>` element and does not need one: `pythonw.exe` has no console to show. Do not "fix" this row by analogy with the two below. |
| `LW-Supervisor` | At logon | <account> / HIGHEST | Runs `pythonw.exe ops/lw_supervisor.py` - owns the main process lifecycle, PID lock, restart trigger (supervisor script TBD) | BLOCKED ON SCRIPT - `ops/lw_supervisor.py` does not exist, so this is gated on the file, not on operator approval; registering it today arms a task that fails every logon |
| `LW-GeminiAudit` | Daily | <account> | Gemini read-only auditor pass over the repo (`tools/gemini_audit.ps1` - exists) | **DROPPED 2026-08-02 - do not register.** `gemini-removal` retired the vendor this task exists to run; the loop's auditor role now runs read-only Claude. The script stays on disk as the rollback path, so this row stays here as a record rather than being deleted. |
| `LW-WeeklyHygiene` | Weekly Sunday 04:17 | <account> | Unattended `/weekly-hygiene` pass via headless Claude (`tools/weekly_hygiene_run.ps1`) | **REGISTERED 2026-08-02** (operator direction). Verified `Ready`. Its `-Model` default was `claude-sonnet-4-6`, not a current model id - fixed to `claude-sonnet-5` in the same change, because arming a weekly task nobody watches with a stale id fails silently every Sunday. |
| `LW-CIWatchdog` | Boot + PT2M repeat (XML) | <account> / LeastPrivilege | `tools/ci_watchdog.py` - unattended headless-claude red-main CI auto-fixer, one pass per invocation. Acts ONLY on a settled `failure` (queued/pending/unavailable/not-evaluated all wait); 2 attempts per failing sha; isolated worktree; self-gates the merge on the fix branch's OWN green CI at its OWN head sha. Kill switch: create `ops\runtime\ci_watchdog\HALT` (an empty file counts) or `Disable-ScheduledTask LW-CIWatchdog` | **REGISTERED 2026-08-02** (operator direction). Verified `Ready`. |
| `LW-InboxResponder` | Time trigger, repeat PT5M, indefinite | <account> / Limited | `pythonw.exe tools/lw_inbox_responder.py --once` - cross-repo mail responder. One scan per invocation: a note in `moon_sync_inbox/` that is NEW by content digest spawns a DETACHED HEADLESS session in this repo, never the operator's window. Cold start baselines and spawns nothing; at most 3 spawns per cycle, the remainder deferred not dropped. Allowlist A1-A5 with CS's and RSC's refutations applied, deny set D1-D8, default deny. Kill switch: create `ops\runtime\inbox_responder\HALT` (an empty file counts, and it is checked before the inbox is read) or `Disable-ScheduledTask LW-InboxResponder`. Run log: `ops\runtime\inbox_responder\runs.jsonl`, append-only, one JSON object per NON-IDLE cycle (`event` is `cycle` / `halted` / `cold_start`, with a real UTC `ts`, the deferred count, and the per-note verdict + rule + `checked` so a refusal is distinguishable from a gate that could not run). An idle cycle writes NOTHING on purpose - liveness is `Get-ScheduledTaskInfo LW-InboxResponder` (`LastRunTime`, `LastTaskResult`), and 288 empty lines a day would bury the ones that carry an answer | **REGISTERED 2026-09-11** (operator direction - registering it is D5 in the responder's own deny set, so it was built, tested and left unarmed until the operator said to). Verified `Ready`; forced one run, `LastTaskResult` 0. Baseline written under supervision: 142 notes, 0 spawned. **DISABLED 2026-09-20** via `Disable-ScheduledTask LW-InboxResponder` (State `Disabled`, `Settings.Enabled` False; the HALT file is UNTOUCHED and re-arming is still the operator's call). Reason, measured that day: 2,565 of 2,565 runlog rows are `event: halted`, 100.0 percent, 0 spawns ever, over 8d 22:05:43 - the gate cannot pass while HALT is present, so each fire did no work. **Two claims in this row were WRONG and are corrected here.** (1) "An idle cycle writes NOTHING on purpose ... 288 empty lines a day would bury the ones that carry an answer" - a HALTED cycle is classified NON-IDLE at `tools/lw_inbox_responder.py:516-520` and writes a row unconditionally, so the task was writing 287.5 rows/day measured, i.e. exactly the 288 lines/day this row claims to avoid. (2) `runs.jsonl` has no size or line cap and no trim path (`grep` for `MAX_`/`_trim` finds neither), so it is UNBOUNDED: 546,558 B / 2,565 rows measured, 61.3 KB/day, ~22.4 MB/year projected. **Third correction, 2026-09-20:** "the gate cannot pass while HALT is present" was FALSE for a caller that passed `--halt`. The flag took the real switch as its argparse DEFAULT, so `--halt <a path that does not exist>` REPLACED the kill switch rather than adding one, and a probe run with it PROCEEDED while the operator's HALT sat untouched on disk (the control with no argument halted). Fixed: `halt_reason()` now consults the DEFAULT switch whatever the argv said, so an override can add a gate and can never remove one; the test seam is the module attribute, which no command line can reach. Re-measured after the fix: `--halt <absent>` and the no-argument control both report the same `halted` reason. Reverse with one command: `Enable-ScheduledTask -TaskName LW-InboxResponder`. |
| `LW-PipelineBuild` | Weekly Saturday 03:37 (XML CalendarTrigger, no Repetition) | <account> / LeastPrivilege | `pythonw.exe tools/lw_build_lane.py --run` - ONE kind=build headless slice a week for the image-pipeline tooling (MAIN ORDER 2026-11-29-1415 W48 LW-3, lane schedule). HALT first (`ops\runtime\pipeline_build\HALT`, an empty file counts), then the kit lane `pipeline-build` (`fleet_lanes.run_lane`: exclusive name, clean detached worktree), then one `lw_headless_env.spawn` (fleet_headless.spawn, bare=False, floors in hooks, `kind=build`, `writes_code=True`, governor `queued`, note `pipeline-build-slice`, 2 h timeout). The child does one TDD slice on a local `lane/pipeline-build-<date>` branch in the worktree and NEVER pushes or merges; an attended session lands it. Run rows: `ops\runtime\pipeline_build\runs.jsonl` + lw_runlog `LW-PipelineBuild`. Dry look: `--plan`. Kill switch: the HALT file or `Disable-ScheduledTask LW-PipelineBuild`. | **REGISTERED 2026-11-29** by `python tools/lw_build_lane.py --install` (interactive session; the verified MAIN ORDER naming the weekly lane schedule is the D5 authorization). Read back `schtasks /Query /TN LW-PipelineBuild /V /FO LIST`: Ready, Enabled, Weekly SAT 3:37 AM, Next Run 12/5/2026 3:37 AM, Task To Run pythonw.exe; Export reads `<Hidden>true</Hidden>`, 0 Repetition. DONE when a `kind: build` row with note `pipeline-build-slice` lands in `ops/loop/control/headless_usage.jsonl`. |

Registration commands. `LW-WeeklyHygiene` (2026-08-02) and
`LW-InboxResponder` (2026-09-11) are the lines that were actually RUN; the other
two are held until their target script exists, and `LW-GeminiAudit` is retired
outright.

`LW-InboxResponder` is registered from PowerShell, NOT with `schtasks`, and the
reason is a measured failure rather than a preference. The first published line
was a `schtasks` one-liner carrying cmd.exe's `\"` escape around a path with a
space in it. Run in PowerShell - which strips the backslashes while building the
argv - `schtasks` saw `/TR` end at the first inner quote and read the rest as
its own options:

```
ERROR: Invalid argument/option - '--once /F'
```

`Register-ScheduledTask` takes the executable and its arguments as SEPARATE
parameters, so the quoting question does not arise at all. Print the current
line rather than copying one out of this file, since it resolves the interpreter
at runtime:

```
python tools/lw_inbox_responder.py --print-register-command
```

Kill it mid-flight without touching the scheduler:

```
type nul > "ops\runtime\inbox_responder\HALT"
del "ops\runtime\inbox_responder\HALT"
```

**ALL THREE HEADLESS LANES ARE CURRENTLY DISARMED (2026-09-11, operator
direction at a session wrap; LEDGER 189 + 191).**
`ops\runtime\inbox_responder\HALT`, `ops\runtime\ci_watchdog\HALT` and
`ops\runtime\weekly_hygiene\HALT` all exist and carry a dated reason inside.
**CORRECTED 2026-09-20 - this paragraph was true for all three lanes and is now
true for two.** Measured live the same day: `LW-CIWatchdog` Ready,
`LW-WeeklyHygiene` Ready, `LW-Wallpaper` Ready, and `LW-InboxResponder`
**Disabled**. The responder was disabled deliberately after two sibling trees
refused to pair with it and no third volunteered, and because every one of its
2,566 runlog rows was `event: halted` with zero spawns ever - a task firing 288
times a day to log that it did nothing is noise, not liveness. Its HALT file is
UNTOUCHED and `Enable-ScheduledTask -TaskName LW-InboxResponder` reverses it in one
command, so the operator's configuration was not discarded. Read the row above for
that lane rather than this paragraph.

The REMAINING scheduled tasks stay REGISTERED and Ready on purpose: the HALT file
is the documented mechanism and is checked before each lane reads anything, so
unregistering would discard the operator's configuration to achieve what an
empty file already achieves. All three were PROVED halted after the switches
landed - the responder answered `{"halted": ..., "spawned": []}` and the
watchdog reported `decision.action = halt`, and the hygiene script printed its
HALT reason and exited 0 without invoking `claude` - each quoting the reason
text back, which also proves they read the file's CONTENT and not merely its
existence. The weekly-hygiene lane had NO switch before this wrap and one was
added (`tools/weekly_hygiene_run.ps1`, checked before anything is written or
spawned, empty file still halts), with arms in
`tests/test_headless_lane_kill_switches.py` pinning that the check precedes the
`claude` call. RE-ARMING IS THE OPERATOR'S CALL: delete the three files. A
session must not delete them to "fix" a lane that looks idle.

```
REM REGISTERED 2026-08-02, ARGS CORRECTED 2026-08-17.
REM -WindowStyle Hidden is LOAD-BEARING: without it powershell.exe opens a
REM console and steals focus when the task fires. The original command omitted
REM it (RC's equivalent always carried it) and so flashed every Sunday 04:17 -
REM the same defect class as the LW-CIWatchdog two-minute flash, just rare
REM enough that nobody caught it. -NonInteractive keeps an unattended headless
REM run from blocking forever on a prompt no one is there to answer.
REM The live task ALSO carries <Hidden>true</Hidden>, which schtasks flags
REM cannot express; to restore that, export the XML, insert the element and
REM re-register with /Create /XML /F. This flag form alone will not set it.
schtasks /Create /TN "LW-WeeklyHygiene" /SC WEEKLY /D SUN /ST 04:17 /F ^
  /TR "powershell -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File \"<repo>\tools\weekly_hygiene_run.ps1\""

REM BLOCKED ON SCRIPT - ops\lw_supervisor.py does not exist
schtasks /Create /TN "LW-Supervisor" /SC ONLOGON /RL HIGHEST /F ^
  /TR "\"pythonw\" \"<repo>\ops\lw_supervisor.py\""

REM REGISTERED 2026-08-02 - by its OWN tool, not by schtasks flags.
REM A bare `/SC ONSTART /RI 2` is REJECTED outright ("/RI ... not applicable for
REM the scheduled types: ONSTART, ONLOGON, ONIDLE, ONEVENT"), the same wall
REM lw_wallpaper_rotate hit, so the trigger goes through XML:
python "<repo>\tools\ci_watchdog.py" --install
python "<repo>\tools\ci_watchdog.py" --uninstall

REM Inspect without acting (prints CI state, stored attempts, halt, decision):
python "<repo>\tools\ci_watchdog.py" --status

REM REGISTERED 2026-11-29 (MAIN ORDER W48 LW-3) - by its OWN tool (weekly XML,
REM hidden, pythonw.exe). --plan prints what a slice would do without spawning.
python "<repo>\tools\lw_build_lane.py" --install
python "<repo>\tools\lw_build_lane.py" --uninstall
python "<repo>\tools\lw_build_lane.py" --plan

REM RETIRED 2026-08-02 by gemini-removal - do NOT run this
REM schtasks /Create /TN "LW-GeminiAudit" /SC DAILY /ST 03:30 /F ^
REM   /TR "powershell -NoProfile -ExecutionPolicy Bypass -File \"<repo>\tools\gemini_audit.ps1\""
```

Unregister (the kill path for anything armed above):

```
schtasks /Delete /TN "LW-WeeklyHygiene" /F
```

`LW-Wallpaper` is registered by its own tool, not by hand:

```
python "<repo>\tools\lw_wallpaper_rotate.py" install
python "<repo>\tools\lw_wallpaper_rotate.py" uninstall
python "<repo>\tools\lw_wallpaper_rotate.py" install-shortcuts
```

The two desktop shortcuts (`LW approve wallpaper`, `LW reject wallpaper`) and the
desktop right-click entries Previous / Next wallpaper and Decision-only (Approve / Reject
right-click entries retired 2026-12-20, LEDGER 433: `install-menu` deletes them)
(`lw_wallpaper_rotate.py install-menu [--check | --uninstall]`, per-user keys under
`HKCU\Software\Classes\DesktopBackground\Shell\LW*`) are described in LEDGER 429.
A click decides the picture that was on screen when it was clicked (path + sha256),
clicks queue and are worked in order under the rotation lock, and the desktop then
advances once; success is silent, a failure opens one message box. Approve on a
picture that is not waiting only advances. Reject on one sends its work back with
`lw_pipeline reject-shown` (held off the rotation until a new submit), or moves a
stale copy or the operator's own file into `_rejected\` under the wallpaper folder.
Every decision is in `ops/runtime/wallpaper_decisions.jsonl`, and
`python tools/lw_wallpaper_rotate.py undo <slug|last>` puts the newest one back
exactly (hard-linked "before" copies under `images\_undo\`).

It writes a Task Scheduler XML (`ops/runtime/lw_wallpaper_task.xml`) and
feeds it to `schtasks /Create /XML`, because bare flags cannot express the
trigger - `/RI` is rejected for `/SC ONLOGON`. Note that a `LogonTrigger`'s
`Repetition` only starts when that trigger FIRES, so the XML also carries a
`TimeTrigger` at install time; a logon-only task registers `Ready` with
`Next Run Time: N/A` and sits idle until the next logon. This applies to any
future `LW-*` task that wants a repeat from the moment it is armed.

**Exactly ONE trigger in a task may carry a `Repetition`.** Task Scheduler
runs every repeating trigger's pattern independently, so a second one halves
the real interval. Measured 2026-08-13: `LW-Wallpaper` carried `PT3M` on both
its `LogonTrigger` and its `TimeTrigger` and ticked every 1.54 min, wrapping a
468 image deck in ~12 h instead of ~23 h; `LW-CIWatchdog` had the same shape
at `PT2M`. The `TimeTrigger` owns the cadence (it resumes its pattern across
reboots on its own); the logon/boot trigger stays a one-shot kick. Audit with:

```
Get-ScheduledTask -TaskName 'LW-*' | ForEach-Object { $n=$_.TaskName; $x=Export-ScheduledTask -TaskName $n; "$n repetitions=$(([regex]::Matches($x,'<Repetition>')).Count)" }
```

Check state: `Get-ScheduledTask -TaskName "LW-*" | Select TaskName, State`
(expected today: `LW-Wallpaper`, `LW-WeeklyHygiene`, `LW-PipelineBuild` and `LW-CIWatchdog` all
Ready, nothing else).

---

## Claude agent config - what is TRACKED and what is LOCAL

Split 2026-09-06. LW tracks `.claude/` on purpose (unlike RC, which ignores the
whole directory): the hook wiring IS the gate, and an untracked gate is
unreviewable - a missing script target becomes a silent no-op that no diff
shows. The split keeps that property without publishing the operator's
environment.

```
tracked   .claude/settings.json        env + hooks. Repo behaviour only.
ignored   .claude/settings.local.json  bypassPermissions / dangerouslySkip-
                                       Permissions / defaultMode / skipDangerous-
                                       ModePermissionPrompt, permissions.allow,
                                       model, effortLevel, theme, statusLine,
                                       enabledPlugins, autoUpdates and the rest
                                       of the operator preferences.
```

The four bypass keys are identical across all five projects on this box, which
is what makes them ENVIRONMENT rather than repo configuration. The local file
takes precedence, so this machine behaves exactly as before the split; a cloner
of a PUBLIC repo no longer receives a permission-disabling default.

Enforced by `tests/test_tracked_settings_is_safe.py` (banned keys by NAME, plus
the hook wiring must still be there and every declared hook script must exist).
Validity is checked first everywhere it is read: a settings file that does not
parse registers NO hooks and warns about nothing, so it presents exactly like
hooks that do not fire.

```
python -c "import json;json.load(open('.claude/settings.json'))"
python tools/drift_guard.py --check
```
## Bot PRs (Dependabot) - merge rule

MAIN 0034 DEPENDABOT-MERGE-RULE (LEDGER 338). No bot identity ever enters
default-branch history: every commit has the operator as author AND committer.

1. Never merge a bot PR as-is (no merge commit, no rebase-merge).
2. LW uses path B only: close the PR with a one-line reason (`gh pr close <n>
   --comment "re-applied as operator commit <sha>"`) and re-apply the bump as an
   ordinary operator commit through fleet_gitlock (fleet_identity hooks active),
   pushed per policy. Close only AFTER the re-applied commit is pushed.
3. Path A (GitHub squash with the operator as author, every `Co-authored-by:`
   removed) is not used here: a server-side squash records GitHub's web-flow
   committer, which fleet_identity classes `web-merge-committer`.
4. Read-back after any merge done on GitHub: `python tools/lw_postmerge_scan.py`
   (fetches origin, scans new origin/main commits for a non-operator author or
   committer and any `Co-authored-by:` line; exit 1 on a hit). Fix a hit only with
   `ops/fleet_kit/fleet_rewrite.py` (plan, bundle, run) under MAIN 2312's scope.
5. `gh api repos/<owner>/<repo>/contributors` must list only the operator.
   Repo `allow_auto_merge` is false; no workflow merges PRs. Dependabot alerts
   and security updates stay on.

## Pre-flight before any restart

```powershell
# 1. py_compile all modified files
python -m py_compile <file.py>

# 2. Atomic write (don't hand-roll):
#    tmp.write_text(...); tmp.replace(target)

# 3. Batch related runtime edits, then restart ONCE
```

---

## Useful commands

```powershell
# Scheduled-task state (LW roster)
Get-ScheduledTask -TaskName "LW-*" | Select TaskName, State

# Hard kill (fallback only)
taskkill /F /PID <pid>

# Compile check before any restart
python -m py_compile <file.py>
```

---

## Useful file locations

| Path | What it is |
|---|---|
| `ops/runtime/health.json` | Live PID + alive flag + last_reload_ok (TBD - no producer yet) |
| `restart_trigger.txt` | Supervisor restart trigger (repo root) |
| `logs/YYYY-MM-DD.log` | Daily log (30-day retention) |
| `docs/LEDGER.md` | Append-only per-item completion ledger |
| `WAKEUP_NOTES.md` | Session hand-off notes (newest-first) |
| `docs/adr/` | Decision records |
| `moon_sync_inbox/` | Cross-repo channel with RC (gitignored on BOTH sides). RC's mirror is `<RC>\moon_sync_inbox\`. Read it at session start whenever the shared `ops/loop/slots.py` / `winmutex.py` are in play - a change to either is a joint act, never unilateral. Both sessions independently invented a channel on 2026-07-26 before finding the other's; this table entry exists so the next one does not. |

## Machine state - PowerShell 7 (standing reference)

_Relocated verbatim from WAKEUP_NOTES.md 2026-07-27. It is durable machine
reference, not session history, and WAKEUP is pruned every few sessions - a
standing reference living there gets archived by design._

- **PowerShell 7 - INSTALLED BY RC 2026-07-26. LW migration = NO-OP.**
  Authority doc: `%USERPROFILE%\Desktop\POWERSHELL_7_MIGRATION.md` (RC,
  machine-wide). Read it before touching any call site; do not re-derive.
  - Live state verified 2026-07-26: `%ProgramFiles%\PowerShell\7\pwsh.exe` =
    **7.6.4 Core**, MSI machine-scope, on machine PATH. `powershell.exe` is
    untouched 5.1 and stays forever. Side-by-side; nothing auto-switched.
  - MSI not winget: the winget manifest ships only an MSIX, whose exe path carries
    the version (breaks pinned scheduled tasks on upgrade) and whose stable-looking
    launcher is a per-user app-execution alias. Do NOT "fix" this with winget.
  - **LW has ZERO migration work.** Probed 2026-07-26: `LW-Wallpaper` executes
    `pythonw.exe` (not `powershell.exe`), so RC doc sec 4a does not apply. No LW
    `.vbs`/`.bat`/`.cmd` shim names powershell. The only authored call sites are
    `ops/loop/loop_controller.py`, `tools/precommit_gate.py`, `tools/truth_gate.py`,
    `tools/weekly_hygiene_run.ps1` - all agent/hook-invoked, none pinned to a shell
    binary that needs changing. Nothing to switch; revisit only if LW registers a
    powershell-executing task.
  - **Agent sessions stay on 5.1** (RC doc sec 4c): Claude Code's PowerShell tool
    invokes `powershell.exe` and no setting selects the binary. So KEEP WRITING
    5.1-COMPATIBLE POWERSHELL - no `&&`/`||`, no ternary, no `??`. Escape hatch if
    ever needed: `& '%ProgramFiles%\PowerShell\7\pwsh.exe' -NoProfile -File <s>`.
  - **The no-em-dash ASCII rule STANDS - do not relax it.** RC measured that PS7
    parses a no-BOM UTF-8 `.ps1` containing an em-dash with 0 errors, so that one
    5.1 failure mode is gone under pwsh. It remains LIVE anywhere `powershell.exe`
    is named explicitly, it is an independent operator style rule, and it is
    mechanically gated by `tools/precommit_gate.py`. PS7 removes a failure mode,
    not the rule.

## Operator tasks (verified asks, ingest P0-1, 2026-10-04)

An ask that waits on the operator (physical act, password, OAuth grant) is a task in
`tools/lw_ops_tasks.py`, not prose: keyed by (capability, subject), a repeat request joins
the open task, and it CLOSES ONLY when its verify argv exits 0. Log:
`ops/runtime/operator_tasks/events.jsonl` (append-only, hash-chained; an edited past event
refuses every further write). Notifications: `notifications.jsonl` beside it (file sink;
`LW_OPS_TASKS_HOLD=1` holds every send). The scheduled re-check rides `LW-InboxResponder`'s
`--once` tick (`verify_operator_tasks`; skipped while HALT is present and on `--dry-run`).
The hand-off's "Operator asks" block is generated from the open tasks by
`tools/lw_next_session.py --write`.

    python tools/lw_ops_tasks.py pending            # what is open
    python tools/lw_ops_tasks.py done physical.dac         # run its check now; exit 0 only if closed
    python tools/lw_ops_tasks.py withdraw physical.dac "why"

## Scheduled-job health (tri-state, ingest P0-4, 2026-10-04)

Each scheduled job appends ONE record per run to `ops/runtime/runlog/<task>.jsonl`
(`tools/lw_runlog.py`: task, started, ended, status ok|partial|failed|skipped, detail, pid;
rotated to `.1` past 512 KB). A job is judged by the status it RECORDS, not its exit code:
the responder records partial when its inbox is unreadable or a spawn is refused, the CI
watchdog partial on an unavailable CI read and failed on rc 1, the wallpaper tick failed
when no image was set, weekly hygiene via `Write-RunRecord` before every `exit`.
`python tools/lw_job_health.py` (read-only) prints one line per task and exits 0 healthy /
1 unhealthy / 2 could not determine; threshold = max(declared x 2, observed p90 gap x 1.5),
3 consecutive failed runs are unhealthy at once, a HALT file or a disabled task reads
HALTED. It writes `ops/runtime/job_health.json`; the rundash (8900) "Scheduled Jobs" card
reads it through `/api/jobs` and recomputes it when older than 10 minutes.

## Served-version probe (ingest P0-5, 2026-10-04)

Every `tools/lw_httpd.py` server (rundash 8900, monitor 8901) answers `GET /api/version`
with {commit, started, pid, config_hash, schema: 1} captured ONCE at bind, behind the Host guard
(sha and timestamps only - no path, no account name). `python tools/lw_served_probe.py`
asks each `lw_ports` allocation and compares with the repo HEAD: current / stale (served
commit + since + `stale_first_seen`, carried across runs) / no-commit-reported (HTML, a
missing route or non-JSON - never a guess) / down. Writes `ops/runtime/served_versions.json`.
