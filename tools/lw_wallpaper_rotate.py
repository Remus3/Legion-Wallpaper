# arch: desktop wallpaper deck rotator | section=tools | frozen=no
"""lw_wallpaper_rotate.py - show every wallpaper exactly once before any repeat.

Design contract: docs/superpowers/specs/2026-07-18-wallpaper-deck-rotator-design.md

The Windows 10 built-in slideshow keeps no deck and no cursor (LastTickLow /
LastTickHigh pinned at 0), so "Shuffle" is memoryless sampling with
replacement and it re-seeds on wake, logon and Explorer restart. This tool
replaces it with a deck: shuffle the corpus into one permutation, walk it to
the end, then reshuffle. The permutation and the cursor are persisted, so the
once-per-cycle guarantee survives the exact events that reset the built-in
shuffle.

Four boundaries, only one of which touches Windows:
  - deck logic   pure functions over plain lists (new_cycle_deck /
                 reconcile_deck / advance). No filesystem, no ctypes - which
                 is what makes the guarantee provable in a test.
  - state io     load_state / save_state, atomic per the CLAUDE.md hard rule.
  - win32 shim   set_wallpaper, SPI_SETDESKWALLPAPER via ctypes. Mocked in
                 tests; the one unit a test cannot cover.
  - cli          argument parsing and command dispatch.

Usage:
  lw_wallpaper_rotate.py tick [--dry-run]   advance one image
  lw_wallpaper_rotate.py status             cycle, position, remaining, next few
  lw_wallpaper_rotate.py reshuffle          force a new cycle now
  lw_wallpaper_rotate.py install            register the LW-Wallpaper task
  lw_wallpaper_rotate.py uninstall          remove the LW-Wallpaper task
  lw_wallpaper_rotate.py approve-current    operator: approve what is shown, advance
  lw_wallpaper_rotate.py reject-current     operator: reject what is shown, advance
  lw_wallpaper_rotate.py install-shortcuts  two desktop shortcuts for the above
  lw_wallpaper_rotate.py next [--notify]    menu: the next wallpaper (no decision)
  lw_wallpaper_rotate.py previous [--notify] menu: one back through what was shown
  lw_wallpaper_rotate.py install-menu [--check | --uninstall]
                                            desktop right-click Approve / Reject /
                                            Previous / Next
  lw_wallpaper_rotate.py undo <slug|last>   put the newest desktop decision back
  lw_wallpaper_rotate.py review-mode on [--stage first|clean|final|last]
                                            decision-only, one stage at a time;
                                            off | toggle | next-stage | status
"""
from __future__ import annotations

import argparse
import contextlib
import ctypes
import io
import json
import os
import random
import subprocess
import sys
from pathlib import Path as _P

sys.path.insert(0, str(_P(__file__).resolve().parent))
import lw_runlog  # noqa: E402 - ingest P0-4 run record
import lw_paths  # noqa: E402  (sibling tool, not a package)
from datetime import UTC, datetime
from pathlib import Path
from xml.sax.saxutils import escape as _xml_escape

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "tools" / "lw_wallpaper_config.json"
LOG_DIR = ROOT / "logs"  # module-level so tests can redirect it
TASK_NAME = "LW-Wallpaper"
STATE_VERSION = 1
HISTORY_MAX = 100

# Legion focus-steal rule: every subprocess authored in this repo passes
# creationflags=CREATE_NO_WINDOW, or a console flashes every interval.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

SPI_SETDESKWALLPAPER = 0x0014
SPIF_UPDATEINIFILE = 0x01
SPIF_SENDWININICHANGE = 0x02

DEFAULT_CONFIG = {
    "source_dir": str(lw_paths.pictures_dir()),
    "interval_minutes": 3,
    "state_path": "ops/runtime/wallpaper_deck.json",
    "extensions": [".jpg", ".jpeg", ".png", ".bmp"],
    # WALLPAPER-COVERAGE: copy the best version of every library slug into
    # source_dir before each scan (lw_wallpaper_sync.plan_library).
    "sync_library": False,
}
# Copies per tick, so a large backlog never runs into the task's 5 min limit.
SYNC_COPY_LIMIT = 40


def _log(msg: str) -> None:
    """Append one line to logs/YYYY-MM-DD.log. Never raises.

    Raw API error strings live here and nowhere else (CLAUDE.md error-handling
    rule); user-facing output stays friendly.
    """
    try:
        stamp = datetime.now()
        log_dir = lw_paths.log_dir(LOG_DIR)  # $LW_LOG_DIR outranks (LOG-LEAK-2)
        log_dir.mkdir(parents=True, exist_ok=True)
        with open(log_dir / f"{stamp:%Y-%m-%d}.log", "a", encoding="utf-8") as fo:
            fo.write(f"{stamp:%H:%M:%S} [lw_wallpaper_rotate] {msg}\n")
    except OSError:
        pass


def _utc_now_ms() -> str:
    """Millisecond stamp, so two changes in one second stay in order."""
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _rng(rng):
    """Default to the module-level random; tests inject a seeded Random."""
    return rng if rng is not None else random


# --------------------------------------------------------------- deck logic
# Pure: plain lists in, plain lists out. No filesystem, no ctypes, no clock.

def new_cycle_deck(present, last_shown=None, rng=None) -> list:
    """Shuffle `present` into a fresh cycle, avoiding a back-to-back repeat.

    Step 3 of the tick algorithm. Without the seam swap the last image of
    cycle N can be the first image of cycle N+1 - a visible repeat, which is
    exactly the complaint this tool exists to fix. A single-image corpus skips
    the swap entirely (there is no other index to swap with), so the seam
    never loops.
    """
    rng = _rng(rng)
    deck = list(present)
    rng.shuffle(deck)
    if last_shown is not None and len(deck) > 1 and deck[0] == last_shown:
        other = rng.randrange(1, len(deck))
        deck[0], deck[other] = deck[other], deck[0]
    return deck


def reconcile_deck(deck, cursor, present, rng=None) -> list:
    """Fold filesystem changes into the current cycle (step 2).

    Deleted files vanish from the owed tail; new files are spliced into the
    owed tail at random positions so pipeline output joins the current cycle
    instead of waiting for the next one. deck[:cursor] is never touched -
    history is history, and keeping it means the cursor stays valid.
    """
    rng = _rng(rng)
    cursor = max(0, min(int(cursor), len(deck)))
    present_set = set(present)
    shown = list(deck[:cursor])
    owed = [name for name in deck[cursor:] if name in present_set]
    known = set(deck)
    for name in present:
        if name not in known:
            owed.insert(rng.randrange(0, len(owed) + 1), name)
    return shown + owed


def _bring_forward(deck, cursor, avoid) -> bool:
    """Swap the first owed image `avoid` does not match into deck[cursor]."""
    for i in range(cursor, len(deck)):
        if not avoid(deck[i]):
            deck[cursor], deck[i] = deck[i], deck[cursor]
            return True
    return False


def advance(deck, cursor, present, last_shown=None, rng=None, avoid=None):
    """Steps 2-4: reconcile, roll the cycle if exhausted, take one pick.

    Returns (deck, cursor, pick, started_new_cycle). The cursor comes back
    already advanced past the pick, so the caller only has to persist it.
    `avoid(name)` names pictures that must not be next: another owed one is
    swapped in, else a new cycle opens, else there is no pick.
    """
    rng = _rng(rng)
    if not present:
        return list(deck), cursor, None, False
    # Reconcile only an in-progress cycle. A fresh or exhausted deck falls
    # through to the reshuffle below, so the first-ever tick opens cycle 1
    # instead of being silently built by the splice.
    if deck and cursor < len(deck):
        deck = reconcile_deck(deck, cursor, present, rng=rng)
    started_new = False
    if not deck or cursor >= len(deck):
        deck = new_cycle_deck(present, last_shown=last_shown, rng=rng)
        cursor = 0
        started_new = True
    if avoid is not None and not _bring_forward(deck, cursor, avoid):
        deck = new_cycle_deck(present, last_shown=last_shown, rng=rng)
        cursor, started_new = 0, True
        if not _bring_forward(deck, cursor, avoid):
            return deck, cursor, None, False
    return deck, cursor + 1, deck[cursor], started_new


# ----------------------------------------------------------------- state io

def default_state(source_dir: str) -> dict:
    return {
        "version": STATE_VERSION,
        "source_dir": str(source_dir),
        "deck": [],
        "cursor": 0,
        "cycle": 0,
        "last_shown": None,
        "cycle_started_utc": None,
        "last_tick_utc": None,
        # [name, size] per applied picture, newest last; `back` is how many
        # steps Previous has walked back from the newest (0 = live).
        "history": [],
        "back": 0,
    }


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def load_state(path, source_dir: str = "") -> dict:
    """Read the deck state. Missing or corrupt state rebuilds - never raises.

    A rotator must not wedge the desktop over a bad JSON file, so every
    failure mode here degrades to a fresh deck and a log line.
    """
    fresh = default_state(source_dir)
    path = Path(path)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return fresh
    try:
        data = json.loads(raw)
    except ValueError:
        _log(f"state file unreadable ({path}) - rebuilding a fresh deck")
        return fresh
    if not isinstance(data, dict) or data.get("version") != STATE_VERSION:
        _log(f"state file shape or version unusable ({path}) - rebuilding a fresh deck")
        return fresh
    deck = data.get("deck")
    cursor = data.get("cursor")
    if not isinstance(deck, list) or not all(isinstance(name, str) for name in deck):
        _log(f"state deck is not a list of names ({path}) - rebuilding a fresh deck")
        return fresh
    if not _is_int(cursor) or not 0 <= cursor <= len(deck):
        _log(f"state cursor out of range ({path}) - rebuilding a fresh deck")
        return fresh

    state = dict(fresh)
    state["source_dir"] = data.get("source_dir") or str(source_dir)
    state["deck"] = list(deck)
    state["cursor"] = cursor
    cycle = data.get("cycle")
    state["cycle"] = cycle if _is_int(cycle) and cycle >= 0 else 0
    last_shown = data.get("last_shown")
    state["last_shown"] = last_shown if isinstance(last_shown, str) else None
    for key in ("cycle_started_utc", "last_tick_utc"):
        value = data.get(key)
        state[key] = value if isinstance(value, str) else None
    history = data.get("history")
    if isinstance(history, list):
        state["history"] = [[e[0], e[1]] for e in history
                            if isinstance(e, list) and len(e) == 2
                            and isinstance(e[0], str) and _is_int(e[1])][-HISTORY_MAX:]
    back = data.get("back")
    if _is_int(back) and 0 <= back < len(state["history"]):
        state["back"] = back
    return state


def save_state(path, state) -> None:
    """Atomic write (CLAUDE.md hard rule): serialize, write tmp, replace.

    A tick can land while another reader is mid-read, so the target is only
    ever swapped in whole. Serializing first means a bad state object never
    creates a tmp file at all, and a failed replace cleans its tmp up.
    """
    path = Path(path)
    payload = json.dumps(state, indent=2) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(payload, encoding="utf-8")
        tmp.replace(path)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


# ------------------------------------------------------------------- config

def load_config(path=None) -> dict:
    """Config with defaults filled in and state_path resolved to absolute."""
    path = Path(path) if path else CONFIG_PATH
    cfg = dict(DEFAULT_CONFIG)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        _log(f"config unreadable ({path}) - using defaults: {type(exc).__name__}")
        data = {}
    if isinstance(data, dict):
        for key in DEFAULT_CONFIG:
            if data.get(key) is not None:
                cfg[key] = data[key]
    state_path = Path(str(cfg["state_path"]))
    if not state_path.is_absolute():
        state_path = ROOT / state_path
    cfg["state_path"] = str(state_path)
    try:
        cfg["interval_minutes"] = max(1, int(cfg["interval_minutes"]))
    except (TypeError, ValueError):
        cfg["interval_minutes"] = DEFAULT_CONFIG["interval_minutes"]
    return cfg


def scan_source(source_dir, extensions) -> list:
    """Image filenames directly under source_dir, sorted. Never raises."""
    wanted = {str(e).lower() if str(e).startswith(".") else "." + str(e).lower()
              for e in extensions}
    try:
        entries = list(Path(source_dir).iterdir())
    except OSError:
        return []
    return sorted(p.name for p in entries if p.is_file() and p.suffix.lower() in wanted)


# ---------------------------------------------------------------- win32 shim

def set_wallpaper(path) -> bool:
    """Set the desktop wallpaper. True on success.

    Setting a concrete file drops Windows out of slideshow mode into
    single-image mode, which is what stops the built-in slideshow from
    fighting the rotator. This is the only unit that talks to Windows;
    tests inject a stand-in. Documented escalation if Windows ever reasserts
    slideshow mode: IDesktopWallpaper::SetWallpaper (CLSID_DesktopWallpaper).
    """
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.SystemParametersInfoW.argtypes = [
            ctypes.c_uint, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint,
        ]
        user32.SystemParametersInfoW.restype = ctypes.c_int
        ok = user32.SystemParametersInfoW(
            SPI_SETDESKWALLPAPER, 0, str(path),
            SPIF_UPDATEINIFILE | SPIF_SENDWININICHANGE,
        )
        if not ok:
            _log(f"SystemParametersInfoW failed for {path}: "
                 f"GetLastError={ctypes.get_last_error()}")
            return False
        return True
    except Exception as exc:  # noqa: BLE001 - a tick must never crash the scheduled task
        _log(f"set_wallpaper crashed for {path}: {type(exc).__name__}: {exc}")
        return False


# --------------------------------------------------------------- commands

def _source_dir(config) -> Path:
    """The configured corpus dir with `~` / `%VAR%` expanded.

    One resolver for every command: `status` and `reshuffle` once read the
    tracked `~/Pictures` literally (present=0, reshuffle "not found") while
    `tick` expanded it.
    """
    return lw_paths.expand(config.get("source_dir") or DEFAULT_CONFIG["source_dir"])


def library_sync(source_dir) -> None:
    """Bring source_dir in step with the whole library (bounded per tick)."""
    import lw_wallpaper_sync as wsync
    plan = wsync.plan_library(wsync.IMAGES_DIR, Path(source_dir), limit=SYNC_COPY_LIMIT)
    if plan.copy or plan.recycle:
        res = wsync.apply(plan, Path(source_dir))
        _log(f"library sync: copied {res['copied']} recycled {res['recycled']} "
             f"failed {res['failed']} kept {len(plan.kept)} deferred {plan.deferred}")


def _run_sync(config, source_dir, sync_fn=None) -> None:
    if not config.get("sync_library"):
        return
    try:
        (sync_fn or library_sync)(source_dir)
    except Exception as exc:  # noqa: BLE001 - a sync fault must never stop the rotation
        _log(f"library sync failed: {type(exc).__name__}: {exc}")


def tick(config, dry_run: bool = False, rng=None, set_wallpaper_fn=None, sync_fn=None,
         hive=None):
    """Advance one image. Returns (exit_code, pick_or_None)."""
    if dry_run:
        return _tick_locked(config, dry_run=True, rng=rng)
    try:
        with _rotation_lock(config, TICK_LOCK_S):
            if _queue_pending(config):
                # A click that queued while the lock was busy: work it now,
                # and its advance is this tick's.
                code, _ = drain_queue(config, set_wallpaper_fn=set_wallpaper_fn,
                                      sync_fn=sync_fn, rng=rng)
                return code, load_state(_state_path(config)).get("last_shown")
            result = _tick_locked(config, rng=rng, set_wallpaper_fn=set_wallpaper_fn,
                                  sync_fn=sync_fn)
    except _lock_busy():
        _log("tick skipped: rotation lock busy")
        return 1, None
    if review_mode_on(config):
        refresh_review_label(config, hive)
    return result


def _tick_locked(config, dry_run=False, rng=None, set_wallpaper_fn=None, sync_fn=None,
                 sync=True, avoid=None):
    """tick() for a caller that holds the rotation lock."""
    if review_mode_on(config):
        return _review_tick_locked(config, dry_run=dry_run, set_wallpaper_fn=set_wallpaper_fn,
                                   sync_fn=sync_fn, sync=sync, avoid=avoid)
    source_dir = _source_dir(config)
    state_path = Path(str(config.get("state_path") or DEFAULT_CONFIG["state_path"]))
    extensions = config.get("extensions") or DEFAULT_CONFIG["extensions"]

    if not source_dir.is_dir():
        _log(f"source directory missing: {source_dir}")
        print(f"tick: source directory not found - {source_dir}", file=sys.stderr)
        return 2, None

    if sync and not dry_run:
        _run_sync(config, source_dir, sync_fn)

    present = scan_source(source_dir, extensions)
    if not present:
        _log(f"source directory empty: {source_dir} - nothing to show")
        return 0, None

    state = load_state(state_path, source_dir=str(source_dir))
    # Deck entries are relative to source_dir, so a moved corpus keeps its deck.
    state["source_dir"] = str(source_dir)
    deck, cursor, pick, started_new = advance(
        state["deck"], state["cursor"], present,
        last_shown=state.get("last_shown"), rng=rng, avoid=avoid,
    )
    if pick is None:
        return 0, None
    if dry_run:
        return 0, pick

    show = set_wallpaper_fn or set_wallpaper
    if not show(str(source_dir / pick)):
        # Not shown, so still owed: the cursor does not move and nothing is written.
        _log(f"wallpaper not applied - {pick} stays owed")
        print("tick: could not apply the wallpaper (see logs) - image stays owed",
              file=sys.stderr)
        return 1, pick

    now = _utc_now()
    state["deck"] = deck
    state["cursor"] = cursor
    state["last_shown"] = pick
    state["last_tick_utc"] = _utc_now_ms()
    _remember(state, source_dir, pick)
    if started_new:
        state["cycle"] = int(state.get("cycle") or 0) + 1
        state["cycle_started_utc"] = now
    # WP-PICKLOG (MAIN W44): one line per applied tick, so a rotation is auditable.
    _log(f"pick {pick} pos {cursor}/{len(deck)} cycle {state.get('cycle')}")
    try:
        save_state(state_path, state)
    except OSError as exc:
        _log(f"state save failed ({state_path}): {type(exc).__name__}: {exc}")
        print("tick: image set, but the deck state could not be saved (see logs)",
              file=sys.stderr)
        return 1, pick
    return 0, pick


def _remember(state, source_dir, name) -> None:
    """A new picture from the deck: append it and leave any walk back."""
    try:
        size = (Path(source_dir) / name).stat().st_size
    except OSError:
        size = -1
    state["history"] = (state.get("history") or [])[-(HISTORY_MAX - 1):] + [[name, size]]
    state["back"] = 0


def _still_valid(source_dir, entry) -> bool:
    """A history entry is shown again only while its file is unchanged.

    A decision, a stage move or a new source renames, retires or rewrites the
    root copy, so a missing file or a changed size means "not this picture"."""
    try:
        return (Path(source_dir) / entry[0]).stat().st_size == entry[1]
    except OSError:
        return False


def _step_history(config, state, direction, avoid=None, set_wallpaper_fn=None):
    """Show the nearest valid history entry back (-1) or forward (+1).

    Returns (code, pick): (0, None) when there is none, state untouched."""
    source_dir = _source_dir(config)
    history = state.get("history") or []
    back = int(state.get("back") or 0)
    current = state.get("last_shown")
    while True:
        back += 1 if direction < 0 else -1
        if not 0 <= back < len(history):
            return 0, None
        name = history[-1 - back][0]
        if name == current or not _still_valid(source_dir, history[-1 - back]):
            continue
        if avoid is not None and avoid(name):
            continue
        break
    if not (set_wallpaper_fn or set_wallpaper)(str(source_dir / name)):
        _log(f"wallpaper not applied - history {name}")
        return 1, name
    state["back"] = back
    state["last_shown"] = name
    state["last_tick_utc"] = _utc_now_ms()
    _log(f"history {'back' if direction < 0 else 'forward'} {name} back {back}")
    try:
        save_state(Path(str(config.get("state_path") or DEFAULT_CONFIG["state_path"])), state)
    except OSError as exc:
        _log(f"state save failed: {type(exc).__name__}: {exc}")
        return 1, name
    return 0, name


def _forward_locked(config, rng=None, set_wallpaper_fn=None, avoid=None):
    """Next: forward through a walk back first, then the deck as usual."""
    state = load_state(Path(str(config["state_path"])), str(_source_dir(config)))
    if int(state.get("back") or 0) > 0:
        if review_mode_on(config):
            gone = _not_waiting(config)
            avoid = gone if avoid is None else (lambda n, a=avoid: a(n) or gone(n))
        code, pick = _step_history(config, state, +1, avoid=avoid,
                                   set_wallpaper_fn=set_wallpaper_fn)
        if code != 0 or pick is not None:
            return code, pick
    return _tick_locked(config, rng=rng, set_wallpaper_fn=set_wallpaper_fn,
                        sync=False, avoid=avoid)


def navigate(config, direction, rng=None, set_wallpaper_fn=None, sync_fn=None):
    """The desktop menu's Next (+1) / Previous (-1). No pipeline decision.

    Returns (code, message); (0, "") when Previous is already at the start."""
    try:
        with _rotation_lock(config, CLICK_LOCK_S):
            if direction > 0:
                code, pick = _forward_locked(config, rng=rng,
                                             set_wallpaper_fn=set_wallpaper_fn)
            else:
                state = load_state(Path(str(config["state_path"])), str(_source_dir(config)))
                code, pick = _step_history(
                    config, state, -1, set_wallpaper_fn=set_wallpaper_fn,
                    avoid=_not_waiting(config) if review_mode_on(config) else None)
                if code == 0 and pick is None:
                    return 0, ""
            if code == 0 and pick is None and review_mode_on(config):
                # Nothing else waits in the stage: the picture (or the black
                # "stage done" screen) stays. No popup: the screen says it.
                return 0, ""
            if code != 0 or pick is None:
                return code or 1, "could not change the wallpaper (see logs)"
            if direction > 0:
                _run_sync(config, _source_dir(config), sync_fn)
            return 0, f"now showing {pick}"
    except _lock_busy():
        return 2, "the rotation is busy - click again"


# ------------------------------------------------ decision-only mode (review)
# Operator orders 2026-12-20: "temporarily, only show the backgrounds needing a
# decision", then "we do it by stages ... when we run out, to a black screen".
# While on, every advance (tick, Next, the advance after a click, Previous)
# shows only pictures of ONE stage waiting for approval whose rotation copy
# holds the pipeline's bytes; presort "recommended" first, none repeated until
# all were shown. An empty stage puts a solid black wallpaper at the screen
# size (a runtime file, never in the rotation folder) until the stage is
# switched, a picture of that stage arrives, or the mode is turned off.
# Off: the deck, untouched.
EMPTY_NOTICE = "No wallpapers waiting for a decision"
REVIEW_STAGE_ORDER = ("last", "final", "clean", "first")
REVIEW_STAGES = ("first", "clean", "final", "last")  # the operator's order
REVIEW_STAGE_LABEL = {"first": "first-pass", "clean": "cleaning",
                      "final": "final-pass", "last": "last-pass"}
REVIEW_MENU_KEY = "LWReviewMode"
REVIEW_NEXT_KEY = "LWReviewNextStage"
STAGE_DONE_STEM = "wallpaper_stage_done"
SM_CXSCREEN, SM_CYSCREEN = 0, 1
FALLBACK_SCREEN = (2560, 1440)


def review_mode_path(config) -> Path:
    return _state_path(config).with_name("wallpaper_review_mode.json")


def load_review_mode(config) -> dict:
    mode = {"on": False, "stage": "first", "shown": [], "empty": False}
    try:
        data = json.loads(review_mode_path(config).read_text(encoding="ascii"))
    except (OSError, ValueError):
        return mode
    if isinstance(data, dict):
        mode["on"] = data.get("on") is True
        mode["empty"] = data.get("empty") is True
        if data.get("stage") in REVIEW_STAGES:
            mode["stage"] = data["stage"]
        shown = data.get("shown")
        if isinstance(shown, list):
            mode["shown"] = [s for s in shown if isinstance(s, str)]
    return mode


def save_review_mode(config, mode) -> None:
    path = review_mode_path(config)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(dict(mode, updated_utc=_utc_now_ms()), sort_keys=True) + "\n",
                   encoding="ascii")
    tmp.replace(path)


def review_mode_on(config) -> bool:
    return load_review_mode(config)["on"]


def review_label(on, stage="first", left=0) -> str:
    if not on:
        return "Decision-only wallpapers: off"
    return f"Decision-only: {REVIEW_STAGE_LABEL[stage]} ({left} left)"


def review_label_for(config) -> str:
    mode = load_review_mode(config)
    if not mode["on"]:
        return review_label(False)
    return review_label(True, mode["stage"], len(waiting_queue(config, mode["stage"])))


def review_status_line(config) -> str:
    mode = load_review_mode(config)
    counts = review_counts(config)
    others = ", ".join(f"{s} {counts.get(s, 0)}" for s in REVIEW_STAGES)
    if not mode["on"]:
        return f"review-mode: off - waiting {others}"
    left = counts.get(mode["stage"], 0)
    line = f"review-mode: on - stage {mode['stage']} - {left} waiting"
    if not left:
        line += " - stage done: black screen"
    return line + f" (all stages: {others})"


def refresh_review_label(config, hive=None) -> None:
    """Rewrite the menu label (mode, stage, count) when the menu is installed."""
    try:
        hive = hive or WinregHive()
        key = f"{MENU_BASE}\\{REVIEW_MENU_KEY}"
        label = review_label_for(config)
        current = hive.get(key, "MUIVerb")
        if current is not None and current != label:
            hive.set(key, "MUIVerb", label)
    except Exception as exc:  # noqa: BLE001 - the mode stands; the label is cosmetic
        _log(f"review menu label not updated: {type(exc).__name__}: {exc}")


def set_review_mode(config, on, hive=None, stage=None) -> int:
    """Turn the mode on or off, or switch stage; a fresh round each time.
    Without a stage, on keeps the stage it had (first the first time)."""
    if stage is not None and stage not in REVIEW_STAGES:
        raise ValueError(f"unknown review stage: {stage}")
    try:
        with _rotation_lock(config, CLICK_LOCK_S):
            stage = stage or load_review_mode(config)["stage"]
            save_review_mode(config, {"on": bool(on), "stage": stage, "shown": [],
                                      "empty": False})
    except _lock_busy():
        return 2
    _log(f"review mode {'on' if on else 'off'} stage {stage}")
    refresh_review_label(config, hive)
    return 0


def review_next_stage(config, hive=None) -> tuple:
    """first -> clean -> final -> last -> first; turns the mode on.
    Returns (code, new stage)."""
    stage = load_review_mode(config)["stage"]
    nxt = REVIEW_STAGES[(REVIEW_STAGES.index(stage) + 1) % len(REVIEW_STAGES)]
    return set_review_mode(config, True, hive=hive, stage=nxt), nxt


def screen_size() -> tuple:
    """(width, height) of the primary screen in physical pixels."""
    try:
        user32 = ctypes.WinDLL("user32")
        with contextlib.suppress(Exception):
            user32.SetProcessDPIAware()
        w, h = user32.GetSystemMetrics(SM_CXSCREEN), user32.GetSystemMetrics(SM_CYSCREEN)
        if w > 0 and h > 0:
            return int(w), int(h)
    except Exception as exc:  # noqa: BLE001 - a fallback size still signals
        _log(f"screen size unreadable: {type(exc).__name__}: {exc}")
    return FALLBACK_SCREEN


def stage_done_path(config, size) -> Path:
    return _state_path(config).with_name(f"{STAGE_DONE_STEM}_{size[0]}x{size[1]}.png")


def _black_png(width, height) -> bytes:
    import struct
    import zlib

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))
    raw = (b"\x00" + b"\x00" * (width * 3)) * height
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def stage_done_image(config) -> Path:
    """The solid black "stage done" wallpaper at the screen size (made once)."""
    size = screen_size()
    path = stage_done_path(config, size)
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(_black_png(*size))
        tmp.replace(path)
    return path


def is_stage_done_screen(config, shown) -> bool:
    shown = Path(str(shown or "."))
    return shown.name.lower().startswith(STAGE_DONE_STEM) and \
        os.path.normcase(os.path.normpath(str(shown.parent))) == \
        os.path.normcase(os.path.normpath(str(_state_path(config).parent)))


def _images_dir(config) -> Path:
    return Path(str(config.get("images_dir") or ROOT / "images"))


def _presort_recommended(config) -> set:
    """{(stage, slug)} the newest presort record calls recommended."""
    folder = Path(str(config.get("presort_dir") or ROOT / "ops" / "runtime" / "presort"))
    try:
        newest = sorted(folder.glob("????-??-??.json"))[-1]
        rows = json.loads(newest.read_text(encoding="utf-8")).get("rows") or []
    except (IndexError, OSError, ValueError, AttributeError):
        return set()
    return {(r.get("stage"), r.get("slug")) for r in rows
            if isinstance(r, dict) and r.get("bucket") == "recommended"}


def waiting_queue(config, stage=None) -> list:
    """[(stage, slug, pipeline file)] waiting for a decision, in review order;
    only `stage` when one is given.

    Waiting = the folder's best picture is its needauth (the rule
    classify_shown uses, so an approve click on it is an approve)."""
    import lw_pipeline as pl
    import lw_wallpaper_sync as wsync
    images = _images_dir(config)
    rec = _presort_recommended(config)
    only, out = stage, []
    for stage in (REVIEW_STAGE_ORDER if only is None else (only,)):
        stage_dir = images / pl.SCRATCH_DIR[stage]
        if not stage_dir.is_dir():
            continue
        items = []
        for folder in stage_dir.iterdir():
            if not folder.is_dir():
                continue
            try:
                best = wsync.best_in(folder)
            except OSError:
                continue
            if best is not None and best.stem.lower() == f"{folder.name}_{stage}needauth".lower():
                items.append((stage, folder.name, best))
        items.sort(key=lambda t: ((stage, t[1]) not in rec, t[1]))
        out += items
    return out


def review_counts(config) -> dict:
    counts = {}
    for stage, _, _ in waiting_queue(config):
        counts[stage] = counts.get(stage, 0) + 1
    return counts


def _root_copy_ok(source_dir, src, copy=True) -> bool:
    """The rotation copy of `src` holds its bytes; a missing one is copied in.
    A different file under that name is left alone and the picture skipped."""
    import lw_pipeline as pl
    dest = Path(source_dir) / src.name
    try:
        if dest.exists():
            return dest.stat().st_size == src.stat().st_size and \
                pl.sha256_file(dest) == pl.sha256_file(src)
        if not copy:
            return True
        part = dest.with_name(dest.name + ".part")
        part.write_bytes(src.read_bytes())
        if pl.sha256_file(part) != pl.sha256_file(src):
            part.unlink()
            return False
        os.rename(part, dest)  # never replaces an existing file
        _log(f"review copy {src.name} into the rotation")
        return True
    except OSError as exc:
        _log(f"review copy {src.name} failed: {type(exc).__name__}: {exc}")
        return False


def _waiting_names(config) -> dict:
    return {p.name: p for _, _, p in waiting_queue(config, load_review_mode(config)["stage"])}


def _not_waiting(config):
    """avoid() for history while the mode is on: skip what no longer waits."""
    waiting = _waiting_names(config)
    source_dir = _source_dir(config)

    def avoid(name):
        src = waiting.get(name)
        if src is None:
            return True
        try:
            return (source_dir / name).stat().st_size != src.stat().st_size
        except OSError:
            return True
    return avoid


def _review_tick_locked(config, dry_run=False, set_wallpaper_fn=None, sync_fn=None,
                        sync=True, avoid=None):
    source_dir = _source_dir(config)
    if not source_dir.is_dir():
        _log(f"source directory missing: {source_dir}")
        return 2, None
    if sync and not dry_run:
        _run_sync(config, source_dir, sync_fn)
    state_path = _state_path(config)
    state = load_state(state_path, source_dir=str(source_dir))
    mode = load_review_mode(config)
    queue = waiting_queue(config, mode["stage"])
    names = {p.name for _, _, p in queue}
    shown = [n for n in mode["shown"] if n in names]
    # On the black screen nothing of the stage is on show.
    current = None if mode["empty"] else state.get("last_shown")

    def candidates(seen):
        return [p for _, _, p in queue if p.name not in seen and p.name != current
                and not (avoid is not None and avoid(p.name))]
    def first_ok(seen):
        return next((p for p in candidates(seen)
                     if _root_copy_ok(source_dir, p, copy=not dry_run)), None)
    pick = first_ok(set(shown))
    if pick is None:  # every waiting picture was shown: a new round
        shown = []
        pick = first_ok(set())
    if pick is None:
        if not queue and not mode["empty"] and not dry_run:
            black = stage_done_image(config)
            if not (set_wallpaper_fn or set_wallpaper)(str(black)):
                _log(f"wallpaper not applied - stage done {black.name}")
                return 1, None
            mode.update(empty=True, shown=[])
            save_review_mode(config, mode)
            _log(f"review mode: stage {mode['stage']} done - black screen")
        return 0, None
    if dry_run:
        return 0, pick.name
    if not (set_wallpaper_fn or set_wallpaper)(str(source_dir / pick.name)):
        _log(f"wallpaper not applied - review {pick.name}")
        return 1, pick.name
    state["last_shown"] = pick.name
    state["last_tick_utc"] = _utc_now_ms()
    _remember(state, source_dir, pick.name)
    mode.update(shown=shown + [pick.name], empty=False)
    _log(f"review pick {pick.name} ({len(mode['shown'])}/{len(queue)})")
    try:
        save_review_mode(config, mode)
        save_state(state_path, state)
    except OSError as exc:
        _log(f"state save failed: {type(exc).__name__}: {exc}")
        return 1, pick.name
    return 0, pick.name


def status(config) -> list:
    """Human-readable deck status lines."""
    source_dir = _source_dir(config)
    state_path = Path(str(config.get("state_path") or DEFAULT_CONFIG["state_path"]))
    extensions = config.get("extensions") or DEFAULT_CONFIG["extensions"]
    state = load_state(state_path, source_dir=str(source_dir))
    deck = state["deck"]
    cursor = state["cursor"]
    remaining = max(0, len(deck) - cursor)
    upcoming = deck[cursor:cursor + 5]
    return [
        f"{TASK_NAME}: cycle={state['cycle']} position={cursor}/{len(deck)} "
        f"remaining={remaining}",
        f"source_dir={source_dir} present={len(scan_source(source_dir, extensions))}",
        f"last_shown={state['last_shown']} last_tick_utc={state['last_tick_utc']}",
        "next: " + (", ".join(upcoming) if upcoming else "(new cycle on the next tick)"),
    ]


def reshuffle(config, rng=None) -> int:
    """Force a new cycle now. Does not set a wallpaper - the next tick does."""
    try:
        with _rotation_lock(config, CLICK_LOCK_S):
            return _reshuffle_locked(config, rng)
    except _lock_busy():
        print("reshuffle: the rotation is busy - try again", file=sys.stderr)
        return 1


def _reshuffle_locked(config, rng=None) -> int:
    source_dir = _source_dir(config)
    state_path = Path(str(config.get("state_path") or DEFAULT_CONFIG["state_path"]))
    extensions = config.get("extensions") or DEFAULT_CONFIG["extensions"]
    if not source_dir.is_dir():
        _log(f"source directory missing: {source_dir}")
        print(f"reshuffle: source directory not found - {source_dir}", file=sys.stderr)
        return 2
    present = scan_source(source_dir, extensions)
    if not present:
        _log(f"source directory empty: {source_dir} - nothing to reshuffle")
        print("reshuffle: no images found - nothing to do")
        return 0
    state = load_state(state_path, source_dir=str(source_dir))
    state["source_dir"] = str(source_dir)
    state["deck"] = new_cycle_deck(present, last_shown=state.get("last_shown"), rng=rng)
    state["cursor"] = 0
    state["cycle"] = int(state.get("cycle") or 0) + 1
    state["cycle_started_utc"] = _utc_now()
    try:
        save_state(state_path, state)
    except OSError as exc:
        _log(f"state save failed ({state_path}): {type(exc).__name__}: {exc}")
        print("reshuffle: could not save the deck state (see logs)", file=sys.stderr)
        return 1
    print(f"reshuffle: cycle {state['cycle']} over {len(state['deck'])} images")
    return 0


# ------------------------------------------------- operator decision (W51-LW-1)
# MAIN ORDER 2026-12-19-1044: the operator judges the picture on screen. Only an
# operator click runs these (they log actor=operator), never a tick or an agent.
# Operator orders 2026-12-20 (LEDGER 429):
#   - a click captures the picture ON SCREEN at that moment (path + sha256) and
#     the decision applies to exactly those bytes, however the rotation has
#     moved since; no wait timer refuses a click any more;
#   - clicks queue (one line each) and are worked in click order under the
#     rotation lock, then the desktop advances ONCE, past every picture decided;
#   - a click that worked is silent; a box says why one did not;
#   - every decision is logged with what `undo` needs to put it back exactly.
#   waiting picture   approve / reject goes to lw_pipeline
#   anything else     approve: nothing to record. reject: see _reject_route
#   bytes changed     refused (E): bytes the operator never saw are never decided

CLICK_LOCK_S = 60   # a click waits this long for a running tick or click
TICK_LOCK_S = 60
SPI_GETDESKWALLPAPER = 0x0073
REJECT_NOTE = "rejected from the desktop"
REJECTED_DIR = "_rejected"  # under source_dir; scan_source reads no subfolder
UNDO_DIR = "_undo"          # under images/: hard-linked "before" copies
SHORTCUTS = {"LW approve wallpaper": "approve-current",
             "LW reject wallpaper": "reject-current"}


def _state_path(config) -> Path:
    return Path(str(config.get("state_path") or DEFAULT_CONFIG["state_path"]))


def _rotation_lock(config, wait_s):
    """OS-held lock beside the deck state; it dies with its holder."""
    import lw_ops_tasks
    path = _state_path(config)
    return lw_ops_tasks.handle_lock(path.with_name(path.name + ".lock"), wait_s)


def _lock_busy():
    import lw_ops_tasks
    return lw_ops_tasks.LockBusy


def queue_path(config) -> Path:
    return _state_path(config).with_name("wallpaper_click_queue.jsonl")


def decision_log_path(config) -> Path:
    return _state_path(config).with_name("wallpaper_decisions.jsonl")


def _append_jsonl(path, row, wait_s=10) -> None:
    import lw_ops_tasks
    path = Path(path)
    with lw_ops_tasks.handle_lock(path.with_name(path.name + ".lock"), wait_s):
        with open(path, "a", encoding="ascii") as fo:
            fo.write(json.dumps(row, sort_keys=True) + "\n")


def _queue_pending(config) -> bool:
    try:
        return queue_path(config).stat().st_size > 0
    except OSError:
        return False


def _take_queue(config) -> list:
    """Every queued click, oldest first; the queue is emptied atomically."""
    import lw_ops_tasks
    path = queue_path(config)
    with lw_ops_tasks.handle_lock(path.with_name(path.name + ".lock"), 10):
        try:
            raw = path.read_text(encoding="ascii")
        except OSError:
            return []
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text("", encoding="ascii")
        tmp.replace(path)
    rows = []
    for line in raw.splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            _log(f"click queue line unreadable, skipped: {line[:120]!r}")
    return rows


def get_wallpaper() -> str:
    """Path of the wallpaper on the desktop, or "" when it cannot be read."""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        ok = ctypes.WinDLL("user32").SystemParametersInfoW(
            SPI_GETDESKWALLPAPER, len(buf), buf, 0)
        return buf.value if ok else ""
    except Exception as exc:  # noqa: BLE001 - unreadable = refuse, never a crash
        _log(f"get_wallpaper failed: {type(exc).__name__}: {exc}")
        return ""


def capture(config, verb, shown_fn=None, now=None):
    """What the click means, fixed at the click: (row, "") or (None, why)."""
    import lw_pipeline as pl
    source_dir = _source_dir(config)
    on_screen = Path((shown_fn or get_wallpaper)() or ".")
    if is_stage_done_screen(config, on_screen):
        return None, ""  # the black "stage done" screen: nothing to decide
    if os.path.normcase(os.path.normpath(str(on_screen.parent))) != \
            os.path.normcase(os.path.normpath(str(source_dir))):
        return None, "the picture on screen was not set by the rotator"
    try:
        digest = pl.sha256_file(on_screen)
        size = on_screen.stat().st_size
    except OSError:
        return None, f"could not read {on_screen.name} - nothing was decided"
    stamp = (now or datetime.now(UTC)).isoformat(timespec="milliseconds")
    return {"verb": verb, "name": on_screen.name, "sha256": digest, "size": size,
            "clicked_utc": stamp, "pid": os.getpid()}, ""


def classify_shown(name, digest, images_dir):
    """(kind, slug, pipeline file name or why) for captured wallpaper bytes.

    waiting   the slug's current needauth, same name and bytes
    library   the slug's current best picture, nothing waiting
    stale     an older copy: the slug has moved on, or is held
    outside   names no slug in a pipeline stage folder
    mismatch  carries a current file's name but not its bytes
    """
    import lw_pipeline as pl
    import lw_wallpaper_sync as wsync
    shown = Path(name)
    stages = [Path(images_dir) / s for s in wsync.LIBRARY_STAGES]
    refs = {}
    if shown.stem.lower().startswith("ref_"):
        refs = {("ref_" + d.name.replace("-", "_")).lower(): d.name
                for s in stages if s.is_dir() for d in s.iterdir() if d.is_dir()}
    slug = wsync._root_slug(shown, refs)
    folder = next((s / slug for s in stages if (s / slug).is_dir()), None) if slug else None
    if folder is None:
        return "outside", slug, ""
    current = folder / shown.name
    if current.is_file() and digest != pl.sha256_file(current):
        return "mismatch", slug, f"{slug}: the picture clicked is not the version in the pipeline"
    best = wsync.best_in(folder)
    if best is None or digest != pl.sha256_file(best) or wsync.is_held(best):
        return "stale", slug, ""
    if best.stem.endswith("needauth"):
        # Same bytes under an older name were not shown AS the candidate.
        return ("waiting" if best.name == shown.name else "stale"), slug, best.name
    return "library", slug, best.name


def _reject_route(kind, slug, name):
    """lw_pipeline argv for a reject, or None for "set the root copy aside".

    Only `waiting` and `library` touch the pipeline. A stale copy says nothing
    about the version that replaced it, and an outside file has no slug."""
    if kind == "waiting":
        return ["reject", slug, "--note", REJECT_NOTE]
    if kind == "library":
        return ["reject-shown", slug, "--file", name, "--note", REJECT_NOTE]
    return None


def _set_aside(shown) -> Path:
    """Move one wallpaper file into _rejected/ under a free name. Same volume,
    one rename, never an overwrite or a delete."""
    shown = Path(shown)
    folder = shown.parent / REJECTED_DIR
    folder.mkdir(exist_ok=True)
    dest, n = folder / shown.name, 2
    while dest.exists():
        dest = folder / f"{shown.stem}.{n}{shown.suffix}"
        n += 1
    os.rename(shown, dest)
    return dest


def _pipeline(pipeline_fn, images_dir, argv):
    """Run one lw_pipeline command; its console text goes to the log, because
    pythonw has no console to show it on."""
    import lw_pipeline
    if pipeline_fn is None:
        pipeline_fn = lw_pipeline.main
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            code = pipeline_fn(["--root", str(images_dir), *argv])
    except lw_pipeline.StateRefreshError as exc:
        # The decision is made: it must get its row, or undo cannot see it.
        _log(f"pipeline {argv[0]} {argv[1]} stands, {exc}")
        return 0
    except (Exception, SystemExit) as exc:  # noqa: BLE001 - raw error to the log only
        _log(f"pipeline {argv[0]} {argv[1]} crashed: {type(exc).__name__}: {exc}")
        return 1
    if code != 0:
        _log(f"pipeline {argv[0]} {argv[1]} rc {code}: {out.getvalue().strip()[-400:]}")
    return code


def _slug_files(images_dir, slug) -> dict:
    """{path relative to images/: sha256} for every file of the slug, backup too."""
    import lw_pipeline as pl
    images_dir = Path(images_dir)
    out = {}
    for folder in pl.slug_folders(pl.Ctx(images_dir), slug, include_backup=True):
        for p in folder.iterdir():
            if p.is_file():
                out[p.relative_to(images_dir).as_posix()] = pl.sha256_file(p)
    return out


def _snapshot(images_dir, slug, store) -> None:
    """Hard-link (copy where a link fails) every file of the slug into store.
    A link costs no space and pipeline writes never edit a file in place."""
    images_dir = Path(images_dir)
    for rel in _slug_files(images_dir, slug):
        dest = Path(store) / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(images_dir / rel, dest)
        except OSError:
            tmp = dest.with_name(dest.name + ".tmp")
            tmp.write_bytes((images_dir / rel).read_bytes())
            tmp.replace(dest)


def _where(images_dir, slug):
    import lw_pipeline as pl
    folders = pl.slug_folders(pl.Ctx(images_dir), slug, include_backup=False)
    return ", ".join(f"{f.parent.name}/{f.name}" for f in folders) or "-"


def _apply_click(config, row, images_dir, pipeline_fn):
    """Work one queued click. Returns (ok, changed, message, slug)."""
    verb, name = row["verb"], row["name"]
    source_dir = _source_dir(config)
    try:
        kind, slug, name_or_why = classify_shown(name, row["sha256"], images_dir)
    except OSError as exc:
        _log(f"{verb}-current {name} unreadable: {type(exc).__name__}: {exc}")
        return False, False, f"could not read the pipeline for {name} (see logs)", None
    label = slug or name
    if kind == "mismatch":
        return False, False, name_or_why, slug
    entry = {"time_utc": _utc_now_ms(), "clicked_utc": row.get("clicked_utc"),
             "verb": verb, "image": name, "sha256": row["sha256"], "kind": kind,
             "slug": slug, "from": _where(images_dir, slug) if slug else "-"}
    argv = None
    if verb == "approve":
        argv = ["approve", slug, "--actor", "operator"] if kind == "waiting" else None
        action = "approve" if argv else "none"
    else:
        argv = _reject_route(kind, slug, name_or_why)
        action = argv[0] if argv else "set aside"
    if action == "set aside":
        root_file = source_dir / name
        import lw_pipeline as pl
        if not root_file.is_file() or pl.sha256_file(root_file) != row["sha256"]:
            if kind == "outside":
                return False, False, f"{label} is no longer in the wallpaper folder", slug
            action = "none"  # the stale copy has already left the rotation
        else:
            try:
                entry["root_to"] = str(_set_aside(root_file).relative_to(source_dir))
            except OSError as exc:
                _log(f"{verb}-current {name} not moved: {type(exc).__name__}: {exc}")
                return False, False, f"could not move {label} out of the rotation (see logs)", slug
            entry["root_from"] = name
    if argv is not None:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
        store = Path(images_dir) / UNDO_DIR / f"{stamp}-{slug}"
        try:
            entry["before"] = _slug_files(images_dir, slug)
            _snapshot(images_dir, slug, store / "before")
        except OSError as exc:
            _log(f"{verb}-current {slug} undo snapshot failed: {type(exc).__name__}: {exc}")
            return False, False, f"could not {verb} {label} (see logs)", slug
        code = _pipeline(pipeline_fn, images_dir, argv)
        if code != 0:
            return False, False, f"could not {verb} {label} (see logs)", slug
        entry["store"] = store.relative_to(images_dir).as_posix()
        try:
            entry["after"] = _slug_files(images_dir, slug)
        except OSError as exc:
            # A batch already took the slug further; undo refuses on None.
            _log(f"{verb}-current {slug} moved on at once: {type(exc).__name__}: {exc}")
            entry["after"] = None
    entry["action"] = action
    entry["to"] = _where(images_dir, slug) if slug else entry.get("root_to", "-")
    _append_jsonl(decision_log_path(config), entry)
    _log(f"{verb}-current image={name} kind={kind} action={action} dest={entry['to']} rc 0")
    return True, action != "none", f"{action} {label}", slug


def _same_picture(source_dir, rows, slugs):
    """Predicate over wallpaper names: is this one of the pictures decided?"""
    import lw_pipeline as pl
    import lw_wallpaper_sync as wsync
    names = {r["name"] for r in rows}
    shas = {(r["size"], r["sha256"]) for r in rows}
    slugs = {s for s in slugs if s}
    refs = {("ref_" + s.replace("-", "_")).lower(): s for s in slugs}

    def same(name):
        if name in names or wsync._root_slug(Path(name), refs) in slugs:
            return True
        path = Path(source_dir) / name
        try:
            size = path.stat().st_size
            return any(size == sz for sz, _ in shas) and \
                (size, pl.sha256_file(path)) in shas
        except OSError:
            return True  # unreadable: not a picture to move on to
    return same


def drain_queue(config, images_dir=None, pipeline_fn=None, set_wallpaper_fn=None,
                sync_fn=None, rng=None, advance=True):
    """Work every queued click in order, then advance once. Caller holds the
    rotation lock. Returns (code, message): 0 when every click stood and the
    desktop moved on, else the failures joined for one message box."""
    rows = _take_queue(config)
    if not rows:
        return 0, ""
    images_dir = Path(images_dir) if images_dir else ROOT / "images"
    failures, done, slugs = [], [], []
    for row in rows:
        ok, _, message, slug = _apply_click(config, row, images_dir, pipeline_fn)
        if ok:
            done.append(row)
            slugs.append(slug)
        else:
            _log(f"{row['verb']}-current refused: {row['name']}: {message}")
            failures.append(message)
    if done and advance:
        code, pick = _forward_locked(
            config, rng=rng, set_wallpaper_fn=set_wallpaper_fn,
            avoid=_same_picture(_source_dir(config), done, slugs))
        # In decision-only mode an empty stage is not a failure: the black
        # "stage done" screen is on (code 0, no pick).
        stage_done = code == 0 and pick is None and review_mode_on(config)
        if not stage_done and (code != 0 or pick is None):
            _log(f"advance after {len(done)} decision(s) failed rc {code}")
            failures.append(f"decision recorded, advance failed: "
                            f"{', '.join(s or r['name'] for s, r in zip(slugs, done, strict=True))} (see logs)")
        else:
            # After the advance, so nobody waits on it; it retires the old
            # root copies, so a decided picture cannot come back as it was.
            _run_sync(config, _source_dir(config), sync_fn)
    return (1 if failures else 0), "; ".join(failures)


def decide_current(config, verb, images_dir=None, shown_fn=None, pipeline_fn=None,
                   now=None, set_wallpaper_fn=None, sync_fn=None, rng=None):
    """One click: capture what is on screen, queue it, work the queue.

    Returns (code, message). A click whose row another process works (it held
    the lock) returns (0, ""): that process reports any failure."""
    row, why = capture(config, verb, shown_fn=shown_fn, now=now)
    if row is None and not why:
        _log(f"{verb}-current on the stage-done screen: nothing to decide")
        return 0, ""
    if row is None:
        _log(f"{verb}-current refused: {why}")
        return 2, why
    _append_jsonl(queue_path(config), row)
    try:
        with _rotation_lock(config, CLICK_LOCK_S):
            return drain_queue(config, images_dir, pipeline_fn, set_wallpaper_fn,
                               sync_fn, rng)
    except _lock_busy():
        _log(f"{verb}-current {row['name']} queued; the rotation lock is busy")
        return 0, ""  # it stays queued: the next click or tick works it


def _decision_rows(config) -> list:
    try:
        lines = decision_log_path(config).read_text(encoding="ascii").splitlines()
    except OSError:
        return []
    rows = []
    for line in lines:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def undo(config, which, images_dir=None) -> tuple:
    """Put back the newest decision on `which` (a slug, or "last") exactly.

    Refused, nothing changed, unless the slug's files are still exactly what
    the decision left. The state after it is moved into the undo store (not
    deleted) and the hard-linked "before" files are moved back."""
    import lw_pipeline as pl
    images_dir = Path(images_dir) if images_dir else ROOT / "images"
    try:
        with _rotation_lock(config, CLICK_LOCK_S):
            rows = _decision_rows(config)
            undone = {r.get("undoes") for r in rows if r.get("action") == "undo"}
            live = [r for r in rows if r.get("action") not in ("none", "undo")
                    and r.get("time_utc") not in undone
                    and (which == "last" or r.get("slug") == which)]
            if not live:
                return 2, f"undo: no decision on {which} to undo"
            row = live[-1]
            slug = row.get("slug")
            if row["action"] == "set aside":
                src = _source_dir(config) / row["root_to"]
                dst = _source_dir(config) / row["root_from"]
                if dst.exists() or not src.is_file():
                    return 2, f"undo: {row['root_to']} cannot go back to {row['root_from']}"
                os.rename(src, dst)
            else:
                if _slug_files(images_dir, slug) != row["after"]:
                    return 2, f"undo: {slug} changed after the decision - nothing undone"
                folders = pl.slug_folders(pl.Ctx(images_dir), slug, include_backup=True)
                if any((f / ".lw.lock").exists() for f in folders):
                    return 2, f"undo: {slug} has a stage lock held"
                store = images_dir / row["store"]
                before = store / "before"
                got = {}
                for p in before.rglob("*"):
                    if p.is_file():
                        got[p.relative_to(before).as_posix()] = pl.sha256_file(p)
                if got != row["before"]:
                    return 2, f"undo: the saved copy of {slug} is incomplete - nothing undone"
                after = store / f"after-{datetime.now(UTC):%Y%m%dT%H%M%S%f}"
                for f in folders:
                    dest = after / f.relative_to(images_dir)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    os.rename(f, dest)
                for stage in sorted({Path(r).parent for r in row["before"]}):
                    (images_dir / stage).parent.mkdir(parents=True, exist_ok=True)
                    os.rename(before / stage, images_dir / stage)
                ctx = pl.Ctx(images_dir)
                ctx.log(slug, "UNDO", row.get("to") or "-", row.get("from") or "-", "0" * 12,
                        note=f"desktop {row['verb']} of {row['image']} undone")
                try:
                    pl.refresh_state(ctx)
                except pl.StateRefreshError as exc:  # put back already: row it
                    _log(f"undo {slug} stands, {exc}")
            _append_jsonl(decision_log_path(config), {
                "time_utc": _utc_now_ms(), "action": "undo", "undoes": row["time_utc"],
                "slug": slug, "image": row["image"]})
            _log(f"undo {row['verb']} image={row['image']} slug={slug}")
            return 0, f"undo: {row['verb']} of {row['image']} put back"
    except _lock_busy():
        return 2, "undo: the rotation is busy - try again"


def _notify(message: str) -> None:
    """Why a click did not move on: pythonw has no console, so a message box.
    Called after the lock is released, so an open box blocks nothing."""
    try:
        ctypes.WinDLL("user32").MessageBoxW(None, message, "Legion Wallpaper", 0x40)
    except Exception as exc:  # noqa: BLE001 - the decision already stands
        _log(f"notify failed: {type(exc).__name__}: {exc}")


def install_shortcuts(runner=None) -> int:
    """Write the two desktop shortcuts (WScript.Shell, no console window)."""
    def quote(value):
        return "'" + str(value).replace("'", "''") + "'"

    lines = ["$ErrorActionPreference = 'Stop'",
             "$desk = [Environment]::GetFolderPath('Desktop')",
             "$shell = New-Object -ComObject WScript.Shell"]
    for name, cmd in SHORTCUTS.items():
        arguments = f'"{Path(__file__).resolve()}" {cmd} --notify'
        lines += [f"$s = $shell.CreateShortcut((Join-Path $desk {quote(name + '.lnk')}))",
                  f"$s.TargetPath = {quote(_pythonw())}",
                  f"$s.Arguments = {quote(arguments)}",
                  f"$s.WorkingDirectory = {quote(ROOT)}",
                  "$s.Save()"]
    proc = (runner or subprocess.run)(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", "; ".join(lines)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=60, creationflags=NO_WINDOW)
    if proc.returncode != 0:
        _log(f"shortcut install rc={proc.returncode} stderr={proc.stderr!r}")
        print("install-shortcuts: could not write the shortcuts (see logs)",
              file=sys.stderr)
        return 1
    print("install-shortcuts: " + ", ".join(SHORTCUTS))
    return 0


# ------------------------------------------------------ desktop context menu
# HKCU\Software\Classes\DesktopBackground\Shell\<key>: per user, no admin.
# Not "Next desktop background": that is Windows' own slideshow entry.
MENU_BASE = r"Software\Classes\DesktopBackground\Shell"
# Approve / Reject are the two desktop shortcuts only (operator 2026-12-20:
# "the right-click context menu for approve or reject isn't needed").
MENU = {"LWPreviousWallpaper": ("Previous wallpaper", "previous", "imageres.dll,255"),
        "LWNextWallpaper": ("Next wallpaper", "next", "imageres.dll,280"),
        # The label is rewritten with the mode, stage and count (review_label).
        "LWReviewMode": ("Decision-only wallpapers: off", "review-mode toggle",
                         "imageres.dll,76"),
        "LWReviewNextStage": ("Decision-only: next stage", "review-mode next-stage",
                              "imageres.dll,76")}
# Keys an older install wrote: install deletes them, check calls them drift.
RETIRED_MENU = ("LWApproveWallpaper", "LWRejectWallpaper")


def menu_command(cmd, pythonw=None, script=None) -> str:
    """The command line Explorer runs: pythonw (no console), both paths quoted
    because the repo path has a space in it."""
    pythonw = pythonw or _pythonw()
    script = script or str(Path(__file__).resolve())
    return f'"{pythonw}" "{script}" {cmd} --notify'


def menu_values(pythonw=None, script=None, review_text=None) -> dict:
    """{subkey: {value name: data}} the menu wants; "" is (Default)."""
    want = {}
    for key, (label, cmd, icon) in MENU.items():
        if key == REVIEW_MENU_KEY:
            label = review_text or review_label(False)
        want[key] = {"MUIVerb": label, "Icon": icon}
        want[key + "\\command"] = {"": menu_command(cmd, pythonw, script)}
    return want


class WinregHive:
    """HKCU through winreg; tests pass a dict-backed stand-in instead."""

    def __init__(self):
        import winreg
        self.w = winreg

    def get(self, path, name):
        try:
            with self.w.OpenKey(self.w.HKEY_CURRENT_USER, path) as key:
                return self.w.QueryValueEx(key, name)[0]
        except OSError:
            return None

    def set(self, path, name, data):
        with self.w.CreateKeyEx(self.w.HKEY_CURRENT_USER, path, 0,
                                self.w.KEY_SET_VALUE) as key:
            self.w.SetValueEx(key, name, 0, self.w.REG_SZ, data)

    def delete(self, path):
        try:
            self.w.DeleteKey(self.w.HKEY_CURRENT_USER, path)
        except FileNotFoundError:
            pass


def install_menu(mode="install", hive=None, pythonw=None, script=None,
                 review_text=None) -> int:
    """install (idempotent), uninstall, or check. 0 = in the wanted state."""
    hive = hive or WinregHive()
    want = menu_values(pythonw, script, review_text)

    def drop(subs):
        for sub in sorted(subs, key=len, reverse=True):  # command keys first
            hive.delete(f"{MENU_BASE}\\{sub}")
    retired = [s for k in RETIRED_MENU for s in (k + "\\command", k)]
    if mode == "uninstall":
        drop(list(want) + retired)
        print("install-menu: removed " + ", ".join(MENU))
        return 0
    drift = [f"{sub}:{name or '(Default)'}" for sub, values in want.items()
             for name, data in values.items() if hive.get(f"{MENU_BASE}\\{sub}", name) != data]
    drift += [f"{k}:retired" for k in RETIRED_MENU
              if hive.get(f"{MENU_BASE}\\{k}", "MUIVerb") is not None
              or hive.get(f"{MENU_BASE}\\{k}\\command", "") is not None]
    if mode == "check":
        print("install-menu: " + ("ok" if not drift else "drift " + ", ".join(drift)))
        return 0 if not drift else 1
    drop(retired)
    for sub, values in want.items():
        for name, data in values.items():
            hive.set(f"{MENU_BASE}\\{sub}", name, data)
    print("install-menu: " + ", ".join(want[k]["MUIVerb"] for k in MENU))
    return 0


# -------------------------------------------------------------- scheduling

def _pythonw() -> str:
    """pythonw.exe next to the running interpreter - no console flash per tick."""
    exe = Path(sys.executable)
    windowless = exe.with_name("pythonw.exe")
    return str(windowless if windowless.exists() else exe)


def _task_user_id() -> str:
    user = os.environ.get("USERNAME") or ""
    domain = os.environ.get("USERDOMAIN") or ""
    if domain and user:
        return domain + "\\" + user
    return user


def task_xml(interval_minutes: int, start_boundary: str = "") -> str:
    """Task Scheduler XML: at logon, repeating every interval_minutes forever.

    XML rather than plain schtasks flags because schtasks rejects /RI for an
    ONLOGON schedule, and the Task Scheduler UI only offers preset repetition
    intervals - an arbitrary 3 minute repeat has to be set programmatically.
    """
    # EXACTLY ONE trigger repeats. A LogonTrigger's Repetition only starts
    # when that trigger fires, so a logon-only task sits idle until the next
    # logon - hence the TimeTrigger, which starts the repeat at install time
    # and resumes its pattern across reboots on its own. Giving BOTH triggers
    # a Repetition ran two independent schedules at once, halving the real
    # interval (measured 2026-08-13: 1.54 min per tick against a configured 3)
    # and wrapping a 468 image cycle in 12 h instead of 23 h. The LogonTrigger
    # therefore stays as a one-shot kick after a logon.
    # Local time, not UTC - schtasks reads it as local.
    boundary = start_boundary or datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    script = str(Path(__file__).resolve())
    command = _xml_escape(_pythonw())
    arguments = _xml_escape(f'"{script}" tick')
    workdir = _xml_escape(str(ROOT))
    user_id = _task_user_id()
    principals = ""
    if user_id:
        principals = (
            "  <Principals>\n"
            '    <Principal id="Author">\n'
            f"      <UserId>{_xml_escape(user_id)}</UserId>\n"
            "      <LogonType>InteractiveToken</LogonType>\n"
            "      <RunLevel>LeastPrivilege</RunLevel>\n"
            "    </Principal>\n"
            "  </Principals>\n"
        )
    return (
        '<?xml version="1.0" encoding="UTF-16"?>\n'
        '<Task version="1.2" '
        'xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">\n'
        "  <RegistrationInfo>\n"
        f"    <Description>Legion Wallpaper deck rotator - one image per tick, "
        f"every image once per cycle.</Description>\n"
        "  </RegistrationInfo>\n"
        "  <Triggers>\n"
        "    <LogonTrigger>\n"
        "      <Enabled>true</Enabled>\n"
        "    </LogonTrigger>\n"
        "    <TimeTrigger>\n"
        "      <Enabled>true</Enabled>\n"
        f"      <StartBoundary>{_xml_escape(boundary)}</StartBoundary>\n"
        "      <Repetition>\n"
        f"        <Interval>PT{int(interval_minutes)}M</Interval>\n"
        "        <StopAtDurationEnd>false</StopAtDurationEnd>\n"
        "      </Repetition>\n"
        "    </TimeTrigger>\n"
        "  </Triggers>\n"
        + principals +
        "  <Settings>\n"
        "    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>\n"
        "    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>\n"
        "    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>\n"
        "    <AllowHardTerminate>true</AllowHardTerminate>\n"
        "    <StartWhenAvailable>true</StartWhenAvailable>\n"
        "    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>\n"
        "    <IdleSettings>\n"
        "      <StopOnIdleEnd>false</StopOnIdleEnd>\n"
        "      <RestartOnIdle>false</RestartOnIdle>\n"
        "    </IdleSettings>\n"
        "    <AllowStartOnDemand>true</AllowStartOnDemand>\n"
        "    <Enabled>true</Enabled>\n"
        "    <Hidden>false</Hidden>\n"
        "    <RunOnlyIfIdle>false</RunOnlyIfIdle>\n"
        "    <WakeToRun>false</WakeToRun>\n"
        "    <ExecutionTimeLimit>PT5M</ExecutionTimeLimit>\n"
        "    <Priority>7</Priority>\n"
        "  </Settings>\n"
        '  <Actions Context="Author">\n'
        "    <Exec>\n"
        f"      <Command>{command}</Command>\n"
        f"      <Arguments>{arguments}</Arguments>\n"
        f"      <WorkingDirectory>{workdir}</WorkingDirectory>\n"
        "    </Exec>\n"
        "  </Actions>\n"
        "</Task>\n"
    )


def _schtasks(args, runner=None):
    run = runner or subprocess.run
    return run(
        ["schtasks"] + list(args),
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=NO_WINDOW,
    )


def _apply_slideshow_registry(interval_minutes: int) -> None:
    """Clear the built-in slideshow so a stale theme cannot reassert it.

    WallpaperStyle is deliberately left alone: the rotator has no business
    changing how images are fitted.
    """
    import winreg  # Windows-only, imported lazily so the module loads anywhere

    key_path = "Control Panel\\Personalization\\Desktop Slideshow"
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key_path, 0,
                            winreg.KEY_SET_VALUE) as handle:
        winreg.SetValueEx(handle, "Interval", 0, winreg.REG_DWORD,
                          int(interval_minutes) * 60000)
        winreg.SetValueEx(handle, "Shuffle", 0, winreg.REG_DWORD, 0)


def install(config, runner=None, registry_fn=None, xml_path=None) -> int:
    """Register the LW-Wallpaper scheduled task from a reviewable XML file."""
    interval = int(config.get("interval_minutes")
                   or DEFAULT_CONFIG["interval_minutes"])
    xml_path = Path(xml_path) if xml_path else ROOT / "ops" / "runtime" / "lw_wallpaper_task.xml"
    try:
        xml_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = xml_path.with_name(xml_path.name + ".tmp")
        # UTF-16 with a BOM: schtasks /XML rejects other encodings.
        tmp.write_text(task_xml(interval), encoding="utf-16")
        tmp.replace(xml_path)
    except OSError as exc:
        _log(f"task xml write failed ({xml_path}): {type(exc).__name__}: {exc}")
        print("install: could not write the task definition (see logs)", file=sys.stderr)
        return 1

    proc = _schtasks(["/Create", "/TN", TASK_NAME, "/XML", str(xml_path), "/F"],
                     runner=runner)
    if getattr(proc, "returncode", 1) != 0:
        _log(f"schtasks /Create failed rc={getattr(proc, 'returncode', '?')} "
             f"stdout={getattr(proc, 'stdout', '')!r} stderr={getattr(proc, 'stderr', '')!r}")
        print(f"install: could not register {TASK_NAME} (see logs)", file=sys.stderr)
        return 1

    apply_registry = registry_fn or _apply_slideshow_registry
    try:
        apply_registry(interval)
    except OSError as exc:
        # The task is registered and will run; the registry tidy-up is best effort.
        _log(f"slideshow registry tidy-up failed: {type(exc).__name__}: {exc}")
    print(f"install: registered {TASK_NAME} - every {interval} min, starting now "
          f"and again at every logon ({xml_path})")
    return 0


def uninstall(runner=None) -> int:
    """Remove the LW-Wallpaper scheduled task."""
    proc = _schtasks(["/Delete", "/TN", TASK_NAME, "/F"], runner=runner)
    if getattr(proc, "returncode", 1) != 0:
        _log(f"schtasks /Delete failed rc={getattr(proc, 'returncode', '?')} "
             f"stdout={getattr(proc, 'stdout', '')!r} stderr={getattr(proc, 'stderr', '')!r}")
        print(f"uninstall: could not remove {TASK_NAME} (see logs)", file=sys.stderr)
        return 1
    print(f"uninstall: removed {TASK_NAME}")
    return 0


# ----------------------------------------------------------------------- cli

def _add_config_arg(parser, default) -> None:
    parser.add_argument("--config", default=default,
                        help="path to lw_wallpaper_config.json")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="lw_wallpaper_rotate",
        description="wallpaper deck rotator - every image once before any repeat",
    )
    _add_config_arg(parser, str(CONFIG_PATH))
    sub = parser.add_subparsers(dest="cmd", required=True)
    tick_p = sub.add_parser("tick", help="advance one image")
    tick_p.add_argument("--dry-run", action="store_true",
                        help="report the pick and write nothing")
    status_p = sub.add_parser("status", help="cycle, position, remaining, next few")
    reshuffle_p = sub.add_parser("reshuffle", help="force a new cycle now")
    install_p = sub.add_parser("install", help=f"register the {TASK_NAME} scheduled task")
    uninstall_p = sub.add_parser("uninstall", help=f"remove the {TASK_NAME} scheduled task")
    approve_p = sub.add_parser("approve-current", help="operator: approve the shown picture")
    reject_p = sub.add_parser("reject-current", help="operator: reject the shown picture")
    for subcommand in (approve_p, reject_p):
        subcommand.add_argument("--notify", action="store_true",
                                help="message box when the click did not work (the shortcuts pass it)")
    shortcuts_p = sub.add_parser("install-shortcuts", help="write the two desktop shortcuts")
    next_p = sub.add_parser("next", help="menu: the next wallpaper, no decision")
    prev_p = sub.add_parser("previous", help="menu: one step back through what was shown")
    for subcommand in (next_p, prev_p):
        subcommand.add_argument("--notify", action="store_true",
                                help="message box when it did not work")
    undo_p = sub.add_parser("undo", help="put the newest desktop decision back exactly")
    undo_p.add_argument("which", help="a slug, or 'last'")
    menu_p = sub.add_parser("install-menu",
                            help="desktop right-click Approve / Reject / Previous / Next")
    menu_mode = menu_p.add_mutually_exclusive_group()
    menu_mode.add_argument("--check", action="store_true")
    menu_mode.add_argument("--uninstall", action="store_true")
    review_p = sub.add_parser("review-mode",
                              help="show only one stage's pictures waiting for a decision")
    review_p.add_argument("action", choices=("on", "off", "toggle", "next-stage", "status"))
    review_p.add_argument("--stage", choices=REVIEW_STAGES,
                          help="the one stage to review (on / toggle); default: the last one")
    review_p.add_argument("--notify", action="store_true",
                          help="message box with the new state (the menu passes it)")
    # SUPPRESS on the subcommand copies so a --config given BEFORE the
    # subcommand is not overwritten by the subparser's own default.
    for subcommand in (tick_p, status_p, reshuffle_p, install_p, uninstall_p,
                       approve_p, reject_p, shortcuts_p, next_p, prev_p, menu_p, undo_p,
                       review_p):
        _add_config_arg(subcommand, argparse.SUPPRESS)
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    if args.cmd == "tick":
        started = lw_runlog.utc_now()
        code, pick = tick(cfg, dry_run=args.dry_run)
        if pick is None:
            print("tick: no images to show" if code == 0
                  else "tick: no image was set (see logs)")
        else:
            print(f"tick: {'would set' if args.dry_run else 'set'} {pick}")
        if not args.dry_run:
            # ingest P0-4: the status this run records, read by lw_job_health.
            if code != 0:
                lw_runlog.record(TASK_NAME, started, "failed", "no image was set")
            elif pick is None:
                lw_runlog.record(TASK_NAME, started, "partial", "no images to show")
            else:
                lw_runlog.record(TASK_NAME, started, "ok", "")
        return code
    if args.cmd == "status":
        for line in status(cfg):
            print(line)
        return 0
    if args.cmd == "reshuffle":
        return reshuffle(cfg)
    if args.cmd == "install":
        return install(cfg)
    if args.cmd in ("approve-current", "reject-current"):
        code, message = decide_current(cfg, args.cmd.partition("-")[0])
        print(f"{args.cmd}: {message}")
        if args.notify and code != 0:
            _notify(message)
        return code
    if args.cmd == "install-shortcuts":
        return install_shortcuts()
    if args.cmd in ("next", "previous"):
        code, message = navigate(cfg, 1 if args.cmd == "next" else -1)
        if code == 0 and review_mode_on(cfg):
            refresh_review_label(cfg)
        if message:
            print(f"{args.cmd}: {message}")
        if args.notify and code != 0:
            _notify(message)
        return code
    if args.cmd == "review-mode":
        if args.action != "status":
            if args.action == "next-stage":
                code, _ = review_next_stage(cfg)
            else:
                on = {"on": True, "off": False,
                      "toggle": not review_mode_on(cfg)}[args.action]
                code = set_review_mode(cfg, on, stage=args.stage)
            if code != 0:
                print("review-mode: the rotation is busy - try again")
                return 2
            # Show the stage (or the black screen, or the deck) at once.
            tick(cfg)
            refresh_review_label(cfg)
        line = review_status_line(cfg)
        print(line)
        if args.notify:
            _notify(line)
        return 0
    if args.cmd == "undo":
        code, message = undo(cfg, args.which)
        print(message)
        return code
    if args.cmd == "install-menu":
        return install_menu("check" if args.check else
                            "uninstall" if args.uninstall else "install",
                            review_text=review_label_for(cfg))
    return uninstall()


if __name__ == "__main__":
    sys.exit(main())
