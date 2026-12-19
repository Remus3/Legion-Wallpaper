"""Suite-wide guards. Loaded before any test module imports.

YOLO_AUTOINSTALL: ultralytics monkey-patches `PIL.Image.open` globally at
import time (site-packages/ultralytics/utils/patches.py) and, on ANY exception
from it, assumes the file is HEIF and calls `check_requirements("pi-heif")`.
With ultralytics' default AUTOINSTALL=True that shells out to

    uv pip install --python <this venv> pi-heif
        --index-strategy=unsafe-best-match --break-system-packages

which resolves a DIFFERENT Pillow and replaces the one in the venv. Measured on
Legion 2026-08-11: a full-suite run under C:\\Tools\\lw-clean\\venv deleted 91
of Pillow's 103 files mid-run. Only the `.pyd` extensions survived, because the
running pytest process had them locked - which is why the wreckage looked like a
"half-deleted" install rather than an uninstall.

Two consequences, both fixed by pinning the env var off here:
  1. The suite silently MUTATED a shared toolchain venv over the network.
  2. `test_lw_wiki_swap_oneoff.py::test_verify_refuses_undecodable_bytes`
     failed only when an ultralytics-importing test ran earlier in the same
     process - the patch swallowed its deliberately-undecodable bytes and went
     looking for a codec instead of raising. That is test pollution, not a flake.

Set before any import of ultralytics so the module-level `env_bool` read sees it.

PYTEST_DEBUG_TEMPROOT: every repo on this account shared ONE tmp_path root,
`<TEMP>/pytest-of-<user>`, so a sibling's run or a temp sweep aimed at that name
could remove a dir an LW test was still using (2026-10-03: one WinError 2 inside
the child pytest of test_empty_parametrize_is_red.py, green 3 of 3 alone). LW now
gets its own root, `<TEMP>/pytest-legion-wallpaper`, named `pytest-*` so sweeps
that already spare pytest trees still recognise it. pytest reads the variable
lazily at first tmp_path use, so conftest import is early enough. setdefault, so
an explicit value (CI, a debugging run) still wins. Pinned by
tests/test_pytest_temproot_is_per_tree.py.
"""
import os
import tempfile
from pathlib import Path

os.environ.setdefault("YOLO_AUTOINSTALL", "false")
# BLAS / OpenMP pools capped to one thread per test process (MAIN suite-speed
# ORDER 2026-10-25): with 16 logical CPUs the default pools commit ~0.5-1 GB per
# xdist worker and oversubscribe the box. Must run before any module imports
# the array stack. Pinned by tests/test_suite_thread_caps.py.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

# FLEET-KIT v14 (MAIN 0930 step 3.4): fleet_lanes.worktree_path() reads the user
# variable FLEET_SIDECAR_ROOT (process env first; an EMPTY value turns it off).
# Pin it off so lane tests never depend on the machine's value
# (tests/test_loop_lanes.py::test_the_suite_pins_the_sidecar_root_off).
os.environ["FLEET_SIDECAR_ROOT"] = ""

if not os.environ.get("PYTEST_DEBUG_TEMPROOT"):
    _temproot = Path(tempfile.gettempdir()) / "pytest-legion-wallpaper"
    _temproot.mkdir(exist_ok=True)          # pytest mkdirs only the child
    os.environ["PYTEST_DEBUG_TEMPROOT"] = str(_temproot)

try:                                        # PIL is absent on some lanes
    from PIL import Image as _PILImage
    _PRISTINE_IMAGE_OPEN = _PILImage.open
except Exception:                           # noqa: BLE001 - guard only
    _PILImage = None
    _PRISTINE_IMAGE_OPEN = None

import pytest

# FLEET-KIT v12 test guard (MAIN 2031 step 6; FLEET-COMMON 16d): the session
# FAILS when a test changed live tree state (ops/loop/control, the sync inbox
# and outbox), and every env var LW reads to locate a runtime root
# (lw_race_guards.ENV_ROOTS) points at tmp_path for every test. LW adds one
# ignore glob to the kit's: headless_budget.json(.lock) is rewritten by a LIVE
# headless spawn (the PT5M responder) on its own schedule; a test writing it
# is already caught at the kit writer by _the_live_fleet_files_are_never_written.
# Kit v14 adds it to IGNORE itself; extra_ignore ADDS (v14 step 3.3), harmless.
# inbox_pending_orders.json is in the kit's own IGNORE since v30 (the local
# extra_ignore for it was dropped at v30 adoption, MAIN kit v30 section 6).
import sys as _sys  # noqa: E402

_ROOT = Path(__file__).resolve().parents[1]
for _p in (_ROOT / "ops" / "fleet_kit", _ROOT / "tools"):
    if str(_p) not in _sys.path:
        _sys.path.insert(0, str(_p))
import fleet_test_guard  # noqa: E402
import lw_race_guards  # noqa: E402

fleet_test_guard.install(
    globals(), root=_ROOT, env_roots=lw_race_guards.ENV_ROOTS,
    # HERMETIC-RQ: review_queue.md is rewritten by operator-run tools
    # (lw_presort, lw_review_queue) on their own schedule; a mid-suite rewrite
    # failed every xdist worker's session teardown. Guarded at the writer in
    # _lw_live_state_redirect instead (tests/test_hermetic_review_queue.py).
    extra_ignore=("ops/loop/control/headless_budget.json*",
                  "ops/loop/control/review_queue.md",
                  "ops/loop/control/review_queue/*"))


@pytest.fixture(autouse=True)
def _unpatch_pil_image_open():
    """Undo ultralytics' process-wide `PIL.Image.open` patch for every test.

    Killing the autoinstall (above) stops the venv damage but NOT the pollution:
    ultralytics still replaces `Image.open` with a wrapper that swallows the
    first exception and goes looking for a HEIF codec. Once any test imports
    ultralytics, every later test in that process inherits the wrapper - which
    is why `test_verify_refuses_undecodable_bytes` passes alone and fails in a
    full run. Restoring the pristine callable before each test makes the suite
    order-independent again.

    Captured at conftest import, i.e. before ultralytics can patch it.
    """
    if _PILImage is not None and _PRISTINE_IMAGE_OPEN is not None:
        _PILImage.open = _PRISTINE_IMAGE_OPEN
    yield


# RRF-2.6 (MAIN REPO-REVIEW 2.6): ONE autouse fixture for every LW live-state
# redirect, where there were five, each pulling tmp_path for one redirect. Pinned
# by tests/test_conftest_one_redirect.py. The env redirects duplicate the kit's
# _fleet_runtime_roots on purpose: they still hold when FLEET_TEST_GUARD=off.
_LW_ENV_REDIRECTS = (
    # Operator-task engine (tools/lw_ops_tasks.py): the responder runs
    # verify_pending() on every --once tick; never the live operator log.
    ("LW_OPS_TASKS_ROOT", "operator_tasks"),
    # tools/lw_runlog.py (ingest P0-4): responder / CI watchdog / wallpaper tick
    # run records; never the live ops/runtime/runlog/ lw_job_health.py judges.
    ("LW_RUNLOG_ROOT", "runlog"),
    # Kit v6 governor (spawn(governor=...)): never a real machine-wide slot under
    # %ProgramData%/lw-loop/slots (lw_headless_env.governor_root()).
    ("LW_GOVERNOR_ROOT", "governor/slots"),
    # AHK bridge send journal (ops/loop/executor.py, ingest P1-6); live one is
    # ops/runtime/bridge/sends.jsonl.
    ("LW_BRIDGE_JOURNAL", "bridge/sends.jsonl"),
)


@pytest.fixture(scope="session")
def tracked_corpus():
    """RRF-2.10: the tracked corpus (git ls-files + file bytes), once per process."""
    import tracked_corpus as corpus
    return corpus


@pytest.fixture(autouse=True)
def _lw_live_state_redirect(request, monkeypatch):
    """Point every LW live-state writer at this test's tmp_path.

    Env seams (read at call time) for the operator-task log, run logs, governor
    slots and bridge journal; and the fleet kit's files (status, budget, usage)
    via lw_headless_env.FLEET_ROOT, guarded at the kit's writer. Suite-wide
    because every headless path - responder, CI watchdog, loop executor, oracle,
    the `exec` / `spawn` CLI - goes through MAIN's kit (kit v3), which writes
    `ops/loop/control/inbox_status.json`, `headless_budget.json` and
    `headless_usage.jsonl` under FLEET_ROOT. The widget reads the status file
    live and the budget gates real runs, so one forgotten redirect would show the
    operator a test's fake state as LW's, or spend LW's real budget. The adapter
    is imported HERE so it is always loaded, and so always redirected, before an
    arm runs. Guarded at the kit's writer, never by mtime: the armed lanes
    rewrite these files on their own schedule.
    """
    import sys
    tools = str(Path(__file__).resolve().parents[1] / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import lw_headless_env as he

    tmp = request.getfixturevalue("tmp_path")
    for var, sub in _LW_ENV_REDIRECTS:
        monkeypatch.setenv(var, str(tmp / sub))
    real = (Path(he.ROOT) / "ops" / "loop" / "control").resolve()
    monkeypatch.setattr(he, "FLEET_ROOT", tmp / "fleet_root")
    # LOG-LEAK: log_refusal's default daily log. The env seam
    # (LW_LOG_DIR, a declared runtime root) already points here; this
    # covers FLEET_TEST_GUARD=off, where the kit guard sets no env roots.
    monkeypatch.setattr(he, "LOG_DIR", tmp / "logs")
    kit = he.kit
    original = kit._atomic_write
    hits: list[str] = []

    def _guarded(path, text, *args, **kw):
        # progress/ too (kit v7 write_progress, item-13 checklists). Extra
        # arguments pass through (kit v13 added verify= for write_progress).
        if Path(path).resolve().parent in (real, real / "progress"):
            hits.append(str(path))
            raise RuntimeError("test arm wrote a live fleet-kit file")
        return original(path, text, *args, **kw)

    monkeypatch.setattr(kit, "_atomic_write", _guarded)

    # HERMETIC-RQ: the review page's default path goes to tmp, and any write
    # onto the live review_queue.md (or its .tmp sibling) is refused at the
    # writer, because the session guard ignores that file (extra_ignore above).
    import lw_review_queue as rq
    monkeypatch.setattr(rq, "OUT", tmp / "control" / "review_queue.md")
    presort = sys.modules.get("lw_presort")
    if presort is not None:
        monkeypatch.setattr(presort, "REVIEW_MD", rq.OUT)

    def _refuse_live_rq(name, original_fn):
        def _w(self, *args, **kw):
            target = args[0] if name == "replace" else self
            p = Path(target)
            if p.name.startswith("review_queue.md") and p.resolve().parent == real:
                raise RuntimeError(f"test arm wrote the live review_queue.md: {p}")
            return original_fn(self, *args, **kw)
        return _w

    for _name in ("write_text", "write_bytes", "replace"):
        monkeypatch.setattr(Path, _name, _refuse_live_rq(_name, getattr(Path, _name)))
    yield
    assert hits == [], f"an arm wrote a live fleet-kit file: {hits}"
