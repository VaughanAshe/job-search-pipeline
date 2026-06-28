# Job Search Pipeline Playbook

A plain-English guide to the methodology behind the pipeline. You don't need to be technical to understand this. If you want to set up and run the software yourself, see the [README](README.md) for step-by-step instructions.

This playbook is for anyone in a structured job search: executives in transition, professionals targeting a specific role type, or coaches and advisors supporting candidates.

It is free to use, adapt, and share. See [LICENSE](LICENSE).


## The Problem

Job searching at senior level is noisy, repetitive, and demoralising. The daily cycle of scanning job boards, filtering out irrelevant roles, reading long descriptions, and tailoring applications is exhausting and inconsistent. Most candidates either apply too broadly (low quality, high volume) or too narrowly (missing good matches they never see).

## The Approach

The pipeline turns the search into a fast daily triage. It does the discovery and scoring work automatically, so you spend your time on the only part that matters: reviewing the best matches and deciding whether to apply.

```
Discover  →  Score  →  Enrich  →  Review  →  Apply
```

The machine handles the first three steps. You handle the last two. That is the point: automation where it helps, human judgement where it counts.


## Step-by-step

### 1. Discover

The pipeline scrapes fresh job listings from multiple sources every morning using a headless browser. It searches across the role titles, sectors, and locations you configure. You define the search parameters once; the pipeline runs them daily without you touching them.

**What you control:** job titles, search terms, locations, salary floor, exclusion rules (e.g. companies you don't want to work for).

### 2. Score

Every scraped role is scored against your target profile. The scorer checks:

- Does the job title match your target level?
- Is the salary in your range?
- Does the job description content fit your sector and specialism?
- Is it in a location you'll work in?

Roles that fail these checks are filtered out. Roles that pass get a relevance score. Duplicates are removed so the same role never appears twice across days.

**What you control:** scoring weights, salary range, sector keywords, mandatory vs nice-to-have criteria.

### 3. Enrich

The top-ranked roles get a second pass. The pipeline fetches the full job description and extracts salary details from the text. This gives you everything you need to make a decision before you click through.

### 4. Review

The pipeline delivers the day's best matches in two formats:

- **Telegram digest** — a ranked summary delivered to your phone each morning.
- **Launcher page** — a clickable HTML page where each role opens in a new tab, with score, salary, and fit notes visible.

You review the shortlist in minutes, not hours. This is where human judgement enters the process. The pipeline surfaces the candidates; you decide which ones are worth your time.

### 5. Apply

For roles you choose to pursue, a second tool renders a tailored CV and cover letter from a single specification file. You define the tailoring (which achievements to highlight, how to frame the role) once, and the renderer produces a consistently styled application pack in Word and PDF.

The actual application submission stays manual. This is deliberate: job boards block automated submission, and keeping the final step human protects your account and ensures quality.


## What This Replaces

| Without the pipeline | With the pipeline |
|---|---|
| 60-90 minutes/day scanning boards | 5-10 minutes reviewing a ranked shortlist |
| Manual filtering of irrelevant roles | Automated scoring and de-duplication |
| Inconsistent application quality | Standardised, tailored packs from one spec |
| Missing roles that posted and closed quickly | Daily automated capture of fresh listings |
| Applying to everything vs missing good fits | Focused, high-quality applications to the right roles |


## For Coaches and Advisors

This pipeline was built by Vaughan Ashe, a CTO and technology executive, during his own job search. After sharing the process with Project CXO, it was opened up as a free resource for any candidate or advisor who wants to use it.

**How you can use it:**

- **Share the methodology** with clients to improve their search discipline, even if they don't use the software.
- **Set it up** for technically confident clients who want the automated pipeline. See the [README](README.md) for setup instructions.
- **Adapt it** to your own coaching practice. The code is MIT-licensed. Modify it freely.

**What it costs:** nothing. No paid plans, no upsell, no data harvesting. The pipeline runs on your own machine using your own accounts.

**What it needs:** a computer, a Telegram account (free), and basic comfort with running commands. A coach or technically minded friend can help with the initial setup if needed.


## Questions?

Open an issue on the [GitHub repository](https://github.com/VaughanAshe/job-search-pipeline/issues) or reach out via [LinkedIn](https://www.linkedin.com/in/vvashe/).
