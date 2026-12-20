"""Decision-only wallpaper mode (operator order 2026-12-20, "review-mode").

While the mode is on, every advance shows only pictures waiting for a
decision (needauth), finals first, then cleaning, then first pass, presort
"recommended" first within a stage, none repeated until all were shown.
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
             "final": "5.Final Scratch"}


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    def _never(*_a, **_k):
        raise AssertionError("the real win32 shim must never run in tests")
    monkeypatch.setattr(rot, "set_wallpaper", _never)
    monkeypatch.setattr(rot, "_notify", _never)
    monkeypatch.setattr(rot, "LOG_DIR", tmp_path / "logs")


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


def test_mode_shows_only_waiting_in_stage_and_presort_order(desk):
    assert rot.set_review_mode(desk.cfg, True, hive=FakeHive()) == 0
    picks = _ticks(desk, 5)
    assert picks == ["fa_finalneedauth.png", "cb_cleanneedauth.png", "ca_cleanneedauth.png",
                     "f1_firstneedauth.png", "f2_firstneedauth.png"]
    # f2 was missing from the rotation: copied in, same bytes, nothing removed
    assert (desk.pics / "f2_firstneedauth.png").read_bytes() == \
        desk.waiting["f2"].read_bytes()
    assert (desk.pics / "f3_firstneedauth.png").read_bytes() == b"other bytes"
    assert (desk.pics / "other.png").is_file()


def test_no_repeat_until_every_waiting_picture_was_shown(desk):
    rot.set_review_mode(desk.cfg, True, hive=FakeHive())
    picks = _ticks(desk, 7)
    assert len(set(picks[:5])) == 5
    assert picks[5:] == ["fa_finalneedauth.png", "cb_cleanneedauth.png"]


def test_empty_queue_leaves_the_wallpaper_and_notices_once(desk):
    rot.set_review_mode(desk.cfg, True, hive=FakeHive())
    for p in desk.waiting.values():
        p.rename(p.with_name(p.name.replace("needauth", "done")))
    assert rot.tick(desk.cfg, set_wallpaper_fn=desk.rec) == (0, None)
    assert desk.rec.calls == []
    assert rot.take_review_notice(desk.cfg) == rot.EMPTY_NOTICE
    assert rot.take_review_notice(desk.cfg) == ""
    assert rot.tick(desk.cfg, set_wallpaper_fn=desk.rec) == (0, None)
    assert rot.take_review_notice(desk.cfg) == ""  # one notice, not one per tick
    code, msg = rot.navigate(desk.cfg, 1, set_wallpaper_fn=desk.rec)
    assert desk.rec.calls == [] and code == 0 and msg == rot.EMPTY_NOTICE


def test_toggle_status_and_menu_label(desk, capsys):
    hive = FakeHive()
    base = rot.MENU_BASE + "\\LWReviewMode"
    assert rot.install_menu("install", hive, "pyw", "s.py",
                            review_on=rot.review_mode_on(desk.cfg)) == 0
    assert hive.get(base, "MUIVerb") == "Decision-only wallpapers: off"
    assert hive.get(base + "\\command", "").endswith("review-mode toggle --notify")
    assert rot.review_mode_on(desk.cfg) is False
    rot.set_review_mode(desk.cfg, True, hive=hive)
    assert rot.review_mode_on(desk.cfg) is True
    assert hive.get(base, "MUIVerb") == "Decision-only wallpapers: on"
    assert rot.install_menu("check", hive, "pyw", "s.py", review_on=True) == 0
    counts = rot.review_counts(desk.cfg)
    assert counts == {"final": 1, "clean": 2, "first": 3}
    rot.set_review_mode(desk.cfg, False, hive=hive)
    assert hive.get(base, "MUIVerb") == "Decision-only wallpapers: off"
    raw = json.loads(rot.review_mode_path(desk.cfg).read_text(encoding="ascii"))
    assert raw["on"] is False


def test_off_is_the_plain_deck(desk):
    rot.set_review_mode(desk.cfg, True, hive=FakeHive())
    rot.set_review_mode(desk.cfg, False, hive=FakeHive())
    picks = _ticks(desk, 9)
    assert "other.png" in picks and "nw_firstinitial.png" in picks


def test_previous_skips_pictures_no_longer_waiting(desk):
    rot.set_review_mode(desk.cfg, True, hive=FakeHive())
    state = rot.default_state(str(desk.pics))
    for name in ("fa_finalneedauth.png", "other.png", "cb_cleanneedauth.png"):
        rot._remember(state, desk.pics, name)
    state["last_shown"] = "cb_cleanneedauth.png"
    rot.save_state(desk.cfg["state_path"], state)
    code, msg = rot.navigate(desk.cfg, -1, set_wallpaper_fn=desk.rec)
    assert code == 0 and desk.rec.calls == ["fa_finalneedauth.png"]


def test_a_picture_decided_mid_queue_drops_out(desk):
    rot.set_review_mode(desk.cfg, True, hive=FakeHive())
    assert _ticks(desk, 1) == ["fa_finalneedauth.png"]
    cb = desk.waiting["cb"]
    cb.rename(cb.with_name("cb_cleandone.png"))  # approved meanwhile
    picks = _ticks(desk, 4)
    assert "cb_cleanneedauth.png" not in picks
    assert picks[0] == "ca_cleanneedauth.png"


def test_cli_review_mode_on_off_status(desk, monkeypatch, capsys):
    monkeypatch.setattr(rot, "load_config", lambda p: desk.cfg)
    monkeypatch.setattr(rot, "WinregHive", FakeHive)
    assert rot.main(["review-mode", "on"]) == 0
    assert rot.review_mode_on(desk.cfg) is True
    assert rot.main(["review-mode", "status"]) == 0
    out = capsys.readouterr().out
    assert "on" in out and "final 1" in out and "clean 2" in out and "first 3" in out
    assert rot.main(["review-mode", "toggle"]) == 0
    assert rot.review_mode_on(desk.cfg) is False
