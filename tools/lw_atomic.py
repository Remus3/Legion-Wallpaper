"""Atomic text writes for files that several processes write at once.

# arch: unique-temp + retried replace, for the few multi-writer files in ops/runtime

`path.with_name(path.name + ".tmp")` is safe with ONE writer. With two, both use
the same temp file: whoever replaces first takes the other's file away, and on
Windows a replace fails with WinError 32 while the other still has it open
(2026-12-20: a desktop approve against a cleaning batch, pipeline_state.json).

A replace onto a target that a reader has open fails too (WinError 5), and that
one no temp name can avoid, so sharing violations are retried for a short time.
Last writer wins; this does not order the writers.
"""
from __future__ import annotations

import os
import secrets
import time
from pathlib import Path

# ERROR_ACCESS_DENIED (target open), ERROR_SHARING_VIOLATION, ERROR_LOCK_VIOLATION
_BUSY = (5, 32, 33)
REPLACE_WAIT_S = 2.0


def write_text(path, text, encoding="utf-8", newline=None, wait_s=REPLACE_WAIT_S):
    """Replace `path` with `text` whole; on any failure the old file stands and
    the temp file is removed. The temp name is unique to the call."""
    path = Path(path)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp")
    try:
        with open(tmp, "x", encoding=encoding, newline=newline) as f:
            f.write(text)
        _replace(tmp, path, wait_s)
    except BaseException:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass  # the write's own error is the one to report
        raise


def _replace(tmp, path, wait_s):
    deadline = time.monotonic() + wait_s
    pause = 0.01
    while True:
        try:
            os.replace(tmp, path)
            return
        except PermissionError as exc:
            if getattr(exc, "winerror", None) not in _BUSY \
                    or time.monotonic() >= deadline:
                raise
        time.sleep(pause)
        pause = min(pause * 2, 0.1)
