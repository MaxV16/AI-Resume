# Output format

The editable source is `_work/cv.json`; `_work/cv.txt` is generated from it and is what the 2,851-character budget is measured against. The clean submission files are `Final/<Name> - CV.pdf`, `Final/<Name> - Cover Letter.pdf` and `Application Answers.md`.

## `cv.json`

```json
{
  "company": "Company name from the job description, or an empty string",
  "jobTitle": "Exact target job title, or an empty string",
  "keywords": ["15 to 25 short ATS terms, most important first"],
  "contact": "FULL NAME\nPhone | Email\nLocation\nLinkedIn: url | GitHub: url",
  "education": "Degree, Institution\nYears, Location\n- Grade: ...\n- Relevant Modules: ...\n- Activities: ...",
  "techSkills": "Skill Area: item, item, item\nSecond Skill Area: item, item, item\nThird Skill Area: item, item\nFourth Skill Area: item, item",
  "softSkills": "Evidence-based sentence of 8 to 14 words.\nSecond evidence-based sentence of 8 to 14 words.\nThird evidence-based sentence of 8 to 14 words.",
  "experience": "Job Title, Company\nDates, Location\n- Bullet 1\n- Bullet 2\n- Bullet 3\n- Bullet 4\n\nSecond Job Title, Company\nDates, Location\n- Bullet 1\n- Bullet 2",
  "projects": "Project Name (Tech Stack)\n- One short sentence on what it does and its outcome\n- One short sentence on the key feature or impact"
}
```

Rules for the JSON values:

- Use `\n` between lines. Never use markdown bullets, tables or code fences inside a value.
- `contact` has four logical lines: name, phone/email, location, links. The links line is optional if the master CV has no links, but do not invent URLs.
- `education`: degree and institution on line 1, years and location on line 2, then `- ` bullets for grade, relevant modules and activities. At most six modules.
- `techSkills`: 4 to 5 lines. Each line is `Skill Area: item, item, item`. No sentences, no duplicated items, no generic filler. Adapt labels to the profession.
- `softSkills`: exactly 3 lines, each a complete evidence-based sentence of roughly 8 to 14 words. No bare phrases, no near-duplicates.
- `experience`: every role from the master CV, most relevant first. Role header line is `Job Title, Company`; the next line is `Dates, Location`; then `- ` bullets. The most relevant or most recent role gets 4 to 6 bullets, other relevant roles 2 to 3, partly relevant roles 1 to 2. Never a role with zero bullets.
- `projects`: exactly one project, name plus tech stack on line 1, then 1 to 2 bullets.
- `keywords`: 15 to 25 terms, 1 to 3 words each, never a sentence. Use the employer's exact wording plus standard synonyms. Only include terms the candidate can truthfully claim. The checker uses this list for the ATS score.

## `cv.txt`

Build it from the JSON with the renderer, or write it in this structure. The renderer puts a blank line after every section heading and skills subheading, and the 2,851-character budget includes those blank lines. The example below omits some of them for readability; the generated `cv.txt` is the source of truth.

```text
ALEX MORGAN
087 123 4567 | alex.morgan@example.com
Dublin, Ireland
LinkedIn: linkedin.com/in/alexmorgan | GitHub: github.com/alexmorgan

EDUCATION
BSc (Hons) Computer Science, Example University
2022 - 2026, Dublin, Ireland
- Grade: 2.1 expected
- Relevant Modules: Computer Security, Networks, Databases

SKILLS
Technical Skills
- Cloud & DevOps: AWS, Docker, Kubernetes
- Networking: TCP/IP, DNS, VPNs
- Programming: Python, Java, TypeScript
- Systems & Monitoring: Linux, Windows, Grafana
- Security & Forensics: Incident Response, IAM

Soft Skills
- Strong communication skills built through cross-team incident response.
- Analytical problem solving applied to live production incidents.
- Calm prioritisation demonstrated during high-pressure security escalations.

PROFESSIONAL EXPERIENCE
Security Analyst, Example Bank
2024 - Present, Dublin, Ireland
- Built detection rules that surfaced anomalous authentication attempts and cut false positives through tuned alerting.
- Automated triage of repeated alerts with Python, reducing manual review time and improving incident response consistency.
- Investigated suspicious activity with SIEM queries and endpoint tooling, documenting findings for escalation.
- Collaborated with infrastructure teams to close identity and access gaps found during reviews.

IT Support Intern, Example Retail
2023 - 2024, Cork, Ireland
- Resolved hardware and software tickets for staff, documenting fixes and recurring issues.
- Supported network troubleshooting with TCP/IP checks and switch configuration reviews.

PROJECTS
Home Lab Intrusion Detection (Suricata, Docker, Linux)
- Built a segmented home lab that captures and analyses simulated attacks.
- Tuned IDS rules and documented detection gaps for later review.
```

The generated `cv.txt` has a blank line between each section and no trailing newline. `cv_check.py` strips surrounding whitespace before counting, so a final newline does not matter, but do not add extra blank lines: the 2,851 budget includes them.

## `_work/answers.json`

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

`answers.json` is the source for `Application Answers.md`. It is not submitted. Keep salary and availability honest and specific to the location.

## Output directory layout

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

| File | Purpose |
| --- | --- |
| `Final/<Name> - CV.pdf` | The one-page CV to upload |
| `Final/<Name> - Cover Letter.pdf` | The one-page cover letter to upload |
| `Application Answers.md` | Clean copy-paste CV, cover letter and form answers |
| `_work/master-cv.txt` | The user's source CV, saved unchanged |
| `_work/job.txt` | The job description used for tailoring |
| `_work/job-url.txt` | The live posting link |
| `_work/cv.json` | Editable tailored CV fields and keywords |
| `_work/cv.txt` | Canonical plain-text CV, budget-checked |
| `_work/cv.html` | Styled A4 preview |
| `_work/cover-letter.txt` | Plain-text cover letter |
| `_work/cover-letter.html` | Styled cover letter preview |
| `_work/answers.json` | Source for the form answers |
| `_work/check-report.json` | Full checker output for the final draft |
| `_work/interview-prep.md` | Optional interview questions and STAR answers |

Use company and role in the directory name when known, for example `resume-output/example-bank-security-analyst/`.

The submitted PDFs must use normal formatting. Do not bold job keywords or metrics in the final CV or cover letter. The renderer does this by default and also replaces Chrome/Skia metadata with the candidate name and document title.

## Hard rules

- Maximum 2,851 characters in `cv.txt`, including headings and blank lines.
- No em dashes anywhere. Use hyphens or commas.
- No profile, summary, objective, achievements or referees section.
- Exact section headings: `EDUCATION`, `SKILLS`, `PROFESSIONAL EXPERIENCE`, `PROJECTS`.
- Exact skills subheadings: `Technical Skills`, `Soft Skills`.
- Plain text only: no tables, columns, graphics or markdown `#` headings in the canonical file.
