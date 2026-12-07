"""Session 104 ruling R3 (docs/rulings/2026-12-07-session104-adjudication.md):
a Phase A SHADOW pre-sort of every slug waiting at NEEDAUTH, plus the R1
view-only "ladder candidates" section.

The pre-sort re-runs the stage gates on the submitted file, requires the
recorded verdict to reproduce, checks format + vision flags, and buckets each
slug into recommended / needs-eye / flagged. It NEVER approves, rejects,
submits or registers anything, and never writes a pipeline image - pinned
below with raising entry points and a byte+mtime snapshot of the image tree.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_final_pass as fp  # noqa: E402
import lw_first_pass as fpass  # noqa: E402
import lw_pipeline  # noqa: E402
import lw_presort as ps  # noqa: E402
import lw_review_queue as rq  # noqa: E402
from lw_g1_gate import DEFAULT_G1_THRESHOLDS, verdict  # noqa: E402

FAKE_FR = {"msssim": 0.995, "lpips": 0.01}
# The gates are size-agnostic; a small target keeps the final-pass deband fast.
SIZE = (320, 180)


@pytest.fixture(autouse=True)
def _small_target(monkeypatch):
    monkeypatch.setattr(ps, "TARGET", SIZE)


def _fake_fr(jobs):
    return {j["id"]: dict(FAKE_FR) for j in jobs}


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _smooth(w, h, seed=1):
    rng = np.random.default_rng(seed)
    small = rng.integers(0, 255, size=(9, 16, 3), dtype=np.uint8)
    return np.asarray(Image.fromarray(small).resize((w, h), Image.BICUBIC))


def _banded(w, h):
    """_smooth with a posterized 100->108 ramp on the left half: flat-step-flat
    runs, so the final-pass deband mask is non-empty."""
    a = _smooth(w, h, seed=3).copy()
    ramp = np.floor(np.linspace(100, 108, w // 2)).astype(np.uint8)
    a[:, :w // 2] = ramp[None, :, None]
    return a


def _manifest(folder, transitions):
    (folder / "manifest.json").write_text(
        json.dumps({"transitions": transitions}), encoding="ascii")


def _first_slug(images, slug="f1", recorded=None, tamper=False):
    folder = images / "1.First Pass Scratch" / slug
    folder.mkdir(parents=True)
    init = folder / f"{slug}_firstinitial.png"
    Image.fromarray(_smooth(32, 18)).save(init)
    na = folder / f"{slug}_firstneedauth.png"
    Image.open(init).resize(SIZE, Image.LANCZOS).save(na)
    lap, halo, _band = fpass.compute_numpy_metrics(str(init), str(na))
    metrics = fpass.assemble_metrics(dict(FAKE_FR), lap, halo, None)
    v = verdict(fpass.gate_metrics(metrics, "downscale-only"), DEFAULT_G1_THRESHOLDS)
    audit = {"gate": "G1", "metrics": metrics, "backend": "downscale-only",
             "verdict": v["verdict"], "reasons": v["reasons"],
             "source_choice": "firstinitial", "aspect_class": "ok",
             "crop_box": None, "cropped": False}
    if recorded:
        audit.update(recorded)
    sha = _sha(na)
    _manifest(folder, [
        {"op": "INTAKE"},
        {"op": "ANNOTATE", "audit": audit},
        {"op": "SUBMIT", "dst": na.name, "sha256_out": "0" * 64 if tamper else sha}])
    return folder


def _identity_guard(ref8, out8, mask, zone=2):
    """A pre-2c4fd32 lw_final_pass: no band guard, the deband mask is kept."""
    return out8, mask, {"regions": 0, "reverted_regions": 0, "reverted_px": 0,
                        "global_fallback": False}


def _revert_all_guard(ref8, out8, mask, zone=2):
    """A mask-changing tool version: every deband region falls back to input."""
    return ref8.copy(), np.zeros_like(mask), {
        "regions": 1, "reverted_regions": 1, "reverted_px": int(mask.sum()),
        "global_fallback": False}


def _final_slug(images, slug="z1", mask_shift=0.0, guard=None, legacy=False,
                params_patch=None):
    """A final slug as lw_final_pass submits it: SAVE_WORKING params (the
    recorded deband parameters + mask size), ANNOTATE G1+G2, SUBMIT.
    guard replaces fp.band_guard at submit time (the submitting tool version);
    legacy drops the band_guard key (records written before 2c4fd32)."""
    folder = images / "5.Final Scratch" / slug
    folder.mkdir(parents=True)
    src = _banded(*SIZE)
    init = folder / f"{slug}_finalinitial.png"
    Image.fromarray(src).save(init)
    with pytest.MonkeyPatch.context() as mp:
        if guard is not None:
            mp.setattr(fp, "band_guard", guard)
        out8, info = fp.process_array(src, SIZE)
    na = folder / f"{slug}_finalneedauth.png"
    fp.write_png(na, out8)
    metrics = fp.numpy_g1_metrics(info["reference"], out8)
    metrics.update(FAKE_FR)
    g1 = fp.g1_verdict(metrics)
    g2 = fp.g2_verdict(info["reference"], out8, info["mask"])
    worst = max((g1["verdict"], g2["verdict"]),
                key={"PASS": 0, "FLAG": 1, "FAIL": 2}.get)
    params = fp.save_working_params(info)
    if legacy:
        params["deband"].pop("band_guard", None)
    params["deband"]["mask_px"] += int(round(mask_shift * SIZE[0] * SIZE[1] / 100))
    params["deband"]["mask_pct"] += mask_shift
    if params_patch:
        params["deband"].update(params_patch)
    audit = {"gate": "G1+G2", "stage": "final", "verdict": worst,
             "reasons": g1["reasons"] + g2["reasons"],
             "g1": {"verdict": g1["verdict"], "metrics": metrics}, "g2": g2,
             "deband_mask_pct": info["mask_pct"] + mask_shift}
    _manifest(folder, [
        {"op": "START_FINAL"},
        {"op": "SAVE_WORKING", "tool": "lw_final_pass", "params": params,
         "dst": f"5.Final Scratch/{slug}/{slug}_finalworking_01.png",
         "sha256_out": _sha(na)},
        {"op": "ANNOTATE", "audit": audit},
        {"op": "SUBMIT", "dst": na.name, "sha256_in": _sha(na),
         "sha256_out": _sha(na)}])
    return folder, info


def _clean_slug(images, slug="c1"):
    folder = images / "3.Cleaning Scratch" / slug
    folder.mkdir(parents=True)
    init = folder / f"{slug}_cleaninitial.png"
    fp.write_png(init, _smooth(*SIZE, seed=5))
    na = folder / f"{slug}_cleanneedauth.png"
    na.write_bytes(init.read_bytes())
    _manifest(folder, [
        {"op": "START_CLEAN"},
        {"op": "SAVE_WORKING", "tool": "clean-scan",
         "dst": f"3.Cleaning Scratch/{slug}/{slug}_cleanworking_01.png",
         "audit": {"global_filter": {"halo_pct": 0.0, "lap_ratio": 1.0,
                                     "flagged": False, "reasons": []}}},
        {"op": "SUBMIT", "dst": na.name, "sha256_out": _sha(na)}])
    return folder


def _ladder_slug(images, clean_root, slug="dfz5w2g-abc"):
    folder = images / "3.Cleaning Scratch" / slug
    folder.mkdir(parents=True)
    Image.fromarray(_smooth(64, 36)).save(folder / f"{slug}_cleaninitial.png")
    _manifest(folder, [
        {"op": "START_CLEAN"},
        {"op": "SAVE_WORKING", "tool": "lama",
         "dst": f"3.Cleaning Scratch/{slug}/{slug}_cleanworking_01.png"},
        {"op": "SAVE_WORKING", "tool": "sdxl-animagine",
         "dst": f"3.Cleaning Scratch/{slug}/{slug}_cleanworking_02.png"}])
    run = clean_root / slug
    run.mkdir(parents=True)
    Image.fromarray(_smooth(64, 36)).save(run / f"{slug}_clean_cand.png")
    (run / f"{slug}_verify.json").write_text(json.dumps({
        "mask_area_pct": 4.59, "overlay_score": 0.0694,
        "verify": {"verdict": "pass", "flags": [], "metrics": {
            "outside_ssim": 1.0, "mad_outside": 0.0, "outside_max_abs": 0.0,
            "seam_ssim": 0.922177, "seam_step": 0.413, "residue_mf": 0.0}}}),
        encoding="ascii")
    return folder


def _snapshot(root):
    return {str(p.relative_to(root)): (p.stat().st_mtime_ns, _sha(p))
            for p in sorted(Path(root).rglob("*")) if p.is_file()}


# ---- bucket rules ---------------------------------------------------------
def test_bucket_all_pass_is_recommended():
    reviews = [{"name": n, "result": "pass"} for n in ("a", "b")]
    assert ps.bucket(reviews, blocking=[]) == "recommended"


def test_bucket_any_eye_is_needs_eye_and_any_flag_is_flagged():
    assert ps.bucket([{"name": "a", "result": "pass"},
                      {"name": "b", "result": "eye"}], []) == "needs-eye"
    assert ps.bucket([{"name": "a", "result": "eye"},
                      {"name": "b", "result": "flag"}], []) == "flagged"


def test_anat_flag_forces_flagged_even_when_every_reviewer_passes():
    reviews = [{"name": "a", "result": "pass"}]
    assert ps.bucket(reviews, blocking=["anat_spine"]) == "flagged"


def test_vision_flags_read_only_the_current_stage_window():
    man = {"transitions": [
        {"op": "ANNOTATE", "audit": {"gate": "vision-anat", "verdict": "FLAG",
                                     "reasons": ["anat_old"]}},
        {"op": "START_FINAL"},
        {"op": "ANNOTATE", "audit": {"gate": "vision-anat", "verdict": "FLAG",
                                     "reasons": ["anat_neck", "style_x"]}}]}
    vf = ps.vision_flags(man, "final")
    assert vf["blocking"] == ["anat_neck"]
    assert "anat_old" not in vf["blocking"]


# ---- stage re-runs --------------------------------------------------------
def test_first_pass_gate_reproduces_and_is_recommended(tmp_path):
    images = tmp_path / "images"
    _first_slug(images)
    doc = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)
    row = doc["rows"][0]
    assert row["slug"] == "f1" and row["stage"] == "first"
    assert row["rerun"]["verdict"] == row["recorded_verdict"] == "PASS"
    assert row["bucket"] == "recommended", row
    assert doc["counts"] == {"recommended": 1, "needs-eye": 0, "flagged": 0}


def test_unreproduced_recorded_verdict_is_needs_eye(tmp_path):
    images = tmp_path / "images"
    _first_slug(images, recorded={"verdict": "FLAG", "reasons": ["halo_pct 0.9 > flag"]})
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert row["bucket"] == "needs-eye"
    assert any(r["name"] == "gate_rerun" and r["result"] == "eye"
               for r in row["reviews"])


def test_waiting_bytes_not_the_gated_bytes_is_flagged(tmp_path):
    images = tmp_path / "images"
    _first_slug(images, tamper=True)
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert row["bucket"] == "flagged"


def test_final_pass_g1_g2_reproduce(tmp_path):
    images = tmp_path / "images"
    _final_slug(images)
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert row["stage"] == "final"
    assert row["rerun"]["g2"] == "PASS"
    assert row["rerun"]["verdict"] == row["recorded_verdict"]
    assert row["bucket"] == "recommended", row


def test_final_recorded_mask_not_reproducible_needs_eye_not_flagged(tmp_path):
    images = tmp_path / "images"
    _final_slug(images, mask_shift=0.5)
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert row["bucket"] == "needs-eye"
    assert "recorded deband mask not reproducible" in row["rerun"]["error"]


def test_final_rechecks_the_recorded_mask_when_the_tool_changed_it(tmp_path, monkeypatch):
    """LEDGER 411: band_guard (2c4fd32) changes the deband mask, so a re-run
    with TODAY's lw_final_pass read 105-cleanup needs-eye (G2 mask mismatch).
    The slug was submitted by a pre-guard tool; presort must grade the waiting
    bytes against the mask recorded at submit time, not today's mask."""
    images = tmp_path / "images"
    _folder, info = _final_slug(images, guard=_identity_guard, legacy=True)
    assert info["mask_px"] > 0  # the fixture really has a deband mask
    monkeypatch.setattr(fp, "band_guard", _revert_all_guard)  # today's tool
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert "error" not in row["rerun"], row["rerun"]
    assert row["rerun"]["g2"] == "PASS"
    assert row["rerun"]["mask_px"] == info["mask_px"]
    assert row["rerun"]["verdict"] == row["recorded_verdict"]
    assert row["bucket"] == ("recommended" if row["recorded_verdict"] == "PASS"
                             else "needs-eye"), row


def test_final_guarded_record_rechecks_after_tool_drops_the_guard(tmp_path, monkeypatch):
    images = tmp_path / "images"
    _folder, info = _final_slug(images, guard=_revert_all_guard)
    assert info["mask_px"] == 0 and info["band_guard"]["reverted_px"] > 0
    monkeypatch.setattr(fp, "band_guard", _identity_guard)  # another tool version
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert "error" not in row["rerun"], row["rerun"]
    assert row["rerun"]["mask_px"] == 0 and row["rerun"]["g2"] == "PASS"
    assert row["bucket"] == "recommended", row


def test_final_guarded_record_with_changed_bytes_in_a_reverted_region_needs_eye(tmp_path):
    """The record says every region reverted to the input, but the waiting
    bytes changed inside one: the recorded mask does not describe them."""
    images = tmp_path / "images"
    folder, _info = _final_slug(images, guard=_revert_all_guard)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(fp, "band_guard", _identity_guard)
        out8, info2 = fp.process_array(np.asarray(Image.open(
            folder / "z1_finalinitial.png").convert("RGB")), SIZE)
    assert not np.array_equal(out8, info2["reference"])
    na = folder / "z1_finalneedauth.png"
    fp.write_png(na, out8)
    man = json.loads((folder / "manifest.json").read_text(encoding="ascii"))
    for t in man["transitions"]:
        if t["op"] in ("SUBMIT", "SAVE_WORKING"):
            t["sha256_out"] = _sha(na)
            t["sha256_in"] = _sha(na)
    (folder / "manifest.json").write_text(json.dumps(man), encoding="ascii")
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert row["bucket"] == "needs-eye"
    assert "recorded deband mask not reproducible" in row["rerun"]["error"]


def test_final_without_recorded_deband_params_needs_eye(tmp_path):
    images = tmp_path / "images"
    folder, _info = _final_slug(images)
    man = json.loads((folder / "manifest.json").read_text(encoding="ascii"))
    man["transitions"] = [t for t in man["transitions"] if t["op"] != "SAVE_WORKING"]
    (folder / "manifest.json").write_text(json.dumps(man), encoding="ascii")
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert row["bucket"] == "needs-eye"
    assert "no recorded deband params" in row["rerun"]["error"]


def test_final_recorded_mask_sha256_is_checked_when_present(tmp_path):
    """Forward contract for the LEDGER field gap: once lw_final_pass records
    mask_sha256 (sha256 of np.packbits(output-scale mask)), presort checks it."""
    images = tmp_path / "images"
    _final_slug(images, params_patch={"mask_sha256": "0" * 64})
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert row["bucket"] == "needs-eye"
    assert "mask_sha256" in row["rerun"]["error"]
    images2 = tmp_path / "images2"
    _f, info = _final_slug(images2)
    good = hashlib.sha256(np.packbits(info["mask"]).tobytes()).hexdigest()
    images3 = tmp_path / "images3"
    _final_slug(images3, params_patch={"mask_sha256": good})
    row = ps.presort(images3, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert "error" not in row["rerun"], row["rerun"]


def test_format_off_target_is_flagged(tmp_path):
    images = tmp_path / "images"
    folder, _info = _final_slug(images)
    na = folder / "z1_finalneedauth.png"
    Image.open(na).convert("RGBA").save(na)
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert row["bucket"] == "flagged"
    assert any(r["name"] == "format" and r["result"] == "flag" for r in row["reviews"])


def test_clean_passthrough_without_a_stage_gate_needs_eye(tmp_path):
    images = tmp_path / "images"
    _clean_slug(images)
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert row["stage"] == "clean"
    assert row["bucket"] == "needs-eye"
    rr = {r["name"]: r["result"] for r in row["reviews"]}
    assert rr["gate_rerun"] == "pass" and rr["recorded_gate"] == "eye"


def test_anat_vision_flag_on_record_forces_flagged(tmp_path):
    images = tmp_path / "images"
    folder = _first_slug(images)
    man = json.loads((folder / "manifest.json").read_text(encoding="ascii"))
    man["transitions"].insert(2, {"op": "ANNOTATE", "audit": {
        "gate": "vision-anat", "verdict": "FLAG", "reasons": ["anat_hands"]}})
    (folder / "manifest.json").write_text(json.dumps(man), encoding="ascii")
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert row["bucket"] == "flagged" and row["blocking_flags"] == ["anat_hands"]


# ---- the shadow rail ------------------------------------------------------
def test_never_approves_rejects_submits_or_writes_an_image(tmp_path, monkeypatch):
    images = tmp_path / "images"
    clean_root = tmp_path / "clean"
    _first_slug(images)
    _final_slug(images)
    _clean_slug(images)
    _ladder_slug(images, clean_root)
    before = _snapshot(images)
    before_clean = _snapshot(clean_root)

    def boom(*a, **k):
        raise AssertionError("pre-sort called a pipeline mutation entry point")

    for name in ("cmd_approve", "cmd_reject", "cmd_submit", "cmd_save_working",
                 "cmd_start_stage", "cmd_reopen", "cmd_remove", "cmd_finalize",
                 "cmd_annotate", "main"):
        monkeypatch.setattr(lw_pipeline, name, boom)
    real_popen = subprocess.Popen

    def guarded_popen(argv, *a, **k):
        if any("lw_pipeline" in str(x) for x in argv):
            raise AssertionError(f"pre-sort shelled lw_pipeline: {argv}")
        return real_popen(argv, *a, **k)

    monkeypatch.setattr(subprocess, "Popen", guarded_popen)
    out_dir = tmp_path / "presort"
    md = tmp_path / "control" / "review_queue.md"
    rc = ps.main(["--images", str(images), "--clean-root", str(clean_root),
                  "--out-dir", str(out_dir), "--review-md", str(md),
                  "--work-dir", str(tmp_path / "work"), "--date", "2026-12-07"],
                 fr_batch=_fake_fr)
    assert rc == 0
    assert _snapshot(images) == before
    assert _snapshot(clean_root) == before_clean
    doc = json.loads((out_dir / "2026-12-07.json").read_text(encoding="ascii"))
    assert sum(doc["counts"].values()) == 3


def test_source_names_no_mutating_pipeline_verb():
    src = Path(ps.__file__).read_text(encoding="ascii")
    for verb in ("cmd_approve", "cmd_reject", "cmd_submit", "cmd_save_working",
                 '"approve"', '"reject"', '"submit"', '"save-working"'):
        assert verb not in src, verb


def test_fr_child_runs_in_metrics_venv_without_a_window(tmp_path, monkeypatch):
    seen = {}

    def fake_run(argv, **kw):
        seen["argv"], seen["kw"] = argv, kw
        out = json.dumps({"id": "a", "fr": {"ms_ssim": 0.99, "lpips": 0.02}})
        return subprocess.CompletedProcess(argv, 0, stdout="banner\n" + out + "\n",
                                           stderr="")

    monkeypatch.setattr(ps.subprocess, "run", fake_run)
    res = ps.fr_batch_metrics_venv([{"id": "a", "dist": "d", "ref": "r",
                                     "source": "r"}], tmp_path)
    assert res == {"a": {"msssim": 0.99, "lpips": 0.02}}
    assert ".venv-metrics" in str(seen["argv"][0])
    assert seen["kw"]["creationflags"] == ps.NO_WINDOW


# ---- outputs --------------------------------------------------------------
def test_outputs_json_and_review_md_section(tmp_path):
    images = tmp_path / "images"
    clean_root = tmp_path / "clean"
    _first_slug(images)
    _ladder_slug(images, clean_root)
    md = tmp_path / "control" / "review_queue.md"
    md.parent.mkdir(parents=True)
    md.write_text("# LW review queue - slugs waiting for approval\n\nState scanned: T.\n",
                  encoding="ascii")
    out_dir = tmp_path / "presort"
    assert ps.main(["--images", str(images), "--clean-root", str(clean_root),
                    "--out-dir", str(out_dir), "--review-md", str(md),
                    "--work-dir", str(tmp_path / "work"), "--date", "2026-12-07"],
                   fr_batch=_fake_fr) == 0
    text = md.read_text(encoding="ascii")
    assert text.isascii() and "\r" not in text
    assert text.index("Shadow pre-sort") < text.index("State scanned: T.")
    assert "recommended 1" in text and "f1" in text
    assert "Ladder candidates" in text
    raw = (out_dir / "2026-12-07.json").read_bytes()
    assert raw.isascii()
    doc = json.loads(raw)
    assert doc["shadow"] is True and doc["rows"][0]["bucket"] == "recommended"


def test_ladder_section_is_view_only_with_two_operator_commands(tmp_path):
    images = tmp_path / "images"
    clean_root = tmp_path / "clean"
    folder = _ladder_slug(images, clean_root)
    man_before = (folder / "manifest.json").read_bytes()
    rows = ps.ladder_rows(images, clean_root, prefixes=("dfz5w2g",))
    assert len(rows) == 1
    r = rows[0]
    assert r["slug"] == "dfz5w2g-abc"
    assert r["candidate"].endswith("dfz5w2g-abc_clean_cand.png")
    assert r["engines"] == ["lama", "sdxl-animagine"]
    text = ps.render_ladder(rows)
    assert "seam_ssim 0.9222" in text
    assert ("python tools/lw_pipeline.py save-working dfz5w2g-abc --from "
            in text and "--tool lama --allow-ladder" in text)
    assert "python tools/lw_pipeline.py submit dfz5w2g-abc --actor operator" in text
    assert (folder / "manifest.json").read_bytes() == man_before


def test_ladder_missing_candidate_is_reported_not_skipped(tmp_path):
    rows = ps.ladder_rows(tmp_path / "images", tmp_path / "clean",
                          prefixes=("image3",))
    assert rows == [{"prefix": "image3", "slug": None, "missing": "no slug folder"}]
    assert "image3" in ps.render_ladder(rows)


def test_review_queue_rerender_keeps_presort_sections_on_top(tmp_path):
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"generated_ts": "T", "images": {}}), encoding="ascii")
    out = tmp_path / "review_queue.md"
    text = rq.splice_section("", "presort", "## Shadow pre-sort\n\nbody\n")
    text = rq.splice_section(text, "ladder", "## Ladder candidates\n\nL\n")
    out.write_text(text, encoding="ascii")
    assert rq.main(["--state", str(state), "--images", str(tmp_path),
                    "--out", str(out)]) == 0
    new = out.read_text(encoding="ascii")
    assert new.index("Shadow pre-sort") < new.index("Ladder candidates") < new.index("Waiting: 0")
    again = rq.splice_section(new, "presort", "## Shadow pre-sort\n\nbody2\n")
    assert "body2" in again and "body\n" not in again and again.count("Shadow pre-sort") == 1


@pytest.mark.parametrize("stage", ["first", "clean", "final"])
def test_queue_lists_only_needauth_folders(tmp_path, stage):
    images = tmp_path / "images"
    {"first": _first_slug, "clean": _clean_slug, "final": _final_slug}[stage](images)
    (images / "5.Final Scratch" / "editing").mkdir(parents=True)
    q = ps.queue(images)
    assert [(i["stage"]) for i in q] == [stage]


# ------------------------------------------- submit-time provenance round trip
def test_final_round_trip_tool_recorded_mask_sha256_is_honored(tmp_path):
    """lw_final_pass now records mask_sha256 + guard_zone itself; presort
    re-derives the same mask and honors the record (no patch involved)."""
    images = tmp_path / "images"
    folder, info = _final_slug(images)
    deb = ps.recorded_final_params(json.loads(
        (folder / "manifest.json").read_text(encoding="ascii")))["deband"]
    assert deb["mask_sha256"] == ps.mask_sha256(info["mask"])
    assert deb["guard_zone"] == fp.GUARD_ZONE
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert "error" not in row["rerun"], row["rerun"]
    assert row["rerun"]["mask_source"] == "recorded"
    assert row["bucket"] == ("recommended" if row["recorded_verdict"] == "PASS"
                             else "needs-eye"), row


def test_final_round_trip_guarded_record_hash_is_honored(tmp_path):
    images = tmp_path / "images"
    _folder, info = _final_slug(images, guard=_revert_all_guard)
    assert info["mask_px"] == 0
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert "error" not in row["rerun"], row["rerun"]
    assert row["bucket"] == "recommended", row


def test_final_round_trip_mismatched_hash_same_px_needs_eye(tmp_path):
    """Same mask_px, different mask bytes: the pixel-count pin alone would pass;
    the recorded hash catches it."""
    images = tmp_path / "images"
    _f, info = _final_slug(tmp_path / "probe")
    m = info["mask"].copy()
    on, off = np.argwhere(m)[0], np.argwhere(~m)[0]
    m[tuple(on)], m[tuple(off)] = False, True
    assert int(m.sum()) == info["mask_px"]
    _final_slug(images, params_patch={"mask_sha256": ps.mask_sha256(m)})
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert row["bucket"] == "needs-eye"
    assert "mask_sha256 differs" in row["rerun"]["error"]


# ---- work dir cleanup (adversarial review 2026-12-07) -----------------------
def test_main_never_deletes_a_preexisting_work_dir_or_its_files(tmp_path):
    """--work-dir is operator-typed: main() must remove only what this run
    created, never the directory it was handed (a direct rmtree of a mistyped
    path such as images/ is an unrecoverable delete, FLEET-COMMON item 9)."""
    images = tmp_path / "images"
    clean_root = tmp_path / "clean"
    _first_slug(images)
    work = tmp_path / "precious"
    work.mkdir()
    keep = work / "operator_file.png"
    keep.write_bytes(b"irreplaceable")
    assert ps.main(["--images", str(images), "--clean-root", str(clean_root),
                    "--out-dir", str(tmp_path / "presort"),
                    "--review-md", str(tmp_path / "control" / "review_queue.md"),
                    "--work-dir", str(work), "--date", "2026-12-07"],
                   fr_batch=_fake_fr) == 0
    assert keep.read_bytes() == b"irreplaceable"
    assert sorted(p.name for p in work.iterdir()) == ["operator_file.png"]


# ---- adversarial review nits 2026-12-07 (LEDGER 419) ------------------------
def _write_final(images, slug, src, out8, params, audit):
    folder = images / "5.Final Scratch" / slug
    folder.mkdir(parents=True)
    Image.fromarray(src).save(folder / f"{slug}_finalinitial.png")
    na = folder / f"{slug}_finalneedauth.png"
    fp.write_png(na, out8)
    _manifest(folder, [
        {"op": "START_FINAL"},
        {"op": "SAVE_WORKING", "tool": "lw_final_pass", "params": params,
         "dst": f"5.Final Scratch/{slug}/{slug}_finalworking_01.png",
         "sha256_out": _sha(na)},
        {"op": "ANNOTATE", "audit": audit},
        {"op": "SUBMIT", "dst": na.name, "sha256_in": _sha(na),
         "sha256_out": _sha(na)}])
    return folder


def _audit(g1_ref, out8, g2):
    metrics = fp.numpy_g1_metrics(g1_ref, out8)
    metrics.update(FAKE_FR)
    g1 = fp.g1_verdict(metrics)
    worst = max((g1["verdict"], g2["verdict"]),
                key={"PASS": 0, "FLAG": 1, "FAIL": 2}.get)
    return {"gate": "G1+G2", "stage": "final", "verdict": worst,
            "reasons": g1["reasons"] + g2["reasons"],
            "g1": {"verdict": g1["verdict"], "metrics": metrics}, "g2": g2}


def _faced_final_slug(images, slug="fz1", record=True, leak=False):
    """A final slug submitted with face repair APPLIED, as process_slug does
    it: deband runs on the face-repaired frame, G1 against _finalinitial, G2 =
    deband-mask identity vs face_src + composite identity outside
    (deband mask | face union) vs _finalinitial."""
    src = _banded(*SIZE)
    union = np.zeros(src.shape[:2], dtype=bool)
    union[60:100, 40:80] = True  # inside the posterized ramp: the deband mask moves
    face_src = src.copy()
    face_src[union] = 30
    out8, info = fp.process_array(face_src, SIZE)
    if leak:
        out8 = out8.copy()
        y, x = np.argwhere(~(info["mask"] | union))[-1]  # outside both masks
        out8[y, x] ^= 1
    face = {"face_repair": "applied", "accepted": 1, "checkpoint": "ck",
            "union_mask": union, "union_px": int(union.sum()), "leak_px": 0}
    fm = fp.face_mask_record(src, union, info["mask"], SIZE) if record else None
    params = fp.save_working_params(info, face, fm)
    g2 = fp.g2_verdict(info["reference"], out8, info["mask"])
    g2["composite_outside_px"] = int(np.any(
        (src != out8) & ~(info["mask"] | union)[..., None], axis=2).sum())
    if g2["composite_outside_px"]:
        g2["verdict"] = "FAIL"
    folder = _write_final(images, slug, src, out8, params, _audit(src, out8, g2))
    return folder, info, fm


def test_final_face_applied_slug_is_graded_with_the_face_union_excluded(tmp_path):
    """Finding 1: with face repair applied the deband ran on face_src, so a
    re-derive from _finalinitial missed the mask and the face edit read as an
    outside-mask change. Presort reads the recorded face masks instead."""
    images = tmp_path / "images"
    _folder, info, fm = _faced_final_slug(images)
    assert fm["deband_xor_px"] > 0  # the fixture really moves the deband mask
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert "error" not in row["rerun"], row["rerun"]
    assert row["rerun"]["g2"] == "PASS"
    assert row["rerun"]["mask_px"] == info["mask_px"]
    assert row["rerun"]["face_union_px"] == fm["union_px"]
    assert row["rerun"]["verdict"] == row["recorded_verdict"]


def test_final_face_applied_edit_outside_both_masks_fails_g2(tmp_path):
    images = tmp_path / "images"
    _faced_final_slug(images, leak=True)
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert "error" not in row["rerun"], row["rerun"]
    assert row["rerun"]["g2"] == "FAIL"


def test_final_face_applied_without_a_face_mask_record_needs_eye(tmp_path):
    images = tmp_path / "images"
    _faced_final_slug(images, record=False)
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert row["bucket"] == "needs-eye"
    assert "face mask record" in row["rerun"]["error"]


def test_final_face_union_tampered_needs_eye(tmp_path):
    images = tmp_path / "images"
    folder, _info, fm = _faced_final_slug(images)
    man = json.loads((folder / "manifest.json").read_text(encoding="ascii"))
    sw = next(t for t in man["transitions"] if t["op"] == "SAVE_WORKING")
    sw["params"]["face_masks"]["union_sha256"] = "0" * 64
    (folder / "manifest.json").write_text(json.dumps(man), encoding="ascii")
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert row["bucket"] == "needs-eye"
    assert "union" in row["rerun"]["error"]


def _guarded_with_quiet_kept_region():
    """Finding 3: a reverted noisy-flat patch (reverted_px > 0) plus a 4 px
    deband region in a flat 18x18 patch whose deband moves no pixel (the
    feather weight is tiny), so band_guard KEEPS it (zero delta is never bad)
    while the waiting bytes equal the input there."""
    w, h = SIZE  # test_lw_final_pass._banded: texture left, 1-level ramp right
    rng = np.random.default_rng(0)
    a = np.zeros((h, w, 3), dtype=np.uint8)
    a[:, :w // 2] = rng.integers(0, 256, size=(h, w // 2, 3), dtype=np.uint8)
    a[:, w // 2:] = (100 + np.arange(w - w // 2) // 20).astype(np.uint8)[None, :, None]
    a[:90, :160] = np.repeat(_noisy_flat6()[..., None], 3, axis=2)
    a[120:138, 60:78] = 120
    a[120:138, 69:78] = 121
    return a


def _noisy_flat6(w=160, h=90, seed=6):
    rng = np.random.default_rng(seed)
    img = rng.integers(16, 20, size=(h, w)).astype(np.float64)
    img[rng.random((h, w)) < 0.02] = 22
    img[38:50, 55:85] = rng.integers(17, 19, size=(12, 30))
    img[43:45, 60:80] = 18
    return img.astype(np.uint8)


def test_band_guard_rebuild_keeps_a_kept_region_where_no_pixel_changed():
    a = _guarded_with_quiet_kept_region()
    out8, info = fp.process_array(a, SIZE)
    g = info["band_guard"]
    assert g["reverted_px"] > 0 and not g["global_fallback"]
    quiet = info["mask"][100:160, 40:100]
    assert quiet.any()  # the kept region is in the recorded mask ...
    assert not (out8 != info["reference"]).any(axis=2)[100:160, 40:100].any()  # ... unchanged
    ref8, mask = ps.pinned_reference_and_mask(a, out8, fp.save_working_params(info), SIZE)
    assert int(mask.sum()) == info["mask_px"]
    assert np.array_equal(mask, info["mask"])


def test_final_guarded_record_with_quiet_kept_region_is_recommended(tmp_path):
    images = tmp_path / "images"
    a = _guarded_with_quiet_kept_region()
    out8, info = fp.process_array(a, SIZE)
    g2 = fp.g2_verdict(info["reference"], out8, info["mask"])
    _write_final(images, "q1", a, out8, fp.save_working_params(info),
                 _audit(info["reference"], out8, g2))
    row = ps.presort(images, tmp_path / "work", fr_batch=_fake_fr)["rows"][0]
    assert "error" not in row["rerun"], row["rerun"]
    assert row["rerun"]["verdict"] == row["recorded_verdict"]