"""MAIN ORDER 2026-11-29-1415 item LW-1 (W48): end the order run once the child
progress file reads done, instead of holding the row open to the 1800 s
timeout. `done_aware_run` wraps kit.spawn's runner: it polls
progress/responder-run.json while the child runs and, once that row reads
status done (updated at or after the run start), waits a short grace and then
kills the child's process tree. A stale done row from an earlier run never
ends a new one.
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ops" / "fleet_kit"))
import fleet_test_guard  # noqa: E402
import lw_inbox_responder as responder  # noqa: E402


def _progress(root: Path, status: str, updated: dt.datetime) -> Path:
    p = root / "ops" / "loop" / "control" / "progress" / "responder-run.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"task": "responder-run", "status": status, "pct": 100,
                             "updated": updated.isoformat(timespec="seconds")}),
                 encoding="utf-8")
    return p


def _blocking_inner(release: threading.Event, pid: int = 4242):
    def inner(argv, on_start=None, timeout=None, **kw):
        if on_start:
            on_start(pid)
        if not release.wait(timeout or 30):
            raise subprocess.TimeoutExpired(argv, timeout)
        return subprocess.CompletedProcess(argv, 1, "", "")
    return inner


def test_a_done_child_ends_the_run_before_the_timeout(tmp_path):
    release, killed, state = threading.Event(), [], {}
    path = tmp_path / "ops" / "loop" / "control" / "progress" / "responder-run.json"

    def kill(pid):
        killed.append(pid)
        release.set()

    run = responder.done_aware_run(_blocking_inner(release), path, grace_s=0.05,
                                   poll_s=0.02, kill=kill, state=state)
    later = dt.datetime.now().astimezone() + dt.timedelta(seconds=2)
    threading.Timer(0.1, lambda: _progress(tmp_path, "done", later)).start()
    t0 = time.monotonic()
    out = run(["claude"], timeout=20)
    assert time.monotonic() - t0 < fleet_test_guard.budget(5)
    assert killed == [4242]
    assert state.get("ended_on_done") is True
    assert out.returncode == 1


def test_a_stale_done_row_from_an_earlier_run_never_ends_a_new_one(tmp_path):
    old = dt.datetime.now().astimezone() - dt.timedelta(hours=1)
    path = _progress(tmp_path, "done", old)
    release, killed, state = threading.Event(), [], {}
    run = responder.done_aware_run(_blocking_inner(release), path, grace_s=0.01,
                                   poll_s=0.01, kill=killed.append, state=state)
    threading.Timer(0.3, release.set).start()
    out = run(["claude"], timeout=20)
    assert killed == []
    assert not state.get("ended_on_done")
    assert out.returncode == 1


def test_a_running_row_never_ends_the_run(tmp_path):
    path = _progress(tmp_path, "running", dt.datetime.now().astimezone()
                     + dt.timedelta(seconds=5))
    release, killed = threading.Event(), []
    run = responder.done_aware_run(_blocking_inner(release), path, grace_s=0.01,
                                   poll_s=0.01, kill=killed.append)
    threading.Timer(0.2, release.set).start()
    run(["claude"], timeout=20)
    assert killed == []


def test_a_child_timeout_still_raises(tmp_path):
    path = tmp_path / "none.json"
    run = responder.done_aware_run(_blocking_inner(threading.Event()), path,
                                   grace_s=0.01, poll_s=0.01, kill=lambda pid: None)
    try:
        run(["claude"], timeout=0.1)
    except subprocess.TimeoutExpired:
        return
    raise AssertionError("TimeoutExpired was swallowed")


def test_on_start_reaches_the_caller(tmp_path):
    release, seen = threading.Event(), []
    release.set()
    run = responder.done_aware_run(_blocking_inner(release, pid=77), tmp_path / "x.json",
                                   grace_s=0.01, poll_s=0.01, kill=lambda pid: None)
    run(["claude"], timeout=5, on_start=seen.append)
    assert seen == [77]


def test_spawn_hands_the_kit_a_done_aware_runner(monkeypatch, tmp_path):
    monkeypatch.setattr(responder.lw_headless_env, "FLEET_ROOT", tmp_path)
    monkeypatch.setattr(responder, "main_provenance", lambda p: "")
    monkeypatch.setattr(responder, "kit_adoption", lambda p, prov: None)
    got = {}

    def fake_spawn(prompt, **kw):
        got.update(kw)
        return {"rc": 0, "model": "m", "effort": "e", "duration_s": 1}

    monkeypatch.setattr(responder.lw_headless_env, "spawn", fake_spawn)
    responder.spawn(Path("moon_sync_inbox/2026-11-29-from-MAIN-ORDER-to-LW-x.md"))
    assert callable(got.get("run"))
    assert getattr(got["run"], "done_aware", False) is True
