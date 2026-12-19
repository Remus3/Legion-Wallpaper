"""One operator page for every slug waiting for approval (MAIN ORDER
2026-12-04-2105 item LW-W49-4).

# arch: read-only page writer - pipeline state + manifests -> review_queue.md

WHY. The W49 report counted 213 slugs at NEEDAUTH (148 first-pass, 65 final)
with no single place to judge them. This writes ops/loop/control/review_queue.md
(gitignored live state): per waiting slug the needauth file path (the image to
open), the last gate record's verdict and numbers from its manifest, and the
exact `lw_pipeline approve` / `reject` commands, so the operator can work the
queue in one sitting. Read-only on images and manifests; refresh the state
first with `python tools/lw_pipeline.py scan`.

W51-LW-2: the rows go in pages of PAGE_SIZE slugs, <out stem>/page-NN.md beside
the main file, which keeps the presort / ladder sections and links the pages.
The first-pass batch end (lw_first_pass.refresh_review) rebuilds all of it.

    python tools/lw_review_queue.py [--state P] [--images D] [--out P]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
STATE = REPO / "ops" / "runtime" / "pipeline_state.json"
IMAGES = REPO / "images"
OUT = REPO / "ops" / "loop" / "control" / "review_queue.md"
METRICS = ("lap_ratio", "halo_pct", "band_delta", "msssim", "lpips")
PAGE_SIZE = 50
TITLE = "# LW review queue - slugs waiting for approval"
# Sections owned by other writers (tools/lw_presort.py: "presort", "ladder").
# They sit at the top of the page and survive a re-render of the queue below.
_SECTION_RE = re.compile(
    r"<!-- lw:section (\S+) begin -->\n(.*?)<!-- lw:section \1 end -->\n", re.S)


def _last_audit(folder: Path) -> dict | None:
    try:
        man = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    for t in reversed(man.get("transitions") or []):
        if isinstance(t, dict) and isinstance(t.get("audit"), dict) and t["audit"].get("gate"):
            return t["audit"]
    return None


def _fmt(v):
    return f"{v:.4g}" if isinstance(v, float) else str(v)


def _numbers(audit: dict) -> str:
    metrics = audit.get("metrics") or (audit.get("g1") or {}).get("metrics") or {}
    parts = [f"{k} {_fmt(metrics[k])}" for k in METRICS if k in metrics]
    if isinstance(audit.get("g2"), dict):
        parts.append(f"g2 {audit['g2'].get('verdict')}")
    reasons = audit.get("reasons") or []
    if reasons:
        parts.append("reasons: " + "; ".join(str(r) for r in reasons)[:200])
    return ", ".join(parts)


def waiting_rows(state_path: Path = STATE, images: Path = IMAGES) -> list[dict]:
    """One row per NEEDAUTH slug, sorted by stage then slug."""
    doc = json.loads(Path(state_path).read_text(encoding="utf-8"))
    rows = []
    for slug, img in sorted((doc.get("images") or {}).items()):
        if not isinstance(img, dict) or img.get("substate") != "NEEDAUTH":
            continue
        folder = Path(images) / str(img.get("stage_folder")) / slug
        names = [f.get("name", "") for f in img.get("files") or [] if isinstance(f, dict)]
        thumb = next((n for n in names if "needauth" in n), "")
        audit = _last_audit(folder)
        rows.append({
            "slug": slug, "state": str(img.get("state")),
            "thumb": f"images/{img.get('stage_folder')}/{slug}/{thumb}" if thumb else "",
            "gate": audit.get("gate") if audit else "",
            "verdict": audit.get("verdict") if audit else "no gate record",
            "numbers": _numbers(audit) if audit else ""})
    rows.sort(key=lambda r: (r["state"], r["slug"]))
    return rows


def render(rows: list[dict], generated: str) -> str:
    lines = [TITLE, "",
             f"State scanned: {generated}. Waiting: {len(rows)}.",
             "Open the image, then run the approve or reject line. Refresh: "
             "`python tools/lw_pipeline.py scan` then `python tools/lw_review_queue.py`.", ""]
    stage = None
    for r in rows:
        if r["state"] != stage:
            stage = r["state"]
            count = sum(1 for x in rows if x["state"] == stage)
            lines += [f"## {stage} ({count})", ""]
        lines += [f"### {r['slug']}",
                  f"- image: {r['thumb'] or 'no needauth file listed'}",
                  f"- gate: {r['gate'] or '-'} {r['verdict']}"
                  + (f" ({r['numbers']})" if r["numbers"] else ""),
                  f"- approve: `python tools/lw_pipeline.py approve {r['slug']}`",
                  f"- reject: `python tools/lw_pipeline.py reject {r['slug']} --note \"...\"`",
                  ""]
    text = "\n".join(lines)
    return text.encode("ascii", "replace").decode("ascii")


def pages(rows: list[dict], size: int = PAGE_SIZE) -> list[list[dict]]:
    return [rows[i:i + size] for i in range(0, len(rows), size)]


def render_index(rows: list[dict], generated: str, folder: str) -> str:
    """The main file: one line per page; the rows live in the pages."""
    lines = [TITLE, "", f"State scanned: {generated}. Waiting: {len(rows)}.",
             "Refresh: `python tools/lw_pipeline.py scan` then "
             "`python tools/lw_review_queue.py`.", ""]
    lines += [f"- {folder}/page-{n:02d}.md: {len(p)} slugs, {p[0]['slug']} to {p[-1]['slug']}"
              for n, p in enumerate(pages(rows), 1)]
    return ("\n".join(lines) + "\n").encode("ascii", "replace").decode("ascii")


def waiting_files(images: Path = IMAGES) -> int:
    """needauth files on disk, read without the state document."""
    return sum(1 for p in Path(images).glob("*/*/*needauth.*") if p.is_file())


def _write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(text.encode("ascii", "replace"))
    tmp.replace(path)


def write_pages(rows: list[dict], generated: str, folder: Path) -> int:
    """One file per PAGE_SIZE slugs; pages left from a longer queue are removed
    (generated files, rebuilt from the pipeline on every run)."""
    folder.mkdir(parents=True, exist_ok=True)
    keep = set()
    for n, page in enumerate(pages(rows), 1):
        path = folder / f"page-{n:02d}.md"
        _write(path, render(page, generated))
        keep.add(path.name)
    for old in folder.glob("page-*.md"):
        if old.name not in keep:
            old.unlink()
    return len(keep)


def sections(text: str) -> list[tuple[str, str]]:
    """(name, body) of every marked section, in page order."""
    return [(m.group(1), m.group(2)) for m in _SECTION_RE.finditer(text or "")]


def splice_section(text: str, name: str, body: str) -> str:
    """Replace section `name` in place, else insert it below the title and
    after any sections already there. Pure; LF only."""
    block = (f"<!-- lw:section {name} begin -->\n{body.rstrip(chr(10))}\n"
             f"<!-- lw:section {name} end -->\n")
    text = text or ""
    found = list(_SECTION_RE.finditer(text))
    for m in found:
        if m.group(1) == name:
            return text[:m.start()] + block + text[m.end():]
    if found:
        pos = found[-1].end()
        return text[:pos] + "\n" + block + text[pos:]
    if not text.startswith("# "):
        text = TITLE + "\n\n" + text
    nl = text.find("\n")
    if nl < 0:
        text, nl = text + "\n", len(text)
    pos = nl + 1
    if text[pos:pos + 1] != "\n":
        text = text[:pos] + "\n" + text[pos:]
    pos += 1
    return text[:pos] + block + "\n" + text[pos:]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="lw_review_queue.py")
    ap.add_argument("--state", default=str(STATE))
    ap.add_argument("--images", default=str(IMAGES))
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args(argv)
    try:
        generated = json.loads(Path(args.state).read_text(encoding="utf-8")).get("generated_ts")
        rows = waiting_rows(Path(args.state), Path(args.images))
    except (OSError, ValueError) as exc:
        print(f"review queue: state unreadable ({type(exc).__name__})", file=sys.stderr)
        return 1
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    count = write_pages(rows, str(generated), out.with_suffix(""))
    page = render_index(rows, str(generated), out.stem)
    if out.is_file():
        for name, body in sections(out.read_text(encoding="ascii", errors="replace")):
            page = splice_section(page, name, body)
    _write(out, page)
    print(f"review queue: {len(rows)} waiting in {count} page(s), "
          f"{waiting_files(Path(args.images))} needauth files on disk -> {out.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
