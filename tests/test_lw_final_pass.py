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


# ---------------------------------------------------------------- face pass
# FACE-GATING 2026-12-07 (ADR-014 Proposed): face repair behind
# config/final_pass.json face_repair.enabled, default OFF; runs only on
# eye-flagged faces; every face edit guarded + reverted on failure. Written
# test-first (RED: no load_face_config / face_pass).
import lw_face_guard as fg  # noqa: E402

FACE = [40.0, 30.0, 290.0, 170.0]  # 250 px face in the 320x180 frame
EYE_L, EYE_R = [80.0, 70.0, 130.0, 95.0], [190.0, 70.0, 240.0, 95.0]


def _face_frame(highlights=5):
    img = _texture()
    x0, y0, x1, y1 = (int(v) for v in FACE)
    yy, xx = np.mgrid[y0:y1, x0:x1]
    img[y0:y1, x0:x1] = (np.array([230, 195, 175])
                         + (8 * np.sin(xx / 3.0))[..., None]).astype(np.uint8)
    for box, n in ((EYE_L, highlights), (EYE_R, 1)):
        bx0, by0, bx1, by1 = (int(v) for v in box)
        img[by0:by1, bx0:bx1] = (40, 150, 60)
        img[by0 + 9:by0 + 15, (bx0 + bx1) // 2 - 3:(bx0 + bx1) // 2 + 3] = 15
        for k in range(n):
            img[by0 + 2:by0 + 5, bx0 + 3 + 9 * k:bx0 + 6 + 9 * k] = 252
    return img


def _face_det():
    return {"faces": [{"box": FACE, "conf": 0.9}],
            "eyes": [{"box": EYE_L, "conf": 0.9, "poly": []},
                     {"box": EYE_R, "conf": 0.9, "poly": []}]}


def _repair_writer(tmp_path, transform):
    """A fake ComfyUI repair: writes transform(src) + a face mask PNG."""
    calls = []

    def repair(src_path, work_dir, ckpt, seed, denoise):
        calls.append({"ckpt": ckpt, "seed": seed, "denoise": denoise})
        src = np.asarray(Image.open(src_path).convert("RGB"))
        mask = np.zeros(src.shape[:2], dtype=np.uint8)
        x0, y0, x1, y1 = (int(v) for v in FACE)
        mask[y0 + 5:y1 - 5, x0 + 5:x1 - 5] = 255
        out = src.copy()
        out[mask > 0] = transform(src[mask > 0])
        ip, mp = tmp_path / "fd.png", tmp_path / "fd_mask.png"
        Image.fromarray(out).save(ip)
        Image.fromarray(mask).save(mp)
        return ip, mp
    return repair, calls


def _cfg(**kw):
    c = fp.load_face_config(Path("does-not-exist.json"))
    c.update(enabled=True, **kw)
    return c


def test_face_config_defaults_off_and_names_adr014(tmp_path):
    c = fp.load_face_config(tmp_path / "absent.json")
    assert c["enabled"] is False
    assert c["checkpoint"] == "Illustrious-XL-v2.0.safetensors"
    assert c["fallback"] == "animagine-xl-4.0-opt.safetensors"
    assert c["denoise"] == 0.30


def test_tracked_face_config_ships_disabled():
    c = fp.load_face_config(fp.FACE_CONFIG)
    assert fp.FACE_CONFIG.is_file()
    assert c["enabled"] is False  # flips only on ADR-014 ratification


def test_face_pass_disabled_is_identity(tmp_path):
    src = _face_frame()
    out, info = fp.face_pass("s", src, tmp_path, fp.load_face_config(tmp_path / "x"))
    assert out is src
    assert info["face_repair"] == "skipped" and info["reason"] == "disabled"


def test_face_pass_comfy_absent_degrades(tmp_path, monkeypatch):
    monkeypatch.setattr(fp.lw_comfy, "installed", lambda root=None: False)
    out, info = fp.face_pass("s", _face_frame(), tmp_path, _cfg())
    assert info == {"face_repair": "skipped", "reason": "comfyui_absent"}


def test_face_pass_runs_no_repair_when_no_face_flagged(tmp_path):
    repair, calls = _repair_writer(tmp_path, lambda px: px)
    src = _face_frame(highlights=1)  # clean eyes
    out, info = fp.face_pass("s", src, tmp_path, _cfg(), detect=lambda p: _face_det(),
                             repair=repair, ready=lambda cfg: "ck.safetensors")
    assert calls == []  # GPU never touched for an unflagged slug
    assert info["face_repair"] == "none_flagged"
    assert np.array_equal(out, src)


def test_face_pass_applies_a_guarded_edit_on_flagged_face(tmp_path):
    repair, calls = _repair_writer(
        tmp_path, lambda px: np.clip(px.astype(int) + 1, 0, 255).astype(np.uint8))
    src = _face_frame(highlights=5)
    out, info = fp.face_pass("s", src, tmp_path, _cfg(), detect=lambda p: _face_det(),
                             repair=repair, ready=lambda cfg: "ck.safetensors")
    assert calls == [{"ckpt": "ck.safetensors", "seed": fp.FACE_SEED,
                      "denoise": 0.30}]
    assert info["face_repair"] == "applied" and info["accepted"] == 1
    union = info["union_mask"]
    assert fg.outside_identity_px(src, out, union) == 0
    assert not np.array_equal(out, src)


def test_face_pass_reverts_a_darkening_edit(tmp_path):
    repair, _ = _repair_writer(tmp_path, lambda px: (px * 0.7).astype(np.uint8))
    src = _face_frame(highlights=5)
    out, info = fp.face_pass("s", src, tmp_path, _cfg(), detect=lambda p: _face_det(),
                             repair=repair, ready=lambda cfg: "ck.safetensors")
    assert info["face_repair"] == "all_reverted"
    assert np.array_equal(out, src)


def test_face_pass_comfy_error_degrades(tmp_path):
    def boom(*a, **k):
        raise fp.lw_comfy.ComfyError("status 'error'")
    out, info = fp.face_pass("s", _face_frame(), tmp_path, _cfg(),
                             detect=lambda p: _face_det(), repair=boom,
                             ready=lambda cfg: "ck.safetensors")
    assert info["face_repair"] == "skipped" and info["reason"] == "comfy_error"
    assert "status" not in json.dumps({k: v for k, v in info.items()
                                       if k != "error_log"})


def test_face_pass_external_slug_flag_from_config(tmp_path):
    repair, calls = _repair_writer(tmp_path, lambda px: px)
    out, info = fp.face_pass(
        "s", _face_frame(highlights=1), tmp_path,
        _cfg(flag_slugs={"s": ["eyes_and_irises"]}),
        detect=lambda p: _face_det(), repair=repair,
        ready=lambda cfg: "ck.safetensors")
    assert len(calls) == 1


def test_save_working_params_records_face_info():
    info = {"mask_px": 0, "mask_pct": 0.0, "band_guard": {},
            "resize": {"op": "none", "src": [1, 1], "dst": [1, 1]}}
    assert fp.save_working_params(info)["face_repair"] == "skipped"
    p = fp.save_working_params(info, {"face_repair": "applied", "accepted": 1,
                                      "checkpoint": "ck", "union_mask": np.ones(2)})
    assert p["face_repair"] == "applied"
    assert p["face"]["checkpoint"] == "ck"
    assert "union_mask" not in p["face"]
    json.dumps(p)


def _slug_env(tmp_path, monkeypatch, src, face_ret):
    slug = "s1"
    d = tmp_path / slug
    d.mkdir()
    Image.fromarray(src).save(d / f"{slug}_finalinitial.png")
    monkeypatch.setattr(fp, "FINAL_SCRATCH", str(tmp_path))
    real_pa, real_cp = fp.process_array, fp.conform_plan
    monkeypatch.setattr(fp, "process_array", lambda a: real_pa(a, target=SMALL))
    monkeypatch.setattr(fp, "conform_plan", lambda w, h, target=SMALL: real_cp(w, h, SMALL))
    monkeypatch.setattr(fp, "verify_png", lambda p: {"ok": True})
    calls = []

    def pipe_ok(*args):
        calls.append(args)
        return "ok"
    monkeypatch.setattr(fp, "_pipe_ok", pipe_ok)
    monkeypatch.setattr(fp, "face_pass", lambda *a, **k: face_ret)
    res = fp.process_slug(slug, tmp_path / "work",
                          fr_metrics=lambda o, r: {}, face_cfg=_cfg())
    return res, calls


def test_process_slug_face_applied_composite_identity_and_params(tmp_path, monkeypatch):
    src = _texture()
    out = src.copy()
    union = np.zeros(src.shape[:2], dtype=bool)
    union[40:60, 40:60] = True
    out[union] = np.clip(out[union].astype(int) + 1, 0, 255).astype(np.uint8)
    face = {"face_repair": "applied", "accepted": 1, "checkpoint": "ck",
            "union_mask": union}
    res, calls = _slug_env(tmp_path, monkeypatch, src, (out, face))
    assert res["faces_repaired"] == 1
    assert res["g2"]["composite_outside_px"] == 0
    sw = next(c for c in calls if c[0] == "save-working")
    params = json.loads(sw[sw.index("--params") + 1])
    assert params["face_repair"] == "applied" and params["face"]["checkpoint"] == "ck"
    assert any(c[0] == "submit" for c in calls) == (res["status"] == "submitted")


def test_process_slug_composite_leak_fails_and_never_submits(tmp_path, monkeypatch):
    """An edit outside the reported face masks breaks outside-mask identity."""
    src = _texture()
    out = src.copy()
    out[100:110, 200:210] = 0  # changed, but NOT in the union
    union = np.zeros(src.shape[:2], dtype=bool)
    union[40:60, 40:60] = True
    face = {"face_repair": "applied", "accepted": 1, "union_mask": union}
    res, calls = _slug_env(tmp_path, monkeypatch, src, (out, face))
    assert res["g2"]["composite_outside_px"] > 0
    assert res["status"] == "gate-fail"
    assert not any(c[0] == "submit" for c in calls)


def test_face_pass_gpu_busy_degrades(tmp_path):
    def busy(*a, **k):
        raise fp.GpuBusy("GPU busy elsewhere")
    out, info = fp.face_pass("s", _face_frame(), tmp_path, _cfg(),
                             detect=lambda p: _face_det(), repair=busy,
                             ready=lambda cfg: "ck.safetensors")
    assert info["reason"] == "gpu_busy"


# ------------------------------------------- submit-time provenance (LEDGER 414 gap)
def test_save_working_params_record_mask_sha256_of_final_mask():
    """(a) sha256(np.packbits(output-scale bool mask)) - the field presort pins."""
    import hashlib
    _, info = fp.process_array(_banded(), target=SMALL)
    assert info["mask"].any()
    p = fp.save_working_params(info)
    want = hashlib.sha256(np.packbits(info["mask"]).tobytes()).hexdigest()
    assert p["deband"]["mask_sha256"] == want
    assert list(p["deband"])[-2:] == ["mask_sha256", "guard_zone"]  # appended at END


def test_save_working_params_mask_sha256_follows_band_guard_reverts():
    _, info = fp.process_array(_noisy_flat(seed=6), target=(160, 90))
    assert info["band_guard"]["reverted_px"] > 0
    import hashlib
    p = fp.save_working_params(info)
    assert p["deband"]["mask_sha256"] == hashlib.sha256(
        np.packbits(info["mask"]).tobytes()).hexdigest()


def test_save_working_params_record_guard_zone():
    """(b) the band-guard zone dilation the mask was guarded with."""
    _, info = fp.process_array(_banded(), target=SMALL)
    assert fp.save_working_params(info)["deband"]["guard_zone"] == fp.GUARD_ZONE == 2


def test_save_working_params_record_tool_version():
    """(c) git HEAD of the repo at run time + sha256 of lw_final_pass.py."""
    import hashlib
    fp.tool_version.cache_clear()
    _, info = fp.process_array(_banded(), target=SMALL)
    p = fp.save_working_params(info)
    assert list(p)[-2:] == ["tool_version", "face_masks"]  # appended at END
    tv = p["tool_version"]
    src = Path(fp.__file__).read_bytes()
    assert tv["file_sha256"] == hashlib.sha256(src).hexdigest()
    head = subprocess.run(["git", "-C", fp.ROOT, "rev-parse", "HEAD"],
                          capture_output=True, text=True)
    if head.returncode == 0:
        assert tv["git_sha"] == head.stdout.strip()
    json.dumps(p)


def test_tool_version_degrades_when_git_unavailable(monkeypatch):
    def boom(*a, **k):
        raise FileNotFoundError("git")
    fp.tool_version.cache_clear()
    monkeypatch.setattr(fp.subprocess, "run", boom)
    try:
        tv = fp.tool_version()
    finally:
        fp.tool_version.cache_clear()
    assert tv["git_sha"] is None
    assert len(tv["file_sha256"]) == 64


def test_save_working_params_without_mask_defaults():
    """Callers that pass no mask array keep working; the field defaults to None."""
    info = {"mask_px": 0, "mask_pct": 0.0, "band_guard": {},
            "resize": {"op": "none", "src": [1, 1], "dst": [1, 1]}}
    p = fp.save_working_params(info)
    assert p["deband"]["mask_sha256"] is None
    assert p["deband"]["guard_zone"] == fp.GUARD_ZONE


def test_process_slug_save_working_carries_provenance(tmp_path, monkeypatch):
    import hashlib
    src = _banded()
    res, calls = _slug_env(tmp_path, monkeypatch, src,
                           (src, {"face_repair": "skipped", "reason": "disabled"}))
    sw = next(c for c in calls if c[0] == "save-working")
    params = json.loads(sw[sw.index("--params") + 1])
    _, info = fp.process_array(src)  # _slug_env pins target=SMALL
    assert params["deband"]["mask_sha256"] == hashlib.sha256(
        np.packbits(info["mask"]).tobytes()).hexdigest()
    assert params["deband"]["guard_zone"] == fp.GUARD_ZONE
    assert len(params["tool_version"]["file_sha256"]) == 64


# ---------------------------------------------------------------- eye redraw
# docs/research/2026-12-07-eye-redraw.md: face_repair.eye_redraw switches the
# flagged-face edit from the FaceDetailer pass (keeps a broken eye's shape) to
# the eye-only crop inpaint; same gate, same degraded modes, OFF by default.
def test_face_config_eye_redraw_defaults_off():
    c = fp.load_face_config(Path("does-not-exist.json"))
    assert c["eye_redraw"] is False
    assert c["eye_denoise"] == fp.lw_comfy.EYE_DENOISE
    assert fp.load_face_config(fp.FACE_CONFIG)["eye_redraw"] is False


def test_face_pass_eye_redraw_mode_uses_the_eye_inpaint_not_facedetailer(tmp_path):
    fd_repair, fd_calls = _repair_writer(tmp_path, lambda px: px)
    eye_calls = []

    def eye_repair(crop_path, mask_path, work_dir, ckpt, *, seed, denoise):
        eye_calls.append((ckpt, seed, denoise))
        crop = np.asarray(Image.open(crop_path).convert("RGB")).copy()
        h = crop.shape[0]
        crop[h // 2 - 3:h // 2 + 3, :] = 30  # a crisp new lid line
        Path(work_dir).mkdir(parents=True, exist_ok=True)
        out = Path(work_dir) / "eye.png"
        Image.fromarray(crop).save(out)
        return out

    src = _face_frame(highlights=5)  # flagged
    out, info = fp.face_pass("s", src, tmp_path, _cfg(eye_redraw=True),
                             detect=lambda p: _face_det(), repair=fd_repair,
                             ready=lambda cfg: "ck.safetensors",
                             eye_repair=eye_repair)
    assert fd_calls == []
    assert eye_calls == [("ck.safetensors", fp.FACE_SEED, fp.lw_comfy.EYE_DENOISE)]
    assert info["mode"] == "eye" and info["face_repair"] == "applied"
    assert fg.outside_identity_px(src, out, info["union_mask"]) == 0


def test_face_pass_eye_redraw_comfy_error_degrades(tmp_path):
    def boom(*a, **k):
        raise fp.lw_comfy.ComfyError("status 'error'")
    out, info = fp.face_pass("s", _face_frame(highlights=5), tmp_path,
                             _cfg(eye_redraw=True), detect=lambda p: _face_det(),
                             ready=lambda cfg: "ck.safetensors", eye_repair=boom)
    assert info["face_repair"] == "skipped" and info["reason"] == "comfy_error"


# ------------------------------------- adversarial review nits 2026-12-07 (LEDGER 419)
def test_save_working_params_face_masks_appended_at_end_default_none():
    _, info = fp.process_array(_banded(), target=SMALL)
    p = fp.save_working_params(info)
    assert list(p)[-2:] == ["tool_version", "face_masks"]
    assert p["face_masks"] is None


def test_face_mask_record_round_trips_union_and_deband_xor():
    src = _banded()
    union = np.zeros(src.shape[:2], dtype=bool)
    union[60:100, 200:240] = True
    face_src = src.copy()
    face_src[union] = 30
    _, info = fp.process_array(face_src, target=SMALL)
    fm = fp.face_mask_record(src, union, info["mask"], SMALL)
    json.dumps(fm)
    assert fm["union_px"] == int(union.sum())
    got = fp.unpack_mask(fm["union_z"], fm["shape"])
    assert np.array_equal(got, union)
    assert fm["union_sha256"] == fp.mask_sha256(union)
    base = fp.process_array(src, target=SMALL)[1]["mask"]
    xor = fp.unpack_mask(fm["deband_xor_z"], fm["shape"])
    assert np.array_equal(base ^ xor, info["mask"])
    assert fm["deband_xor_px"] == int(xor.sum()) > 0


def test_face_mask_record_too_large_records_no_bits(monkeypatch):
    src = _banded()
    union = np.zeros(src.shape[:2], dtype=bool)
    union[::2, ::3] = True
    monkeypatch.setattr(fp, "FACE_MASK_RECORD_MAX", 64)
    fm = fp.face_mask_record(src, union, np.zeros_like(union), SMALL)
    assert fm["error"] == "too_large"
    assert fm["union_z"] is None and fm["deband_xor_z"] is None
    assert fm["union_sha256"] == fp.mask_sha256(union)


def test_process_slug_face_applied_records_face_masks(tmp_path, monkeypatch):
    """Finding 1: presort can only grade a face-repaired slug if the submit
    records the face union and how the deband mask differs from _finalinitial's."""
    src = _banded()
    out = src.copy()
    union = np.zeros(src.shape[:2], dtype=bool)
    union[60:100, 200:240] = True
    out[union] = 30
    face = {"face_repair": "applied", "accepted": 1, "union_mask": union}
    res, calls = _slug_env(tmp_path, monkeypatch, src, (out, face))
    sw = next(c for c in calls if c[0] == "save-working")
    params = json.loads(sw[sw.index("--params") + 1])
    fm = params["face_masks"]
    assert fm["union_sha256"] == fp.mask_sha256(union)
    assert np.array_equal(fp.unpack_mask(fm["union_z"], fm["shape"]), union)
    assert params["face"]["accepted"] == 1


def test_process_slug_face_not_applied_records_no_face_masks(tmp_path, monkeypatch):
    src = _banded()
    _res, calls = _slug_env(tmp_path, monkeypatch, src,
                            (src, {"face_repair": "skipped", "reason": "disabled"}))
    sw = next(c for c in calls if c[0] == "save-working")
    assert json.loads(sw[sw.index("--params") + 1])["face_masks"] is None


def test_face_pass_eye_redraw_with_no_target_returns_a_consistent_shape(tmp_path, monkeypatch):
    """Finding 2: a flagged face whose eye targets come back empty made
    redraw_eyes return 'none_flagged' without leak_px / union_mask, and
    _eye_redraw_pass raised KeyError."""
    src = _face_frame(highlights=5)
    monkeypatch.setattr(fg, "eye_targets", lambda ref8, det, *a, **k: (
        [], np.zeros(np.asarray(ref8).shape[:2], dtype=bool)))
    out, info = fp.face_pass("s", src, tmp_path, _cfg(eye_redraw=True),
                             detect=lambda p: _face_det(),
                             ready=lambda cfg: "ck.safetensors",
                             eye_repair=lambda *a, **k: 1 / 0)
    assert np.array_equal(out, src)
    assert info["face_repair"] == "none_flagged"
    assert info["leak_px"] == 0 and info["union_px"] == 0
    assert not info["union_mask"].any()


@pytest.mark.parametrize("body", ["[1, 2]", "\"on\"", "3", "null",
                                  "{\"face_repair\": [true]}",
                                  "{\"face_repair\": \"yes\"}"])
def test_face_config_non_object_fails_closed(tmp_path, body, capsys):
    """Finding 4: a top level (or face_repair section) that is not a JSON
    object raised AttributeError; it must fail closed: OFF + a clear error."""
    p = tmp_path / "final_pass.json"
    p.write_text(body, encoding="ascii")
    c = fp.load_face_config(p)
    assert c["enabled"] is False
    assert "JSON object" in c["config_error"]
    assert "JSON object" in capsys.readouterr().err
    out, info = fp.face_pass("s", _face_frame(), tmp_path, c)
    assert info == {"face_repair": "skipped", "reason": "config_error"}


def test_face_config_valid_object_has_no_config_error(tmp_path):
    p = tmp_path / "final_pass.json"
    p.write_text("{\"face_repair\": {\"enabled\": false}}", encoding="ascii")
    assert "config_error" not in fp.load_face_config(p)