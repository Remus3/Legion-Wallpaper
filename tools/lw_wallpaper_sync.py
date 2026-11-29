# arch: cleaning-done -> wallpaper root sync | section=tools | frozen=no
"""lw_wallpaper_sync.py - copy newly cleaned images into the wallpaper root.

MAIN ORDER 2026-11-29-1415 item LW-3 (W48), first pipeline build slice; the
hand-off's WALLPAPER-SYNC row. The LW-Wallpaper rotator reads only the root of
the wallpaper folder (lw_paths.pictures_dir()), and no LW tool copied a slug's
`<slug>_cleandone.png` there - session 97 did it by hand (LEDGER 383).

One pass:
  1. copy  every images/4.Cleaning Done/<slug>/<slug>_cleandone.png the root
           does not already hold byte-for-byte (atomic tmp + replace);
  2. retire that slug's uncleaned root copies: <slug>_cleaninitial,
           <slug>_firstneedauth, ref_<slug with - as _> (any extension);
  3. dedupe the root: a sha256 duplicate keeps the _cleandone copy (else the
           first by name); a non-cleandone file whose pHash is within
           PHASH_MAX bits of a cleandone is the uncleaned twin.
Retired files go to the Recycle Bin (CLAUDE.md DELETES), never an unlink.
DRY RUN BY DEFAULT; `--apply` acts.

Usage:
  python tools/lw_wallpaper_sync.py [--apply] [--done DIR] [--root DIR] [--no-phash]
"""
from __future__ import annotations

import argparse
import hashlib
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


@dataclass
class Plan:
    copy: list = field(default_factory=list)      # source cleandone paths
    recycle: list = field(default_factory=list)   # root paths to retire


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
    retire = set()
    for d in done_slugs:
        src = d / f"{d.name}{SUFFIX}.png"
        if not src.is_file():
            continue
        cleandone.append((src.name, src))
        if _sha(src) not in root_sha:
            plan.copy.append(src)
        stems = _uncleaned_stems(d.name)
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
            if p.stem.endswith(SUFFIX) or p in retire:
                continue
            h = phash(p)
            if any(bin(h ^ c).count("1") <= PHASH_MAX for c in cd_hashes.values()):
                retire.add(p)
    plan.recycle = sorted(retire)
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
    """Copy (atomic) then retire. A failed recycle is counted, never raised."""
    copied = recycled = failed = 0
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
    return {"copied": copied, "recycled": recycled, "failed": failed}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="copy cleaned images into the wallpaper root")
    ap.add_argument("--apply", action="store_true", help="act (default: dry run)")
    ap.add_argument("--done", type=Path, default=DONE_DIR)
    ap.add_argument("--root", type=Path, default=None)
    ap.add_argument("--no-phash", action="store_true", help="skip the pHash dedupe")
    args = ap.parse_args(argv)
    root = args.root or Path(lw_paths.pictures_dir())
    plan = plan_sync(args.done, root, phash=None if args.no_phash else default_phash)
    mode = "apply" if args.apply else "dry run"
    print(f"wallpaper sync ({mode}): copy {len(plan.copy)}, recycle {len(plan.recycle)}")
    if not args.apply:
        return 0
    res = apply(plan, root)
    print(f"copied {res['copied']}, recycled {res['recycled']}, failed {res['failed']}")
    return 0 if res["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
