import os
import sys
import json
from datetime import datetime
import asyncio
from urllib.parse import quote_plus
from playwright.async_api import async_playwright

# Windows' default console is cp1252 and crashes on non-Latin characters in
# job titles/companies. Force UTF-8 output so printing never blows up the run.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

print("--- scrape_jobs.py: Version 3.1 (guest API, multi-query) ---")

# Portable: resolve the Jobs dir from this file's location (override with
# CAEL_JOBS_DIR). Lets the whole tree move (OneDrive, Google Drive, VPS) without
# touching code.
BASE_PATH = os.environ.get("CAEL_JOBS_DIR") or os.path.dirname(os.path.abspath(__file__))

# the candidate's target roles. Primary goal is a permanent Head of Technology role,
# but he is open to CTO / VP Engineering / fractional / interim leadership.
QUERIES = [
    "Head of Technology",
    "Chief Technology Officer",
    "VP Engineering",
    "Director of Technology",
    "Fractional CTO",
    "Interim Head of Technology",
]
# the candidate is open to relocating anywhere in the EU as well as
# the UK. "European Union" is a valid LinkedIn location that returns pan-EU
# results; UK is searched separately since it's no longer in the EU geo.
# Each location returns both remote and on-site roles.
LOCATIONS = ["United Kingdom", "European Union", "Switzerland", "Norway"]
MAX_PER_QUERY = 75


async def fetch_query(page, keywords, location, max_jobs, workplace=None):
    """Page through LinkedIn's logged-out 'guest' jobs endpoint for one search.

    workplace: None = all types (remote + hybrid + on-site). Pass '2' to fetch
    only remote roles (LinkedIn's f_WT filter: 1=on-site, 2=remote, 3=hybrid).
    """
    api_base = (
        "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
        f"?keywords={quote_plus(keywords)}&location={quote_plus(location)}"
    )
    if workplace:
        api_base += f"&f_WT={workplace}"
    found = []
    start = 0
    while len(found) < max_jobs:
        url = f"{api_base}&start={start}"
        try:
            resp = await page.goto(url, wait_until="domcontentloaded")
            if resp is not None and resp.status >= 400:
                print(f"    HTTP {resp.status} at start={start}, stopping this query.")
                break
            # Let the response settle so the DOM isn't torn down mid-query.
            await asyncio.sleep(0.6)
            cards = await page.query_selector_all("li div.base-card")
        except Exception as e:
            print(f"    Transient error at start={start} ({e}); stopping this query.")
            break

        if not cards:
            break

        for card in cards:
            try:
                title_el = await card.query_selector(".base-search-card__title")
                company_el = await card.query_selector(
                    ".base-search-card__subtitle a, .base-search-card__subtitle"
                )
                location_el = await card.query_selector(".job-search-card__location")
                link_el = await card.query_selector("a.base-card__full-link")

                job_url = (await link_el.get_attribute("href")) if link_el else "N/A"
                if job_url and job_url != "N/A":
                    job_url = job_url.split("?")[0]

                title = (await title_el.text_content()) if title_el else "N/A"
                company = (await company_el.text_content()) if company_el else "N/A"
                location_text = (await location_el.text_content()) if location_el else "N/A"

                found.append({
                    "title": title.strip(),
                    "company": company.strip(),
                    "location": location_text.strip(),
                    "url": job_url,
                    "description": "N/A",   # not on the card; optional second pass can fill this
                    "salary": "Undisclosed",
                    "workplace": "Not specified",   # reliably available only via the detail page
                    "source": "LinkedIn",
                    "search_term": keywords,
                    "scraped_at": datetime.now().isoformat(),
                })
            except Exception:
                continue   # skip a malformed card, keep going

        start += 25
        await asyncio.sleep(1.2)   # be polite / avoid rate limiting
    return found


async def scrape_linkedin_jobs(queries=QUERIES, locations=LOCATIONS, max_per_query=MAX_PER_QUERY):
    print("--- Starting LinkedIn Scraper (Playwright + guest API) ---")
    raw_dir = os.path.join(BASE_PATH, "raw")
    os.makedirs(raw_dir, exist_ok=True)
    timestamp = datetime.now().strftime('%Y-%m-%d_%H%M%S')
    output_file = os.path.join(raw_dir, f"{timestamp}_jobs_raw.json")

    jobs = []
    seen_urls = set()
    browser = None
    try:
        async with async_playwright() as p:
            print("Launching Chromium (headless)...")
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                )
            )

            for location in locations:
                for q in queries:
                    print(f"Searching: '{q}' in '{location}' ...")
                    try:
                        results = await fetch_query(page, q, location, max_per_query)
                    except Exception as e:
                        print(f"  Query '{q}' failed ({e}); continuing with next.")
                        continue
                    new = 0
                    for job in results:
                        if job["url"] in seen_urls:
                            continue
                        seen_urls.add(job["url"])
                        jobs.append(job)
                        new += 1
                    print(f"  -> {len(results)} found, {new} new (total {len(jobs)}).")

            # NOTE: workplace type (remote/hybrid/on-site) is NOT in the guest
            # card data, and LinkedIn's f_WT remote filter is not honoured past
            # the first page of results, so it can't be tagged reliably from
            # here. The only dependable source is each job's detail page; see the
            # optional description/workplace second pass. Until then, every role
            # is included regardless of workplace type and left unlabelled.

            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(jobs, f, indent=2, ensure_ascii=False)

            print(f"[OK] SUCCESS: {len(jobs)} unique jobs saved to: {output_file}")
            return jobs

    except Exception as e:
        # Save whatever we managed to collect before the failure.
        if jobs:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(jobs, f, indent=2, ensure_ascii=False)
            print(f"[PARTIAL] Saved {len(jobs)} jobs before error: {output_file}")
        print(f"[ERROR] CRITICAL ERROR during scraping: {e}")
        return jobs
    finally:
        if browser:
            await browser.close()
            print("Browser closed.")


if __name__ == '__main__':
    asyncio.run(scrape_linkedin_jobs())
