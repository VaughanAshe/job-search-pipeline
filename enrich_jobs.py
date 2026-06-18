"""Second pass: visit each job's detail page to pull description, seniority and
salary. LinkedIn rate-limits aggressively (HTTP 429), so this runs slowly with
exponential backoff. Salary is not a structured field for logged-out users, so
we extract it from the description text."""
import os
import sys
import re
import json
import glob
import asyncio
from playwright.async_api import async_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# Portable: resolve from this file's location (override with CAEL_JOBS_DIR).
ROOT = os.environ.get("CAEL_JOBS_DIR") or os.path.dirname(os.path.abspath(__file__))
SCORED_DIR = os.path.join(ROOT, "scored")

# Currency amounts with optional unit: £150,000 / £150k / €1.2m / €1.2bn / £1,250.
_CUR = re.compile(r'([£€$])\s?(\d{1,3}(?:[,.]\d{3})+|\d+(?:\.\d+)?)\s?(k|m|mn|bn|million|billion)?', re.I)

# Plausible salary bands by pay period. Anything outside these is treated as a
# non-salary number (fund size, revenue, version, headcount, etc.) and ignored.
_BANDS = {
    "annual": (15000, 2000000),
    "day":    (150, 5000),
    "hour":   (12, 1000),
    "week":   (400, 20000),
    "month":  (2000, 40000),
}

# A figure only counts as pay if one of these salary words sits next to it.
# This is what separates "£150,000 DOE" (salary) from "€2M raised" (funding).
_HINT = re.compile(
    r'salary|salaries|compensation|remunerat|package|\bOTE\b|per annum|p\.?a\.?\b|'
    r'per year|/year|/yr|day rate|per day|/day|per hour|/hr|/hour|\bDOE\b|paying|'
    r'\bwage|base pay|base salary|take[- ]home|gross pay|pay of|pay:|earn',
    re.I,
)


def _parse_amount(numstr):
    if re.fullmatch(r'\d{1,3}([,.]\d{3})+', numstr):       # grouped thousands
        return float(numstr.replace(',', '').replace('.', ''))
    return float(numstr.replace(',', ''))


def _period(ctx):
    if any(w in ctx for w in ['day', '/day', 'per day', ' pd', 'daily', 'p/d']):
        return "day"
    if any(w in ctx for w in ['hour', '/hr', 'per hour', ' ph', 'p/h']):
        return "hour"
    if any(w in ctx for w in ['week', '/wk', 'per week', 'weekly']):
        return "week"
    if any(w in ctx for w in ['month', '/mo', 'per month', 'monthly', 'pcm', 'p/m']):
        return "month"
    return "annual"


def extract_salary(text):
    """Return (listed, display, value, is_annual, period).

    Only plausible salary figures count. Numbers with a 'bn'/'billion' unit, or
    that fall outside a sane band for their pay period, are ignored so things
    like "€1.2bn fund" never get mistaken for compensation. `period` is one of
    annual/month/week/day/hour (or None when nothing is listed), so the salary
    floor can annualise monthly/rate figures before comparing."""
    if not text:
        return False, "Not listed", None, False, None

    kept = []   # (value, is_annual, display_text, period)
    for m in _CUR.finditer(text):
        unit = (m.group(3) or "").lower()
        if unit in ("bn", "billion"):
            continue                                # market/fund size, not pay
        try:
            v = _parse_amount(m.group(2))
        except Exception:
            continue
        if unit == "k":
            v *= 1000
        elif unit in ("m", "mn", "million"):
            v *= 1_000_000

        # Require a salary word in a window around the figure, else it's almost
        # certainly funding / revenue / market-size, not pay.
        window = text[max(0, m.start() - 65): m.end() + 30]
        if not _HINT.search(window):
            continue
        period = _period(window.lower())
        lo, hi = _BANDS[period]
        if not (lo <= v <= hi):
            continue                                # implausible as a salary
        kept.append((int(v), period == "annual", m.group(0).strip(), period))

    if not kept:
        return False, "Not listed", None, False, None
    annuals = [k for k in kept if k[1]]
    chosen = max(annuals, key=lambda k: k[0]) if annuals else max(kept, key=lambda k: k[0])
    disp = " / ".join(dict.fromkeys(k[2] for k in kept[:2]))
    return True, disp, chosen[0], chosen[1], chosen[3]


async def _fetch_detail(page, url):
    """Fetch one listing with backoff on 429. Returns (desc, seniority) or (None, None)."""
    for attempt, backoff in enumerate([0, 15, 30, 60]):
        if backoff:
            print(f"    429'd, backing off {backoff}s...")
            await asyncio.sleep(backoff)
        try:
            resp = await page.goto(url, wait_until="domcontentloaded")
            await asyncio.sleep(1.0)
            status = resp.status if resp else 0
            if status == 429:
                continue
            desc_el = await page.query_selector(".description__text, .show-more-less-html__markup")
            desc = (await desc_el.inner_text()).strip() if desc_el else None
            seniority = None
            for c in await page.query_selector_all(".description__job-criteria-item"):
                t = (await c.inner_text())
                if "seniority" in t.lower():
                    seniority = t.split("\n")[-1].strip()
            return desc, seniority
        except Exception as e:
            print(f"    error ({str(e)[:50]}); retrying...")
            continue
    return None, None


async def enrich_jobs(jobs, max_jobs=80, base_delay=3.0):
    """Enrich the top `max_jobs` jobs in place with description/salary/seniority."""
    targets = jobs[:max_jobs]
    print(f"Enriching top {len(targets)} jobs (throttled ~{base_delay}s each)...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            )
        )
        ok = 0
        for i, job in enumerate(targets, 1):
            desc, seniority = await _fetch_detail(page, job["url"])
            if desc:
                listed, disp, value, is_annual, period = extract_salary(desc)
                job["description"] = desc[:4000]
                job["seniority"] = seniority or "N/A"
                job["salary"] = disp
                job["salary_listed"] = listed
                job["salary_value"] = value
                job["salary_is_annual"] = is_annual
                job["salary_period"] = period
                job["enriched"] = True
                ok += 1
            else:
                job["enriched"] = False
            if i % 10 == 0:
                print(f"  {i}/{len(targets)} done ({ok} enriched).")
            await asyncio.sleep(base_delay)
        await browser.close()
    print(f"[OK] Enriched {ok}/{len(targets)} listings.")
    return jobs


def _latest_scored():
    files = sorted(glob.glob(os.path.join(SCORED_DIR, "scored_*.json")), key=os.path.getmtime)
    if not files:
        raise FileNotFoundError("No scored file found. Run job_scorer.py first.")
    return files[-1]


if __name__ == '__main__':
    path = _latest_scored()
    jobs = json.load(open(path, encoding="utf-8"))
    cap = int(sys.argv[1]) if len(sys.argv) > 1 else 80
    asyncio.run(enrich_jobs(jobs, max_jobs=cap))
    json.dump(jobs, open(path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"Saved enriched data back to {os.path.basename(path)}")
