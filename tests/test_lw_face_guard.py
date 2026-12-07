"""Tests for tools/lw_face_guard.py - eye-check gating + per-face-edit guards.

FACE-BRINGUP step 2b (bench doc "Next step (exact)" 2): iris-hue drift,
skin-tone drift and face-sharpness loss are checked per face edit and a
failing face is reverted to the input; repair runs only on faces the
AUDIT_GATES 3.5 eye checks flag; small faces and occluded eyes are skipped;
outside the accepted face masks the output is the input, bit for bit.

CI-safe: PIL + numpy only, synthetic arrays, no detector, no ComfyUI.
Written test-first per CLAUDE.md TDD - authored before the module existed.
"""
from __future__ import annotations

import colorsys
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_face_guard as fg  # noqa: E402

H, W = 600, 800
FACE = [200.0, 100.0, 520.0, 420.0]  # 320 px face
EYE_L = [260.0, 220.0, 320.0, 250.0]
EYE_R = [400.0, 220.0, 460.0, 250.0]


def _hsv_rgb(h_deg, s, v):
    r, g, b = colorsys.hsv_to_rgb((h_deg % 360) / 360.0, s, v)
    return np.array([r, g, b]) * 255.0


def _eye_patch(img, box, hue, highlights=1, seed=0):
    """An iris: saturated hue disc-ish patch, dark pupil, N white highlights."""
    x0, y0, x1, y1 = (int(v) for v in box)
    rng = np.random.default_rng(seed)
    base = _hsv_rgb(hue, 0.8, 0.6)
    patch = base + rng.normal(0, 6, size=(y1 - y0, x1 - x0, 3))
    img[y0:y1, x0:x1] = np.clip(patch, 0, 255)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    img[cy - 4:cy + 4, cx - 4:cx + 4] = 20
    for k in range(highlights):
        hx = x0 + 6 + 12 * k
        img[y0 + 4:y0 + 8, hx:hx + 4] = 252


def _face_img(iris_hue=120.0, skin=(232, 196, 178), highlights=(1, 1), seed=3):
    rng = np.random.default_rng(seed)
    img = rng.integers(0, 256, size=(H, W, 3)).astype(np.float64)
    x0, y0, x1, y1 = (int(v) for v in FACE)
    yy, xx = np.mgrid[y0:y1, x0:x1]
    tex = 10 * np.sin(xx / 3.0) * np.cos(yy / 4.0)  # detail for the laplacian
    img[y0:y1, x0:x1] = np.array(skin, dtype=np.float64) + tex[..., None]
    _eye_patch(img, EYE_L, iris_hue, highlights[0], seed=1)
    _eye_patch(img, EYE_R, iris_hue, highlights[1], seed=2)
    return np.clip(img, 0, 255).astype(np.uint8)


def _det(eyes=True):
    return {"faces": [{"box": FACE, "conf": 0.9}],
            "eyes": ([{"box": EYE_L, "conf": 0.9, "poly": []},
                      {"box": EYE_R, "conf": 0.9, "poly": []}] if eyes else [])}


def _face_mask():
    m = np.zeros((H, W), dtype=bool)
    x0, y0, x1, y1 = (int(v) for v in FACE)
    m[y0 + 10:y1 - 10, x0 + 10:x1 - 10] = True
    return m


# ---------------------------------------------------------------- measures
def test_hue_delta_is_circular():
    assert fg.hue_delta(350.0, 10.0) == pytest.approx(20.0)
    assert fg.hue_delta(10.0, 350.0) == pytest.approx(20.0)
    assert fg.hue_delta(90.0, 90.0) == 0.0


def test_iris_hue_reads_the_saturated_iris():
    img = _face_img(iris_hue=120.0)
    m = fg.box_mask(img.shape[:2], EYE_L)
    hue, n = fg.iris_hue(img, m)
    assert n > 0
    assert fg.hue_delta(hue, 120.0) < 5.0


def test_poly_mask_rasterizes_inside_polygon():
    m = fg.poly_mask((50, 50), [[10, 10], [40, 10], [40, 40], [10, 40]])
    assert m[25, 25] and not m[2, 2]
    assert 800 < m.sum() < 1000


def test_skin_delta_e_zero_for_identity_and_large_for_darkening():
    img = _face_img()
    m = _face_mask()
    assert fg.skin_delta_e(img, img, m) == pytest.approx(0.0, abs=1e-9)
    dark = img.copy()
    dark[m] = (dark[m] * 0.8).astype(np.uint8)
    assert fg.skin_delta_e(img, dark, m) > fg.SKIN_DE_MAX


def test_specular_count_counts_bright_blobs():
    img = _face_img(highlights=(2, 0))
    assert fg.specular_count(img, fg.box_mask(img.shape[:2], EYE_L)) == 2
    assert fg.specular_count(img, fg.box_mask(img.shape[:2], EYE_R)) == 0


# ---------------------------------------------------------------- eye checks
def test_eye_check_clean_face_not_flagged():
    img = _face_img()
    rep = fg.eye_check(img, _det()["faces"][0], _det()["eyes"])
    assert rep["skip"] is None
    assert rep["flags"] == []
    assert rep["flagged"] is False


def test_eye_check_flags_excess_specular():
    img = _face_img(highlights=(5, 1))
    rep = fg.eye_check(img, _det()["faces"][0], _det()["eyes"])
    assert rep["flagged"] is True
    assert "eye_specular_5" in rep["flags"]


def test_eye_check_zero_specular_is_logged_not_flagged():
    """Bench calibration: dim stylised irises (caitlyn) have no highlight."""
    img = _face_img(highlights=(1, 0))
    rep = fg.eye_check(img, _det()["faces"][0], _det()["eyes"])
    assert rep["flagged"] is False
    assert "eye_specular_0" in rep["notes"]


def test_eye_check_mirror_mismatch_is_logged_not_flagged():
    img = _face_img()
    clean = fg.eye_check(img, _det()["faces"][0], _det()["eyes"])["mirror"]
    x0, y0, x1, y1 = (int(v) for v in EYE_R)
    img[y0:y1, x0:x1] = _hsv_rgb(120.0, 0.8, 0.6)  # pupil moved to a corner
    img[y0 + 2:y0 + 12, x0 + 2:x0 + 12] = 20
    img[y1 - 8:y1 - 4, x1 - 8:x1 - 4] = 252
    rep = fg.eye_check(img, _det()["faces"][0], _det()["eyes"])
    assert rep["mirror"] < clean
    assert "eye_mirror_low" in rep["notes"]
    assert rep["flagged"] is False


def test_eye_check_external_flag_flags_a_clean_face():
    img = _face_img()
    rep = fg.eye_check(img, _det()["faces"][0], _det()["eyes"],
                       extra_flags=("eyes_and_irises",))
    assert rep["flagged"] is True
    assert rep["flags"] == ["external:eyes_and_irises"]


def test_eye_check_external_flag_never_unskips_a_small_face():
    img = _face_img()
    small = {"box": [10.0, 10.0, 150.0, 150.0], "conf": 0.9}
    rep = fg.eye_check(img, small, [], extra_flags=("x",))
    assert rep["skip"] == "small_face" and rep["flagged"] is False


def test_eye_check_skips_small_face():
    img = _face_img()
    small = {"box": [10.0, 10.0, 10.0 + fg.MIN_FACE_PX - 1, 150.0], "conf": 0.9}
    rep = fg.eye_check(img, small, [])
    assert rep["skip"] == "small_face" and rep["flagged"] is False


def test_eye_check_skips_occluded_eyes():
    img = _face_img()
    rep = fg.eye_check(img, _det()["faces"][0], [])
    assert rep["skip"] == "eyes_occluded" and rep["flagged"] is False


# ---------------------------------------------------------------- per-edit guard
def test_guard_passes_a_near_identity_edit():
    ref = _face_img()
    out = ref.copy()
    m = _face_mask()
    out[m] = np.clip(out[m].astype(int) + 1, 0, 255).astype(np.uint8)
    g = fg.guard_face_edit(ref, out, m, [fg.box_mask(m.shape, EYE_L)], FACE)
    assert g["verdict"] == "PASS", g


def test_guard_fails_iris_hue_drift():
    ref = _face_img(iris_hue=120.0)  # green
    out = _face_img(iris_hue=275.0)  # violet (the bench caitlyn defect)
    m = _face_mask()
    g = fg.guard_face_edit(ref, out, m, [fg.box_mask(m.shape, EYE_L)], FACE)
    assert g["verdict"] == "FAIL"
    assert any(r.startswith("iris_hue") for r in g["reasons"])


def test_guard_fails_skin_tone_drift():
    ref = _face_img()
    out = _face_img(skin=(190, 150, 135))  # the bench sona darkening
    m = _face_mask()
    g = fg.guard_face_edit(ref, out, m, [fg.box_mask(m.shape, EYE_L)], FACE)
    assert any(r.startswith("skin_de") for r in g["reasons"])


def test_guard_fails_face_softening():
    ref = _face_img()
    out = ref.copy()
    x0, y0, x1, y1 = (int(v) for v in FACE)
    crop = out[y0:y1, x0:x1].astype(np.float64)
    for _ in range(3):  # box blur, keeps mean colour
        crop = (crop + np.roll(crop, 1, 0) + np.roll(crop, -1, 0)
                + np.roll(crop, 1, 1) + np.roll(crop, -1, 1)) / 5.0
    out[y0:y1, x0:x1] = crop.astype(np.uint8)
    m = np.zeros(ref.shape[:2], dtype=bool)
    m[y0:y1, x0:x1] = True
    g = fg.guard_face_edit(ref, out, m, [], FACE)
    assert any(r.startswith("face_lap") for r in g["reasons"])


# ------------------------------------------------- local skin tone (Sona case)
def _pink_ramp_face(hue=350.0):
    """Smooth pink skin (hue past 320, i.e. across the 0-deg wrap) shaded
    from shadow (v 0.40) on the left to highlight (v 0.90) on the right -
    the Sona skin of the bench: lit by blue rim light, hue 340-360."""
    img = _face_img().astype(np.float64)
    x0, y0, x1, y1 = (int(v) for v in FACE)
    for i, x in enumerate(range(x0, x1)):
        img[y0:y1, x] = _hsv_rgb(hue, 0.30, 0.40 + 0.50 * i / (x1 - x0 - 1))
    return np.clip(img, 0, 255).astype(np.uint8)


def _tone_compress(ref, k=0.70):
    """Shadows lifted, highlights dimmed around the face mean - the bench
    set-A Sona edit: mean colour ~unchanged, the face reads muddy/darker."""
    out = ref.astype(np.float64)
    x0, y0, x1, y1 = (int(v) for v in FACE)
    crop = out[y0:y1, x0:x1]
    mean = crop.reshape(-1, 3).mean(axis=0)
    out[y0:y1, x0:x1] = mean + k * (crop - mean)
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def test_skin_tone_slope_zero_for_identity_and_uniform_shift():
    ref = _pink_ramp_face()
    m = _face_mask()
    assert fg.skin_tone_slope(ref, ref, m, [], FACE) == pytest.approx(0.0, abs=1e-6)
    out = ref.copy()
    out[m] = np.clip(out[m].astype(int) + 2, 0, 255).astype(np.uint8)
    assert abs(fg.skin_tone_slope(ref, out, m, [], FACE)) < 0.02


def test_skin_tone_slope_reads_tone_compression_on_wrapped_pink_skin():
    ref = _pink_ramp_face()
    m = _face_mask()
    out = _tone_compress(ref)
    s = fg.skin_tone_slope(ref, out, m, [], FACE)
    assert s is not None and s < fg.SKIN_TONE_SLOPE_MIN


def test_guard_catches_sona_tone_compression_the_mean_de_misses():
    """RED before the local measure: the whole-mask mean dE stays under
    SKIN_DE_MAX (it is what LEDGER 412 left open), so only the local
    shadow/highlight slope can fail it."""
    ref = _pink_ramp_face()
    m = _face_mask()
    out = _tone_compress(ref)
    g = fg.guard_face_edit(ref, out, m, [], FACE)
    assert g["skin_de"] <= fg.SKIN_DE_MAX  # the old measure is blind here
    assert any(r.startswith("skin_tone") for r in g["reasons"]), g
    assert g["skin_tone_slope"] < fg.SKIN_TONE_SLOPE_MIN


def test_guard_skin_tone_passes_a_clean_edit():
    ref = _pink_ramp_face()
    m = _face_mask()
    rng = np.random.default_rng(7)
    out = np.clip(ref.astype(int) + rng.integers(-1, 2, size=ref.shape),
                  0, 255).astype(np.uint8)
    g = fg.guard_face_edit(ref, out, m, [], FACE)
    assert not any(r.startswith("skin_tone") for r in g["reasons"]), g


def test_skin_tone_slope_none_when_too_few_skin_blocks():
    ref = _face_img(skin=(40, 120, 220))  # blue: no skin-like pixels
    m = _face_mask()
    assert fg.skin_tone_slope(ref, _tone_compress(ref), m, [], FACE) is None


# ---------------------------------------------------------------- face stage
def _two_faces():
    """Two faces, two disjoint FaceDetailer mask components."""
    ref = _face_img(highlights=(5, 1))  # face A flagged (excess specular)
    face_b = [560.0, 300.0, 790.0, 590.0]  # 230 px, clean eyes
    eb_l, eb_r = [600.0, 400.0, 650.0, 425.0], [700.0, 400.0, 750.0, 425.0]
    img = ref.astype(np.float64)
    x0, y0, x1, y1 = (int(v) for v in face_b)
    img[y0:y1, x0:x1] = (225, 190, 170)
    _eye_patch(img, eb_l, 30.0, 1, seed=4)
    _eye_patch(img, eb_r, 30.0, 1, seed=5)
    ref = np.clip(img, 0, 255).astype(np.uint8)
    det = {"faces": [{"box": FACE, "conf": 0.9}, {"box": face_b, "conf": 0.9}],
           "eyes": [{"box": b, "conf": 0.9, "poly": []}
                    for b in (EYE_L, EYE_R, eb_l, eb_r)]}
    mask = np.zeros(ref.shape[:2], dtype=bool)
    mask[110:410, 210:510] = True
    mask[310:580, 570:780] = True
    return ref, det, mask


def test_face_stage_edits_only_flagged_faces_and_outside_is_identity():
    ref, det, mask = _two_faces()
    edited = ref.copy()
    edited[mask] = np.clip(edited[mask].astype(int) + 1, 0, 255).astype(np.uint8)
    edited[0:5, 0:5] = 0  # a leak outside every mask must never survive
    out, rep = fg.face_stage(ref, edited, mask, det)
    states = [f["state"] for f in rep["faces"]]
    assert states == ["accepted", "not_flagged"]
    assert rep["accepted"] == 1
    union = rep["union_mask"]
    assert fg.outside_identity_px(ref, out, union) == 0
    assert np.array_equal(out[0:5, 0:5], ref[0:5, 0:5])
    assert not np.array_equal(out[150:160, 250:260], ref[150:160, 250:260])
    # the unflagged face B is the input, bit for bit
    assert np.array_equal(out[310:580, 570:780], ref[310:580, 570:780])
    assert rep["leak_px"] > 0


def test_face_stage_reverts_a_failing_face():
    ref, det, mask = _two_faces()
    edited = ref.copy()
    sub = mask.copy()
    sub[:, 520:] = False  # face A component only
    edited[sub] = (edited[sub] * 0.75).astype(np.uint8)  # skin darkening
    out, rep = fg.face_stage(ref, edited, mask, det)
    assert rep["faces"][0]["state"] == "reverted"
    assert rep["accepted"] == 0
    assert np.array_equal(out, ref)
    assert not rep["union_mask"].any()


def test_face_stage_force_all_bypasses_flag_gate_not_guards():
    ref, det, mask = _two_faces()
    edited = ref.copy()
    edited[mask] = np.clip(edited[mask].astype(int) + 1, 0, 255).astype(np.uint8)
    out, rep = fg.face_stage(ref, edited, mask, det, flagged_only=False)
    assert [f["state"] for f in rep["faces"]] == ["accepted", "accepted"]


def test_compose_asserts_outside_identity():
    ref = np.zeros((10, 10, 3), dtype=np.uint8)
    edited = ref + 5
    m = np.zeros((10, 10), dtype=bool)
    m[2:4, 2:4] = True
    out = fg.compose(ref, edited, m)
    assert fg.outside_identity_px(ref, out, m) == 0
    assert out[3, 3, 0] == 5 and out[8, 8, 0] == 0


def test_module_never_names_a_photo_face_restorer():
    src = Path(fg.__file__).read_text(encoding="ascii").lower()
    code = "\n".join(ln for ln in src.splitlines()
                     if not ln.lstrip().startswith("#"))
    for banned in ("import codeformer", "import gfpgan", "from gfpgan",
                   "from codeformer"):
        assert banned not in code


# ---------------------------------------------------------------- eye redraw
# LEDGER 415: face repair at denoise 0.30 never redraws a broken eye. The eye
# redraw (docs/research/2026-12-07-eye-redraw.md) edits only a dilated eye
# region, so the face-wide laplacian is the wrong gate: it is read on the eye
# region instead, plus the iris hue, and the composite is the input outside
# the accepted eye regions.
def _blur_box(img, box, k=5):
    """Box-blur the pixels of `box` (k x k mean), returns a new array."""
    out = img.astype(np.float64).copy()
    x0, y0, x1, y1 = (int(v) for v in box)
    pad = np.pad(out, ((k, k), (k, k), (0, 0)), mode="edge")
    acc = np.zeros_like(out)
    for dy in range(-(k // 2), k // 2 + 1):
        for dx in range(-(k // 2), k // 2 + 1):
            acc += pad[k + dy:k + dy + out.shape[0], k + dx:k + dx + out.shape[1]]
    acc /= k * k
    out[y0:y1, x0:x1] = acc[y0:y1, x0:x1]
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def _hue_shift_box(img, box, deg):
    out = img.copy()
    x0, y0, x1, y1 = (int(v) for v in box)
    for y in range(y0, y1):
        for x in range(x0, x1):
            r, g, b = (out[y, x] / 255.0).tolist()
            h, s, v = colorsys.rgb_to_hsv(r, g, b)
            out[y, x] = np.round(np.array(colorsys.hsv_to_rgb(
                (h + deg / 360.0) % 1.0, s, v)) * 255)
    return out


def test_eye_redraw_mask_covers_both_eyes_dilated_and_stays_local():
    shape = (H, W, 3)
    eyes = _det()["eyes"]
    m = fg.eye_redraw_mask(shape, eyes, frac=0.2)
    for x0, y0, x1, y1 in (EYE_L, EYE_R):
        assert m[int(y0):int(y1), int(x0):int(x1)].all()
        assert m[int(y0) - 6, int((x0 + x1) / 2)]  # 0.2 x 60 px = 12 px margin
    assert not m[int(EYE_L[1]) - 30, int(EYE_L[0])]
    assert not m[:150].any() and not m[300:].any()


def test_eye_region_lap_reads_eye_blur_the_face_crop_dilutes():
    ref = _face_img()
    region = fg.eye_redraw_mask(ref.shape, _det()["eyes"], frac=0.2)
    assert fg.eye_region_lap(ref, ref, region) == pytest.approx(1.0)
    soft = _blur_box(ref, EYE_L)
    soft = _blur_box(soft, EYE_R)
    assert fg.eye_region_lap(ref, soft, region) < 0.6
    sharp_ref = _blur_box(_blur_box(ref, EYE_L), EYE_R)
    assert fg.eye_region_lap(sharp_ref, ref, region) > 1.5


def test_guard_eye_edit_passes_a_crisp_same_hue_redraw():
    ref = _blur_box(_blur_box(_face_img(), EYE_L), EYE_R)  # broken = mushy
    out = _face_img()                                     # crisp redraw
    shape = ref.shape
    region = fg.eye_redraw_mask(shape, _det()["eyes"], frac=0.2)
    ems = [fg.box_mask(shape, EYE_L), fg.box_mask(shape, EYE_R)]
    g = fg.guard_eye_edit(ref, out, region, ems)
    assert g["verdict"] == "PASS", g
    assert g["eye_acut"] > 1.0
    assert "face_lap" not in g  # the face-wide floor is not this edit's gate


def test_guard_eye_edit_fails_iris_drift_and_eye_softening():
    ref = _face_img(iris_hue=120.0)
    shape = ref.shape
    region = fg.eye_redraw_mask(shape, _det()["eyes"], frac=0.2)
    ems = [fg.box_mask(shape, EYE_L), fg.box_mask(shape, EYE_R)]
    drift = _face_img(iris_hue=200.0)
    g = fg.guard_eye_edit(ref, drift, region, ems)
    assert g["verdict"] == "FAIL"
    assert any(r.startswith("iris_hue") for r in g["reasons"])
    soft = _blur_box(_blur_box(ref, EYE_L), EYE_R)
    g = fg.guard_eye_edit(ref, soft, region, ems)
    assert g["verdict"] == "FAIL"
    assert any(r.startswith("eye_acut") for r in g["reasons"])


def test_iris_hue_lock_pulls_a_drifted_iris_back_inside_its_mask_only():
    ref = _face_img(iris_hue=120.0)
    shape = ref.shape
    ems = [fg.box_mask(shape, EYE_L), fg.box_mask(shape, EYE_R)]
    drift = _hue_shift_box(_hue_shift_box(ref, EYE_L, 40), EYE_R, 40)
    locked = fg.iris_hue_lock(ref, drift, ems)
    for m in ems:
        h0, _ = fg.iris_hue(ref, m)
        h1, _ = fg.iris_hue(locked, m)
        assert fg.hue_delta(h0, h1) < 3.0
    union = ems[0] | ems[1]
    assert np.array_equal(locked[~union], drift[~union])


def test_eye_stage_composes_only_accepted_eye_regions():
    ref, det, _ = _two_faces()  # face A flagged (5 highlights), face B clean
    edited = ref.copy()
    for b in (EYE_L, EYE_R, [600.0, 400.0, 650.0, 425.0]):
        x0, y0, x1, y1 = (int(v) for v in b)
        edited[y0 + 2:y0 + 4, x0 + 2:x1 - 2] = 40  # a new crisp lid line
    out, rep = fg.eye_stage(ref, edited, det)
    states = [f["state"] for f in rep["faces"]]
    assert states == ["accepted", "not_flagged"]
    union = rep["union_mask"]
    assert union.any()
    assert fg.outside_identity_px(ref, out, union) == 0
    xb0, yb0, xb1, yb1 = (int(v) for v in [600.0, 400.0, 650.0, 425.0])
    assert np.array_equal(out[yb0:yb1, xb0:xb1], ref[yb0:yb1, xb0:xb1])
    assert rep["leak_px"] > 0  # face B's edit lies outside every accepted region


def test_eye_stage_reverts_a_drifted_face_and_skips_small_faces():
    ref, det, _ = _two_faces()
    drift = _hue_shift_box(_hue_shift_box(ref, EYE_L, 90), EYE_R, 90)
    out, rep = fg.eye_stage(ref, drift, det, extra_flags=("operator",))
    assert rep["faces"][0]["state"] == "reverted"  # lock off by default
    assert np.array_equal(out, ref)
    out, rep = fg.eye_stage(ref, drift, det, extra_flags=("operator",),
                            lock=True)
    assert rep["faces"][0]["state"] == "accepted"  # the opt-in lock restored it
    m = fg.box_mask(ref.shape, EYE_L)
    assert fg.hue_delta(fg.iris_hue(ref, m)[0], fg.iris_hue(out, m)[0]) < 3.0
    small = {"faces": [{"box": [10.0, 10.0, 110.0, 110.0], "conf": 0.9}],
             "eyes": [{"box": [30.0, 50.0, 50.0, 60.0], "conf": 0.9, "poly": []}]}
    out, rep = fg.eye_stage(ref, ref, small, extra_flags=("operator",))
    assert rep["faces"][0]["state"] == "skipped"


def test_eye_stage_union_holds_only_the_accepted_face():
    ref, det, _ = _two_faces()
    eb_l = [600.0, 400.0, 650.0, 425.0]
    edited = _hue_shift_box(ref, eb_l, 90)  # face B drifts
    x0, y0, x1, y1 = (int(v) for v in EYE_L)
    edited[y0 + 2:y0 + 4, x0 + 2:x1 - 2] = 40  # face A: a crisp lid line
    out, rep = fg.eye_stage(ref, edited, det, extra_flags=("operator",),
                            lock=False)
    assert [f["state"] for f in rep["faces"]] == ["accepted", "reverted"]
    assert not rep["union_mask"][fg.box_mask(ref.shape, eb_l)].any()
    assert rep["union_mask"][fg.box_mask(ref.shape, EYE_L)].all()


def test_eye_acutance_reads_blur_but_not_a_clean_flat_redraw():
    """The laplacian ratio grades a clean cel-shaded redraw of a noisy broken
    eye as 'softer' (bench: 0.38-0.70 on accepted-looking redraws); edge
    acutance (gradient over local contrast at the strongest edges) does not,
    and still drops for a real blur."""
    ref = _face_img()
    region = fg.eye_redraw_mask(ref.shape, _det()["eyes"], frac=0.2)
    assert fg.eye_acutance_ratio(ref, ref, region) == pytest.approx(1.0)
    soft = _blur_box(_blur_box(ref, EYE_L), EYE_R)
    assert fg.eye_acutance_ratio(ref, soft, region) < fg.EYE_ACUT_FLOOR
    from PIL import Image
    rng = np.random.default_rng(7)  # broken eye: smooth upscale mush on the iris
    mushy = ref.astype(np.float64)
    for b in (EYE_L, EYE_R):
        x0, y0, x1, y1 = (int(v) for v in b)
        h, w = y1 - y0 - 10, x1 - x0 - 2
        lo = rng.normal(0, 30, size=(h // 4 + 1, w // 4 + 1)).astype(np.float32)
        blob = np.asarray(Image.fromarray(lo, mode="F").resize(
            (w, h), Image.Resampling.BILINEAR), dtype=np.float64)
        mushy[y0 + 9:y1 - 1, x0 + 1:x1 - 1] += blob[..., None]
    ref = np.clip(mushy, 0, 255).astype(np.uint8)
    flat = ref.copy()  # noise-free flat-colour eyes with the same crisp edges
    for b in (EYE_L, EYE_R):
        x0, y0, x1, y1 = (int(v) for v in b)
        flat[y0:y1, x0:x1] = _hsv_rgb(120.0, 0.8, 0.6)
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        flat[cy - 4:cy + 4, cx - 4:cx + 4] = 20
        flat[y0 + 4:y0 + 8, x0 + 6:x0 + 10] = 252  # same highlight
    assert fg.eye_region_lap(ref, flat, region) < 0.9  # the lap ratio reads it soft
    assert fg.eye_acutance_ratio(ref, flat, region) >= fg.EYE_ACUT_FLOOR


def test_eye_crop_round_trip_pastes_only_inside_the_region():
    ref = _face_img()
    region = fg.eye_redraw_mask(ref.shape, _det()["eyes"], frac=0.2)
    box, size = fg.eye_crop_box(region, ref.shape, factor=3.0, long_side=1024)
    x0, y0, x1, y1 = box
    ys, xs = np.nonzero(region)
    assert x0 <= xs.min() and xs.max() < x1 and y0 <= ys.min() and ys.max() < y1
    assert max(size) == 1024 and size[0] % 8 == 0 and size[1] % 8 == 0
    crop, cmask = fg.eye_crop_inputs(ref, region, box, size)
    assert crop.shape == (size[1], size[0], 3) and cmask.shape == (size[1], size[0])
    assert cmask.max() == 255 and cmask.min() == 0
    redrawn = 255 - crop  # a fake inpaint that changes every crop pixel
    out = fg.eye_paste(ref, redrawn, box, region)
    assert fg.outside_identity_px(ref, out, region) == 0
    changed = np.any(out != ref, axis=-1)
    assert changed[region].mean() > 0.5  # the eye itself was replaced


def test_redraw_eyes_crops_each_target_face_and_composes_through_the_guard(tmp_path):
    """One inpaint call per flagged face, on its own upscaled crop + mask;
    unflagged faces are never sent; outside accepted regions out == input."""
    from PIL import Image
    ref, det, _ = _two_faces()  # face A flagged, face B clean
    calls = []

    def repair(crop_path, mask_path, work_dir, ckpt, *, seed, denoise):
        crop = np.asarray(Image.open(crop_path).convert("RGB")).copy()
        mask = np.asarray(Image.open(mask_path).convert("L"))
        assert crop.shape[:2] == mask.shape and max(crop.shape[:2]) == fg.EYE_CROP_LONG
        calls.append((ckpt, seed, denoise))
        h = crop.shape[0]
        crop[h // 2 - 3:h // 2 + 3, :] = 30  # a crisp new lid line
        Path(work_dir).mkdir(parents=True, exist_ok=True)  # as repair_eyes does
        out = Path(work_dir) / "out.png"
        Image.fromarray(crop).save(out)
        return out

    out, rep = fg.redraw_eyes(ref, det, tmp_path, "ck", seed=3, denoise=0.6,
                              repair=repair)
    assert calls == [("ck", 3, 0.6)]
    assert [f["state"] for f in rep["faces"]] == ["accepted", "not_flagged"]
    assert fg.outside_identity_px(ref, out, rep["union_mask"]) == 0
    assert np.any(out != ref)
    out2, rep2 = fg.redraw_eyes(ref, {"faces": [], "eyes": []}, tmp_path, "ck",
                                seed=3, denoise=0.6, repair=repair)
    assert rep2["eye_redraw"] == "none_flagged" and np.array_equal(out2, ref)
    assert len(calls) == 1


def test_redraw_eyes_none_flagged_has_the_applied_report_shape(tmp_path):
    """Adversarial review 2026-12-07 finding 2: the none_flagged report must
    carry every key callers read off an applied one (lw_final_pass
    _eye_redraw_pass reads leak_px / union_px / union_mask)."""
    ref = _face_img()
    out, rep = fg.redraw_eyes(ref, {"faces": [], "eyes": []}, tmp_path, "ck",
                              seed=3, denoise=0.6, repair=lambda *a, **k: 1 / 0)
    assert rep["eye_redraw"] == "none_flagged" and np.array_equal(out, ref)
    assert rep["accepted"] == 0 and rep["leak_px"] == 0
    assert rep["union_px"] == 0 and rep["target_px"] == 0
    assert rep["union_mask"].shape == ref.shape[:2] and not rep["union_mask"].any()