"""LW-PipelineBuild - one kind=build headless slice for the image pipeline a week.

MAIN ORDER 2026-11-29-1415 (W48) item LW-3: "Give the image pipeline one build
slice a week: a weekly kind=build slice for the pipeline (lane schedule)."
Done when a kind=build usage row lands from it in
ops/loop/control/headless_usage.jsonl (note label NOTE below).

One slice per invocation, then exit. The scheduled task (`LW-PipelineBuild`,
weekly, hidden, pythonw.exe) is registered by this tool itself - the LW
convention tools/ci_watchdog.py install() set (a task is installed by its own
tool, XML through `schtasks /Create /XML`, UTF-16 with a BOM).

THE SLICE.
  1. HALT first: ops/runtime/pipeline_build/HALT (an empty file counts) stops
     the run before the lane, the worktree or claude is touched. The other
     stop is `Disable-ScheduledTask LW-PipelineBuild`.
  2. The kit lane: fleet_lanes.run_lane (an exclusive lane NAME, a clean
     detached worktree under the sidecar; a dirty one refuses, unmerged lane
     commits are saved under refs/fleet-lanes/ before it moves). run_lane takes
     NO governor slot; the spawn below takes the ONE slot (governor="queued").
  3. ONE headless run through tools/lw_headless_env.spawn -> fleet_headless.spawn
     (FLEET-COMMON item 10): bare=False, floors in hooks, kind="build",
     writes_code=True, cwd = the lane worktree. The kit writes the usage line
     (FLEET-COMMON item 14e) and owns proxy / route / budget / timeout kill.
  4. The child works ONE pipeline-tooling slice TDD on a local branch in the
     worktree and NEVER pushes or merges; an attended session reviews and lands
     it. Nothing unattended reaches main.
  5. One row to ops/runtime/pipeline_build/runs.jsonl and one lw_runlog record
     (task LW-PipelineBuild) for tools/lw_job_health.py.

Every subprocess gets CREATE_NO_WINDOW; the task runs pythonw.exe.

CLI:
    python tools/lw_build_lane.py --plan        # print what a slice would do; no spawn
    python tools/lw_build_lane.py --run         # one slice (what the task runs)
    python tools/lw_build_lane.py --install     # register LW-PipelineBuild
    python tools/lw_build_lane.py --uninstall
A bare invocation does nothing and exits 2: a code-writing headless run is
never started by accident.
Coverage: tests/test_lw_build_lane.py.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import lw_race_guards  # noqa: E402  (sibling tool, not a package)

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

TASK_NAME = "LW-PipelineBuild"
TASK_XML = ROOT / "ops" / "runtime" / "lw_pipeline_build_task.xml"
STATE_DIR = ROOT / "ops" / "runtime" / "pipeline_build"
HALT_FILE = "HALT"
RUNS_FILE = "runs.jsonl"

CODE = "LW"
KIND = "build"
NOTE = "pipeline-build-slice"
LANE_NAME = "pipeline-build"
PROGRESS_TASK = "pipeline-build"
# Saturday 03:37: clear of LW-WeeklyHygiene (Sunday 04:17) and the kit's 04:00
# auto-roll, so the weekly slice never competes with either for RAM or a slot.
SCHEDULE = {"day": "Saturday", "at": "03:37", "weeks_interval": 1}
SLICE_TIMEOUT_S = 7200
SLOT_WAIT_S = 1800

PROMPT = """You are LW's weekly PIPELINE BUILD SLICE (MAIN ORDER W48 LW-3), a headless
kind=build run in an isolated lane worktree of the Legion Wallpaper repo:
{worktree}

GOAL: land ONE small, tested improvement to the image-pipeline TOOLING.
1. Read CLAUDE.md, LW-NEXT-SESSION.txt (CHECKLIST) and ROADMAP.md. Pick the top
   OPEN row that is pipeline tooling (tools/lw_pipeline*.py, tools/lw_clean*.py,
   the gate ladder, tools/lw_wallpaper_sync.py, intake/recover/first/final/last
   pass code) AND can be finished by code + tests alone inside 90 minutes.
   Skip anything that needs operator approval, an image approve/reject, a
   delete, an --apply, a password, a scheduled-task change or a push.
   If nothing qualifies, print NO_WORK with one line why, and stop.
2. `git switch -c lane/pipeline-build-{stamp}` in this worktree first.
3. TDD: a failing test first, then the code, then that module's tests and ruff
   on the files you touched. ASCII only, LF only. Atomic writes. Every
   subprocess gets CREATE_NO_WINDOW.
4. Commit on that branch only, through
   `python ops/fleet_kit/fleet_gitlock.py run --owner <your id> -- git commit -F <msgfile>`
   with a message file unique to you; no AI or bot co-author trailer.
5. NEVER push, never merge into main, never touch the main checkout, never
   approve an image, never delete or move anything under images/, never edit
   ops/loop/slots.py or ops/loop/winmutex.py, never register or change a
   scheduled task. An attended session reviews and lands the branch.
6. Last output line: `SLICE: <row id> <branch> <short sha>` or `NO_WORK: <why>`.
"""


# ---------------------------------------------------------------- bindings

def _bind(name: str, filename: str):
    """Bind a sibling tool BY PATH, reusing an already-loaded copy."""
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / filename)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _bind_headless_env():
    return _bind("lw_headless_env", "lw_headless_env.py")


def _bind_runlog():
    return _bind("lw_runlog", "lw_runlog.py")


def _bind_checklist():
    return _bind("lw_checklist", "lw_checklist.py")


def windowless_python(exe):
    """The pythonw.exe beside `exe` (same rule as ci_watchdog.windowless_python)."""
    p = Path(exe)
    if p.name.lower() != "python.exe":
        return exe
    sibling = p.with_name("pythonw.exe")
    return str(sibling) if sibling.is_file() else exe


# ---------------------------------------------------------------- the slice

def build_prompt(worktree: str, stamp: str) -> str:
    prompt = PROMPT.format(worktree=worktree, stamp=stamp)
    prompt = f"{prompt}\n{_bind_checklist().child_rule(PROGRESS_TASK, 1)}\n"
    return f"{prompt}{lw_race_guards.SCRATCH_RULE}\n"


def halted(state_dir: Path):
    """The HALT reason, or None. An empty file still halts."""
    p = Path(state_dir) / HALT_FILE
    if not p.exists():
        return None
    try:
        text = p.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        text = ""
    return text or "HALT file present"


def _git_head(worktree) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(worktree), "rev-parse", "HEAD"],
                           capture_output=True, text=True, timeout=30,
                           creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return r.stdout.strip() or None


def _append(state_dir: Path, row: dict) -> None:
    try:
        Path(state_dir).mkdir(parents=True, exist_ok=True)
        with (Path(state_dir) / RUNS_FILE).open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    except OSError:
        pass


def run_slice(*, state_dir=STATE_DIR, he=None, lanes=None, head_of=_git_head,
              timeout=SLICE_TIMEOUT_S, model=None) -> dict:
    """One weekly slice. Never raises; returns {"status", "detail", ...}."""
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    out = {"ts": started, "task": TASK_NAME, "kind": KIND, "note": NOTE,
           "lane": LANE_NAME, "head": None}
    reason = halted(state_dir)
    if reason is not None:
        out.update(status="halted", detail=reason)
        _append(state_dir, out)
        return out
    he = _bind_headless_env() if he is None else he
    lanes = he.lanes() if lanes is None else lanes
    run_id = uuid.uuid4().hex[:8]
    try:
        with lanes.run_lane(ROOT, CODE, LANE_NAME, run_id) as claim:
            wt = claim["worktree"]
            prompt = build_prompt(wt, time.strftime("%Y%m%d"))
            try:
                line = he.spawn(prompt, note=NOTE, kind=KIND, writes_code=True,
                                bare=False, model=model, cwd=wt, timeout=timeout,
                                governor="queued", governor_timeout=SLOT_WAIT_S,
                                progress_task=PROGRESS_TASK,
                                extra=("--permission-mode", "bypassPermissions",
                                       "--add-dir", str(wt)))
            except he.HeadlessRefused as exc:
                out.update(status="failed", detail=f"headless spawn refused: {exc}")
            else:
                rc, err = line.get("rc"), line.get("error")
                result = str(line.get("result") or "")
                tail = result.strip().splitlines()[-1][:300] if result.strip() else ""
                if err or rc != 0:
                    out.update(status="failed", detail=f"rc={rc} error={err} {tail}".strip())
                else:
                    out.update(status="ok", detail=tail)
            out["head"] = head_of(wt)
            out["worktree"] = str(wt)
    except lanes.LaneRefused as exc:
        out.update(status="skipped", detail=f"lane refused: {exc}")
    except Exception as exc:  # noqa: BLE001 - an unattended run reports, never crashes silently
        out.update(status="failed", detail=f"{type(exc).__name__}: {exc}")
    _append(state_dir, out)
    return out


def plan() -> dict:
    return {"task": TASK_NAME, "kind": KIND, "note": NOTE, "lane": LANE_NAME,
            "progress_task": PROGRESS_TASK, "schedule": SCHEDULE,
            "timeout_s": SLICE_TIMEOUT_S, "governor": "queued",
            "halt": str(STATE_DIR / HALT_FILE),
            "halted": halted(STATE_DIR),
            "prompt_head": PROMPT.splitlines()[0]}


# ---------------------------------------------------------------- registration

def task_xml(python_exe, script) -> str:
    """Weekly CalendarTrigger, ONE fire per week (no Repetition), hidden."""
    start = time.strftime("%Y-%m-%d") + f"T{SCHEDULE['at']}:00"
    day = SCHEDULE["day"]
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>LW weekly pipeline build slice (kind=build, MAIN ORDER W48 LW-3). Kill switch:
create ops\\runtime\\pipeline_build\\HALT or Disable-ScheduledTask {TASK_NAME}.</Description>
  </RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>{start}</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByWeek>
        <DaysOfWeek>
          <{day} />
        </DaysOfWeek>
        <WeeksInterval>{SCHEDULE['weeks_interval']}</WeeksInterval>
      </ScheduleByWeek>
    </CalendarTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT3H</ExecutionTimeLimit>
    <Enabled>true</Enabled>
    <Hidden>true</Hidden>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>"{python_exe}"</Command>
      <Arguments>"{script}" --run</Arguments>
      <WorkingDirectory>{ROOT}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def _schtasks(argv):
    return subprocess.run(argv, capture_output=True, text=True, timeout=120,
                          creationflags=NO_WINDOW)


def install() -> int:
    TASK_XML.parent.mkdir(parents=True, exist_ok=True)
    xml = task_xml(windowless_python(sys.executable), str(Path(__file__).resolve()))
    tmp = Path(str(TASK_XML) + ".tmp")
    tmp.write_bytes(xml.encode("utf-16"))  # schtasks /XML: UTF-16 with a BOM
    tmp.replace(TASK_XML)
    r = subprocess.run(["schtasks", "/Create", "/TN", TASK_NAME, "/XML", str(TASK_XML), "/F"],
                       capture_output=True, text=True, timeout=120, creationflags=NO_WINDOW)
    print((r.stdout or r.stderr or "").strip())
    return r.returncode


def uninstall() -> int:
    r = _schtasks(["schtasks", "/Delete", "/TN", TASK_NAME, "/F"])
    print((r.stdout or r.stderr or "").strip())
    return r.returncode


# ---------------------------------------------------------------- CLI

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--plan", action="store_true", help="print the slice plan; no spawn")
    g.add_argument("--run", action="store_true", help="run one slice (the task's verb)")
    g.add_argument("--install", action="store_true", help=f"register {TASK_NAME}")
    g.add_argument("--uninstall", action="store_true", help=f"remove {TASK_NAME}")
    ap.add_argument("--model", default=None, help="model override (default: kit pick)")
    args = ap.parse_args(argv)
    if args.plan:
        print(json.dumps(plan(), indent=2))
        return 0
    if args.install:
        return install()
    if args.uninstall:
        return uninstall()
    if not args.run:
        print("nothing to do: pass --plan, --run, --install or --uninstall")
        return 2
    rl = _bind_runlog()
    started = rl.utc_now()
    out = run_slice(model=args.model)
    rl.record(TASK_NAME, started, out["status"], out.get("detail", ""))
    print(json.dumps(out))
    return 0 if out["status"] in ("ok", "halted", "skipped") else 1


if __name__ == "__main__":
    sys.exit(main())
