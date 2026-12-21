"""Decision-only wallpaper mode (operator orders 2026-12-20, "review-mode").

While the mode is on, every advance shows only pictures waiting for a
decision (needauth) in ONE stage (first, clean, final or last), presort
"recommended" first, none repeated until all were shown. When the stage has
nothing waiting, a solid black wallpaper at the screen size says "stage done"
until the operator switches stage, a new picture of that stage arrives, or
the mode is turned off.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT / "tools"))
sys.path.insert(0, str(_REPO_ROOT))

from tools import lw_wallpaper_rotate as rot  # noqa: E402

STAGE_DIR = {"first": "1.First Pass Scratch", "clean": "3.Cleaning Scratch",
             "final": "5.Final Scratch", "last": "7.Last Scratch"}


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    def _never(*_a, **_k):
        raise AssertionError("the real win32 shim must never run in tests")
    monkeypatch.setattr(rot, "set_wallpaper", _never)
    monkeypatch.setattr(rot, "_notify", _never)
    monkeypatch.setattr(rot, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(rot, "screen_size", lambda: (40, 20))
    hive = FakeHive()
    monkeypatch.setattr(rot, "WinregHive", lambda: hive)


class Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, path):
        self.calls.append(Path(path).name)
        return True


class FakeHive:
    def __init__(self):
        self.keys = {}

    def get(self, path, name):
        return self.keys.get(path, {}).get(name)

    def set(self, path, name, data):
        self.keys.setdefault(path, {})[name] = data

    def delete(self, path):
        self.keys.pop(path, None)


def _put(images, stage, slug, phase, data=None):
    folder = images / STAGE_DIR[stage]
    folder = folder / slug
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{slug}_{stage}{phase}.png"
    path.write_bytes(data or f"{slug}-{phase}".encode())
    return path


@pytest.fixture
def desk(tmp_path):
    images = tmp_path / "images"
    pics = tmp_path / "Pictures"
    pics.mkdir()
    waiting = {
        "fa": _put(images, "final", "fa", "needauth"),
        "ca": _put(images, "clean", "ca", "needauth"),
        "cb": _put(images, "clean", "cb", "needauth"),
        "f1": _put(images, "first", "f1", "needauth"),
        "f2": _put(images, "first", "f2", "needauth"),
        "f3": _put(images, "first", "f3", "needauth"),
    }
    _put(images, "first", "nw", "initial")  # not waiting
    for slug in ("fa", "ca", "cb", "f1"):  # f2 is missing from the rotation
        (pics / waiting[slug].name).write_bytes(waiting[slug].read_bytes())
    (pics / waiting["f3"].name).write_bytes(b"other bytes")  # not what waits
    (pics / "nw_firstinitial.png").write_bytes(b"nw-initial")
    (pics / "other.png").write_bytes(b"library picture")
    presort = tmp_path / "presort"
    presort.mkdir()
    (presort / "2026-12-07.json").write_text(json.dumps({"rows": [
        {"slug": "cb", "stage": "clean", "bucket": "recommended"},
        {"slug": "ca", "stage": "clean", "bucket": "needs-eye"}]}), encoding="ascii")
    cfg = {"source_dir": str(pics), "interval_minutes": 3,
           "state_path": str(tmp_path / "ops" / "runtime" / "wallpaper_deck.json"),
           "extensions": [".jpg", ".jpeg", ".png", ".bmp"],
           "images_dir": str(images), "presort_dir": str(presort)}

    class D:
        pass
    d = D()
    d.cfg, d.images, d.pics, d.waiting, d.rec = cfg, images, pics, waiting, Recorder()
    return d


def _ticks(desk, n):
    out = []
    for _ in range(n):
        code, pick = rot.tick(desk.cfg, set_wallpaper_fn=desk.rec)
        assert code == 0
        out.append(pick)
    return out


def _black(desk):
    return rot.stage_done_path(desk.cfg, (40, 20))


def _empty_first(desk):
    for slug in ("f1", "f2", "f3"):
        p = desk.waiting[slug]
        p.rename(p.with_name(p.name.replace("needauth", "done")))


def test_on_defaults_to_stage_first_and_shows_only_that_stage(desk):
    assert rot.set_review_mode(desk.cfg, True, hive=FakeHive()) == 0
    assert rot.load_review_mode(desk.cfg)["stage"] == "first"
    picks = _ticks(desk, 4)
    # f3's rotation copy holds other bytes: skipped; f2 copied in
    assert picks == ["f1_firstneedauth.png", "f2_firstneedauth.png",
                     "f1_firstneedauth.png", "f2_firstneedauth.png"]
    assert (desk.pics / "f2_firstneedauth.png").read_bytes() == \
        desk.waiting["f2"].read_bytes()
    assert (desk.pics / "f3_firstneedauth.png").read_bytes() == b"other bytes"
    assert (desk.pics / "other.png").is_file()


def test_clean_stage_in_presort_order_and_no_repeat_until_all_shown(desk):
    rot.set_review_mode(desk.cfg, True, hive=FakeHive(), stage="clean")
    assert _ticks(desk, 3) == ["cb_cleanneedauth.png", "ca_cleanneedauth.png",
                               "cb_cleanneedauth.png"]


def test_bad_stage_is_refused(desk):
    with pytest.raises(ValueError):
        rot.set_review_mode(desk.cfg, True, hive=FakeHive(), stage="bogus")


def test_empty_stage_sets_a_black_screen_once_at_screen_size(desk):
    rot.set_review_mode(desk.cfg, True, hive=FakeHive(), stage="first")
    _empty_first(desk)
    assert rot.tick(desk.cfg, set_wallpaper_fn=desk.rec) == (0, None)
    black = _black(desk)
    assert desk.rec.calls == [black.name]
    from PIL import Image
    with Image.open(black) as im:
        assert im.size == (40, 20)
        assert im.convert("RGB").getextrema() == ((0, 0), (0, 0), (0, 0))
    # a runtime path, never the rotation folder
    assert black.parent == Path(desk.cfg["state_path"]).parent
    assert not any(p.name == black.name for p in desk.pics.iterdir())
    assert rot.tick(desk.cfg, set_wallpaper_fn=desk.rec) == (0, None)
    code, msg = rot.navigate(desk.cfg, 1, set_wallpaper_fn=desk.rec)
    assert (code, msg) == (0, "")
    code, msg = rot.navigate(desk.cfg, -1, set_wallpaper_fn=desk.rec)
    assert (code, msg) == (0, "")
    assert desk.rec.calls == [black.name]  # it stays; no popup, no re-set


def test_black_screen_resumes_when_a_new_picture_of_the_stage_arrives(desk):
    rot.set_review_mode(desk.cfg, True, hive=FakeHive(), stage="first")
    _empty_first(desk)
    rot.tick(desk.cfg, set_wallpaper_fn=desk.rec)
    _put(desk.images, "clean", "cz", "needauth")  # another stage: still black
    assert rot.tick(desk.cfg, set_wallpaper_fn=desk.rec) == (0, None)
    _put(desk.images, "first", "f9", "needauth")
    assert rot.tick(desk.cfg, set_wallpaper_fn=desk.rec) == (0, "f9_firstneedauth.png")
    assert rot.load_review_mode(desk.cfg)["empty"] is False


def test_switching_stage_leaves_the_black_screen(desk):
    rot.set_review_mode(desk.cfg, True, hive=FakeHive(), stage="first")
    _empty_first(desk)
    rot.tick(desk.cfg, set_wallpaper_fn=desk.rec)
    assert rot.review_next_stage(desk.cfg, hive=FakeHive()) == (0, "clean")
    assert rot.tick(desk.cfg, set_wallpaper_fn=desk.rec) == (0, "cb_cleanneedauth.png")


def test_next_stage_order_wraps(desk):
    rot.set_review_mode(desk.cfg, True, hive=FakeHive(), stage="first")
    got = [rot.review_next_stage(desk.cfg, hive=FakeHive())[1] for _ in range(4)]
    assert got == ["clean", "final", "last", "first"]


def test_clicks_on_the_black_screen_do_nothing_and_pop_nothing(desk, monkeypatch, capsys):
    rot.set_review_mode(desk.cfg, True, hive=FakeHive(), stage="first")
    _empty_first(desk)
    rot.tick(desk.cfg, set_wallpaper_fn=desk.rec)
    black = _black(desk)
    def _boom(*_a, **_k):
        raise AssertionError("no pipeline call on the black screen")
    code, msg = rot.decide_current(desk.cfg, "approve", images_dir=desk.images,
                                   shown_fn=lambda: str(black), pipeline_fn=_boom,
                                   set_wallpaper_fn=desk.rec)
    assert (code, msg) == (0, "")
    assert not rot.queue_path(desk.cfg).exists() or \
        rot.queue_path(desk.cfg).read_text() == ""
    monkeypatch.setattr(rot, "load_config", lambda p: desk.cfg)
    monkeypatch.setattr(rot, "get_wallpaper", lambda: str(black))
    for verb in ("approve-current", "reject-current"):
        assert rot.main([verb, "--notify"]) == 0  # _notify raises if called


def test_picking_an_empty_stage_shows_black_at_once_and_status_says_so(
        desk, monkeypatch, capsys):
    monkeypatch.setattr(rot, "load_config", lambda p: desk.cfg)
    monkeypatch.setattr(rot, "set_wallpaper", desk.rec)
    assert rot.main(["review-mode", "on", "--stage", "last"]) == 0
    assert desk.rec.calls == [_black(desk).name]
    capsys.readouterr()
    assert rot.main(["review-mode", "status"]) == 0
    out = capsys.readouterr().out
    assert "stage last" in out and "0 waiting" in out and "black screen" in out


def test_cli_on_stage_shows_the_stage_at_once_and_status_counts(desk, monkeypatch, capsys):
    monkeypatch.setattr(rot, "load_config", lambda p: desk.cfg)
    monkeypatch.setattr(rot, "set_wallpaper", desk.rec)
    assert rot.main(["review-mode", "on", "--stage", "first"]) == 0
    assert desk.rec.calls == ["f1_firstneedauth.png"]
    capsys.readouterr()
    assert rot.main(["review-mode", "status"]) == 0
    out = capsys.readouterr().out
    assert "on" in out and "stage first" in out and "3 waiting" in out
    assert "black screen" not in out
    assert rot.main(["review-mode", "next-stage"]) == 0
    assert rot.load_review_mode(desk.cfg)["stage"] == "clean"
    assert desk.rec.calls[-1] == "cb_cleanneedauth.png"


def test_off_restores_the_deck_at_once(desk, monkeypatch):
    monkeypatch.setattr(rot, "load_config", lambda p: desk.cfg)
    monkeypatch.setattr(rot, "set_wallpaper", desk.rec)
    _empty_first(desk)
    rot.main(["review-mode", "on", "--stage", "first"])
    assert desk.rec.calls == [_black(desk).name]
    assert rot.main(["review-mode", "off"]) == 0
    assert rot.review_mode_on(desk.cfg) is False
    assert len(desk.rec.calls) == 2 and desk.rec.calls[-1] != _black(desk).name
    # "off" itself drew the first picture of the cycle, so it counts: that one
    # plus the rest of the deck is every picture once, whatever the shuffle.
    present = sorted(p.name for p in desk.pics.iterdir())
    assert "other.png" in present and "nw_firstinitial.png" in present
    cycle = [desk.rec.calls[-1]] + _ticks(desk, len(present) - 1)
    assert sorted(cycle) == present


def test_menu_label_shows_stage_and_count_and_next_stage_entry(desk):
    hive = FakeHive()
    base = rot.MENU_BASE + "\\LWReviewMode"
    nxt = rot.MENU_BASE + "\\LWReviewNextStage"
    assert rot.install_menu("install", hive, "pyw", "s.py") == 0
    assert hive.get(base, "MUIVerb") == "Decision-only wallpapers: off"
    assert hive.get(base + "\\command", "").endswith("review-mode toggle --notify")
    assert hive.get(nxt + "\\command", "").endswith("review-mode next-stage --notify")
    rot.set_review_mode(desk.cfg, True, hive=hive, stage="first")
    assert hive.get(base, "MUIVerb") == "Decision-only: first-pass (3 left)"
    assert rot.install_menu("check", hive, "pyw", "s.py",
                            review_text=rot.review_label_for(desk.cfg)) == 0
    rot.tick(desk.cfg, set_wallpaper_fn=desk.rec, hive=hive)
    desk.waiting["f1"].rename(desk.waiting["f1"].with_name("f1_firstdone.png"))
    rot.tick(desk.cfg, set_wallpaper_fn=desk.rec, hive=hive)
    assert hive.get(base, "MUIVerb") == "Decision-only: first-pass (2 left)"
    rot.review_next_stage(desk.cfg, hive=hive)
    assert hive.get(base, "MUIVerb") == "Decision-only: cleaning (2 left)"
    rot.set_review_mode(desk.cfg, False, hive=hive)
    assert hive.get(base, "MUIVerb") == "Decision-only wallpapers: off"


def test_previous_stays_in_the_stage(desk):
    rot.set_review_mode(desk.cfg, True, hive=FakeHive(), stage="clean")
    state = rot.default_state(str(desk.pics))
    for name in ("cb_cleanneedauth.png", "fa_finalneedauth.png", "other.png",
                 "ca_cleanneedauth.png"):
        rot._remember(state, desk.pics, name)
    state["last_shown"] = "ca_cleanneedauth.png"
    rot.save_state(desk.cfg["state_path"], state)
    code, msg = rot.navigate(desk.cfg, -1, set_wallpaper_fn=desk.rec)
    assert code == 0 and desk.rec.calls == ["cb_cleanneedauth.png"]


def test_a_picture_decided_mid_queue_drops_out(desk):
    rot.set_review_mode(desk.cfg, True, hive=FakeHive(), stage="first")
    assert _ticks(desk, 1) == ["f1_firstneedauth.png"]
    f2 = desk.waiting["f2"]
    f2.rename(f2.with_name("f2_firstdone.png"))  # approved meanwhile
    code, pick = rot.tick(desk.cfg, set_wallpaper_fn=desk.rec)
    assert (code, pick) == (0, None)  # f1 is the only one left: it stays
    assert desk.rec.calls == ["f1_firstneedauth.png"]


def test_tick_on_an_empty_stage_pops_no_notice(desk, monkeypatch, capsys):
    monkeypatch.setattr(rot, "load_config", lambda p: desk.cfg)
    monkeypatch.setattr(rot, "set_wallpaper", desk.rec)
    rot.set_review_mode(desk.cfg, True, hive=FakeHive(), stage="last")
    assert rot.main(["tick"]) == 0  # _notify raises if called
    assert rot.main(["next", "--notify"]) == 0


def test_approving_the_last_picture_of_the_stage_goes_black_without_a_popup(desk):
    # Operator 2026-12-20: the last click of a stage reported "decision
    # recorded, advance failed" although the black screen was set.
    desk.cfg["sync_library"] = True
    rot.set_review_mode(desk.cfg, True, hive=FakeHive(), stage="clean")
    cb = desk.waiting["cb"]
    cb.rename(cb.with_name("cb_cleandone.png"))
    assert rot.tick(desk.cfg, set_wallpaper_fn=desk.rec) == (0, "ca_cleanneedauth.png")

    def pipeline(argv):
        assert argv[2:4] == ["approve", "ca"]
        ca = desk.waiting["ca"]
        ca.rename(ca.with_name("ca_cleandone.png"))
        return 0
    synced = []
    code, msg = rot.decide_current(
        desk.cfg, "approve", images_dir=desk.images,
        shown_fn=lambda: str(desk.pics / "ca_cleanneedauth.png"),
        pipeline_fn=pipeline, set_wallpaper_fn=desk.rec,
        sync_fn=lambda *a, **k: synced.append(1))
    assert (code, msg) == (0, "")
    assert desk.rec.calls[-1] == _black(desk).name
    assert rot.load_review_mode(desk.cfg)["empty"] is True
    assert synced  # the decided picture's root copy is still retired
