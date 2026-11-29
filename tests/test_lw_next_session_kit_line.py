"""MAIN ORDER 2026-11-29-1415 item LW-4 (W48): /done writes the hand-off kit
line from ops/fleet_kit/MANIFEST.json, never by hand. `lw_next_session.py
--write` stamps a generated `KIT: v<n> (ops/fleet_kit/MANIFEST.json)` line and
rewrites any typed "Fleet kit is vN (...)" prose to the manifest version, so a
stale typed version cannot survive a /done.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_next_session as ns  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def test_kit_version_reads_the_manifest(tmp_path):
    m = tmp_path / "MANIFEST.json"
    m.write_text(json.dumps({"version": 41, "files": {}}), encoding="ascii")
    assert ns.kit_version(m) == 41


def test_kit_version_is_none_when_unreadable(tmp_path):
    assert ns.kit_version(tmp_path / "missing.json") is None


def test_the_live_manifest_is_read():
    doc = json.loads((ROOT / "ops" / "fleet_kit" / "MANIFEST.json").read_text(encoding="utf-8"))
    assert ns.kit_version() == doc["version"]


def test_the_kit_line_is_generated_once_under_session():
    text = ns.stamp_kit("NEXT SESSION\n------------\nSESSION: 4\nKIT: v2 (x)\nTask: a\n", 33)
    assert text.count("KIT:") == 1
    assert "SESSION: 4\nKIT: v33 (ops/fleet_kit/MANIFEST.json)\n" in text


def test_typed_kit_prose_is_rewritten_to_the_manifest():
    text = ns.stamp_kit("SESSION: 1\nContext: x. Fleet kit is v31 (323641d, LEDGER 378; "
                        "v30 c79d975, LEDGER 368); v18+ notes.\n", 33)
    assert "v31" not in text and "c79d975" not in text
    assert "Fleet kit is v33 (KIT line); v18+ notes." in text


def test_unknown_version_leaves_prose_and_says_unknown():
    text = ns.stamp_kit("SESSION: 1\nFleet kit is v31 (a).\n", None)
    assert "KIT: UNKNOWN" in text and "Fleet kit is v31 (a)." in text


def test_main_write_stamps_the_kit_line(tmp_path, monkeypatch):
    target = tmp_path / "LW-NEXT-SESSION.txt"
    target.write_text("NEXT SESSION\n------------\nSESSION: 9\n", encoding="ascii")
    src = tmp_path / "block.txt"
    src.write_text("NEXT SESSION\n------------\nTask: a\n", encoding="ascii")
    monkeypatch.setattr(ns, "resolve_target", lambda *a, **k: target)
    monkeypatch.setattr(ns, "compose_handoff", lambda text, engine=None: text)
    monkeypatch.setattr(ns, "write_handoff",
                        lambda text, **k: (target.write_text(text, encoding="ascii"), target)[1])
    monkeypatch.setattr(ns, "_answers_owed", lambda: [])
    monkeypatch.setattr(ns, "kit_version", lambda path=None: 77)
    assert ns.main(["--write", str(src)]) == 0
    assert "KIT: v77 (ops/fleet_kit/MANIFEST.json)" in target.read_text(encoding="ascii")
