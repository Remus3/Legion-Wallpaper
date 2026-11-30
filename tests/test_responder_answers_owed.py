"""MAIN ORDER 2026-11-29-1415 item LW-2 (W48): /done prints the count of
answers owed and not yet sent. `answers_owed` reads the kit's pending WORK rows
and keeps every row with no ANSWER of ours in the outbox, or whose ANSWER the
destination inbox does not hold byte-for-byte. Read-only: it never delivers,
never closes a row. `--answers-owed` prints `answers owed: N`.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_inbox_responder as responder  # noqa: E402

NOTE = "2026-11-29-1415-from-MAIN-ORDER-to-LW-x-ONE-ANSWER.md"


def _queue(root: Path, note: str, sha: str = "ab" * 32) -> None:
    p = root / "ops" / "loop" / "control" / "inbox_work.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="ascii", newline="\n") as fh:
        fh.write(json.dumps({"op": "queued", "note": note, "sha256": sha,
                             "cls": "ORDER", "sender": "MAIN"}) + "\n")


def _setup(monkeypatch, tmp_path):
    outbox, dest = tmp_path / "outbox", tmp_path / "main_inbox"
    outbox.mkdir()
    dest.mkdir()
    monkeypatch.setattr(responder, "carrier_inbox", lambda code: dest)
    return outbox, dest


def test_nothing_pending_owes_nothing(monkeypatch, tmp_path):
    outbox, _ = _setup(monkeypatch, tmp_path)
    assert responder.answers_owed(tmp_path, outbox) == []


def test_a_pending_order_with_no_answer_is_owed(monkeypatch, tmp_path):
    outbox, _ = _setup(monkeypatch, tmp_path)
    _queue(tmp_path, NOTE)
    owed = responder.answers_owed(tmp_path, outbox)
    assert [o["note"] for o in owed] == [NOTE]
    assert owed[0]["why"] == "no answer written"


def test_an_answer_only_in_the_outbox_is_still_owed(monkeypatch, tmp_path):
    outbox, dest = _setup(monkeypatch, tmp_path)
    _queue(tmp_path, NOTE)
    (outbox / "2026-11-29-1500-from-LW-ANSWER-to-MAIN-x.md").write_text(
        f"## Re {NOTE}\nDONE\n", encoding="ascii")
    owed = responder.answers_owed(tmp_path, outbox)
    assert [o["why"] for o in owed] == ["answer not delivered"]
    assert list(dest.iterdir()) == []  # read-only: nothing delivered


def test_a_delivered_answer_is_not_owed(monkeypatch, tmp_path):
    outbox, dest = _setup(monkeypatch, tmp_path)
    _queue(tmp_path, NOTE)
    body = f"## Re {NOTE}\nDONE\n".encode("ascii")
    (outbox / "2026-11-29-1500-from-LW-ANSWER-to-MAIN-x.md").write_bytes(body)
    (dest / "2026-11-29-1500-from-LW-ANSWER-to-MAIN-x.md").write_bytes(body)
    assert responder.answers_owed(tmp_path, outbox) == []


def test_the_cli_prints_the_count(monkeypatch, tmp_path, capsys):
    outbox, _ = _setup(monkeypatch, tmp_path)
    _queue(tmp_path, NOTE)
    monkeypatch.setattr(responder.lw_headless_env, "FLEET_ROOT", tmp_path)
    monkeypatch.setattr(responder, "OUTBOX", outbox)
    rc = responder.main(["--answers-owed"])
    out = capsys.readouterr().out
    assert rc == 0
    assert out.splitlines()[0] == "answers owed: 1"
    assert NOTE in out


# W48 LW-2 close (MAIN INFORMATION 2026-11-29-1512): an ORDER whose body forbids
# a reply (fleet_inbox.forbids_reply, kit v33) is answered by work, never owed.
NO_REPLY = "2026-11-08-1200-from-MAIN-ORDER-ALL-x-ONE-ANSWER.md"


def test_an_order_whose_body_forbids_a_reply_is_not_owed(monkeypatch, tmp_path):
    outbox, _ = _setup(monkeypatch, tmp_path)
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / NO_REPLY).write_text(
        "# ORDER\nDo the thing.\nNo reply needed; do not send an ANSWER.\n",
        encoding="ascii")
    _queue(tmp_path, NO_REPLY)
    assert responder.answers_owed(tmp_path, outbox, inbox) == []


def test_an_ordinary_order_in_the_inbox_is_still_owed(monkeypatch, tmp_path):
    outbox, _ = _setup(monkeypatch, tmp_path)
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / NOTE).write_text("# ORDER\nDo the thing and answer.\n", encoding="ascii")
    _queue(tmp_path, NOTE)
    owed = responder.answers_owed(tmp_path, outbox, inbox)
    assert [o["why"] for o in owed] == ["no answer written"]


def test_a_queued_order_missing_from_the_inbox_is_still_owed(monkeypatch, tmp_path):
    outbox, _ = _setup(monkeypatch, tmp_path)
    _queue(tmp_path, NO_REPLY.replace("ONE-ANSWER", "plain"))
    owed = responder.answers_owed(tmp_path, outbox, tmp_path / "no_inbox")
    assert len(owed) == 1
