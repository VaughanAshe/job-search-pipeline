"""Build a clickable HTML 'launcher' of today's matched roles from the latest
scored file, so the candidate can open one page and click each job through to apply.
This is the review surface: UK (London/Scotland) + Europe, salary-sorted, new
roles only (per the seen-store). Writes today_jobs.html in the Jobs folder.

Usage:  python make_launcher.py
"""
import os
import glob
import json
import html
from datetime import datetime

import job_scorer
import seen_store

ROOT = os.environ.get("CAEL_JOBS_DIR") or os.path.dirname(os.path.abspath(__file__))
SCORED_DIR = job_scorer.SCORED_DIR
OUT = os.path.join(ROOT, "today_jobs.html")

_SCOT = ["scotland", "edinburgh", "glasgow", "aberdeen", "dundee", "stirling",
         "inverness", "fife", "livingston"]


def is_uk(j):
    return "united kingdom" in (j.get("location", "") or "").lower()


def is_uk_ok(j):
    loc = (j.get("location", "") or "").lower()
    return "london" in loc or any(s in loc for s in _SCOT)


def latest_scored():
    files = sorted(glob.glob(os.path.join(SCORED_DIR, "scored_*.json")), key=os.path.getmtime)
    if not files:
        raise FileNotFoundError("No scored file found. Run the pipeline first.")
    return json.load(open(files[-1], encoding="utf-8"))


def card(j):
    t = html.escape(j.get("title", "N/A"))
    c = html.escape(j.get("company", "N/A"))
    loc = html.escape(j.get("location", ""))
    sal = html.escape(j.get("salary", "Not listed"))
    url = html.escape(j.get("url", ""))
    sc = j.get("score", 0)
    desc = html.escape((j.get("description", "") or "")[:240]).strip()
    notes = html.escape(", ".join(j.get("fit_notes") or []))
    notes_html = f'<div class="notes">{notes}</div>' if notes else ''
    return (f'<div class="card"><a href="{url}" target="_blank" rel="noopener">'
            f'<b>{t}</b></a> &nbsp;|&nbsp; {c}'
            f'<div class="meta">{loc} &middot; {sal} &middot; score {sc:.2f}</div>'
            f'{notes_html}'
            f'<div class="desc">{desc}&hellip;</div></div>')


def main():
    jobs = latest_scored()
    enriched = [j for j in jobs if j.get("enriched")]
    pool = [j for j in enriched if job_scorer.passes_floor(j) and not j.get("misfit")]
    seen = seen_store.load()

    def fresh(lst):
        return [j for j in lst if not seen_store.is_seen(seen, j.get("url", ""))]

    uk = job_scorer.sort_by_salary(fresh([j for j in pool if is_uk_ok(j)]))[:10]
    eu = job_scorer.sort_by_salary(fresh([j for j in pool if not is_uk(j)]))[:10]

    # Today's date stamp drives a permanent, dated archive copy of this listing
    # page, so each day's listings are never lost when today_jobs.html is
    # overwritten on the next run.
    date_stamp = datetime.now().strftime("%Y%m%d")
    day_dir = os.path.join(ROOT, "applications", date_stamp)

    today = datetime.now().strftime("%a %d %b %Y")
    parts = [f"<h1>Jobs to apply &mdash; {today}</h1>",
             "<p>Click a title to open the posting in a new tab, then apply. "
             "New roles only (already-seen ones are filtered out).</p>",
             f"<h2>UK (London / Scotland) &mdash; {len(uk)}</h2>"]
    parts += ([card(j) for j in uk] or ["<p>(none new today)</p>"])
    parts.append(f"<h2>Europe &mdash; {len(eu)}</h2>")
    parts += ([card(j) for j in eu] or ["<p>(none new today)</p>"])

    style = ("<style>body{font-family:'Segoe UI',Arial,sans-serif;max-width:840px;"
             "margin:24px auto;padding:0 16px;color:#222;line-height:1.4}"
             ".card{border:1px solid #e0e0e0;border-radius:8px;padding:12px 14px;margin:10px 0}"
             "a{color:#1a56db;text-decoration:none;font-size:16px}a:hover{text-decoration:underline}"
             ".meta{color:#666;font-size:13px;margin:4px 0}.notes{color:#0a7a3f;font-size:12px;margin:2px 0}.desc{color:#444;font-size:13px}"
             "h1{font-size:22px}h2{margin-top:26px;border-bottom:2px solid #1F3864;padding-bottom:4px;font-size:17px}</style>")
    doc = (f"<!doctype html><html><head><meta charset='utf-8'>"
           f"<title>Jobs {today}</title>{style}</head><body>{''.join(parts)}</body></html>")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"wrote {OUT}  |  UK: {len(uk)}  EU: {len(eu)}")

    # Also keep a permanent, dated copy of today's listings so the daily view is
    # never lost when today_jobs.html is overwritten on the next run.
    os.makedirs(day_dir, exist_ok=True)
    archive = os.path.join(day_dir, f"jobs_{date_stamp}.html")
    with open(archive, "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"archived {archive}")


if __name__ == "__main__":
    main()
