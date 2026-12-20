"""Read-only eye-check census over 5.Final Scratch (FACE-BRINGUP pre-step 4).

ROADMAP FACE-BRINGUP: "Before step 4: a list of really eye-flagged slugs
(flag_slugs or an eye_specular census) to calibrate the gate." This tool runs
the same detector + lw_face_guard.eye_check the final pass uses over every
`<slug>/<slug>_finalinitial.png` and writes ONE JSON report:

  images, flagged          counts
  slugs                    slug -> {flagged, flags, faces: [eye_check reps]}
  tallies                  faces, flags / notes / skips by kind
  flag_slugs               slug -> [flags], the config/final_pass.json shape
  detect_failed            [{slug, reason}] - load_failed | detect_failed |
                           check_failed

flag_slugs is a review list, not a config patch: the final pass applies a
config flag_slugs entry to EVERY face with visible eyes in that image, and it
finds eye_specular itself. Copy over only slugs whose faces were inspected.

It never writes, moves or approves an image; a bad slug is recorded and the
census goes on. Raw detector errors go to stderr only (never into the report).
When no image could be checked it exits 1 and leaves the last report alone.

Usage:
  python tools/lw_eye_census.py [--root DIR] [--out FILE] [--limit N]

CI constraint: PIL + numpy + stdlib at import; the default detector (the
ComfyUI-venv lw_face_detect.py subprocess, CREATE_NO_WINDOW) is imported
lazily from lw_final_pass only when no detector is injected.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lw_face_guard  # noqa: E402
import lw_paths  # noqa: E402  (sibling tool, not a package)

ROOT = lw_paths.repo_root()
FINAL_SCRATCH = ROOT / "images" / "5.Final Scratch"
DEFAULT_OUT = ROOT / "ops" / "runtime" / "eye_census.json"
SUFFIX = "_finalinitial.png"
_KIND = re.compile(r"_\d+$")


def find_inputs(root):
    """[(slug, path)] for every root/<slug>/<slug>_finalinitial.png, sorted."""
    root = Path(root)
    if not root.is_dir():
        return []
    out = []
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        p = d / f"{d.name}{SUFFIX}"
        if p.is_file():
            out.append((d.name, p))
    return out


def _kind(tag):
    """eye_specular_6 -> eye_specular; external:x stays external."""
    if tag.startswith("external:"):
        return "external"
    return _KIND.sub("", tag)


def _bump(d, key):
    d[key] = d.get(key, 0) + 1


def _load_rgb(path):
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB"))


def census(items, detect, load=_load_rgb):
    """Run eye_check over [(slug, path)] with `detect(path) -> det`."""
    rep = {"images": len(items), "flagged": 0, "slugs": {},
           "tallies": {"faces": 0, "flags": {}, "notes": {}, "skips": {}},
           "flag_slugs": {}, "detect_failed": []}
    tl = rep["tallies"]
    for slug, path in items:
        try:
            rgb8 = load(path)
        except Exception as exc:  # noqa: BLE001 - degraded mode, logged
            print(f"{slug}: load failed: {exc}", file=sys.stderr)
            rep["detect_failed"].append({"slug": slug, "reason": "load_failed"})
            continue
        try:
            det = detect(path)
        except Exception as exc:  # noqa: BLE001 - degraded mode, logged
            print(f"{slug}: face detect failed: {exc}", file=sys.stderr)
            rep["detect_failed"].append(
                {"slug": slug, "reason": "detect_failed"})
            continue
        try:
            faces = [lw_face_guard.eye_check(rgb8, f, det.get("eyes", []))
                     for f in det.get("faces", [])]
        except Exception as exc:  # noqa: BLE001 - degraded mode, logged
            print(f"{slug}: eye check failed: {exc!r}", file=sys.stderr)
            rep["detect_failed"].append(
                {"slug": slug, "reason": "check_failed"})
            continue
        flags = []
        for f in faces:
            tl["faces"] += 1
            if f.get("skip"):
                _bump(tl["skips"], f["skip"])
            for t in f.get("flags", []):
                _bump(tl["flags"], _kind(t))
                if t not in flags:
                    flags.append(t)
            for t in f.get("notes", []):
                _bump(tl["notes"], _kind(t))
        flagged = bool(flags)
        rep["slugs"][slug] = {"flagged": flagged, "flags": flags,
                              "faces": faces}
        if flagged:
            rep["flagged"] += 1
            rep["flag_slugs"][slug] = flags
    return rep


def write_json(path, obj):
    """Atomic ASCII + LF JSON write."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes((json.dumps(obj, indent=2, sort_keys=True,
                                ensure_ascii=True) + "\n").encode("ascii"))
    tmp.replace(path)
    return path


def _default_detect():
    import lw_final_pass  # lazy: pulls lw_comfy + the G1 gate
    return lw_final_pass._detect_faces


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(FINAL_SCRATCH))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--limit", type=int, default=0,
                    help="census only the first N slugs (0 = all)")
    a = ap.parse_args(argv)
    items = find_inputs(a.root)
    if a.limit > 0:
        items = items[:a.limit]
    t0 = time.time()
    rep = census(items, _default_detect())
    if not rep["slugs"]:
        print(f"eye census: nothing checked ({rep['images']} images, "
              f"{len(rep['detect_failed'])} failed) - no report written",
              file=sys.stderr)
        return 1
    rep["root"] = "5.Final Scratch" if Path(a.root) == FINAL_SCRATCH else (
        Path(a.root).name)
    rep["elapsed_s"] = round(time.time() - t0, 1)
    write_json(a.out, rep)
    print(f"eye census: {rep['images']} images, {rep['flagged']} flagged, "
          f"{len(rep['detect_failed'])} failed -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
