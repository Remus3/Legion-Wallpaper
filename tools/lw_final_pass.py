"""Stage 3 final pass: optional gated face repair + deband + exact 2560x1440 conform.

Ruling: adjudicate-finalpass 2026-11-29, decision B. ComfyUI and an
illustration inpaint checkpoint are absent (no ADR names one), so the
face/eye repair step is SKIPPED and recorded as such per slug
(`face_repair: "skipped"` in the save-working params). The face pass comes
later as a re-run from _finalinitial (`lw_pipeline.py reopen <slug> --to
final`), never from _finaldone - see the FACE-BRINGUP roadmap item.

FACE-GATING 2026-12-07 (ADR-014, Proposed): step 0 below, masked face repair
(ComfyUI FaceDetailer, lw_comfy) behind config/final_pass.json
face_repair.enabled, which ships FALSE until the operator ratifies ADR-014.
It runs only on faces the eye checks flag (lw_face_guard.eye_check), each
face edit is guarded (iris hue / skin tone / face sharpness) and reverted on
failure, and the result is the input outside the accepted face masks. Absent
ComfyUI / checkpoint / any ComfyUI error -> face_repair=skipped (degraded),
never a crash. Never CodeFormer/GFPGAN.

Per image (RESTORATION_PLAN 2.3, final-pass.md 2-3):
  1. Deband in 16-bit math: masked smoothing of low-gradient regions only,
     where the AUDIT_GATES 3.3 band-edge detector (the same definition
     lw_g1_gate.banding_delta measures) finds plateau boundaries.
  2. Conform: exactly 2560x1440. Larger -> ONE Lanczos downscale (float, per
     channel - the sanctioned second resample of the lineage). Smaller or off
     16:9 -> rejected back with a note, never stretched.
  3. Export 16->8 bit with a blue-noise dither inside the deband mask only;
     outside it the pixels are the exact rounding of the input. PNG, RGB,
     8-bit, no ancillary chunks (sRGB by convention, metadata scrubbed). An
     input in another colour space is converted first (lw_color.to_srgb).
Gates: G1 (FR drift vs _finalinitial at common scale, laplacian ratio, halo,
banding delta <= 0 hard) and G2 (outside-deband-mask identity). PASS/FLAG
submit to _finalneedauth; FAIL is listed and not submitted. This tool never
approves anything - the operator does.

CI constraint: PIL + numpy + stdlib at import. pyiqa/torch run in
.venv-metrics through lw_first_pass.run_fr_metrics (subprocess).
"""
from __future__ import annotations

import argparse
import base64
import functools
import hashlib
import json
import os
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lw_color  # noqa: E402
import lw_comfy  # noqa: E402
import lw_face_guard  # noqa: E402
import lw_paths  # noqa: E402  (sibling tool, not a package)
from lw_clean_pass import (  # noqa: E402
    MAD_MAX,
    OUTSIDE_SSIM_MIN,
    _box_mean,
    masked_identity,
    outside_max_abs,
)
from lw_first_pass import ASPECT_TOL, TARGET  # noqa: E402
from lw_g1_gate import (  # noqa: E402
    DEFAULT_G1_THRESHOLDS,
    GpuBusy,
    _local_variance,
    _to_gray,
    _window_reduce,
    banding_delta,
    laplacian_ratio,
    overshoot_halo,
    verdict,
)

# --------------------------------------------------------------------------
# Paths + constants
# --------------------------------------------------------------------------
ROOT = str(lw_paths.repo_root())
TOOLS = ROOT + r"\tools"
FINAL_SCRATCH = ROOT + r"\images\5.Final Scratch"
SYS_PY = lw_paths.system_python()
PIPELINE = TOOLS + r"\lw_pipeline.py"
TOOL_NAME = "lw_final_pass"
SUBMIT_ACTOR = "tool:lw_final_pass"
RULING = "adjudicate-finalpass 2026-11-29"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

SMOOTH_VAR_THRESH = 4.0  # == lw_g1_gate.banding_delta's smooth-region floor
DEBAND_RADIUS = 8        # smoothing / low-gradient window radius (px)
RANGE_MAX = 3            # max per-channel level span in the window to qualify
NOISE_TILE = 64          # blue-noise tile edge (px)
NOISE_SEED = 20261129    # fixed: identical input -> identical output
HIGHPASS_ITERS = 32      # see blue_noise_tile
FINAL_LAP_FLOOR = 0.95   # see g1_verdict
DITHER = "blue-noise-highpass-rank"
GUARD_ZONE = 2           # px: reach of one pixel change on the band-edge map
# chars of encoded face masks in save-working params (they travel on the
# lw_pipeline command line, < 32767 chars on Windows); past it no bits are
# recorded and lw_presort reads the slug needs-eye
FACE_MASK_RECORD_MAX = 16000


FACE_CONFIG = Path(ROOT) / "config" / "final_pass.json"
FACE_SEED = 20261207     # bench seed; recorded in params per edit
FACE_DEFAULTS = {
    "enabled": False,    # ADR-014 Proposed: OFF until operator ratification
    "checkpoint": "Illustrious-XL-v2.0.safetensors",
    "fallback": "animagine-xl-4.0-opt.safetensors",
    "denoise": lw_comfy.DEFAULT_DENOISE,
    "seed": FACE_SEED,
    "flag_slugs": {},    # slug -> [eye flag reasons] from operator / vision
    # eye-only redraw instead of the FaceDetailer pass on flagged faces
    # (docs/research/2026-12-07-eye-redraw.md); OFF until ratified
    "eye_redraw": False,
    "eye_denoise": lw_comfy.EYE_DENOISE,
}


class ConformReject(ValueError):
    """The input cannot be conformed without stretching (smaller / off 16:9)."""


# --------------------------------------------------------------------------
# Conform plan
# --------------------------------------------------------------------------
def conform_plan(w, h, target=TARGET):
    """{op: none|lanczos-down|reject, src, dst[, reason]} for a w x h input."""
    tw, th = target
    plan = {"op": "none", "src": [int(w), int(h)], "dst": [int(tw), int(th)]}
    if w < tw or h < th:
        plan.update(op="reject", reason=(
            f"input {w}x{h} smaller than {tw}x{th}: first pass under-delivered, "
            "never upscale here"))
        return plan
    if abs((w / h) / (tw / th) - 1.0) > ASPECT_TOL:
        plan.update(op="reject", reason=(
            f"input aspect {w}x{h} off {tw}x{th} by more than {ASPECT_TOL:g}"))
        return plan
    if (w, h) != (tw, th):
        plan["op"] = "lanczos-down"
    return plan


# --------------------------------------------------------------------------
# Band edges (AUDIT_GATES 3.3, same definition as lw_g1_gate.banding_delta)
# --------------------------------------------------------------------------
def _axis_band_edges(a, axis):
    d = np.abs(np.diff(a, axis=axis, append=np.take(a, [-1], axis=axis)))
    is_step = d > 1e-9
    prev_flat = np.roll(d, 1, axis=axis) <= 1e-9
    next_flat = np.roll(d, -1, axis=axis) <= 1e-9
    return is_step & prev_flat & next_flat


def band_edge_map(gray):
    """(band_edges, smooth) boolean maps for a 2D luma array.

    edges.sum() / smooth.sum() equals the per-image density that
    lw_g1_gate.banding_delta differences (pinned by a test).
    """
    a = np.asarray(gray, dtype=np.float64)
    smooth = _local_variance(a, radius=1) < SMOOTH_VAR_THRESH
    smooth_near = _window_reduce(smooth.astype(np.float64), 1, "max") > 0.5
    edges = (_axis_band_edges(a, 1) | _axis_band_edges(a, 0)) & smooth_near
    return edges, smooth


def _sep_reduce(a, radius, op):
    """Separable (2r+1)^2 window max/min, edge padded."""
    from numpy.lib.stride_tricks import sliding_window_view as swv
    p = np.pad(np.asarray(a, dtype=np.float64), radius, mode="edge")
    fn = np.max if op == "max" else np.min
    p = fn(swv(p, 2 * radius + 1, axis=1), axis=-1)
    return fn(swv(p, 2 * radius + 1, axis=0), axis=-1)


def deband_mask(rgb8, radius=DEBAND_RADIUS, range_max=RANGE_MAX):
    """Pixels to smooth: low-gradient (every channel spans <= range_max levels
    over the (2r+1)^2 window) AND within `radius` of a detected band edge."""
    a = np.asarray(rgb8, dtype=np.float64)
    span = np.zeros(a.shape[:2])
    for c in range(3):
        ch = a[..., c]
        span = np.maximum(span, _sep_reduce(ch, radius, "max")
                          - _sep_reduce(ch, radius, "min"))
    low = span <= range_max
    edges, _ = band_edge_map(_to_gray(a))
    near = _sep_reduce((edges & low).astype(np.float64), radius, "max") > 0.5
    return low & near


# --------------------------------------------------------------------------
# Blue noise + 16-bit deband + export
# --------------------------------------------------------------------------
def blue_noise_tile(size=NOISE_TILE, seed=NOISE_SEED):
    """Deterministic high-pass noise tile, rank-mapped to uniform [-0.5, 0.5).

    White noise minus its 3x3 box mean, HIGHPASS_ITERS times: energy moves to
    high spatial frequencies (neighbours anti-correlate), the blue-noise
    property a dither needs so it does not read as grain. Toroidal so the tile
    repeats seamlessly. Why 32 passes (measured 2026-11-29 on the posterized
    test ramp): band_delta after deband was +0.036 at 2 passes, +0.013 at 8,
    -0.0045 at 16, -0.0205 at 32. A low-passed dither leaves flat-step-flat
    runs that AUDIT_GATES 3.3 counts as band edges (the gate is delta <= 0);
    pushing the energy toward Nyquist removes them. 64 passes converge on an
    ordered checkerboard (-0.026), which is no longer noise.
    """
    rng = np.random.default_rng(seed)
    n = rng.standard_normal((size, size))
    for _ in range(HIGHPASS_ITERS):
        m = sum(np.roll(np.roll(n, dy, 0), dx, 1)
                for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9.0
        n = n - m
    ranks = np.argsort(np.argsort(n.ravel())).reshape(n.shape)
    return (ranks + 0.5) / n.size - 0.5


def _feather(mask, radius):
    """Blend weight in [0,1]: mask * box-mean(mask). Exactly 0 outside mask."""
    m = mask.astype(np.float64)
    return m * _box_mean(m, 2 * max(1, radius // 2) + 1)


def deband16(rgb8, mask, radius=DEBAND_RADIUS):
    """16-bit (x257) float image with masked smoothing applied."""
    v16 = np.asarray(rgb8, dtype=np.float64) * 257.0
    if not mask.any():
        return v16
    w = _feather(mask, radius)
    out = v16.copy()
    # Two box passes of radius r//2: support == radius, the SAME window
    # deband_mask measured as spanning <= RANGE_MAX levels, so a smoothed
    # value is an average of in-window pixels and moves at most RANGE_MAX.
    # (Pilot 2026-11-29: two passes of the full radius reached 2r and pulled
    # a bright stripe 9-16 px away into 109-cleanup - inside_max_abs 8.)
    win = 2 * (radius // 2) + 1
    for c in range(3):
        sm = _box_mean(_box_mean(v16[..., c], win), win)  # ~gaussian
        out[..., c] = v16[..., c] + w * (sm - v16[..., c])
    return out


def lanczos16(arr16, size):
    """ONE float Lanczos resample per channel to `size` (w, h)."""
    chans = []
    for c in range(arr16.shape[2]):
        im = Image.fromarray(arr16[..., c].astype(np.float32), mode="F")
        chans.append(np.asarray(im.resize(size, Image.Resampling.LANCZOS),
                                dtype=np.float64))
    return np.stack(chans, axis=2)


def quantize(arr16, dither_mask):
    """16 -> 8 bit. Blue-noise dither inside dither_mask, plain round outside."""
    x = arr16 / 257.0
    plain = np.floor(x + 0.5)
    if dither_mask is not None and dither_mask.any():
        tile = blue_noise_tile()
        h, w = x.shape[:2]
        reps = (-(-h // tile.shape[0]), -(-w // tile.shape[1]))
        noise = np.tile(tile, reps)[:h, :w][..., None]
        dith = np.floor(x + 0.5 + noise)
        plain = np.where(dither_mask[..., None], dith, plain)
    return np.clip(plain, 0, 255).astype(np.uint8)


def _resize_mask(mask, size, scale):
    """Deband mask at output scale, dilated past the Lanczos support so every
    output pixel that saw a smoothed input pixel is inside it."""
    m = np.asarray(Image.fromarray(mask.astype(np.uint8) * 255).resize(
        size, Image.Resampling.NEAREST)) > 0
    return _sep_reduce(m.astype(np.float64), 3 + int(np.ceil(1.0 / scale)),
                       "max") > 0.5


def process_array(rgb8, target=TARGET):
    """Deband + conform one RGB uint8 array. Returns (out8, info).

    info: mask (output-scale bool), mask_px, mask_pct, resize plan,
    reference (the conform of the input WITHOUT deband - the G2 baseline).
    Raises ConformReject for an input that cannot be conformed.
    """
    a = np.asarray(rgb8)
    if a.ndim != 3 or a.shape[2] != 3 or a.dtype != np.uint8:
        raise ValueError(f"expected HxWx3 uint8, got {a.shape} {a.dtype}")
    h, w = a.shape[:2]
    plan = conform_plan(w, h, target)
    if plan["op"] == "reject":
        raise ConformReject(plan["reason"])
    mask = deband_mask(a)
    deb = deband16(a, mask)
    if plan["op"] == "lanczos-down":
        size = tuple(target)
        deb = lanczos16(deb, size)
        ref16 = (lanczos16(a.astype(np.float64) * 257.0, size)
                 if mask.any() else deb)
        out_mask = (_resize_mask(mask, size, target[0] / w) if mask.any()
                    else np.zeros((target[1], target[0]), dtype=bool))
    else:
        ref16 = a.astype(np.float64) * 257.0
        out_mask = mask
    out8 = quantize(deb, out_mask)
    ref8 = quantize(ref16, None)
    out8, out_mask, guard = band_guard(ref8, out8, out_mask)
    info = {"mask": out_mask, "mask_px": int(out_mask.sum()),
            "mask_pct": round(100.0 * float(out_mask.mean()), 4),
            "resize": plan, "reference": ref8, "band_guard": guard}
    return out8, info


# --------------------------------------------------------------------------
# Band guard: deband regions that would add banding fall back to the input
# --------------------------------------------------------------------------
def label_regions(mask):
    """8-connected component labels of a bool mask -> (int32 labels, n).

    Row-run union-find (numpy + stdlib only, no scipy): runs per row, a run
    joins every run of the previous row it touches, diagonals included.
    """
    m = np.asarray(mask, dtype=bool)
    h = m.shape[0]
    parent = []

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    rows, prev = [], []
    for y in range(h):
        row = m[y]
        if not row.any():
            rows.append([])
            prev = []
            continue
        d = np.diff(np.concatenate(([0], row.view(np.int8), [0])))
        starts = np.nonzero(d == 1)[0]
        ends = np.nonzero(d == -1)[0]  # exclusive
        cur = []
        j = 0
        for x0, x1 in zip(starts.tolist(), ends.tolist(), strict=True):
            rid = len(parent)
            parent.append(rid)
            while j < len(prev) and prev[j][1] < x0:  # ends before x0 - 1
                j += 1
            k = j
            while k < len(prev) and prev[k][0] <= x1:  # starts by x1 (8-conn)
                a, b = find(rid), find(prev[k][2])
                if a != b:
                    parent[max(a, b)] = min(a, b)
                k += 1
            cur.append((x0, x1, rid))
        rows.append(cur)
        prev = cur
    labels = np.zeros(m.shape, dtype=np.int32)
    roots = {}
    for y, cur in enumerate(rows):
        for x0, x1, rid in cur:
            r = find(rid)
            labels[y, x0:x1] = roots.setdefault(r, len(roots) + 1)
    return labels, len(roots)


def band_guard(ref8, out8, mask, zone=GUARD_ZONE):
    """Fall back to the input pixels wherever the deband + dither would add
    banding (G1 band_delta > 0, AUDIT_GATES 3.3). Returns (out8, mask, guard).

    281-cleanup (LEDGER 398): a 26 px mask in dark 1-level noise; the dither
    made 3 new flat-step-flat runs and removed none -> band_delta +1.99e-06.
    A pixel change moves the band-edge / smooth maps only within `zone` px
    (axis neighbours + 3x3 variance + 3x3 smooth dilation), so the 8-connected
    components of the mask dilated by `zone` change disjoint parts of both
    maps: each region's edge / smooth deltas are additive. A region is kept
    only when its own contribution does not raise the density above the
    reference's (dE * S_ref <= E_ref * dS); the kept sum then cannot either.
    Reverted regions take the reference (input) pixels and leave the mask.
    A final image-level check (np.roll wraps at the borders) falls back to
    the reference outright if band_delta is still > 0.
    """
    guard = {"regions": 0, "reverted_regions": 0, "reverted_px": 0,
             "global_fallback": False}
    if not mask.any():
        return out8, mask, guard
    zones = _sep_reduce(mask.astype(np.float64), zone, "max") > 0.5
    labels, n = label_regions(zones)
    guard["regions"] = n
    eo, so = band_edge_map(_to_gray(out8))
    er, sr = band_edge_map(_to_gray(ref8))
    e_ref, s_ref = int(er.sum()), int(sr.sum())
    lab = labels.ravel()

    def per_region(b):
        return np.bincount(lab[b.ravel()], minlength=n + 1).astype(np.int64)

    d_e = per_region(eo) - per_region(er)
    d_s = per_region(so) - per_region(sr)
    bad = d_e * s_ref > e_ref * d_s
    bad[0] = False
    out8, mask = out8.copy(), mask.copy()
    if bad.any():
        revert = bad[labels]
        out8[revert] = ref8[revert]
        guard["reverted_px"] = int((mask & revert).sum())
        mask[revert] = False
        guard["reverted_regions"] = int(bad.sum())
    if banding_delta(ref8, out8) > 0:
        guard["reverted_px"] += int(mask.sum())
        guard["reverted_regions"] = n
        guard["global_fallback"] = True
        out8, mask = ref8.copy(), np.zeros_like(mask)
    return out8, mask, guard


# --------------------------------------------------------------------------
# PNG write + verify
# --------------------------------------------------------------------------
def write_png(path, rgb8):
    """Atomic PNG write: RGB, 8-bit, no ancillary metadata chunks."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    Image.fromarray(np.asarray(rgb8, dtype=np.uint8), mode="RGB").save(
        tmp, format="PNG", optimize=False)
    tmp.replace(path)
    return path


_CRITICAL = {b"IHDR", b"PLTE", b"IDAT", b"IEND"}


def verify_png(path, target=TARGET):
    """Re-read a file's PNG header: size, bit depth, colour type, chunks."""
    rep = {"ok": False, "path": str(path)}
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        rep["error"] = "not a PNG"
        return rep
    pos, chunks = 8, []
    while pos + 8 <= len(data):
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        if ctype == b"IHDR":
            w, h, depth, ctyp = struct.unpack(">IIBB", data[pos + 8:pos + 18])
            rep.update(size=[w, h], bit_depth=depth, color_type=ctyp)
        chunks.append(ctype)
        pos += 12 + length
        if ctype == b"IEND":
            break
    rep["ancillary"] = sorted({c.decode("ascii", "replace") for c in chunks
                               if c not in _CRITICAL})
    rep["ok"] = (rep.get("size") == list(target) and rep.get("bit_depth") == 8
                 and rep.get("color_type") == 2 and chunks[-1:] == [b"IEND"])
    return rep


# --------------------------------------------------------------------------
# Params + gates
# --------------------------------------------------------------------------
def save_working_params(info, face=None, face_masks=None):
    face_state = face["face_repair"] if face else "skipped"
    reason = face.get("reason") if face else "comfyui_absent"
    params = {
        "face_repair": face_state, "reason": reason, "ruling": RULING,
        "deband": {"radius": DEBAND_RADIUS, "range_max": RANGE_MAX,
                   "smooth_var_thresh": SMOOTH_VAR_THRESH, "math": "16-bit",
                   "dither": DITHER, "noise_seed": NOISE_SEED,
                   "highpass_iters": HIGHPASS_ITERS,
                   "mask_px": info["mask_px"], "mask_pct": info["mask_pct"],
                   "band_guard": dict(info.get("band_guard") or {}),
                   "mask_sha256": (mask_sha256(info["mask"])
                                   if info.get("mask") is not None else None),
                   "guard_zone": GUARD_ZONE},
        "resize": {k: info["resize"][k] for k in ("op", "src", "dst")},
        "format": "png rgb 8-bit, no ancillary chunks",
    }
    if face:
        params["face"] = _face_public(face)
    params["tool_version"] = tool_version()
    params["face_masks"] = face_masks  # appended at END (LEDGER 419)
    return params


def mask_sha256(mask):
    """sha256 of np.packbits(output-scale bool mask): the submit-time pin
    lw_presort checks (LEDGER 414 field gap)."""
    packed = np.packbits(np.asarray(mask, dtype=bool))
    return hashlib.sha256(packed.tobytes()).hexdigest()


def pack_mask(mask):
    """ASCII encoding of a bool mask: base64(zlib(np.packbits(mask)))."""
    packed = np.packbits(np.asarray(mask, dtype=bool)).tobytes()
    return base64.b64encode(zlib.compress(packed, 9)).decode("ascii")


def unpack_mask(text, shape):
    """Inverse of pack_mask for an [h, w] mask."""
    h, w = (int(v) for v in shape)
    bits = np.unpackbits(np.frombuffer(
        zlib.decompress(base64.b64decode(text)), dtype=np.uint8))
    if bits.size < h * w:
        raise ValueError(f"packed mask holds {bits.size} bits, need {h * w}")
    return bits[:h * w].reshape(h, w).astype(bool)


def face_mask_record(src, union, mask, target=None):
    """What lw_presort needs to grade a face-repaired submission (LEDGER 419).

    With face repair applied the deband runs on the face-repaired frame, which
    presort cannot rebuild from _finalinitial. Recorded: the accepted face
    union (excluded from the outside-mask check, as process_slug's composite
    check does) and the deband mask as an XOR against the mask process_array
    derives from _finalinitial itself, so presort re-derives that basis and
    restores the exact submitted mask (pinned by deband.mask_sha256). Both
    are localised around the faces, so they pack small; past
    FACE_MASK_RECORD_MAX chars no bits are recorded (error: too_large).
    """
    union = np.asarray(union, dtype=bool)
    mask = np.asarray(mask, dtype=bool)
    base = (process_array(src) if target is None
            else process_array(src, target))[1]["mask"]
    if base.shape != mask.shape or union.shape != mask.shape:
        raise ValueError(f"mask shapes {union.shape} / {mask.shape} / {base.shape}")
    xor = base ^ mask
    rec = {"shape": [int(mask.shape[0]), int(mask.shape[1])],
           "union_px": int(union.sum()), "union_sha256": mask_sha256(union),
           "union_z": pack_mask(union),
           "deband_basis": "process_array(_finalinitial)",
           "deband_xor_px": int(xor.sum()), "deband_xor_z": pack_mask(xor)}
    if len(rec["union_z"]) + len(rec["deband_xor_z"]) > FACE_MASK_RECORD_MAX:
        rec.update(union_z=None, deband_xor_z=None, error="too_large")
    return rec


@functools.lru_cache(maxsize=1)
def tool_version():
    """The tool identity at run time: the repo's git HEAD (None when git is
    unavailable) + sha256 of this file's bytes (catches uncommitted edits)."""
    file_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    try:
        proc = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"],
                              capture_output=True, text=True, timeout=30,
                              creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
        head = proc.stdout.strip() if proc.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        head = ""
    return {"git_sha": head or None, "file_sha256": file_sha}


def _face_public(face):
    """JSON-safe face info (drops the union mask array)."""
    return {k: v for k, v in face.items() if k != "union_mask"}


# --------------------------------------------------------------------------
# Face pass (FACE-GATING; ADR-014 Proposed)
# --------------------------------------------------------------------------
def load_face_config(path=None):
    """FACE_DEFAULTS overlaid with config face_repair keys; absent -> OFF.

    A top level or face_repair section that is not a JSON object fails
    closed: face repair OFF, cfg['config_error'] says why (also on stderr).
    """
    cfg = dict(FACE_DEFAULTS)
    path = Path(path) if path is not None else FACE_CONFIG
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return cfg
    section = data.get("face_repair") if isinstance(data, dict) else None
    if not isinstance(data, dict) or not isinstance(section, (dict, type(None))):
        where = "top level" if not isinstance(data, dict) else "face_repair"
        bad = type(data if where == "top level" else section).__name__
        cfg["config_error"] = (f"{path.name}: {where} is {bad}, not a JSON object; "
                               "face repair OFF")
        print(f"face config: {cfg['config_error']}", file=sys.stderr)
        cfg["enabled"] = False
        return cfg
    cfg.update(section or {})
    cfg["enabled"] = cfg.get("enabled") is True
    return cfg


def _face_ready(cfg):
    """Checkpoint name ComfyUI can load (primary, else fallback), or None."""
    return lw_comfy.resolve_checkpoint(
        [cfg["checkpoint"], cfg["fallback"]], lw_comfy.comfy_dir(),
        [Path(ROOT) / "tools" / "models"])


def _detect_faces(image_path):
    """lw_face_detect.py under the ComfyUI venv (ultralytics), no window."""
    root = lw_comfy.comfy_dir()
    proc = subprocess.run(
        [str(root / "venv" / "Scripts" / "python.exe"),
         str(Path(TOOLS) / "lw_face_detect.py"), str(image_path),
         str(root / "models" / "ultralytics")],
        capture_output=True, text=True, creationflags=NO_WINDOW,
        stdin=subprocess.DEVNULL, timeout=900)
    if proc.returncode != 0:
        raise RuntimeError(f"face detect rc={proc.returncode}: "
                           f"{(proc.stderr or '')[-300:]}")
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _repair(src_path, work_dir, ckpt, seed, denoise):
    return lw_comfy.repair_faces(src_path, work_dir, ckpt, seed=seed,
                                 denoise=denoise)


def face_pass(slug, src, work_dir, cfg, detect=None, repair=None, ready=None,
              eye_repair=None):
    """Gated, guarded face repair on one RGB uint8 frame -> (out8, info).

    Never raises for a missing or failing ComfyUI: every such path returns
    the input with face_repair=skipped and a reason (raw errors go to stderr
    and info['error_log'], never into the reason).
    """
    if not cfg.get("enabled"):
        return src, {"face_repair": "skipped", "reason": (
            "config_error" if cfg.get("config_error") else "disabled")}
    if ready is None:
        if not lw_comfy.installed():
            return src, {"face_repair": "skipped", "reason": "comfyui_absent"}
        ready = _face_ready
    ckpt = ready(cfg)
    if not ckpt:
        return src, {"face_repair": "skipped", "reason": "checkpoint_absent"}
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    src_path = write_png(work_dir / f"{slug}_face_src.png", src)
    try:
        det = (detect or _detect_faces)(src_path)
    except Exception as exc:  # noqa: BLE001 - degraded mode, logged
        print(f"face detect failed: {exc}", file=sys.stderr)
        return src, {"face_repair": "skipped", "reason": "detect_failed",
                     "error_log": str(exc)[:300]}
    extra = list((cfg.get("flag_slugs") or {}).get(slug) or [])
    checks = [lw_face_guard.eye_check(src, f, det.get("eyes", []), extra)
              for f in det.get("faces", [])]
    base = {"checkpoint": ckpt, "seed": int(cfg["seed"]),
            "denoise": float(cfg["denoise"]), "external_flags": extra}
    if not any(c["flagged"] for c in checks):
        return src, {"face_repair": "none_flagged", **base, "accepted": 0,
                     "faces": checks}
    if cfg.get("eye_redraw") is True:
        return _eye_redraw_pass(src, det, work_dir, ckpt, cfg, base, extra,
                                eye_repair)
    try:
        img_p, mask_p = (repair or _repair)(src_path, work_dir, ckpt,
                                            seed=base["seed"],
                                            denoise=base["denoise"])
        with Image.open(img_p) as im:
            edited = np.asarray(im.convert("RGB"))
        with Image.open(mask_p) as im:
            mask = np.asarray(im.convert("L"))
    except GpuBusy as exc:
        print(f"face repair: {exc}", file=sys.stderr)
        return src, {"face_repair": "skipped", "reason": "gpu_busy",
                     "error_log": str(exc)[:300]}
    except (lw_comfy.ComfyError, TimeoutError, OSError, ValueError) as exc:
        print(f"face repair failed: {exc}", file=sys.stderr)
        return src, {"face_repair": "skipped", "reason": "comfy_error",
                     "error_log": str(exc)[:300]}
    if edited.shape != src.shape or mask.shape != src.shape[:2]:
        return src, {"face_repair": "skipped", "reason": "comfy_shape"}
    out, rep = lw_face_guard.face_stage(src, edited, mask, det,
                                        extra_flags=extra)
    return out, {"face_repair": "applied" if rep["accepted"] else "all_reverted",
                 **base, "accepted": rep["accepted"], "faces": rep["faces"],
                 "leak_px": rep["leak_px"], "union_px": rep["union_px"],
                 "union_mask": rep["union_mask"]}


def _eye_redraw_pass(src, det, work_dir, ckpt, cfg, base, extra, eye_repair):
    """face_repair.eye_redraw: eye-only crop inpaint on the flagged faces
    (lw_face_guard.redraw_eyes), same degraded modes as the face pass."""
    base = {**base, "mode": "eye", "denoise": float(cfg["eye_denoise"])}
    try:
        out, rep = lw_face_guard.redraw_eyes(
            src, det, Path(work_dir) / "eyes", ckpt, seed=base["seed"],
            denoise=base["denoise"], extra_flags=extra, repair=eye_repair)
    except GpuBusy as exc:
        print(f"eye redraw: {exc}", file=sys.stderr)
        return src, {"face_repair": "skipped", "reason": "gpu_busy",
                     "error_log": str(exc)[:300]}
    except (lw_comfy.ComfyError, TimeoutError, OSError, ValueError) as exc:
        print(f"eye redraw failed: {exc}", file=sys.stderr)
        return src, {"face_repair": "skipped", "reason": "comfy_error",
                     "error_log": str(exc)[:300]}
    state = ("none_flagged" if rep.get("eye_redraw") == "none_flagged"
             else "applied" if rep["accepted"] else "all_reverted")
    return out, {"face_repair": state,
                 **base, "accepted": rep["accepted"], "faces": rep["faces"],
                 "leak_px": rep["leak_px"], "union_px": rep["union_px"],
                 "union_mask": rep["union_mask"]}


def g1_verdict(metrics):
    """G1 for the final pass.

    DEFAULT_G1_THRESHOLDS with two final-pass changes:
    - lap_ratio floor FINAL_LAP_FLOOR (0.95), not 1.0. The 1.0 floor guards an
      UPSCALE against softness; this stage has no upscale (ADR-006 analogue),
      and a masked smoothing of flat regions moves the global laplacian by a
      hair either way. 0.95 still fails real detail loss.
    - band_delta > 0 is a hard FAIL (final-pass.md 4: banding delta <= 0).
      Valid here: both frames are at the SAME scale, so the downscale smear
      that blinded the first-pass band_delta (LEDGER 244) is absent.
    """
    th = dict(DEFAULT_G1_THRESHOLDS)
    th["lap_ratio"] = {"fail": FINAL_LAP_FLOOR}
    gated = {k: v for k, v in metrics.items() if k != "band_delta"}
    v = verdict(gated, th)
    bd = metrics.get("band_delta")
    if isinstance(bd, (int, float)) and bd > 0:
        v = {"verdict": "FAIL",
             "reasons": v["reasons"] + [f"band_delta {bd:g} > 0 (added banding)"]}
    return v


def g2_verdict(reference8, out8, mask):
    """Composite outside-mask identity: max |diff| == 0, SSIM >= 0.995,
    MAD <= 1 level (lw_clean_pass constants), plus an inside-change bound."""
    ssim_o, mad_o = masked_identity(reference8, out8, mask)
    max_o = outside_max_abs(reference8, out8, mask)
    d = np.abs(np.asarray(reference8, dtype=np.int16)
               - np.asarray(out8, dtype=np.int16))
    max_i = float(d.max(axis=2)[mask].max()) if mask.any() else 0.0
    reasons = []
    if max_o > 0:
        reasons.append(f"outside_max_abs {max_o:g} > 0")
    if ssim_o < OUTSIDE_SSIM_MIN:
        reasons.append(f"outside_ssim {ssim_o:.5f} < {OUTSIDE_SSIM_MIN}")
    if mad_o > MAD_MAX:
        reasons.append(f"outside_mad {mad_o:.4f} > {MAD_MAX}")
    if max_i > RANGE_MAX + 1:
        reasons.append(f"inside_max_abs {max_i:g} > {RANGE_MAX + 1}")
    return {"verdict": "FAIL" if reasons else "PASS", "reasons": reasons,
            "outside_ssim": round(ssim_o, 6), "outside_mad": round(mad_o, 6),
            "outside_max_abs": max_o, "inside_max_abs": max_i}


def numpy_g1_metrics(ref8, out8):
    """Same-scale numpy G1 arms (no resample: both are 2560x1440)."""
    return {"lap_ratio": laplacian_ratio(ref8, out8),
            "halo_pct": overshoot_halo(ref8, out8)["halo_pct"],
            "band_delta": banding_delta(ref8, out8)}


# --------------------------------------------------------------------------
# Pipeline (single writer) helpers
# --------------------------------------------------------------------------
def _pipeline(*args):
    """lw_pipeline.py under system python, CREATE_NO_WINDOW."""
    return subprocess.run([SYS_PY, PIPELINE, *args], capture_output=True,
                          text=True, creationflags=NO_WINDOW)


def _pipe_ok(*args):
    proc = _pipeline(*args)
    if proc.returncode != 0:
        raise RuntimeError(f"{args[0]} rc={proc.returncode}: "
                           f"{(proc.stderr or proc.stdout)[-400:].strip()}")
    return proc.stdout.strip()


def start_stage(slug):
    """Dry run first; execute only when the dry run is clean."""
    _pipe_ok("start-stage", slug, "--dry-run")
    return _pipe_ok("start-stage", slug)


def annotate(slug, audit, work_dir):
    p = Path(work_dir) / f"{slug}_final_audit.json"
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(audit, indent=2), encoding="ascii")
    tmp.replace(p)
    return _pipe_ok("annotate", slug, "--metrics", "@" + str(p),
                    "--tool", TOOL_NAME)


def _fr_metrics(out_path, ref_path):
    """MS-SSIM / LPIPS via .venv-metrics (lw_first_pass.run_fr_metrics)."""
    import lw_first_pass
    fr = lw_first_pass.remap_fr(lw_first_pass.run_fr_metrics(
        str(out_path), str(ref_path)))
    return fr


# --------------------------------------------------------------------------
# Per-slug driver
# --------------------------------------------------------------------------
def _scratch(slug):
    return Path(FINAL_SCRATCH) / slug


def slug_state(slug):
    d = _scratch(slug)
    if not d.is_dir():
        return "absent"
    if (d / f"{slug}_finalneedauth.png").exists():
        return "needauth"
    if (d / f"{slug}_finalinitial.png").exists():
        return "editing"
    return "absent"


def process_slug(slug, work_dir, fr_metrics=None, face_cfg=None):
    """Tool + save-working + G1/G2 + annotate + submit for one slug already in
    5.Final Scratch. Returns a result dict; never approves."""
    work_dir = Path(work_dir)
    state = slug_state(slug)
    if state == "needauth":
        return {"slug": slug, "status": "skipped", "reason": "already submitted"}
    if state != "editing":
        return {"slug": slug, "status": "error",
                "reason": "no _finalinitial in 5.Final Scratch"}
    work_dir.mkdir(parents=True, exist_ok=True)
    init = _scratch(slug) / f"{slug}_finalinitial.png"
    with Image.open(init) as im:
        try:
            srgb, color = lw_color.to_srgb(im)
        except lw_color.ColorProfileError as exc:
            return {"slug": slug, "status": "rejected",
                    "reason": f"_finalinitial colour profile: {exc}"}
        src = np.asarray(srgb.convert("RGB"))
    face_cfg = face_cfg if face_cfg is not None else load_face_config()
    plan = conform_plan(src.shape[1], src.shape[0])
    if plan["op"] == "none":
        face_src, face = face_pass(slug, src, work_dir, face_cfg)
    else:  # face masks are drawn at input scale; no repair across a resample
        face_src, face = src, {"face_repair": "skipped", "reason": (
            "conform_resample" if face_cfg.get("enabled") else "disabled")}
    try:
        out8, info = process_array(face_src)
    except ConformReject as exc:
        return {"slug": slug, "status": "rejected", "reason": str(exc)}
    faced = face["face_repair"] == "applied"
    g1_ref = src if faced else info["reference"]  # G1 vs _finalinitial
    out_path = work_dir / f"{slug}_final_degraded.png"
    ref_path = work_dir / f"{slug}_final_ref.png"
    write_png(out_path, out8)
    write_png(ref_path, g1_ref)
    vr = verify_png(out_path)
    if not vr["ok"]:
        return {"slug": slug, "status": "error", "reason": f"verify {vr}"}
    face_masks = (face_mask_record(src, face["union_mask"], info["mask"])
                  if faced else None)
    params = save_working_params(info, face, face_masks)
    params["color"] = color
    _pipe_ok("save-working", slug, "--from", str(out_path), "--tool",
             TOOL_NAME, "--params", json.dumps(params))
    g2 = g2_verdict(info["reference"], out8, info["mask"])
    if faced:  # composite: outside (deband mask | accepted faces) == input
        leak = lw_face_guard.outside_identity_px(
            src, out8, info["mask"] | face["union_mask"])
        g2["composite_outside_px"] = leak
        if leak:
            g2["verdict"] = "FAIL"
            g2["reasons"] = g2["reasons"] + [f"composite_outside_px {leak} > 0"]
    metrics = numpy_g1_metrics(g1_ref, out8)
    fr = (fr_metrics or _fr_metrics)(out_path, ref_path)
    for key in ("msssim", "lpips"):
        if isinstance(fr.get(key), (int, float)):
            metrics[key] = fr[key]
    g1 = g1_verdict(metrics)
    rank = {"PASS": 0, "FLAG": 1, "FAIL": 2}
    worst = max((g1["verdict"], g2["verdict"]), key=rank.get)
    audit = {"gate": "G1+G2", "stage": "final", "verdict": worst,
             "reasons": g1["reasons"] + g2["reasons"],
             "g1": {"verdict": g1["verdict"], "metrics": metrics,
                    "fr_all": fr, "lap_floor": FINAL_LAP_FLOOR},
             "g2": g2, "face_repair": face["face_repair"],
             "face": _face_public(face), "ruling": RULING,
             "resize": params["resize"], "deband_mask_pct": info["mask_pct"]}
    annotate(slug, audit, work_dir)
    res = {"slug": slug, "verdict": worst, "reasons": audit["reasons"],
           "mask_pct": info["mask_pct"], "resize": params["resize"]["op"],
           "metrics": metrics, "g2": g2,
           "faces_repaired": int(face.get("accepted") or 0) if faced else 0}
    if worst in ("PASS", "FLAG"):
        _pipe_ok("submit", slug, "--actor", SUBMIT_ACTOR)
        res["status"] = "submitted"
    else:
        res["status"] = "gate-fail"
    try:
        ref_path.unlink()
    except OSError:
        pass
    return res


def run_batch(slugs, work_dir, progress_task=None, results_path=None,
              start=True):
    """start-stage (dry run first) + process_slug per slug, isolated failures."""
    results, t0 = [], time.time()

    def prog(i, step, status="running"):
        if not progress_task:
            return
        done = max(i, 1)
        eta = (time.time() - t0) / done * (len(slugs) - i) if i else None
        try:
            import lw_checklist
            lw_checklist.kit_headless().write_progress(
                ROOT, progress_task, 100 * i // max(1, len(slugs)), step,
                eta if eta is not None else 60 * len(slugs), status)
        except Exception as exc:  # noqa: BLE001 - progress never kills a run
            print(f"progress write failed: {exc}", file=sys.stderr)

    prog(0, f"0/{len(slugs)} starting")
    for i, slug in enumerate(slugs):
        try:
            if start and slug_state(slug) == "absent":
                start_stage(slug)
            res = process_slug(slug, work_dir)
        except Exception as exc:  # noqa: BLE001 - one slug never stops the batch
            res = {"slug": slug, "status": "error",
                   "reason": f"{type(exc).__name__}: {exc}"[:400]}
        results.append(res)
        print(json.dumps({k: v for k, v in res.items() if k != "g2"}),
              flush=True)
        if results_path:
            p = Path(results_path)
            tmp = p.with_name(p.name + ".tmp")
            tmp.write_text(json.dumps(results, indent=1, default=str),
                           encoding="ascii")
            tmp.replace(p)
        prog(i + 1, f"{i + 1}/{len(slugs)} {slug}: {res['status']}")
    prog(len(slugs), f"{len(slugs)}/{len(slugs)} done", "done")
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--slugs-file")
    ap.add_argument("--work-dir", required=True,
                    help="scratch dir (python tools/lw_paths.py scratch <name>)")
    ap.add_argument("--progress-task")
    ap.add_argument("--results")
    ap.add_argument("--dry-run", action="store_true",
                    help="plan only: state + conform op per slug, no writes")
    args = ap.parse_args(argv)
    slugs = list(args.slugs)
    if args.slugs_file:
        slugs += Path(args.slugs_file).read_text(encoding="utf-8").split()
    if args.dry_run:
        for s in slugs:
            print(json.dumps({"slug": s, "state": slug_state(s)}))
        return 0
    res = run_batch(slugs, args.work_dir, args.progress_task, args.results)
    bad = [r for r in res if r["status"] not in ("submitted", "skipped")]
    faces = sum(int(r.get("faces_repaired") or 0) for r in res)
    print(f"LW FINAL PASS | processed={len(res)} faces-repaired={faces} | "
          f"submitted={sum(r['status'] == 'submitted' for r in res)} "
          f"not-submitted={len(bad)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
