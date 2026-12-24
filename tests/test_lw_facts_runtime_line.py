"""The runtime line of tools/lw_facts.py with no ops/runtime/health.json.

LW has no supervised process, so an absent health file is the normal state. The
line used to read "no runtime yet (product TBD)" long after the product was
defined (ADR-002), and every session start repeated it.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import lw_facts  # noqa: E402


def test_an_absent_health_file_is_normal_and_not_an_undefined_product(tmp_path, monkeypatch):
    monkeypatch.setattr(lw_facts, "_HEALTH", tmp_path / "health.json")
    anomalies: list[str] = []
    line, = lw_facts._health_lines(anomalies)

    assert anomalies == []
    assert "TBD" not in line
    assert "no supervised process" in line
