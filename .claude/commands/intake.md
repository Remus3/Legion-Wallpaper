---
description: Stage 0 intake - scan images/0.Originals for new files (stability gate), run lw_pipeline intake per image (dry-run first, then execute), kick off the source-recovery waterfall (Tier 0 local pHash, Tier 1 DeviantArt token decode + gallery-dl, Tier 2 SauceNAO, else manual queue), and record provenance in each image manifest. Use when new wallpaper sources have been dropped and the operator says "intake" or "start intake".
---

> **SUBAGENT-FIRST (standing protocol).**
> 1. **Spec first:** a Plan/design subagent emits the batch plan (which files, which slugs, which recovery tier per file) BEFORE any mutation; verify it vs ground truth (`tools/lw_pipeline.py status`, `ops/runtime/pipeline_state.json`, a directory listing of `images\0.Originals`) - never scaffold on assumptions.
> 2. **Start:** re-probe the live pipeline state, then act on the request as given. Do not stop to confirm intent; state the assumption. Only image approval waits for the operator.
> 3. **Workers:** for a large batch, per-image or per-tier worker subagents on disjoint slugs with one merger; a small batch needs none. A read-only `verifier` subagent gate before any "done" claim.
> 4. **Kit v10 (MAIN 0839):** no inline exception. The main session dispatches this whole skill to ONE sub-agent and relays only its final line; the kit hook `ops/fleet_kit/fleet_subagent_first.py` enforces it. See `CLAUDE.md` FLEET-COMMON banner.

Contract references: `docs/research/PIPELINE_STATE_MACHINE.md` (T1 INTAKE, slugging 2.5, eligibility gate FM-07), `docs/research/SOURCE_RECOVERY.md` (recovery tiers). All mutations go through `tools/lw_pipeline.py` (single-writer rule) - this command NEVER renames, copies, or deletes pipeline files by hand.

### 0. Preflight (mandatory, before touching any image)

1. Run: `python tools/lw_pipeline.py status`
   - If `tools/lw_pipeline.py` is missing or errors, STOP and report - the CLI is the only sanctioned writer.
2. Read the tail (last ~20 lines) of `PIPELINE_LOG.md` at the project root for recent transitions, failures, and half-done intakes. Missing log = fresh pipeline; note it and continue.
3. Run `... lw_pipeline.py scan` and check `ops/runtime/pipeline_state.json` for anomalies (STALE_LOCK, half-done T1 recovery states). Resolve or report anomalies BEFORE new intakes.
4. Tooling readiness. If a tool below is missing, install it now by the `docs/RESTORATION_PLAN.md` checklist and go on; degrade to the next tier only when the install fails:
   - `imagehash` importable on Python 3.14 (Tier 0 pHash). Without it -> skip Tier 0, note it.
   - `gallery-dl --version` succeeds (Tier 1 fetch). Without it -> Tier 1 resolves URLs only, no fetch.
   - `API-Key-SauceNAO.txt` present at project root (Tier 2). A key is the operator's to supply: without it -> Tier 2 disabled, use the manual queue.

### 1. Scan 0.Originals with the stability gate (FM-07)

- List `images\0.Originals` (files only, no subfolders expected).
- Exclude ineligible files and report each with a reason: partial extensions (`.crdownload`, `.part`, `.tmp`, `.download`), open write handles, size changed between two probes ~2s apart, or mtime younger than 10s (browser may still be writing).
- Zero eligible files -> skip to section 4 with `new=0`.

### 2. Intake each eligible file (dry-run first)

Per image, in order:

1. `... lw_pipeline.py intake <file> --dry-run` - show the exact op plan (slug chosen per grammar 2.5, backup copy to `images\9.Image Backup\<slug>\` with verbatim name, scratch copy to `images\1.First Pass Scratch\<slug>\<slug>_firstinitial.<ext>`, delete from 0.Originals last).
2. Sanity-check the plan: slug is a lowercase hyphen ID (underscore is reserved for phase tokens), no collision surprises, duplicate re-intake of a hash-equal file is refused. Every executed refusal is appended with its reason to `ops/runtime/intake_refusals.jsonl`.
3. Execute: `... lw_pipeline.py intake <file>`. On failure, the file stays in 0.Originals (T1 recovery is idempotent) - report and continue with the next file.

`--all` batch mode is acceptable once the per-file dry-run plans have been reviewed.

### 3. Source-recovery waterfall kickoff (per intaken image)

`tools/lw_recover.py` holds the tiers: `scan --root <dir>` lists slugs with a DeviantArt token, `token` decodes one, `tier0 --target <file> --corpus <dir>` runs the local match; the fetch is its `gallery_dl_fetch()`.

Goal: find the best full-resolution original BEFORE first-pass upscaling. Work the tiers cheapest-first; stop at the first confident hit; record the outcome either way.

- **Tier 0 - local pHash match (free, offline):** compute 64-bit pHash + dHash of `<slug>_firstinitial` and compare against `images\reference_pictures` (the non-pipeline reference corpus). Accept Hamming <= 8 on both hashes; 9-14 = open both images side by side and decide, recording the reason; > 14 = no match. A hit means a known better/cleaner source already exists locally.
- **Tier 1 - DeviantArt token decode (deterministic, no search quota):** if the original filename carries a DeviantArt token (`<title>_by_<artist>_<token>-fullview.jpg` or `<token>-<uuid>.jpg` shapes), strip the leading `d`, base36-decode the rest, and resolve `https://www.deviantart.com/deviation/<id>`. If gallery-dl is installed, fetch the fullview/original into a staging temp dir (NOT into pipeline folders directly; re-enter via 0.Originals + intake, or record for the first-pass best-source step). Mind the 2026 download clamp: reserve `"original": true` pulls for images that truly need them.
- **Tier 2 - SauceNAO (quota-bound queue, key required):** POST the image with `output_type=2&db=999`. Free tier is ~4 searches/30s and ~100/day - this is an overnight QUEUE, never a loop. Accept similarity >= 85; 60-85 = compare the pair and decide, recording the reason; < 60 = discard.
- **Else - manual queue:** append the slug + reason to the needs-attention list (manifest note) and search Lens / Yandex with a browser tool, a few at a time. Only a slug that search cannot settle stays in the queue.

Any helper script authored here that spawns subprocesses MUST pass `creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)` (Legion focus-steal rule) and NEVER writes into pipeline stage folders by hand.

### 4. Record provenance

For every image: record in its `manifest.json` (via the lw_pipeline manifest path, tmp+replace) the recovery tier attempted, `source_url` (or null), match similarity/Hamming distance, and fetch outcome. Provenance is the substrate for the shareable per-image chain - no silent recoveries.

### 5. Log/state update + banner

1. Confirm `PIPELINE_LOG.md` gained one pipe-delimited INTAKE line per image (format per PIPELINE_STATE_MACHINE.md section 4.1) and `ops/runtime/pipeline_state.json` was rewritten atomically (re-run `... lw_pipeline.py scan` if in doubt).
2. Print the closing banner (one ASCII line):

```
LW INTAKE | new=<n> intaken=<k> skipped=<s> | src: t0=<a> t1=<b> t2=<c> manual=<d> | anomalies=<x> | next: /first-pass
```

## Failure catalogue

Every rule above traces to a real failure. Each row cites the LEDGER item that recorded it; `drift_guard` checks this table exists and that every cited item is real (`tools/lw_failure_catalogue.py`). Add a row when a new failure teaches a rule.

| Symptom | Cause | How it was caught | Fix | LEDGER |
|---|---|---|---|---|
| Tier 1 liveness checks started returning 404. | DeviantArt oEmbed stopped accepting the /deviation/<id> redirect form. | A live failure during the campaign run on 170 targets. | parse_artist() builds the canonical artist URL; the fetch stays on gallery-dl. | LEDGER 8 |
| A live deviation read as dead. | _ARTIST_RE assumes no underscore in a username, and the token-uuid shape has no artist at all. | Compared against a gallery-dl fetch of the same file seconds later. | Filed: treat a non-200 oEmbed as inconclusive and let the fetch decide. | LEDGER 59 |
| Memory said quota-free recovery "buys little". | A rule of thumb that had never been measured. | 8 of 20 gained pixels, one 1159x689 to 1920x1142. | Memory corrected; recovery now runs inline at every intake. | LEDGER 59 |
| Wiki HD counts and one champion's absence were wrong. | ailimit=500 is a cap, not a count, and Velkoz needs the title spelled Vel'Koz. | A third probe round run to kill both claims. | Follow aicontinue; earlier numbers are reported as lower bounds. | LEDGER 72 |
| A re-downloaded twin passed intake. | unique_slug compared bytes against only one colliding candidate. | Matching pHash and dHash at Hamming 0 on academy-ahri. | Near-dup gate against all backups through lw_recover.consensus_match. | LEDGER 142 |
| An original=true fetch returned the same watermarked file. | Artists disabled downloads; gallery-dl -j reports is_downloadable false. | A control fetch was byte-identical by sha256. | Check is_downloadable first; that route is recorded as do-not-retry. | LEDGER 143 |
| 8 of 23 intaken slugs were lost to the DA preview watermark. | The quota-free intermediary route serves watermarked previews. | Cropped detector boxes showed the same credit band across artists. | Operator dropped all 8; weigh that loss rate before the next intake. | LEDGER 143 |
| gallery_dl_fetch reported fetched when nothing had landed. | Status came from returncode alone, and gallery-dl exits 0 when it writes nothing. | Checking the tool's claim against the disk. | A recursive file count under dest_dir; zero files reports fetch_empty. | LEDGER 204 |
| Recovery evidence never reached the shareable manifest. | Tier and fetch outcome lived only in the gitignored matches.json. | Reading the per-image chain while verifying the intake. | Passed through lw_pipeline annotate; the 17 existing manifests were backfilled. | LEDGER 204 |
