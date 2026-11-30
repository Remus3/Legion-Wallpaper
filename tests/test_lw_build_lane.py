"""LW-PipelineBuild: one kind=build headless slice for the image pipeline a week.

MAIN ORDER 2026-11-29-1415 (W48) item LW-3: "Give the image pipeline one build
slice a week: a weekly kind=build slice for the pipeline (lane schedule) ...
Done when a kind=build row ... land[s]." The sync step (b037876) was the first
slice's content; this pins the SCHEDULE that makes the slice recur.

Reuses LW's self-registration convention (tools/ci_watchdog.py task_xml /
install, the task is installed by its own tool) and the kit lane
(fleet_lanes.run_lane: an exclusive lane name + a clean detached worktree), and
spawns ONLY through tools/lw_headless_env.spawn (fleet_headless.spawn,
bare=False, floors in hooks), which writes the usage line with kind=build.

Hermetic: the headless binding, the lane and the run log are seams; nothing
here starts claude, touches the scheduler or creates a worktree.
"""
from __future__ import annotations

import contextlib
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import lw_build_lane as bl  # noqa: E402
import lw_job_health as jh  # noqa: E402


# ---------------------------------------------------------------- schedule entry

def test_the_schedule_entry_is_a_weekly_build_slice():
    assert bl.TASK_NAME == "LW-PipelineBuild"
    assert bl.KIND == "build"
    assert bl.NOTE and bl.NOTE.strip() == bl.NOTE
    assert re.fullmatch(r"[a-z][a-z0-9-]*", bl.LANE_NAME)
    assert bl.SCHEDULE["weeks_interval"] == 1
    assert bl.SCHEDULE["day"] in ("Monday", "Tuesday", "Wednesday", "Thursday",
                                  "Friday", "Saturday", "Sunday")
    assert re.fullmatch(r"\d\d:\d\d", bl.SCHEDULE["at"])


def test_task_xml_is_weekly_hidden_and_has_no_repetition():
    xml = bl.task_xml(r"C:\py\pythonw.exe", r"E:\repo\tools\lw_build_lane.py")
    assert "<ScheduleByWeek>" in xml and "<WeeksInterval>1</WeeksInterval>" in xml
    assert f"<{bl.SCHEDULE['day']} />" in xml
    assert xml.count("<CalendarTrigger>") == 1
    assert "<Repetition>" not in xml, "a weekly slice must fire once, not repeat"
    assert "<Hidden>true</Hidden>" in xml
    assert "<MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>" in xml
    assert "<StartWhenAvailable>true</StartWhenAvailable>" in xml
    assert "pythonw.exe" in xml
    assert "--run" in xml, "the scheduled action must name the run verb explicitly"
    assert xml.isascii()


def test_install_registers_against_pythonw_and_no_window(monkeypatch, tmp_path):
    calls = []

    def fake_run(argv, **kw):
        calls.append((argv, kw))

        class R:
            returncode, stdout, stderr = 0, "SUCCESS", ""
        return R()

    monkeypatch.setattr(bl, "TASK_XML", tmp_path / "task.xml")
    monkeypatch.setattr(bl.subprocess, "run", fake_run)
    assert bl.install() == 0
    argv, kw = calls[0]
    assert argv[:4] == ["schtasks", "/Create", "/TN", bl.TASK_NAME]
    assert "/XML" in argv
    assert kw.get("creationflags") == bl.NO_WINDOW
    raw = (tmp_path / "task.xml").read_bytes()
    assert raw[:2] == b"\xff\xfe", "schtasks /XML needs UTF-16 with a BOM"
    text = raw.decode("utf-16")
    assert "python.exe\"" not in text or "pythonw.exe" in text


# ---------------------------------------------------------------- one slice

class FakeHE:
    class HeadlessRefused(RuntimeError):
        pass

    def __init__(self, line=None, refuse=None):
        self.calls = []
        self.line = line if line is not None else {"rc": 0, "result": "ok"}
        self.refuse = refuse

    def spawn(self, prompt, **kw):
        self.calls.append((prompt, kw))
        if self.refuse:
            raise self.HeadlessRefused(self.refuse)
        return dict(self.line)


class FakeLanes:
    class LaneRefused(RuntimeError):
        pass

    def __init__(self, worktree, refuse=None):
        self.worktree, self.refuse, self.calls = worktree, refuse, []

    @contextlib.contextmanager
    def run_lane(self, repo_root, code, lane_name, run_id, *a, **kw):
        self.calls.append((repo_root, code, lane_name, run_id))
        if self.refuse:
            raise self.LaneRefused(self.refuse)
        yield {"worktree": str(self.worktree), "index": 0, "saved_ref": None}


def _rows(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def test_halt_file_stops_the_slice_before_any_spawn(tmp_path):
    (tmp_path / "HALT").write_text("", encoding="utf-8")
    he, lanes = FakeHE(), FakeLanes(tmp_path / "wt")
    out = bl.run_slice(state_dir=tmp_path, he=he, lanes=lanes, head_of=lambda wt: None)
    assert out["status"] == "halted"
    assert he.calls == [] and lanes.calls == []


def test_slice_spawns_once_through_the_kit_with_kind_build_in_the_lane(tmp_path):
    he, lanes = FakeHE(), FakeLanes(tmp_path / "wt")
    out = bl.run_slice(state_dir=tmp_path, he=he, lanes=lanes, head_of=lambda wt: "abc123")
    assert out["status"] == "ok"
    assert len(lanes.calls) == 1
    repo_root, code, lane_name, _run_id = lanes.calls[0]
    assert code == "LW" and lane_name == bl.LANE_NAME
    assert len(he.calls) == 1
    prompt, kw = he.calls[0]
    assert kw["kind"] == "build"
    assert kw["note"] == bl.NOTE
    assert kw["writes_code"] is True
    assert kw.get("bare", False) is False
    assert kw["cwd"] == str(tmp_path / "wt")
    assert kw["governor"] == "queued"
    assert kw["progress_task"] == bl.PROGRESS_TASK
    # the child is told the lane boundaries
    assert "never push" in prompt.lower()
    assert "fleet_gitlock" in prompt
    assert bl.PROGRESS_TASK in prompt
    rows = _rows(tmp_path / "runs.jsonl")
    assert rows[-1]["status"] == "ok" and rows[-1]["head"] == "abc123"
    assert rows[-1]["kind"] == "build"


def test_a_refused_spawn_is_failed_not_raised(tmp_path):
    he, lanes = FakeHE(refuse="no route"), FakeLanes(tmp_path / "wt")
    out = bl.run_slice(state_dir=tmp_path, he=he, lanes=lanes, head_of=lambda wt: None)
    assert out["status"] == "failed" and "no route" in out["detail"]


def test_a_refused_lane_never_spawns(tmp_path):
    he, lanes = FakeHE(), FakeLanes(tmp_path / "wt", refuse="lane busy")
    out = bl.run_slice(state_dir=tmp_path, he=he, lanes=lanes, head_of=lambda wt: None)
    assert out["status"] == "skipped" and he.calls == []


def test_a_timeout_or_nonzero_rc_reads_failed(tmp_path):
    he = FakeHE(line={"rc": None, "error": "timeout"})
    out = bl.run_slice(state_dir=tmp_path, he=he, lanes=FakeLanes(tmp_path / "wt"),
                       head_of=lambda wt: None)
    assert out["status"] == "failed" and "timeout" in out["detail"]


def test_plan_prints_without_spawning(capsys, monkeypatch):
    monkeypatch.setattr(bl, "run_slice", lambda **kw: pytest.fail("plan must not run"))
    assert bl.main(["--plan"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["kind"] == "build" and doc["task"] == bl.TASK_NAME
    assert doc["note"] == bl.NOTE and doc["lane"] == bl.LANE_NAME


def test_no_argument_does_not_fire_a_slice(monkeypatch, capsys):
    """A bare invocation by hand must not start a code-writing headless run."""
    monkeypatch.setattr(bl, "run_slice", lambda **kw: pytest.fail("bare must not run"))
    assert bl.main([]) == 2


# ---------------------------------------------------------------- roster wiring

def test_job_health_knows_the_task_and_its_halt_switch():
    spec = {j.task: j for j in jh.JOBS}[bl.TASK_NAME]
    assert spec.halt_file is not None
    assert spec.halt_file.parent.name == bl.STATE_DIR.name


def test_operations_doc_lists_the_task():
    text = (ROOT / "docs" / "OPERATIONS.md").read_text(encoding="utf-8")
    assert f"`{bl.TASK_NAME}`" in text
    assert "lw_build_lane.py --install" in text
