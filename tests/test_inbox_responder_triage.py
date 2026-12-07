"""FLEET-KIT v8 item 14 (MAIN 0310): the responder classifies FIRST.

LW has no separate lane loop for mail - `tools/lw_inbox_responder.py` IS the
loop for inbox purposes (MAIN 0310 section 4). Per tick it now runs the kit's
free `fleet_inbox.classify()` before anything can spawn:

  skip   - own note / TERMINAL / no-reply: marked seen, nothing else;
  ack    - ACK / INFORMATION / TERMINAL / ANSWER class, or past the hop limit:
           marked seen + a ledger line, NO spawn, NO note;
  work   - ORDER / FIX / RULING: the existing child run, kind="inbox";
  triage - anything else: ONE run with the kit's TRIAGE_SPAWN (sonnet, effort
           low), kind="triage"; parse_verdict() decides NOREPLY / ACK / ANSWER.

Outbound notes are capped at 6 per local day (ORDER / FIX / RULING exempt) and
every note the responder writes carries a `HOP: <n>` line.

Hermetic: every spawn is intercepted at `lw_headless_env.spawn` (conftest
already points the kit's FLEET_ROOT at a tmp dir), the carrier row and the
outbox are tmp paths, and the clock is the real one only for the local day.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import lw_inbox_responder as responder  # noqa: E402

fi = responder.fleet_inbox


@pytest.fixture(autouse=True)
def _isolated(monkeypatch, tmp_path):
    """No arm reads the operator's HALT, carriers or outbox, or writes the live log."""
    monkeypatch.setattr(responder, "HALT_PATH", tmp_path / "never-HALT")
    monkeypatch.setattr(responder, "RUNLOG_PATH", tmp_path / "live-runs-never.jsonl")
    monkeypatch.setattr(responder, "CARRIERS_PATH", tmp_path / "carriers.json")
    monkeypatch.setattr(responder, "OUTBOX", tmp_path / "lw_outbox")


@pytest.fixture
def spawns(monkeypatch):
    """Every headless run, recorded at the kit adapter; none starts."""
    calls: list[dict] = []
    replies: dict[str, str] = {}

    def _fake(prompt, **kw):
        calls.append({"prompt": prompt, **kw})
        return {"rc": 0, "model": kw.get("model"), "effort": kw.get("effort"),
                "duration_s": 1, "result": replies.get(kw.get("note"), "VERDICT: ACK")}

    monkeypatch.setattr(responder.lw_headless_env, "spawn", _fake)
    _fake.calls, _fake.replies = calls, replies
    return _fake


def _tick(tmp_path: Path, inbox: Path) -> dict:
    import io
    from contextlib import redirect_stdout
    buf = io.StringIO()
    with redirect_stdout(buf):
        assert responder.main(["--once", "--inbox", str(inbox),
                               "--state", str(tmp_path / "seen.json"),
                               "--runlog", str(tmp_path / "runs.jsonl")]) == 0
    return json.loads(buf.getvalue())


@pytest.fixture
def inbox(tmp_path, spawns):
    box = tmp_path / "moon_sync_inbox"
    box.mkdir()
    (box / "2026-10-01-0001-from-RC-FYI-baseline.md").write_text("old", encoding="utf-8")
    assert _tick(tmp_path, box)["cold_start"] is True
    assert spawns.calls == []
    return box


def _write(inbox: Path, name: str, body: str = "body\n") -> Path:
    p = inbox / name
    p.write_text(body, encoding="utf-8")
    return p


def _fleet_root() -> Path:
    return Path(responder.lw_headless_env.FLEET_ROOT)


# --------------------------------------------------------------------------
# ack class: zero spawns, a ledger line, no note
# --------------------------------------------------------------------------

@pytest.mark.parametrize("name", [
    "2026-10-05-0001-from-RC-ACK-got-it.md",
    "2026-10-05-0002-from-CS-INFORMATION-fyi-numbers.md",
    "2026-10-05-0003-from-SS-ANSWER-to-LW-0250-measured.md",
    "2026-10-05-0004-from-MAIN-RESPONDER-ANSWER-x.md",
])
def test_an_ack_class_note_spawns_nothing_and_is_marked_seen(tmp_path, inbox, spawns, name):
    _write(inbox, name)
    payload = _tick(tmp_path, inbox)
    assert spawns.calls == []
    assert payload["spawned"] == []
    assert [a["note"] for a in payload["acked"]] == [name]
    assert responder.new_notes(inbox, tmp_path / "seen.json") == []
    ledger = [json.loads(ln) for ln in (_fleet_root() / fi.SEEN_REL).read_text(
        encoding="utf-8").splitlines()]
    assert [(d["note"], d["action"]) for d in ledger] == [(name, fi.ACK)]
    rec = json.loads((tmp_path / "runs.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert rec["event"] == "cycle" and [a["note"] for a in rec["acked"]] == [name]
    assert not (_fleet_root() / fi.OUTBOUND_REL).exists()


def test_a_note_past_the_hop_limit_is_acked_not_triaged(tmp_path, inbox, spawns):
    name = "2026-10-05-0005-from-RC-QUESTION-about-x.md"
    _write(inbox, name, "# From RC - QUESTION\n\nHOP: 2\n\nwhy?\n")
    payload = _tick(tmp_path, inbox)
    assert spawns.calls == []
    assert [a["note"] for a in payload["acked"]] == [name]


def test_acks_never_consume_the_per_cycle_spawn_cap(tmp_path, inbox, spawns):
    for i in range(responder.MAX_SPAWNS_PER_CYCLE + 2):
        _write(inbox, f"2026-10-05-01{i:02d}-from-RC-ACK-n{i}.md")
    order = "2026-10-05-0200-from-MAIN-ORDER-to-LW-do-x.md"
    _write(inbox, order)
    payload = _tick(tmp_path, inbox)
    assert [c["note"] for c in spawns.calls] == [order]
    assert len(payload["acked"]) == responder.MAX_SPAWNS_PER_CYCLE + 2


# --------------------------------------------------------------------------
# work class: the existing child run, kind="inbox"
# --------------------------------------------------------------------------

@pytest.mark.parametrize("cls", ["ORDER", "FIX", "RULING"])
def test_a_work_note_spawns_the_child_with_kind_inbox(tmp_path, inbox, spawns, cls):
    name = f"2026-10-05-0300-from-RC-{cls}-to-LW-do-x.md"
    _write(inbox, name)
    payload = _tick(tmp_path, inbox)
    (call,) = spawns.calls
    assert call["kind"] == "inbox"
    assert call["note"] == name
    assert call["extra"] == responder.RESPONDER_EXTRA      # the existing escalation path
    assert [(s["note"], s["kind"]) for s in payload["spawned"]] == [(name, "inbox")]
    assert responder.new_notes(inbox, tmp_path / "seen.json") == []


def test_the_child_prompt_carries_the_hop_line_and_the_outbound_cap(tmp_path):
    note = tmp_path / "2026-10-05-0301-from-MAIN-ORDER-to-LW-x.md"
    note.write_text("# From MAIN - ORDER to LW\n\nHOP: 1\n", encoding="utf-8")
    prompt = responder.spawn_prompt(note)
    assert "HOP: 2" in prompt
    assert "--outbound-check" in prompt and "--outbound-record" in prompt
    assert "ORDER, FIX or RULING" in prompt
    prompt.encode("ascii")


def test_a_work_note_at_the_hop_limit_is_still_worked_but_told_not_to_reply(tmp_path):
    note = tmp_path / "2026-10-05-0302-from-RC-ORDER-to-LW-x.md"
    note.write_text("# From RC - ORDER\n\nHOP: 2\n", encoding="utf-8")
    assert fi.classify(note.name, "LW", note.read_text(encoding="utf-8")).action == fi.WORK
    assert "send NO reply note" in responder.spawn_prompt(note)


# --------------------------------------------------------------------------
# triage: exactly one sonnet/low run, kind="triage"
# --------------------------------------------------------------------------

def test_an_unclassified_note_gets_exactly_one_triage_run(tmp_path, inbox, spawns):
    name = "2026-10-05-0400-from-RC-QUESTION-how-many-tests.md"
    _write(inbox, name, "# From RC - QUESTION\n\nhow many tests?\n")
    payload = _tick(tmp_path, inbox)
    (call,) = spawns.calls
    assert call["kind"] == "triage"
    assert call["note"] == name
    # Kit v11 ruling R1: every triage spawn takes the kit's
    # triage_spawn_kwargs(floors_in_hooks); LW's floors live in hooks, so the
    # run is non-bare and the flag reaches check_door. No local override.
    for key, value in fi.triage_spawn_kwargs(True).items():
        assert call[key] == value, key
    assert call["bare"] is False and call["floors_in_hooks"] is True
    assert not hasattr(responder, "TRIAGE_PARAMS")
    assert call["prompt"] == fi.triage_prompt(name, "# From RC - QUESTION\n\nhow many tests?\n")
    assert not call.get("extra")                 # triage does no work
    assert [(s["note"], s["kind"], s["triage"]) for s in payload["spawned"]] == [
        (name, "triage", "ACK")]
    assert responder.new_notes(inbox, tmp_path / "seen.json") == []
    ledger = (_fleet_root() / fi.SEEN_REL).read_text(encoding="utf-8")
    assert '"verdict": "ACK"' in ledger


def test_a_triage_answer_goes_out_as_one_batched_note_with_a_hop_line(tmp_path, inbox, spawns):
    dest = tmp_path / "rc_inbox"
    dest.mkdir()
    (tmp_path / "carriers.json").write_text(json.dumps({"RC": {"inbox": str(dest)}}),
                                            encoding="utf-8")
    names = ["2026-10-05-0500-from-RC-QUESTION-a.md", "2026-10-05-0501-from-RC-QUESTION-b.md"]
    for n in names:
        _write(inbox, n)
        spawns.replies[n] = f"VERDICT: ANSWER\nanswer for {n}"
    payload = _tick(tmp_path, inbox)
    (out,) = list(dest.iterdir())
    body = out.read_text(encoding="ascii")
    assert "HOP: 2" in body.splitlines()
    assert all(f"## Re {n}" in body for n in names)
    assert "-from-LW-ANSWER-to-RC-" in out.name
    assert (responder.OUTBOX / out.name).read_bytes() == out.read_bytes()
    (sent,) = payload["outbound"]
    assert sent["sent"] is True and sent["reached"] == "1/1" and sent["parts"] == 2
    assert fi.OutboundCap(_fleet_root()).used() == 1


def test_a_triage_answer_with_no_carrier_row_is_logged_not_lost(tmp_path, inbox, spawns):
    name = "2026-10-05-0502-from-CS-QUESTION-a.md"
    _write(inbox, name)
    spawns.replies[name] = "VERDICT: ANSWER\nthe answer"
    payload = _tick(tmp_path, inbox)
    (held,) = payload["outbound"]
    assert held["sent"] is False and "carrier" in held["why"]
    assert held["answers"] == [{"note": name, "text": "the answer"}]
    assert fi.OutboundCap(_fleet_root()).used() == 0


# --------------------------------------------------------------------------
# outbound cap: OUTBOUND_CAP a day (12 since kit v20.1), ORDER / FIX / RULING exempt
# --------------------------------------------------------------------------

def _spend_cap(n: int = fi.OUTBOUND_CAP) -> None:
    cap = fi.OutboundCap(_fleet_root())
    for i in range(n):
        assert cap.record(f"spent-{i}.md", "ANSWER", "RC") is not None


def test_cap_exhaustion_blocks_a_seventh_non_exempt_note(tmp_path, inbox, spawns):
    _spend_cap()
    dest = tmp_path / "rc_inbox"
    dest.mkdir()
    (tmp_path / "carriers.json").write_text(json.dumps({"RC": {"inbox": str(dest)}}),
                                            encoding="utf-8")
    name = "2026-10-05-0600-from-RC-QUESTION-seventh.md"
    _write(inbox, name)
    spawns.replies[name] = "VERDICT: ANSWER\nwould be the seventh"
    payload = _tick(tmp_path, inbox)
    assert list(dest.iterdir()) == []
    (held,) = payload["outbound"]
    assert held["sent"] is False and "cap" in held["why"]
    assert fi.OutboundCap(_fleet_root()).used() == fi.OUTBOUND_CAP


def test_the_outbound_cli_refuses_the_seventh_and_exempts_orders(capsys):
    _spend_cap()
    assert responder.main(["--outbound-check", "ANSWER"]) == 1
    assert json.loads(capsys.readouterr().out)["allow"] is False
    assert responder.main(["--outbound-check", "ORDER"]) == 0
    assert json.loads(capsys.readouterr().out)["allow"] is True


def test_the_outbound_cli_records_a_note(capsys):
    assert responder.main(["--outbound-record", "x.md", "ANSWER", "MAIN"]) == 0
    capsys.readouterr()
    assert fi.OutboundCap(_fleet_root()).used() == 1


# --------------------------------------------------------------------------
# RRF-2.8 (MAIN REPO-REVIEW 2.8): ONE answer channel per note. A worked note
# (ORDER / FIX / RULING) is answered by its child's reply ONLY; a triaged note
# by the tick's batched answer ONLY; an interactive session claims the note
# before it batches one. The first claim owns the note; every other channel
# sends nothing for it.
# --------------------------------------------------------------------------

def test_a_worked_order_is_owned_by_the_child_channel(tmp_path, inbox, spawns):
    name = "2026-10-05-0700-from-MAIN-ORDER-to-LW-do-x.md"
    _write(inbox, name)
    _tick(tmp_path, inbox)
    assert responder.answer_channel(name) == "child"


def test_the_tick_sends_no_batched_answer_for_a_note_another_channel_owns(
        tmp_path, inbox, spawns):
    dest = tmp_path / "rc_inbox"
    dest.mkdir()
    (tmp_path / "carriers.json").write_text(json.dumps({"RC": {"inbox": str(dest)}}),
                                            encoding="utf-8")
    owned, free = ("2026-10-05-0701-from-RC-QUESTION-owned.md",
                   "2026-10-05-0702-from-RC-QUESTION-free.md")
    assert responder.claim_answer_channel(owned, "session") == "session"
    for n in (owned, free):
        _write(inbox, n)
        spawns.replies[n] = f"VERDICT: ANSWER\nanswer for {n}"
    payload = _tick(tmp_path, inbox)
    (out,) = list(dest.iterdir())
    body = out.read_text(encoding="ascii")
    assert f"## Re {free}" in body and owned not in body
    (sent,) = payload["outbound"]
    assert sent["parts"] == 1 and sent["dropped"] == [{"note": owned, "owner": "session"}]
    assert responder.answer_channel(free) == "tick"


def test_send_answers_holds_everything_when_every_part_is_owned_elsewhere(tmp_path):
    name = "2026-10-05-0703-from-RC-QUESTION-x.md"
    responder.claim_answer_channel(name, "child")
    rec = responder.send_answers("RC", [(name, "text", 1)])
    assert rec["sent"] is False and "answer channel" in rec["why"]
    assert fi.OutboundCap(_fleet_root()).used() == 0


# MAIN FIX 2026-11-27-1610: the v32 ANSWER sat in LW's outbox only. The note
# was claimed by "child", the child wrote the outbox copy, the tick's sender
# dropped the child-owned part and nothing delivered the file. The sender now
# delivers an already-written outbox answer for an owned part, exactly once.

def _child_wrote_outbox_answer(tmp_path, name: str, dest: str = "MAIN"):
    box = tmp_path / f"{dest.lower()}_inbox"
    box.mkdir(exist_ok=True)
    (tmp_path / "carriers.json").write_text(json.dumps({dest: {"inbox": str(box)}}),
                                            encoding="utf-8")
    responder.OUTBOX.mkdir(parents=True, exist_ok=True)
    reply = responder.OUTBOX / f"2026-11-17-0412-from-LW-ANSWER-to-{dest}-batched-1-answers.md"
    reply.write_bytes(f"# From LW - ANSWER\n\nHOP: 2\n\n## Re {name}\n\nDONE\n".encode())
    return box, reply


def test_the_sender_delivers_a_child_owned_answer_already_in_the_outbox(tmp_path):
    name = "2026-11-16-1947-from-MAIN-ORDER-to-ALL-EIGHT-FLEET-KIT-v32-ONE-ANSWER.md"
    assert responder.claim_answer_channel(name, "child") == "child"
    box, reply = _child_wrote_outbox_answer(tmp_path, name)
    rec = responder.send_answers("MAIN", [(name, "tick text", 1)])
    (copy,) = list(box.iterdir())
    assert copy.name == reply.name and copy.read_bytes() == reply.read_bytes()
    (st,) = rec["stranded"]
    assert st["note"] == reply.name and st["reached"] == "1/1" and st["delivered"] is True
    assert fi.OutboundCap(_fleet_root()).used() == 1
    again = responder.send_answers("MAIN", [(name, "tick text", 1)])
    assert len(list(box.iterdir())) == 1                       # exactly once
    assert again["stranded"][0]["delivered"] is False
    assert again["stranded"][0]["reached"] == "1/1"
    assert fi.OutboundCap(_fleet_root()).used() == 1
    assert responder.answer_channel(name) == "child"           # first claim still wins


def test_a_copy_already_delivered_under_another_name_is_not_sent_twice(tmp_path):
    name = "2026-11-16-1948-from-MAIN-ORDER-to-LW-x.md"
    responder.claim_answer_channel(name, "child")
    box, reply = _child_wrote_outbox_answer(tmp_path, name)
    (box / "renamed-by-the-child.md").write_bytes(reply.read_bytes())
    rec = responder.send_answers("MAIN", [(name, "t", 1)])
    assert len(list(box.iterdir())) == 1
    assert rec["stranded"][0]["delivered"] is False
    assert fi.OutboundCap(_fleet_root()).used() == 0


def test_a_different_file_under_the_same_name_is_never_overwritten(tmp_path):
    name = "2026-11-16-1949-from-MAIN-ORDER-to-LW-y.md"
    responder.claim_answer_channel(name, "child")
    box, reply = _child_wrote_outbox_answer(tmp_path, name)
    (box / reply.name).write_bytes(b"someone else")
    rec = responder.send_answers("MAIN", [(name, "t", 1)])
    assert (box / reply.name).read_bytes() == b"someone else"
    assert rec["stranded"][0]["reached"] == "0/1"


def test_the_first_claim_owns_the_note(tmp_path):
    name = "2026-10-05-0704-from-MAIN-ORDER-to-LW-y.md"
    assert responder.answer_channel(name) is None
    assert responder.claim_answer_channel(name, "child") == "child"
    assert responder.claim_answer_channel(name, "tick") == "child"
    assert responder.claim_answer_channel(f"some/dir/{name}", "session") == "child"


def test_the_answer_channel_cli_claims_and_refuses_a_second_channel(capsys):
    name = "2026-10-05-0705-from-MAIN-ORDER-to-LW-z.md"
    assert responder.main(["--answer-channel", name, "session"]) == 0
    assert json.loads(capsys.readouterr().out) == {"note": name, "owner": "session",
                                                   "claimed": True}
    assert responder.main(["--answer-channel", name, "tick"]) == 1
    assert json.loads(capsys.readouterr().out)["owner"] == "session"


def test_the_child_prompt_names_its_reply_as_the_one_answer_channel(tmp_path):
    note = tmp_path / "2026-10-05-0706-from-MAIN-ORDER-to-LW-x.md"
    note.write_text("# From MAIN - ORDER to LW\n\nHOP: 1\n", encoding="utf-8")
    assert "ONE answer channel" in responder.spawn_prompt(note)


# --------------------------------------------------------------------------
# KITROLL-RACE (LW FIX 2026-11-29-2042 item 2, LEDGER 393; kit v35 rollout
# claim). The tick claimed the note's answer channel for "child" BEFORE
# kit.spawn refused it on the rollout claim, so the rollout's own ANSWER was
# then dropped by the sender ("every part is owned by another channel") with
# no child answer in the outbox to deliver. A note tonight's kit rollout has
# claimed for LW is held by the tick: no channel claim, no adoption, no
# spawn, not marked seen, no budget slot; once the claim ends it is worked.
# --------------------------------------------------------------------------

def _rollout_claim(monkeypatch, tmp_path, note: str, *, ahead_s: float = 3600) -> Path:
    import time
    claims = tmp_path / "rollout-claims"
    claims.mkdir(exist_ok=True)
    monkeypatch.setenv(fi.ENV_ROLLOUT_CLAIMS, str(claims))
    path = claims / f"{responder.SELF_CODE}.json"
    path.write_text(json.dumps({"note": note, "version": 36,
                                "until": time.time() + ahead_s}), encoding="ascii")
    return path


@pytest.mark.parametrize("name", [
    "2026-12-06-0400-from-MAIN-ORDER-to-ALL-kit-v37-adopt.md",
    "2026-12-06-0401-from-MAIN-QUESTION-to-LW-kit-v37-unclassified.md",
])
def test_a_rollout_claimed_note_is_held_not_claimed_or_spawned(
        monkeypatch, tmp_path, inbox, spawns, name):
    _rollout_claim(monkeypatch, tmp_path, name)
    _write(inbox, name)
    payload = _tick(tmp_path, inbox)
    assert spawns.calls == []
    assert responder.answer_channel(name) is None          # the rollout may answer
    assert payload["rollout_held"] == [name]
    assert payload["spawned"] == []
    assert responder.claim_answer_channel(name, "tick") == "tick"


def test_a_held_note_is_worked_once_the_rollout_claim_ends(
        monkeypatch, tmp_path, inbox, spawns):
    name = "2026-12-06-0402-from-MAIN-ORDER-to-ALL-kit-v37-adopt.md"
    claim = _rollout_claim(monkeypatch, tmp_path, name)
    _write(inbox, name)
    _tick(tmp_path, inbox)
    assert spawns.calls == []
    claim.unlink()
    payload = _tick(tmp_path, inbox)
    assert [c["note"] for c in spawns.calls] == [name]
    assert responder.answer_channel(name) == "child"
    assert payload.get("rollout_held", []) == []


def test_an_expired_rollout_claim_holds_nothing(monkeypatch, tmp_path, inbox, spawns):
    name = "2026-12-06-0403-from-MAIN-ORDER-to-ALL-kit-v37-adopt.md"
    _rollout_claim(monkeypatch, tmp_path, name, ahead_s=-1)
    _write(inbox, name)
    _tick(tmp_path, inbox)
    assert [c["note"] for c in spawns.calls] == [name]
    assert responder.answer_channel(name) == "child"


def test_a_rollout_claim_on_one_note_does_not_hold_another(
        monkeypatch, tmp_path, inbox, spawns):
    held = "2026-12-06-0404-from-MAIN-ORDER-to-ALL-kit-v37-adopt.md"
    other = "2026-12-06-0405-from-MAIN-ORDER-to-LW-other-work.md"
    _rollout_claim(monkeypatch, tmp_path, held)
    _write(inbox, held)
    _write(inbox, other)
    payload = _tick(tmp_path, inbox)
    assert [c["note"] for c in spawns.calls] == [other]
    assert payload["rollout_held"] == [held]
    assert responder.answer_channel(held) is None
