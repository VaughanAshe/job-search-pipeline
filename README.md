# Job Search Pipeline

An AI-assisted job-search pipeline that runs every morning: it scrapes fresh
senior technology roles across the UK and Europe, scores them against a target
profile, enriches the best matches, and delivers a ranked digest plus a
clickable launcher page. A second tool renders a tailored CV and cover letter
per role from a single spec file.

Built to turn a noisy, demoralising manual job hunt into a fast daily triage:
discovery and scoring are automated, the final apply step stays human.

## How it works

```
scrape  ->  score  ->  enrich  ->  digest + launcher  ->  (human) apply
```

1. **Scrape** (`scrape_jobs.py`) - pulls listings from multiple locations and
   search terms via a headless browser (Playwright).
2. **Score** (`job_scorer.py`) - ranks each role by title, seniority, salary and
   JD-content fit against the target profile. Flags clear misfits and filters
   them out. De-dupes by title plus company.
3. **Enrich** (`enrich_jobs.py`) - a throttled second pass that fetches full
   descriptions and extracts salary from the JD text for the top matches.
4. **De-dupe across days** (`seen_store.py`) - a rolling seen-store so the same
   role never appears twice (45-day expiry).
5. **Deliver**:
   - `telegram_notify.py` - sends the morning digest to Telegram.
   - `make_launcher.py` - generates `today_jobs.html`, a clickable review page of
     the day's fresh matches (titles open in new tabs, with salary, score and
     fit notes).
6. **Orchestrate** (`run_daily.py`, `run_daily.bat`) - runs the whole chain;
   `run_daily.bat` is wired to a daily scheduled task.
7. **Apply helper** (`apply_to_jobs.py`) - opens the chosen roles for review.

### Application renderer (`apptools/`)

`make_application.js` turns a per-job `spec.json` (the tailoring) into a
consistently styled CV `.docx` and matching cover letter `.docx`, plus a short
pitch blurb. Fixed contact details and all styling live in the script, so every
pack comes out uniform. `to_pdf.ps1` converts the `.docx` files to PDF via Word.

## Design notes

- **Path-portable.** Every script self-locates its data relative to its own
  file, so the whole tree can move between machines or cloud-sync folders
  without code edits. Override with the `CAEL_JOBS_DIR` environment variable.
  See [MOVING.md](MOVING.md).
- **Secrets and personal data stay out of the repo.** The Telegram token lives
  in `telegram_config.json` (gitignored; copy `telegram_config.example.json`).
  Scraped data, the seen-store, generated HTML, and application packs are all
  gitignored.
- **Human-in-the-loop by design.** Job boards block headless submission (and it
  keeps the account safe), so the pipeline automates discovery to tailored-pack;
  the actual apply is manual.

## Setup

```bash
pip install -r requirements.txt
python -m playwright install chromium
cp telegram_config.example.json telegram_config.json   # then fill in your token + chat id

# CV/cover-letter renderer
cd apptools && npm install
cp contact.example.json contact.json    # then fill in your name, phone, email, LinkedIn
```

Run the daily pipeline:

```bash
python run_daily.py            # full run
python run_daily.py --dry-run  # no Telegram send
```

Render an application pack:

```bash
node apptools/make_application.js "applications/<role>/spec.json"
powershell apptools/to_pdf.ps1 "applications/<role>"
```

## For advisors, coaches, and fellow job seekers

This pipeline was built by Vaughan Ashe during his own executive job search and is shared freely under the [MIT License](LICENSE). No cost, no upsell, no data harvesting.

**Not technical?** Read the [Playbook](PLAYBOOK.md) first. It explains the methodology in plain English without any code or setup steps.

**How to use it:**

- **Understand the methodology** and apply the discover-score-enrich-review-apply discipline to your own search, even manually.
- **Set up the pipeline** if you're comfortable with Python and command-line tools. Follow the Setup section above.
- **Adapt it** to your own sector, role type, or geography. All targeting logic is in `job_scorer.py` and fully configurable.
- **Share it** with clients, colleagues, or anyone in a structured job search.

**What it costs:** nothing. The pipeline runs on your own machine using your own accounts (Telegram is free).

**Have questions or want to improve it?** Open an issue or submit a pull request. All contributions welcome.

## Personal details

No personal data is committed. The renderer loads contact details (name, phone,
email, LinkedIn) from `apptools/contact.json`, which is gitignored; copy
`apptools/contact.example.json` to create it. Targeting logic (salary floor,
exclusions, location rules) lives in `job_scorer.py` and is fully configurable.

## License

[MIT License](LICENSE) - free to use, modify, and distribute. No attribution
required, though appreciated.
