"""Headless ComfyUI helper for the stage-3 face/eye pass (FACE-BRINGUP).

Builds the masked FaceDetailer workflow (Impact Pack) as an API-format graph,
the localhost-only server command line, and a submit-and-poll loop over the
ComfyUI HTTP API. Stdlib only; HTTP is injectable so tests never touch a
socket. The install lives OUTSIDE the repo (comfy_dir(): $LW_COMFY_DIR, else
ComfyUI beside the LW sidecar scratch root); a missing install is the caller's degraded mode (final pass keeps
face_repair=skipped), never a crash.

Doctrine (RESTORATION_PLAN 2.3): masked repair only - FaceDetailer with
noise_mask=True inpaints inside the detected face mask; the workflow never
contains a photo face restorer (CodeFormer / GFPGAN are a hard exclusion).
Bench and parameter provenance: docs/research/2026-12-07-face-bringup-bench.md.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

import lw_paths
import lw_ports

COMFY_ENV = "LW_COMFY_DIR"
DEFAULT_DETECTOR = "bbox/face_yolov8m.pt"
DEFAULT_DENOISE = 0.30  # bench set B (2026-12-07): no iris colour drift
DENOISE_RANGE = (0.05, 0.6)  # above 0.6 a face detailer re-draws, not repairs
MASK_SUFFIX = "_mask"
POSITIVE = ("masterpiece, best quality, very aesthetic, absurdres, detailed face, "
            "detailed eyes, beautiful eyes, symmetrical eyes, clean lineart")
NEGATIVE = ("lowres, worst quality, low quality, bad anatomy, blurry, jpeg artifacts, "
            "deformed eyes, asymmetrical eyes, extra eyes, cross-eyed, 3d, realistic, "
            "photo, watermark, signature, text")


def comfy_dir():
    """The ComfyUI install: $LW_COMFY_DIR, else <sidecar>/LW/ComfyUI (resolved at call time)."""
    env = os.environ.get(COMFY_ENV, "").strip()
    return Path(env) if env else lw_paths.scratch_root().parent / "ComfyUI"


class ComfyError(RuntimeError):
    """A ComfyUI prompt finished with a non-success status."""


def facedetailer_workflow(ckpt, image_name, prefix, *, seed, denoise=DEFAULT_DENOISE,
                          steps=24, cfg=5.0, detector=DEFAULT_DETECTOR,
                          positive=POSITIVE, negative=NEGATIVE):
    """API-format graph: load -> detect face -> masked FaceDetailer -> save image + mask."""
    lo, hi = DENOISE_RANGE
    if not lo <= denoise <= hi:
        raise ValueError(f"denoise {denoise} outside {DENOISE_RANGE}")
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}},
        "2": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": positive, "clip": ["1", 1]}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": negative, "clip": ["1", 1]}},
        "5": {"class_type": "UltralyticsDetectorProvider", "inputs": {"model_name": detector}},
        "6": {"class_type": "FaceDetailer", "inputs": {
            "image": ["2", 0], "model": ["1", 0], "clip": ["1", 1], "vae": ["1", 2],
            "positive": ["3", 0], "negative": ["4", 0], "bbox_detector": ["5", 0],
            "guide_size": 1024, "guide_size_for": True, "max_size": 2048,
            "seed": int(seed), "steps": int(steps), "cfg": float(cfg),
            "sampler_name": "dpmpp_2m", "scheduler": "karras", "denoise": float(denoise),
            "feather": 8, "noise_mask": True, "force_inpaint": True,
            "bbox_threshold": 0.5, "bbox_dilation": 10, "bbox_crop_factor": 2.0,
            "sam_detection_hint": "center-1", "sam_dilation": 0, "sam_threshold": 0.93,
            "sam_bbox_expansion": 0, "sam_mask_hint_threshold": 0.7,
            "sam_mask_hint_use_negative": "False", "drop_size": 64, "wildcard": "",
            "cycle": 1, "inpaint_model": False, "noise_mask_feather": 20,
            "tiled_encode": False, "tiled_decode": False}},
        "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0],
                                                   "filename_prefix": prefix}},
        "8": {"class_type": "MaskToImage", "inputs": {"mask": ["6", 3]}},
        "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0],
                                                   "filename_prefix": prefix + MASK_SUFFIX}},
    }


def server_cmd(comfy_dir, port, out_dir, in_dir):
    """ComfyUI main.py argv bound to 127.0.0.1 on a port inside LW's block."""
    if not lw_ports.in_block(port):
        raise ValueError(f"port {port} outside LW block {lw_ports.LW_BLOCK}")
    comfy_dir = Path(comfy_dir)
    py = comfy_dir / "venv" / "Scripts" / "python.exe"
    return [str(py), str(comfy_dir / "main.py"), "--listen", "127.0.0.1",
            "--port", str(port), "--disable-auto-launch",
            "--output-directory", str(out_dir), "--input-directory", str(in_dir)]


def popen_kwargs():
    """No console window, no inherited stdin (Legion focus-steal rule)."""
    return {"stdin": subprocess.DEVNULL,
            "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}


def _http_get(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read())


def _http_post(url, data):
    req = urllib.request.Request(url, data=json.dumps(data).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def run_prompt(base, workflow, *, http_get=_http_get, http_post=_http_post,
               sleep=time.sleep, timeout_s=900, clock=time.monotonic):
    """Queue one workflow and poll /history; return {'image': [...], 'mask': [...]}."""
    pid = http_post(base + "/prompt", {"prompt": workflow})["prompt_id"]
    t0 = clock()
    while True:
        hist = http_get(f"{base}/history/{pid}")
        if pid in hist:
            break
        if clock() - t0 > timeout_s:
            raise TimeoutError(f"comfy prompt {pid} not done in {timeout_s}s")
        sleep(1)
    entry = hist[pid]
    status = entry.get("status", {}).get("status_str")
    if status != "success":
        raise ComfyError(f"comfy prompt {pid} status {status!r}")
    files = [i["filename"] for o in entry.get("outputs", {}).values()
             for i in o.get("images", [])]
    masks = [f for f in files if MASK_SUFFIX + "_" in f]
    return {"image": [f for f in files if f not in masks], "mask": masks}
