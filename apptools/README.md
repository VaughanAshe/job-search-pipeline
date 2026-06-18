# Application pack tooling

Turns a per-job **spec** into a tailored application pack (CV + cover letter + job note),
saved under `Jobs/applications/<folder>/`.

## Design
Two responsibilities are kept separate:
- **Tailoring** (Claude's job): read the JD + `cv-structured.md`, write a `spec.json` of the
  content tailored to that role. This is the thinking part.
- **Rendering** (this tool's job): `make_application.js` turns any spec into consistent,
  styled `.docx` files. Dumb and repeatable.

This seam is what Phase 2 (automated generation per shortlisted job) plugs into.

## Use
```bash
# 1. A spec.json is written into the application folder (Claude does this per job)
# 2. Render the docx pack:
node "Jobs/apptools/make_application.js" "Jobs/applications/<folder>/spec.json"
# 3. Make submission-ready PDFs:
powershell -File "Jobs/apptools/to_pdf.ps1" "Jobs/applications/<folder>"
```

## Spec shape (see any folder's `spec.json` for a full example)
- `out_subdir`, `cv_filename`, `letter_filename`
- `job`: title, company, location, salary, employment, job_function, industries, url, saved, post_text
- `cv`: title_line, profile, core_skills [[label, items]...], experience [{org, dates, role, context, bullets[]}], applied_ai[], education[]
- `letter`: date, to, subject, greeting, paragraphs[], closing, signoff
- `pitch`: a <=400 char plain-text pitch (for forms with a "why you" box instead of a cover letter); written to `pitch-400.txt`, renderer warns if over 400

## Rules baked in
Fixed contact details and styling live in `make_application.js`. Voice rules (numbers-led,
outcome-first, **no em dashes**) are applied by Claude when writing the spec. Source of truth
for CV content is `../../cv-structured.md`.

## Notes
- `node_modules/` (docx) is local tooling, gitignored, ~10MB.
- PDF conversion uses the installed Microsoft Word via COM.
