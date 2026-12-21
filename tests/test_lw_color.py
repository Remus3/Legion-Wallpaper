"""ICC profiles: sRGB by any name passes untouched, anything else is converted.

Regression: lw_final_pass looked for the bytes b"sRGB" in the profile. A v4
profile stores its name as UTF-16, so 19 genuine sRGB images were rejected,
and a source in another space lost its profile unconverted in the first pass.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import icc_fixtures as icc  # noqa: E402
import lw_color  # noqa: E402
import lw_final_pass as final  # noqa: E402
import lw_first_pass as first  # noqa: E402
import lw_presort  # noqa: E402
import lw_upscale  # noqa: E402

SMALL = (320, 180)


def _frame(w=320, h=180, seed=1):
    return np.random.default_rng(seed).integers(0, 256, (h, w, 3), dtype=np.uint8)


def _tagged(arr, profile, mode=None):
    im = Image.fromarray(arr)
    im = im.convert(mode) if mode else im
    im.info["icc_profile"] = profile
    return im


def _maxdiff(a, b):
    return int(np.abs(np.asarray(a).astype(int) - np.asarray(b).astype(int)).max())


# ------------------------------------------------------------------ to_srgb
def test_v4_srgb_is_equivalent_although_its_bytes_do_not_say_srgb():
    prof = icc.srgb_v4_icc()
    assert b"sRGB" not in prof  # what the old check looked for
    im = _tagged(_frame(), prof)
    out, rec = lw_color.to_srgb(im)
    assert out is im and rec["action"] == "equivalent"


def test_a_profile_that_only_claims_srgb_is_still_converted():
    prof = icc.p3_icc(name="sRGB")
    assert b"sRGB" in prof
    im = _tagged(_frame(), prof)
    out, rec = lw_color.to_srgb(im)
    assert rec["action"] == "converted"
    assert _maxdiff(out, im) > 20
    assert _maxdiff(out, icc.managed(im, prof)) <= 1
    assert "icc_profile" not in out.info
    assert rec["intent"] == "relative-colorimetric" and rec["bpc"] is True


def test_untagged_rgb_is_srgb_by_convention():
    im = Image.fromarray(_frame())
    out, rec = lw_color.to_srgb(im)
    assert out is im and rec["action"] == "none"


def test_alpha_is_preserved_byte_for_byte():
    arr = np.dstack([_frame(), np.arange(320 * 180, dtype=np.uint32).reshape(180, 320) % 256]
                    ).astype(np.uint8)
    prof = icc.p3_icc()
    out, _ = lw_color.to_srgb(_tagged(arr, prof))
    assert out.mode == "RGBA"
    assert np.array_equal(np.asarray(out)[..., 3], arr[..., 3])
    assert _maxdiff(out.convert("RGB"), icc.managed(Image.fromarray(arr[..., :3]), prof)) <= 1


def test_palette_is_converted_through_its_colours():
    prof = icc.p3_icc()
    pal = _tagged(_frame(), prof, "P")
    out, rec = lw_color.to_srgb(pal)
    assert rec["action"] == "converted"
    assert _maxdiff(out, icc.managed(pal.convert("RGB"), prof)) <= 1


def test_grey_with_a_grey_profile_is_converted():
    ramp = np.tile(np.arange(256, dtype=np.uint8), (4, 1))
    im = Image.fromarray(ramp)
    im.info["icc_profile"] = icc.gray_icc(gamma=1.0)
    out, rec = lw_color.to_srgb(im)
    got = np.asarray(out)[0]
    assert rec["action"] == "converted" and out.mode == "RGB"
    assert abs(int(got[55, 0]) - 128) <= 2  # linear 0.216 is sRGB 128
    assert np.ptp(got.astype(int), axis=1).max() <= 1  # stays neutral


def test_sixteen_bit_grey_is_scaled_not_clipped():
    im = Image.fromarray(np.array([[0, 257 * 100, 65535]], dtype=np.uint16))
    assert im.mode == "I;16"
    out, _ = lw_color.to_srgb(im)
    assert np.asarray(out.convert("RGB"))[0, :, 0].tolist() == [0, 100, 255]


def test_sixteen_bit_grey_source_file_is_replaced_by_the_scaled_copy(tmp_path):
    src = tmp_path / "s.png"
    Image.fromarray(np.full((4, 4), 257 * 100, dtype=np.uint16)).save(src)
    path, rec = lw_color.srgb_file(src, tmp_path / "t.png")
    assert rec["action"] == "converted" and rec["depth"]
    with Image.open(path) as got:
        assert np.asarray(got.convert("RGB")).max() == 100


def test_cmyk_with_a_profile_is_converted():
    im = Image.new("CMYK", (8, 8), (0, 0, 0, 0))
    im.paste((255, 0, 0, 0), (4, 0, 8, 8))
    im.info["icc_profile"] = icc.cmyk_icc()
    out, rec = lw_color.to_srgb(im)
    px = np.asarray(out).astype(int)
    assert rec["action"] == "converted" and out.mode == "RGB"
    assert px[0, 0].min() > 240
    assert px[0, 7, 0] < px[0, 7, 2]  # cyan ink: less red than blue


@pytest.mark.parametrize("make", [
    lambda: Image.new("CMYK", (8, 8)),
    lambda: _tagged(_frame(), b"not a profile"),
    lambda: _tagged(_frame(), icc.p3_icc()[:200]),
    lambda: _tagged(_frame(), icc.gray_icc()),
    lambda: _tagged(_frame(), icc.p3_icc(), "CMYK"),
], ids=["untagged-cmyk", "garbage", "truncated", "grey-on-rgb", "rgb-on-cmyk"])
def test_undefined_colour_is_refused_not_guessed(make):
    with pytest.raises(lw_color.ColorProfileError):
        lw_color.to_srgb(make())


# --------------------------------------------------------------- first pass
def test_upscale_downscale_only_converts_a_tagged_source(tmp_path):
    prof = icc.p3_icc()
    raw = Image.new("RGB", (2560, 1440), (200, 40, 60))
    src, out = tmp_path / "s.png", tmp_path / "o.png"
    raw.save(src, icc_profile=prof)
    audit = lw_upscale.first_pass(str(src), str(out))
    with Image.open(out) as got:
        assert _maxdiff(got, icc.managed(raw, prof)) <= 1
        assert "icc_profile" not in got.info
    assert audit["color"]["action"] == "converted"
    assert audit["src_path"] == str(src)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["o.png", "s.png"]


def test_upscale_model_path_is_fed_converted_pixels(tmp_path, monkeypatch):
    """The AI branch dropped the profile AND kept the unconverted numbers."""
    prof = icc.p3_icc()
    raw = Image.new("RGB", (640, 360), (200, 40, 60))
    src = tmp_path / "s.png"
    raw.save(src, icc_profile=prof)
    seen = {}

    def fake(path, model, **k):
        with Image.open(path) as im:
            seen["img"] = im.convert("RGB")
        return seen["img"].resize((2560, 1440)), {
            "backend": "spandrel", "model": "m", "model_sha256": "x", "scale": 4,
            "src_dims": [640, 360], "up_dims": [2560, 1440], "seconds": 0}
    monkeypatch.setattr(lw_upscale, "upscale_spandrel", fake)
    lw_upscale.first_pass(str(src), str(tmp_path / "o.png"), model_path="m")
    assert _maxdiff(seen["img"], icc.managed(raw, prof)) <= 1


@pytest.mark.parametrize("size,cropped", [((640, 360), False), ((640, 380), True)])
def test_condition_source_hands_on_srgb(tmp_path, size, cropped):
    """G1 grades the output against this file, so it must be converted too."""
    prof = icc.p3_icc()
    raw = Image.fromarray(_frame(*size))
    src = tmp_path / "s.png"
    raw.save(src, icc_profile=prof)
    path, plan = first.condition_source(str(src), tmp_path)
    assert path != str(src) and plan["cropped"] is cropped
    assert plan["color"]["action"] == "converted"
    want = icc.managed(raw, prof)
    if cropped:
        want = want.crop(plan["crop_box"])
    with Image.open(path) as got:
        assert _maxdiff(got, want) <= 1


def test_condition_source_leaves_srgb_equivalent_alone(tmp_path):
    src = tmp_path / "s.png"
    Image.fromarray(_frame(640, 360)).save(src, icc_profile=icc.srgb_v4_icc())
    path, plan = first.condition_source(str(src), tmp_path)
    assert path == str(src) and plan["color"]["action"] == "equivalent"


def test_first_pass_reports_an_unusable_profile(tmp_path, monkeypatch):
    src = tmp_path / "s_firstinitial.png"
    Image.fromarray(_frame(640, 360)).save(src, icc_profile=b"junk")
    monkeypatch.setattr(first, "slug_state", lambda s: "editing")
    monkeypatch.setattr(first, "select_source", lambda s, d: (str(src), "firstinitial"))
    monkeypatch.setattr(first, "run_upscale", lambda *a, **k: pytest.fail("upscaled"))
    res = first.process_slug("s", {}, str(tmp_path))
    assert res["status"] == "error" and "colour profile" in res["reason"]


def test_presort_reproduces_the_converted_first_pass_reference(tmp_path, monkeypatch):
    prof = icc.p3_icc()
    raw = Image.fromarray(_frame(640, 360))
    src = tmp_path / "s.png"
    raw.save(src, icc_profile=prof)
    monkeypatch.setattr(lw_presort.firstp, "find_firstinitial", lambda s, d: str(src))
    monkeypatch.setattr(lw_presort.firstp, "compute_numpy_metrics", lambda s, o: (1, 0, 0))
    item = {"slug": "s", "folder": tmp_path, "needauth": tmp_path / "na.png"}
    audit = {"metrics": {}, "source_choice": "firstinitial"}
    old = lw_presort._prep_first(item, audit, tmp_path)
    assert old["job"]["ref"] == str(src)  # submitted before the fix: raw source
    new = lw_presort._prep_first(item, {**audit, "color": {"action": "converted"}}, tmp_path)
    with Image.open(new["job"]["ref"]) as got:
        assert _maxdiff(got, icc.managed(raw, prof)) <= 1


# --------------------------------------------------------------- final pass
def _final(tmp_path, monkeypatch, arr, profile):
    d = tmp_path / "s"
    d.mkdir()
    Image.fromarray(arr).save(d / "s_finalinitial.png", icc_profile=profile)
    monkeypatch.setattr(final, "FINAL_SCRATCH", str(tmp_path))
    pa, cp = final.process_array, final.conform_plan
    monkeypatch.setattr(final, "process_array", lambda a: pa(a, target=SMALL))
    monkeypatch.setattr(final, "conform_plan", lambda w, h, target=SMALL: cp(w, h, SMALL))
    monkeypatch.setattr(final, "verify_png", lambda p: {"ok": True})
    monkeypatch.setattr(final, "_pipe_ok", lambda *a: "ok")
    res = final.process_slug("s", tmp_path / "work", fr_metrics=lambda o, r: {},
                             face_cfg={"enabled": False})
    out = tmp_path / "work" / "s_final_degraded.png"
    return res, (np.asarray(Image.open(out)) if out.exists() else None)


def test_final_pass_accepts_v4_srgb_with_unchanged_pixels(tmp_path, monkeypatch):
    arr = _frame()
    res, out = _final(tmp_path, monkeypatch, arr, icc.srgb_v4_icc())
    assert res["status"] == "submitted", res
    assert np.array_equal(out, arr)


def test_final_pass_converts_a_wide_gamut_initial(tmp_path, monkeypatch):
    arr, prof = _frame(), icc.p3_icc()
    res, out = _final(tmp_path, monkeypatch, arr, prof)
    assert res["status"] == "submitted", res
    assert _maxdiff(out, icc.managed(Image.fromarray(arr), prof)) <= 1


def test_final_pass_rejects_an_unusable_profile(tmp_path, monkeypatch):
    res, out = _final(tmp_path, monkeypatch, _frame(), b"junk")
    assert res["status"] == "rejected" and "colour profile" in res["reason"]
    assert out is None
