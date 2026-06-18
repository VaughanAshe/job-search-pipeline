"""Daily job pipeline: scrape LinkedIn (UK + EU + CH/NO) -> score & dedupe ->
enrich the top listings with description/salary -> re-score -> send the candidate a
Telegram digest of the best UK and European roles.

Run modes:
    python run_daily.py            # full run, sends Telegram
    python run_daily.py --dry-run  # use latest scored file, print message, no scrape, no send
    python run_daily.py --no-send  # full run but print the message instead of sending
"""
import os
import sys
import glob
import json
import html
import asyncio
from datetime import datetime

import scrape_jobs
import job_scorer
import enrich_jobs
import telegram_notify
import seen_store
import make_launcher

# How many top-scored listings to enrich per region. Done per-region because UK
# is scraped first and dominates the score ties, so a single overall cap would
# only ever enrich UK jobs and leave Europe with no salary data.
UK_ENRICH = 50
EU_ENRICH = 30
UK_SLOTS = 8        # UK is the stronger preference, so more digest slots
EU_SLOTS = 5
SCORED_DIR = job_scorer.SCORED_DIR
DIGEST_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "latest_digest.html")


def deliver(message):
    """Send via Telegram; if that fails (e.g. no credentials yet, Telegram down),
    save the digest to disk so it's never lost. Returns True only if actually sent."""
    try:
        telegram_notify.send_message(message)
        return True
    except Exception as e:
        with open(DIGEST_PATH, "w", encoding="utf-8") as f:
            f.write(message)
        print(f"[WARN] Telegram send failed ({e}). Digest saved to {DIGEST_PATH}.")
        return False


def is_uk(job):
    return "united kingdom" in job.get("location", "").lower()


def is_london(job):
    return "london" in job.get("location", "").lower()


# Scotland is also acceptable for UK roles (the candidate would like
# to move there). Match the region plus the main Scottish cities, since some
# listings name the city without "Scotland".
_SCOTLAND = ["scotland", "edinburgh", "glasgow", "aberdeen", "dundee",
             "stirling", "inverness", "glenrothes", "fife", "livingston"]


def is_scotland(job):
    return any(s in job.get("location", "").lower() for s in _SCOTLAND)


def is_uk_ok(job):
    """UK roles the candidate will consider: London or Scotland only."""
    return is_london(job) or is_scotland(job)


def _fmt(job, idx):
    title = html.escape(job.get("title", "N/A"))
    company = html.escape(job.get("company", "N/A"))
    location = html.escape(job.get("location", "N/A"))
    salary = html.escape(job.get("salary", "Not listed"))
    url = job.get("url", "")
    return (f"{idx}. <a href=\"{url}\">{title}</a> — {company}\n"
            f"   {location} · 💷 {salary} · score {job.get('score', 0):.2f}")


def build_message(jobs, seen=None):
    """Build the digest. `seen` is the seen-store dict; jobs already shown in a
    previous digest are filtered out so each day shows only new roles. Returns
    (message, shown_urls)."""
    seen = seen or {}
    total = len(jobs)
    enriched = [j for j in jobs if j.get("enriched")]
    # Only surface roles we actually inspected, so the salary downgrade shapes
    # the shortlist. Fall back to all jobs if nothing got enriched.
    pool = enriched if enriched else jobs
    # Drop jobs whose listed salary annualises below the £120k floor.
    pool = [j for j in pool if job_scorer.passes_floor(j) and not j.get("misfit")]

    def fresh(lst):
        return [j for j in lst if not seen_store.is_seen(seen, j.get("url", ""))]

    # UK roles are London or Scotland; Europe is everything outside the UK.
    uk = job_scorer.sort_by_salary(fresh([j for j in pool if is_uk_ok(j)]))[:UK_SLOTS]
    eu = job_scorer.sort_by_salary(fresh([j for j in pool if not is_uk(j)]))[:EU_SLOTS]
    shown_urls = [j["url"] for j in uk + eu]

    today = datetime.now().strftime("%a %d %b %Y")
    lines = [f"<b>🤖 Daily jobs — {today}</b>",
             f"{total} scanned · {len(enriched)} detailed · {len(shown_urls)} new\n"]

    lines.append("<b>🇬🇧 United Kingdom</b>")
    lines += [_fmt(j, i) for i, j in enumerate(uk, 1)] or ["(no new roles today)"]
    lines.append("\n<b>🇪🇺 Europe</b>")
    lines += [_fmt(j, i) for i, j in enumerate(eu, 1)] or ["(no new roles today)"]
    return "\n".join(lines), shown_urls


def _latest_scored_jobs():
    files = sorted(glob.glob(os.path.join(SCORED_DIR, "scored_*.json")), key=os.path.getmtime)
    if not files:
        raise FileNotFoundError("No scored file found. Run the pipeline first.")
    return json.load(open(files[-1], encoding="utf-8"))


async def run(dry_run=False, send=True):
    if dry_run:
        jobs = _latest_scored_jobs()
        print(f"[dry-run] using latest scored file ({len(jobs)} jobs).")
        jobs = job_scorer.score_jobs(jobs=jobs)   # re-apply salary-aware scoring
    else:
        jobs = await scrape_jobs.scrape_linkedin_jobs()
        if not jobs:
            msg = "⚠️ Job scrape returned nothing today (LinkedIn may have blocked the run)."
            deliver(msg) if send else print(msg)
            return
        jobs = job_scorer.score_jobs(jobs=jobs)                 # dedupe + title score
        # Enrich the top of EACH region so both UK and Europe get salary data.
        # These are the same dict objects as in `jobs`, so mutations propagate.
        targets = ([j for j in jobs if is_uk(j)][:UK_ENRICH]
                   + [j for j in jobs if not is_uk(j)][:EU_ENRICH])
        await enrich_jobs.enrich_jobs(targets, max_jobs=len(targets))
        jobs = job_scorer.score_jobs(jobs=jobs)                 # re-score with salary

    seen = seen_store.load()
    message, shown_urls = build_message(jobs, seen=seen)
    # Refresh the PC click-through review page (today_jobs.html) before marking
    # today's URLs as seen, so the launcher shows the same fresh roles.
    try:
        make_launcher.main()
    except Exception as e:
        print(f"[WARN] launcher build failed: {e}")
    if send and not dry_run:
        # Only record jobs as "seen" if the send actually succeeded, so a failed
        # send doesn't silently swallow today's roles.
        if deliver(message):
            seen_store.mark(seen, shown_urls)
            seen_store.save(seen)
    else:
        print("\n===== MESSAGE PREVIEW =====\n")
        print(message)
        print(f"\n[{len(shown_urls)} new roles would be shown; "
              f"{len(seen)} already in seen-store]")
    return message


if __name__ == '__main__':
    dry = "--dry-run" in sys.argv
    send = "--no-send" not in sys.argv
    asyncio.run(run(dry_run=dry, send=send))
