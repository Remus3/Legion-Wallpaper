"""PIPE-SCAN-RACE: a slug folder that moves while the post-op scan walks the tree.

On 2026-12-20 twelve desktop approves crashed AFTER the picture had moved (eleven
FileNotFoundError in the refresh_state scan, one PermissionError on its state
file), so the approve stood but its wallpaper_decisions.jsonl row was never
written and undo could not see it. The race is reproduced without sleeps: the
move runs inside the scan's own iterdir call on the folder. Temp trees only.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lw_pipeline as pl  # noqa: E402
import lw_wallpaper_rotate as rot  # noqa: E402
from test_lw_shortcut_advance import Desk, waiting  # noqa: E402

FIRST_DONE = pl.DONE_DIR["first"]
CLEAN_SCRATCH = pl.SCRATCH_DIR["clean"]


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setattr(rot, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(rot, "ROOT", tmp_path)
    monkeypatch.delenv("LW_LOG_DIR", raising=False)
    return Desk(tmp_path)


@pytest.fixture
def on_list(monkeypatch):
    """on_list(folder, action): run action once, just before folder is listed."""
    real, hooks = Path.iterdir, {}

    def iterdir(self):
        action = hooks.pop(self, None)
        if action is not None:
            action()
        return real(self)
    monkeypatch.setattr(Path, "iterdir", iterdir)
    return hooks.__setitem__


def bystander(desk, slug="lux"):
    """Another slug in 2.First Pass Done, and the move a batch makes of it."""
    src = desk.slug(FIRST_DONE, slug, {"firstinitial.jpg": b"src", "firstdone.png": b"f"})
    return src, lambda: shutil.move(src, desk.images / CLEAN_SCRATCH / slug)


def world(desk):
    return json.loads(pl.Ctx(desk.images).state_path().read_text(encoding="utf-8"))


def broken_refresh(monkeypatch, exc):
    def boom(ctx, world):
        raise exc
    monkeypatch.setattr(pl, "write_state", boom)


# ------------------------------------------------------------------ the scan

def test_scan_reports_a_folder_moved_mid_scan_at_its_new_stage(desk, on_list):
    src, move = bystander(desk)
    on_list(src, move)
    got = pl.scan_tree(pl.Ctx(desk.images))
    assert not src.exists()
    assert got["images"]["lux"]["stage_folder"] == CLEAN_SCRATCH
    assert got["counts"]["clean_scratch"] == 1 and got["counts"]["first_done"] == 0


def test_verify_scan_survives_the_same_move(desk, on_list):
    src, move = bystander(desk)
    on_list(src, move)
    got = pl.scan_tree(pl.Ctx(desk.images), verify=True)
    assert all(f["sha256"] for f in got["images"]["lux"]["files"])


def test_scan_leaves_out_a_slug_removed_mid_scan_and_keeps_no_half_anomalies(desk, on_list):
    src, _ = bystander(desk)
    scratch = desk.images / CLEAN_SCRATCH / "lux"
    scratch.mkdir()
    (src / "junk.txt").write_bytes(b"x")  # an anomaly found before the race fires

    def remove():
        shutil.rmtree(src)
        shutil.rmtree(scratch)
    on_list(scratch, remove)
    shutil.rmtree(desk.images / pl.BACKUP / "lux")
    got = pl.scan_tree(pl.Ctx(desk.images))
    assert got["images"] == {} and got["anomalies"] == []


def test_a_stage_root_that_vanishes_mid_scan_still_raises(desk, on_list):
    src, _ = bystander(desk)
    on_list(src, lambda: shutil.rmtree(src.parent))
    with pytest.raises(FileNotFoundError):
        pl.scan_tree(pl.Ctx(desk.images))


def test_a_listing_that_never_settles_still_raises(desk, monkeypatch):
    src, _ = bystander(desk)
    real = Path.iterdir

    def iterdir(self):
        if self == src:
            raise FileNotFoundError(str(self))
        return real(self)
    monkeypatch.setattr(Path, "iterdir", iterdir)
    with pytest.raises(FileNotFoundError):
        pl.scan_tree(pl.Ctx(desk.images))


def test_an_unrelated_scan_error_is_not_retried_or_hidden(desk, on_list):
    src, _ = bystander(desk)

    def denied():
        raise PermissionError("denied")
    on_list(src, denied)
    with pytest.raises(PermissionError):
        pl.scan_tree(pl.Ctx(desk.images))


# --------------------------------------------------------- the approve's record

def test_approve_racing_a_move_writes_its_row_and_fresh_state(desk, on_list):
    waiting(desk)
    src, move = bystander(desk)
    on_list(src, move)
    assert desk.click("approve") == (0, "")
    assert not src.exists()  # the race did fire
    row = desk.decisions()[-1]
    assert (row["slug"], row["action"], row["to"]) == ("ahri", "approve", f"{FIRST_DONE}/ahri")
    assert world(desk)["images"]["lux"]["stage_folder"] == CLEAN_SCRATCH
    assert "crashed" not in desk.log()


@pytest.mark.parametrize("verb", ["approve", "reject"])
@pytest.mark.parametrize("exc", [FileNotFoundError("gone"), PermissionError("in use")])
def test_a_decision_whose_refresh_fails_keeps_its_row_and_can_be_undone(
        desk, monkeypatch, verb, exc):
    waiting(desk)
    before = desk.pipeline()
    with monkeypatch.context() as m:
        broken_refresh(m, exc)
        assert desk.click(verb) == (0, "")
    assert [(r["slug"], r["action"]) for r in desk.decisions()] == [("ahri", verb)]
    assert f"status refresh failed: {type(exc).__name__}: {exc}" in desk.log()
    assert desk.shows == ["other.png"]
    assert desk.undo("ahri")[0] == 0
    assert desk.pipeline() == before


def test_an_approve_whose_move_fails_still_fails_without_a_row(desk, monkeypatch):
    waiting(desk)

    def gone(*a, **k):
        raise FileNotFoundError("gone")
    monkeypatch.setattr(pl, "_complete_approve", gone)
    code, message = desk.click("approve")
    assert code == 1 and "could not approve ahri" in message
    assert not rot.decision_log_path(desk.cfg).exists() and desk.shows == []


def test_a_failed_refresh_still_surfaces_from_the_pipeline_command(desk, monkeypatch):
    waiting(desk)
    broken_refresh(monkeypatch, PermissionError("in use"))
    with pytest.raises(pl.StateRefreshError, match="in use") as err:
        pl.main(["--root", str(desk.images), "approve", "ahri"])
    assert isinstance(err.value.__cause__, PermissionError)


def test_row_is_written_when_the_approved_folder_itself_moves_on(desk, on_list):
    """A batch starts the next stage before the click reads what it left."""
    waiting(desk)
    done = desk.images / FIRST_DONE / "ahri"

    def run(argv):
        code = pl.main(argv)
        on_list(done, lambda: shutil.move(done, desk.images / CLEAN_SCRATCH / "ahri"))
        return code
    assert desk.click("approve", pipeline_fn=run) == (0, "")
    row = desk.decisions()[-1]
    assert (row["slug"], row["action"], row["after"]) == ("ahri", "approve", None)
    code, message = desk.undo("ahri")
    assert code == 2 and "changed after the decision" in message


# ------------------------------------------------- siblings: reject-shown, undo

@pytest.mark.parametrize("stage,files", [
    (FIRST_DONE, {"firstinitial.jpg": b"src", "firstdone.png": b"f"}),
    ("8.End Review", {"lastinitial.png": b"i", "lastdone.png": b"l"})])
def test_reject_shown_records_its_hold_when_a_refresh_fails(desk, monkeypatch, stage, files):
    """Its inner step refreshes too; a failure there must not skip the hold."""
    d = desk.slug(stage, "ahri", files)
    name = "ahri_firstdone.png" if stage == FIRST_DONE else "ahri_lastdone.png"
    broken_refresh(monkeypatch, PermissionError("in use"))
    with pytest.raises(Exception, match="in use"):
        pl.main(["--root", str(desk.images), "reject-shown", "ahri", "--file", name])
    assert not d.exists()
    last = pl.load_manifest(desk.folder("ahri"))["transitions"][-1]
    assert last["op"] == "REJECT" and last["params"]["hold"]


def test_undo_whose_refresh_fails_writes_its_row(desk, monkeypatch):
    waiting(desk)
    before = desk.pipeline()
    assert desk.click("approve")[0] == 0
    broken_refresh(monkeypatch, PermissionError("in use"))
    assert desk.undo("ahri")[0] == 0
    assert desk.pipeline() == before
    assert [r["action"] for r in desk.decisions()] == ["approve", "undo"]
    assert "status refresh failed" in desk.log()
