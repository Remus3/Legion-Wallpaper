"""MAIN ORDER 2026-12-04-2105 items LW-W49-1 and LW-W49-3.

W49-1: every adoption step (verify bundle, copy, tests, suite, commit) is
timed with its start and end; the summary names the slowest step and its time
and lands in the child's progress file and the steps file the responder reads.
W49-3: closeout re-stamps the hand-off KIT line from MANIFEST.json and stages
it in the adoption commit. Every test runs on tmp_path.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import lw_kit_adopt as ka  # noqa: E402


def _clock(values):
    it = iter(values)
    return lambda: next(it)


def test_timed_records_start_end_and_seconds():
    steps = []
    with ka.timed(steps, "tests", clock=_clock([100.0, 230.5])):
        pass
    assert steps[0]["step"] == "tests" and steps[0]["s"] == 130.5
    assert steps[0]["start"] < steps[0]["end"]


def test_summary_names_the_slowest_step_and_its_time():
    steps = [{"step": "verify-bundle", "s": 2.0}, {"step": "copy", "s": 0.5},
             {"step": "tests", "s": 130.0}, {"step": "suite", "s": 400.2}]
    text = ka.steps_summary(steps)
    assert text.endswith("slowest suite 400.2s")
    assert "verify-bundle 2.0s" in text and "/" not in text and "\\" not in text
    assert ka.steps_summary([]) == ""


def test_adopt_result_carries_its_steps(tmp_path):
    res = ka.adopt(tmp_path / "missing", tmp_path)
    assert res["stage"] == "verify"
    assert [s["step"] for s in res["steps"]] == ["verify"]


def _steps_run():
    seen = []

    def run(argv):
        seen.append(argv)
        return 0

    return seen, run


def _handoff(root, kit_line="KIT: v33 (ops/fleet_kit/MANIFEST.json)"):
    p = root / "LW-NEXT-SESSION.txt"
    p.write_text(f"# hand-off\nSESSION: 102\nANSWERS OWED: 0\n{kit_line}\nbody\n",
                 encoding="ascii", newline="\n")
    return p


def test_closeout_restamps_the_kit_line_and_stages_it(tmp_path):
    p = _handoff(tmp_path)
    seen, run = _steps_run()
    res = ka.closeout(tmp_path, 35, "own.id", "x", runner=run)
    assert res["ok"] is True
    text = p.read_text(encoding="ascii")
    assert "KIT: v35 (ops/fleet_kit/MANIFEST.json)\n" in text and "v33" not in text
    assert "\r" not in p.read_bytes().decode("ascii")
    add = next(a for a in seen if a[:2] == ["git", "add"])
    assert "LW-NEXT-SESSION.txt" in add


def test_closeout_without_a_handoff_does_not_stage_one(tmp_path):
    seen, run = _steps_run()
    assert ka.closeout(tmp_path, 35, "own.id", "x", runner=run)["ok"] is True
    add = next(a for a in seen if a[:2] == ["git", "add"])
    assert "LW-NEXT-SESSION.txt" not in add


def test_closeout_times_suite_and_commit_and_extends_the_steps_file(tmp_path):
    steps_file = tmp_path / "steps.json"
    steps_file.write_text(json.dumps({"note": "n", "steps": [
        {"step": "verify-bundle", "s": 1.0}, {"step": "tests", "s": 50.0}]}),
        encoding="ascii")
    written = []
    _, run = _steps_run()
    res = ka.closeout(tmp_path, 35, "own.id", "x", runner=run, steps_path=steps_file,
                      progress=written.append)
    assert [s["step"] for s in res["steps"]] == ["suite", "commit"]
    doc = json.loads(steps_file.read_text(encoding="ascii"))
    assert [s["step"] for s in doc["steps"]] == ["verify-bundle", "tests", "suite", "commit"]
    assert written and written[-1].startswith("adoption steps ")
    assert "slowest" in written[-1]


def test_closeout_with_no_steps_file_writes_no_progress(tmp_path):
    written = []
    _, run = _steps_run()
    ka.closeout(tmp_path, 35, "own.id", "x", runner=run,
                steps_path=tmp_path / "absent.json", progress=written.append)
    assert written == []
