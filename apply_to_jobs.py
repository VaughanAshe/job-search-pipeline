import os
import sys
import json
from datetime import datetime
import webbrowser

import job_scorer

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# Portable: resolve from this file's location (override with CAEL_JOBS_DIR).
ROOT = os.environ.get("CAEL_JOBS_DIR") or os.path.dirname(os.path.abspath(__file__))
SCORED_DIR = os.path.join(ROOT, "scored")


def latest_scored_file():
    files = [f for f in os.listdir(SCORED_DIR) if f.startswith('scored_') and f.endswith('.json')]
    if not files:
        raise FileNotFoundError('No scored jobs file found. Run job_scorer.py first.')
    return os.path.join(SCORED_DIR, max(files, key=lambda x: os.path.getctime(os.path.join(SCORED_DIR, x))))


def show_top_jobs(top_n=10, open_in_browser=False, by="salary"):
    scored_file = latest_scored_file()
    print(f"Loading: {os.path.basename(scored_file)}")
    with open(scored_file, encoding='utf-8') as f:
        scored_jobs = json.load(f)

    if by == "salary":
        top_jobs = job_scorer.sort_by_salary(scored_jobs)[:top_n]
    else:
        top_jobs = sorted(scored_jobs, key=lambda x: x.get('score', 0), reverse=True)[:top_n]

    print(f"\nTop {len(top_jobs)} jobs (by {by}):\n")
    for i, job in enumerate(top_jobs, 1):
        salary = job.get('salary', 'Not listed')
        print(f"{i:>2}. [{job.get('score', 0):.2f}] {job['title']}  |  💷 {salary}")
        print(f"     {job['company']}  |  {job['location']}")
        print(f"     {job['url']}\n")

    if open_in_browser:
        print(f"Opening {len(top_jobs)} jobs in your browser...")
        for job in top_jobs:
            if job.get('url') and job['url'] != 'N/A':
                webbrowser.open(job['url'], new=2)

    print(f"Done at {datetime.now().isoformat()}")
    return top_jobs


if __name__ == '__main__':
    # --open launches browser tabs; --by-score sorts by relevance instead of salary.
    open_flag = '--open' in sys.argv
    sort_by = 'score' if '--by-score' in sys.argv else 'salary'
    show_top_jobs(top_n=10, open_in_browser=open_flag, by=sort_by)
