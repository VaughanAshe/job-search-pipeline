# Moving the Cael / Jobs tree (e.g. OneDrive -> Google Drive)

The job pipeline and application tooling are **path-portable** as of 2026-06-17.
Every script finds its own data relative to where it sits, so you can move the
whole tree and the code keeps working. Optional override: set the environment
variable `CAEL_JOBS_DIR` to point the scripts at a different `Jobs` folder.

## What is already portable (moves with the tree, no edits)
- `scrape_jobs.py`, `job_scorer.py`, `enrich_jobs.py`, `apply_to_jobs.py` — self-locate `raw/`, `scored/`.
- `apptools/make_application.js` — self-locates `applications/`.
- `run_daily.py`, `seen_store.py`, `telegram_notify.py` — already relative to their own file.
- `run_daily.bat` — uses `%~dp0` (its own folder).
- `telegram_config.json`, `seen_jobs.json` — sit beside the scripts, move with them.

## What needs a touch ON the day you actually move
1. **Scheduled task** `DailyJobDigest` points at the bat's absolute path. Re-register:
   `schtasks /Create /TN DailyJobDigest /TR '"<NEW>\Jobs\run_daily.bat"' /SC DAILY /ST 07:00 /F`
2. **`run_daily.bat`** hardcodes the Python exe path (a system path, not a Cael path).
   Only change if Python itself moves.
3. **CLAUDE.md** startup-mount routine and **context files** reference the old
   `C:\path\to\Cael` location. Update those paths.
4. **Google Drive specifically:** set Drive for desktop to **Mirror** (always keep
   on this device), not Stream, or the local scripts (and Claude) trip over
   cloud-only placeholder files.
5. **Hermes (VPS):** point it at the same Google Drive via its `google-workspace`
   skill (or an rclone mount), so it shares one source of truth with local Claude.

## Sanity check after moving
From the new `Jobs` folder:
`python -c "import job_scorer, scrape_jobs; print(job_scorer.SCORED_DIR)"`
should print the new location.
