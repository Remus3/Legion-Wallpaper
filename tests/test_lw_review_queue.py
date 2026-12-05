"""MAIN ORDER 2026-12-04-2105 item LW-W49-4: one operator page listing every
slug waiting for approval (substate NEEDAUTH), with the needauth file path as
the thumbnail, the last gate numbers, and the approve / reject commands.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_review_queue as rq  # noqa: E402


def _tree(tmp_path):
    images = tmp_path / "images"
    folder = images / "5.Final Scratch" / "s1"
    folder.mkdir(parents=True)
    (folder / "s1_finalneedauth.png").write_bytes(b"png")
    (folder / "manifest.json").write_text(json.dumps({"transitions": [
        {"op": "ANNOTATE", "audit": {"gate": "G1", "verdict": "FAIL"}},
        {"op": "ANNOTATE", "audit": {"gate": "G1+G2", "verdict": "PASS", "reasons": [],
                                     "g1": {"metrics": {"lap_ratio": 1.0, "halo_pct": 0.0,
                                                        "msssim": 0.99, "lpips": 0.01}},
                                     "g2": {"verdict": "PASS"}}}]}), encoding="ascii")
    state = {"generated_ts": "T", "images": {
        "s1": {"state": "FINAL_SCRATCH", "substate": "NEEDAUTH",
               "stage_folder": "5.Final Scratch",
               "files": [{"name": "s1_finalneedauth.png"}]},
        "s2": {"state": "CLEAN_DONE", "substate": None, "stage_folder": "4.Cleaning Done",
               "files": []}}}
    p = tmp_path / "state.json"
    p.write_text(json.dumps(state), encoding="ascii")
    return p, images


def test_rows_list_only_waiting_slugs_with_last_gate(tmp_path):
    state, images = _tree(tmp_path)
    rows = rq.waiting_rows(state, images)
    assert [r["slug"] for r in rows] == ["s1"]
    r = rows[0]
    assert r["thumb"].endswith("s1_finalneedauth.png")
    assert r["verdict"] == "PASS" and r["gate"] == "G1+G2"
    assert "lap_ratio 1," in r["numbers"] and "g2 PASS" in r["numbers"]


def test_page_is_ascii_names_count_and_commands(tmp_path):
    state, images = _tree(tmp_path)
    page = rq.render(rq.waiting_rows(state, images), "T")
    assert page.isascii() and "\r" not in page
    assert "Waiting: 1" in page
    assert "python tools/lw_pipeline.py approve s1" in page
    assert "python tools/lw_pipeline.py reject s1" in page


def test_write_is_atomic_and_returns_count(tmp_path):
    state, images = _tree(tmp_path)
    out = tmp_path / "control" / "review_queue.md"
    assert rq.main(["--state", str(state), "--images", str(images), "--out", str(out)]) == 0
    assert "s1" in out.read_text(encoding="ascii")
    assert not out.with_name(out.name + ".tmp").exists()


def test_missing_manifest_reads_no_gate(tmp_path):
    state, images = _tree(tmp_path)
    (images / "5.Final Scratch" / "s1" / "manifest.json").unlink()
    assert rq.waiting_rows(state, images)[0]["verdict"] == "no gate record"
