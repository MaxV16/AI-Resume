#!/usr/bin/env python3
"""Render a tailored CV and cover letter to the app's styled HTML and PDF."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cvlib import (
    build_cv_text,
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Render cv.json (and optionally a cover letter) to HTML and PDF.")
    parser.add_argument("--json", dest="json_path", required=True, help="cv.json with the six template fields.")
    parser.add_argument("--outdir", default=".", help="Directory for cv.txt, cv.html, cover-letter.html and PDFs.")
    parser.add_argument("--cover", help="Plain-text cover letter to render.")
    parser.add_argument("--pdf", action="store_true", help="Also print PDFs with headless Chrome or Edge.")
    parser.add_argument("--title", help="Override the document title.")
    parser.add_argument("--quiet", action="store_true", help="Only print warnings and errors.")
    args = parser.parse_args()

    try:
        data = json.loads(read_text(args.json_path))
    except json.JSONDecodeError as exc:
        print(f"Could not parse {args.json_path}: {exc}", file=sys.stderr)
        return 2
    if not isinstance(data, dict):
        print(f"{args.json_path} must contain a JSON object.", file=sys.stderr)
        return 2

    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    css = load_css(SKILL_ROOT)
    cv_text = build_cv_text(data)
    name = parse_contact(str(data.get("contact", "") or "")).get("name", "") or "CV"
    title = args.title or name

    cv_txt = write_text(out / "cv.txt", cv_text)
    cv_html = write_text(out / "cv.html", html_document(render_cv_html(data), f"{title} CV", css))
    written = [cv_txt, cv_html]

    cover_txt_path = Path(args.cover) if args.cover else None
    cover_html = None
    if cover_txt_path:
        cover_text = read_text(cover_txt_path)
        keywords = data.get("keywords") if isinstance(data.get("keywords"), list) else []
        keywords = [str(k) for k in keywords if str(k).strip()]
        cover_html = write_text(
            out / "cover-letter.html",
            html_document(render_cover_html(cover_text, keywords), f"{title} Cover Letter", css, cover=True),
        )
        written.append(cover_html)

    if not args.quiet:
        for path in written:
            print(f"wrote {path}")

    if args.pdf:
        ok, detail = print_pdf(cv_html, out / "cv.pdf")
        if not ok:
            print(f"CV PDF error: {detail}", file=sys.stderr)
            return 1
        pages = pdf_page_count(out / "cv.pdf")
        if not args.quiet:
            print(f"wrote {out / 'cv.pdf'}" + (f" ({pages} page{'s' if pages != 1 else ''})" if pages else ""))
        if pages and pages > 1:
            print(f"WARNING: cv.pdf is {pages} pages. Trim the CV or reduce the font size before sending.", file=sys.stderr)

        if cover_html:
            ok, detail = print_pdf(cover_html, out / "cover-letter.pdf")
            if not ok:
                print(f"Cover letter PDF error: {detail}", file=sys.stderr)
                return 1
            pages = pdf_page_count(out / "cover-letter.pdf")
            if not args.quiet:
                print(f"wrote {out / 'cover-letter.pdf'}" + (f" ({pages} page{'s' if pages != 1 else ''})" if pages else ""))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
