"""MAIN ORDER 2026-12-13-1546 (Fleet Insights W50) items W50-LW-1, -2, -4.

W50-LW-1: a first-pass batch end writes PASS/FAIL/HELD/FLAG counts into the
hand-off (a generated `LAST BATCH:` line under SESSION, kept across /done).
W50-LW-2: the operator's approve/reject is logged beside the shadow pre-sort
verdict and a command prints the agreement count over the logged pairs.
W50-LW-4: a responder run whose child exits rc != 0 logs the child's output
tail and its last progress step.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_inbox_responder as responder  # noqa: E402
import lw_next_session as ns  # noqa: E402
import lw_presort as ps  # noqa: E402

HANDOFF = ("NEXT SESSION\n------------\nSESSION: 7\nKIT: v37 (ops/fleet_kit/MANIFEST.json)\n"
           "Task: something.\n")
COUNTS = {"processed": 6, "pass": 3, "flag": 2, "fail": 1, "held": 4, "skipped": 0,
          "error": 0}


# ------------------------------------------------------------------ W50-LW-1
def test_batch_line_carries_the_four_counts():
    line = ns.batch_line({"kind": "first-pass", "ts": "2026-12-13T15:00:00-06:00",
                          "counts": COUNTS})
    assert line.startswith("LAST BATCH: first-pass")
    for part in ("PASS 3", "FAIL 1", "HELD 4", "FLAG 2"):
        assert part in line
    assert line.isascii()


def test_record_batch_stamps_the_live_handoff_and_the_state(tmp_path):
    (tmp_path / "LW-NEXT-SESSION.txt").write_text(HANDOFF, encoding="ascii", newline="\n")
    state = tmp_path / "last_batch.json"
    ns.record_batch("first-pass", COUNTS, root=tmp_path, state_path=state)
    text = (tmp_path / "LW-NEXT-SESSION.txt").read_text(encoding="ascii")
    assert text.count("LAST BATCH:") == 1
    assert "PASS 3 FAIL 1 HELD 4 FLAG 2" in text
    assert text.index("SESSION: 7") < text.index("LAST BATCH:") < text.index("Task:")
    assert json.loads(state.read_text(encoding="ascii"))["counts"]["held"] == 4
    # a second batch replaces the line, never stacks it
    ns.record_batch("first-pass", {**COUNTS, "held": 0}, root=tmp_path,
                    state_path=state)
    text = (tmp_path / "LW-NEXT-SESSION.txt").read_text(encoding="ascii")
    assert text.count("LAST BATCH:") == 1 and "HELD 0" in text


def test_record_batch_never_raises_without_a_handoff(tmp_path):
    ns.record_batch("first-pass", COUNTS, root=tmp_path / "missing",
                    state_path=tmp_path / "s" / "last_batch.json")


def test_done_rewrite_keeps_the_batch_line(tmp_path):
    state = tmp_path / "last_batch.json"
    state.write_text(json.dumps({"kind": "first-pass", "ts": "t", "counts": COUNTS}),
                     encoding="ascii")
    out = ns.stamp_batch("SESSION: 8\nTask: x.\n", ns.read_batch(state))
    assert out.splitlines()[1].startswith("LAST BATCH: first-pass")
    assert ns.stamp_batch("SESSION: 8\n", ns.read_batch(tmp_path / "none.json")) == \
        "SESSION: 8\n"


# ------------------------------------------------------------------ W50-LW-2
def _slug(images, stage_dir, slug, transitions):
    folder = images / stage_dir / slug
    folder.mkdir(parents=True)
    (folder / "manifest.json").write_text(json.dumps({"transitions": transitions}),
                                          encoding="ascii")


def _record(out_dir, rows, generated="2026-12-07T04:00:00-06:00"):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "2026-12-07.json").write_text(json.dumps(
        {"generated": generated, "shadow": True, "rows": rows}), encoding="ascii")


def test_agreement_pairs_operator_decisions_with_the_shadow_verdict(tmp_path, capsys):
    images, out_dir = tmp_path / "images", tmp_path / "presort"
    late, early = "2026-12-08T10:00:00-06:00", "2026-12-01T10:00:00-06:00"
    # recommended + operator approve -> agree (slug moved on to the done folder)
    _slug(images, "2.First Pass Done", "a1",
          [{"op": "APPROVE_FIRST", "actor": "operator", "ts": late}])
    # recommended + operator reject -> disagree
    _slug(images, "1.First Pass Scratch", "a2",
          [{"op": "REJECT", "actor": "operator", "ts": late, "src": "a2_firstneedauth.png"}])
    # flagged + reject -> agree
    _slug(images, "5.Final Scratch", "a3",
          [{"op": "REJECT", "actor": "operator", "ts": late, "src": "a3_finalneedauth.png"}])
    # needs-eye + approve -> a pair, but no call
    _slug(images, "6.Final Done", "a4",
          [{"op": "APPROVE_FINAL", "actor": "operator", "ts": late}])
    # decision BEFORE the pre-sort ran -> not a pair; undecided -> not a pair
    _slug(images, "2.First Pass Done", "a5",
          [{"op": "APPROVE_FIRST", "actor": "operator", "ts": early}])
    _slug(images, "1.First Pass Scratch", "a6", [{"op": "SUBMIT", "ts": late}])
    # a non-operator approval is not the operator's call
    _slug(images, "2.First Pass Done", "a7",
          [{"op": "APPROVE_FIRST", "actor": "loop", "ts": late}])
    _record(out_dir, [
        {"slug": "a1", "stage": "first", "bucket": "recommended"},
        {"slug": "a2", "stage": "first", "bucket": "recommended"},
        {"slug": "a3", "stage": "final", "bucket": "flagged"},
        {"slug": "a4", "stage": "final", "bucket": "needs-eye"},
        {"slug": "a5", "stage": "first", "bucket": "recommended"},
        {"slug": "a6", "stage": "first", "bucket": "recommended"},
        {"slug": "a7", "stage": "first", "bucket": "recommended"}])
    log = out_dir / "decisions.jsonl"
    rc = ps.main(["agreement", "--images", str(images), "--out-dir", str(out_dir),
                  "--log", str(log)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "agree 2 of 3" in out
    assert "pairs 4" in out and "needs-eye 1" in out
    rows = [json.loads(x) for x in log.read_text(encoding="ascii").splitlines()]
    by = {r["slug"]: r for r in rows}
    assert set(by) == {"a1", "a2", "a3", "a4"}
    assert by["a1"]["verdict"] == "recommended" and by["a1"]["decision"] == "approved"
    assert by["a1"]["agree"] is True and by["a2"]["agree"] is False
    assert by["a4"]["agree"] is None


def test_agreement_with_no_records_prints_zero(tmp_path, capsys):
    rc = ps.main(["agreement", "--images", str(tmp_path / "i"), "--out-dir",
                  str(tmp_path / "p"), "--log", str(tmp_path / "p" / "d.jsonl")])
    assert rc == 0
    assert "pairs 0" in capsys.readouterr().out


# ------------------------------------------------------------------ W50-LW-4
def _progress(root: Path, doc: dict) -> None:
    p = root / "ops" / "loop" / "control" / "progress" / "responder-run.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc), encoding="utf-8")


def _seams(monkeypatch, tmp_path, line, seen):
    monkeypatch.setattr(responder.lw_headless_env, "FLEET_ROOT", tmp_path)
    monkeypatch.setattr(responder, "main_provenance", lambda p: "")
    monkeypatch.setattr(responder, "kit_adoption", lambda p, prov: None)

    def fake_spawn(prompt, **kw):
        seen.update(kw)
        return dict(line)

    monkeypatch.setattr(responder.lw_headless_env, "spawn", fake_spawn)


def test_a_failing_child_logs_output_tail_and_last_step(monkeypatch, tmp_path):
    _progress(tmp_path, {"task": "responder-run", "pct": 35, "step": "ACT-W50",
                         "status": "running"})
    seen: dict = {}
    _seams(monkeypatch, tmp_path, {"rc": 1, "model": "m", "effort": "e", "duration_s": 9,
                                   "error": "crash; rc 1", "result": None,
                                   "stderr": "line one\nTraceback\nValueError: boom-W50\n"},
           seen)
    out = responder.spawn(Path("moon_sync_inbox/2026-12-13-from-MAIN-ORDER-to-LW-x.md"))
    assert seen.get("return_stderr") is True
    assert "rc 1" in out.reason
    assert "boom-W50" in out.reason          # the output tail
    assert "ACT-W50" in out.reason and "35" in out.reason   # the last progress step
    assert out.reason.isascii() and "\n" not in out.reason
    # and the run-log line the tick writes carries the same reason
    runlog = tmp_path / "runlog.jsonl"
    responder._record_cycle(runlog, {}, note="x", reason=out.reason)
    logged = json.loads(runlog.read_text(encoding="utf-8").splitlines()[-1])
    assert "boom-W50" in logged["reason"] and "ACT-W50" in logged["reason"]


def test_a_failing_child_falls_back_to_the_result_text(monkeypatch, tmp_path):
    _progress(tmp_path, {"task": "responder-run", "pct": 80, "step": "REPLY-W50"})
    _seams(monkeypatch, tmp_path, {"rc": 2, "result": "x" * 900 + "END-OF-RESULT",
                                   "stderr": ""}, {})
    out = responder.spawn(Path("moon_sync_inbox/2026-12-13-from-MAIN-ORDER-to-LW-x.md"))
    assert "END-OF-RESULT" in out.reason and "REPLY-W50" in out.reason
    assert len(out.reason) < 900


def test_a_clean_run_logs_no_tail(monkeypatch, tmp_path):
    _progress(tmp_path, {"task": "responder-run", "pct": 100, "step": "DONE-W50"})
    _seams(monkeypatch, tmp_path, {"rc": 0, "result": "fine", "stderr": "noise"}, {})
    out = responder.spawn(Path("moon_sync_inbox/2026-12-13-from-MAIN-ORDER-to-LW-x.md"))
    assert "DONE-W50" not in out.reason and "noise" not in out.reason
