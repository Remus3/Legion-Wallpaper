---
description: Generate a grounded, on-command repo insights report for Legion Wallpaper - the actualized variant of /insights that reads git + LEDGER + ORCHESTRATION_PLAN + ROADMAP (never transcript inference, so it cannot re-pitch already-shipped work). Use when the operator asks for "repo insights", a "Legion work report", or a periodic activity report.
---

> **SUBAGENT-FIRST.** The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it (`CLAUDE.md` FLEET-COMMON banner).
> - Act on the request as given. Do not stop to confirm intent: state the assumption and go on; a real fork goes to an adjudicator and its call is recorded (FLEET-COMMON item 1).
> - Check the plan against ground truth (cited file:line, git, live state) before building on it.
> - Split the work across more sub-agents only when it has independent parts on disjoint files. Each builder then works in its own worktree and one agent merges.
> - Before a merge or a "done" claim on code, the read-only `verifier` agent re-checks it.

The operator wants a personalized, GROUNDED insights report for the work done on
Legion - structured like the Claude Code /insights HTML report, but every figure
traced to a real repo source instead of chat-transcript inference. The whole point:
/insights has historically suggested already-shipped work because it never reads
the codebase; this report does.

This is a Tier-0/1 tooling pass. It makes NO engine/schema changes, does NOT bump
any product VERSION, does NOT restart any LW service, and does NOT touch `data/`.

## Contract

1. Run the generator with the canonical interpreter (NOT the `py` launcher):

   ```
   python tools\repo_insights.py --days 30
   ```

   - Pass `--days N` to widen/narrow the window (default 30).
   - Pass `--out <path>` to override the destination.
   - Default output: `%USERPROFILE%\.claude\usage-data\repo-insights-<YYYY-MM-DD>.html`
     plus a sidecar `.json` facts blob.

2. The script is fully self-contained and prints `report:` / `facts:` / `window:`
   lines. It reads, in order of authority:
   - git history in the date window (commit/type/area histograms, churn, active days)
   - `docs/LEDGER.md` (items closed in window + recurring-friction phrase counts)
   - `docs/ORCHESTRATION_PLAN.md` (DONE/CLOSED/OPEN status + the EXCLUDED gated work
     that becomes the real "On the Horizon" - not invented suggestions)
   - `ROADMAP.md` (open-item fallback for the horizon)

3. Report the output path to the operator as a `file://` link they can open in Chrome.
   Quote the printed `window:` summary line (commit count + ledger-item count) so the
   operator sees the scope at a glance. Open it in a browser and look at it if the layout
   changed since the last report.

4. OPTIONAL enrichment (only if the operator asks for narrative): read the sidecar
   `.json` facts and add a short grounded synthesis paragraph in chat - but never
   invent a suggestion the facts do not support, and never claim work is needed that
   the LEDGER/ORCHESTRATION_PLAN already shows DONE (check the premise first).

## Molding the look later

The report layout is data-driven in `tools/repo_insights.py`:
- Re-skin: edit the `CSS` constant + `PALETTE` colors in `render_html()`.
- Add/remove a section: each section is a marked `# SECTION:` block in `render_html()`;
  new sections only need a new key in the facts dict + a builder call.
- Change what counts as friction: edit `_FRICTION_PATTERNS` (real grep-able ledger phrases).
- Change area names: edit the `_AREA` dir->label map.

Keep it ASCII-only (repo hard rule) and LF-normalized on save.
