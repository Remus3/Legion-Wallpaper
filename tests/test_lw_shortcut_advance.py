"""Desktop approve / reject / previous / next (operator orders 2026-12-20, LEDGER 429).

A click decides the picture that was ON SCREEN when it was clicked (path plus
sha256), even if the rotation has moved since. Clicks queue and are worked in
order under the rotation lock; the desktop then advances once. A click that
worked is silent; one that did not opens one message box. Every decision can be
undone exactly. Every test runs on temp trees and a fake registry; none touches
the live images, deck, desktop or hive.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_ops_tasks  # noqa: E402
import lw_pipeline as pl  # noqa: E402
import lw_wallpaper_rotate as rot  # noqa: E402
import lw_wallpaper_sync as wsync  # noqa: E402

NOTE = rot.REJECT_NOTE
DECIDE = rot.decide_current


class Desk:
    """A pipeline tree, a wallpaper folder and a fake desktop."""

    def __init__(self, tmp):
        self.tmp = tmp
        self.images = tmp / "images"
        for d in [pl.ORIGINALS, *pl.SCRATCH_DIR.values(), *pl.DONE_DIR.values(), pl.BACKUP]:
            (self.images / d).mkdir(parents=True)
        self.root = tmp / "pics"
        self.root.mkdir()
        (self.root / "other.png").write_bytes(b"other")
        self.cfg = {"source_dir": str(self.root), "state_path": str(tmp / "deck.json"),
                    "sync_library": True}
        self.screen = ""
        self.shows = []
        self.apply_ok = True

    def slug(self, stage, slug, files, backup=None, ops=("INTAKE",)):
        d = self.images / stage / slug
        d.mkdir(parents=True)
        for art, data in files.items():
            (d / f"{slug}_{art}").write_bytes(data)
        man = pl.new_manifest(slug, "orig.jpg", pl.hashlib.sha256(b"src").hexdigest())
        for op in ops:
            pl.add_transition(man, op)
        (d / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
        b = self.images / pl.BACKUP / slug
        b.mkdir()
        for name, data in ({"orig.jpg": b"src"} if backup is None else backup).items():
            (b / name).write_bytes(data)
        return d

    def show(self, name):
        """The rotator put `name` up (deck, history and screen agree)."""
        self.screen = str(self.root / name)
        state = rot.load_state(self.cfg["state_path"], str(self.root))
        present = rot.scan_source(self.root, [".png", ".jpg"])
        state.update(last_shown=name, deck=[name, *[p for p in present if p != name]],
                     cursor=1, last_tick_utc=rot._utc_now_ms())
        rot._remember(state, self.root, name)
        rot.save_state(self.cfg["state_path"], state)

    def sync(self, root=None):
        plan = wsync.plan_library(self.images, self.root)
        wsync.apply(plan, self.root, recycle=lambda p: p.rename(self.tmp / ("bin_" + p.name)))

    def set_wallpaper(self, path):
        if not self.apply_ok:
            return False
        self.screen = path
        self.shows.append(Path(path).name)
        return True

    def click(self, verb, **kw):
        kw.setdefault("sync_fn", self.sync)
        return DECIDE(self.cfg, verb, images_dir=self.images, shown_fn=lambda: self.screen,
                      set_wallpaper_fn=self.set_wallpaper, rng=random.Random(5), **kw)

    def queue(self, verb):
        """A click captured now; worked later by drain()."""
        row, why = rot.capture(self.cfg, verb, shown_fn=lambda: self.screen)
        assert row is not None, why
        rot._append_jsonl(rot.queue_path(self.cfg), row)

    def drain(self, **kw):
        kw.setdefault("sync_fn", self.sync)
        with rot._rotation_lock(self.cfg, 1):
            return rot.drain_queue(self.cfg, images_dir=self.images,
                                   set_wallpaper_fn=self.set_wallpaper,
                                   rng=random.Random(5), **kw)

    def tree(self):
        """Pictures and pipeline, without the undo store (hard links only)."""
        return {str(p.relative_to(self.tmp)): p.read_bytes()
                for top in (self.images, self.root) for p in top.rglob("*")
                if p.is_file() and rot.UNDO_DIR not in p.relative_to(self.tmp).parts}

    def pipeline(self):
        """Every pipeline file, without the undo store."""
        return {p.relative_to(self.images).as_posix(): p.read_bytes()
                for p in self.images.rglob("*")
                if p.is_file() and p.relative_to(self.images).parts[0] != rot.UNDO_DIR}

    def folder(self, slug):
        found = pl.slug_folders(pl.Ctx(self.images), slug, include_backup=False)
        assert len(found) == 1
        return found[0]

    def state(self):
        return json.loads(Path(self.cfg["state_path"]).read_text(encoding="utf-8"))

    def log(self):
        return "".join(p.read_text(encoding="utf-8") for p in (self.tmp / "logs").glob("*.log"))

    def decisions(self):
        return [json.loads(x) for x in rot.decision_log_path(self.cfg).read_text(
            encoding="ascii").splitlines()]

    def undo(self, which="last"):
        return rot.undo(self.cfg, which, images_dir=self.images)


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setattr(rot, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(rot, "ROOT", tmp_path)  # ROOT / "images" is the fixture tree
    monkeypatch.delenv("LW_LOG_DIR", raising=False)
    return Desk(tmp_path)


def waiting(desk, slug="ahri"):
    desk.slug("1.First Pass Scratch", slug,
              {"firstinitial.jpg": b"src", "firstneedauth.png": b"cand"}, ops=("INTAKE", "SUBMIT"))
    desk.sync()
    desk.show(f"{slug}_firstneedauth.png")


def never(argv):
    raise AssertionError(f"lw_pipeline must not be called: {argv}")


def stays(desk, verb, word, **kw):
    """The click fails: nothing changes on disk, in the deck or on screen."""
    tree, state, screen = desk.tree(), desk.state(), desk.screen
    code, message = desk.click(verb, **kw)
    assert code != 0 and word in message
    assert (desk.tree(), desk.state(), desk.screen) == (tree, state, screen)
    assert desk.shows == []


# ---------------------------------------------------------------- A: waiting

@pytest.mark.parametrize("verb,stage,op", [
    ("approve", "2.First Pass Done", "APPROVE_FIRST"), ("reject", "1.First Pass Scratch", "REJECT")])
def test_a_waiting_picture_is_decided_and_the_desktop_moves_on(desk, verb, stage, op):
    waiting(desk)
    code, message = desk.click(verb)
    assert (code, message) == (0, "")
    assert desk.shows == ["other.png"] and desk.state()["last_shown"] == "other.png"
    assert desk.folder("ahri").parent.name == stage
    assert f"| ahri | {op} |" in (desk.tmp / "PIPELINE_LOG.md").read_text(encoding="ascii")
    assert f"{verb}-current image=ahri_firstneedauth.png" in desk.log()
    row = desk.decisions()[-1]
    assert (row["slug"], row["action"], row["to"]) == ("ahri", verb, f"{stage}/ahri")
    assert row["from"] == "1.First Pass Scratch/ahri" and row["sha256"]
    assert not (desk.root / "ahri_firstneedauth.png").exists()  # cannot come back as waiting


def test_a_no_wait_timer_a_click_right_after_a_change_still_decides(desk):
    waiting(desk)  # shown this very millisecond
    assert desk.click("approve")[0] == 0
    assert desk.folder("ahri").parent.name == "2.First Pass Done"


def test_a_the_next_picture_is_never_one_just_decided(desk):
    waiting(desk)
    (desk.root / "ahri_cleaninitial.png").write_bytes(b"older")
    (desk.root / "copy.png").write_bytes(b"cand")
    row = {"name": "ahri_firstneedauth.png", "size": 4,
           "sha256": pl.sha256_file(desk.root / "copy.png")}
    same = rot._same_picture(desk.root, [row], ["ahri"])
    present = rot.scan_source(desk.root, [".png"])
    state = rot.load_state(desk.cfg["state_path"])
    for seed in range(8):
        for cursor in (1, len(state["deck"])):
            _, _, pick, _ = rot.advance(state["deck"], cursor, present,
                                        rng=random.Random(seed), avoid=same)
            assert pick == "other.png"


# ------------------------------------------------------------ queue and races

def test_the_click_decides_what_was_on_screen_not_what_is_there_now(desk):
    """Captured A, then the scheduled rotation put up B before the lock came."""
    waiting(desk, "ahri")
    desk.slug("1.First Pass Scratch", "lux",
              {"firstinitial.jpg": b"l", "firstneedauth.png": b"lc"}, ops=("INTAKE", "SUBMIT"))
    desk.sync()
    desk.queue("approve")
    desk.show("lux_firstneedauth.png")
    assert desk.drain() == (0, "")
    assert desk.folder("ahri").parent.name == "2.First Pass Done"
    assert desk.folder("lux").parent.name == "1.First Pass Scratch"  # not the one clicked
    assert desk.shows and desk.shows[-1] not in ("ahri_firstneedauth.png", "ahri_firstdone.png")


def test_queued_clicks_are_worked_in_order_and_advance_once(desk):
    waiting(desk, "ahri")
    desk.queue("reject")
    desk.queue("approve")  # the same picture, clicked second
    assert desk.drain() == (0, "")
    assert desk.folder("ahri").parent.name == "1.First Pass Scratch"  # the reject came first
    assert [r["action"] for r in desk.decisions()] == ["reject", "none"]
    assert desk.shows == ["other.png"]


def test_a_rapid_double_click_decides_once(desk):
    waiting(desk)
    desk.queue("approve")
    desk.queue("approve")
    calls = []

    def run(argv):
        calls.append(argv[2])
        return pl.main(argv)
    assert desk.drain(pipeline_fn=run) == (0, "")
    assert calls == ["approve"] and desk.shows == ["other.png"]


def test_several_queued_advance_once_past_all_of_them(desk):
    waiting(desk, "ahri")
    desk.queue("approve")
    desk.slug("1.First Pass Scratch", "lux",
              {"firstinitial.jpg": b"l", "firstneedauth.png": b"lc"}, ops=("INTAKE", "SUBMIT"))
    desk.sync()
    desk.show("lux_firstneedauth.png")
    desk.queue("reject")
    assert desk.drain() == (0, "")
    assert desk.shows == ["other.png"]


def test_a_click_that_finds_the_lock_busy_is_kept_and_worked_by_the_next_tick(desk, monkeypatch):
    waiting(desk)
    monkeypatch.setattr(rot, "CLICK_LOCK_S", 0.1)
    with rot._rotation_lock(desk.cfg, 1):
        assert desk.click("approve", pipeline_fn=never) == (0, "")
    assert desk.shows == [] and rot._queue_pending(desk.cfg)
    code, pick = rot.tick(dict(desk.cfg, sync_library=False), set_wallpaper_fn=desk.set_wallpaper)
    assert code == 0 and pick == "other.png"
    assert not rot._queue_pending(desk.cfg)
    assert desk.folder("ahri").parent.name == "2.First Pass Done"


def test_a_decision_holds_the_lock_until_the_next_picture_is_up(desk):
    waiting(desk)

    def probe(path):
        with pytest.raises(lw_ops_tasks.LockBusy), rot._rotation_lock(desk.cfg, 0):
            pass
        return desk.set_wallpaper(path)
    code, _ = DECIDE(desk.cfg, "approve", images_dir=desk.images,
                     shown_fn=lambda: desk.screen, set_wallpaper_fn=probe, sync_fn=desk.sync)
    assert code == 0


# ------------------------------------------------------------ B: approve, else

@pytest.mark.parametrize("stage,files", [
    ("1.First Pass Scratch", {"firstinitial.png": b"src"}),
    ("2.First Pass Done", {"firstinitial.jpg": b"src", "firstdone.png": b"f"}),
    ("4.Cleaning Done", {"cleaninitial.png": b"f", "cleandone.png": b"c"})])
def test_b_approve_on_a_picture_that_is_not_waiting_only_advances(desk, stage, files):
    d = desk.slug(stage, "ahri", files)
    desk.sync()
    desk.show(wsync.best_in(d).name)
    pipeline = desk.pipeline()
    assert desk.click("approve", pipeline_fn=never) == (0, "")
    assert desk.shows == ["other.png"] and desk.pipeline() == pipeline


def test_b_approve_on_the_operators_own_file_only_advances(desk):
    (desk.root / "mine.png").write_bytes(b"mine")
    desk.show("mine.png")
    assert desk.click("approve", pipeline_fn=never)[0] == 0
    assert desk.shows == ["other.png"] and (desk.root / "mine.png").exists()


# ------------------------------------------------------------- C: reject, else

DONE_CASES = [
    # stage holding it, files, backup, picture rejected, stage it goes back to
    ("2.First Pass Done", {"firstinitial.jpg": b"src", "firstdone.png": b"f"}, None,
     "firstdone.png", "1.First Pass Scratch"),  # no backup of _firstdone
    ("4.Cleaning Done", {"firstinitial.jpg": b"src", "cleaninitial.png": b"f",
                         "cleandone.png": b"c"},
     {"orig.jpg": b"src", "ahri_cleaninitial.png": b"f"}, "cleandone.png",
     "3.Cleaning Scratch"),
    ("4.Cleaning Done", {"cleaninitial.png": b"same", "cleandone.png": b"same"},
     {"ahri_cleaninitial.png": b"same"}, "cleandone.png", "3.Cleaning Scratch"),
    ("6.Final Done", {"cleaninitial.png": b"f", "finalinitial.png": b"c", "finaldone.png": b"d"},
     None, "finaldone.png", "5.Final Scratch"),
    ("8.End Review", {"finalinitial.png": b"c", "lastinitial.png": b"d", "lastdone.png": b"e"},
     None, "lastdone.png", "7.Last Scratch"),
    ("3.Cleaning Scratch", {"firstinitial.jpg": b"src", "cleaninitial.png": b"f",
                            "cleanworking_01.png": b"w"}, None,
     "cleaninitial.png", "1.First Pass Scratch"),
    ("3.Cleaning Scratch", {"cleaninitial.png": b"f"}, None,
     "cleaninitial.png", "1.First Pass Scratch"),  # _firstinitial only in the backup
    ("5.Final Scratch", {"cleaninitial.png": b"f", "finalinitial.png": b"c"}, None,
     "finalinitial.png", "3.Cleaning Scratch"),
]


@pytest.mark.parametrize("stage,files,backup,art,to", DONE_CASES)
def test_c_reject_sends_the_work_back_loses_no_bytes_and_undoes(desk, stage, files, backup,
                                                                art, to):
    desk.slug(stage, "ahri", files, backup=backup)
    desk.sync()
    desk.show(f"ahri_{art}")
    before = desk.pipeline()
    assert desk.click("reject") == (0, "")
    assert desk.shows == ["other.png"]
    folder = desk.folder("ahri")
    assert folder.parent.name == to
    last = pl.load_manifest(folder)["transitions"][-1]
    assert (last["op"], last["note"]) == ("REJECT", NOTE) and last["params"]["hold"]
    assert "held off the rotation" in (desk.tmp / "PIPELINE_LOG.md").read_text(encoding="ascii")
    for _ in range(2):  # and it stays out across refreshes
        desk.sync()
        assert [p.name for p in desk.root.iterdir() if p.name.startswith("ahri")] == []
    kept = set(desk.pipeline().values()) | {
        p.read_bytes() for p in (desk.images / rot.UNDO_DIR).rglob("*") if p.is_file()}
    assert set(before.values()) <= kept  # no byte lost
    target = {v: k for k, v in pl.SCRATCH_DIR.items()}[to]
    assert list(folder.glob(f"ahri_{target}initial.*"))
    assert pl.scan_tree(pl.Ctx(desk.images), verify=True)["anomalies"] == []
    assert desk.undo("ahri")[0] == 0
    assert desk.pipeline() == before  # exactly as it was


def test_c_a_held_source_stays_in_first_pass_until_a_new_candidate(desk):
    """dmy4kn1, 2026-12-20: a portrait held for a directed crop, never processed."""
    d = desk.slug("1.First Pass Scratch", "ahri", {"firstinitial.jpg": b"src"},
                  ops=("INTAKE", "ANNOTATE"))
    desk.slug("1.First Pass Scratch", "lux", {"firstinitial.jpg": b"lux"})
    desk.sync()
    desk.show("ahri_firstinitial.jpg")
    assert desk.click("reject")[0] == 0
    assert (d / "ahri_firstinitial.jpg").read_bytes() == b"src"
    assert pl.load_manifest(d)["transitions"][-1]["params"] == {
        "hold": True, "shown": "ahri_firstinitial.jpg"}
    for _ in range(2):
        desk.sync()
        assert not (desk.root / "ahri_firstinitial.jpg").exists()
    assert (desk.root / "lux_firstinitial.jpg").exists()  # only the rejected one

    run = lambda *a: pl.main(["--root", str(desk.images), *a])  # noqa: E731
    cand = desk.tmp / "crop.png"
    cand.write_bytes(b"crop")
    assert run("save-working", "ahri", "--from", str(cand), "--tool", "manual") == 0
    desk.sync()
    assert not list(desk.root.glob("ahri_*"))  # a saved working is not a submit
    assert run("submit", "ahri") == 0
    desk.sync()
    assert (desk.root / "ahri_firstneedauth.png").exists()
    # The new candidate is rejected too: the source rejected before stays out.
    assert run("reject", "ahri") == 0
    desk.sync()
    assert not list(desk.root.glob("ahri_*"))


def test_c_the_operators_own_file_is_set_aside_not_deleted_and_undoes(desk):
    (desk.root / "mine.png").write_bytes(b"mine")
    aside = desk.root / rot.REJECTED_DIR
    aside.mkdir()
    (aside / "mine.png").write_bytes(b"an earlier one")
    desk.show("mine.png")
    assert desk.click("reject", pipeline_fn=never)[0] == 0
    assert (aside / "mine.png").read_bytes() == b"an earlier one"
    assert (aside / "mine.2.png").read_bytes() == b"mine"
    assert "mine.png" not in rot.scan_source(desk.root, [".png"])
    assert "mine.2.png" in desk.log()
    assert desk.undo("last")[0] == 0
    assert (desk.root / "mine.png").read_bytes() == b"mine"
    assert not (aside / "mine.2.png").exists()


def test_c_a_stale_copy_never_decides_the_version_that_replaced_it(desk):
    d = desk.slug("3.Cleaning Scratch", "ahri",
                  {"cleaninitial.png": b"f", "cleanneedauth.png": b"unseen"})
    (desk.root / "ahri_cleaninitial.png").write_bytes(b"f")
    desk.show("ahri_cleaninitial.png")
    assert desk.click("reject", pipeline_fn=never)[0] == 0
    assert (d / "ahri_cleanneedauth.png").read_bytes() == b"unseen"
    assert (desk.root / rot.REJECTED_DIR / "ahri_cleaninitial.png").read_bytes() == b"f"


def test_c_a_second_reject_does_not_send_a_slug_back_twice(desk):
    desk.slug("4.Cleaning Done", "ahri", {"firstinitial.jpg": b"src", "cleaninitial.png": b"s",
                                          "cleandone.png": b"s"})
    desk.sync()
    desk.show("ahri_cleandone.png")
    desk.apply_ok = False
    assert desk.click("reject")[0] != 0
    desk.apply_ok = True
    assert desk.click("reject")[0] == 0
    assert desk.folder("ahri").parent.name == "3.Cleaning Scratch"


# ------------------------------------------------------------------- undo

@pytest.mark.parametrize("verb", ["approve", "reject"])
def test_undo_puts_a_waiting_decision_back_exactly(desk, verb):
    waiting(desk)
    (desk.images / "1.First Pass Scratch/ahri/ahri_firstworking_01.png").write_bytes(b"w1")
    before = desk.pipeline()
    assert desk.click(verb)[0] == 0
    assert desk.pipeline() != before
    code, message = desk.undo("last")
    assert code == 0 and "put back" in message
    assert desk.pipeline() == before
    assert "| ahri | UNDO |" in (desk.tmp / "PIPELINE_LOG.md").read_text(encoding="ascii")
    assert desk.undo("last")[0] == 2  # nothing left to undo
    desk.sync()
    assert (desk.root / "ahri_firstneedauth.png").read_bytes() == b"cand"


def test_undo_refuses_when_the_slug_changed_since(desk):
    waiting(desk)
    assert desk.click("approve")[0] == 0
    (desk.images / "2.First Pass Done/ahri/ahri_firstdone.png").write_bytes(b"edited")
    after = desk.pipeline()
    code, message = desk.undo("ahri")
    assert code == 2 and "changed" in message and desk.pipeline() == after


def test_undo_by_slug_and_last(desk):
    waiting(desk, "ahri")
    assert desk.click("approve")[0] == 0
    waiting(desk, "lux")
    assert desk.click("reject")[0] == 0
    assert desk.undo("ahri")[0] == 0
    assert desk.folder("ahri").parent.name == "1.First Pass Scratch"
    assert pl.load_manifest(desk.folder("lux"))["transitions"][-1]["op"] == "REJECT"
    assert desk.undo("last")[0] == 0
    assert (desk.folder("lux") / "lux_firstneedauth.png").read_bytes() == b"cand"


def test_undo_from_the_command_line(desk, monkeypatch, capsys):
    waiting(desk)
    assert desk.click("approve")[0] == 0
    monkeypatch.setattr(rot, "load_config", lambda p: desk.cfg)
    assert rot.main(["undo", "last"]) == 0
    assert "put back" in capsys.readouterr().out
    assert desk.folder("ahri").parent.name == "1.First Pass Scratch"


# ----------------------------------------------------------- E: any other fault

def test_e_bytes_mismatch(desk):
    waiting(desk)
    (desk.root / "ahri_firstneedauth.png").write_bytes(b"older")
    stays(desk, "approve", "not the version in the pipeline", pipeline_fn=never)
    stays(desk, "reject", "not the version in the pipeline", pipeline_fn=never)


def test_e_the_pipeline_moved_on_between_click_and_work(desk):
    """Captured bytes no longer match the pipeline file when the queue is worked."""
    waiting(desk)
    desk.queue("approve")
    (desk.images / "1.First Pass Scratch/ahri/ahri_firstneedauth.png").write_bytes(b"redone")
    pipeline = desk.pipeline()
    code, message = desk.drain(pipeline_fn=never)
    assert code != 0 and "not the version in the pipeline" in message
    assert desk.pipeline() == pipeline and desk.shows == []


def test_e_a_picture_not_set_by_the_rotator(desk):
    waiting(desk)
    desk.screen = str(desk.tmp / "elsewhere.png")
    stays(desk, "approve", "not set by the rotator", pipeline_fn=never)


def test_e_pipeline_refusal_and_crash(desk):
    waiting(desk)

    def crash(argv):
        raise OSError("raw detail")

    def refuse(argv):
        print("error: raw reason")
        return 3
    stays(desk, "approve", "could not approve ahri", pipeline_fn=refuse)
    stays(desk, "reject", "could not reject ahri", pipeline_fn=crash)
    assert "raw reason" in desk.log() and "raw detail" in desk.log()


def test_e_no_way_back_refuses_before_anything_moves(desk):
    desk.slug("3.Cleaning Scratch", "ahri", {"cleaninitial.png": b"f"}, backup={})
    desk.sync()
    desk.show("ahri_cleaninitial.png")
    pipeline = desk.pipeline()
    code, message = desk.click("reject")
    assert code != 0 and "could not reject ahri" in message
    assert desk.pipeline() == pipeline and desk.shows == []


@pytest.mark.parametrize("spoil", ["lock", "manifest", "split"])
def test_e_a_slug_in_use_or_unreadable_is_left_alone(desk, spoil):
    d = desk.slug("4.Cleaning Done", "ahri", {"cleaninitial.png": b"f", "cleandone.png": b"c"})
    desk.sync()
    desk.show("ahri_cleandone.png")
    if spoil == "lock":
        (d / ".lw.lock").write_text("{}", encoding="ascii")
    elif spoil == "manifest":
        (d / "manifest.json").write_text("{", encoding="ascii")
    else:
        (desk.images / "3.Cleaning Scratch" / "ahri").mkdir()
    pipeline = desk.pipeline()
    code, message = desk.click("reject")
    assert code != 0 and "could not reject ahri" in message
    assert desk.pipeline() == pipeline and desk.shows == []


def test_e_a_file_that_cannot_be_moved(desk, monkeypatch):
    (desk.root / "mine.png").write_bytes(b"mine")
    desk.show("mine.png")

    def locked(*a):
        raise PermissionError("in use")
    monkeypatch.setattr(rot.os, "rename", locked)
    stays(desk, "reject", "could not move mine.png")


def test_e_decision_recorded_but_advance_failed(desk):
    waiting(desk)
    desk.apply_ok = False
    code, message = desk.click("approve")
    assert code != 0 and "decision recorded, advance failed" in message
    assert desk.folder("ahri").parent.name == "2.First Pass Done"


def test_e_no_other_picture_to_show(desk):
    (desk.root / "other.png").unlink()
    waiting(desk)
    code, message = desk.click("approve")
    assert code != 0 and "decision recorded, advance failed" in message and desk.shows == []


# ------------------------------------------------------------- previous / next

def rotation(desk, names):
    for name in names:
        (desk.root / name).write_bytes(name.encode())
        desk.show(name)


def nav(desk, direction):
    return rot.navigate(desk.cfg, direction, set_wallpaper_fn=desk.set_wallpaper,
                        sync_fn=lambda d: None, rng=random.Random(1))


def test_previous_walks_back_and_next_walks_forward_then_resumes(desk):
    rotation(desk, ["a.png", "b.png", "c.png"])
    assert nav(desk, -1)[0] == 0 and nav(desk, -1)[0] == 0
    assert desk.shows == ["b.png", "a.png"]
    assert nav(desk, 1)[0] == 0 and nav(desk, 1)[0] == 0
    assert desk.shows[-2:] == ["b.png", "c.png"]
    assert desk.state()["back"] == 0
    assert nav(desk, 1)[0] == 0  # history used up: the deck again
    assert len(desk.shows) == 5 and desk.state()["history"][-1][0] == desk.shows[-1]


def test_previous_skips_a_gone_or_changed_picture(desk):
    rotation(desk, ["a.png", "b.png", "c.png", "d.png"])
    (desk.root / "c.png").unlink()            # decided and retired
    (desk.root / "b.png").write_bytes(b"re-sourced")
    assert nav(desk, -1)[0] == 0
    assert desk.shows == ["a.png"]


def test_previous_at_the_start_does_nothing_silently(desk):
    rotation(desk, ["a.png"])
    state = desk.state()
    assert nav(desk, -1) == (0, "")
    assert desk.shows == [] and desk.state() == state


def test_a_picture_brought_back_is_decided_like_any_other(desk):
    waiting(desk)
    rotation(desk, ["b.png"])
    assert nav(desk, -1)[0] == 0
    assert desk.screen.endswith("ahri_firstneedauth.png")
    assert desk.click("approve")[0] == 0
    assert desk.folder("ahri").parent.name == "2.First Pass Done"
    assert desk.shows[-1] == "b.png"


def test_next_and_previous_respect_the_lock(desk, monkeypatch):
    rotation(desk, ["a.png", "b.png"])
    monkeypatch.setattr(rot, "CLICK_LOCK_S", 0.1)
    with rot._rotation_lock(desk.cfg, 1):
        assert nav(desk, -1)[0] != 0 and nav(desk, 1)[0] != 0
    assert desk.shows == []


def test_history_survives_a_reload(desk):
    rotation(desk, ["a.png", "b.png"])
    state = rot.load_state(desk.cfg["state_path"])
    assert [e[0] for e in state["history"]][-2:] == ["a.png", "b.png"]
    assert state["back"] == 0


# ----------------------------------------------------------------- the menu

class FakeHive:
    def __init__(self):
        self.keys = {}

    def get(self, path, name):
        return self.keys.get(path, {}).get(name)

    def set(self, path, name, data):
        self.keys.setdefault(path, {})[name] = data

    def delete(self, path):
        assert not any(k.startswith(path + "\\") for k in self.keys), "subkeys first"
        self.keys.pop(path, None)


PYW = r"X:\Py\pythonw.exe"
SCRIPT = r"E:\Legion Wallpaper\tools\lw_wallpaper_rotate.py"


def test_menu_commands_quote_the_space_and_run_windowless():
    cmd = rot.menu_command("next", PYW, SCRIPT)
    assert cmd == f'"{PYW}" "{SCRIPT}" next --notify'
    assert cmd.isascii()


def test_menu_install_check_uninstall_on_a_fake_hive(capsys):
    hive = FakeHive()
    assert rot.install_menu("check", hive, PYW, SCRIPT) == 1
    assert rot.install_menu("install", hive, PYW, SCRIPT) == 0
    snapshot = json.dumps(hive.keys, sort_keys=True)
    assert rot.install_menu("install", hive, PYW, SCRIPT) == 0  # idempotent
    assert json.dumps(hive.keys, sort_keys=True) == snapshot
    assert rot.install_menu("check", hive, PYW, SCRIPT) == 0
    base = rot.MENU_BASE
    labels = {hive.get(f"{base}\\{k}", "MUIVerb") for k in rot.MENU}
    assert labels == {"Previous wallpaper", "Next wallpaper",
                      "Decision-only wallpapers: off", "Decision-only: next stage"}
    assert "Next desktop background" not in labels  # Windows' own entry
    assert hive.get(f"{base}\\LWNextWallpaper\\command", "") == \
        rot.menu_command("next", PYW, SCRIPT)
    assert all(hive.get(f"{base}\\{k}", "Icon") for k in rot.MENU)
    assert rot.install_menu("uninstall", hive, PYW, SCRIPT) == 0
    assert hive.keys == {}
    assert rot.install_menu("check", hive, PYW, SCRIPT) == 1


def test_decisions_are_desktop_shortcuts_only_not_menu_entries():
    # Operator 2026-12-20: "the right-click context menu for approve or
    # reject isn't needed"; the two desktop shortcuts stay.
    menu = {cmd for _, cmd, _ in rot.MENU.values()}
    assert set(rot.SHORTCUTS.values()) == {"approve-current", "reject-current"}
    assert not set(rot.SHORTCUTS.values()) & menu


def test_install_removes_the_retired_approve_reject_menu_keys(capsys):
    hive = FakeHive()
    base = rot.MENU_BASE
    for key, cmd in (("LWApproveWallpaper", "approve-current"),
                     ("LWRejectWallpaper", "reject-current")):
        hive.set(f"{base}\\{key}", "MUIVerb", key)
        hive.set(f"{base}\\{key}\\command", "", rot.menu_command(cmd, PYW, SCRIPT))
    assert rot.install_menu("install", hive, PYW, SCRIPT) == 0
    assert rot.install_menu("check", hive, PYW, SCRIPT) == 0
    assert not any(k.startswith((f"{base}\\LWApprove", f"{base}\\LWReject"))
                   for k in hive.keys)
    # a retired key that comes back is drift
    hive.set(f"{base}\\LWRejectWallpaper", "MUIVerb", "Reject wallpaper")
    capsys.readouterr()
    assert rot.install_menu("check", hive, PYW, SCRIPT) == 1
    assert "LWRejectWallpaper" in capsys.readouterr().out
    assert rot.install_menu("uninstall", hive, PYW, SCRIPT) == 0
    assert hive.keys == {}


# -------------------------------------------------------------- the message box

def cli(desk, monkeypatch, verb, **kw):
    """The shortcut's own command line; returns the message boxes it opened."""
    boxes = []

    def box(message):
        with rot._rotation_lock(desk.cfg, 0):  # an open box holds no lock
            boxes.append(message)
    monkeypatch.setattr(rot, "_notify", box)
    monkeypatch.setattr(rot, "load_config", lambda p: desk.cfg)
    monkeypatch.setattr(rot, "decide_current", lambda cfg, v, **k: DECIDE(
        cfg, v, images_dir=desk.images, shown_fn=lambda: desk.screen,
        set_wallpaper_fn=desk.set_wallpaper, sync_fn=desk.sync, **kw))
    monkeypatch.setattr(rot, "navigate", lambda cfg, d: (0, "now showing x"))
    code = rot.main([verb, "--notify"])
    assert (code == 0) == (boxes == [])
    return boxes


def library(desk):
    desk.slug("2.First Pass Done", "ahri", {"firstinitial.jpg": b"src", "firstdone.png": b"f"})
    desk.sync()
    desk.show("ahri_firstdone.png")


def own_file(desk):
    (desk.root / "mine.png").write_bytes(b"mine")
    desk.show("mine.png")


@pytest.mark.parametrize("setup", [waiting, library, own_file])
@pytest.mark.parametrize("verb", ["approve-current", "reject-current"])
def test_success_opens_no_message_box(desk, monkeypatch, setup, verb):
    setup(desk)
    assert cli(desk, monkeypatch, verb) == [] and desk.shows == ["other.png"]


@pytest.mark.parametrize("verb", ["next", "previous"])
def test_menu_navigation_success_opens_no_message_box(desk, monkeypatch, verb):
    assert cli(desk, monkeypatch, verb) == []


@pytest.mark.parametrize("verb", ["approve-current", "reject-current"])
def test_every_failure_opens_one_message_box(desk, monkeypatch, verb):
    waiting(desk)
    (desk.root / "ahri_firstneedauth.png").write_bytes(b"older")
    assert "not the version" in cli(desk, monkeypatch, verb)[0]
    (desk.root / "ahri_firstneedauth.png").write_bytes(b"cand")
    assert "could not" in cli(desk, monkeypatch, verb, pipeline_fn=lambda a: 3)[0]
    desk.apply_ok = False
    assert "decision recorded, advance failed" in cli(desk, monkeypatch, verb)[0]
