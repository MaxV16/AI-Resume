#!/usr/bin/env python3
"""Validate and score a tailored CV against the app's template and ATS rubric."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cvlib import (
    CHAR_LIMIT,
    build_cv_text,
    check_cover,
    read_text,
    report_text,
    validate,
    write_text,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Check a tailored CV, score its ATS match, and list missing keywords.")
    parser.add_argument("--cv", help="Canonical cv.txt file. If omitted, --json is required.")
    parser.add_argument("--json", dest="json_path", help="cv.json with contact/education/techSkills/softSkills/experience/projects/keywords/jobTitle.")
    parser.add_argument("--jd", help="Job description text file.")
    parser.add_argument("--master", help="Master CV text file, used to classify missing keywords as grounded or unsupported.")
    parser.add_argument("--cover", help="Optional cover-letter.txt to check word count, salutation, sign-off and em dashes.")
    parser.add_argument("--out", help="Write the full JSON report to this path.")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Stdout format. Default: text.")
    parser.add_argument("--strict", action="store_true", help="Exit with status 2 when any validation error is found.")
    args = parser.parse_args()

    data = {}
    if args.json_path:
        try:
            data = json.loads(read_text(args.json_path))
        except json.JSONDecodeError as exc:
            print(f"Could not parse {args.json_path}: {exc}", file=sys.stderr)
            return 2
        if not isinstance(data, dict):
            print(f"{args.json_path} must contain a JSON object.", file=sys.stderr)
            return 2

    if args.cv:
        cv_text = read_text(args.cv)
    elif data:
        cv_text = build_cv_text(data)
    else:
        print("Provide --cv or --json so there is a CV to check.", file=sys.stderr)
        return 2

    jd_text = read_text(args.jd) if args.jd else ""
    master_text = read_text(args.master) if args.master else ""

    result = validate(cv_text, data, jd_text, master_text)
    result["char_limit"] = CHAR_LIMIT
    if args.cover:
        result["cover"] = check_cover(
            read_text(args.cover),
            str(data.get("company", "") or ""),
            str(data.get("jobTitle", "") or ""),
        )
    result["all_ok"] = result["ok"] and (not result.get("cover") or result["cover"]["ok"])

    if args.out:
        write_text(args.out, json.dumps(result, indent=2, ensure_ascii=False) + "\n")

    if args.format == "json":
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(report_text(result))

    if args.strict and not result["all_ok"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
