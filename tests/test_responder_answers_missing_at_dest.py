"""MAIN ORDER 2026-12-04-2105 item LW-W49-2: the answers-owed step lists every
ANSWER of ours whose bytes are missing from its destination inbox by SHA-256
(MAIN's hash check counted 3 while the hand-off said 0), and skips an answer
marked superseded in the file it reads (`ops/answers_superseded.json`).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_inbox_responder as responder  # noqa: E402

ANS = "2026-11-12-0411-from-LW-ANSWER-to-MAIN-batched-1-answers.md"


def _setup(monkeypatch, tmp_path):
    outbox, dest = tmp_path / "outbox", tmp_path / "main_inbox"
    outbox.mkdir()
    dest.mkdir()
    monkeypatch.setattr(responder, "carrier_inbox", lambda code: dest)
    return outbox, dest, tmp_path / "superseded.json"


def test_an_undelivered_answer_with_no_pending_row_is_listed_by_sha(monkeypatch, tmp_path):
    outbox, _, sup = _setup(monkeypatch, tmp_path)
    body = b"## Re x\nDONE\n"
    (outbox / ANS).write_bytes(body)
    owed = responder.answers_owed(tmp_path, outbox, superseded=sup)
    assert len(owed) == 1
    assert owed[0]["note"] == ANS
    assert owed[0]["sha256"] == hashlib.sha256(body).hexdigest()
    assert owed[0]["why"] == "answer missing at MAIN by sha256"


def test_a_delivered_answer_is_not_listed(monkeypatch, tmp_path):
    outbox, dest, sup = _setup(monkeypatch, tmp_path)
    (outbox / ANS).write_bytes(b"x\n")
    (dest / "renamed.md").write_bytes(b"x\n")  # bytes, not name, decide
    assert responder.answers_owed(tmp_path, outbox, superseded=sup) == []


def test_a_superseded_answer_is_not_listed(monkeypatch, tmp_path):
    outbox, _, sup = _setup(monkeypatch, tmp_path)
    (outbox / ANS).write_bytes(b"y\n")
    sup.write_text(json.dumps({"superseded": [
        {"sha256": hashlib.sha256(b"y\n").hexdigest(), "note": ANS, "why": "later kit"}]}),
        encoding="ascii")
    assert responder.answers_owed(tmp_path, outbox, superseded=sup) == []


def test_an_unreadable_superseded_file_retires_nothing(monkeypatch, tmp_path):
    outbox, _, sup = _setup(monkeypatch, tmp_path)
    (outbox / ANS).write_bytes(b"z\n")
    sup.write_text("{not json", encoding="ascii")
    assert len(responder.answers_owed(tmp_path, outbox, superseded=sup)) == 1


def test_the_tracked_superseded_file_parses_and_pins_sha256s():
    rows = responder.superseded_answers()
    assert rows, "ops/answers_superseded.json lists the retired answers"
    assert all(len(s) == 64 for s in rows)
