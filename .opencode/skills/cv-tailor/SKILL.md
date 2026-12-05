---
name: CV Tailor
description: Tailor a CV or resume and cover letter to a job description, enforce the strict one-page 2,851-character ATS template, score keyword match, and prepare interview answers. Use when the user asks to tailor, rewrite, review, or score a CV, apply for a job, write a cover letter, or prepare for an interview.
---

# CV Tailor

Turn a master CV plus a job description into a truthful, one-page, ATS-readable CV, a matching cover letter, and optional interview prep. The agent writes the content; the scripts enforce the AI Resume Builder template, the 2,851-character budget, and the ATS heuristic.

The rules come from the AI Resume Builder in this repository. Read `references/prompt-pack.md` and `references/output-format.md` before drafting. Read `references/ats-rubric.md` when scoring or explaining the result. Paths below are relative to this skill directory.

## Output layout

Keep the application folder clean. The only things at the application root are:

```text
<application>/
├── Final/
│   ├── <Name> - CV.pdf
│   └── <Name> - Cover Letter.pdf
├── Application Answers.md
└── _work/
    ├── master-cv.txt
    ├── job.txt
    ├── job-url.txt
    ├── cv.json
    ├── cv.txt
    ├── cv.html
    ├── cover-letter.txt
    ├── cover-letter.html
    ├── answers.json
    ├── check-report.json
    └── interview-prep.md
```

`Final/` contains only the two PDFs the user submits. `_work/` is the scratch area. `Application Answers.md` is the clean copy-paste file for the application form. Do not leave `cv.json`, `cv.txt`, `check-report.json`, `SUBMIT.md` or other working files at the root.

## Inputs

- **Master CV**: a file path or pasted text. This is the only source of truth. Never invent employers, dates, degrees, metrics, technologies or responsibilities.
- **Job description**: a file path, URL, or pasted text. If it is missing, ask for it. If the user only wants a general review, say the match score will be limited.
- **Output directory**: default `resume-output/<company-slug>-<role-slug>/` in the current workspace. Use a user-supplied path when given.
- Optional: company name, exact role title, tone, deadline, whether to include interview prep.

## Workflow

### 1. Save the inputs in `_work`

Create `<out>/_work/`. Save the master CV as `<out>/_work/master-cv.txt`, the job description as `<out>/_work/job.txt`, and the source URL as `<out>/_work/job-url.txt`. Keep the master CV unchanged. If the job description is a URL, fetch the role content, not navigation or footer boilerplate.

**Done when:** the two source files exist in `_work` and the application root is otherwise empty.

### 2. Load the rules

Read `references/prompt-pack.md` and `references/output-format.md`. If the user asks about the score or how to improve it, read `references/ats-rubric.md`.

**Done when:** you know the exact JSON schema, the template headings, the character budget and the truthfulness rules.

### 3. Draft `_work/cv.json`

Extract every role, skill, qualification and project from the master CV. Rank roles by relevance to the job, most relevant first and then most recent. Write the six template fields plus `company`, `jobTitle` and 15 to 25 short `keywords` in the schema from `output-format.md`.

Apply the full brief in `references/prompt-pack.md` section 1. The important constraints:

- Experience is the centrepiece. Keep every role, with at least one bullet each.
- Most relevant role: 4 to 6 bullets. Other relevant roles: 2 to 3. Partly relevant roles: 1 to 2.
- Each bullet: action + what it does, detects or prevents + method or tooling + outcome. Lead with a strong verb.
- Technical Skills: 4 to 5 lines of `Skill Area: item, item`. No sentences.
- Soft Skills: exactly 3 evidence-based sentences of about 8 to 14 words.
- Projects: the single most relevant project, 1 to 2 bullets.
- No profile, summary, objective, achievements or referees.
- Never add a technology, metric or responsibility the master CV does not support.
- Never insert the target job title or generic role words into an experience or project bullet.
- No em dashes.

**Done when:** `_work/cv.json` contains all fields and every fact traces back to the master CV.

### 4. Render the working files

```bash
python scripts/cv_render.py --json <out>/_work/cv.json --outdir <out>
```

This writes `_work/cv.txt` in the exact app format and `_work/cv.html` for checking. Edit `_work/cv.json`, not `cv.txt`; re-render after every change. The submitted PDFs are plain text: keyword bolding is off by default.

**Done when:** `_work/cv.txt` exists and was generated from the JSON.

### 5. Check and iterate

```bash
python scripts/cv_check.py --json <out>/_work/cv.json --jd <out>/_work/job.txt --master <out>/_work/master-cv.txt --out <out>/_work/check-report.json
```

Fix every **error**. Then handle **grounded missing** keywords:

1. Use `references/prompt-pack.md` section 2 for a correction pass.
2. Edit `_work/cv.json`, re-render, and re-check.
3. Keep the new version only if weighted keyword coverage improves. Otherwise revert.
4. Repeat for at most three passes.

If a role has no bullets, use `references/prompt-pack.md` section 3. If a keyword is **unsupported**, leave it out and tell the user. If the job is genuinely unrelated, a lower score is the honest result.

**Done when:** the checker reports zero errors, the score is 75 or higher where truthfully achievable, and weighted coverage is about 90% or no further truthful gains remain. Run with `--strict` to make errors fatal.

### 6. Write the cover letter and form answers

Use `references/prompt-pack.md` section 4. Write plain text to `<out>/_work/cover-letter.txt`. It must:

- Be 3 to 4 short paragraphs, under 350 words.
- Name the company and exact role or programme in the opening.
- Map two or three real achievements to the employer's needs.
- Avoid invented facts and em dashes.
- End with a professional sign-off and the candidate's name.

Then write `<out>/_work/answers.json` for the application form:

```json
{
  "why": "Two or three specific sentences on why this company and role.",
  "tell": "A short spoken-style tell-me-about-yourself answer.",
  "salary": "A range with a one-line justification.",
  "availability": "The real start date or notice period.",
  "before": [
    "Verify dates and grades against the master CV.",
    "Open the live job page again before submitting."
  ]
}
```

Check the cover letter with:

```bash
python scripts/cv_check.py --json <out>/_work/cv.json --jd <out>/_work/job.txt --cover <out>/_work/cover-letter.txt --strict
```

The checker enforces the 350-word limit, salutation, sign-off and em dash rule, and warns when the company or role is not named.

**Done when:** `_work/cover-letter.txt` passes and `_work/answers.json` is complete.

### 7. Optional interview prep

Use `references/prompt-pack.md` section 5. Write `_work/interview-prep.md` with:

- Tell me about yourself (60 to 90 seconds).
- Why this company.
- 8 likely questions with STAR answers built only from real experience.
- 5 questions to ask the interviewer.
- Open source talking points only when relevant.

**Done when:** all five sections are present or the user opted out.

### 8. Render the clean final folder

```bash
python scripts/cv_render.py --json <out>/_work/cv.json --outdir <out> --cover <out>/_work/cover-letter.txt --answers <out>/_work/answers.json --pdf
```

This writes:

- `Final/<Name> - CV.pdf`
- `Final/<Name> - Cover Letter.pdf`
- `Application Answers.md`

The renderer removes old generated PDFs from `Final`, writes plain formatting without keyword bolding, and replaces the Chrome/Skia metadata with the candidate's name and document title. Verify the CV is one page. If it is longer, trim with the priorities in `references/ats-rubric.md` and re-render. If no browser is available, tell the user to open `_work/cv.html` and print to PDF manually, then copy the PDFs into `Final`.

**Done when:** `Final/` contains exactly those two PDFs, both are one page, and the metadata check passes.

### 9. Report back

Include:

- The application root, `Final/` paths and `Application Answers.md`.
- The score and per-bucket breakdown.
- Character count against 2,851.
- Missing keywords split into grounded (not added because space or truthfulness) and unsupported (do not add).
- Anything the user should verify, especially dates, grades and metrics.
- A note that the score is a heuristic, not a guarantee.

**Done when:** the user has the clean final paths and understands what was included, what was left out, and why.

## Clean output rules

- The application root has only `Final/`, `Application Answers.md` and `_work/`.
- `Final/` has exactly two files, named `<Name> - CV.pdf` and `<Name> - Cover Letter.pdf`.
- Submitted PDFs use normal formatting. Do not bold job keywords or metrics in the final CV or cover letter.
- PDF metadata must show only the candidate name and document title. No `HeadlessChrome`, `Skia`, `pypdf`, `Python`, `AI Resume Builder` or similar generator strings.
- Do not leave `SUBMIT.md`, `cv.json`, `check-report.json` or old PDFs at the root.
- Keep all working notes, ATS output and interview prep in `_work/`.

## Commands

```bash
# Render the working cv.txt and cv.html from the editable JSON
python scripts/cv_render.py --json <out>/_work/cv.json --outdir <out>

# Validate, score, and classify missing keywords
python scripts/cv_check.py --json <out>/_work/cv.json --jd <out>/_work/job.txt --master <out>/_work/master-cv.txt --out <out>/_work/check-report.json

# Validate the CV and cover letter together
python scripts/cv_check.py --json <out>/_work/cv.json --jd <out>/_work/job.txt --cover <out>/_work/cover-letter.txt --strict

# Machine-readable report
python scripts/cv_check.py --json <out>/_work/cv.json --jd <out>/_work/job.txt --format json

# Render the clean Final folder and Application Answers.md
python scripts/cv_render.py --json <out>/_work/cv.json --outdir <out> --cover <out>/_work/cover-letter.txt --answers <out>/_work/answers.json --pdf
```

## Quality gates

- [ ] `_work/cv.txt` is 2,851 characters or fewer.
- [ ] No em dashes (U+2014) anywhere.
- [ ] Exact headings: `EDUCATION`, `SKILLS`, `PROFESSIONAL EXPERIENCE`, `PROJECTS`.
- [ ] Exact subheadings: `Technical Skills`, `Soft Skills`.
- [ ] Every role from the master CV is present and has at least one bullet.
- [ ] 4 to 5 technical skills lines, exactly 3 soft skills lines, 1 project with 1 to 2 bullets.
- [ ] No unsupported technology, metric, employer, date or degree.
- [ ] No job-title or role-word stuffing in experience or project bullets.
- [ ] No keyword repeated more than about four times.
- [ ] Cover letter under 350 words and names the company and role.
- [ ] `Final/` has exactly two PDFs, both one page.
- [ ] Final PDFs have no keyword bolding and clean metadata.
- [ ] The application root has no working files outside `_work/`.

## Standalone use

`references/prompt-pack.md` is a self-contained prompt file. You can paste it into any chat model together with the master CV and job description if you do not want to use the scripts. The skill adds the deterministic checker, the clean template rendering and the PDF output.

## Files

| Path | Purpose |
| --- | --- |
| `references/prompt-pack.md` | Full CV, correction, cover letter and interview prompts |
| `references/output-format.md` | JSON schema, canonical template, answers schema and file layout |
| `references/ats-rubric.md` | Score buckets, targets, trim order and grounding examples |
| `scripts/cvlib.py` | Template parsing, keyword extraction, ATS scoring, validation, PDF metadata cleaning |
| `scripts/cv_check.py` | CLI checker and report |
| `scripts/cv_render.py` | Clean final renderer: `_work/`, `Final/` and `Application Answers.md` |
| `scripts/jd_wordlists.py` | Job-description word lists extracted from the app |
| `assets/cv-print.css` | The app's A4 print stylesheet |
| `tests/` | Focused tests and a sample application |

## Troubleshooting

- **No browser for PDF**: open `_work/cv.html` and use the browser's Print to PDF. Then move the two PDFs into `Final/`.
- **PDF spills to two pages**: trim in the order in `references/ats-rubric.md`. Do not shrink the font below 10pt without asking.
- **PDF metadata still shows a generator**: install `pypdf` (`pip install pypdf`) and re-run the final render. The renderer uses it to strip Chrome/Skia metadata.
- **Checker says a keyword is unsupported**: leave it out. Do not force it into a bullet.
- **Job description is a blocked URL**: ask the user to paste the role text.
- **Python is unavailable**: the references still work as a manual checklist, but the checker and renderer need Python 3.10 or newer.
