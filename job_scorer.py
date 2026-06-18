import os
import sys
import json
import re
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# Portable: resolve from this file's location (override with CAEL_JOBS_DIR).
ROOT = os.environ.get("CAEL_JOBS_DIR") or os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(ROOT, "raw")
SCORED_DIR = os.path.join(ROOT, "scored")

# Companies to exclude from results (configurable). The list is
# empty by default; add lower-case company names to skip them.
NO_FLY = []

# Title relevance weights, highest first.
TITLE_WEIGHTS = [
    (["chief technology officer", "cto"], 1.0),
    (["head of technology", "head of engineering", "head of tech"], 1.0),
    (["vp engineering", "vp of engineering", "vice president, engineering",
      "vp technology", "vp of technology"], 0.85),
    (["director of technology", "director of engineering", "technology director",
      "engineering director"], 0.8),
    (["head of", "director", "chief"], 0.6),   # other senior leadership
    (["principal", "staff", "lead"], 0.4),     # senior IC, lower fit
]

# the candidate is location-agnostic across the UK and EU, so no location bonus.
FRACTIONAL_TERMS = ["fractional", "interim", "part-time", "advisory"]

# --- JD-content fit (applied only to enriched jobs that have a description) ---
# Re-ranks on genuine fit, not just title+salary, so total-fits surface and
# clear misfits sink. Quality over volume (per CLAUDE.md). Heuristic first pass;
# final total-fit judgement still happens when a pack is built.
STRENGTH_TERMS = [
    "transformation", "fintech", "financial services", "regulated", "azure",
    "cloud", "salesforce", "netsuite", "dynamics", "data platform", "data-led",
    "data led", "machine learning", "genai", "gen ai", "generative ai",
    "m&a", "merger", "acquisition", "architecture", "governance",
    "risk and control", "compliance", "cyber", "security", "vendor",
    "operating model", "digital transformation", "stakeholder", "p&l",
    "head of technology", "engineering function", "modernis", "legacy",
]
SOFT_GAP_TERMS = [
    "actuarial", "underwriting", "quantitative analyst", "quant researcher",
    "must be able to code", "write production code", "phd",
]
_HANDS_ON = re.compile(r"hands[- ]on", re.I)
_NONNET_STACK = re.compile(r"\b(angular|react|node\.?js|java|golang|rust|kotlin|scala)\b", re.I)
_AI_WORD = re.compile(r"\bA\.?I\.?\b")


def _deep_handson_nonnet(desc):
    """True if 'hands-on' sits near a non-.NET stack term (a real gap for
    the candidate, whose background is Microsoft/.NET + leadership, not a hands-on JS/Java coder)."""
    for m in _NONNET_STACK.finditer(desc):
        if _HANDS_ON.search(desc[max(0, m.start() - 80): m.end() + 80]):
            return True
    return False


def content_fit(job):
    """Return (delta, notes, misfit) from the JD text. `delta` nudges the score
    by genuine fit; `misfit`=True marks roles the candidate should skip (clear gaps)."""
    raw = job.get("description") or ""
    desc = raw.lower()
    if not desc:
        return 0.0, [], False
    notes = []
    misfit = False

    hits = sum(1 for t in STRENGTH_TERMS if t in desc)
    if _AI_WORD.search(raw):
        hits += 1
    bonus = min(hits * 0.03, 0.20)
    if hits:
        notes.append(f"+{hits} fit")

    pen = 0.0
    if "chief of staff" in (job.get("title") or "").lower():
        pen += 0.30
        misfit = True
        notes.append("misfit: chief-of-staff role")
    if _deep_handson_nonnet(desc):
        pen += 0.25
        misfit = True
        notes.append("misfit: hands-on non-.NET stack")
    for g in SOFT_GAP_TERMS:
        if g in desc:
            pen += 0.10
            notes.append(f"gap: {g}")

    return round(bonus - min(pen, 0.5), 2), notes, misfit


def title_score(title):
    t = title.lower()
    for terms, weight in TITLE_WEIGHTS:
        if any(term in t for term in terms):
            return weight
    return 0.1   # title present but not a leadership match


def calculate_job_score(job):
    title = job.get("title", "").lower()
    company = job.get("company", "").lower()

    # Hard exclude: no-fly companies score 0 and are flagged.
    if any(nf in company for nf in NO_FLY):
        job["excluded_reason"] = "no-fly list"
        return 0.0

    score = title_score(title)

    # Fractional/interim is squarely in the candidate's target mix: small nudge.
    if any(term in title for term in FRACTIONAL_TERMS):
        score = min(score + 0.1, 1.0)

    # Salary handling. Only meaningful once a job has been enriched (its detail
    # page visited), because search cards never carry salary. the candidate asked to
    # downgrade roles that don't list a salary.
    if job.get("enriched"):
        if job.get("salary_listed"):
            score += 0.1   # reward transparency; he can assess the figure himself
            val = job.get("salary_value")
            if val and job.get("salary_is_annual") and val < 90000:
                score -= 0.25   # confidently low annual salary
        else:
            score -= 0.25   # no salary listed -> downgrade (the candidate's request)

    # JD-content fit (only meaningful once enriched and a description exists).
    if job.get("description"):
        delta, notes, misfit = content_fit(job)
        score += delta
        job["fit_notes"] = notes
        job["misfit"] = misfit

    return round(max(0.0, min(score, 1.0)), 2)


# Drop jobs whose LISTED salary annualises below this. Jobs with no listed
# salary are kept (they just aren't "listed below the floor").
SALARY_FLOOR = 120000
_NL = ["netherlands", "amsterdam", "rotterdam", "the hague", "utrecht",
       "eindhoven", "holland"]


def annualized_salary(job):
    """Best-effort annual figure from a listed salary, annualising rates.
    NL monthly pay is ~13x (13th month); other monthly pay treated as 12x."""
    v = job.get("salary_value")
    if not v:
        return None
    period = job.get("salary_period") or "annual"
    if period == "annual":
        return v
    loc = (job.get("location") or "").lower()
    mult = {
        "month": 13 if any(n in loc for n in _NL) else 12,
        "week": 46,
        "day": 220,
        "hour": 1800,
    }.get(period, 1)
    return v * mult


def passes_floor(job, floor=SALARY_FLOOR):
    """True unless the job lists a salary that annualises below the floor.
    Unlisted salaries pass (they aren't 'listed below' anything)."""
    if not job.get("salary_listed"):
        return True
    ann = annualized_salary(job)
    return ann is None or ann >= floor


def salary_sort_key(job):
    """Descending-sort key for ranking by pay. Tiers keep unlike things apart:
      3 = a parseable ANNUAL salary (compared by amount, highest first)
      2 = a listed rate (day/hour/week) — can't be compared to annual reliably
      1 = salary mentioned but no number parsed
      0 = no salary listed (sinks to the bottom)
    Secondary sort is the job's own score."""
    listed = job.get("salary_listed")
    value = job.get("salary_value") or 0
    if listed and value and job.get("salary_is_annual"):
        tier = 3
    elif listed and value:
        tier = 2
    elif listed:
        tier = 1
    else:
        tier = 0
    return (tier, value, job.get("score", 0))


def sort_by_salary(jobs):
    """Highest known salary first; unlisted salaries last."""
    return sorted(jobs, key=salary_sort_key, reverse=True)


def dedupe(jobs):
    """Collapse reposts: same title + company kept once (the first seen)."""
    seen = set()
    out = []
    for job in jobs:
        key = (job.get("title", "").strip().lower(), job.get("company", "").strip().lower())
        if key in seen:
            continue
        seen.add(key)
        out.append(job)
    return out


def score_jobs(jobs=None, raw_path=None):
    """Score, dedupe, and rank. If `jobs` is given, score those in place;
    otherwise load the latest raw file."""
    if jobs is None:
        raw_files = [f for f in os.listdir(RAW_DIR) if f.endswith('_jobs_raw.json')]
        if not raw_files:
            raise FileNotFoundError('No raw jobs file found in raw/ directory')
        latest_file = max(raw_files, key=lambda x: os.path.getctime(os.path.join(RAW_DIR, x)))
        raw_path = os.path.join(RAW_DIR, latest_file)
        print(f"Scoring from: {latest_file}")
        with open(raw_path, 'r', encoding='utf-8') as f:
            jobs = json.load(f)

    before = len(jobs)
    jobs = dedupe(jobs)
    print(f"Deduped {before} -> {len(jobs)} jobs (reposts collapsed by title+company).")

    for job in jobs:
        job['score'] = calculate_job_score(job)

    jobs.sort(key=lambda j: j['score'], reverse=True)

    os.makedirs(SCORED_DIR, exist_ok=True)
    timestamp = datetime.now().strftime('%Y-%m-%d')
    output_file = os.path.join(SCORED_DIR, f'scored_{timestamp}.json')
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(jobs, f, indent=2, ensure_ascii=False)

    print(f"[OK] Scored {len(jobs)} jobs to: {output_file}")
    print("\nTop 10:")
    for job in jobs[:10]:
        print(f"  {job['score']:.2f}  {job['title']}  |  {job['company']}  |  {job['location']}")
    return jobs


if __name__ == '__main__':
    score_jobs()
