# arch: library -> wallpaper root sync | section=tools | frozen=no
"""lw_wallpaper_sync.py - keep the wallpaper root in step with the library.

MAIN ORDER 2026-11-29-1415 item LW-3 (W48), first pipeline build slice; the
hand-off's WALLPAPER-SYNC row. The LW-Wallpaper rotator reads only the root of
the wallpaper folder (lw_paths.pictures_dir()), and no LW tool copied a slug's
`<slug>_cleandone.png` there - session 97 did it by hand (LEDGER 383).

One pass:
  1. copy  every images/4.Cleaning Done/<slug>/<slug>_cleandone.png the root
           does not already hold byte-for-byte (atomic tmp + replace);
  1b. rename a root file holding those bytes under another name (session 97
           copied cleaned bytes as <slug>_cleaninitial / ref_<slug>) to
           <slug>_cleandone (os.replace, same folder; LEDGER 394); a target that
           exists with different bytes is reported as a conflict, never
           overwritten;
  2. retire that slug's uncleaned root copies: <slug>_cleaninitial,
           <slug>_firstneedauth, ref_<slug with - as _> (any extension);
  3. dedupe the root: a sha256 duplicate keeps the _cleandone copy (else the
           first by name); a non-cleandone file whose pHash is within
           PHASH_MAX bits of a cleandone is the uncleaned twin.
Retired files go to the Recycle Bin (CLAUDE.md DELETES), never an unlink.
A root file whose sha256 equals ANY cleandone is never retired.
DRY RUN BY DEFAULT; `--apply` acts.

LIBRARY MODE (the default since WALLPAPER-COVERAGE, 2026-12-13): the cleandone-
only pass above left 856 of 1453 library slugs out of the root (the 2026-12-07
intake batch sits in 1.First Pass Scratch). `plan_library` takes the best
available version of EVERY slug in stages 1-8 (latest stage, then the latest
artifact in it: lastdone > finaldone > finalneedauth > finalinitial > cleandone
> cleanneedauth > cleaninitial > firstdone > firstneedauth > firstinitial; working
files never), one root file per slug. A superseded root copy of that slug goes to the
Recycle Bin only when its bytes also live in the slug's pipeline or
9.Image Backup folder; otherwise it is KEPT and reported. Root files that name
no library slug (the operator's own) are never touched. The LW-Wallpaper tick
runs it (`sync_library` in tools/lw_wallpaper_config.json) with a per-tick copy
limit, so new pipeline output reaches the rotation without a manual step.
A slug the operator rejected from the desktop while nothing was waiting (a
REJECT transition with params.hold) is HELD: no version of it is copied, and its
root copies are retired, until a new candidate is submitted.

Usage:
  python tools/lw_wallpaper_sync.py [--apply] [--images DIR] [--root DIR]
  python tools/lw_wallpaper_sync.py --done DIR [--apply] [--root DIR] [--no-phash]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lw_paths  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DONE_DIR = ROOT / "images" / "4.Cleaning Done"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
PHASH_MAX = 4
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SUFFIX = "_cleandone"
IMAGES_DIR = ROOT / "images"
# Latest stage first; a slug lives in one of these at a time.
LIBRARY_STAGES = ("8.End Review", "7.Last Scratch", "6.Final Done", "5.Final Scratch",
                  "4.Cleaning Done", "3.Cleaning Scratch", "2.First Pass Done",
                  "1.First Pass Scratch")
BACKUP_STAGE = "9.Image Backup"
# Best artifact first. Working files (_firstworking_NN etc.) are never shown.
ARTIFACT_RANK = ("lastdone", "finaldone", "finalneedauth", "finalinitial", "cleandone",
                 "cleanneedauth", "cleaninitial", "firstdone", "firstneedauth", "firstinitial")
# What the LW-Wallpaper rotator can show (lw_wallpaper_config.json extensions).
WALLPAPER_EXTS = {".png", ".jpg", ".jpeg", ".bmp"}
_ROOT_NAME = re.compile(
    r"^(?P<slug>.+)_(?:lastdone|finaldone|finalneedauth|finalinitial|finalworking_\d+"
    r"|cleandone|cleanneedauth|cleaninitial|cleanworking_\d+|firstdone|firstneedauth"
    r"|firstworking_\d+|firstinitial)$", re.IGNORECASE)


@dataclass
class Plan:
    copy: list = field(default_factory=list)      # source cleandone paths
    recycle: list = field(default_factory=list)   # root paths to retire
    rename: list = field(default_factory=list)    # (root src, root dest) pairs
    conflicts: list = field(default_factory=list)  # (root src, dest) not renamed
    kept: list = field(default_factory=list)      # superseded root copies whose
    #                                               bytes the pipeline lacks
    deferred: int = 0                             # slugs past the copy limit


def _sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _images(folder: Path) -> list:
    if not Path(folder).is_dir():
        return []
    return sorted(p for p in Path(folder).iterdir()
                  if p.is_file() and p.suffix.lower() in IMAGE_EXTS)


def default_phash(path: Path) -> int:
    import imagehash
    from PIL import Image
    with Image.open(path) as im:
        return int(str(imagehash.phash(im)), 16)


def _uncleaned_stems(slug: str) -> set:
    return {f"{slug}_cleaninitial".lower(), f"{slug}_firstneedauth".lower(),
            ("ref_" + slug.replace("-", "_")).lower()}


def plan_sync(done_dir: Path, root: Path, phash=default_phash) -> Plan:
    """What one pass would copy and retire. Reads only; never raises on a
    missing folder. phash=None skips the pHash step."""
    plan = Plan()
    root_files = _images(root)
    root_sha = {}
    for p in root_files:
        root_sha.setdefault(_sha(p), []).append(p)
    done_slugs = sorted(d for d in Path(done_dir).iterdir() if d.is_dir()) \
        if Path(done_dir).is_dir() else []
    cleandone = []  # (name, path) of every cleandone that will be in the root
    slugs = []      # (slug dir, cleandone src, its sha)
    for d in done_slugs:
        src = d / f"{d.name}{SUFFIX}.png"
        if src.is_file():
            slugs.append((d, src, _sha(src)))
    protected_sha = {h for _, _, h in slugs}
    retire = set()
    moved = set()   # root files claimed by a rename or a conflict
    for d, src, h in slugs:
        cleandone.append((src.name, src))
        stems = _uncleaned_stems(d.name)
        dest = Path(root) / src.name
        holders = [p for p in root_sha.get(h, [])
                   if p.name.lower() != dest.name.lower() and p not in moved
                   and not p.stem.endswith(SUFFIX)]
        if h not in root_sha:
            plan.copy.append(src)
        elif dest.is_file() and _sha(dest) == h:
            pass  # already in place under its own name
        elif holders:
            cand = next((p for p in holders if p.stem.lower() in stems), holders[0])
            moved.add(cand)
            if dest.is_file():
                plan.conflicts.append((cand, dest))
            else:
                plan.rename.append((cand, dest))
        retire.update(p for p in root_files if p.stem.lower() in stems)
    for group in root_sha.values():
        if len(group) > 1:
            keep = next((p for p in group if p.stem.endswith(SUFFIX)), group[0])
            retire.update(p for p in group if p != keep)
    if phash is not None:
        cd_hashes = {}
        for name, src in cleandone:
            dest = Path(root) / name
            cd_hashes[name] = phash(dest if dest.is_file() else src)
        for p in root_files:
            if p.stem.endswith(SUFFIX) or p in retire or p in moved:
                continue
            h = phash(p)
            if any(bin(h ^ c).count("1") <= PHASH_MAX for c in cd_hashes.values()):
                retire.add(p)
    retire -= moved
    plan.recycle = sorted(p for p in retire if _sha(p) not in protected_sha)
    return plan


# ------------------------------------------------------------- library mode

def best_in(folder: Path, exts=WALLPAPER_EXTS):
    """The best wallpaper file of one slug folder, or None. Reads only."""
    files = {f.stem.lower(): f for f in folder.iterdir()
             if f.is_file() and f.suffix.lower() in exts}
    for art in ARTIFACT_RANK:
        hit = files.get(f"{folder.name}_{art}".lower())
        if hit is not None:
            return hit
    return None


def is_held(best: Path) -> bool:
    """True when the operator's desktop reject keeps this slug off the rotation.

    Held from the REJECT (params.hold) until a later SUBMIT; after that, only
    the exact bytes that were rejected stay out (they come back as the stage
    _initial when the new candidate is rejected too). A needauth is never held.
    """
    if best.stem.lower().endswith("needauth"):
        return False
    try:
        raw = (best.parent / "manifest.json").read_text(encoding="utf-8")
        if '"hold"' not in raw:  # the common case: one small read, no hashing
            return False
        steps = json.loads(raw).get("transitions") or []
    except (OSError, ValueError, AttributeError):
        return False
    holds = [i for i, t in enumerate(steps)
             if t.get("op") == "REJECT" and (t.get("params") or {}).get("hold")]
    if not holds:
        return False
    if not any(t.get("op") == "SUBMIT" for t in steps[holds[-1] + 1:]):
        return True
    return _sha(best) in {steps[i].get("sha256_in") for i in holds}


def best_versions(images_dir: Path, exts=WALLPAPER_EXTS, held=None) -> dict:
    """slug -> path of its best available wallpaper file. Reads only.

    A held slug (is_held) is left out; `held`, when given, collects the names."""
    images_dir = Path(images_dir)
    best = {}
    held = set() if held is None else held
    for stage in LIBRARY_STAGES:
        stage_dir = images_dir / stage
        if not stage_dir.is_dir():
            continue
        for d in sorted(stage_dir.iterdir()):
            if not d.is_dir() or d.name in best or d.name in held:
                continue
            hit = best_in(d, exts)
            if hit is None:
                continue
            if is_held(hit):
                held.add(d.name)
            else:
                best[d.name] = hit
    return best


def _root_slug(path: Path, ref_slugs: dict):
    m = _ROOT_NAME.match(path.stem)
    if m:
        return m.group("slug")
    return ref_slugs.get(path.stem.lower())


def _bytes_elsewhere(path: Path, slug: str, images_dir: Path) -> bool:
    """True when path's bytes also live in the slug's pipeline or backup dir."""
    size = path.stat().st_size
    digest = None
    for stage in (*LIBRARY_STAGES, BACKUP_STAGE):
        d = Path(images_dir) / stage / slug
        if not d.is_dir():
            continue
        for f in d.iterdir():
            if f.is_file() and f.stat().st_size == size:
                digest = digest or _sha(path)
                if _sha(f) == digest:
                    return True
    return False


def plan_library(images_dir: Path, root: Path, limit=None) -> Plan:
    """One root file per library slug, the best available version.

    Copies a missing or out-of-date target; retires the slug's other root
    copies only when their bytes live on in the pipeline; never touches a
    root file that names no library slug. `limit` caps the copies; a slug
    past it is deferred whole (nothing of it retired)."""
    plan = Plan()
    held = set()
    targets = best_versions(images_dir, held=held)
    root = Path(root)
    ref_slugs = {("ref_" + s.replace("-", "_")).lower(): s for s in {*targets, *held}}
    by_slug = {}
    root_by_name = {}
    for p in _images(root):
        root_by_name[p.name.lower()] = p
        slug = _root_slug(p, ref_slugs)
        if slug in targets or slug in held:
            by_slug.setdefault(slug, []).append(p)
    for slug in sorted(held):
        for p in by_slug.get(slug, []):
            (plan.recycle if _bytes_elsewhere(p, slug, images_dir) else plan.kept).append(p)
    for slug in sorted(targets):
        src = targets[slug]
        dest = root_by_name.get(src.name.lower())
        stale = [p for p in by_slug.get(slug, []) if p is not dest]
        in_place = dest is not None and dest.stat().st_size == src.stat().st_size
        if not in_place:
            if dest is not None and not _bytes_elsewhere(dest, slug, images_dir):
                plan.kept.append(dest)
                continue  # never overwrite the only copy of some bytes
            if limit is not None and len(plan.copy) >= limit:
                plan.deferred += 1
                continue
            plan.copy.append(src)
        for p in stale:
            if _bytes_elsewhere(p, slug, images_dir):
                plan.recycle.append(p)
            else:
                plan.kept.append(p)
    return plan


def recycle_bin(path: Path) -> None:
    """Send one file to the Recycle Bin (VisualBasic FileSystem), no console."""
    p = str(Path(path)).replace("'", "''")
    cmd = ("Add-Type -AssemblyName Microsoft.VisualBasic; "
           "[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile("
           f"'{p}', 'OnlyErrorDialogs', 'SendToRecycleBin')")
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", cmd],
                   check=True, capture_output=True, timeout=60, creationflags=NO_WINDOW)


def apply(plan: Plan, root: Path, recycle=recycle_bin) -> dict:
    """Rename (same folder, os.replace), copy (atomic), then retire. A rename
    whose target appeared since planning, or a failed recycle, is counted as
    failed, never raised and never overwritten."""
    copied = renamed = recycled = failed = 0
    for src, dest in plan.rename:
        if dest.exists() or not src.is_file():
            failed += 1
            continue
        try:
            os.replace(src, dest)
            renamed += 1
        except OSError:
            failed += 1
    for src in plan.copy:
        dest = Path(root) / src.name
        tmp = dest.with_name(dest.name + ".tmp")
        tmp.write_bytes(src.read_bytes())
        tmp.replace(dest)
        copied += 1
    for p in plan.recycle:
        try:
            recycle(p)
            recycled += 1
        except (OSError, subprocess.SubprocessError):
            failed += 1
    return {"copied": copied, "renamed": renamed, "recycled": recycled, "failed": failed}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="copy cleaned images into the wallpaper root")
    ap.add_argument("--apply", action="store_true", help="act (default: dry run)")
    ap.add_argument("--done", type=Path, default=None,
                    help="legacy cleandone-only pass over this folder")
    ap.add_argument("--images", type=Path, default=IMAGES_DIR,
                    help="library mode (default): the images/ stage root")
    ap.add_argument("--root", type=Path, default=None)
    ap.add_argument("--no-phash", action="store_true", help="skip the pHash dedupe")
    args = ap.parse_args(argv)
    root = args.root or Path(lw_paths.pictures_dir())
    mode = "apply" if args.apply else "dry run"
    if args.done is None:
        plan = plan_library(args.images, root)
        print(f"wallpaper sync library ({mode}): copy {len(plan.copy)}, "
              f"recycle {len(plan.recycle)}, kept {len(plan.kept)}")
        for p in plan.kept:
            print(f"kept: {p.name} (bytes not found in the pipeline)")
    else:
        plan = plan_sync(args.done, root, phash=None if args.no_phash else default_phash)
        print(f"wallpaper sync ({mode}): copy {len(plan.copy)}, rename {len(plan.rename)}, "
              f"recycle {len(plan.recycle)}, conflict {len(plan.conflicts)}")
    for src, dest in plan.conflicts:
        print(f"conflict: {src.name} holds cleaned bytes but {dest.name} differs; left as is")
    if not args.apply:
        return 0
    res = apply(plan, root)
    print(f"copied {res['copied']}, renamed {res['renamed']}, "
          f"recycled {res['recycled']}, failed {res['failed']}")
    return 0 if res["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
