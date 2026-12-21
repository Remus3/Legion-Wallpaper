"""Phase A SHADOW pre-sort of the approval queues (session 104 ruling R3, plus
the R1 view-only ladder-candidates section).

# arch: read-only reviewer - needauth images + manifests -> presort record + review_queue.md sections

WHY. 216 slugs wait at NEEDAUTH (first-pass, final, cleaning). Approval is the
operator's aesthetic call (ADR-002 ladder at Phase A, ADR-008), so nothing here
approves. What it does is cut the sitting cost and start the shadow record the
ADR-002 ladder needs: for every waiting slug it runs independent reviewers and
writes a recommendation in {recommended, needs-eye, flagged}:

  integrity     the waiting bytes are the bytes the gate measured (SUBMIT sha)
  recorded_gate the stage's last recorded gate verdict (pipeline rule)
  gate_rerun    the stage gate re-run on the waiting file must reproduce the
                recorded verdict and numbers: G1 (first), G1+G2 (final),
                global-filter + passthrough identity (clean)
  format        2560x1440 8-bit RGB PNG (lw_final_pass.verify_png)
  vision        ADR-008 vision flags in the stage window; any anat_ flag
                forces "flagged" whatever else passed

"recommended" needs every reviewer to pass and no flag. The record lands in
ops/runtime/presort/<date>.json and a top section of
ops/loop/control/review_queue.md; the ladder section lists the 9 ADR-009-held
LaMa candidates with their verify numbers and the two operator commands.

NEVER calls approve, reject, submit or save-working, never shells
lw_pipeline, and never writes under images/ (pinned by
tests/test_lw_presort.py). Heavy FR metrics run in .venv-metrics in chunked
children with CREATE_NO_WINDOW; derived references go to the scratch root.

    python tools/lw_presort.py [--progress presort] [--note TEXT]
    python tools/lw_presort.py agreement   # W50-LW-2: operator decision vs verdict
"""
from __future__ import annotations

import argparse
import functools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import lw_color  # noqa: E402
import lw_final_pass as finalp  # noqa: E402
import lw_first_pass as firstp  # noqa: E402
import lw_paths  # noqa: E402
import lw_pipeline as pl  # noqa: E402
import lw_review_queue as rq  # noqa: E402
from lw_g1_gate import DEFAULT_G1_THRESHOLDS, verdict  # noqa: E402

REPO = lw_paths.repo_root()
IMAGES = REPO / "images"
CLEAN_ROOT = REPO / "ops" / "runtime" / "clean"
OUT_DIR = REPO / "ops" / "runtime" / "presort"
REVIEW_MD = rq.OUT
MET_PY = firstp.MET_PY
TOOLS = str(Path(__file__).resolve().parent)
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
RULING = "docs/rulings/2026-12-07-session104-adjudication.md R3"
TARGET = tuple(finalp.TARGET)  # 2560x1440 (lw_first_pass.TARGET)

PRESORT_STAGES = ("first", "clean", "final")
BUCKETS = ("recommended", "needs-eye", "flagged")
_RANK = {"PASS": 0, "FLAG": 1, "FAIL": 2}
# A re-run number further than this from the recorded one means the record no
# longer describes these bytes. G1 reproduces halo to 4dp (ADR-008 context);
# cambi runs through ffmpeg/libvmaf and gets a looser bound.
TOL = {"lap_ratio": 1e-3, "halo_pct": 1e-3, "band_delta": 1e-3,
       "msssim": 1e-3, "lpips": 1e-3, "cambi_delta": 0.05}
FR_NAMES = ("ssim", "ms_ssim", "lpips", "dists")
FR_CHUNK = 16
FR_TIMEOUT_S = 3600

# Ruling R1: the 9 ADR-009-held LaMa candidates (LEDGER 396), by slug prefix.
LADDER_PREFIXES = ("dfz5w2g", "dfzlox4", "dfzypoo", "dfzypou", "dfzypp1",
                   "dgk8f8n", "image3", "kayle-new-splash", "spirit-blossom-ahri")
LADDER_TOOL = "lama"  # lw_clean_pass save-working --tool (lw_clean_pass.py:852)
LADDER_NOTES = {"spirit-blossom-ahri": "operator rejected a LaMa erase of this "
                "mark on 07-16 (LEDGER 268)"}
VERIFY_KEYS = ("outside_ssim", "mad_outside", "outside_max_abs", "change_ssim",
               "seam_ssim", "seam_step", "residue_mf")


# --------------------------------------------------------------------------
# queue + manifest reading
# --------------------------------------------------------------------------
def queue(images=IMAGES):
    """Every slug folder holding a <slug>_<stage>needauth.png, live from disk."""
    items = []
    for stage in PRESORT_STAGES:
        d = Path(images) / pl.SCRATCH_DIR[stage]
        if not d.is_dir():
            continue
        for folder in sorted(p for p in d.iterdir() if p.is_dir()):
            na = folder / pl.milestone_name(folder.name, stage, "needauth")
            if na.is_file():
                items.append({"slug": folder.name, "stage": stage,
                              "folder": folder, "needauth": na})
    return items


def _window(man, stage):
    """Transitions since the op that opened this stage (as _latest_gate_audit)."""
    entry = "INTAKE" if stage == "first" else pl.START_OP[stage]
    out = []
    for t in reversed((man or {}).get("transitions") or []):
        if not isinstance(t, dict):
            continue
        if t.get("op") == entry:
            break
        out.append(t)
    return out[::-1]


def vision_flags(man, stage):
    """ADR-008 flags in the stage window: blocking (anat_) + vision FLAGs."""
    blocking, vision = set(), []
    for t in _window(man, stage):
        audit = t.get("audit")
        if not isinstance(audit, dict):
            continue
        blocking.update(pl.blocking_flags(audit.get("reasons")))
        if pl.is_vision_gate(audit.get("gate")) and audit.get("verdict") != "PASS":
            vision.append(f"{audit.get('gate')} {audit.get('verdict')}")
    return {"blocking": sorted(blocking), "vision": vision}


def _last_op(man, stage, op):
    for t in reversed(_window(man, stage)):
        if t.get("op") == op:
            return t
    return None


# --------------------------------------------------------------------------
# reviewers
# --------------------------------------------------------------------------
def _review(name, result, detail=""):
    return {"name": name, "result": result, "detail": detail}


def review_integrity(man, stage, needauth):
    sub = _last_op(man, stage, "SUBMIT")
    if not sub or not sub.get("sha256_out"):
        return _review("integrity", "eye", "no SUBMIT sha on record")
    if pl.sha256_file(needauth) != sub["sha256_out"]:
        return _review("integrity", "flag", "waiting bytes differ from the submitted sha")
    return _review("integrity", "pass")


def review_recorded(audit):
    if audit is None:
        return _review("recorded_gate", "eye", "no stage gate verdict on record")
    v, reasons = audit.get("verdict"), list(audit.get("reasons") or [])
    if v == "FAIL":
        return _review("recorded_gate", "flag", "recorded FAIL: " + "; ".join(reasons))
    if v != "PASS" or reasons:
        return _review("recorded_gate", "eye",
                       f"recorded {v}: " + "; ".join(str(r) for r in reasons))
    return _review("recorded_gate", "pass")


def review_format(needauth):
    rep = finalp.verify_png(needauth, TARGET)
    if rep.get("ok"):
        return _review("format", "pass")
    detail = rep.get("error") or (f"size {rep.get('size')} depth {rep.get('bit_depth')} "
                                  f"colour {rep.get('color_type')}")
    return _review("format", "flag", detail)


def review_vision(vf):
    if vf["blocking"]:
        return _review("vision", "flag", "blocking " + ", ".join(vf["blocking"]))
    if vf["vision"]:
        return _review("vision", "eye", "; ".join(vf["vision"]))
    return _review("vision", "pass")


def review_rerun(rerun, recorded_verdict):
    if rerun.get("error"):
        return _review("gate_rerun", "eye", "re-run failed: " + rerun["error"])
    v = rerun.get("verdict")
    if v == "FAIL":
        return _review("gate_rerun", "flag", "re-run FAIL: " + "; ".join(rerun.get("reasons") or []))
    if recorded_verdict is not None and v != recorded_verdict:
        return _review("gate_rerun", "eye",
                       f"did not reproduce: recorded {recorded_verdict}, re-run {v}")
    if rerun.get("drift"):
        return _review("gate_rerun", "eye", "numbers drifted: "
                       + ", ".join(sorted(rerun["drift"])))
    if v == "FLAG":
        return _review("gate_rerun", "eye", "re-run FLAG: " + "; ".join(rerun.get("reasons") or []))
    return _review("gate_rerun", "pass")


def bucket(reviews, blocking):
    """flagged if any anat_ flag or any reviewer flags; needs-eye if any asks
    for an eye; recommended only when every reviewer passed."""
    results = {r["result"] for r in reviews}
    if blocking or "flag" in results:
        return "flagged"
    if results - {"pass"}:
        return "needs-eye"
    return "recommended"


# --------------------------------------------------------------------------
# stage gate re-runs: prep (local numbers + FR job) then finish (with FR)
# --------------------------------------------------------------------------
def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _drift(recorded, rerun):
    out = {}
    for k, a in (recorded or {}).items():
        if not _num(a):
            continue
        b = rerun.get(k)
        if not _num(b):
            out[k] = {"recorded": a, "rerun": None}
        elif abs(float(a) - float(b)) > TOL.get(k, 1e-3):
            out[k] = {"recorded": a, "rerun": round(float(b), 6)}
    return out


def _prep_first(item, audit, work):
    if audit is None or not isinstance(audit.get("metrics"), dict):
        raise ValueError("no recorded G1 metrics to reproduce")
    slug, kind = item["slug"], audit.get("source_choice")
    if kind == "fullview":
        src = firstp.find_fetched_fullview(slug)
    elif kind == "firstinitial":
        src = firstp.find_firstinitial(slug, item["folder"])
    else:
        raise ValueError(f"unknown source_choice {kind!r}")
    if not src:
        raise ValueError(f"{kind} source not found")
    # Only submissions that recorded a conversion were graded against one.
    if (audit.get("color") or {}).get("action") == "converted":
        src, _ = lw_color.srgb_file(src, Path(work) / f"first_{slug}_srgb.png")
    box = audit.get("crop_box")
    if audit.get("cropped") and box:
        with Image.open(src) as im:
            cropped = im.convert("RGB").crop(tuple(box))
        src = str(Path(work) / f"first_{slug}_crop16x9.png")
        cropped.save(src, format="PNG")
    na = str(item["needauth"])
    lap, halo, band = firstp.compute_numpy_metrics(src, na)
    local = {"lap_ratio": lap, "halo_pct": halo, "band_delta": band}
    if _num(audit["metrics"].get("cambi_delta")):
        local["cambi_delta"] = firstp.compute_cambi_delta(src, na)
    return {"local": local, "job": {"dist": na, "ref": src, "source": src}}


def _finish_first(prep, fr, audit):
    computed = dict(prep["local"])
    for k in ("msssim", "lpips"):
        if _num(fr.get(k)):
            computed[k] = fr[k]
    recorded = {k: v for k, v in audit["metrics"].items() if _num(v)}
    metrics = {k: computed[k] for k in recorded if _num(computed.get(k))}
    v = verdict(firstp.gate_metrics(metrics, audit.get("backend")), DEFAULT_G1_THRESHOLDS)
    return {"gate": "G1", "verdict": v["verdict"], "reasons": v["reasons"],
            "metrics": {k: round(float(x), 6) for k, x in metrics.items()},
            "drift": _drift(recorded, computed)}


# The band guard (2c4fd32) shipped with a 2 px zone; lw_final_pass does not
# record it (field gap, LEDGER 414), so a guarded record is re-derived with it.
GUARD_ZONE_DEFAULT = 2


def recorded_final_params(man):
    """The lw_final_pass SAVE_WORKING params whose output was submitted (the
    SUBMIT's sha256_in when on record), or None."""
    want = (_last_op(man, "final", "SUBMIT") or {}).get("sha256_in")
    for t in reversed(_window(man, "final")):
        params = t.get("params")
        if (t.get("op") != "SAVE_WORKING" or not isinstance(params, dict)
                or not isinstance(params.get("deband"), dict)):
            continue
        if want and t.get("sha256_out") and t["sha256_out"] != want:
            continue
        return params
    return None


def mask_sha256(mask):
    """sha256 of np.packbits(bool mask) - the mask_sha256 field contract."""
    import hashlib
    return hashlib.sha256(np.packbits(np.asarray(mask, dtype=bool)).tobytes()).hexdigest()


def _guard_kept_mask(a, raw, sub, ref8, mask, deb, plan, target):
    """The deband mask after a recorded band_guard revert, by lw_final_pass's
    own region rule (band_guard: zones = mask dilated by guard_zone, labelled
    8-connected; a region is reverted only when bad = d_e * S_ref > E_ref *
    d_S, so a region whose deband changed no pixel - d_e = d_S = 0 - is never
    bad and stays in the mask).

    The waiting bytes alone cannot tell a reverted region from a kept region
    whose dither moved nothing (both equal the input), so the pre-guard
    output is rebuilt (deband16 + resize + quantize, as process_array does):
    a region is kept when the waiting bytes changed inside it, or when the
    pre-guard output equals the input there (nothing a guard could revert).
    Any other region was reverted - the waiting bytes equal the input there.
    """
    for key, want in (("dither", finalp.DITHER), ("noise_seed", finalp.NOISE_SEED),
                      ("highpass_iters", finalp.HIGHPASS_ITERS)):
        if deb.get(key, want) != want:
            raise ValueError(f"recorded {key} {deb[key]} is not this tool's {want}")
    zone = int(deb.get("guard_zone", GUARD_ZONE_DEFAULT))
    zones = finalp._sep_reduce(mask.astype(np.float64), zone, "max") > 0.5
    labels, n = finalp.label_regions(zones)
    deb16 = finalp.deband16(a, raw, radius=int(deb.get("radius", finalp.DEBAND_RADIUS)))
    if plan["op"] == "lanczos-down":
        deb16 = finalp.lanczos16(deb16, tuple(target))
    pre8 = finalp.quantize(deb16, mask)

    def regions_with(px):
        return np.bincount(labels[px & mask], minlength=n + 1) > 0

    changed = regions_with((np.asarray(sub) != ref8).any(axis=2))
    moved = regions_with((pre8 != ref8).any(axis=2))
    keep = changed | ~moved
    keep[0] = False
    return mask & keep[labels]


def pinned_face_reference(src, sub, params, target):
    """(ref8, mask, g2_ref, union) for a submission whose face repair was
    APPLIED (LEDGER 419): the deband ran on the face-repaired frame, so the
    mask cannot be re-derived from _finalinitial. lw_final_pass records the
    face union and the deband mask as an XOR against process_array's mask of
    _finalinitial (face_masks); the restored mask is pinned to mask_px AND
    mask_sha256. G2 then excludes the union exactly as process_slug's
    composite check does: outside (deband mask | union) the waiting bytes
    must equal _finalinitial (g2_ref takes the waiting pixels inside the
    union). G1 stays against _finalinitial (ref8), as process_slug grades it.
    """
    a = np.asarray(src)
    h, w = a.shape[:2]
    if finalp.conform_plan(w, h, target)["op"] != "none":
        raise ValueError("face repair recorded on a resampled frame")
    fm = params.get("face_masks")
    if (not isinstance(fm, dict) or fm.get("error") or not fm.get("union_z")
            or not fm.get("deband_xor_z")):
        why = (fm or {}).get("error") if isinstance(fm, dict) else None
        raise ValueError("face repair applied but no face mask record (union + "
                         "deband xor)" + (f": {why}" if why else ""))
    shape = fm.get("shape")
    if list(shape or []) != [h, w]:
        raise ValueError(f"face mask record shape {shape} vs frame {[h, w]}")
    union = finalp.unpack_mask(fm["union_z"], shape)
    if mask_sha256(union) != fm.get("union_sha256"):
        raise ValueError("recorded face union not reproducible: union_sha256 differs")
    base = finalp.process_array(a, target)[1]["mask"]
    mask = base ^ finalp.unpack_mask(fm["deband_xor_z"], shape)
    deb = params["deband"]
    if not _num(deb.get("mask_px")) or int(mask.sum()) != int(deb["mask_px"]):
        raise ValueError(f"recorded deband mask not reproducible: {int(mask.sum())} px "
                         f"vs recorded {deb.get('mask_px')}")
    if mask_sha256(mask) != deb.get("mask_sha256"):
        raise ValueError("recorded deband mask not reproducible: mask_sha256 differs")
    ref8 = finalp.quantize(a.astype(np.float64) * 257.0, None)
    if sub.shape != ref8.shape:
        raise ValueError(f"needauth {sub.shape} vs reference {ref8.shape}")
    g2_ref = np.where(union[..., None], sub, ref8)
    return ref8, mask, g2_ref, union


def pinned_reference_and_mask(src, sub, params, target):
    """The G2 baseline and the deband mask AS RECORDED at submit time.

    Re-deriving the mask with today's process_array grades today's tool, not
    the waiting bytes: band_guard (2c4fd32) shrinks the mask, so every slug
    submitted before it read as a G2 mismatch (LEDGER 411). The raw mask is a
    pure function of the input and the recorded radius / range_max (unchanged
    since fb50c6f); a recorded band_guard revert removes the zone regions whose
    waiting pixels equal the reference. The result is pinned to the recorded
    mask_px (and mask_sha256 once recorded); a mismatch raises - the record no
    longer describes these bytes, so the slug needs an eye.
    """
    deb = params["deband"]
    if deb.get("smooth_var_thresh", finalp.SMOOTH_VAR_THRESH) != finalp.SMOOTH_VAR_THRESH:
        raise ValueError(f"recorded smooth_var_thresh {deb['smooth_var_thresh']} is not "
                         f"this tool's {finalp.SMOOTH_VAR_THRESH}")
    a = np.asarray(src)
    h, w = a.shape[:2]
    plan = finalp.conform_plan(w, h, target)
    rec_op = (params.get("resize") or {}).get("op")
    if plan["op"] not in ("none", "lanczos-down") or (rec_op and rec_op != plan["op"]):
        raise ValueError(f"resize plan {plan['op']} vs recorded {rec_op}")
    mask = raw = finalp.deband_mask(
        a, radius=int(deb.get("radius", finalp.DEBAND_RADIUS)),
        range_max=deb.get("range_max", finalp.RANGE_MAX))
    if plan["op"] == "lanczos-down":
        size = tuple(target)
        ref8 = finalp.quantize(finalp.lanczos16(a.astype(np.float64) * 257.0, size), None)
        mask = (finalp._resize_mask(mask, size, target[0] / w) if mask.any()
                else np.zeros((target[1], target[0]), dtype=bool))
    else:
        ref8 = finalp.quantize(a.astype(np.float64) * 257.0, None)
    if sub.shape != ref8.shape:
        raise ValueError(f"needauth {sub.shape} vs reference {ref8.shape}")
    guard = deb.get("band_guard") or {}
    if guard.get("global_fallback"):
        mask = np.zeros_like(mask)
    elif guard.get("reverted_px") and mask.any():
        mask = _guard_kept_mask(a, raw, sub, ref8, mask, deb, plan, target)
    px = int(mask.sum())
    rec_px = deb.get("mask_px")
    if not _num(rec_px):
        raise ValueError("recorded deband mask not reproducible: no mask_px on record")
    if px != int(rec_px):
        raise ValueError(f"recorded deband mask not reproducible from its params: "
                         f"{px} px vs recorded {int(rec_px)}")
    if deb.get("mask_sha256") and mask_sha256(mask) != deb["mask_sha256"]:
        raise ValueError("recorded deband mask not reproducible: mask_sha256 differs")
    return ref8, mask


def _prep_final(item, audit, work):
    if audit is None or not isinstance((audit.get("g1") or {}).get("metrics"), dict):
        raise ValueError("no recorded G1+G2 to reproduce")
    params = recorded_final_params(pl.load_manifest(item["folder"]) or {})
    if params is None:
        raise ValueError("no recorded deband params (lw_final_pass SAVE_WORKING) "
                         "to pin the G2 mask")
    slug = item["slug"]
    init = item["folder"] / f"{slug}_finalinitial.png"
    with Image.open(init) as im:
        src = np.asarray(lw_color.to_srgb(im)[0].convert("RGB"))
    with Image.open(item["needauth"]) as im:
        sub = np.asarray(im.convert("RGB"))
    # G2 is graded against the mask RECORDED at submit time, never one
    # re-derived by today's lw_final_pass (see pinned_reference_and_mask).
    union = None
    if params.get("face_repair") == "applied":
        ref8, mask, g2_ref, union = pinned_face_reference(src, sub, params, TARGET)
    else:
        ref8, mask = pinned_reference_and_mask(src, sub, params, TARGET)
        g2_ref = ref8
    ref_path = Path(work) / f"final_{slug}_ref.png"
    finalp.write_png(ref_path, ref8)
    g2 = finalp.g2_verdict(g2_ref, sub, mask)
    local = finalp.numpy_g1_metrics(ref8, sub)
    prep = {"local": local, "g2": g2, "mask_px": int(mask.sum()),
            "job": {"dist": str(item["needauth"]), "ref": str(ref_path),
                    "source": str(ref_path)}}
    if union is not None:
        prep["face_union_px"] = int(union.sum())
    return prep


def _finish_final(prep, fr, audit):
    recorded = {k: v for k, v in audit["g1"]["metrics"].items() if _num(v)}
    metrics = dict(prep["local"])
    for k in ("msssim", "lpips"):
        if k in recorded and _num(fr.get(k)):
            metrics[k] = fr[k]
    g1 = finalp.g1_verdict(metrics)
    g2 = prep["g2"]
    worst = max((g1["verdict"], g2["verdict"]), key=_RANK.get)
    drift = _drift(recorded, metrics)
    rec_g2 = (audit.get("g2") or {}).get("verdict")
    if rec_g2 and rec_g2 != g2["verdict"]:
        drift["g2"] = {"recorded": rec_g2, "rerun": g2["verdict"]}
    out = {"gate": "G1+G2", "verdict": worst, "reasons": g1["reasons"] + g2["reasons"],
           "g1": g1["verdict"], "g2": g2["verdict"],
           "metrics": {k: round(float(x), 6) for k, x in metrics.items() if _num(x)},
           "mask_source": "recorded", "mask_px": prep["mask_px"], "drift": drift}
    if "face_union_px" in prep:
        out["face_union_px"] = prep["face_union_px"]
    return out


def _rerun_clean(item, man):
    """Clean stage: no removal-quality gate exists to reproduce (ADR-009,
    LEDGER 101-103), so re-run what the submission recorded - the global-filter
    tripwire against _cleaninitial - and, for a passthrough tool, identity."""
    slug, stage = item["slug"], "clean"
    init = item["folder"] / f"{slug}_cleaninitial.png"
    gf = pl.measure_global_filter(init, item["needauth"])
    gf.update(pl.global_filter_verdict(gf["halo_pct"], gf["lap_ratio"]))
    save = _last_op(man, stage, "SAVE_WORKING") or {}
    tool = save.get("tool")
    rec = ((save.get("audit") or {}).get("global_filter")) or {}
    reasons, v = list(gf["reasons"]), "FLAG" if gf["flagged"] else "PASS"
    passthrough = None
    if tool in pl.PASSTHROUGH_TOOLS:
        passthrough = (init.is_file()
                       and pl.sha256_file(init) == pl.sha256_file(item["needauth"]))
        if not passthrough:
            v = "FAIL"
            reasons.append(f"{tool} passthrough but bytes differ from _cleaninitial")
    drift = _drift({k: rec.get(k) for k in ("halo_pct", "lap_ratio")}, gf)
    if rec and bool(rec.get("flagged")) != gf["flagged"]:
        drift["flagged"] = {"recorded": rec.get("flagged"), "rerun": gf["flagged"]}
    return {"gate": "global-filter", "verdict": v, "reasons": reasons, "tool": tool,
            "passthrough_identical": passthrough,
            "metrics": {k: gf[k] for k in ("halo_pct", "lap_ratio")}, "drift": drift}


# --------------------------------------------------------------------------
# FR metrics in .venv-metrics (chunked children, no window)
# --------------------------------------------------------------------------
_FR_SNIPPET = (
    "import sys,json\n"
    "sys.path.insert(0,{tools})\n"
    "from lw_g1_gate import fr_metrics\n"
    "for j in json.load(open({jobs},encoding='utf-8')):\n"
    "    try:\n"
    "        r=fr_metrics(j['dist'],j['ref'],j['source'],names={names})\n"
    "    except Exception as exc:\n"
    "        r={{'error':type(exc).__name__+': '+str(exc)[:200]}}\n"
    "    print(json.dumps({{'id':j['id'],'fr':r}}),flush=True)\n")


def fr_batch_metrics_venv(jobs, work_dir):
    """One .venv-metrics child for a list of {id, dist, ref, source} jobs.
    Returns {id: fr dict with 'msssim'} (lw_first_pass.remap_fr)."""
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    jobs_path = work_dir / f"fr_jobs_{os.getpid()}_{time.time_ns()}.json"
    jobs_path.write_text(json.dumps(jobs), encoding="ascii")
    snippet = _FR_SNIPPET.format(tools=firstp._pylit(TOOLS),
                                 jobs=firstp._pylit(jobs_path), names=repr(FR_NAMES))
    try:
        proc = subprocess.run([MET_PY, "-c", snippet], capture_output=True, text=True,
                              creationflags=NO_WINDOW, timeout=FR_TIMEOUT_S)
    finally:
        try:
            jobs_path.unlink()
        except OSError:
            pass
    out = {}
    for line in (proc.stdout or "").splitlines():
        line = line.strip()
        if line.startswith('{"id"'):
            rec = json.loads(line)
            out[rec["id"]] = firstp.remap_fr(rec["fr"])
    if proc.returncode != 0 and not out:
        raise RuntimeError(f"fr child rc={proc.returncode}: {(proc.stderr or '')[-300:]}")
    return out


# --------------------------------------------------------------------------
# driver
# --------------------------------------------------------------------------
def _rel(path, base):
    try:
        return Path(path).resolve().relative_to(Path(base).resolve()).as_posix()
    except ValueError:
        return str(path)


def presort(images=IMAGES, work_dir=None, fr_batch=None, progress=None):
    images = Path(images)
    work = Path(work_dir) if work_dir else lw_paths.scratch_dir("presort") / "run"
    work.mkdir(parents=True, exist_ok=True)
    fr_batch = fr_batch or functools.partial(fr_batch_metrics_venv, work_dir=work)
    note = progress or (lambda pct, step: None)
    items = queue(images)
    rows, preps = [], {}
    for n, item in enumerate(items, 1):
        slug, stage = item["slug"], item["stage"]
        man = pl.load_manifest(item["folder"]) or {}
        audit = pl._latest_gate_audit(man, stage)
        vf = vision_flags(man, stage)
        row = {"slug": slug, "stage": stage,
               "image": _rel(item["needauth"], images.parent),
               "recorded_gate": audit.get("gate") if audit else None,
               "recorded_verdict": audit.get("verdict") if audit else None,
               "blocking_flags": vf["blocking"], "vision": vf["vision"],
               "reviews": [review_integrity(man, stage, item["needauth"]),
                           review_recorded(audit), review_format(item["needauth"]),
                           review_vision(vf)]}
        key = f"{stage}:{slug}"
        try:
            if stage == "clean":
                row["rerun"] = _rerun_clean(item, man)
            else:
                prep = (_prep_first if stage == "first" else _prep_final)(item, audit, work)
                prep["job"]["id"] = key
                preps[key] = (prep, audit)
        except Exception as exc:  # noqa: BLE001 - one slug's failure is its row's eye
            row["rerun"] = {"error": f"{type(exc).__name__}: {exc}"[:300]}
        rows.append(row)
        note(int(50 * n / max(1, len(items))), f"local gates {n}/{len(items)}")
    keys = list(preps)
    frs = {}
    for i in range(0, len(keys), FR_CHUNK):
        chunk = [preps[k][0]["job"] for k in keys[i:i + FR_CHUNK]]
        try:
            frs.update(fr_batch(chunk))
        except Exception as exc:  # noqa: BLE001 - recorded per row below
            for j in chunk:
                frs[j["id"]] = {"error": f"{type(exc).__name__}: {exc}"[:300]}
        done = min(len(keys), i + FR_CHUNK)
        note(50 + int(45 * done / max(1, len(keys))), f"FR metrics {done}/{len(keys)}")
    for row in rows:
        key = f"{row['stage']}:{row['slug']}"
        if key in preps:
            prep, audit = preps[key]
            fr = frs.get(key) or {"error": "no FR result"}
            if "error" in fr:
                row["rerun"] = {"error": "FR: " + str(fr["error"])}
            else:
                finish = _finish_first if row["stage"] == "first" else _finish_final
                row["rerun"] = finish(prep, fr, audit)
        recorded = row["recorded_verdict"] if row["stage"] != "clean" else None
        row["reviews"].insert(2, review_rerun(row["rerun"], recorded))
        row["bucket"] = bucket(row["reviews"], row["blocking_flags"])
    counts = {b: sum(1 for r in rows if r["bucket"] == b) for b in BUCKETS}
    by_stage = {}
    for r in rows:
        by_stage.setdefault(r["stage"], {b: 0 for b in BUCKETS})[r["bucket"]] += 1
    return {"generated": datetime.now().astimezone().isoformat(timespec="seconds"),
            "shadow": True, "ruling": RULING, "counts": counts, "by_stage": by_stage,
            "rows": rows}


# --------------------------------------------------------------------------
# ladder candidates (ruling R1): view only, registers nothing
# --------------------------------------------------------------------------
def _ladder_slug(images, prefix):
    d = Path(images) / pl.SCRATCH_DIR["clean"]
    if not d.is_dir():
        return None
    hits = sorted(p.name for p in d.iterdir()
                  if p.is_dir() and (p.name == prefix or p.name.startswith(prefix + "-")))
    return hits[0] if hits else None


def ladder_rows(images=IMAGES, clean_root=CLEAN_ROOT, prefixes=LADDER_PREFIXES):
    rows = []
    for prefix in prefixes:
        slug = _ladder_slug(images, prefix)
        if slug is None:
            rows.append({"prefix": prefix, "slug": None, "missing": "no slug folder"})
            continue
        folder = Path(images) / pl.SCRATCH_DIR["clean"] / slug
        man = pl.load_manifest(folder) or {}
        engines = pl.cleaning_engines_used(man)
        current = None
        for t in reversed(man.get("transitions") or []):
            if (t.get("op") == "SAVE_WORKING" and t.get("tool") in engines
                    and "_cleanworking_" in str(t.get("dst"))):
                name = Path(str(t["dst"])).name
                current = {"name": name, "tool": t.get("tool"),
                           "on_disk": (folder / name).is_file()}
                break
        run = Path(clean_root) / slug
        cand = run / f"{slug}_clean_cand.png"
        try:
            ver = json.loads((run / f"{slug}_verify.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            ver = {}
        v = ver.get("verify") or {}
        numbers = {k: (v.get("metrics") or {}).get(k) for k in VERIFY_KEYS}
        numbers.update({k: ver.get(k) for k in ("mask_area_pct", "overlay_score")})
        rows.append({"prefix": prefix, "slug": slug, "candidate": _rel(cand, REPO),
                     "candidate_exists": cand.is_file(), "engines": engines,
                     "current_working": current, "verify_verdict": v.get("verdict"),
                     "verify_flags": v.get("flags") or [], "verify": numbers,
                     "note": LADDER_NOTES.get(prefix)})
    return rows


def render_ladder(rows):
    lines = [f"## Ladder candidates (ADR-009, ruling R1) - {len(rows)} held LaMa "
             "candidates, view only", "",
             "Nothing is registered. One operator decision per slug: run both lines "
             "to take the LaMa candidate as a cleaning working (ADR-009 ladder "
             "override) and submit it, or do nothing to leave the slug as it is.", ""]
    for r in rows:
        if r.get("slug") is None:
            lines += [f"### {r['prefix']}", f"- missing: {r.get('missing')}", ""]
            continue
        cur = r["current_working"]
        cur_s = (f"{cur['name']} ({cur['tool']}, "
                 f"{'on disk' if cur['on_disk'] else 'not on disk'})" if cur else "none")
        nums = ", ".join(f"{k} {rq._fmt(v)}" for k, v in r["verify"].items() if v is not None)
        lines += [f"### {r['slug']}",
                  f"- candidate: {r['candidate']}"
                  + ("" if r["candidate_exists"] else " (MISSING)"),
                  f"- current working: {cur_s}; engines used: "
                  + (", ".join(r["engines"]) or "none"),
                  f"- verify: {r['verify_verdict']}"
                  + (f", flags {', '.join(map(str, r['verify_flags']))}" if r["verify_flags"] else "")
                  + (f", {nums}" if nums else "")]
        if r.get("note"):
            lines.append(f"- note: {r['note']}")
        lines += [f"- 1: `python tools/lw_pipeline.py save-working {r['slug']} --from "
                  f"{r['candidate']} --tool {LADDER_TOOL} --allow-ladder`",
                  f"- 2: `python tools/lw_pipeline.py submit {r['slug']} --actor operator`",
                  ""]
    return "\n".join(lines).encode("ascii", "replace").decode("ascii")


# --------------------------------------------------------------------------
# rendering + writing
# --------------------------------------------------------------------------
def _why(row):
    return "; ".join(f"{r['name']}: {r['detail']}" for r in row["reviews"]
                     if r["result"] != "pass") or "all reviewers pass"


def render_section(doc, record_rel, note=None):
    c = doc["counts"]
    lines = [f"## Shadow pre-sort (Phase A, ruling R3) - recommended {c['recommended']}, "
             f"needs-eye {c['needs-eye']}, flagged {c['flagged']}", "",
             f"Generated {doc['generated']}. Shadow only: nothing was approved, "
             "rejected or submitted; each operator decision is later scored against "
             f"this recommendation. Record: {record_rel}.",
             "Reviewers: integrity (submitted sha), recorded gate, gate re-run "
             "reproduces it (G1 first; G1+G2 final; global-filter + passthrough "
             "clean), format 2560x1440 8-bit RGB PNG, vision flags (anat_ forces "
             "flagged)."]
    if note:
        lines.append(f"Note: {note}")
    lines.append("")
    for b in BUCKETS:
        sel = [r for r in doc["rows"] if r["bucket"] == b]
        lines += [f"### {b} ({len(sel)})", ""]
        for r in sel:
            lines.append(f"- {r['stage']} {r['slug']}: {r['image']}"
                         + ("" if b == "recommended" else f" - {_why(r)}"))
        lines.append("")
    return "\n".join(lines).encode("ascii", "replace").decode("ascii")


def _atomic_write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def write_outputs(doc, ladder, out_dir, review_md, day, note=None):
    out_json = Path(out_dir) / f"{day}.json"
    _atomic_write(out_json, (json.dumps(doc, indent=1, default=str) + "\n").encode("ascii"))
    md = Path(review_md)
    text = md.read_text(encoding="ascii", errors="replace") if md.is_file() else ""
    text = rq.splice_section(text, "presort",
                             render_section(doc, _rel(out_json, REPO), note))
    text = rq.splice_section(text, "ladder", render_ladder(ladder))
    _atomic_write(md, text.encode("ascii", "replace"))
    return out_json


def _progress_writer(task, eta_s):
    if not task:
        return None
    sys.path.insert(0, str(REPO / "ops" / "fleet_kit"))
    import fleet_headless as fh

    def note(pct, step, status="running"):
        fh.write_progress(str(REPO), task, pct, step,
                          int(eta_s * (100 - pct) / 100), status)
    return note


# --------------------------------------------------------------------------
# W50-LW-2 (MAIN ORDER 2026-12-13-1546): the operator's approve/reject logged
# beside the shadow verdict, and the agreement count over the logged pairs.
# A pair is an operator APPROVE_<stage> / REJECT of the stage's needauth at or
# after the record's `generated` time. Agree = recommended->approve or
# flagged->reject; needs-eye is a pair with no call (agree null). Read-only on
# images/; the pairs log is rewritten whole each run (derived, idempotent).
# --------------------------------------------------------------------------
DECISIONS_LOG = OUT_DIR / "decisions.jsonl"


def _ts(value):
    try:
        t = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.astimezone()


def operator_decision(man, slug, stage, since):
    """(decision, ts) of the operator's first approve/reject at or after
    `since`, or None."""
    approve = pl.APPROVE_OP.get(stage)
    needauth = pl.milestone_name(slug, stage, "needauth")
    for t in man.get("transitions") or []:
        if (t.get("actor") or "operator") != "operator":
            continue
        when = _ts(t.get("ts"))
        if when is None or since is None or when < since:
            continue
        if t.get("op") == approve:
            return "approved", t.get("ts")
        if t.get("op") == "REJECT" and str(t.get("src") or "").endswith(needauth):
            return "rejected", t.get("ts")
    return None


def _manifests(images, slug):
    images = Path(images)
    if not images.is_dir():
        return []
    return [m for m in sorted(images.glob(f"*/{slug}/manifest.json")) if m.is_file()]


def agreement_pairs(images=IMAGES, out_dir=OUT_DIR):
    pairs = {}
    for rec in sorted(Path(out_dir).glob("????-??-??.json")):
        try:
            doc = json.loads(rec.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        since = _ts(doc.get("generated"))
        for row in doc.get("rows") or []:
            slug, stage = row.get("slug"), row.get("stage")
            for m in _manifests(images, slug):
                man = pl.load_manifest(m.parent) or {}
                hit = operator_decision(man, slug, stage, since)
                if hit:
                    b = row.get("bucket")
                    agree = (None if b == "needs-eye" else
                             (b == "recommended") == (hit[0] == "approved"))
                    pairs[(stage, slug)] = {
                        "slug": slug, "stage": stage, "verdict": b, "decision": hit[0],
                        "decision_ts": hit[1], "agree": agree, "record": rec.name}
                    break
    return list(pairs.values())


def agreement_main(argv=None):
    ap = argparse.ArgumentParser(prog="lw_presort.py agreement")
    ap.add_argument("--images", default=str(IMAGES))
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    ap.add_argument("--log", default=None, help="pairs log (default <out-dir>/decisions.jsonl)")
    args = ap.parse_args(argv)
    rows = agreement_pairs(args.images, args.out_dir)
    log = Path(args.log) if args.log else Path(args.out_dir) / DECISIONS_LOG.name
    _atomic_write(log, "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)
                  .encode("ascii", "replace"))
    called = [r for r in rows if r["agree"] is not None]
    agree = sum(1 for r in called if r["agree"])
    eye = len(rows) - len(called)
    print(f"presort agreement: agree {agree} of {len(called)} called pairs; pairs "
          f"{len(rows)} (needs-eye {eye}, no call) -> {log.name}")
    return 0


def main(argv=None, fr_batch=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["agreement"]:
        return agreement_main(argv[1:])
    ap = argparse.ArgumentParser(prog="lw_presort.py")
    ap.add_argument("--images", default=str(IMAGES))
    ap.add_argument("--clean-root", default=str(CLEAN_ROOT))
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    ap.add_argument("--review-md", default=str(REVIEW_MD))
    ap.add_argument("--work-dir", default=None,
                    help="parent of this run's derived-reference dir (a fresh "
                         "run-* dir inside it is the only thing removed; "
                         "default: scratch root presort)")
    ap.add_argument("--date", default=None)
    ap.add_argument("--note", default=None)
    ap.add_argument("--progress", default=None, help="item-12 progress task name")
    ap.add_argument("--eta", type=int, default=3600)
    args = ap.parse_args(argv)
    day = args.date or datetime.now().strftime("%Y-%m-%d")
    note = _progress_writer(args.progress, args.eta)
    # --work-dir is operator-typed: derived references go in a fresh run dir
    # INSIDE it, and only that dir is removed - never the path handed in (a
    # mistyped images/ would be an unrecoverable delete, FLEET-COMMON item 9),
    # and two concurrent runs never sweep each other's references.
    parent = Path(args.work_dir) if args.work_dir else lw_paths.scratch_dir("presort")
    parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="run-", dir=parent))
    try:
        doc = presort(args.images, work, fr_batch=fr_batch, progress=note)
        ladder = ladder_rows(args.images, args.clean_root)
        out = write_outputs(doc, ladder, args.out_dir, args.review_md, day, args.note)
    except Exception:
        if note:
            note(0, "presort failed", "failed")
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)
    c = doc["counts"]
    print(f"presort: {sum(c.values())} slugs - recommended {c['recommended']}, "
          f"needs-eye {c['needs-eye']}, flagged {c['flagged']}; ladder {len(ladder)} "
          f"-> {out.name}")
    if note:
        note(100, f"done: rec {c['recommended']} eye {c['needs-eye']} flag {c['flagged']}",
             "done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
