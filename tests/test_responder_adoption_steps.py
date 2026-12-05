"""MAIN ORDER 2026-12-04-2105 item LW-W49-1: the parent's adoption steps
(verify bundle, copy, tests) are timed; the summary naming the slowest step
goes into the steps file, the child's progress row and the usage-row note
label (suffix after the note name, so rollout-claim and class matching hold).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_inbox_responder as responder  # noqa: E402

NOTE = "2026-12-03-1915-from-MAIN-ORDER-to-ALL-FLEET-KIT-v35-cumulative-ONE-ANSWER.md"


def test_kit_adoption_prepends_a_timed_verify_bundle_step(tmp_path, monkeypatch):
    note = tmp_path / NOTE
    note.write_text("x", encoding="ascii")
    (tmp_path / "2026-12-03-1915-from-MAIN-FLEET-KIT-v35").mkdir()
    res = responder.kit_adoption(
        note, "P: MATCH - x", bundle_ok=lambda b: True,
        adopt=lambda b, r, run_tests: {"ok": True, "stage": "done", "residual": [],
                                       "steps": [{"step": "tests", "s": 9.0}]})
    assert [s["step"] for s in res["steps"]] == ["verify-bundle", "tests"]


def test_record_adoption_steps_writes_file_progress_and_label(tmp_path):
    written = []
    steps = [{"step": "verify-bundle", "s": 1.0}, {"step": "tests", "s": 120.0}]
    label = responder.record_adoption_steps(
        NOTE, {"steps": steps}, steps_path=tmp_path / "s.json", progress=written.append)
    assert label.startswith(NOTE + " | adoption steps ")
    assert label.endswith("slowest tests 120.0s")
    doc = json.loads((tmp_path / "s.json").read_text(encoding="ascii"))
    assert doc["note"] == NOTE and doc["steps"] == steps
    assert written == [label[len(NOTE) + 3:]]
    kit = responder.lw_headless_env.kit
    assert kit.note_class(label) == "ORDER"
    assert kit.run_kind(label, "inbox") == "order"


def test_no_adoption_keeps_the_bare_label(tmp_path):
    written = []
    assert responder.record_adoption_steps(
        NOTE, None, steps_path=tmp_path / "s.json", progress=written.append) == NOTE
    assert written == [] and not (tmp_path / "s.json").exists()


def test_adoption_steps_now_reads_the_extended_file(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"note": NOTE, "steps": [
        {"step": "tests", "s": 9.0}, {"step": "suite", "s": 300.0}]}), encoding="ascii")
    assert responder.adoption_steps_now(p).endswith("slowest suite 300.0s")
    assert responder.adoption_steps_now(tmp_path / "none.json") == "no adoption steps file"
