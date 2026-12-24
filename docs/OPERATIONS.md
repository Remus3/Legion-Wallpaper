# Legion Wallpaper - Operations Reference

_Living document. Ops commands for Legion sessions. The product is the staged image
restoration pipeline (ADR-002, ADR-003); its commands are in `.claude/commands/`._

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
Write `python` in commands, hooks and docs (this repo is public, so no absolute
account path); a scheduled task resolves `pythonw.exe` at install time.

Use `pythonw.exe` for background daemons and hooks (no console window). Use
`python.exe` for scripts that need stdout.

---

## Quick health check

```powershell
# Live state: git, tasks, pipeline, inbox
python tools/lw_facts.py

# Scheduled-job health
python tools/lw_job_health.py

# Log tail (today)
python -c "import time; from pathlib import Path; print(Path('logs/'+time.strftime('%Y-%m-%d')+'.log').read_text(encoding='utf-8',errors='replace')[-4000:])"
```

HTTP health endpoints: the two read-only servers each expose `/api/health` -
run dashboard on `127.0.0.1:8900` (`tools/lw_rundash.py`) and pipeline monitor
on `127.0.0.1:8901` (`tools/lw_monitor.py`). Both are started on demand, not
supervised: if one is needed and does not answer, start it.

---

## Restart a server

LW has no supervisor. End the server's PID and start it again:

```powershell
taskkill /F /PID <pid>        # never Stop-Process - hangs MCP pipe
pythonw tools/lw_rundash.py   # or tools/lw_monitor.py
python tools/lw_served_probe.py   # must read `current`
```

---

## Scheduled tasks (Legion)

Naming convention: every LW scheduled task is named `LW-*`. Read back 2026-12-24:
`LW-Wallpaper`, `LW-WeeklyHygiene`, `LW-CIWatchdog`, `LW-InboxResponder` and
`LW-PipelineBuild` are Ready; `LW-Cutover-E` is Disabled on purpose. Do not register
a task whose target file does not exist: it fails on every trigger, silently.

| Task | Trigger | Context | Description | Status |
|---|---|---|---|---|
| `LW-Wallpaper` | At logon + time trigger, repeat PT3M | <account> / LeastPrivilege | Runs `pythonw.exe tools/lw_wallpaper_rotate.py tick` - desktop wallpaper deck rotator, every image once before any repeat (LEDGER 34); each tick first syncs the best version of every library slug into the wallpaper root (`lw_wallpaper_sync.plan_library`, up to 40 copies per tick, `sync_library` in tools/lw_wallpaper_config.json) | REGISTERED 2026-07-18. Carries no `<Hidden>` element and does not need one: `pythonw.exe` has no console to show. Do not "fix" this row by analogy with the two below. |
| `LW-GeminiAudit` | Daily | <account> | Gemini read-only auditor pass over the repo (`tools/gemini_audit.ps1` - exists) | **DROPPED 2026-08-02 - do not register.** `gemini-removal` retired the vendor this task exists to run; the loop's auditor role now runs read-only Claude. The script stays on disk as the rollback path, so this row stays here as a record rather than being deleted. |
| `LW-WeeklyHygiene` | Weekly Sunday 04:17 | <account> | Unattended `/weekly-hygiene` pass via headless Claude (`tools/weekly_hygiene_run.ps1`) | **REGISTERED 2026-08-02** (operator direction). Verified `Ready`. Its `-Model` default was `claude-sonnet-4-6`, not a current model id - fixed to `claude-sonnet-5` in the same change, because arming a weekly task nobody watches with a stale id fails silently every Sunday. |
| `LW-CIWatchdog` | Boot + PT2M repeat (XML) | <account> / LeastPrivilege | `tools/ci_watchdog.py` - unattended headless-claude red-main CI auto-fixer, one pass per invocation. Acts ONLY on a settled `failure` (queued/pending/unavailable/not-evaluated all wait); 2 attempts per failing sha; isolated worktree; self-gates the merge on the fix branch's OWN green CI at its OWN head sha. Kill switch: create `ops\runtime\ci_watchdog\HALT` (an empty file counts) or `Disable-ScheduledTask LW-CIWatchdog` | **REGISTERED 2026-08-02** (operator direction). Verified `Ready`. |
| `LW-InboxResponder` | Time trigger, repeat PT5M, indefinite | <account> / Limited | `pythonw.exe tools/lw_inbox_responder.py --once` - cross-repo mail responder. One scan per invocation: a note in `moon_sync_inbox/` that is NEW by content digest spawns a DETACHED HEADLESS session in this repo, never the operator's window. Cold start baselines and spawns nothing; at most 3 spawns per cycle, the remainder deferred not dropped. Allowlist A1-A5 with CS's and RSC's refutations applied, deny set D1-D8, default deny. Kill switch: create `ops\runtime\inbox_responder\HALT` (an empty file counts, and it is checked before the inbox is read) or `Disable-ScheduledTask LW-InboxResponder`. Run log: `ops\runtime\inbox_responder\runs.jsonl`, append-only, one JSON object per NON-IDLE cycle (`event` is `cycle` / `halted` / `cold_start`, with a real UTC `ts`, the deferred count, and the per-note verdict + rule + `checked` so a refusal is distinguishable from a gate that could not run). An idle cycle writes NOTHING on purpose - liveness is `Get-ScheduledTaskInfo LW-InboxResponder` (`LastRunTime`, `LastTaskResult`), and 288 empty lines a day would bury the ones that carry an answer | **REGISTERED 2026-09-11** (operator direction - registering it is D5 in the responder's own deny set, so it was built, tested and left unarmed until the operator said to). Verified `Ready`; forced one run, `LastTaskResult` 0. Baseline written under supervision: 142 notes, 0 spawned. Disabled 2026-09-20, enabled again by 2026-10-03; read back 2026-12-24: Ready, last result 0, no HALT file. `--halt <path>` adds a gate and never replaces the default HALT switch. Stop it with the HALT file or `Disable-ScheduledTask -TaskName LW-InboxResponder`. `runs.jsonl` has no size cap. |
| `LW-PipelineBuild` | Weekly Saturday 03:37 (XML CalendarTrigger, no Repetition) | <account> / LeastPrivilege | `pythonw.exe tools/lw_build_lane.py --run` - ONE kind=build headless slice a week for the image-pipeline tooling (MAIN ORDER 2026-11-29-1415 W48 LW-3, lane schedule). HALT first (`ops\runtime\pipeline_build\HALT`, an empty file counts), then the kit lane `pipeline-build` (`fleet_lanes.run_lane`: exclusive name, clean detached worktree), then one `lw_headless_env.spawn` (fleet_headless.spawn, bare=False, floors in hooks, `kind=build`, `writes_code=True`, governor `queued`, note `pipeline-build-slice`, 2 h timeout). The child does one TDD slice on a local `lane/pipeline-build-<date>` branch in the worktree and NEVER pushes or merges; an attended session lands it. Run rows: `ops\runtime\pipeline_build\runs.jsonl` + lw_runlog `LW-PipelineBuild`. Dry look: `--plan`. Kill switch: the HALT file or `Disable-ScheduledTask LW-PipelineBuild`. | **REGISTERED 2026-11-29** by `python tools/lw_build_lane.py --install` (interactive session; the verified MAIN ORDER naming the weekly lane schedule is the D5 authorization). Read back `schtasks /Query /TN LW-PipelineBuild /V /FO LIST`: Ready, Enabled, Weekly SAT 3:37 AM, Next Run 12/5/2026 3:37 AM, Task To Run pythonw.exe; Export reads `<Hidden>true</Hidden>`, 0 Repetition. DONE when a `kind: build` row with note `pipeline-build-slice` lands in `ops/loop/control/headless_usage.jsonl`. |

Registration commands. `LW-GeminiAudit` is retired and is never registered.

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

**Two lanes are halted (read back 2026-12-24).** `ops\runtime\ci_watchdog\HALT` and
`ops\runtime\weekly_hygiene\HALT` exist, dated 2026-09-11, "on operator direction".
Their tasks stay registered and Ready; each run reads the HALT file first and exits.
A HALT file is the operator's switch: a session does not delete it to revive an idle
lane. The work does not wait for it: a session reads CI itself after a push and can
run `/weekly-hygiene` at any time. `LW-InboxResponder` and `LW-PipelineBuild` have no
HALT file. `tests/test_headless_lane_kill_switches.py` pins that the check comes first.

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
(expected: the five Ready and one Disabled task listed at the top of this section).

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

## Useful commands

```powershell
# Scheduled-task state (LW roster)
Get-ScheduledTask -TaskName "LW-*" | Select TaskName, State

# End a process
taskkill /F /PID <pid>

# Compile check before any restart
python -m py_compile <file.py>
```

---

## Useful file locations

| Path | What it is |
|---|---|
| `logs/YYYY-MM-DD.log` | Daily log (30-day retention) |
| `docs/LEDGER.md` | Append-only per-item completion ledger |
| `LW-NEXT-SESSION.txt` | The hand-off file: the only continuity between sessions |
| `WAKEUP_NOTES.md` | Session history (newest-first) |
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
  - **Agent sessions run PowerShell 7** (seen 2026-12-24: the PowerShell tool reports
    pwsh). Write committed `.ps1` files so that 5.1 parses them too, because scheduled
    tasks and hooks name `powershell.exe`: no `&&`/`||`, no ternary, no `??` in them.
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
