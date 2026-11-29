"""MAIN ORDER 2026-11-29-1415 item LW-2 (W48): /done prints the count of
answers owed and not yet sent. `lw_next_session.py --write` (the one tool /done
writes the hand-off with) stamps a generated `ANSWERS OWED: <n>` line under the
SESSION line and prints `answers owed: <n>`. An unreadable ledger reads
UNKNOWN, never fails /done.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_next_session as ns  # noqa: E402

BLOCK = "NEXT SESSION\n------------\nTask: a\nCHECKLIST:\n  - X: y\n"


def test_the_line_lands_under_the_session_line():
    text = ns.stamp_answers_owed("NEXT SESSION\n------------\nSESSION: 4\nTask: a\n", 0)
    assert text.splitlines()[2:4] == ["SESSION: 4", "ANSWERS OWED: 0"]


def test_a_typed_line_is_replaced_not_duplicated():
    text = ns.stamp_answers_owed("SESSION: 4\nANSWERS OWED: 7\nTask: a\n", 2)
    assert text.count("ANSWERS OWED:") == 1
    assert "ANSWERS OWED: 2" in text


def test_unknown_when_the_count_could_not_be_read():
    assert "ANSWERS OWED: UNKNOWN" in ns.stamp_answers_owed("SESSION: 1\n", None)


def test_owed_count_never_raises(monkeypatch):
    def boom():
        raise OSError("ledger unreadable")
    monkeypatch.setattr(ns, "_answers_owed", boom)
    assert ns.owed_count() is None


def test_main_write_prints_and_stamps_the_count(tmp_path, monkeypatch, capsys):
    target = tmp_path / "LW-NEXT-SESSION.txt"
    target.write_text("NEXT SESSION\n------------\nSESSION: 9\nTask: a\n", encoding="ascii")
    src = tmp_path / "block.txt"
    src.write_text(BLOCK, encoding="ascii")
    monkeypatch.setattr(ns, "resolve_target", lambda *a, **k: target)
    monkeypatch.setattr(ns, "compose_handoff", lambda text, engine=None: text)
    monkeypatch.setattr(ns, "write_handoff",
                        lambda text, **k: (target.write_text(text, encoding="ascii"), target)[1])
    monkeypatch.setattr(ns, "_answers_owed", lambda: [{"note": "n", "why": "w"}] * 3)
    assert ns.main(["--write", str(src)]) == 0
    assert "answers owed: 3" in capsys.readouterr().out
    assert "ANSWERS OWED: 3" in target.read_text(encoding="ascii")
