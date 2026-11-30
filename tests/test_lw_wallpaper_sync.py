"""MAIN ORDER 2026-11-29-1415 item LW-3 (W48), first build slice: the
WALLPAPER-SYNC step. `lw_wallpaper_sync.plan_sync` copies each slug's
`<slug>_cleandone.png` from images/4.Cleaning Done into the wallpaper root,
sends that slug's uncleaned root copies (_cleaninitial, _firstneedauth,
ref_<slug>_cleanup) to the Recycle Bin, and dedupes the root by sha256 plus
pHash. Dry run by default; `apply` copies atomically and recycles through an
injected recycle function (never an unlink).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import lw_wallpaper_sync as sync  # noqa: E402


def _slug(done: Path, slug: str, data: bytes) -> None:
    d = done / slug
    d.mkdir(parents=True)
    (d / f"{slug}_cleandone.png").write_bytes(data)
    (d / f"{slug}_cleaninitial.png").write_bytes(b"raw-" + data)


def _dirs(tmp_path):
    done, root = tmp_path / "done", tmp_path / "pics"
    done.mkdir()
    root.mkdir()
    return done, root


def test_a_missing_cleandone_is_copied(tmp_path):
    done, root = _dirs(tmp_path)
    _slug(done, "a1", b"A")
    plan = sync.plan_sync(done, root, phash=None)
    assert [p.name for p in plan.copy] == ["a1_cleandone.png"]
    assert plan.recycle == []


def test_a_byte_identical_copy_is_not_copied_again(tmp_path):
    done, root = _dirs(tmp_path)
    _slug(done, "a1", b"A")
    (root / "a1_cleandone.png").write_bytes(b"A")
    assert sync.plan_sync(done, root, phash=None).copy == []


def test_uncleaned_copies_of_a_synced_slug_are_recycled(tmp_path):
    done, root = _dirs(tmp_path)
    _slug(done, "101-cleanup", b"A")
    for name in ("101-cleanup_cleaninitial.png", "101-cleanup_firstneedauth.png",
                 "ref_101_cleanup.png", "other_cleaninitial.png"):
        (root / name).write_bytes(name.encode())
    plan = sync.plan_sync(done, root, phash=None)
    assert sorted(p.name for p in plan.recycle) == [
        "101-cleanup_cleaninitial.png", "101-cleanup_firstneedauth.png",
        "ref_101_cleanup.png"]


def test_sha256_duplicates_keep_the_cleandone(tmp_path):
    done, root = _dirs(tmp_path)
    (root / "x_cleandone.png").write_bytes(b"SAME")
    (root / "y.png").write_bytes(b"SAME")
    plan = sync.plan_sync(done, root, phash=None)
    assert [p.name for p in plan.recycle] == ["y.png"]


def test_a_phash_twin_of_a_cleandone_is_recycled(tmp_path):
    done, root = _dirs(tmp_path)
    _slug(done, "a1", b"A")
    (root / "unrelated.png").write_bytes(b"U")
    (root / "twin.png").write_bytes(b"T")
    hashes = {"a1_cleandone.png": 0b1111, "twin.png": 0b1110, "unrelated.png": 0xFFFF00}
    plan = sync.plan_sync(done, root, phash=lambda p: hashes[p.name])
    assert [p.name for p in plan.recycle] == ["twin.png"]


def test_apply_copies_and_recycles_never_unlinks(tmp_path):
    done, root = _dirs(tmp_path)
    _slug(done, "a1", b"A")
    (root / "a1_cleaninitial.png").write_bytes(b"raw")
    recycled = []
    plan = sync.plan_sync(done, root, phash=None)
    res = sync.apply(plan, root, recycle=recycled.append)
    assert (root / "a1_cleandone.png").read_bytes() == b"A"
    assert [p.name for p in recycled] == ["a1_cleaninitial.png"]
    assert (root / "a1_cleaninitial.png").exists()  # the fake recycle left it
    assert res == {"copied": 1, "renamed": 0, "recycled": 1, "failed": 0}


def test_the_cli_is_a_dry_run_by_default(tmp_path, capsys):
    done, root = _dirs(tmp_path)
    _slug(done, "a1", b"A")
    assert sync.main(["--done", str(done), "--root", str(root), "--no-phash"]) == 0
    out = capsys.readouterr().out
    assert "dry run" in out and "copy 1" in out
    assert not (root / "a1_cleandone.png").exists()


# LEDGER 394: session 97 put cleaned bytes in the root under the _cleaninitial /
# ref_<slug> names; the sync must rename those, never recycle them.

def test_a_byte_equal_cleaned_copy_is_renamed_not_recycled(tmp_path):
    done, root = _dirs(tmp_path)
    _slug(done, "a1", b"A")
    _slug(done, "290f", b"R")
    (root / "a1_cleaninitial.png").write_bytes(b"A")
    (root / "ref_290f.png").write_bytes(b"R")
    plan = sync.plan_sync(done, root, phash=None)
    assert plan.copy == []
    assert plan.recycle == []
    assert sorted((s.name, d.name) for s, d in plan.rename) == [
        ("a1_cleaninitial.png", "a1_cleandone.png"),
        ("ref_290f.png", "290f_cleandone.png")]


def test_nothing_matching_any_cleandone_sha_is_ever_recycled(tmp_path):
    done, root = _dirs(tmp_path)
    _slug(done, "a1", b"A")
    _slug(done, "b2", b"B")
    (root / "a1_cleandone.png").write_bytes(b"A")
    (root / "a1_firstneedauth.png").write_bytes(b"A")   # name match, same bytes
    (root / "b2_cleaninitial.png").write_bytes(b"A")    # other slug's cleandone bytes
    (root / "dup.png").write_bytes(b"A")                # sha duplicate
    hashes = {"a1_cleandone.png": 1, "b2_cleandone.png": 1, "a1_firstneedauth.png": 1,
              "b2_cleaninitial.png": 1, "dup.png": 1}
    plan = sync.plan_sync(done, root, phash=lambda p: hashes[p.name])
    assert plan.recycle == []


def test_a_name_match_with_different_bytes_is_still_recycled(tmp_path):
    done, root = _dirs(tmp_path)
    _slug(done, "a1", b"A")
    (root / "a1_cleaninitial.png").write_bytes(b"raw")
    plan = sync.plan_sync(done, root, phash=None)
    assert [p.name for p in plan.copy] == ["a1_cleandone.png"]
    assert [p.name for p in plan.recycle] == ["a1_cleaninitial.png"]
    assert plan.rename == []


def test_a_rename_never_overwrites_a_different_target(tmp_path):
    done, root = _dirs(tmp_path)
    _slug(done, "a1", b"A")
    (root / "a1_cleaninitial.png").write_bytes(b"A")
    (root / "a1_cleandone.png").write_bytes(b"OLD")
    plan = sync.plan_sync(done, root, phash=None)
    assert plan.rename == [] and plan.recycle == [] and plan.copy == []
    assert [(s.name, d.name) for s, d in plan.conflicts] == [
        ("a1_cleaninitial.png", "a1_cleandone.png")]


def test_apply_renames_atomically_and_recycles_nothing(tmp_path):
    done, root = _dirs(tmp_path)
    _slug(done, "a1", b"A")
    (root / "a1_cleaninitial.png").write_bytes(b"A")
    recycled = []
    res = sync.apply(sync.plan_sync(done, root, phash=None), root, recycle=recycled.append)
    assert (root / "a1_cleandone.png").read_bytes() == b"A"
    assert not (root / "a1_cleaninitial.png").exists()
    assert recycled == []
    assert res == {"copied": 0, "renamed": 1, "recycled": 0, "failed": 0}


def test_apply_refuses_a_rename_whose_target_appeared(tmp_path):
    done, root = _dirs(tmp_path)
    _slug(done, "a1", b"A")
    (root / "a1_cleaninitial.png").write_bytes(b"A")
    plan = sync.plan_sync(done, root, phash=None)
    (root / "a1_cleandone.png").write_bytes(b"NEW")
    res = sync.apply(plan, root, recycle=lambda p: None)
    assert (root / "a1_cleandone.png").read_bytes() == b"NEW"
    assert (root / "a1_cleaninitial.png").read_bytes() == b"A"
    assert res["renamed"] == 0 and res["failed"] == 1


def test_the_dry_run_prints_rename_and_conflict_counts(tmp_path, capsys):
    done, root = _dirs(tmp_path)
    _slug(done, "a1", b"A")
    (root / "a1_cleaninitial.png").write_bytes(b"A")
    assert sync.main(["--done", str(done), "--root", str(root), "--no-phash"]) == 0
    out = capsys.readouterr().out
    assert "copy 0, rename 1, recycle 0, conflict 0" in out
