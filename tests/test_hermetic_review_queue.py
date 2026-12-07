"""HERMETIC-RQ: the live ops/loop/control/review_queue.md is rewritten by
operator-run tools (lw_presort, lw_review_queue after a first-pass batch) on
their own schedule. The kit's session guard snapshots ops/loop/control by
(size, mtime) and failed every xdist worker's session teardown (8 ERRORs on a
Tier-2 run) when that file moved mid-suite, although no test wrote it.

So the file is in conftest's extra_ignore (the headless_budget.json pattern),
and the protection moves to the writer: the one autouse redirect fixture points
both tools' default paths at tmp_path and refuses any replace() onto the live
file. These arms pin all three."""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

import pytest

import lw_review_queue as rq

REPO = Path(__file__).resolve().parents[1]
LIVE = REPO / "ops" / "loop" / "control" / "review_queue.md"
CONFTEST = Path(__file__).resolve().parent / "conftest.py"


def _sha(p: Path) -> str | None:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None


def _install_extra_ignore() -> tuple[str, ...]:
    tree = ast.parse(CONFTEST.read_text(encoding="ascii"))
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "install"
                and getattr(node.func.value, "id", "") == "fleet_test_guard"):
            for kw in node.keywords:
                if kw.arg == "extra_ignore":
                    return tuple(ast.literal_eval(kw.value))
    return ()


def test_live_review_queue_is_in_the_guard_extra_ignore():
    assert "ops/loop/control/review_queue.md" in _install_extra_ignore()


def test_review_queue_default_out_points_under_tmp_path(tmp_path):
    assert Path(rq.OUT).resolve() != LIVE.resolve()
    assert tmp_path in Path(rq.OUT).parents


def test_presort_default_review_md_points_under_tmp_path(tmp_path):
    import lw_presort as ps
    assert Path(ps.REVIEW_MD).resolve() != LIVE.resolve()
    assert tmp_path in Path(ps.REVIEW_MD).parents


def test_review_queue_main_with_default_out_never_writes_live(tmp_path):
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"generated_ts": "t", "images": {}}), encoding="ascii")
    before = _sha(LIVE)
    assert rq.main(["--state", str(state), "--images", str(tmp_path)]) == 0
    assert Path(rq.OUT).is_file()
    # A concurrent live writer may move the live file, so its sha is not the
    # proof; OUR write landing in tmp is, and the writer guard below refuses
    # any write onto the live path.
    assert before is None or LIVE.is_file()


def test_a_replace_onto_the_live_file_is_refused(tmp_path):
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"generated_ts": "t", "images": {}}), encoding="ascii")
    before = _sha(LIVE)
    with pytest.raises(RuntimeError, match="live review_queue.md"):
        rq.main(["--state", str(state), "--images", str(tmp_path), "--out", str(LIVE)])
    # Refused at the first write (the .tmp sibling), so nothing landed live.
    assert not LIVE.with_name(LIVE.name + ".tmp").exists()
    assert before is None or LIVE.is_file()
