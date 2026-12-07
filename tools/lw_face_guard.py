"""Stage-3 face pass: eye-check gating + per-face-edit guards (FACE-BRINGUP).

The 2026-12-07 bench (docs/research/2026-12-07-face-bringup-bench.md) found
that a masked FaceDetailer pass never clearly improved an already-clean face
and always softened it, sometimes drifting iris colour (caitlyn green ->
violet) or skin tone (sona darkening). So:

1. GATE - a face is repaired only when the AUDIT_GATES 3.5 cheap eye checks
   flag it (docs/research/AUDIT_GATES.md:331-336; final-pass skill step 1.1:
   "log-only heuristics that PRIORITIZE which faces need repair"), or when an
   explicit slug-level eye flag is supplied (extra_flags: operator / vision
   reviewer, AUDIT_GATES 4.3 eyes_and_irises). Calibrated 2026-12-07 on the 4
   bench faces the blind review judged clean: the spec'd "0 highlights" and
   mirror-similarity rules flagged all 4 (dim stylised irises have no
   highlight; 3/4-view pairs correlate 0.08-0.27), so only MORE than
   SPEC_MAX highlights flags; zero highlights and the mirror score are logged.
   Faces under MIN_FACE_PX and faces with no detectable eye (occluded /
   visor) are skipped. No eye check existed in code before this module; the
   vision gates (tools/lw_pipeline.py:1745-1746) carry only `vision-anat` /
   `anat_`, no eye flag.
2. GUARD - each repaired face (one connected component of the FaceDetailer
   mask) must keep its iris hue (IRIS_HUE_MAX_DEG), its skin tone
   (SKIN_DE_MAX, CIE76 on the mean Lab of face-minus-eyes) and its sharpness
   (FACE_LAP_FLOOR, laplacian ratio on the mask bbox crop). A face that fails
   any is REVERTED to the input pixels. Skin tone is read on skin-like
   pixels only (SKIN_HUE_MAX etc.): the mask also covers hair and background,
   which dilutes a darkening below any threshold (bench: whole-mask dE 0.2-1.0
   where skin-only dE reads 0.4-2.8). A mean cannot see a tone COMPRESSION
   (shadows lifted, highlights dimmed, mean held - the Sona darkening), so
   skin_tone_slope adds a local measure (SKIN_TONE_SLOPE_MIN, LEDGER 415).
3. IDENTITY - the output is composed from the input plus the accepted
   components only, so outside their union it is the input bit for bit
   (asserted, never assumed); anything FaceDetailer changed outside its own
   mask is dropped and counted as leak_px.

Thresholds are UNVALIDATED heuristics (AUDIT_GATES 3.5) calibrated on the 5
bench frames only - see the bench doc's gating section. Masked repair only:
this module never runs or names a photo face restorer (hard exclusion).
CI-safe: numpy + PIL + sibling tools.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from lw_g1_gate import _to_gray, laplacian_ratio

MIN_FACE_PX = 200        # bench doc next step 2: small faces are skipped
MASK_DILATE = 8          # px; the bench G2 dilation of the FaceDetailer mask
SAT_FLOOR = 0.25         # HSV saturation an iris pixel needs to vote on hue
MIN_IRIS_PX = 8
IRIS_HUE_MAX_DEG = 20.0  # bench set A caitlyn drift green -> violet ~150 deg
SKIN_DE_MAX = 2.0        # CIE76, skin pixels; bench set A ahri 2.55-2.76 fail, set B <= 1.48
SKIN_HUE_MAX = 50.0      # skin-like: hue <= this, SKIN_S sat band, value >= SKIN_V
SKIN_S = (0.08, 0.65)
SKIN_V = 0.35
MIN_SKIN_PX = 100
# Local skin tone (LEDGER 415): the mean dE above is blind to a tone
# COMPRESSION - shadows lifted and highlights dimmed with the mean held - which
# is how the bench set-A Sona edits read darker/muddy (mean skin dE 0.57-1.31).
# Measured instead: the slope of block-mean dL against block-mean input L over
# smooth skin-like pixels of the face box (hue window wraps past 0 deg: Sona's
# pink skin sits at hue 340-360, which SKIN_HUE_MAX alone drops). Bench: the 4
# set-A Sona edits -0.081..-0.157, every other run >= -0.049.
TONE_HUE_WRAP = 320.0    # skin-like also when hue >= this (pink/magenta skin)
TONE_V_MIN = 0.2         # shadowed skin still counts (SKIN_V drops it)
TONE_GRAD_MAX = 4.0      # CIE L per px, max over a 5x5 window: smooth = skin
TONE_BLOCK_DIV = 12      # block side = face box width / this
TONE_BLOCK_FILL = 0.3    # a block needs this share of skin pixels
TONE_MIN_BLOCKS = 6
TONE_EYE_DILATE = 4      # px kept clear around each eye mask
SKIN_TONE_SLOPE_MIN = -0.065  # < this = tone compression -> FAIL
FACE_LAP_FLOOR = 0.85    # face-crop laplacian ratio; full-frame G1 floor 0.95
SPEC_V = 0.9             # specular: HSV value >= this and saturation <= SPEC_S
SPEC_S = 0.3
SPEC_MAX = 4             # > 4 highlights flags; 0 is logged only (see docstring)
SPEC_MAX_FRAC = 0.08     # a bright blob over this share of the eye is sclera
MIRROR_SIZE = (24, 12)   # area-downsampled eye for the mirror comparison
MIRROR_LOG_BELOW = 0.3   # Pearson r of left vs mirrored right eye: LOG only


# --------------------------------------------------------------------------
# Masks + colour
# --------------------------------------------------------------------------
def box_mask(shape, box):
    m = np.zeros(shape[:2], dtype=bool)
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    m[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = True
    return m


def poly_mask(shape, poly):
    im = Image.new("L", (shape[1], shape[0]), 0)
    ImageDraw.Draw(im).polygon([tuple(p) for p in poly], fill=255)
    return np.asarray(im) > 0


def eye_mask(shape, eye):
    poly = eye.get("poly") or []
    return poly_mask(shape, poly) if len(poly) >= 3 else box_mask(shape, eye["box"])


def _hsv(px):
    """(N,3) uint8 -> (h deg, s, v) float arrays."""
    a = np.asarray(px, dtype=np.float64) / 255.0
    mx, mn = a.max(axis=1), a.min(axis=1)
    d = mx - mn
    s = np.where(mx > 0, d / np.where(mx > 0, mx, 1), 0.0)
    r, g, b = a[:, 0], a[:, 1], a[:, 2]
    safe = np.where(d > 0, d, 1)
    h = np.where(mx == r, ((g - b) / safe) % 6,
                 np.where(mx == g, (b - r) / safe + 2, (r - g) / safe + 4))
    return np.where(d > 0, h * 60.0, 0.0), s, mx


def hue_delta(a, b):
    d = abs(float(a) - float(b)) % 360.0
    return min(d, 360.0 - d)


def iris_hue(rgb8, mask):
    """Saturation-weighted circular mean hue (deg) of the saturated pixels."""
    px = np.asarray(rgb8)[np.asarray(mask, dtype=bool)]
    if px.size == 0:
        return None, 0
    h, s, v = _hsv(px)
    keep = (s >= SAT_FLOOR) & (v >= 0.12) & (v <= 0.97)
    n = int(keep.sum())
    if n < MIN_IRIS_PX:
        return None, n
    rad = np.deg2rad(h[keep])
    w = s[keep]
    ang = np.rad2deg(np.arctan2((w * np.sin(rad)).sum(), (w * np.cos(rad)).sum()))
    return float(ang % 360.0), n


def _lab(px):
    """sRGB (N,3) uint8 -> CIE Lab (D65)."""
    c = np.asarray(px, dtype=np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722],
                  [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16.0 / 116.0)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]),
                     200 * (f[:, 1] - f[:, 2])], axis=1)


def skin_delta_e(ref8, out8, mask):
    """CIE76 distance between the mean Lab of ref and out over `mask`."""
    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return 0.0
    a = _lab(np.asarray(ref8)[m]).mean(axis=0)
    b = _lab(np.asarray(out8)[m]).mean(axis=0)
    return float(np.sqrt(((a - b) ** 2).sum()))


def skin_mask(ref8, mask):
    """Skin-like pixels of `mask` in the INPUT (warm hue, moderate
    saturation, not dark); the whole mask when fewer than MIN_SKIN_PX."""
    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return m
    h, s, v = _hsv(np.asarray(ref8)[m])
    keep = (h <= SKIN_HUE_MAX) & (s >= SKIN_S[0]) & (s <= SKIN_S[1]) & (v >= SKIN_V)
    if int(keep.sum()) < MIN_SKIN_PX:
        return m
    out = np.zeros_like(m)
    out[m] = keep
    return out


def skin_tone_slope(ref8, out8, face_mask, eye_masks, face_box):
    """Slope of block-mean dL (out - ref) against block-mean ref L over the
    smooth skin-like pixels of `face_box` inside `face_mask`, eyes excluded.
    0 = tone kept (a uniform shift included); negative = shadows lifted and
    highlights dimmed (tone compression). None when fewer than
    TONE_MIN_BLOCKS blocks hold enough skin."""
    from lw_final_pass import _sep_reduce
    ref8, out8 = np.asarray(ref8), np.asarray(out8)
    hgt, wid = ref8.shape[:2]
    x0, y0, x1, y1 = (int(round(v)) for v in face_box)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(wid, x1), min(hgt, y1)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return None
    r, o = ref8[y0:y1, x0:x1], out8[y0:y1, x0:x1]
    sh = r.shape[:2]
    l0 = _lab(r.reshape(-1, 3))[:, 0].reshape(sh)
    l1 = _lab(o.reshape(-1, 3))[:, 0].reshape(sh)
    h, s, v = (c.reshape(sh) for c in _hsv(r.reshape(-1, 3)))
    gy, gx = np.gradient(l0)
    m = np.asarray(face_mask, dtype=bool)[y0:y1, x0:x1].copy()
    m &= _sep_reduce(np.hypot(gx, gy), 2, "max") < TONE_GRAD_MAX
    m &= ((h <= SKIN_HUE_MAX) | (h >= TONE_HUE_WRAP)) & (v >= TONE_V_MIN)
    m &= (s >= SKIN_S[0]) & (s <= SKIN_S[1])
    for em in eye_masks:
        e = np.asarray(em, dtype=bool)[y0:y1, x0:x1]
        if e.any():
            m &= ~(_sep_reduce(e.astype(np.float64), TONE_EYE_DILATE, "max") > 0.5)
    k = max(8, (x1 - x0) // TONE_BLOCK_DIV)
    bh, bw = sh[0] // k, sh[1] // k
    if bh == 0 or bw == 0:
        return None
    mm = m[:bh * k, :bw * k].astype(np.float64)

    def bsum(a):
        return (a[:bh * k, :bw * k] * mm).reshape(bh, k, bw, k).sum(axis=(1, 3))
    n = mm.reshape(bh, k, bw, k).sum(axis=(1, 3))
    ok = n >= TONE_BLOCK_FILL * k * k
    if int(ok.sum()) < TONE_MIN_BLOCKS:
        return None
    lb = bsum(l0)[ok] / n[ok]
    db = bsum(l1 - l0)[ok] / n[ok]
    if lb.std() < 1e-6:  # flat skin: nothing to compress
        return 0.0
    return float(np.polyfit(lb, db, 1)[0])


# --------------------------------------------------------------------------
# Eye checks (AUDIT_GATES 3.5)
# --------------------------------------------------------------------------
def specular_count(rgb8, mask):
    """Connected bright low-saturation blobs inside the eye mask (8-conn),
    ignoring single pixels and blobs too large to be a highlight (sclera)."""
    from lw_final_pass import label_regions
    m = np.asarray(mask, dtype=bool)
    area = int(m.sum())
    if area == 0:
        return 0
    a = np.asarray(rgb8)
    flat = a.reshape(-1, 3)
    h, s, v = _hsv(flat)
    bright = ((v >= SPEC_V) & (s <= SPEC_S)).reshape(a.shape[:2]) & m
    labels, n = label_regions(bright)
    if n == 0:
        return 0
    sizes = np.bincount(labels.ravel(), minlength=n + 1)[1:]
    return int(((sizes >= 2) & (sizes <= max(4, SPEC_MAX_FRAC * area))).sum())


def _eye_patch(rgb8, box, mirror=False):
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    g = _to_gray(np.asarray(rgb8)[max(0, y0):y1, max(0, x0):x1])
    im = Image.fromarray(g.astype(np.float32), mode="F").resize(
        MIRROR_SIZE, Image.Resampling.BOX)
    p = np.asarray(im, dtype=np.float64)
    return p[:, ::-1] if mirror else p


def mirror_similarity(rgb8, box_a, box_b):
    """Pearson r of eye A against eye B mirrored left-right (area downsampled,
    so pixel noise averages out and the pupil/highlight layout dominates)."""
    a = _eye_patch(rgb8, box_a).ravel()
    b = _eye_patch(rgb8, box_b, mirror=True).ravel()
    if a.std() < 1e-9 or b.std() < 1e-9:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def _center_in(box, outer):
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return outer[0] <= cx <= outer[2] and outer[1] <= cy <= outer[3]


def eyes_in_face(face, eyes):
    """Eyes whose centre lies in the face box, best two by confidence,
    ordered left to right."""
    hits = [e for e in eyes if _center_in(e["box"], face["box"])]
    hits = sorted(hits, key=lambda e: -float(e.get("conf", 0)))[:2]
    return sorted(hits, key=lambda e: e["box"][0])


def eye_check(rgb8, face, eyes, extra_flags=()):
    """{flagged, flags, skip, eyes:[{specular}], mirror} for one face."""
    x0, y0, x1, y1 = face["box"]
    rep = {"box": [float(v) for v in face["box"]], "flagged": False,
           "flags": [], "skip": None, "eyes": [], "mirror": None}
    if max(x1 - x0, y1 - y0) < MIN_FACE_PX:
        rep["skip"] = "small_face"
        return rep
    mine = eyes_in_face(face, eyes)
    if not mine:
        rep["skip"] = "eyes_occluded"
        return rep
    rep["notes"] = []
    for e in mine:
        n = specular_count(rgb8, eye_mask(np.asarray(rgb8).shape, e))
        rep["eyes"].append({"box": e["box"], "specular": n})
        if n > SPEC_MAX:
            rep["flags"].append(f"eye_specular_{n}")
        elif n == 0:
            rep["notes"].append("eye_specular_0")
    if len(mine) == 2:
        r = mirror_similarity(rgb8, mine[0]["box"], mine[1]["box"])
        rep["mirror"] = round(r, 4)
        if r < MIRROR_LOG_BELOW:
            rep["notes"].append("eye_mirror_low")
    for f in extra_flags:
        rep["flags"].append(f"external:{f}")
    rep["flagged"] = bool(rep["flags"])
    return rep


# --------------------------------------------------------------------------
# Per-edit guard
# --------------------------------------------------------------------------
def _bbox(mask):
    ys, xs = np.nonzero(mask)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def guard_face_edit(ref8, out8, face_mask, eye_masks, face_box):
    """PASS/FAIL for one face edit: iris hue, skin tone, face sharpness."""
    ref8, out8 = np.asarray(ref8), np.asarray(out8)
    fm = np.asarray(face_mask, dtype=bool)
    reasons, irises = [], []
    for em in eye_masks:
        em = np.asarray(em, dtype=bool) & fm
        h0, _ = iris_hue(ref8, em)
        h1, _ = iris_hue(out8, em)
        if h0 is None or h1 is None:
            irises.append(None)
            continue
        d = hue_delta(h0, h1)
        irises.append(round(d, 2))
        if d > IRIS_HUE_MAX_DEG:
            reasons.append(f"iris_hue {d:.1f} deg > {IRIS_HUE_MAX_DEG:g}")
    skin = fm.copy()
    for em in eye_masks:
        skin &= ~np.asarray(em, dtype=bool)
    skin = skin_mask(ref8, skin)
    de = skin_delta_e(ref8, out8, skin)
    if de > SKIN_DE_MAX:
        reasons.append(f"skin_de {de:.2f} > {SKIN_DE_MAX:g}")
    tone = skin_tone_slope(ref8, out8, fm, eye_masks, face_box)
    if tone is not None and tone < SKIN_TONE_SLOPE_MIN:
        reasons.append(f"skin_tone slope {tone:+.3f} < {SKIN_TONE_SLOPE_MIN:g}")
    x0, y0, x1, y1 = _bbox(fm) if fm.any() else (int(v) for v in face_box)
    lap = laplacian_ratio(_to_gray(ref8[y0:y1, x0:x1]),
                          _to_gray(out8[y0:y1, x0:x1]))
    if lap < FACE_LAP_FLOOR:
        reasons.append(f"face_lap {lap:.3f} < {FACE_LAP_FLOOR:g}")
    return {"verdict": "FAIL" if reasons else "PASS", "reasons": reasons,
            "iris_hue_delta_deg": irises, "skin_de": round(de, 3),
            "face_lap": round(float(lap), 4),
            "skin_tone_slope": None if tone is None else round(tone, 4)}


# --------------------------------------------------------------------------
# Compose + face stage
# --------------------------------------------------------------------------
def compose(ref8, edited8, mask):
    """Input everywhere, edited pixels inside `mask` only."""
    out = np.asarray(ref8).copy()
    m = np.asarray(mask, dtype=bool)
    out[m] = np.asarray(edited8)[m]
    return out


def outside_identity_px(ref8, out8, mask):
    """Pixels outside `mask` where any channel differs (must be 0)."""
    d = np.any(np.asarray(ref8) != np.asarray(out8), axis=-1)
    return int((d & ~np.asarray(mask, dtype=bool)).sum())


def face_stage(ref8, edited8, fd_mask, det, flagged_only=True, extra_flags=()):
    """Gate + guard + compose. Returns (out8, report).

    fd_mask: FaceDetailer's combined output mask (bool or 0..255), one
    connected component per repaired face after a MASK_DILATE dilation.
    det: lw_face_detect output ({faces, eyes}). flagged_only=False is the
    validation mode (guards still apply); the pipeline never sets it.
    extra_flags: slug-level eye flags (operator / vision) applied to every
    face that is not skipped.
    """
    from lw_final_pass import _sep_reduce, label_regions
    ref8, edited8 = np.asarray(ref8), np.asarray(edited8)
    shape = ref8.shape
    fd = np.asarray(fd_mask) > 0
    region = (_sep_reduce(fd.astype(np.float64), MASK_DILATE, "max") > 0.5
              if fd.any() else fd)
    labels, n = label_regions(region)
    faces, comp_state = [], {}
    for face in det.get("faces", []):
        chk = eye_check(ref8, face, det.get("eyes", []), extra_flags)
        rec = {"box": chk["box"], "eye_check": chk, "state": None,
               "component": None, "guard": None}
        faces.append(rec)
        inside = labels[box_mask(shape, face["box"])]
        inside = inside[inside > 0]
        if inside.size == 0:
            rec["state"] = "no_mask"
            continue
        comp = int(np.bincount(inside).argmax())
        rec["component"] = comp
        if chk["skip"]:
            rec["state"] = "skipped"
        elif flagged_only and not chk["flagged"]:
            rec["state"] = "not_flagged"
        else:
            ems = [eye_mask(shape, e) for e in eyes_in_face(face, det["eyes"])]
            g = guard_face_edit(ref8, edited8, labels == comp, ems, face["box"])
            rec["guard"] = g
            rec["state"] = "accepted" if g["verdict"] == "PASS" else "reverted"
        ok = rec["state"] == "accepted"
        comp_state[comp] = comp_state.get(comp, True) and ok
    union = np.zeros(shape[:2], dtype=bool)
    for comp, ok in comp_state.items():
        if ok:
            union |= labels == comp
    for rec in faces:  # a shared component is kept only if every face passed
        if rec["state"] == "accepted" and not comp_state.get(rec["component"]):
            rec["state"] = "reverted"
    out = compose(ref8, edited8, union)
    if outside_identity_px(ref8, out, union) != 0:  # by construction; asserted
        raise AssertionError("face_stage: outside-mask identity broken")
    diff = np.any(ref8 != edited8, axis=-1)
    return out, {"faces": faces, "components": int(n),
                 "accepted": sum(r["state"] == "accepted" for r in faces),
                 "union_mask": union, "union_px": int(union.sum()),
                 "leak_px": int((diff & ~region).sum())}
