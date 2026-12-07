"""Tests for tools/lw_final_pass.py - the degraded stage-3 final pass.

Ruling: adjudicate-finalpass 2026-11-29, decision B (deband + exact 2560x1440
conform, NO face/eye repair). CI-safe: PIL + numpy + stdlib only; the metrics
venv and lw_pipeline subprocesses are monkeypatched, never run.

Written test-first per CLAUDE.md TDD - authored before the tool existed.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_final_pass as fp  # noqa: E402
from lw_g1_gate import banding_delta  # noqa: E402

SMALL = (320, 180)  # 16:9 test target, keeps every array tiny


def _banded(w=320, h=180, seed=0):
    """Left half: random high-variance texture. Right half: a posterized
    horizontal ramp (1-level steps every 20 px) - textbook banding."""
    rng = np.random.default_rng(seed)
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, : w // 2] = rng.integers(0, 256, size=(h, w // 2, 3), dtype=np.uint8)
    xs = np.arange(w - w // 2)
    ramp = (100 + xs // 20).astype(np.uint8)
    img[:, w // 2 :] = ramp[None, :, None]
    return img


def _texture(w=320, h=180, seed=1):
    rng = np.random.default_rng(seed)
    return rng.integers(0, 256, size=(h, w, 3), dtype=np.uint8)


# ---------------------------------------------------------------- conform plan
def test_conform_plan_exact_target_is_no_resample():
    plan = fp.conform_plan(2560, 1440)
    assert plan["op"] == "none"
    assert plan["dst"] == [2560, 1440]


def test_conform_plan_larger_16x9_is_one_lanczos_down():
    plan = fp.conform_plan(3840, 2160)
    assert plan["op"] == "lanczos-down"
    assert plan["src"] == [3840, 2160]
    assert plan["dst"] == [2560, 1440]


def test_conform_plan_smaller_is_rejected_never_upscaled():
    plan = fp.conform_plan(1920, 1080)
    assert plan["op"] == "reject"
    assert "smaller" in plan["reason"]


def test_conform_plan_off_aspect_is_rejected():
    plan = fp.conform_plan(3000, 3000)
    assert plan["op"] == "reject"
    assert "aspect" in plan["reason"]


# ---------------------------------------------------------------- band edges
def test_band_edge_map_density_matches_g1_banding_delta():
    img = _banded()
    gray = fp._to_gray(img)
    edges, smooth = fp.band_edge_map(gray)
    density = edges.sum() / smooth.sum()
    flat = np.zeros_like(gray)
    assert density == pytest.approx(banding_delta(flat, gray), abs=1e-12)
    assert density > 0


def test_band_edge_map_is_empty_on_pure_texture():
    gray = fp._to_gray(_texture())
    edges, _ = fp.band_edge_map(gray)
    assert not edges.any()


# ---------------------------------------------------------------- deband
def test_deband_lowers_banding_delta_on_posterized_ramp():
    img = _banded()
    out, info = fp.process_array(img, target=SMALL)
    assert out.dtype == np.uint8 and out.shape == img.shape
    assert info["mask_px"] > 0
    assert banding_delta(img, out) < 0


def test_deband_never_touches_pixels_outside_the_mask():
    img = _banded()
    out, info = fp.process_array(img, target=SMALL)
    mask = info["mask"]
    assert not mask[:, : 320 // 2 - fp.DEBAND_RADIUS].any()  # texture side
    diff = np.abs(out.astype(int) - img.astype(int)).max(axis=2)
    assert diff[~mask].max() == 0


def test_deband_change_inside_mask_is_bounded():
    img = _banded()
    out, info = fp.process_array(img, target=SMALL)
    diff = np.abs(out.astype(int) - img.astype(int))
    assert diff.max() <= fp.RANGE_MAX + 1


def test_texture_only_image_passes_through_unchanged():
    img = _texture()
    out, info = fp.process_array(img, target=SMALL)
    assert info["mask_px"] == 0
    assert np.array_equal(out, img)


def test_process_is_deterministic():
    img = _banded()
    a, _ = fp.process_array(img, target=SMALL)
    b, _ = fp.process_array(img, target=SMALL)
    assert np.array_equal(a, b)


def test_blue_noise_tile_is_zero_mean_bounded_and_highpass():
    t = fp.blue_noise_tile()
    assert t.shape == (fp.NOISE_TILE, fp.NOISE_TILE)
    assert t.min() >= -0.5 and t.max() < 0.5
    assert abs(float(t.mean())) < 0.01
    # high-pass: neighbouring values anti-correlate (white noise would be ~0).
    corr = np.corrcoef(t[:, :-1].ravel(), t[:, 1:].ravel())[0, 1]
    assert corr < -0.1


# ---------------------------------------------------------------- conform
def test_larger_input_is_downscaled_once_to_exact_target():
    img = _texture(640, 360)
    calls = []
    real = Image.Image.resize

    def spy(self, size, resample=None, *a, **k):
        calls.append(resample)
        return real(self, size, resample, *a, **k)

    Image.Image.resize = spy
    try:
        out, info = fp.process_array(img, target=SMALL)
    finally:
        Image.Image.resize = real
    assert out.shape == (180, 320, 3) and out.dtype == np.uint8
    assert info["resize"]["op"] == "lanczos-down"
    lanczos = [c for c in calls if c == Image.Resampling.LANCZOS]
    assert len(lanczos) == 3  # one Lanczos pass per channel, nothing else
    # equals a single float Lanczos of the input, rounded (no banding found).
    ref = np.stack([
        np.asarray(Image.fromarray(img[..., c].astype(np.float32) * 257.0,
                                   mode="F").resize(SMALL, Image.Resampling.LANCZOS))
        for c in range(3)], axis=2)
    ref8 = np.clip(np.floor(ref / 257.0 + 0.5), 0, 255).astype(np.uint8)
    assert info["mask_px"] == 0
    assert np.array_equal(out, ref8)


def test_smaller_input_raises_reject():
    with pytest.raises(fp.ConformReject):
        fp.process_array(_texture(160, 90), target=SMALL)


# ---------------------------------------------------------------- png io
def test_write_png_is_8bit_rgb_no_metadata_and_atomic(tmp_path):
    img = _banded()
    dst = tmp_path / "out.png"
    fp.write_png(dst, img)
    assert dst.is_file()
    assert not list(tmp_path.glob("*.tmp*"))
    rep = fp.verify_png(dst, target=SMALL)
    assert rep["ok"], rep
    assert rep["bit_depth"] == 8 and rep["color_type"] == 2
    assert rep["size"] == [320, 180]
    assert not rep["ancillary"]


def test_verify_png_flags_wrong_size(tmp_path):
    p = tmp_path / "x.png"
    Image.fromarray(_texture(160, 90)).save(p)
    rep = fp.verify_png(p, target=SMALL)
    assert not rep["ok"]


def test_verify_png_flags_16bit(tmp_path):
    p = tmp_path / "x16.png"
    Image.fromarray(np.full((180, 320), 1000, dtype=np.uint16)).save(p)
    rep = fp.verify_png(p, target=SMALL)
    assert not rep["ok"]


# ---------------------------------------------------------------- params
def test_save_working_params_record_skipped_face_repair():
    _, info = fp.process_array(_banded(), target=SMALL)
    p = fp.save_working_params(info)
    assert p["face_repair"] == "skipped"
    assert p["reason"] == "comfyui_absent"
    assert p["ruling"] == "adjudicate-finalpass 2026-11-29"
    assert p["resize"]["op"] == "none"
    assert p["deband"]["radius"] == fp.DEBAND_RADIUS
    assert p["deband"]["range_max"] == fp.RANGE_MAX
    assert p["deband"]["mask_px"] == info["mask_px"]
    json.dumps(p)  # serialisable for --params


# ---------------------------------------------------------------- gates
def test_g1_band_delta_positive_is_a_hard_fail():
    v = fp.g1_verdict({"msssim": 0.999, "lpips": 0.01, "lap_ratio": 1.0,
                       "halo_pct": 0.0, "band_delta": 0.001})
    assert v["verdict"] == "FAIL"
    assert any("band_delta" in r for r in v["reasons"])


def test_g1_lap_floor_is_the_final_pass_floor():
    ok = fp.g1_verdict({"msssim": 0.999, "lpips": 0.01, "lap_ratio": 0.97,
                        "halo_pct": 0.0, "band_delta": -0.01})
    assert ok["verdict"] == "PASS"
    bad = fp.g1_verdict({"msssim": 0.999, "lpips": 0.01,
                         "lap_ratio": fp.FINAL_LAP_FLOOR - 0.01,
                         "halo_pct": 0.0, "band_delta": -0.01})
    assert bad["verdict"] == "FAIL"


def test_g2_passes_on_masked_deband():
    img = _banded()
    out, info = fp.process_array(img, target=SMALL)
    v = fp.g2_verdict(info["reference"], out, info["mask"])
    assert v["verdict"] == "PASS", v
    assert v["outside_max_abs"] == 0.0


def test_g2_fails_on_change_outside_mask():
    img = _banded()
    out, info = fp.process_array(img, target=SMALL)
    bad = out.copy()
    bad[0:8, 0:8] = 255 - bad[0:8, 0:8]
    v = fp.g2_verdict(info["reference"], bad, info["mask"])
    assert v["verdict"] == "FAIL"


# ---------------------------------------------------------------- pipeline
def test_pipeline_calls_use_create_no_window(monkeypatch):
    seen = {}

    def fake_run(argv, **kw):
        seen["argv"] = argv
        seen["kw"] = kw
        return subprocess.CompletedProcess(argv, 0, "ok", "")

    monkeypatch.setattr(fp.subprocess, "run", fake_run)
    fp._pipeline("status")
    assert seen["kw"]["creationflags"] == fp.NO_WINDOW
    assert seen["argv"][-1] == "status"


def test_tool_never_invokes_approve():
    src = Path(fp.__file__).read_text(encoding="utf-8")
    assert '"approve"' not in src and "'approve'" not in src


def test_process_slug_skips_already_submitted(tmp_path, monkeypatch):
    slug = "s1"
    d = tmp_path / slug
    d.mkdir()
    (d / f"{slug}_finalinitial.png").write_bytes(b"x")
    (d / f"{slug}_finalneedauth.png").write_bytes(b"x")
    monkeypatch.setattr(fp, "FINAL_SCRATCH", str(tmp_path))
    res = fp.process_slug(slug, tmp_path / "work")
    assert res["status"] == "skipped"


def test_smoothing_support_never_reaches_past_the_range_window():
    """Pilot regression (109-cleanup, inside_max_abs 8): a banded ramp that
    sits 9-16 px from a bright stripe qualifies as low-gradient (its own
    radius-R window is flat) but a blur wider than R pulled the stripe in."""
    img = _banded()
    img[:, 250:254] = 255  # bright stripe inside the ramp half
    out, info = fp.process_array(img, target=SMALL)
    assert info["mask_px"] > 0
    diff = np.abs(out.astype(int) - img.astype(int))
    assert diff.max() <= fp.RANGE_MAX + 1


# ---------------------------------------------------------------- band guard
def _noisy_flat(w=160, h=90, seed=6):
    """281-cleanup analogue (LEDGER 398 gate-fail): a dark near-flat region of
    1-level noise with sparse outliers, so only a tiny patch qualifies for the
    deband mask. The dither there adds isolated flat-step-flat runs and
    removes none, so the image-level band_delta goes positive."""
    rng = np.random.default_rng(seed)
    img = rng.integers(16, 20, size=(h, w)).astype(np.float64)
    img[rng.random((h, w)) < 0.02] = 22
    img[38:50, 55:85] = rng.integers(17, 19, size=(12, 30))
    img[43:45, 60:80] = 18
    return np.repeat(img.astype(np.uint8)[..., None], 3, axis=2)


@pytest.mark.parametrize("seed", [1, 3, 6, 7, 11, 23])
def test_dither_never_leaves_positive_band_delta(seed):
    """281-cleanup regression: G1 band_delta must hold <= 0 by construction."""
    img = _noisy_flat(seed=seed)
    out, info = fp.process_array(img, target=(160, 90))
    assert banding_delta(info["reference"], out) <= 0
    g = info["band_guard"]
    assert g["reverted_regions"] >= 1 or g["global_fallback"]
    # reverted pixels are the input pixels exactly
    assert np.array_equal(out[~info["mask"]], info["reference"][~info["mask"]])


def test_band_guard_reverts_only_the_offending_region():
    """A posterized ramp (deband helps) next to a noisy-flat patch (dither
    hurts): the ramp keeps its deband, the patch falls back to the input."""
    img = _banded()
    img[:90, :160] = _noisy_flat(seed=6)
    out, info = fp.process_array(img, target=SMALL)
    ref = info["reference"]
    assert banding_delta(ref, out) <= 0
    g = info["band_guard"]
    assert g["reverted_regions"] >= 1 and not g["global_fallback"]
    assert g["regions"] > g["reverted_regions"]
    assert g["reverted_px"] > 0
    # every changed pixel is inside the kept mask; reverted ones = the input
    changed = np.any(out != ref, axis=2)
    assert not (changed & ~info["mask"]).any()
    assert not np.array_equal(out[:, 170:], ref[:, 170:])  # ramp debanded
    assert info["mask"][:, 170:].any()
    assert fp.g2_verdict(ref, out, info["mask"])["verdict"] == "PASS"


def test_band_guard_is_a_no_op_when_deband_helps():
    out, info = fp.process_array(_banded(), target=SMALL)
    g = info["band_guard"]
    assert g["reverted_regions"] == 0 and g["reverted_px"] == 0
    assert not g["global_fallback"]


def test_save_working_params_record_band_guard():
    _, info = fp.process_array(_noisy_flat(seed=6), target=(160, 90))
    p = fp.save_working_params(info)
    bg = p["deband"]["band_guard"]
    assert bg["reverted_regions"] == info["band_guard"]["reverted_regions"]
    assert bg["reverted_px"] > 0
    json.dumps(p)


def test_label_regions_is_8_connected():
    m = np.zeros((6, 8), dtype=bool)
    m[0, 0] = m[1, 1] = m[2, 2] = True       # diagonal chain: one region
    m[0, 5:8] = True                          # separate run
    m[4:6, 4] = True
    m[5, 6] = True                            # 2 px gap from column 4: separate
    labels, n = fp.label_regions(m)
    assert n == 4
    assert labels[0, 0] == labels[2, 2] != labels[0, 6]
    assert labels[5, 4] != labels[5, 6]
    assert (labels > 0).sum() == m.sum()
    u = np.zeros((4, 5), dtype=bool)
    u[0:3, 0] = u[0:3, 4] = u[3, :] = True    # U shape merges late
    assert fp.label_regions(u)[1] == 1
