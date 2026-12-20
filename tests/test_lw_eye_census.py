"""Tests for tools/lw_eye_census.py - read-only eye-check census.

FACE-BRINGUP step 3 -> 4 (ROADMAP): "Before step 4: a list of really
eye-flagged slugs (flag_slugs or an eye_specular census) to calibrate the
gate." The census runs the detector + lw_face_guard.eye_check over every
`<slug>_finalinitial.png` in 5.Final Scratch and writes one JSON report:
per-slug face checks, tallies of flags / notes / skips, and a
`flag_slugs`-shaped map for the operator to review (not a config patch).
It never edits an image and never raises on one bad slug.

CI-safe: PIL + numpy only, synthetic arrays, injected detector.
Written test-first per CLAUDE.md TDD - authored before the module existed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_eye_census as ec  # noqa: E402
import lw_face_guard as fg  # noqa: E402

H, W = 600, 800
FACE = [200.0, 100.0, 520.0, 420.0]
EYE_L = [260.0, 220.0, 320.0, 250.0]
EYE_R = [400.0, 220.0, 460.0, 250.0]


def _img(highlights=(1, 1)):
    """Mid-tone frame; each eye box gets N separated 4x4 white blobs."""
    img = np.full((H, W, 3), (150, 90, 60), dtype=np.uint8)
    for box, n in ((EYE_L, highlights[0]), (EYE_R, highlights[1])):
        x0, y0 = int(box[0]), int(box[1])
        for k in range(n):
            hx = x0 + 4 + 7 * k
            img[y0 + 8:y0 + 12, hx:hx + 4] = 252
    return img


def _det(eyes=True):
    return {"faces": [{"box": FACE, "conf": 0.9}],
            "eyes": ([{"box": EYE_L, "conf": 0.9, "poly": []},
                      {"box": EYE_R, "conf": 0.9, "poly": []}] if eyes else [])}


def _stage(root, slug, rgb8):
    d = root / slug
    d.mkdir(parents=True)
    p = d / f"{slug}_finalinitial.png"
    Image.fromarray(rgb8, mode="RGB").save(p)
    return p


def test_fixture_flags_only_the_many_highlight_frame():
    many = fg.eye_check(_img((fg.SPEC_MAX + 2, 1)), _det()["faces"][0],
                        _det()["eyes"])
    clean = fg.eye_check(_img(), _det()["faces"][0], _det()["eyes"])
    assert many["flagged"] is True
    assert clean["flagged"] is False


def test_find_inputs_lists_finalinitial_per_slug_sorted(tmp_path):
    _stage(tmp_path, "b-slug", _img())
    _stage(tmp_path, "a-slug", _img())
    (tmp_path / "no-initial").mkdir()
    (tmp_path / "no-initial" / "no-initial_finalneedauth.png").write_bytes(b"x")
    (tmp_path / "loose.png").write_bytes(b"x")
    got = ec.find_inputs(tmp_path)
    assert [s for s, _ in got] == ["a-slug", "b-slug"]
    assert got[0][1] == tmp_path / "a-slug" / "a-slug_finalinitial.png"


def test_find_inputs_missing_root_is_empty(tmp_path):
    assert ec.find_inputs(tmp_path / "absent") == []


def test_census_flags_tallies_and_flag_slugs(tmp_path):
    items = [("clean", _stage(tmp_path, "clean", _img())),
             ("hot", _stage(tmp_path, "hot", _img((fg.SPEC_MAX + 2, 1)))),
             ("blind", _stage(tmp_path, "blind", _img()))]
    dets = {"clean": _det(), "hot": _det(), "blind": _det(eyes=False)}

    def detect(path):
        return dets[Path(path).parent.name]

    rep = ec.census(items, detect)
    assert rep["images"] == 3
    assert rep["flagged"] == 1
    assert rep["flag_slugs"] == {"hot": [f"eye_specular_{fg.SPEC_MAX + 2}"]}
    assert rep["slugs"]["hot"]["flagged"] is True
    assert rep["slugs"]["clean"]["flagged"] is False
    assert rep["slugs"]["clean"]["faces"][0]["skip"] is None
    assert rep["tallies"]["skips"] == {"eyes_occluded": 1}
    assert rep["tallies"]["flags"] == {"eye_specular": 1}
    assert rep["tallies"]["faces"] == 3
    assert rep["detect_failed"] == []


def test_census_survives_a_failing_detector_and_bad_image(tmp_path):
    good = _stage(tmp_path, "good", _img())
    bad = tmp_path / "bad" / "bad_finalinitial.png"
    bad.parent.mkdir()
    bad.write_bytes(b"not a png")
    boom = _stage(tmp_path, "boom", _img())

    def detect(path):
        if Path(path).parent.name == "boom":
            raise RuntimeError("face detect rc=1: C:\\secret\\trace")
        return _det()

    rep = ec.census([("good", good), ("bad", bad), ("boom", boom)], detect)
    assert rep["images"] == 3
    failed = {r["slug"]: r["reason"] for r in rep["detect_failed"]}
    assert failed == {"bad": "load_failed", "boom": "detect_failed"}
    assert "secret" not in json.dumps(rep["detect_failed"])
    assert rep["slugs"]["good"]["flagged"] is False
    assert "bad" not in rep["slugs"]


def test_census_never_writes_the_inputs(tmp_path):
    p = _stage(tmp_path, "s", _img((fg.SPEC_MAX + 2, 1)))
    before = p.read_bytes()
    ec.census([("s", p)], lambda _p: _det())
    assert p.read_bytes() == before
    assert sorted(x.name for x in (tmp_path / "s").iterdir()) == [
        "s_finalinitial.png"]


def test_main_writes_report_atomically(tmp_path, monkeypatch):
    root = tmp_path / "scratch"
    _stage(root, "hot", _img((fg.SPEC_MAX + 2, 1)))
    out = tmp_path / "out" / "census.json"
    monkeypatch.setattr(ec, "_default_detect", lambda: (lambda _p: _det()))
    rc = ec.main(["--root", str(root), "--out", str(out)])
    assert rc == 0
    rep = json.loads(out.read_text(encoding="ascii"))
    assert rep["flag_slugs"] == {"hot": [f"eye_specular_{fg.SPEC_MAX + 2}"]}
    assert not list(out.parent.glob("*.tmp"))
    assert b"\r\n" not in out.read_bytes()


def test_main_limit_caps_the_slug_count(tmp_path, monkeypatch):
    root = tmp_path / "scratch"
    for s in ("a", "b", "c"):
        _stage(root, s, _img())
    out = tmp_path / "c.json"
    monkeypatch.setattr(ec, "_default_detect", lambda: (lambda _p: _det()))
    assert ec.main(["--root", str(root), "--out", str(out),
                    "--limit", "2"]) == 0
    assert sorted(json.loads(out.read_text())["slugs"]) == ["a", "b"]


def test_census_survives_a_malformed_detection(tmp_path):
    good = _stage(tmp_path, "good", _img())
    odd = _stage(tmp_path, "odd", _img())

    def detect(path):
        if Path(path).parent.name == "odd":
            return {"faces": [{"conf": 0.9}], "eyes": []}  # no box
        return _det()

    rep = ec.census([("odd", odd), ("good", good)], detect)
    assert rep["detect_failed"] == [{"slug": "odd", "reason": "check_failed"}]
    assert list(rep["slugs"]) == ["good"]
    assert rep["tallies"]["faces"] == 1


def test_main_fails_and_keeps_the_last_report_when_nothing_was_checked(
        tmp_path, monkeypatch):
    root = tmp_path / "scratch"
    _stage(root, "a", _img())
    out = tmp_path / "census.json"
    out.write_bytes(b"{}\n")

    def no_detector(_path):
        raise FileNotFoundError("no ComfyUI venv")

    monkeypatch.setattr(ec, "_default_detect", lambda: no_detector)
    assert ec.main(["--root", str(root), "--out", str(out)]) == 1
    assert ec.main(["--root", str(tmp_path / "absent"),
                    "--out", str(out)]) == 1
    assert out.read_bytes() == b"{}\n"
