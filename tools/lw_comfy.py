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
import shutil
import subprocess
import time
import urllib.request
from contextlib import contextmanager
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


# Eye redraw (docs/research/2026-12-07-eye-redraw.md, LEDGER 415 follow-up):
# the face pass at 0.30 keeps a broken eye's shape, so a flagged face's eyes
# are redrawn on their own. Python crops the eye region (lw_face_guard.
# eye_crop_box, x EYE_CROP_FACTOR around the eye mask), upscales it so the long
# side is EYE_CROP_LONG px and blurs the mask; ComfyUI inpaints the crop with
# core nodes only (InpaintModelConditioning + DifferentialDiffusion + KSampler)
# at EYE_DENOISE; Python downscales, pastes inside the eye region and guards
# the result (lw_face_guard.redraw_eyes / eye_stage). Bench: an Impact
# DetailerForEach eye pass at 0.45-0.55 kept broken shapes ("same" in blind
# review); the Fooocus inpaint patch wrecked Illustrious output; a colour tag
# in the prompt (read off the eye mask) pushed wrong colours.
EYE_DENOISE = 0.6
EYE_DENOISE_RANGE = (0.3, 0.8)  # below: shape survives; above: a new eye style
EYE_POSITIVE = ("masterpiece, best quality, very aesthetic, absurdres, close-up, "
                "detailed eyes, beautiful eyes, black pupils, eyelashes, clean lineart")


def eye_inpaint_workflow(ckpt, crop_name, mask_name, prefix, *, seed,
                         denoise=EYE_DENOISE, steps=28, cfg=5.0,
                         positive=EYE_POSITIVE, negative=NEGATIVE):
    """API graph: upscaled eye crop + soft mask -> masked inpaint -> save."""
    lo, hi = EYE_DENOISE_RANGE
    if not lo <= denoise <= hi:
        raise ValueError(f"eye denoise {denoise} outside {EYE_DENOISE_RANGE}")
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}},
        "2": {"class_type": "LoadImage", "inputs": {"image": crop_name}},
        "3": {"class_type": "LoadImage", "inputs": {"image": mask_name}},
        "4": {"class_type": "ImageToMask", "inputs": {"image": ["3", 0], "channel": "red"}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": positive, "clip": ["1", 1]}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": negative, "clip": ["1", 1]}},
        "7": {"class_type": "InpaintModelConditioning", "inputs": {
            "positive": ["5", 0], "negative": ["6", 0], "vae": ["1", 2],
            "pixels": ["2", 0], "mask": ["4", 0], "noise_mask": True}},
        "8": {"class_type": "DifferentialDiffusion", "inputs": {"model": ["1", 0]}},
        "9": {"class_type": "KSampler", "inputs": {
            "model": ["8", 0], "seed": int(seed), "steps": int(steps), "cfg": float(cfg),
            "sampler_name": "dpmpp_2m", "scheduler": "karras", "positive": ["7", 0],
            "negative": ["7", 1], "latent_image": ["7", 2], "denoise": float(denoise)}},
        "10": {"class_type": "VAEDecode", "inputs": {"samples": ["9", 0], "vae": ["1", 2]}},
        "11": {"class_type": "SaveImage", "inputs": {"images": ["10", 0],
                                                    "filename_prefix": prefix}},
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


# --------------------------------------------------------------------------
# Install probe, checkpoint resolution, headless server, one-call repair
# (FACE-GATING 2026-12-07; wired into lw_final_pass behind a config flag)
# --------------------------------------------------------------------------
def installed(root=None):
    """True when the ComfyUI tree has main.py and its venv interpreter."""
    root = Path(root) if root is not None else comfy_dir()
    return (root / "main.py").is_file() and (
        root / "venv" / "Scripts" / "python.exe").is_file()


def resolve_checkpoint(names, root=None, extra_dirs=()):
    """First of `names` present in <root>/models/checkpoints or one level
    under an extra dir (extra_model_paths.yaml roots); None when absent."""
    root = Path(root) if root is not None else comfy_dir()
    dirs = [root / "models" / "checkpoints"]
    for d in extra_dirs:
        d = Path(d)
        dirs.append(d)
        if d.is_dir():
            dirs.extend(sorted(c for c in d.iterdir() if c.is_dir()))
    for name in names:
        if any((d / name).is_file() for d in dirs):
            return name
    return None


def kill_tree(pid):
    """taskkill /F /T (never Stop-Process), no console window."""
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)],
                   capture_output=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _answers(port, http_get):
    try:
        http_get(f"http://127.0.0.1:{port}/system_stats")
        return True
    except OSError:
        return False


def _free_port(port, http_get):
    """`port` if nothing answers on it, else ComfyError; with port None the
    first unallocated LW-block port nothing answers on. A second server on a
    port another ComfyUI holds dies on bind while its health poll is answered
    by the first one (eye-redraw run 2026-12-07)."""
    if port is not None:
        if _answers(port, http_get):
            raise ComfyError(f"port {port} already serves a ComfyUI")
        return port
    lo, hi = lw_ports.LW_BLOCK
    taken = set(lw_ports.ALLOCATIONS.values())
    for p in range(lo, hi + 1):
        if p not in taken and not _answers(p, http_get):
            return p
    raise ComfyError(f"no free port in LW block {lw_ports.LW_BLOCK}")


@contextmanager
def server(root, out_dir, in_dir, *, port=None, popen=subprocess.Popen,
           http_get=_http_get, sleep=time.sleep, clock=time.monotonic,
           kill=kill_tree, timeout_s=300, log_path=None):
    """Start ComfyUI headless on 127.0.0.1, wait for /system_stats, yield the
    base URL, always kill the process tree on exit."""
    root = Path(root)
    out_dir, in_dir = Path(out_dir).resolve(), Path(in_dir).resolve()
    port = _free_port(port, http_get)
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    Path(in_dir).mkdir(parents=True, exist_ok=True)
    log = open(log_path, "ab") if log_path else subprocess.DEVNULL  # noqa: SIM115
    proc = popen(server_cmd(root, port, out_dir, in_dir), cwd=str(root),
                 stdout=log, stderr=subprocess.STDOUT, **popen_kwargs())
    base = f"http://127.0.0.1:{port}"
    try:
        t0 = clock()
        while True:
            if proc.poll() is not None:
                raise ComfyError(f"comfy server exited rc={proc.poll()}")
            try:
                http_get(base + "/system_stats")
                break
            except OSError:
                if clock() - t0 > timeout_s:
                    raise ComfyError(f"comfy server not healthy in {timeout_s}s") from None
                sleep(2)
        yield base
    finally:
        kill(proc.pid)
        if log_path:
            log.close()


def repair_faces(image_path, work_dir, ckpt, *, seed, denoise=DEFAULT_DENOISE,
                 comfy_root=None, server_cm=None, run=run_prompt, lock=None,
                 prefix="fd"):
    """Copy one image into a scratch input dir, run the masked FaceDetailer
    on a headless server, return (image, mask).

    GPU mutex (tests/test_gpu_mutex_wiring.py ACQUIRE_SITES): the hold spans
    only the prompt (model load + sampling happen on the first prompt). The
    server is spawned OUTSIDE the hold - an idle ComfyUI holds no model - so
    no python child is started while holding (no SPAWN_INSIDE_HOLD entry).
    `lock` is a test seam; production takes lw_g1_gate.gpu_lock("cuda")."""
    # absolute: the server runs with cwd=<ComfyUI>, so a relative input or
    # output dir would resolve under the install (live re-check 2026-12-07:
    # LoadImage 'Invalid image file' from a relative work_dir)
    image_path, work_dir = Path(image_path).resolve(), Path(work_dir).resolve()
    root = Path(comfy_root) if comfy_root is not None else comfy_dir()
    in_dir, out_dir = work_dir / "comfy_in", work_dir / "comfy_out"
    in_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(image_path, in_dir / image_path.name)
    wf = facedetailer_workflow(ckpt, image_path.name, prefix, seed=seed,
                               denoise=denoise)
    if server_cm is None:
        def server_cm(r, o, i):
            return server(r, o, i, log_path=work_dir / "comfy_server.log")
    with server_cm(root, out_dir, in_dir) as base:
        if lock is not None:  # test seam
            with lock():
                files = run(base, wf)
        else:
            import lw_g1_gate
            with lw_g1_gate.gpu_lock("cuda"):
                files = run(base, wf)
    if not files["image"] or not files["mask"]:
        raise ComfyError(f"comfy returned no image/mask: {files}")
    return out_dir / files["image"][-1], out_dir / files["mask"][-1]


def repair_eyes(image_path, mask_path, work_dir, ckpt, *, seed,
                denoise=EYE_DENOISE, comfy_root=None,
                server_cm=None, run=run_prompt, lock=None, prefix="eye"):
    """Copy an eye crop and its mask into a scratch input dir, run the eye
    inpaint on a headless server, return the inpainted crop path. Same GPU
    mutex contract as repair_faces: server spawned outside the hold, the hold
    spans only the prompt. `lock` is a test seam."""
    image_path, mask_path = Path(image_path).resolve(), Path(mask_path).resolve()
    work_dir = Path(work_dir).resolve()
    root = Path(comfy_root) if comfy_root is not None else comfy_dir()
    in_dir, out_dir = work_dir / "comfy_in", work_dir / "comfy_out"
    in_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(image_path, in_dir / image_path.name)
    shutil.copyfile(mask_path, in_dir / mask_path.name)
    wf = eye_inpaint_workflow(ckpt, image_path.name, mask_path.name, prefix,
                              seed=seed, denoise=denoise)
    if server_cm is None:
        def server_cm(r, o, i):
            return server(r, o, i, log_path=work_dir / "comfy_server.log")
    with server_cm(root, out_dir, in_dir) as base:
        if lock is not None:  # test seam
            with lock():
                files = run(base, wf)
        else:
            import lw_g1_gate
            with lw_g1_gate.gpu_lock("cuda"):
                files = run(base, wf)
    if not files["image"]:
        raise ComfyError(f"comfy returned no image: {files}")
    return out_dir / files["image"][-1]
