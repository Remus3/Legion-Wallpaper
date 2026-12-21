"""STATE-TMP-COLLISION: two processes writing one state file at the same time.

2026-12-20 16:11:28: a desktop approve failed with WinError 32 replacing
pipeline_state.json.tmp while a cleaning batch wrote the same file. Every writer
used that one temp name. The overlap is forced here, without sleeps or threads:
the second writer runs inside the first one's replace.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_atomic  # noqa: E402
import lw_facts  # noqa: E402
import lw_pipeline as pl  # noqa: E402

windows_only = pytest.mark.skipif(os.name != "nt", reason="Windows sharing rules")


@pytest.fixture
def ctx(tmp_path):
    ctx = pl.Ctx(tmp_path / "images")
    ctx.state_path().parent.mkdir(parents=True)
    return ctx


def _state(c, world):
    pl.write_state(c, world)


def _shown(c, world):
    lw_facts._write_shown(c.state_path(), "sid", {world["w"]}, set())


def _reported(c, world):
    lw_facts._write_reported(c.state_path(), [world["w"]], sid="sid")


WRITERS = pytest.mark.parametrize("write", [_state, _shown, _reported])


def temps(ctx):
    return [p.name for p in ctx.state_path().parent.iterdir() if p.suffix == ".tmp"]


@WRITERS
def test_a_write_inside_another_writers_replace_breaks_neither(ctx, monkeypatch, write):
    real, landed, entered = os.replace, [], []

    def replace(src, dst):
        if not entered:
            entered.append(True)
            write(ctx, {"w": "second"})
        real(src, dst)
        landed.append(Path(dst).read_text(encoding="utf-8"))
    # Path.replace and os.replace are separate entry points to the same call.
    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(Path, "replace", lambda self, dst: replace(self, dst))
    write(ctx, {"w": "first"})
    assert ["second" in x for x in landed] == [True, False]
    assert "first" in landed[1] and json.loads(landed[1])
    assert temps(ctx) == []


@windows_only
@WRITERS
def test_another_writers_open_temp_file_does_not_block_the_replace(ctx, write):
    """The logged failure itself: WinError 32 comes from an open SOURCE file."""
    shared = ctx.state_path().with_name(ctx.state_path().name + ".tmp")
    with open(shared, "w", encoding="utf-8") as peer:
        peer.write("half of another writer's")
        write(ctx, {"w": "mine"})
    assert "mine" in ctx.state_path().read_text(encoding="utf-8")


@windows_only
def test_a_reader_holding_the_target_only_delays_the_write(ctx, monkeypatch):
    pl.write_state(ctx, {"w": "old"})
    reader = open(ctx.state_path(), encoding="utf-8")  # noqa: SIM115
    monkeypatch.setattr(lw_atomic.time, "sleep", lambda s: reader.close())
    pl.write_state(ctx, {"w": "new"})
    assert reader.closed  # the first replace was refused
    assert json.loads(ctx.state_path().read_text(encoding="utf-8")) == {"w": "new"}


@windows_only
def test_a_reader_that_never_lets_go_fails_and_leaves_the_old_file(ctx, monkeypatch):
    path = ctx.state_path()
    path.write_text("old", encoding="utf-8")
    with open(path, encoding="utf-8"), pytest.raises(PermissionError):
        lw_atomic.write_text(path, "new", wait_s=0.05)
    assert path.read_text(encoding="utf-8") == "old" and temps(ctx) == []


@pytest.mark.parametrize("exc", [PermissionError("not a sharing violation"),
                                 FileNotFoundError("gone"), KeyboardInterrupt()])
def test_any_other_failure_raises_at_once_and_cleans_up(ctx, monkeypatch, exc):
    path = ctx.state_path()
    path.write_text("old", encoding="utf-8")

    def refuse(src, dst):
        raise exc

    def never(s):
        raise AssertionError("retried")
    monkeypatch.setattr(os, "replace", refuse)
    monkeypatch.setattr(lw_atomic.time, "sleep", never)
    with pytest.raises(type(exc)):
        lw_atomic.write_text(path, "new")
    assert path.read_text(encoding="utf-8") == "old" and temps(ctx) == []
