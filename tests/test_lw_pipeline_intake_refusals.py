"""Intake refusals leave a record on disk, not only a stdout line.

Origin: ROADMAP first-pass-batch-2026-09-08 leftovers. Five files stayed in
0.Originals after a batch intake and the reason existed only in the console of
the run that refused them, so it had to be rebuilt by hand afterwards.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_pipeline as lw  # noqa: E402


@pytest.fixture()
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(lw, "PROBE_SECONDS", 0.0)
    r = tmp_path / "images"
    for name in [lw.ORIGINALS, lw.BACKUP, *lw.SCRATCH_DIR.values(),
                 *lw.DONE_DIR.values()]:
        (r / name).mkdir(parents=True, exist_ok=True)
    return r


def _drop(root: Path, name: str, content: bytes = b"fake-image-bytes") -> Path:
    p = root / lw.ORIGINALS / name
    p.write_bytes(content)
    old = p.stat().st_mtime - 120
    os.utime(p, (old, old))
    return p


def _intake(root: Path, *args: str) -> int:
    return lw.main(["--root", str(root), "intake", *(args or ("--all",))])


def _log(root: Path) -> Path:
    return root.parent / "ops" / "runtime" / "intake_refusals.jsonl"


def _rows(root: Path) -> list[dict]:
    return [json.loads(ln) for ln in
            _log(root).read_text(encoding="ascii").splitlines()]


def _seed_twin(root: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An existing slug plus an incoming perceptual twin of it."""
    d = root / lw.BACKUP / "existing-slug"
    d.mkdir()
    (d / "existing.jpg").write_bytes(b"already-here")
    man = lw.new_manifest("existing-slug", "existing.jpg",
                          lw.sha256_file(d / "existing.jpg"))
    (d / "manifest.json").write_text(json.dumps(man), encoding="ascii")
    hashes = {"twin.jpg": (40, 99), "existing.jpg": (42, 99)}

    def fake(path):
        ph, dh = hashes[Path(path).name]
        return {"phash": ph, "dhash": dh}

    monkeypatch.setattr(lw, "_image_hashes", fake)
    return _drop(root, "twin.jpg")


def test_near_dup_refusal_is_recorded_with_its_evidence(root, monkeypatch):
    src = _seed_twin(root, monkeypatch)
    assert _intake(root) == 0
    (row,) = _rows(root)
    assert row["file"] == "twin.jpg"
    assert row["kind"] == "near_dup"
    assert row["slug"] == "existing-slug"
    assert row["sha256"] == lw.sha256_file(src)
    assert row["evidence"]["phash_hamming"] == 1
    assert row["evidence"]["dhash_hamming"] == 0
    assert "existing-slug" in row["reason"]
    assert row["ts"].endswith("Z")


def test_hash_equal_refusal_is_recorded(root):
    _drop(root, "ahri.png", b"same-bytes")
    assert _intake(root) == 0
    assert not _log(root).exists()  # a clean intake refuses nothing
    src = _drop(root, "ahri.png", b"same-bytes")
    assert _intake(root) == 0
    (row,) = _rows(root)
    assert row["kind"] == "duplicate"
    assert row["sha256"] == lw.sha256_file(src)
    assert "existing slug ahri" in row["reason"]
    assert row["slug"] == "ahri"  # the matched slug, as near_dup rows carry


def test_ineligible_and_missing_files_are_recorded(root):
    _drop(root, "empty.png", b"")
    assert _intake(root, "empty.png", "gone.png") == 0
    assert [(r["file"], r["kind"], r["reason"]) for r in _rows(root)] == [
        ("empty.png", "ineligible", "zero-byte file"),
        ("gone.png", "not_found", "not found")]


def test_records_accumulate_across_runs(root):
    _drop(root, "empty.png", b"")
    assert _intake(root) == 0
    assert _intake(root) == 0
    assert len(_rows(root)) == 2


def test_dry_run_writes_no_record(root, monkeypatch, capsys):
    _seed_twin(root, monkeypatch)
    assert _intake(root, "--all", "--dry-run") == 0
    assert "near-duplicate" in capsys.readouterr().out
    assert not _log(root).exists()


def test_override_is_not_a_refusal(root, monkeypatch):
    _seed_twin(root, monkeypatch)
    assert _intake(root, "--all", "--allow-near-dup") == 0
    assert not _log(root).exists()


def test_unwritable_log_never_stops_the_batch(root, capsys):
    _log(root).mkdir(parents=True)  # open(..., "a") on a directory raises
    _drop(root, "a-empty.png", b"")
    _drop(root, "b-good.png", b"good")
    assert _intake(root) == 0
    out = capsys.readouterr().out
    assert "skip a-empty.png: zero-byte file" in out
    assert "refusal not recorded" in out
    assert (root / lw.SCRATCH_DIR["first"] / "b-good").is_dir()


def test_non_ascii_filename_is_escaped(root):
    _drop(root, "caf\u00e9.png", b"")
    assert _intake(root) == 0
    assert _rows(root)[0]["file"] == "caf\u00e9.png"
