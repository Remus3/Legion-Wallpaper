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


# ---------------------------------------------------------------- server + repair
# FACE-GATING 2026-12-07: headless start/stop + one-call repair, written
# test-first (RED: AttributeError, no server / repair_faces / installed).
class _Proc:
    def __init__(self, rc=None):
        self.pid, self.rc = 4242, rc

    def poll(self):
        return self.rc


def _fake_install(root):
    (root / "venv" / "Scripts").mkdir(parents=True)
    (root / "venv" / "Scripts" / "python.exe").write_bytes(b"")
    (root / "main.py").write_text("", encoding="ascii")
    (root / "models" / "checkpoints").mkdir(parents=True)
    return root


def test_installed_needs_main_and_venv(tmp_path):
    assert lc.installed(tmp_path) is False
    assert lc.installed(_fake_install(tmp_path / "c")) is True


def test_resolve_checkpoint_prefers_first_present(tmp_path):
    root = _fake_install(tmp_path / "c")
    extra = tmp_path / "models" / "animagine-xl-4.0"
    extra.mkdir(parents=True)
    (extra / "fallback.safetensors").write_bytes(b"")
    names = ["primary.safetensors", "fallback.safetensors"]
    assert lc.resolve_checkpoint(names, root, [tmp_path / "models"]) == "fallback.safetensors"
    (root / "models" / "checkpoints" / "primary.safetensors").write_bytes(b"")
    assert lc.resolve_checkpoint(names, root, [tmp_path / "models"]) == "primary.safetensors"
    assert lc.resolve_checkpoint(["nope.safetensors"], root, []) is None


def test_server_starts_hidden_polls_health_and_kills(tmp_path):
    seen, killed, polls = {}, [], {"n": 0}

    def popen(argv, **kw):
        seen["argv"], seen["kw"] = argv, kw
        return _Proc()

    def get(url):
        polls["n"] += 1
        if polls["n"] < 3:
            raise OSError("not yet")
        assert url.endswith("/system_stats")
        return {}

    port = lw_ports.LW_BLOCK[0] + 7
    with lc.server(tmp_path, tmp_path / "o", tmp_path / "i", port=port,
                   popen=popen, http_get=get, sleep=lambda s: None,
                   kill=killed.append) as base:
        assert base == f"http://127.0.0.1:{port}"
        assert killed == []
    assert killed == [4242]
    assert seen["kw"]["creationflags"] == getattr(subprocess, "CREATE_NO_WINDOW", 0)
    assert seen["kw"]["stdin"] == subprocess.DEVNULL
    assert seen["argv"][seen["argv"].index("--listen") + 1] == "127.0.0.1"


def test_server_dead_process_raises_and_still_kills(tmp_path):
    killed = []

    def get(url):
        raise OSError("down")

    with pytest.raises(lc.ComfyError):
        with lc.server(tmp_path, tmp_path, tmp_path, port=lw_ports.LW_BLOCK[0] + 7,
                       popen=lambda a, **k: _Proc(rc=1), http_get=get,
                       sleep=lambda s: None, kill=killed.append):
            pass
    assert killed == [4242]


def test_kill_uses_taskkill_tree_no_window(monkeypatch):
    seen = {}

    def run(argv, **kw):
        seen["argv"], seen["kw"] = argv, kw
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(lc.subprocess, "run", run)
    lc.kill_tree(99)
    assert seen["argv"][:4] == ["taskkill", "/F", "/T", "/PID"]
    assert seen["kw"]["creationflags"] == getattr(subprocess, "CREATE_NO_WINDOW", 0)


def test_repair_faces_holds_lock_and_returns_paths(tmp_path):
    src = tmp_path / "s_finalinitial.png"
    src.write_bytes(b"png")
    order = []

    class Lock:
        def __enter__(self):
            order.append("lock")

        def __exit__(self, *a):
            order.append("unlock")

    from contextlib import contextmanager

    @contextmanager
    def srv(cdir, out_dir, in_dir):
        order.append("server")
        assert (in_dir / src.name).read_bytes() == b"png"
        (out_dir / "fd_00001_.png").write_bytes(b"i")
        (out_dir / "fd_mask_00001_.png").write_bytes(b"m")
        yield "http://h"
        order.append("stop")

    def run(base, wf):
        order.append("run")
        fd = next(n for n in wf.values() if n["class_type"] == "FaceDetailer")
        assert fd["inputs"]["seed"] == 5 and fd["inputs"]["denoise"] == 0.3
        return {"image": ["fd_00001_.png"], "mask": ["fd_mask_00001_.png"]}

    img, mask = lc.repair_faces(src, tmp_path / "w", "ck.safetensors", seed=5,
                                denoise=0.3, comfy_root=tmp_path, server_cm=srv,
                                run=run, lock=Lock, prefix="fd")
    assert order == ["server", "lock", "run", "unlock", "stop"]  # no spawn while held
    assert img.name == "fd_00001_.png" and mask.name == "fd_mask_00001_.png"


def test_repair_faces_hands_the_server_absolute_dirs(tmp_path, monkeypatch):
    """Server cwd is the ComfyUI install: a relative dir would resolve there."""
    from contextlib import contextmanager
    monkeypatch.chdir(tmp_path)
    Path("s.png").write_bytes(b"png")
    seen = {}

    @contextmanager
    def srv(cdir, out_dir, in_dir):
        seen["dirs"] = (out_dir, in_dir)
        (out_dir / "fd_00001_.png").write_bytes(b"i")
        (out_dir / "fd_mask_00001_.png").write_bytes(b"m")
        yield "http://h"

    lc.repair_faces("s.png", "rel/work", "ck", seed=1, comfy_root=tmp_path,
                    server_cm=srv, lock=_NoLock,
                    run=lambda b, w: {"image": ["fd_00001_.png"],
                                      "mask": ["fd_mask_00001_.png"]})
    assert all(d.is_absolute() for d in seen["dirs"])


class _NoLock:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


# ---------------------------------------------------------------- eye redraw
# LEDGER 415 follow-up (docs/research/2026-12-07-eye-redraw.md): a broken eye
# is redrawn by inpainting an upscaled eye crop under a soft LW-built mask at a
# higher denoise than the face repair; core ComfyUI nodes only.
def _ewf(**kw):
    return lc.eye_inpaint_workflow("ck.safetensors", "crop.png", "crop_mask.png",
                                   "eye", seed=9, **kw)


def test_eye_workflow_inpaints_the_crop_inside_the_mask():
    wf = _ewf()
    ks = _node(wf, "KSampler")["inputs"]
    assert ks["denoise"] == lc.EYE_DENOISE and ks["seed"] == 9
    cond_id = next(k for k, n in wf.items()
                   if n["class_type"] == "InpaintModelConditioning")
    assert ks["latent_image"] == [cond_id, 2]
    assert ks["positive"] == [cond_id, 0] and ks["negative"] == [cond_id, 1]
    assert _node(wf, "InpaintModelConditioning")["inputs"]["noise_mask"] is True
    dd_id = next(k for k, n in wf.items() if n["class_type"] == "DifferentialDiffusion")
    assert ks["model"] == [dd_id, 0]  # soft mask edge, not a hard seam
    loads = sorted(n["inputs"]["image"] for n in wf.values()
                   if n["class_type"] == "LoadImage")
    assert loads == ["crop.png", "crop_mask.png"]
    assert "FaceDetailer" not in repr(wf)  # the face is not resampled
    assert _node(wf, "SaveImage")["inputs"]["filename_prefix"] == "eye"


def test_eye_workflow_uses_core_nodes_only():
    """A custom inpaint pack is not a dependency (Fooocus patch rejected)."""
    core = {"CheckpointLoaderSimple", "LoadImage", "ImageToMask", "CLIPTextEncode",
            "InpaintModelConditioning", "DifferentialDiffusion", "KSampler",
            "VAEDecode", "SaveImage"}
    assert {n["class_type"] for n in _ewf().values()} <= core


def test_eye_workflow_denoise_range_and_no_photo_restorer():
    for bad in (0.2, 0.85):
        with pytest.raises(ValueError):
            _ewf(denoise=bad)
    blob = repr(_ewf()).lower()
    for banned in ("codeformer", "gfpgan", "facerestore"):
        assert banned not in blob


def test_repair_eyes_holds_lock_copies_image_and_mask(tmp_path):
    src, msk = tmp_path / "s.png", tmp_path / "s_eyemask.png"
    src.write_bytes(b"png")
    msk.write_bytes(b"msk")
    order = []

    class Lock:
        def __enter__(self):
            order.append("lock")

        def __exit__(self, *a):
            order.append("unlock")

    from contextlib import contextmanager

    @contextmanager
    def srv(cdir, out_dir, in_dir):
        order.append("server")
        assert (in_dir / src.name).read_bytes() == b"png"
        assert (in_dir / msk.name).read_bytes() == b"msk"
        assert out_dir.is_absolute() and in_dir.is_absolute()
        (out_dir / "eye_00001_.png").write_bytes(b"i")
        yield "http://h"
        order.append("stop")

    def run(base, wf):
        order.append("run")
        d = next(n for n in wf.values() if n["class_type"] == "KSampler")
        assert d["inputs"]["seed"] == 5 and d["inputs"]["denoise"] == 0.5
        return {"image": ["eye_00001_.png"], "mask": []}

    img = lc.repair_eyes(src, msk, tmp_path / "w", "ck", seed=5, denoise=0.5,
                         comfy_root=tmp_path, server_cm=srv, run=run, lock=Lock)
    assert order == ["server", "lock", "run", "unlock", "stop"]
    assert img.name == "eye_00001_.png"


def test_server_never_reuses_a_port_another_comfyui_already_serves(tmp_path):
    """2026-12-07 eye-redraw run: two LW ComfyUI servers both took
    next_free(); the second died on the bound port while its health poll was
    answered by the FIRST server, so its prompts would have gone there."""
    busy = lw_ports.next_free()
    spawned = []

    def popen(argv, **kw):
        spawned.append(int(argv[argv.index("--port") + 1]))
        return _Proc()

    def get(url):
        if f":{busy}/" in url or spawned:
            return {}
        raise OSError("free")

    with lc.server(tmp_path, tmp_path / "o", tmp_path / "i", popen=popen,
                   http_get=get, sleep=lambda s: None,
                   kill=lambda pid: None) as base:
        assert spawned and spawned[0] != busy and lw_ports.in_block(spawned[0])
        assert base.endswith(f":{spawned[0]}")
    with pytest.raises(lc.ComfyError):
        with lc.server(tmp_path, tmp_path, tmp_path, port=busy,
                       popen=popen, http_get=lambda u: {},
                       sleep=lambda s: None, kill=lambda pid: None):
            pass
    assert len(spawned) == 1  # the explicit busy port was never spawned on
