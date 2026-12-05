---
name: CV Tailor
description: Tailor a CV or resume and cover letter to a job description, enforce the strict one-page 2,851-character ATS template, score keyword match, and prepare interview answers. Use when the user asks to tailor, rewrite, review, or score a CV, apply for a job, write a cover letter, or prepare for an interview.
---

# CV Tailor

Turn a master CV plus a job description into a truthful, one-page, ATS-readable CV, a matching cover letter, and optional interview prep. The agent writes the content; the scripts enforce the AI Resume Builder template, the 2,851-character budget, and the ATS heuristic.

The rules come from the AI Resume Builder in this repository. Read `references/prompt-pack.md` and `references/output-format.md` before drafting. Read `references/ats-rubric.md` when scoring or explaining the result. Paths below are relative to this skill directory.

## Inputs

- **Master CV**: a file path or pasted text. This is the only source of truth. Never invent employers, dates, degrees, metrics, technologies or responsibilities.
- **Job description**: a file path, URL, or pasted text. If it is missing, ask for it. If the user only wants a general review, say the match score will be limited.
- **Output directory**: default `resume-output/<company-slug>-<role-slug>/` in the current workspace. Use a user-supplied path when given.
- Optional: company name, exact role title, tone, deadline, whether to include interview prep.

## Workflow

### 1. Save the inputs

Create the output directory. Save the master CV as `master-cv.txt` and the job description as `job.txt`, unchanged. If the job description is a URL, fetch the page and keep the role content, not navigation or footer boilerplate.

**Done when:** both files exist and the output directory is known.

### 2. Load the rules

Read `references/prompt-pack.md` and `references/output-format.md`. If the user asks about the score or how to improve it, read `references/ats-rubric.md`.

**Done when:** you know the exact JSON schema, the template headings, the character budget and the truthfulness rules.

### 3. Draft `cv.json`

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

**Done when:** `cv.json` contains all fields and every fact traces back to the master CV.

### 4. Render the canonical files

```bash
python scripts/cv_render.py --json <out>/cv.json --outdir <out>
```

This writes `cv.txt` in the exact app format and `cv.html` in the app's A4 style. Edit `cv.json`, not `cv.txt`; re-render after every change.

**Done when:** `cv.txt` exists and was generated from the JSON.

### 5. Check and iterate

```bash
python scripts/cv_check.py --json <out>/cv.json --jd <out>/job.txt --master <out>/master-cv.txt --out <out>/check-report.json
```

Fix every **error**. Then handle **grounded missing** keywords:

1. Use `references/prompt-pack.md` section 2 for a correction pass.
2. Edit `cv.json`, re-render, and re-check.
3. Keep the new version only if weighted keyword coverage improves. Otherwise revert.
4. Repeat for at most three passes.

If a role has no bullets, use `references/prompt-pack.md` section 3. If a keyword is **unsupported**, leave it out and tell the user. If the job is genuinely unrelated, a lower score is the honest result.

**Done when:** the checker reports zero errors, the score is 75 or higher where truthfully achievable, and weighted coverage is about 90% or no further truthful gains remain. Run with `--strict` to make errors fatal.

### 6. Write the cover letter

Use `references/prompt-pack.md` section 4. Write plain text to `cover-letter.txt`. It must:

- Be 3 to 4 short paragraphs, under 350 words.
- Name the company and exact role or programme in the opening.
- Map two or three real achievements to the employer's needs.
- Avoid invented facts and em dashes.
- End with a professional sign-off and the candidate's name.

**Done when:** `cover-letter.txt` exists and passes the rules above.

Check it with:

```bash
python scripts/cv_check.py --json <out>/cv.json --jd <out>/job.txt --cover <out>/cover-letter.txt
```

The checker enforces the 350-word limit, salutation, sign-off and em dash rule, and warns when the company or role is not named.

### 7. Optional interview prep

Use `references/prompt-pack.md` section 5. Write `interview-prep.md` with:

- Tell me about yourself (60 to 90 seconds).
- Why this company.
- 8 likely questions with STAR answers built only from real experience.
- 5 questions to ask the interviewer.
- Open source talking points only when relevant.

**Done when:** all five sections are present or the user opted out.

### 8. Render the PDFs

```bash
python scripts/cv_render.py --json <out>/cv.json --outdir <out> --cover <out>/cover-letter.txt --pdf
```

This writes `cv.pdf` and `cover-letter.pdf` with headless Chrome or Edge. Verify the CV is one page. If it is longer, trim with the priorities in `references/ats-rubric.md` and re-render. If no browser is available, tell the user to open `cv.html` and print to PDF manually.

**Done when:** the PDFs exist and the CV fits on one A4 page, or the user accepts a longer CV.

### 9. Report back

Include:

- The output directory and file list.
- The score and per-bucket breakdown.
- Character count against 2,851.
- Missing keywords split into grounded (not added because space or truthfulness) and unsupported (do not add).
- Anything the user should verify, especially dates, grades and metrics.
- A note that the score is a heuristic, not a guarantee.

**Done when:** the user has the paths and understands what was included, what was left out, and why.

## Commands

```bash
# Render cv.txt and cv.html from the editable JSON
python scripts/cv_render.py --json <out>/cv.json --outdir <out>

# Validate, score, and classify missing keywords
python scripts/cv_check.py --json <out>/cv.json --jd <out>/job.txt --master <out>/master-cv.txt --out <out>/check-report.json

# Validate the CV and cover letter together
python scripts/cv_check.py --json <out>/cv.json --jd <out>/job.txt --cover <out>/cover-letter.txt --strict

# Machine-readable report
python scripts/cv_check.py --json <out>/cv.json --jd <out>/job.txt --format json

# Fail on any validation error
python scripts/cv_check.py --json <out>/cv.json --jd <out>/job.txt --cover <out>/cover-letter.txt --strict

# Render both PDFs
python scripts/cv_render.py --json <out>/cv.json --outdir <out> --cover <out>/cover-letter.txt --pdf
```

## Quality gates

- [ ] `cv.txt` is 2,851 characters or fewer.
- [ ] No em dashes (U+2014) anywhere.
- [ ] Exact headings: `EDUCATION`, `SKILLS`, `PROFESSIONAL EXPERIENCE`, `PROJECTS`.
- [ ] Exact subheadings: `Technical Skills`, `Soft Skills`.
- [ ] Every role from the master CV is present and has at least one bullet.
- [ ] 4 to 5 technical skills lines, exactly 3 soft skills lines, 1 project with 1 to 2 bullets.
- [ ] No unsupported technology, metric, employer, date or degree.
- [ ] No job-title or role-word stuffing in experience or project bullets.
- [ ] No keyword repeated more than about four times.
- [ ] Cover letter under 350 words and names the company and role.
- [ ] CV PDF is one A4 page when a browser is available.

## Standalone use

`references/prompt-pack.md` is a self-contained prompt file. You can paste it into any chat model together with the master CV and job description if you do not want to use the scripts. The skill adds the deterministic checker, the exact template rendering and the PDF output.

## Files

| Path | Purpose |
| --- | --- |
| `references/prompt-pack.md` | Full CV, correction, cover letter and interview prompts |
| `references/output-format.md` | JSON schema, canonical template and file list |
| `references/ats-rubric.md` | Score buckets, targets, trim order and grounding examples |
| `scripts/cvlib.py` | Template parsing, keyword extraction, ATS scoring and validation |
| `scripts/cv_check.py` | CLI checker and report |
| `scripts/cv_render.py` | CLI HTML and PDF renderer |
| `scripts/jd_wordlists.py` | Job-description word lists extracted from the app |
| `assets/cv-print.css` | The app's A4 print stylesheet |
| `tests/` | Focused tests and a sample application |

## Troubleshooting

- **No browser for PDF**: open `cv.html` and use the browser's Print to PDF. The page is already A4 with zero margins.
- **PDF spills to two pages**: trim in the order in `references/ats-rubric.md`. Do not shrink the font below 10pt without asking.
- **Checker says a keyword is unsupported**: leave it out. Do not force it into a bullet.
- **Job description is a blocked URL**: ask the user to paste the role text.
- **Python is unavailable**: the references still work as a manual checklist, but the checker and renderer need Python 3.10 or newer.
