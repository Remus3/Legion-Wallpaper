# Gemini read-only audit - config (Legion Wallpaper)

Status (2026-12-24): kept, not in use. Gemini left the headless loop on 2026-08-02
(ROADMAP `gemini-removal`); the loop's director and auditor are read-only Claude calls.
`LW-GeminiAudit` was never registered and is retired: do not register it. What remains
is a hand-run audit and a rollback path. The 2026-07 planning text (decision table,
cost estimate, AutoHotkey notes) is in this file's git history.

## Division of labor

- **Gemini CLI**: read-only critic. It never edits source and never commits.
- **Claude**: the only writer. It checks every finding against the repo before acting,
  by `docs/GEMINI_REVIEW_CONSUMPTION.md`.

## Run it by hand

`powershell -NoProfile -ExecutionPolicy Bypass -File "<repo>\tools\gemini_audit.ps1"`

This sends the commit range's diff to Google and is billed per token, so check the current
price first. It needs `GEMINI_API_KEY` in User scope; the key is the operator's to supply.

1. Range: the commit in `ops/runtime/gemini_last_audit.txt` (else `HEAD~10`) to `HEAD`.
   No new commits: exit 0.
2. Context: the log, diff stat and diff (cut at 60k characters) plus parts of `ROADMAP.md`
   and `BACKLOG.md`, appended to `tools/gemini_audit_prompt.md` and piped to the CLI on stdin.
3. The CLI runs read-only (`--approval-mode plan --skip-trust`). Model: `LW_GEMINI_MODEL`,
   default `gemini-2.5-flash`; fallback `LW_GEMINI_FALLBACK_MODEL`. Deadline `-MaxWaitSec`, 180 s.
4. The review is written to `docs/EXTERNAL_REVIEW_<YYYY-MM-DD>.md`, the marker moves to
   `HEAD`, and the run is logged in `logs/gemini_audit.log`.

Exit codes: `0` review written, or a harmless skip (no commits, or Gemini returned nothing);
`2` no API key; `3` no git repo at the root.

Before the first run, create `.geminiignore` (it does not exist yet). It must exclude secrets
(`.env*`, `*.pem`, `*.key`, `API-Key-*.txt`), `images/`, `logs/`, `ops/runtime/`,
`moon_sync_inbox/`, `moon_sync_outbox/`, `docs/_archive/` and `docs/EXTERNAL_REVIEW_*.md`.

## Rollback of the loop to Gemini

Set `director_backend` and `auditor_backend` to `gemini` in `ops/loop/config.json`.
`ceiling_usd` then limits the spend. Nothing else was removed.
