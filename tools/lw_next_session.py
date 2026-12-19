"""Resolve and write the LW next-session hand-off file, namespace guarded.

The hand-off lands in the REPO ROOT and is tracked in git (moved off the
Desktop 2026-09-06, operator-directed via RC's cross-repo note). The Desktop
was untracked, unversioned and unreviewable: nothing could notice a hand-off
going stale, and no diff showed what the last session actually handed over.
The Desktop keeps a SHORTCUT to the repo file, so operator access is unchanged.

The `LW-` prefix stays on the filename even though it is now redundant in-repo.
The Desktop shortcuts are still a shared surface and need distinguishable
names, and the prefix is also what stops a doctored intent document from
naming an arbitrary write target.

Contract:
  * default target is `<repo root>/LW-NEXT-SESSION.txt`;
  * an optional on-disk intent document may name a DIFFERENT file, but only a
    bare filename in the repo root that starts with `LW-`;
  * every other value - absolute path, drive letter, `..` segment, any path
    separator, empty/blank, non-string, malformed or missing document - falls
    back to the default instead of being honoured.

A cross-repo write must be a deliberate act, never a fallback. Rejections are
returned as a reason string rather than raised: a stale intent document must
not be able to fail an operator's `/done`, only to be ignored.

Pure stdlib, so it runs on the CI interpreter. Coverage:
tests/test_lw_next_session_guard.py.

The CONTENT is gated too, and before the write rather than after the commit:
`write_handoff` runs `precommit_gate.scan_handoff_text` over the string and
refuses on non-ASCII, a banned glyph, a 32-hex literal, a user-profile path or
a secret-shaped literal. Same function object as the commit-time gate, so the
rule has one reading. This file is TRACKED in a PUBLIC repo and is the
highest-variance artifact in the tree - written fresh every session, never
reviewed before it is written - and a tracked hand-off that is wrong costs a
history rewrite where a Desktop one cost a single edit. Coverage:
tests/test_handoff_write_gate.py. NOT gated with a per-session exemption list:
an exemption list that grows once per session is a gate disarmed one word at a
time.

CLI:
    python tools/lw_next_session.py --path            # print the resolved target
    python tools/lw_next_session.py --write FILE      # write FILE's content
    (--write appends/replaces the generated "Operator asks" block - P0-1)
    ... | python tools/lw_next_session.py --write -   # write stdin
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# The hand-off content rules live with the commit-time gate, and this module
# calls that exact function object. Two agreeing copies would be a second
# reading of one rule, which is the defect this consolidates - see
# tests/test_handoff_write_gate.py, which asserts the IDENTITY, not the
# behaviour.
try:
    from precommit_gate import scan_handoff_text
except ImportError:  # running with tools/ off sys.path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from precommit_gate import scan_handoff_text

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_NAME = "LW-NEXT-SESSION.txt"
REQUIRED_PREFIX = "LW-"

# Optional. Absent is the normal case - the default is not a fallback for
# failure so much as the standing answer.
INTENT_PATH = ROOT / "ops" / "runtime" / "next_session_intent.json"
INTENT_KEY = "filename"

_SEPARATORS = ("/", "\\")


class HandoffRefused(ValueError):
    """The hand-off carries content that must not reach a tracked public file.

    Subclasses ValueError deliberately: the pre-existing contract was a
    ValueError on non-ASCII and the `--write` CLI catches that, so growing the
    rule set must not change what callers catch.
    """


def choose_filename(value):
    """Validate an intent filename. Returns (filename, reason).

    reason is "" when `value` was accepted; otherwise it explains the rejection
    and the returned filename is DEFAULT_NAME.
    """
    if not isinstance(value, str) or isinstance(value, bool):
        return DEFAULT_NAME, f"intent filename is not a string ({type(value).__name__})"
    name = value.strip()
    if not name:
        return DEFAULT_NAME, "intent filename is empty"
    if any(sep in name for sep in _SEPARATORS):
        return DEFAULT_NAME, f"intent filename {name!r} contains a path separator"
    # A drive letter cannot appear in a bare filename; ":" also catches NTFS
    # alternate data streams.
    if ":" in name:
        return DEFAULT_NAME, f"intent filename {name!r} contains a drive letter or stream"
    if name in (".", "..") or ".." in name:
        return DEFAULT_NAME, f"intent filename {name!r} contains a parent-directory segment"
    if Path(name).is_absolute():
        return DEFAULT_NAME, f"intent filename {name!r} is absolute"
    if not name.startswith(REQUIRED_PREFIX):
        return DEFAULT_NAME, (
            f"intent filename {name!r} is not prefixed {REQUIRED_PREFIX!r} - "
            "it could target a sibling repo's hand-off")
    if name == REQUIRED_PREFIX:
        return DEFAULT_NAME, "intent filename is the bare prefix with no name"
    return name, ""


def choose_filename_from_intent(intent_path=None):
    """Read the intent document and validate what it names. Returns (name, reason)."""
    path = Path(intent_path) if intent_path is not None else INTENT_PATH
    if not path.is_file():
        return DEFAULT_NAME, f"no intent document at {path}"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return DEFAULT_NAME, f"intent document unreadable ({exc.__class__.__name__})"
    if not isinstance(doc, dict):
        return DEFAULT_NAME, "intent document is not a JSON object"
    if INTENT_KEY not in doc:
        return DEFAULT_NAME, f"intent document has no {INTENT_KEY!r} key"
    return choose_filename(doc[INTENT_KEY])


def resolve_target(root=None, intent_path=None):
    """The full path the hand-off will be written to."""
    base = Path(root) if root is not None else ROOT
    name, _reason = choose_filename_from_intent(intent_path)
    return base / name


def write_handoff(text, root=None, intent_path=None):
    """Atomically write `text` to the resolved target. Returns the path written.

    Raises HandoffRefused (a ValueError) when the content breaks a hand-off
    rule - non-ASCII, a banned glyph, a 32-hex literal, a user-profile path or
    a secret-shaped literal. The gate runs BEFORE anything reaches disk: this
    file is TRACKED in a PUBLIC repo, so a bad hand-off caught at commit time
    is already one push from world-readable and a bad one caught later costs a
    history rewrite. Refusing while it is still a string in memory is the only
    point at which the session can simply fix it.

    On refusal NOTHING is written - no target, no `.tmp`, and any existing
    hand-off is left exactly as it was.
    """
    if not isinstance(text, str):
        raise TypeError("hand-off content must be a string")
    violations = scan_handoff_text(text)
    if violations:
        raise HandoffRefused(
            "hand-off REFUSED before writing - "
            f"{len(violations)} rule violation(s):\n" + "\n".join(violations))
    target = resolve_target(root=root, intent_path=intent_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(text, encoding="ascii", newline="\n")
    tmp.replace(target)
    return target


# FLEET-COMMON item 13 a (FLEET-KIT v7, MAIN 0215): the session counter lives
# in the hand-off; /done writes n+1. Stamped HERE, by the one tool /done writes
# the hand-off with, so nobody counts by hand.
SESSION_LINE = re.compile(r"^SESSION:[ \t]*(\d+)[ \t]*$", re.M)
_HEADER = "NEXT SESSION\n------------\n"


def stamp_session(text, previous):
    """`text` with exactly one `SESSION: <n+1>` line, n read from `previous`
    (the hand-off being replaced; none = 0). Under the header when present."""
    m = SESSION_LINE.search(previous or "")
    line = f"SESSION: {int(m.group(1)) + 1 if m else 1}"
    body = re.sub(r"^SESSION:[ \t]*\d+[ \t]*\n?", "", text, flags=re.M)
    if body.startswith(_HEADER):
        return _HEADER + line + "\n" + body[len(_HEADER):]
    return line + "\n" + body


# MAIN ORDER 2026-11-29-1415 item LW-2 (W48): /done prints the count of answers
# owed and not yet sent, and the hand-off carries it as a GENERATED line under
# SESSION (lw_inbox_responder.answers_owed, read-only). Goal: 0.
ANSWERS_LINE = re.compile(r"^ANSWERS OWED:[^\n]*\n?", re.M)


def _answers_owed():
    try:
        import lw_inbox_responder
    except ImportError:  # running with tools/ off sys.path
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import lw_inbox_responder
    return lw_inbox_responder.answers_owed()


def owed_count():
    """len(answers_owed()), or None when it could not be read. Never raises."""
    try:
        return len(_answers_owed())
    except Exception:  # noqa: BLE001 - an unreadable ledger must not fail /done
        return None


def stamp_answers_owed(text, count):
    """`text` with exactly one `ANSWERS OWED: <n|UNKNOWN>` line, under SESSION."""
    line = f"ANSWERS OWED: {'UNKNOWN' if count is None else count}"
    body = ANSWERS_LINE.sub("", text)
    m = SESSION_LINE.search(body)
    if m:
        end = m.end()
        return body[:end] + "\n" + line + body[end:]
    return line + "\n" + body


# MAIN ORDER 2026-11-29-1415 item LW-4 (W48): the hand-off kit line is written
# FROM ops/fleet_kit/MANIFEST.json, never by hand (session 100's hand-off still
# said v31 after v33 landed). A generated `KIT:` line goes under SESSION, and any
# typed "Fleet kit is vN (...)" prose is rewritten to the manifest version.
MANIFEST = Path(__file__).resolve().parent.parent / "ops" / "fleet_kit" / "MANIFEST.json"
KIT_LINE = re.compile(r"^KIT:[^\n]*\n?", re.M)
KIT_PROSE = re.compile(r"Fleet kit is v\d+(?: \([^)]*\))?")


def kit_version(path=None):
    """MANIFEST.json "version" as an int, or None when unreadable. Never raises."""
    try:
        import json
        return int(json.loads(Path(path or MANIFEST).read_text(encoding="utf-8"))["version"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def stamp_kit(text, version):
    """`text` with exactly one generated `KIT:` line under SESSION, typed kit
    prose rewritten to `version` (left alone when the version is unknown)."""
    line = ("KIT: UNKNOWN (ops/fleet_kit/MANIFEST.json unreadable)" if version is None
            else f"KIT: v{version} (ops/fleet_kit/MANIFEST.json)")
    body = KIT_LINE.sub("", text)
    if version is not None:
        body = KIT_PROSE.sub(f"Fleet kit is v{version} (KIT line)", body)
    m = SESSION_LINE.search(body)
    if m:
        end = m.end()
        return body[:end] + "\n" + line + body[end:]
    return line + "\n" + body


# MAIN ORDER 2026-12-13-1546 item W50-LW-1: a first-pass batch end writes its
# PASS/FAIL/HELD/FLAG counts into the hand-off as a generated `LAST BATCH:` line
# under SESSION. The counts also land in ops/runtime/last_batch.json so the
# /done rewrite (--write) re-stamps the line instead of dropping it.
BATCH_STATE = ROOT / "ops" / "runtime" / "last_batch.json"
BATCH_LINE = re.compile(r"^LAST BATCH:[^\n]*\n?", re.M)


def batch_line(doc):
    """The one-line `LAST BATCH:` summary of a batch state document."""
    c = doc.get("counts") or {}
    n = {k: int(c.get(k) or 0) for k in ("pass", "fail", "held", "flag", "processed",
                                         "skipped", "error")}
    return (f"LAST BATCH: {doc.get('kind')} {doc.get('ts')} PASS {n['pass']} "
            f"FAIL {n['fail']} HELD {n['held']} FLAG {n['flag']} (processed "
            f"{n['processed']}, skipped {n['skipped']}, error {n['error']})"
            ).encode("ascii", "replace").decode("ascii")


def read_batch(path=None):
    """The last batch state document, or None. Never raises."""
    try:
        import json
        doc = json.loads(Path(path or BATCH_STATE).read_text(encoding="ascii"))
        return doc if isinstance(doc, dict) else None
    except (OSError, ValueError):
        return None


def stamp_batch(text, doc):
    """`text` with exactly one `LAST BATCH:` line under SESSION (unchanged
    when there is no batch document)."""
    if not doc:
        return text
    body = BATCH_LINE.sub("", text)
    line = batch_line(doc)
    m = SESSION_LINE.search(body)
    if m:
        end = m.end()
        return body[:end] + "\n" + line + body[end:]
    return line + "\n" + body


def record_batch(kind, counts, *, root=None, state_path=None, intent_path=None):
    """Batch end: save the counts and stamp the live hand-off. Returns the line,
    or None when nothing could be written. Never raises: a hand-off problem
    must not fail a batch that already did its work."""
    import json
    from datetime import datetime

    doc = {"kind": kind, "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
           "counts": {k: v for k, v in dict(counts).items() if isinstance(v, int)}}
    state = Path(state_path) if state_path else (
        Path(root) / "ops" / "runtime" / "last_batch.json" if root else BATCH_STATE)
    try:
        state.parent.mkdir(parents=True, exist_ok=True)
        tmp = state.with_name(state.name + ".tmp")
        tmp.write_text(json.dumps(doc), encoding="ascii")
        tmp.replace(state)
    except OSError:
        return None
    try:
        target = resolve_target(root=root, intent_path=intent_path)
        text = target.read_text(encoding="ascii")
        write_handoff(stamp_batch(text, doc), root=root, intent_path=intent_path)
    except (OSError, ValueError):
        return None
    return batch_line(doc)


# MAIN ORDER 2026-12-19-1044 item W51-LW-3: the counts of pictures waiting for the
# operator are read from disk on every close (--write and the kit adoption
# closeout), never typed: the hand-off said about 148 while 832 waited.
WAITING_LINE = re.compile(r"^WAITING:[^\n]*\n?", re.M)
WAITING_STAGES = ("first", "clean", "final", "last")


def waiting_counts(images=None):
    """{stage: needauth files on disk}, or None when images/ cannot be read."""
    base = Path(images) if images is not None else ROOT / "images"
    if not base.is_dir():
        return None
    try:
        return {s: sum(1 for p in base.glob(f"*/*/*_{s}needauth.*") if p.is_file())
                for s in WAITING_STAGES}
    except OSError:
        return None


def stamp_waiting(text, counts):
    """`text` with exactly one `WAITING:` line, under SESSION."""
    line = ("WAITING: UNKNOWN (images/ unreadable)" if counts is None else
            f"WAITING: {sum(counts.values())} needauth files on disk ("
            + ", ".join(f"{k} {v}" for k, v in counts.items()) + ")")
    body = WAITING_LINE.sub("", text)
    m = SESSION_LINE.search(body)
    if m:
        end = m.end()
        return body[:end] + "\n" + line + body[end:]
    return line + "\n" + body


def compose_handoff(text, engine=None):
    """The hand-off with its "Operator asks" block rendered FROM the task engine.

    Ingest P0-1: the batched operator ask is generated from the open-task log
    (`tools/lw_ops_tasks.py`), never hand-written - any existing block is
    replaced, so a stale or typed ask cannot survive a /done. Never raises: an
    unreadable log renders as an UNKNOWN line rather than failing /done.
    """
    try:
        import lw_ops_tasks
    except ImportError:  # running with tools/ off sys.path
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import lw_ops_tasks
    return lw_ops_tasks.inject_operator_asks(text, engine)


def main(argv=None):
    ap = argparse.ArgumentParser(description="LW next-session hand-off writer")
    ap.add_argument("--path", action="store_true",
                    help="print the resolved target and exit")
    ap.add_argument("--write", metavar="FILE",
                    help="write FILE's content ('-' for stdin)")
    args = ap.parse_args(argv)

    name, reason = choose_filename_from_intent()
    if reason and "no intent document" not in reason:
        print(f"intent ignored: {reason}", file=sys.stderr)

    if args.path or not args.write:
        print(resolve_target())
        return 0

    text = sys.stdin.read() if args.write == "-" else Path(args.write).read_text(encoding="utf-8")
    try:
        previous = resolve_target().read_text(encoding="utf-8", errors="replace")
    except OSError:
        previous = ""
    owed = owed_count()
    text = stamp_kit(stamp_batch(stamp_session(text, previous), read_batch()), kit_version())
    text = stamp_waiting(text, waiting_counts())
    text = compose_handoff(stamp_answers_owed(text, owed))
    try:
        written = write_handoff(text)
    except ValueError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    print(written)
    print(f"answers owed: {'UNKNOWN' if owed is None else owed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
