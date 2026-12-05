# ATS rubric and tuning rules

The checker mirrors the app's client-side heuristic. It is a guide, not a guarantee: no score can predict a specific employer's ATS.

## Score buckets

| Bucket | Max | What it measures | How to improve it |
| --- | --- | --- | --- |
| Keyword Match | 30 | Job-description terms present in the CV, weighted so multi-word phrases count more. Full points at 75% weighted coverage. | Use the employer's exact wording for real skills and experience. Put terms in skills and in dated bullets. |
| Skills + Experience | 20 | Keywords proven in context, not only listed. Full points when every keyword weight appears in both skills and experience. | Repeat each important term once in a skills line and once in an experience or project bullet. |
| Job Title Match | 15 | How many terms from the target job title appear in the CV. | Use the exact title in the role header or a summary-free line where truthful. Never stuff title words into unrelated bullets. |
| Quantified Impact | 15 | Numbers, percentages and measurable results in experience and projects. Full points at four or more. | Quantify only with figures the master CV contains. Four real numbers is enough. |
| Action Verbs | 10 | Strong verbs such as built, automated, led, resolved. Full points at six or more. | Lead every bullet with a different strong verb. |
| Structure & Contact | 10 | Standard headings plus complete email, phone and location. | Use the exact template headings and a complete contact block. |

Without a job description, the score is scaled from the 35 points available for Quantified Impact, Action Verbs and Structure & Contact. A job description is required for a meaningful match score.

## Targets

- Weighted keyword coverage of 75% is strong. Aim for about 90% when the master CV genuinely supports it.
- A total score of 75 or higher is a good practical target. 85 or higher is strong.
- Do not chase 100 by inventing content. A truthful 80 beats a fabricated 100.
- Every missing keyword is classified by the checker:
  - **Grounded**: the master CV already describes the thing, possibly with different words. Safe to weave in.
  - **Unsupported**: the master CV does not describe it. Leave it out and tell the user.

## Grounding examples

The app allows equivalent professional wording, not new facts:

- A university degree or current study can be expressed as a third level qualification.
- A support or operations role can be described with standard terms such as troubleshooting and incident handling if the master CV describes that work.
- A finance role can be described with reporting and analysis if the master CV describes that work.
- A tool the master CV lists in a project can appear in the relevant skills line.
- A technology the master CV does not mention must not appear anywhere, even if the job asks for it.

## Keyword placement rules

1. Put each important keyword in the relevant skills line.
2. Put it in at least one dated experience or project bullet where it is true.
3. Prefer the employer's exact phrase for the skills line; use natural wording in bullets.
4. Never repeat a keyword more than about four times.
5. Never insert the job title or generic role words into a bullet. Keep real job titles on the role header line only. The checker flags phrases derived from the target title that are not in the master CV when they appear in experience or project bullets.

## Character budget and trimming

The hard limit is 2,851 characters including section headings and blank lines. The app targets 2,700 to 2,851. When over budget, rewrite tighter in this order:

1. Trim the largest role's bullets, keeping at least one bullet per role. The most relevant role should keep 4 to 6.
2. Trim Projects to 1 to 2 bullets.
3. Trim Education to the most relevant lines and bullets.
4. Trim Technical Skills to 4 lines, removing the weakest or most duplicated items.
5. Trim Soft Skills to 3 lines.

Never drop a role to save space. Never remove a section. Never cut a real metric to make room for a keyword.

## How to run the checker

```bash
python scripts/cv_check.py --json _work/cv.json --jd _work/job.txt --master _work/master-cv.txt --cover _work/cover-letter.txt --out _work/check-report.json
```

Add `--strict` to fail on validation errors. Add `--format json` for machine-readable output. The report includes:

- total score and per-bucket points
- character count against 2,851
- matched and missing keywords
- grounded vs unsupported missing keywords
- errors and warnings for template, structure, duplicates, keyword stuffing and role-word stuffing

The checker is deterministic. If the score is low because the job description is genuinely unrelated, say so instead of forcing keywords.
