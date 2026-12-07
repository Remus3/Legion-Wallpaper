"""Tests for tools/lw_comfy.py - the headless ComfyUI FaceDetailer helper.

FACE-BRINGUP 2026-12-07 (ROADMAP FACE-BRINGUP step 1-2). CI-safe: stdlib
only; every HTTP call is an injected fake, no server is started.

Written test-first per CLAUDE.md TDD - authored before the module existed.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_comfy as lc  # noqa: E402
import lw_ports  # noqa: E402


def _wf(**kw):
    return lc.facedetailer_workflow("ck.safetensors", "in.png", "pre", seed=7, **kw)


def _node(wf, cls):
    hits = [n for n in wf.values() if n["class_type"] == cls]
    assert len(hits) == 1, cls
    return hits[0]


def test_workflow_masked_facedetailer_params():
    wf = _wf()
    fd = _node(wf, "FaceDetailer")["inputs"]
    assert fd["seed"] == 7
    assert fd["denoise"] == lc.DEFAULT_DENOISE
    assert fd["noise_mask"] is True  # inpaint only inside the mask
    assert _node(wf, "CheckpointLoaderSimple")["inputs"]["ckpt_name"] == "ck.safetensors"
    assert _node(wf, "LoadImage")["inputs"]["image"] == "in.png"
    det = _node(wf, "UltralyticsDetectorProvider")["inputs"]["model_name"]
    assert det == lc.DEFAULT_DETECTOR


def test_workflow_saves_image_and_mask():
    wf = _wf()
    saves = [n for n in wf.values() if n["class_type"] == "SaveImage"]
    prefixes = sorted(n["inputs"]["filename_prefix"] for n in saves)
    assert prefixes == ["pre", "pre" + lc.MASK_SUFFIX]
    fd_id = next(k for k, n in wf.items() if n["class_type"] == "FaceDetailer")
    m2i = _node(wf, "MaskToImage")["inputs"]["mask"]
    assert m2i == [fd_id, 3]  # FaceDetailer output 3 is the mask


def test_workflow_never_uses_photo_face_restorers():
    blob = repr(_wf()).lower()
    for banned in ("codeformer", "gfpgan", "facerestore"):
        assert banned not in blob


def test_workflow_rejects_out_of_range_denoise():
    with pytest.raises(ValueError):
        _wf(denoise=0.9)
    with pytest.raises(ValueError):
        _wf(denoise=0.0)


def test_server_cmd_localhost_in_lw_block(tmp_path):
    port = lw_ports.LW_BLOCK[0] + 5
    cmd = lc.server_cmd(tmp_path, port, tmp_path / "o", tmp_path / "i")
    assert cmd[cmd.index("--listen") + 1] == "127.0.0.1"
    assert cmd[cmd.index("--port") + 1] == str(port)
    assert "--disable-auto-launch" in cmd
    assert cmd[1].endswith("main.py")


def test_server_cmd_refuses_port_outside_block(tmp_path):
    with pytest.raises(ValueError):
        lc.server_cmd(tmp_path, 8188, tmp_path, tmp_path)


def test_popen_kwargs_no_console():
    kw = lc.popen_kwargs()
    assert kw["stdin"] == subprocess.DEVNULL
    assert kw["creationflags"] == getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _hist(status="success", files=("pre_00001_.png", "pre_mask_00001_.png")):
    return {"status": {"status_str": status},
            "outputs": {"7": {"images": [{"filename": files[0]}]},
                        "9": {"images": [{"filename": files[1]}]}}}


def test_run_prompt_polls_until_history():
    calls = {"n": 0}

    def post(url, data):
        assert url.endswith("/prompt") and "prompt" in data
        return {"prompt_id": "abc"}

    def get(url):
        calls["n"] += 1
        return {} if calls["n"] < 3 else {"abc": _hist()}

    out = lc.run_prompt("http://h", {"1": {}}, http_get=get, http_post=post,
                        sleep=lambda s: None, timeout_s=60)
    assert out == {"image": ["pre_00001_.png"], "mask": ["pre_mask_00001_.png"]}
    assert calls["n"] == 3


def test_run_prompt_raises_on_error_status():
    with pytest.raises(lc.ComfyError):
        lc.run_prompt("http://h", {}, http_get=lambda u: {"abc": _hist("error")},
                      http_post=lambda u, d: {"prompt_id": "abc"},
                      sleep=lambda s: None, timeout_s=60)


def test_run_prompt_times_out():
    clock = iter(range(0, 10_000, 10))
    with pytest.raises(TimeoutError):
        lc.run_prompt("http://h", {}, http_get=lambda u: {},
                      http_post=lambda u, d: {"prompt_id": "abc"},
                      sleep=lambda s: None, timeout_s=30, clock=lambda: next(clock))


def test_comfy_dir_env_override(tmp_path, monkeypatch):
    monkeypatch.setenv(lc.COMFY_ENV, str(tmp_path))
    assert lc.comfy_dir() == tmp_path


def test_comfy_dir_beside_scratch_root(tmp_path, monkeypatch):
    monkeypatch.delenv(lc.COMFY_ENV, raising=False)
    monkeypatch.setattr(lc.lw_paths, "scratch_root", lambda: tmp_path / "Scratch")
    assert lc.comfy_dir() == tmp_path / "ComfyUI"
