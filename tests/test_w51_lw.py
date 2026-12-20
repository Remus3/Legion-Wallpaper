"""MAIN ORDER 2026-12-19-1044 (Fleet Insights W51), items W51-LW-1 to 5."""
from __future__ import annotations

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_first_pass as fp  # noqa: E402
import lw_inbox_responder as responder  # noqa: E402
import lw_kit_adopt as ka  # noqa: E402
import lw_next_session as ns  # noqa: E402
import lw_pipeline as pl  # noqa: E402
import lw_presort as ps  # noqa: E402
import lw_review_queue as rq  # noqa: E402
import lw_wallpaper_rotate as rot  # noqa: E402
import lw_wallpaper_sync as wsync  # noqa: E402

NOW = datetime(2026, 12, 19, 18, 0, tzinfo=UTC)


# ------------------------------------------------------------ W51-LW-1

@pytest.fixture
def desk(tmp_path, monkeypatch):
    """A real one-slug pipeline tree with its needauth on the fake desktop."""
    monkeypatch.setattr(rot, "LOG_DIR", tmp_path / "logs")
    images = tmp_path / "images"
    for d in [*pl.SCRATCH_DIR.values(), *pl.DONE_DIR.values(), "9.Image Backup"]:
        (images / d).mkdir(parents=True, exist_ok=True)
    folder = images / pl.SCRATCH_DIR["first"] / "ahri"
    folder.mkdir()
    (folder / "ahri_firstinitial.png").write_bytes(b"src")
    (folder / "ahri_firstneedauth.png").write_bytes(b"out")
    (folder / "manifest.json").write_text(
        json.dumps(pl.new_manifest("ahri", "a.png", "0" * 64)), encoding="utf-8")
    root = tmp_path / "pics"
    root.mkdir()
    shown = root / "ahri_firstneedauth.png"
    shown.write_bytes(b"out")
    (root / "next.png").write_bytes(b"next")
    state = rot.default_state(str(root))
    state.update(last_shown=shown.name, deck=[shown.name], cursor=1,
                 last_tick_utc=(NOW - timedelta(seconds=60)).isoformat())
    cfg = {"source_dir": str(root), "state_path": str(tmp_path / "deck.json")}
    rot.save_state(cfg["state_path"], state)

    def decide(verb, **kw):
        kw.setdefault("shown_fn", lambda: str(shown))
        kw.setdefault("now", NOW)
        kw.setdefault("set_wallpaper_fn", lambda path: True)
        return rot.decide_current(cfg, verb, images_dir=images, **kw)
    return SimpleNamespace(tmp=tmp_path, images=images, shown=shown, decide=decide)


def _presort_record(desk, bucket):
    out = desk.tmp / "presort"
    out.mkdir()
    (out / "2026-12-07.json").write_text(json.dumps({
        "generated": "2026-12-07T04:41:00-06:00",
        "rows": [{"slug": "ahri", "stage": "first", "bucket": bucket}]}), encoding="ascii")
    return out


@pytest.mark.parametrize("verb,op,decision,bucket", [
    ("approve", "APPROVE_FIRST", "approved", "recommended"),
    ("reject", "REJECT", "rejected", "flagged")])
def test_one_click_writes_an_operator_line_and_a_pair(desk, verb, op, decision, bucket):
    out = _presort_record(desk, bucket)
    code, message = desk.decide(verb)
    assert (code, message) == (0, "")  # a click that worked is silent
    log = (desk.tmp / "PIPELINE_LOG.md").read_text(encoding="ascii")
    assert f"| ahri | {pl.APPROVE_OP['first'] if verb == 'approve' else op} |" in log
    assert "actor=operator" in log
    pairs = ps.agreement_pairs(desk.images, out)
    assert [(p["slug"], p["decision"], p["agree"]) for p in pairs] == [
        ("ahri", decision, True)]


def test_a_second_click_decides_nothing(desk):
    assert desk.decide("approve")[0] == 0
    assert desk.decide("approve", pipeline_fn=_never)[0] == 0  # already done: no-op


def _never(argv):
    raise AssertionError("lw_pipeline must not be called")


def test_refused_when_the_screen_shows_something_else(desk):
    for screen in ("", str(desk.shown.with_name("other.png"))):
        assert desk.decide("approve", shown_fn=lambda s=screen: s, pipeline_fn=_never)[0] == 2


def test_a_click_right_after_a_rotation_still_decides(desk):
    """Operator order 2026-12-20: no wait timer refuses a click any more."""
    assert desk.decide("approve", now=NOW - timedelta(seconds=58))[0] == 0


def test_refused_when_the_shown_bytes_are_stale(desk):
    desk.shown.write_bytes(b"older")
    assert desk.decide("reject", pipeline_fn=_never)[0] != 0


def test_a_picture_that_is_not_a_needauth_is_not_waiting(tmp_path):
    (tmp_path / "4.Cleaning Done" / "ahri").mkdir(parents=True)
    shown = tmp_path / "ahri_cleandone.png"
    shown.write_bytes(b"c")
    (tmp_path / "4.Cleaning Done" / "ahri" / shown.name).write_bytes(b"c")
    assert rot.classify_shown(shown.name, pl.sha256_file(shown), tmp_path)[0] == "library"


def test_shortcuts_run_both_commands_without_a_console():
    seen = {}

    def run(argv, **kw):
        seen.update(argv=argv, kw=kw)
        return SimpleNamespace(returncode=0, stderr="")
    assert rot.install_shortcuts(runner=run) == 0
    script = seen["argv"][-1]
    assert script.count("CreateShortcut") == 2
    assert "approve-current --notify" in script and "reject-current --notify" in script
    assert seen["kw"]["creationflags"] == rot.NO_WINDOW


def test_an_approved_first_pass_stays_on_the_desktop(tmp_path):
    d = tmp_path / "2.First Pass Done" / "ahri"
    d.mkdir(parents=True)
    for art in ("firstinitial", "firstdone"):
        (d / f"ahri_{art}.png").write_bytes(b"x")
    assert wsync.best_versions(tmp_path)["ahri"].name == "ahri_firstdone.png"
    assert wsync._root_slug(Path("ahri_firstdone.png"), {}) == "ahri"


# ------------------------------------------------------------ W51-LW-2

def _queue(tmp_path, n):
    images = tmp_path / "images"
    world = {}
    for i in range(n):
        slug = f"s{i:03d}"
        d = images / "1.First Pass Scratch" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{slug}_firstneedauth.png").write_bytes(b"x")
        world[slug] = {"state": "FIRST_SCRATCH", "substate": "NEEDAUTH",
                       "stage_folder": "1.First Pass Scratch",
                       "files": [{"name": f"{slug}_firstneedauth.png"}]}
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"generated_ts": "T", "images": world}), encoding="ascii")
    return state, images


def test_one_page_per_50_and_totals_equal_the_files_waiting(tmp_path):
    out = tmp_path / "c" / "review_queue.md"

    def build(n):
        state, images = _queue(tmp_path, n)
        assert rq.main(["--state", str(state), "--images", str(images),
                        "--out", str(out)]) == 0
        return images, sorted((tmp_path / "c" / "review_queue").glob("*.md"))
    images, files = build(101)
    sizes = [p.read_text(encoding="ascii").count("\n### ") for p in files]
    assert sizes == [50, 50, 1] and sum(sizes) == rq.waiting_files(images)
    index = out.read_text(encoding="ascii")
    assert "Waiting: 101." in index and index.count("review_queue/page-") == 3
    _, files = build(50)  # a shorter queue leaves no page of the longer one
    assert [p.name for p in files] == ["page-01.md"]


def test_batch_end_rebuilds_pages_before_and_after_the_presort(monkeypatch):
    monkeypatch.setattr(fp, "_log", lambda msg: None)
    seen = []

    def run(argv):
        seen.append(Path(argv[1]).name)
        if "presort" in argv[1]:
            raise OSError("x")
        return SimpleNamespace(returncode=0)
    result = fp.refresh_review(run=run)
    pages = ["lw_pipeline.py", "lw_review_queue.py"]
    assert seen == [*pages, "lw_presort.py", *pages]
    assert ("lw_presort.py", "OSError") in result


@pytest.mark.parametrize("flags,calls", [([], 1), (["--dry-run"], 0)])
def test_main_batch_calls_the_refresh(monkeypatch, tmp_path, flags, calls):
    slugs = tmp_path / "s.txt"
    slugs.write_text("ahri\n", encoding="ascii")
    seen = []
    monkeypatch.setattr(fp, "_log", lambda msg: None)
    monkeypatch.setattr(fp, "run_batch", lambda *a, **k: {"pass": 1})
    monkeypatch.setattr(fp, "cap_needauth_renditions",
                        lambda *a, **k: {"found": 0, "kept": 0, "moved": 0})
    monkeypatch.setattr(ns, "record_batch", lambda *a, **k: None)
    monkeypatch.setattr(fp, "refresh_review", lambda: seen.append(1))
    assert fp.main(["--batch", str(slugs), *flags]) == 0
    assert len(seen) == calls


# ------------------------------------------------------------ W51-LW-3

def test_waiting_line_equals_the_files_on_disk(tmp_path):
    _, images = _queue(tmp_path, 3)
    counts = ns.waiting_counts(images)
    assert counts["first"] == 3 and sum(counts.values()) == rq.waiting_files(images)
    text = ns.stamp_waiting("SESSION: 4\nWAITING: 148 typed\nTask: a\n", counts)
    assert text.count("WAITING:") == 1
    assert "SESSION: 4\nWAITING: 3 needauth files on disk (first 3, " in text
    assert "UNKNOWN" in ns.stamp_waiting("SESSION: 4\n", ns.waiting_counts(tmp_path / "no"))


def test_write_and_kit_closeout_both_stamp_it(tmp_path, monkeypatch):
    _queue(tmp_path, 2)
    target = tmp_path / "LW-NEXT-SESSION.txt"
    target.write_bytes(b"NEXT SESSION\n------------\nSESSION: 9\nKIT: v1 (x)\n")
    assert ka.restamp_kit_line(tmp_path, 38)
    assert "WAITING: 2 needauth" in target.read_text(encoding="ascii")
    src = tmp_path / "new.txt"
    src.write_text("NEXT SESSION\n------------\nTask: a\n", encoding="ascii")
    monkeypatch.setattr(ns, "ROOT", tmp_path)
    monkeypatch.setattr(ns, "INTENT_PATH", tmp_path / "none.json")
    monkeypatch.setattr(ns, "owed_count", lambda: 0)
    monkeypatch.setattr(ns, "compose_handoff", lambda text, engine=None: text)
    assert ns.main(["--write", str(src)]) == 0
    text = target.read_text(encoding="ascii")
    assert "SESSION: 10\n" in text and text.count("WAITING: 2 needauth") == 1


# ------------------------------------------------------------ W51-LW-4

def _row(root, status):
    p = root / "ops" / "loop" / "control" / "progress" / "responder-run.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"task": "responder-run", "pct": 40, "step": "R2",
                             "status": status, "checklist": [{"id": "R3"}]}), encoding="ascii")
    return p


@pytest.mark.parametrize("line,status", [
    ({"rc": 0}, "done"), ({"rc": 1}, "failed"),
    ({"rc": None, "error": "timeout"}, "failed")])
def test_the_ended_run_closes_its_running_row(tmp_path, monkeypatch, line, status):
    p = _row(tmp_path, "running")
    monkeypatch.setattr(responder.lw_headless_env, "FLEET_ROOT", tmp_path)
    monkeypatch.setattr(responder, "main_provenance", lambda path: "")
    monkeypatch.setattr(responder, "kit_adoption", lambda path, prov: None)
    monkeypatch.setattr(responder.lw_headless_env, "spawn", lambda prompt, **kw: dict(line))
    out = responder.spawn(Path("moon_sync_inbox/2026-12-19-from-MAIN-ORDER-to-LW-x.md"))
    doc = json.loads(p.read_text(encoding="ascii"))
    assert doc["status"] == status
    if status == "failed":
        assert "pct 40" in out.reason and doc["checklist"]


def test_a_row_the_child_closed_is_left_alone(tmp_path):
    p = _row(tmp_path, "done")
    before = p.read_bytes()
    assert responder.close_child_row(False, "x", tmp_path) is False
    assert p.read_bytes() == before


# ------------------------------------------------------------ W51-LW-5

def test_the_prompt_carries_the_real_limit_and_the_stop_point():
    prompt = responder.spawn_prompt(Path("moon_sync_inbox/x-from-MAIN-ORDER-y.md"))
    assert f"killed {responder.RUN_TIMEOUT_S} s after" in prompt
    assert f"At {responder.RUN_TIMEOUT_S - 300} s stop" in prompt
