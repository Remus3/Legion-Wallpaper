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


# WALLPAPER-COVERAGE (operator report 2026-12-13): the wallpaper root held 597
# of 1453 library slugs because the sync read only 4.Cleaning Done. The library
# mode picks the best available version of EVERY slug (latest stage wins), one
# file per slug, and never retires a root copy whose bytes the pipeline lacks.

def _stage(images: Path, stage: str, slug: str, files: dict) -> Path:
    d = images / stage / slug
    d.mkdir(parents=True)
    (d / "manifest.json").write_text("{}", encoding="ascii")
    for suffix, data in files.items():
        (d / f"{slug}_{suffix}").write_bytes(data)
    return d


def _lib(tmp_path):
    images, root = tmp_path / "images", tmp_path / "pics"
    images.mkdir()
    root.mkdir()
    return images, root


def test_best_versions_latest_stage_and_artifact_win(tmp_path):
    images, _ = _lib(tmp_path)
    _stage(images, "1.First Pass Scratch", "f1",
           {"firstinitial.jpg": b"r", "firstworking_01.png": b"w", "firstneedauth.png": b"n"})
    _stage(images, "1.First Pass Scratch", "f2", {"firstinitial.jpg": b"r2"})
    _stage(images, "1.First Pass Scratch", "f3",
           {"firstinitial.webp": b"x", "firstneedauth.png": b"n3"})
    _stage(images, "3.Cleaning Scratch", "c1",
           {"firstinitial.jpg": b"r", "cleaninitial.png": b"ci", "cleanneedauth.png": b"cn"})
    _stage(images, "4.Cleaning Done", "d1",
           {"firstinitial.jpg": b"r", "cleaninitial.png": b"ci", "cleandone.png": b"cd"})
    _stage(images, "5.Final Scratch", "s1",
           {"cleaninitial.png": b"ci", "finalinitial.png": b"fi", "finalneedauth.png": b"fn"})
    _stage(images, "6.Final Done", "g1", {"finalinitial.png": b"fi", "finaldone.png": b"fd"})
    _stage(images, "9.Image Backup", "b1", {"cleaninitial.png": b"b"})
    best = {k: v.name for k, v in sync.best_versions(images).items()}
    assert best == {
        "f1": "f1_firstneedauth.png", "f2": "f2_firstinitial.jpg",
        "f3": "f3_firstneedauth.png", "c1": "c1_cleanneedauth.png",
        "d1": "d1_cleandone.png", "s1": "s1_finalneedauth.png",
        "g1": "g1_finaldone.png"}


def test_library_mode_copies_slugs_outside_cleaning_done(tmp_path):
    images, root = _lib(tmp_path)
    _stage(images, "1.First Pass Scratch", "f1",
           {"firstinitial.jpg": b"r", "firstneedauth.png": b"n"})
    _stage(images, "4.Cleaning Done", "d1", {"cleandone.png": b"cd"})
    (root / "d1_cleandone.png").write_bytes(b"cd")
    plan = sync.plan_library(images, root)
    assert [p.name for p in plan.copy] == ["f1_firstneedauth.png"]
    assert plan.recycle == [] and plan.rename == []


def test_library_mode_supersedes_without_duplicating_a_slug(tmp_path):
    images, root = _lib(tmp_path)
    _stage(images, "5.Final Scratch", "s1",
           {"finalinitial.png": b"cd", "finalneedauth.png": b"fn"})
    _stage(images, "3.Cleaning Scratch", "c1",
           {"cleaninitial.png": b"ci", "cleanneedauth.png": b"cn"})
    (root / "s1_cleandone.png").write_bytes(b"cd")
    (root / "c1_cleaninitial.png").write_bytes(b"ci")
    (root / "operator_own.PNG").write_bytes(b"mine")
    plan = sync.plan_library(images, root)
    assert sorted(p.name for p in plan.copy) == ["c1_cleanneedauth.png", "s1_finalneedauth.png"]
    assert sorted(p.name for p in plan.recycle) == ["c1_cleaninitial.png", "s1_cleandone.png"]
    res = sync.apply(plan, root, recycle=lambda p: None)
    assert res["copied"] == 2 and res["recycled"] == 2 and res["failed"] == 0


def test_library_mode_keeps_a_root_copy_whose_bytes_the_pipeline_lacks(tmp_path):
    images, root = _lib(tmp_path)
    _stage(images, "5.Final Scratch", "s1", {"finalneedauth.png": b"fn"})
    (root / "s1_cleandone.png").write_bytes(b"only-copy-left")
    plan = sync.plan_library(images, root)
    assert [p.name for p in plan.copy] == ["s1_finalneedauth.png"]
    assert plan.recycle == []
    assert [p.name for p in plan.kept] == ["s1_cleandone.png"]


def test_library_mode_backup_bytes_count_as_kept_elsewhere(tmp_path):
    images, root = _lib(tmp_path)
    _stage(images, "5.Final Scratch", "s1", {"finalneedauth.png": b"fn"})
    _stage(images, "9.Image Backup", "s1", {"cleandone.png": b"old"})
    (root / "s1_cleandone.png").write_bytes(b"old")
    plan = sync.plan_library(images, root)
    assert [p.name for p in plan.recycle] == ["s1_cleandone.png"]


def test_library_mode_in_place_target_is_left_alone(tmp_path):
    images, root = _lib(tmp_path)
    _stage(images, "1.First Pass Scratch", "f1", {"firstneedauth.png": b"n"})
    (root / "f1_firstneedauth.png").write_bytes(b"n")
    plan = sync.plan_library(images, root)
    assert plan.copy == [] and plan.recycle == [] and plan.kept == []


def test_library_mode_copy_limit_defers_whole_slugs(tmp_path):
    images, root = _lib(tmp_path)
    for slug in ("a", "b", "c"):
        _stage(images, "5.Final Scratch", slug, {"finalneedauth.png": slug.encode()})
        _stage(images, "9.Image Backup", slug, {"cleandone.png": b"o" + slug.encode()})
        (root / f"{slug}_cleandone.png").write_bytes(b"o" + slug.encode())
    plan = sync.plan_library(images, root, limit=2)
    assert [p.name for p in plan.copy] == ["a_finalneedauth.png", "b_finalneedauth.png"]
    assert [p.name for p in plan.recycle] == ["a_cleandone.png", "b_cleandone.png"]
    assert plan.deferred == 1


def test_the_cli_defaults_to_library_mode(tmp_path, capsys):
    images, root = _lib(tmp_path)
    _stage(images, "1.First Pass Scratch", "f1", {"firstneedauth.png": b"n"})
    assert sync.main(["--images", str(images), "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "library" in out and "dry run" in out and "copy 1" in out
    assert not (root / "f1_firstneedauth.png").exists()
