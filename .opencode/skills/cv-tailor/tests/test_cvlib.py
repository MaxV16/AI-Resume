from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from cvlib import (  # noqa: E402
    CHAR_LIMIT,
    build_cv_text,
    calculate_score,
    check_cover,
    extract_job_keywords,
    keyword_grounded_in_master,
    parse_contact,
    parse_cv_text,
    render_contact,
    render_cover_html,
    render_cv_html,
    validate,
)

TESTS = Path(__file__).resolve().parent


def load(name: str) -> str:
    return (TESTS / name).read_text(encoding="utf-8")


DATA = json.loads(load("sample-cv.json"))
MASTER = load("sample-master.txt")
JOB = load("sample-job.txt")


class CvLibTests(unittest.TestCase):
    def test_roundtrip_from_json_to_text_and_back(self):
        text = build_cv_text(DATA)
        fields = parse_cv_text(text)
        for key in ("contact", "education", "techSkills", "softSkills", "experience", "projects"):
            self.assertEqual(fields[key].strip(), DATA[key].strip(), key)

    def test_sample_fits_character_limit(self):
        text = build_cv_text(DATA)
        self.assertLessEqual(len(text.strip()), CHAR_LIMIT)
        self.assertGreater(len(text.strip()), 2400)

    def test_keyword_extraction_finds_role_terms(self):
        keywords = extract_job_keywords(JOB)
        joined = " | ".join(keywords)
        for expected in ("siem", "python", "incident response", "threat detection"):
            self.assertIn(expected, joined)
        for expected in ("aws", "docker"):
            self.assertTrue(any(expected in keyword for keyword in keywords), expected)

    def test_sample_scores_well_and_validates(self):
        text = build_cv_text(DATA)
        result = validate(text, DATA, JOB, MASTER)
        self.assertTrue(result["ok"], result["errors"])
        self.assertGreaterEqual(result["score"]["score"], 85)
        self.assertEqual(result["errors"], [])

    def test_score_uses_ai_keywords(self):
        text = build_cv_text(DATA)
        score = calculate_score(text, JOB, DATA, MASTER)
        self.assertEqual(score["matched"], score["total"])
        self.assertEqual(score["weighted_coverage"], 1.0)
        self.assertGreaterEqual(score["score"], 85)

    def test_grounding_classification(self):
        self.assertTrue(keyword_grounded_in_master("Python", MASTER))
        self.assertTrue(keyword_grounded_in_master("incident response", MASTER))
        self.assertFalse(keyword_grounded_in_master("Kubernetes", MASTER))
        self.assertFalse(keyword_grounded_in_master("vulnerability management", MASTER))

    def test_contact_parsing_and_rendering(self):
        parsed = parse_contact(DATA["contact"])
        self.assertEqual(parsed["name"], "ALEX MORGAN")
        self.assertEqual(parsed["email"], "alex.morgan@example.com")
        self.assertTrue(parsed["linkedin"].startswith("linkedin.com"))
        html = render_contact(DATA["contact"])
        self.assertIn("ALEX MORGAN", html)
        self.assertIn("linkedin.com/in/alexmorgan", html)

    def test_cv_html_uses_template_sections(self):
        html = render_cv_html(DATA)
        for heading in ("Education", "Skills", "Technical Skills", "Soft Skills", "Professional Experience", "Projects"):
            self.assertIn(heading, html)
        self.assertIn('<p class="bullet">', html)
        self.assertIn("<strong>SIEM</strong>", html)

    def test_cover_html_marks_salutation(self):
        html = render_cover_html("Dear Hiring Manager,\n\nI use Python and SIEM.\n\nSincerely,\nAlex", DATA["keywords"])
        self.assertIn('class="salutation"', html)
        self.assertIn("<strong>Python</strong>", html)

    def test_cover_check_passes_sample(self):
        cover = load("sample-cover.txt")
        result = check_cover(cover, DATA["company"], DATA["jobTitle"])
        self.assertTrue(result["ok"], result["errors"])
        self.assertLessEqual(result["words"], 350)
        self.assertGreaterEqual(result["words"], 120)

    def test_cover_check_catches_em_dash(self):
        result = check_cover("Dear Hiring Manager,\n\nI built things \u2014 fast.\n\nSincerely,\nAlex", "Example Bank", "Security Analyst")
        self.assertTrue(any("Em dash" in e for e in result["errors"]))

    def test_em_dash_is_an_error(self):
        text = build_cv_text(DATA).replace("-", "\u2014", 1)
        result = validate(text, DATA, JOB, MASTER)
        self.assertTrue(any("Em dash" in e for e in result["errors"]))

    def test_over_limit_is_an_error(self):
        data = copy.deepcopy(DATA)
        data["experience"] = data["experience"] + "\n- " + ("x" * 3000)
        result = validate(build_cv_text(data), data, JOB, MASTER)
        self.assertTrue(any("characters" in e for e in result["errors"]))

    def test_every_role_needs_a_bullet(self):
        data = copy.deepcopy(DATA)
        data["experience"] = "Security Analyst, Example Bank\n2024 - Present, Dublin, Ireland\n\nIT Support Intern, Example Retail\n2023 - 2024, Cork, Ireland\n- Resolved tickets."
        result = validate(build_cv_text(data), data, JOB, MASTER)
        self.assertTrue(any("no bullets" in e for e in result["errors"]))

    def test_role_title_stuffing_is_an_error(self):
        data = copy.deepcopy(DATA)
        data["jobTitle"] = "Graduate Software Engineer"
        data["experience"] = data["experience"].replace(
            "Built detection rules", "Built software engineering detection rules", 1
        )
        result = validate(build_cv_text(data), data, JOB, MASTER)
        self.assertTrue(any("Role phrase" in e for e in result["errors"]), result["errors"])

    def test_missing_section_is_an_error(self):
        data = copy.deepcopy(DATA)
        data["projects"] = ""
        result = validate(build_cv_text(data), data, JOB, MASTER)
        self.assertTrue(any("Projects section is empty" in e for e in result["errors"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
