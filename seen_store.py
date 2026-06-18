"""Remembers which jobs have already been sent in a digest, so the daily message
only contains roles the candidate hasn't seen before. Keyed by job URL. Entries expire
after EXPIRE_DAYS so a long-lived posting can resurface if it's still around and
the store doesn't grow forever."""
import os
import json
from datetime import datetime

SEEN_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "seen_jobs.json")
EXPIRE_DAYS = 45


def _today():
    return datetime.now().strftime("%Y-%m-%d")


def load():
    """Load the seen store, dropping entries older than EXPIRE_DAYS."""
    if not os.path.exists(SEEN_PATH):
        return {}
    try:
        data = json.load(open(SEEN_PATH, encoding="utf-8"))
    except Exception:
        return {}
    cutoff = datetime.now().timestamp() - EXPIRE_DAYS * 86400
    out = {}
    for url, day in data.items():
        try:
            ts = datetime.strptime(day, "%Y-%m-%d").timestamp()
        except Exception:
            ts = datetime.now().timestamp()
        if ts >= cutoff:
            out[url] = day
    return out


def is_seen(seen, url):
    return bool(url) and url in seen


def mark(seen, urls):
    """Record these URLs as shown today."""
    today = _today()
    for u in urls:
        if u:
            seen[u] = today


def save(seen):
    json.dump(seen, open(SEEN_PATH, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
