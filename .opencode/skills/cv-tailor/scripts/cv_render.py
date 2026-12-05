#!/usr/bin/env python3
"""Render a tailored CV and cover letter into a clean Final folder."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from cvlib import (
    build_cv_text,
    clean_pdf_metadata,
    html_document,
    load_css,
    parse_contact,
    pdf_page_count,
    print_pdf,
    read_text,
    render_cover_html,
    render_cv_html,
    write_text,
)

SKILL_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_BEFORE = [
    "Open the live job page again and check the closing date and any extra questions.",
    "Verify every date, grade and metric against the master CV.",
    "Upload the two PDFs in Final. The working files stay in _work.",
]


def safe_filename(value: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*]', "", value).strip().strip(".")
    return cleaned or "Candidate"


def display_name(value: str) -> str:
    name = (value or "").strip()
    return name.title() if name.isupper() else name


def write_answers(
    outdir: Path,
    name: str,
    data: dict,
    cv_text: str,
    cover_text: str,
    answers: dict,
) -> Path:
    company = str(data.get("company", "") or "").strip()
    role = str(data.get("jobTitle", "") or "").strip()
    heading = " - ".join(part for part in (company, role) if part) or "Application"
    why = str(answers.get("why", "") or "").strip()
    tell = str(answers.get("tell", "") or "").strip()
    salary = str(answers.get("salary", "") or "").strip()
    availability = str(answers.get("availability", "") or "").strip()
    before = answers.get("before")
    if not isinstance(before, list) or not before:
        before = DEFAULT_BEFORE

    sections = [
        f"# {heading}",
        f"Prepared for {name}.",
        "## Copy-paste CV",
        "```text\n" + cv_text.strip() + "\n```",
        "## Copy-paste cover letter",
        "```text\n" + cover_text.strip() + "\n```",
        "## Application form answers",
    ]
    if why:
        sections.extend(["### Why this company and role?", why])
    if tell:
        sections.extend(["### Tell me about yourself", tell])
    if salary:
        sections.extend(["### Salary expectation", salary])
    if availability:
        sections.extend(["### Availability", availability])
    sections.append("## Before you submit")
    before_lines = [f"- {str(item).strip()}" for item in before if str(item).strip()]
    if before_lines:
        sections.append("\n".join(before_lines))
    path = outdir / "Application Answers.md"
    write_text(path, "\n\n".join(sections).strip() + "\n")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description="Render the final CV and cover letter into clean, submission-ready PDFs.")
    parser.add_argument("--json", dest="json_path", required=True, help="cv.json with the six template fields.")
    parser.add_argument("--outdir", help="Application root. Defaults to the folder above _work when the JSON is in _work.")
    parser.add_argument("--workdir", help="Working directory. Default: <outdir>/_work.")
    parser.add_argument("--finaldir", help="Final directory. Default: <outdir>/Final.")
    parser.add_argument("--cover", help="Plain-text cover letter.")
    parser.add_argument("--answers", help="answers.json with why, tell, salary, availability and optional before list.")
    parser.add_argument("--pdf", action="store_true", help="Print the final PDFs with headless Chrome or Edge.")
    parser.add_argument("--highlight-keywords", action="store_true", help="Bold job keywords in the working preview. Off for the submitted PDFs.")
    parser.add_argument("--name", help="Candidate name for filenames and PDF metadata.")
    parser.add_argument("--quiet", action="store_true", help="Only print warnings and errors.")
    args = parser.parse_args()

    json_path = Path(args.json_path)
    if args.outdir:
        out = Path(args.outdir)
    else:
        out = json_path.parent.parent if json_path.parent.name == "_work" else json_path.parent
    work = Path(args.workdir) if args.workdir else out / "_work"
    final = Path(args.finaldir) if args.finaldir else out / "Final"
    work.mkdir(parents=True, exist_ok=True)
    final.mkdir(parents=True, exist_ok=True)

    try:
        data = json.loads(read_text(json_path))
    except json.JSONDecodeError as exc:
        print(f"Could not parse {json_path}: {exc}", file=sys.stderr)
        return 2
    if not isinstance(data, dict):
        print(f"{json_path} must contain a JSON object.", file=sys.stderr)
        return 2

    css = load_css(SKILL_ROOT)
    cv_text = build_cv_text(data)
    name = args.name or parse_contact(str(data.get("contact", "") or "")).get("name", "") or "Candidate"
    name = display_name(name)
    safe_name = safe_filename(name)

    cv_txt = write_text(work / "cv.txt", cv_text)
    cv_html = write_text(
        work / "cv.html",
        html_document(
            render_cv_html(data, highlight_keywords=args.highlight_keywords),
            f"{name} CV",
            css,
        ),
    )
    written = [cv_txt, cv_html]

    cover_text = ""
    cover_html = None
    if args.cover:
        cover_path = Path(args.cover)
        cover_text = read_text(cover_path)
        if cover_path.resolve() != (work / "cover-letter.txt").resolve():
            write_text(work / "cover-letter.txt", cover_text)
        cover_html = write_text(
            work / "cover-letter.html",
            html_document(
                render_cover_html(
                    cover_text,
                    data.get("keywords") if isinstance(data.get("keywords"), list) else [],
                    highlight_keywords=args.highlight_keywords,
                ),
                f"{name} Cover Letter",
                css,
                cover=True,
            ),
        )
        written.append(cover_html)

    if not args.quiet:
        for path in written:
            print(f"wrote {path}")

    if args.pdf:
        for old_name in ("cv.pdf", "cover-letter.pdf", f"{safe_name} - CV.pdf", f"{safe_name} - Cover Letter.pdf"):
            old = final / old_name
            if old.exists():
                old.unlink()
        for pattern in ("* - CV.pdf", "* - Cover Letter.pdf"):
            for old in final.glob(pattern):
                old.unlink()

        cv_pdf = final / f"{safe_name} - CV.pdf"
        ok, detail = print_pdf(cv_html, cv_pdf)
        if not ok:
            print(f"CV PDF error: {detail}", file=sys.stderr)
            return 1
        ok, detail = clean_pdf_metadata(cv_pdf, f"{name} - CV", name, "Curriculum Vitae")
        if not ok:
            print(f"CV metadata error: {detail}", file=sys.stderr)
            return 1
        cv_pages = pdf_page_count(cv_pdf)
        if not args.quiet:
            print(f"wrote {cv_pdf}" + (f" ({cv_pages} page{'s' if cv_pages != 1 else ''})" if cv_pages else ""))
        if cv_pages and cv_pages > 1:
            print(f"WARNING: {cv_pdf.name} is {cv_pages} pages. Trim the CV before sending.", file=sys.stderr)

        if cover_html:
            cover_pdf = final / f"{safe_name} - Cover Letter.pdf"
            ok, detail = print_pdf(cover_html, cover_pdf)
            if not ok:
                print(f"Cover letter PDF error: {detail}", file=sys.stderr)
                return 1
            ok, detail = clean_pdf_metadata(cover_pdf, f"{name} - Cover Letter", name, "Cover Letter")
            if not ok:
                print(f"Cover letter metadata error: {detail}", file=sys.stderr)
                return 1
            cover_pages = pdf_page_count(cover_pdf)
            if not args.quiet:
                print(f"wrote {cover_pdf}" + (f" ({cover_pages} page{'s' if cover_pages != 1 else ''})" if cover_pages else ""))
            if cover_pages and cover_pages > 1:
                print(f"WARNING: {cover_pdf.name} is {cover_pages} pages. Keep the cover letter to one page.", file=sys.stderr)

    if args.answers:
        if not args.cover:
            print("--answers needs --cover so the copy-paste letter is included.", file=sys.stderr)
            return 2
        try:
            answers = json.loads(read_text(args.answers))
        except json.JSONDecodeError as exc:
            print(f"Could not parse {args.answers}: {exc}", file=sys.stderr)
            return 2
        if not isinstance(answers, dict):
            print(f"{args.answers} must contain a JSON object.", file=sys.stderr)
            return 2
        answers_path = write_answers(out, name, data, cv_text, cover_text, answers)
        if not args.quiet:
            print(f"wrote {answers_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
