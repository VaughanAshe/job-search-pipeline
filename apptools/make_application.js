/*
 * make_application.js — render a job application pack from a spec JSON.
 *
 * Usage:  node make_application.js <path-to-spec.json>
 *
 * Writes into  Jobs/applications/<spec.out_subdir>/ :
 *   - job-description.txt        (the full LinkedIn post, your note)
 *   - <cv_filename>.docx         (CV tailored to the role)
 *   - <letter_filename>.docx     (targeted cover letter)
 *
 * The spec carries ONLY per-job content (the tailoring). Fixed contact details
 * and all styling live here, so every pack comes out consistent.
 * See spec.schema.json / README.md for the spec shape.
 */
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, AlignmentType, BorderStyle,
  TabStopType, ExternalHyperlink, LevelFormat,
} = require("docx");

// Portable: resolve applications/ from this file's location (apptools/ -> Jobs/),
// override with CAEL_JOBS_DIR. Lets the tree move without touching code.
const ROOT = process.env.CAEL_JOBS_DIR || path.resolve(__dirname, "..");
const APPBASE = path.join(ROOT, "applications");
// Contact details load from contact.json (gitignored; copy contact.example.json
// and fill in your details). Falls back to placeholders so this runs out of the box.
let CONTACT;
try {
  CONTACT = JSON.parse(fs.readFileSync(path.join(__dirname, "contact.json"), "utf8"));
} catch {
  CONTACT = {
    name: "Your Name",
    location: "City, Country",
    phone: "+00 000 000 0000",
    email: "you@example.com",
    linkedinUrl: "https://www.linkedin.com/in/your-handle/",
    linkedinText: "linkedin.com/in/your-handle",
  };
}
const NAVY = "1F3864", GREY = "595959", BODY = "262626", CONTENT_W = 9026;

const page = { size: { width: 11906, height: 16838 } };
const numbering = { config: [{ reference: "b", levels: [{ level: 0, format: LevelFormat.BULLET,
  text: "•", alignment: AlignmentType.LEFT,
  style: { paragraph: { indent: { left: 360, hanging: 240 } } } }] }] };
const styles = { default: { document: { run: { font: "Calibri", size: 21, color: BODY } } } };

const bullet = (t) => new Paragraph({ numbering: { reference: "b", level: 0 }, spacing: { after: 70 }, children: [new TextRun(t)] });
const section = (title) => new Paragraph({ spacing: { before: 220, after: 110 },
  border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: NAVY, space: 2 } },
  children: [new TextRun({ text: title.toUpperCase(), bold: true, size: 24, color: NAVY })] });
const roleHeader = (left, dates) => new Paragraph({ spacing: { before: 130, after: 0 },
  tabStops: [{ type: TabStopType.RIGHT, position: CONTENT_W }],
  children: [new TextRun({ text: left, bold: true, size: 22 }),
             new TextRun({ text: "\t" + (dates || ""), color: GREY, size: 20 })] });
const roleSub = (t) => new Paragraph({ spacing: { after: 40 }, children: [new TextRun({ text: t, italics: true, color: NAVY, size: 21 })] });
const contextLine = (t) => new Paragraph({ spacing: { after: 70 }, children: [new TextRun({ text: t, color: GREY, size: 19 })] });
const skill = (label, items) => new Paragraph({ spacing: { after: 60 },
  children: [new TextRun({ text: label + ":  ", bold: true }), new TextRun({ text: items })] });

function headerBlock(titleLine) {
  return [
    new Paragraph({ spacing: { after: 0 }, children: [new TextRun({ text: CONTACT.name.toUpperCase(), bold: true, size: 40, color: NAVY })] }),
    new Paragraph({ spacing: { after: 40 }, children: [new TextRun({ text: titleLine, size: 21, color: GREY })] }),
    new Paragraph({ spacing: { after: 40 },
      border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: "BFBFBF", space: 4 } },
      children: [
        new TextRun({ text: `${CONTACT.location}   •   ${CONTACT.phone}   •   `, size: 19, color: GREY }),
        new ExternalHyperlink({ link: "mailto:" + CONTACT.email, children: [new TextRun({ text: CONTACT.email, style: "Hyperlink", size: 19 })] }),
        new TextRun({ text: "   •   ", size: 19, color: GREY }),
        new ExternalHyperlink({ link: CONTACT.linkedinUrl, children: [new TextRun({ text: CONTACT.linkedinText, style: "Hyperlink", size: 19 })] }),
      ] }),
  ];
}

function buildCV(cv) {
  const children = [...headerBlock(cv.title_line), section("Profile"),
    new Paragraph({ spacing: { after: 60 }, children: [new TextRun(cv.profile)] }), section("Core Skills")];
  for (const [label, items] of cv.core_skills) children.push(skill(label, items));
  children.push(section("Experience"));
  for (const r of cv.experience) {
    children.push(roleHeader(r.org, r.dates));
    if (r.role) children.push(roleSub(r.role));
    if (r.context) children.push(contextLine(r.context));
    for (const b of (r.bullets || [])) children.push(bullet(b));
  }
  if (cv.applied_ai && cv.applied_ai.length) {
    children.push(section("Applied AI (2026)"));
    for (const b of cv.applied_ai) children.push(bullet(b));
  }
  if (cv.education && cv.education.length) {
    children.push(section("Education & Certifications"));
    for (const e of cv.education) children.push(bullet(e));
  }
  return new Document({ styles, numbering, sections: [{ properties: { page: { ...page, margin: { top: 1080, right: 1440, bottom: 1080, left: 1440 } } }, children }] });
}

function buildLetter(L, titleLine) {
  const para = (t) => new Paragraph({ spacing: { after: 160 }, alignment: AlignmentType.JUSTIFIED, children: [new TextRun({ text: t, size: 22 })] });
  const children = [...headerBlock(titleLine),
    new Paragraph({ spacing: { before: 160, after: 160 }, children: [new TextRun({ text: L.date, size: 22 })] }),
    new Paragraph({ spacing: { after: 20 }, children: [new TextRun({ text: L.to, size: 22 })] }),
    new Paragraph({ spacing: { after: 160 }, children: [new TextRun({ text: "Re: " + L.subject, bold: true, size: 22 })] }),
    new Paragraph({ spacing: { after: 160 }, children: [new TextRun({ text: L.greeting, size: 22 })] })];
  for (const p of L.paragraphs) children.push(para(p));
  children.push(new Paragraph({ spacing: { before: 80, after: 200 }, children: [new TextRun({ text: L.closing || "Thank you for your consideration.", size: 22 })] }));
  children.push(new Paragraph({ spacing: { after: 0 }, children: [new TextRun({ text: L.signoff || "Yours faithfully,", size: 22 })] }));
  children.push(new Paragraph({ spacing: { before: 240, after: 0 }, children: [new TextRun({ text: CONTACT.name, bold: true, size: 22 })] }));
  children.push(new Paragraph({ children: [new TextRun({ text: `${CONTACT.phone}  |  ${CONTACT.email}`, size: 20, color: GREY })] }));
  return new Document({ styles, sections: [{ properties: { page: { ...page, margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } } }, children }] });
}

function jobNote(j) {
  const L = (k, v) => `${(k + ":").padEnd(14)}${v || ""}`;
  return [
    "================================================================",
    "JOB POST — saved from LinkedIn",
    "================================================================",
    L("Title", j.title), L("Company", j.company), L("Location", j.location),
    L("Salary", j.salary), L("Employment", j.employment), L("Job function", j.job_function),
    L("Industries", j.industries), L("URL", j.url), L("Saved", j.saved),
    "================================================================", "", j.post_text || "", "",
  ].join("\n");
}

(async () => {
  const specPath = process.argv[2];
  if (!specPath) { console.error("Usage: node make_application.js <spec.json>"); process.exit(1); }
  const spec = JSON.parse(fs.readFileSync(specPath, "utf8"));
  const outDir = path.join(APPBASE, spec.out_subdir);
  fs.mkdirSync(outDir, { recursive: true });

  // Write a file, but skip gracefully if it's open in Word (EBUSY) instead of crashing.
  const safeWrite = (file, data) => {
    try { fs.writeFileSync(file, data); console.log("  wrote", path.basename(file)); }
    catch (e) {
      if (e.code === "EBUSY" || e.code === "EPERM")
        console.log("  SKIPPED (open in Word?):", path.basename(file));
      else throw e;
    }
  };

  // Don't clobber the job note if it already exists (you may have annotated it).
  const notePath = path.join(outDir, "job-description.txt");
  if (!fs.existsSync(notePath)) safeWrite(notePath, jobNote(spec.job));
  else console.log("  kept existing job-description.txt");

  // Strip characters that are illegal in Windows filenames (\ / : * ? " < > |)
  // plus control chars, so role titles like "IT Director (m/f)" or "CTO | ..."
  // don't break the path. Collapse the resulting gaps and trim stray separators.
  const safeName = (name) => (name || "")
    .replace(/[<>:"/\\|?*\x00-\x1f]/g, "_")
    .replace(/_+/g, "_")
    .replace(/^[_\s.]+|[_\s.]+$/g, "");
  const cvName = safeName(spec.cv_filename) || "CV";
  const letterName = safeName(spec.letter_filename) || "Cover_Letter";

  safeWrite(path.join(outDir, cvName + ".docx"), await Packer.toBuffer(buildCV(spec.cv)));
  safeWrite(path.join(outDir, letterName + ".docx"), await Packer.toBuffer(buildLetter(spec.letter, spec.cv.title_line)));

  // Short pitch for application forms with a "why you" box (max 400 chars).
  // Plain text, no header, so it pastes straight into the form.
  if (spec.pitch) {
    const pitch = spec.pitch.trim();
    safeWrite(path.join(outDir, "pitch-400.txt"), pitch);
    const n = pitch.length;
    console.log(`  pitch-400.txt: ${n}/400 chars` + (n > 400 ? "  *** OVER LIMIT, trim it ***" : " (ok)"));
  }
  console.log("Done:", outDir);
})();
