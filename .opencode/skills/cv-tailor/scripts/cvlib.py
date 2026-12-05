"""Core library for the cv-tailor skill.

This mirrors the AI Resume Builder web app: the same strict template, the same
2,851 character budget, and the same ATS heuristic. The agent writes the
content, these helpers enforce and score it.
"""

from __future__ import annotations

import html
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

from jd_wordlists import ALLOW_WORDS, NAV_WORDS, STOP_WORDS

CHAR_LIMIT = 2851
A4_CHARS_PER_PAGE = 3200

SECTION_HEADINGS = ("EDUCATION", "SKILLS", "PROFESSIONAL EXPERIENCE", "PROJECTS")
BANNED_HEADINGS = ("PROFILE", "SUMMARY", "OBJECTIVE", "ACHIEVEMENTS", "REFEREES", "REFERENCES")

STRONG_VERBS = (
    "built", "developed", "led", "automated", "optimized", "designed", "implemented",
    "created", "managed", "improved", "delivered", "launched", "engineered",
    "architected", "streamlined", "reduced", "increased", "integrated", "monitored",
    "resolved", "migrated", "deployed", "collaborated", "presented", "mentored",
    "supported", "maintained",
)

METRIC_RE = re.compile(r"\d+%|\b\d+\+|\$\d+|\b\d+x\b|\b\d+\.\d+%")

CUT_MARKERS_RE = re.compile(
    r"\b(related jobs|similar jobs|you may also like|sectors|share this job|report job|"
    r"report this job|employer info|employer information|featured jobs|featured employers|"
    r"join gradireland|sign up|about us|follow us|copyright|privacy policy|terms of use|"
    r"applicant privacy)\b",
    re.I,
)

ROLE_RE = re.compile(
    r"\b(engineer|developer|analyst|administrator|graduate|intern|internship|consultant|"
    r"manager|technician|specialist|associate|architect|scientist|designer|officer|"
    r"coordinator|lead|programmer|tester|support|operations|management|security|cloud|"
    r"network|data|identity|access|teacher|lecturer|tutor|nurse|doctor|pharmacist|"
    r"therapist|counsellor|accountant|auditor|bookkeeper|actuary|banker|economist|"
    r"marketer|marketing|sales|executive|assistant|advisor|adviser|recruiter|writer|"
    r"editor|journalist|copywriter|lawyer|solicitor|paralegal|researcher|professor|"
    r"supervisor|director|strategist|planner|buyer|merchandiser|producer|artist|"
    r"photographer|chef|mechanic|electrician|plumber|surveyor|geologist|chemist|"
    r"biologist|physicist|driver|operator|clerk|finance|financial|worker)\b",
    re.I,
)

TITLE_SKIP_RE = re.compile(
    r"^(apply|add|follow|share|report|jobs|job|advice|employers|events|study|search|log|"
    r"post|view|save|show|hide|back|next|previous|filter|sort|featured|related|about|"
    r"legal|privacy|terms|cookies|accessibility|guides|publications|recruitment|awards|"
    r"course|menu|home)\b",
    re.I,
)

TITLE_FILLER = {
    "and", "the", "for", "with", "team", "teams", "our", "your", "their", "this", "that",
    "you", "will", "are", "role", "job", "position", "apply", "part", "within", "across",
    "based", "new", "all", "who", "has", "have", "looking", "join", "it", "is", "to", "of",
    "in", "on", "at", "be", "as", "or", "by", "an", "a",
}

SOFT_STOP = {
    "that", "this", "with", "from", "into", "through", "across", "within", "your", "their",
    "strong", "clear", "good", "well", "also", "such", "using", "used", "able", "ability",
    "skills", "skill", "work", "working", "level", "based",
}


# ---------------------------------------------------------------------------
# Basic text helpers
# ---------------------------------------------------------------------------


def js_round(value: float) -> int:
    """Match JavaScript Math.round for non-negative values."""
    return int(math.floor(value + 0.5))


def read_text(path: str | Path) -> str:
    p = Path(path)
    for encoding in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            return p.read_text(encoding=encoding)
        except UnicodeError:
            continue
    return p.read_text(encoding="utf-8", errors="replace")


def write_text(path: str | Path, text: str) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")
    return p


def normalize_space(text: str) -> str:
    return re.sub(r"[ \t]+", " ", text).strip()


def clean_heading(line: str) -> str:
    return line.strip().lstrip("#").strip().rstrip(":").strip().upper()


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return slug or "role"


# ---------------------------------------------------------------------------
# Canonical template
# ---------------------------------------------------------------------------


def build_cv_text(data: dict) -> str:
    """Build the app's canonical plain-text CV, including heading blank lines."""
    sections = [
        str(data.get("contact", "") or "").strip(),
        "EDUCATION",
        str(data.get("education", "") or "").strip(),
        "SKILLS",
        "Technical Skills",
        str(data.get("techSkills", "") or "").strip(),
        "Soft Skills",
        str(data.get("softSkills", "") or "").strip(),
        "PROFESSIONAL EXPERIENCE",
        str(data.get("experience", "") or "").strip(),
        "PROJECTS",
        str(data.get("projects", "") or "").strip(),
    ]
    return "\n\n".join(s for s in sections if s)


def parse_cv_text(text: str) -> dict:
    """Split canonical CV text into the six template fields."""
    fields = {
        "contact": [],
        "education": [],
        "techSkills": [],
        "softSkills": [],
        "experience": [],
        "projects": [],
    }
    state = "contact"
    skill_part = None

    for raw in text.splitlines():
        line = raw.rstrip()
        heading = clean_heading(line) if line.strip() else ""
        if heading in SECTION_HEADINGS:
            state = {
                "EDUCATION": "education",
                "SKILLS": "skills",
                "PROFESSIONAL EXPERIENCE": "experience",
                "PROJECTS": "projects",
            }[heading]
            skill_part = None
            continue
        if heading == "EXPERIENCE":
            state = "experience"
            skill_part = None
            continue
        if state == "skills":
            if heading == "TECHNICAL SKILLS":
                skill_part = "techSkills"
                continue
            if heading == "SOFT SKILLS":
                skill_part = "softSkills"
                continue
            if not skill_part:
                skill_part = "techSkills"
            fields[skill_part].append(line)
        else:
            fields[state].append(line)

    return {k: "\n".join(v).strip("\n") for k, v in fields.items()}


def build_from_json(data: dict, out_dir: str | Path) -> tuple[Path, Path]:
    """Write canonical cv.txt and cv.html. Returns (txt_path, html_path)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cv_text = build_cv_text(data)
    txt_path = write_text(out / "cv.txt", cv_text)
    html_path = write_text(out / "cv.html", render_cv_html(data))
    return txt_path, html_path


# ---------------------------------------------------------------------------
# Contact parsing and entry parsing
# ---------------------------------------------------------------------------


def parse_contact(contact_text: str) -> dict:
    lines = [l.strip() for l in contact_text.splitlines() if l.strip()]
    name = lines[0] if lines else ""
    tokens: list[str] = []
    for line in lines[1:]:
        for part in line.split("|"):
            cleaned = re.sub(
                r"^(email|e-mail|phone|tel|mobile|location|address|linkedin|github|portfolio|website)\s*:\s*",
                "",
                part.strip(),
                flags=re.I,
            ).strip()
            if cleaned:
                tokens.append(cleaned)

    email = phone = location = github = linkedin = ""
    for token in tokens:
        if not email and "@" in token:
            email = token
            continue
        if not github and re.search(r"github", token, re.I):
            github = token
            continue
        if not linkedin and re.search(r"linkedin", token, re.I):
            linkedin = token
            continue
        digits = sum(ch.isdigit() for ch in token)
        if not phone and digits >= 7 and not re.search(r"[a-z]{4,}", token, re.I):
            phone = token
            continue
        if not location:
            location = token
    return {"name": name, "email": email, "phone": phone, "location": location, "github": github, "linkedin": linkedin}


def parse_entries(text: str) -> list[dict]:
    """Mirror the app's parseEntryBlocks: title, optional meta, bullets."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    entries: list[dict] = []
    i = 0
    while i < len(lines):
        if lines[i].startswith("-"):
            i += 1
            continue
        title = lines[i]
        i += 1
        meta = ""
        if i < len(lines) and not lines[i].startswith("-"):
            meta = lines[i]
            i += 1
        bullets: list[str] = []
        while i < len(lines) and lines[i].startswith("-"):
            bullets.append(lines[i][1:].strip())
            i += 1
        entries.append({"title": title, "meta": meta, "bullets": bullets})
    return entries


def split_top_level_comma(text: str) -> tuple[str, str]:
    depth = 0
    for i, ch in enumerate(text):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            return text[:i].strip(), text[i + 1:].strip()
    return text.strip(), ""


# ---------------------------------------------------------------------------
# Job description keyword extraction and grounding
# ---------------------------------------------------------------------------


def extract_job_keywords(job_text: str) -> list[str]:
    if not job_text or not job_text.strip():
        return []
    cut = CUT_MARKERS_RE.search(job_text)
    if cut and cut.start() > 200:
        job_text = job_text[: cut.start()]

    def is_stop(word: str) -> bool:
        if word in ALLOW_WORDS:
            return False
        return len(word) < 3 or word.isdigit() or word in STOP_WORDS or word in NAV_WORDS

    lower = job_text.lower()
    cleaned = re.sub(r"[^a-z0-9+#\s]", " ", lower)
    raw_words = cleaned.split()
    counts: dict[str, int] = {}

    def bump(term: str) -> None:
        if term:
            counts[term] = counts.get(term, 0) + 1

    for word in raw_words:
        if not is_stop(word):
            bump(word)

    sentences = re.split(r"[.!?;\n]+", re.sub(r"[^a-z0-9+#.\s!?;]", " ", lower))
    for sentence in sentences:
        run: list[str] = []

        def flush(run: list[str] = run) -> None:
            for i in range(len(run)):
                if i + 1 < len(run):
                    bump(run[i] + " " + run[i + 1])
                if i + 2 < len(run):
                    bump(run[i] + " " + run[i + 1] + " " + run[i + 2])
            run.clear()

        for word in sentence.split():
            if is_stop(word):
                flush()
            else:
                run.append(word)
        flush()

    return [
        term
        for term, _ in sorted(
            counts.items(),
            key=lambda item: (-item[1], -len(item[0].split()), -len(item[0])),
        )[:30]
    ]


def keyword_grounded_in_master(keyword: str, master_text: str) -> bool:
    lower = (master_text or "").lower()
    if not lower:
        return False

    def stem(word: str) -> str:
        if len(word) > 4:
            word = re.sub(r"ies$", "y", word)
            word = re.sub(r"s$", "", word)
        return word

    parts = [p for p in keyword.lower().split() if len(p) >= 3]
    if not parts:
        return False
    return all(p in lower or stem(p) in lower for p in parts)


def extract_job_title(job_text: str) -> list[str]:
    if not job_text or not job_text.strip():
        return []
    lines = [l.strip() for l in job_text.splitlines() if l.strip()]
    title_line = ""
    for line in lines:
        words = line.split()
        if len(words) < 2 or len(words) > 14:
            continue
        if TITLE_SKIP_RE.search(line):
            continue
        if not ROLE_RE.search(line):
            continue
        title_line = line
        break
    if not title_line:
        for line in lines:
            words = line.split()
            if len(words) < 2 or len(words) > 14:
                continue
            if TITLE_SKIP_RE.search(line):
                continue
            if re.search(r"[.!?]$", line):
                continue
            meaningful = [
                w for w in words
                if re.sub(r"[^a-z0-9+#]", "", w.lower()) not in TITLE_FILLER
            ]
            if len(meaningful) >= 2:
                title_line = line
                break
    if not title_line:
        return []
    terms = [
        w
        for w in re.sub(r"[^a-z0-9+#\s]", " ", title_line.lower()).split()
        if len(w) >= 2 and w not in TITLE_FILLER
    ]
    return list(dict.fromkeys(terms))[:8]


def hit(text: str, term: str) -> bool:
    t = (term or "").strip().lower()
    if not t:
        return False
    if t in text:
        return True
    if " " in t:
        parts = [p for p in re.split(r"\s+", t) if len(p) >= 3]
        return bool(parts) and all(p in text for p in parts)
    return False


def keyword_coverage(cv_text: str, keywords: list[str]) -> dict:
    lower = cv_text.lower()
    matched = 0
    total = 0
    missing: list[str] = []
    matched_weight = 0
    total_weight = 0
    for kw in keywords:
        term = str(kw).strip()
        if not term:
            continue
        weight = max(1, len(term.split()))
        total += 1
        total_weight += weight
        if hit(lower, term):
            matched += 1
            matched_weight += weight
        else:
            missing.append(term)
    return {
        "matched": matched,
        "total": total,
        "missing": missing,
        "coverage": (matched / total) if total else 0.0,
        "weighted_coverage": (matched_weight / total_weight) if total_weight else 0.0,
    }


# ---------------------------------------------------------------------------
# ATS score
# ---------------------------------------------------------------------------


def calculate_score(cv_text: str, job_text: str, data: dict | None = None, master_text: str = "") -> dict:
    data = data or {}
    fields = parse_cv_text(cv_text)
    contact = data.get("contact") or fields["contact"]
    lower_cv = cv_text.lower()

    data_keywords = data.get("keywords")
    if isinstance(data_keywords, list) and data_keywords:
        keywords = [str(k).strip() for k in data_keywords if str(k).strip()]
    else:
        keywords = extract_job_keywords(job_text) if job_text.strip() else []

    total = len(keywords)
    total_w = sum(max(1, len(k.split())) for k in keywords)
    skills_text = (fields["techSkills"] + " " + fields["softSkills"]).lower()
    exp_text = (fields["experience"] + " " + fields["projects"]).lower()

    matched = 0
    matched_w = 0
    skills_hits = 0
    exp_hits = 0
    for kw in keywords:
        weight = max(1, len(kw.split()))
        if hit(lower_cv, kw):
            matched += 1
            matched_w += weight
        if hit(skills_text, kw):
            skills_hits += weight
        if hit(exp_text, kw):
            exp_hits += weight

    parts: list[dict] = []

    kw_pts = 0
    if job_text.strip() and total_w:
        kw_pts = js_round(30 * min(1, (matched_w / total_w) / 0.75))
    parts.append({
        "label": "Keyword Match",
        "points": kw_pts,
        "max": 30,
        "note": f"{matched}/{total} terms" if total else "add a job description",
    })

    se_pts = 0
    if job_text.strip() and total_w:
        placed = skills_hits + exp_hits
        se_pts = js_round(20 * min(1, placed / (2 * total_w)))
    parts.append({
        "label": "Skills + Experience",
        "points": se_pts,
        "max": 20,
        "note": "keywords proven in context" if job_text.strip() else "add a job description",
    })

    active_title = str(data.get("jobTitle", "") or "").strip()
    title_words = extract_job_title(active_title or job_text)
    title_hits = sum(1 for w in title_words if w in lower_cv)
    title_pts = js_round(15 * (title_hits / len(title_words))) if title_words else 0
    parts.append({
        "label": "Job Title Match",
        "points": title_pts,
        "max": 15,
        "note": f"{title_hits}/{len(title_words)} title terms" if title_words else "add a job description",
    })

    metrics = len(METRIC_RE.findall(exp_text))
    q_pts = 15 if metrics >= 4 else 10 if metrics >= 2 else 5 if metrics >= 1 else 0
    parts.append({
        "label": "Quantified Impact",
        "points": q_pts,
        "max": 15,
        "note": f"{metrics} numbers in experience",
    })

    verbs = len(re.findall(r"\b(" + "|".join(STRONG_VERBS) + r")\b", lower_cv, re.I))
    v_pts = 10 if verbs >= 6 else 6 if verbs >= 3 else 3 if verbs >= 1 else 0
    parts.append({
        "label": "Action Verbs",
        "points": v_pts,
        "max": 10,
        "note": f"{verbs} strong verbs",
    })

    structure = 0
    headings = len(re.findall(r"education|skills|professional experience|experience|projects", lower_cv))
    if headings >= 4:
        structure += 5
    elif headings >= 2:
        structure += 3
    contact_lines = [l for l in contact.splitlines() if l.strip()]
    if "@" in contact and re.search(r"\b\d{7,}\b", contact) and len(contact_lines) >= 3:
        structure += 4
    structure = min(structure, 10)
    parts.append({"label": "Structure & Contact", "points": structure, "max": 10, "note": ""})

    jd_active = bool((job_text.strip() and total) or (isinstance(data_keywords, list) and data_keywords))
    visible_parts = parts if jd_active else [
        p for p in parts if p["label"] in ("Quantified Impact", "Action Verbs", "Structure & Contact")
    ]
    raw = sum(p["points"] for p in visible_parts)
    max_possible = 100 if jd_active else 35
    score = max(0, min(100, js_round(raw / max_possible * 100)))

    coverage = keyword_coverage(cv_text, keywords)
    grounded = [k for k in coverage["missing"] if keyword_grounded_in_master(k, master_text)]
    unsupported = [k for k in coverage["missing"] if k not in grounded]

    return {
        "score": score,
        "parts": visible_parts,
        "matched": matched,
        "total": total,
        "missing": coverage["missing"],
        "grounded_missing": grounded,
        "unsupported_missing": unsupported,
        "coverage": coverage["coverage"],
        "weighted_coverage": coverage["weighted_coverage"],
        "keywords": keywords,
        "char_count": len(cv_text.strip()),
        "char_limit": CHAR_LIMIT,
    }


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def _word_count(line: str) -> int:
    return len(re.findall(r"[A-Za-z0-9+#.'-]+", line))


def _signature(line: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", line.lower())
    return {w for w in words if len(w) >= 4 and w not in SOFT_STOP}


def _role_phrases(job_title: str) -> list[str]:
    base = [
        "software engineering", "software engineer", "graduate programme", "graduate program",
        "graduate scheme", "graduate role", "graduate position", "it graduate", "internship programme",
    ]
    phrases = set(base)
    tokens = re.findall(r"[a-z0-9]+", (job_title or "").lower())
    for n in (2, 3):
        for i in range(0, len(tokens) - n + 1):
            phrases.add(" ".join(tokens[i:i + n]))
    return sorted(phrases)


def validate(
    cv_text: str,
    data: dict | None = None,
    job_text: str = "",
    master_text: str = "",
) -> dict:
    data = data or {}
    fields = parse_cv_text(cv_text)
    errors: list[str] = []
    warnings: list[str] = []

    char_count = len(cv_text.strip())
    if char_count > CHAR_LIMIT:
        errors.append(f"CV is {char_count} characters; trim at least {char_count - CHAR_LIMIT} to reach the {CHAR_LIMIT} limit.")
    elif char_count < 2400:
        warnings.append(f"CV is only {char_count} characters; the app targets 2700 to {CHAR_LIMIT} to fill one A4 page.")

    lines = [l.strip() for l in cv_text.splitlines() if l.strip()]
    headings = [clean_heading(l) for l in lines]
    for required in ("EDUCATION", "SKILLS", "PROFESSIONAL EXPERIENCE", "PROJECTS"):
        if required not in headings:
            errors.append(f"Missing required section heading: {required}.")
    for sub in ("TECHNICAL SKILLS", "SOFT SKILLS"):
        if sub not in headings:
            errors.append(f"Missing required skills subheading: {sub.title()}.")
    for heading in headings:
        if heading in BANNED_HEADINGS:
            errors.append(f"Remove the {heading.title()} section; the template has no profile, summary, objective, achievements or referees.")
    if any(l.startswith("#") for l in lines):
        warnings.append("Canonical cv.txt should use plain section headings, not markdown '#' headings.")
    if "\u2014" in cv_text:
        errors.append("Em dash found (U+2014). Replace it with a hyphen or comma.")
    if "\u2013" in cv_text:
        warnings.append("En dash found. Prefer a plain hyphen for consistency.")

    contact_lines = [l for l in fields["contact"].splitlines() if l.strip()]
    if not contact_lines:
        errors.append("Contact block is empty.")
    else:
        if len(contact_lines) < 3:
            warnings.append("Contact block should have at least three lines: name, phone/email, location.")
        if not re.search(r"[^@\s]+@[^@\s]+\.[^@\s]+", fields["contact"]):
            errors.append("Contact block has no valid email address.")
        phone_digits = len(re.sub(r"\D", "", fields["contact"]))
        if phone_digits < 7:
            warnings.append("Contact block has no phone number with at least seven digits.")
        name = contact_lines[0]
        if name != name.upper():
            warnings.append("The name line should be in capitals to match the template.")

    education_lines = [l for l in fields["education"].splitlines() if l.strip()]
    if not education_lines:
        errors.append("Education section is empty.")
    elif len([l for l in education_lines if not l.startswith("-")]) < 2:
        warnings.append("Education should have a degree/institution line and a years/location line.")
    if education_lines and not any(l.startswith("-") for l in education_lines):
        warnings.append("Education has no bullet lines; add grade, relevant modules or activities where true.")

    tech_lines = [l.strip().lstrip("-*• ").strip() for l in fields["techSkills"].splitlines() if l.strip()]
    if not tech_lines:
        errors.append("Technical Skills section is empty.")
    elif len(tech_lines) < 4:
        warnings.append(f"Technical Skills has {len(tech_lines)} lines; the template expects 4 to 5.")
    elif len(tech_lines) > 5:
        warnings.append(f"Technical Skills has {len(tech_lines)} lines; the template expects 4 to 5.")
    seen_items: dict[str, str] = {}
    for line in tech_lines:
        if ":" not in line or not line.split(":", 1)[0].strip():
            warnings.append(f"Technical Skills line has no skill-area label: {line[:60]}")
        if line.endswith("."):
            warnings.append(f"Technical Skills line looks like a sentence: {line[:60]}")
        body = line.split(":", 1)[1] if ":" in line else line
        for item in body.split(","):
            key = normalize_space(item).lower()
            if not key:
                continue
            if key in seen_items:
                errors.append(f"Duplicate technical skill '{item.strip()}' appears more than once.")
            else:
                seen_items[key] = line

    soft_lines = [l.strip().lstrip("-*• ").strip() for l in fields["softSkills"].splitlines() if l.strip()]
    if len(soft_lines) != 3:
        errors.append(f"Soft Skills must be exactly 3 lines; found {len(soft_lines)}.")
    soft_sigs: list[set[str]] = []
    for line in soft_lines:
        count = _word_count(line)
        if count < 7 or count > 16:
            warnings.append(f"Soft Skills line is {count} words; aim for 8 to 14: {line[:60]}")
        if not line.endswith("."):
            warnings.append(f"Soft Skills line should be a complete sentence ending with a full stop: {line[:60]}")
        sig = _signature(line)
        if any(sig and old and len(sig & old) / min(len(sig), len(old)) >= 0.6 for old in soft_sigs):
            warnings.append(f"Soft Skills line near-duplicates an earlier idea: {line[:60]}")
        soft_sigs.append(sig)

    entries = parse_entries(fields["experience"])
    if not entries:
        errors.append("Professional Experience has no role entries.")
    for index, entry in enumerate(entries):
        if not entry["bullets"]:
            errors.append(f"Role '{entry['title']}' has no bullets; every role needs at least one.")
        if "," not in entry["title"]:
            warnings.append(f"Role header should be 'Job Title, Company': {entry['title']}")
        if not entry["meta"]:
            warnings.append(f"Role '{entry['title']}' has no dates/location line.")
        elif not re.search(r"\d", entry["meta"]) and "present" not in entry["meta"].lower():
            warnings.append(f"Role '{entry['title']}' dates line has no year: {entry['meta']}")
        bullet_count = len(entry["bullets"])
        if index == 0:
            if bullet_count < 4:
                warnings.append(f"Most relevant role '{entry['title']}' has {bullet_count} bullets; aim for 4 to 6.")
            elif bullet_count > 6:
                warnings.append(f"Most relevant role '{entry['title']}' has {bullet_count} bullets; keep 4 to 6.")
        elif bullet_count > 3:
            warnings.append(f"Role '{entry['title']}' has {bullet_count} bullets; keep clearly relevant roles to 2 to 3.")
    bullet_seen: set[str] = set()
    for entry in entries:
        for bullet in entry["bullets"]:
            key = normalize_space(re.sub(r"[^a-z0-9 ]", " ", bullet.lower()))
            if key in bullet_seen:
                warnings.append(f"Duplicate experience bullet: {bullet[:70]}")
            bullet_seen.add(key)

    project_entries = parse_entries(fields["projects"])
    if not project_entries:
        errors.append("Projects section is empty; choose the single most relevant project.")
    elif len(project_entries) > 1:
        warnings.append(f"Projects has {len(project_entries)} entries; use the single most relevant project.")
    for entry in project_entries:
        if not entry["bullets"]:
            errors.append(f"Project '{entry['title']}' has no bullets.")
        elif len(entry["bullets"]) > 2:
            warnings.append(f"Project '{entry['title']}' has {len(entry['bullets'])} bullets; keep 1 to 2.")

    score_report = calculate_score(cv_text, job_text, data, master_text)
    if score_report["total"]:
        if score_report["weighted_coverage"] < 0.75:
            warnings.append(
                f"Weighted keyword coverage is {score_report['weighted_coverage']:.0%}; aim for 75% or higher, ideally about 90%."
            )
        lower_cv = cv_text.lower()
        for kw in score_report["keywords"]:
            occurrences = len(re.findall(r"(?<![a-z0-9])" + re.escape(kw.lower()) + r"(?![a-z0-9])", lower_cv))
            if occurrences > 4:
                warnings.append(f"Keyword '{kw}' appears {occurrences} times; avoid keyword stuffing (about 4 maximum).")

    if master_text and job_text:
        master_norm = normalize_space(re.sub(r"[^a-z0-9 ]", " ", master_text.lower()))
        exp_norm = normalize_space(re.sub(r"[^a-z0-9 ]", " ", fields["experience"].lower() + " " + fields["projects"].lower()))
        active_title = str(data.get("jobTitle", "") or "").strip()
        if not active_title:
            active_title = " ".join(extract_job_title(job_text))
        for phrase in _role_phrases(active_title):
            if phrase in master_norm:
                continue
            parts = [w for w in phrase.split() if len(w) >= 4]
            if parts and all(w in master_norm for w in parts):
                continue
            if re.search(r"\b" + re.escape(phrase) + r"\b", exp_norm):
                errors.append(f"Role phrase '{phrase}' appears in an experience/project bullet but is not supported by the master CV.")

    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "char_count": char_count,
        "char_limit": CHAR_LIMIT,
        "template": {
            "education_lines": len(education_lines),
            "tech_skill_lines": len(tech_lines),
            "soft_skill_lines": len(soft_lines),
            "roles": len(entries),
            "project_entries": len(project_entries),
        },
        "score": score_report,
    }


# ---------------------------------------------------------------------------
# HTML rendering
# ---------------------------------------------------------------------------


def escape_html(text: str) -> str:
    return html.escape(str(text), quote=True)


def contact_url(value: str, domain: str) -> str:
    v = (value or "").strip()
    if not v:
        return ""
    if re.match(r"^https?://", v, re.I):
        return v
    if v.lower().startswith(domain):
        return "https://" + v
    return "https://" + domain + "/" + v.lstrip("/")


CONTACT_ICONS = {
    "email": '<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>',
    "phone": '<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 3h4l2 5-3 1a12 12 0 0 0 5 5l1-3 5 2v4a1 1 0 0 1-1 1A16 16 0 0 1 4 4a1 1 0 0 1 1-1z"/></svg>',
    "location": '<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 21s7-6.5 7-11a7 7 0 1 0-14 0c0 4.5 7 11 7 11z"/><circle cx="12" cy="10" r="2.5"/></svg>',
    "github": '<svg viewBox="0 0 24 24" width="12" height="12" fill="currentColor"><path d="M12 2a10 10 0 0 0-3.16 19.49c.5.09.68-.22.68-.48v-1.72c-2.78.6-3.37-1.34-3.37-1.34-.45-1.16-1.11-1.47-1.11-1.47-.91-.62.07-.6.07-.6 1 .07 1.53 1.03 1.53 1.03.9 1.53 2.36 1.09 2.94.83.09-.65.35-1.09.63-1.34-2.22-.25-4.55-1.11-4.55-4.94 0-1.09.39-1.98 1.03-2.68-.1-.25-.45-1.27.1-2.65 0 0 .84-.27 2.75 1.02a9.5 9.5 0 0 1 5 0c1.91-1.29 2.75-1.02 2.75-1.02.55 1.38.2 2.4.1 2.65.64.7 1.03 1.59 1.03 2.68 0 3.84-2.34 4.68-4.57 4.93.36.31.68.92.68 1.85v2.74c0 .27.18.58.69.48A10 10 0 0 0 12 2z"/></svg>',
    "linkedin": '<svg viewBox="0 0 24 24" width="12" height="12" fill="currentColor"><path d="M4.98 3.5A2.5 2.5 0 1 0 5 8.5a2.5 2.5 0 0 0 0-5zM3 9h4v12H3zM9 9h3.8v1.7h.05c.53-1 1.83-2.05 3.77-2.05C20.4 8.65 21 11 21 14.1V21h-4v-6.1c0-1.45-.03-3.3-2-3.3-2 0-2.3 1.57-2.3 3.2V21H9z"/></svg>',
}


def _keyword_pattern(keywords: list[str]) -> re.Pattern | None:
    parts = [k.strip() for k in keywords if k and k.strip()]
    if not parts:
        return None
    parts = sorted(set(parts), key=len, reverse=True)
    alternatives = "|".join(re.escape(p) for p in parts)
    return re.compile(r"(?<![A-Za-z0-9])(" + alternatives + r")(?![A-Za-z0-9])", re.I)


def bold_keywords(text: str, keywords: list[str]) -> str:
    """Escape text, then bold job keywords and metrics in one safe pass."""
    escaped = escape_html(text)
    metric = r"\b\d+%|\b\d+\+|\$\d+(?:[,\d]*)(?:\.\d+)?[KMB]?|\b\d+x\b|\b\d+\.\d+%"
    parts = [metric]
    parts.extend(re.escape(k.strip()) for k in sorted(set(keywords), key=len, reverse=True) if k.strip())
    if not parts:
        return escaped
    rx = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(parts) + r")(?![A-Za-z0-9])", re.I)
    return rx.sub(lambda m: f"<strong>{m.group(0)}</strong>", escaped)


def format_text(text: str, keywords: list[str], highlight: bool) -> str:
    """Escape text, optionally bolding job keywords for the live preview."""
    return bold_keywords(text, keywords) if highlight else escape_html(text)


def render_contact(contact_text: str) -> str:
    p = parse_contact(contact_text)
    items = []
    if p["email"]:
        items.append(f'<span class="c-item">{CONTACT_ICONS["email"]}{escape_html(p["email"])}</span>')
    if p["phone"]:
        items.append(f'<span class="c-item">{CONTACT_ICONS["phone"]}{escape_html(p["phone"])}</span>')
    if p["location"]:
        items.append(f'<span class="c-item">{CONTACT_ICONS["location"]}{escape_html(p["location"])}</span>')
    if p["github"]:
        items.append(
            f'<span class="c-item">{CONTACT_ICONS["github"]}<a href="{escape_html(contact_url(p["github"], "github.com"))}">{escape_html(p["github"])}</a></span>'
        )
    if p["linkedin"]:
        items.append(
            f'<span class="c-item">{CONTACT_ICONS["linkedin"]}<a href="{escape_html(contact_url(p["linkedin"], "linkedin.com"))}">{escape_html(p["linkedin"])}</a></span>'
        )
    out = '<div class="cv-header">'
    if p["name"]:
        out += f"<h1>{escape_html(p['name'])}</h1>"
    if items:
        out += f'<div class="contact-row">{"".join(items)}</div>'
    out += "</div>"
    return out


def render_education(text: str, keywords: list[str], highlight: bool = False) -> str:
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    out = ""
    idx = 0
    if lines and not lines[0].startswith("-"):
        degree, institution = split_top_level_comma(lines[0])
        out += f'<p class="entry-title"><strong>{escape_html(degree)}</strong>'
        if institution:
            out += f", <em>{escape_html(institution)}</em>"
        out += "</p>"
        idx = 1
    for line in lines[idx:]:
        if line.startswith("-"):
            out += f'<p class="bullet">{format_text(line[1:].strip(), keywords, highlight)}</p>'
        else:
            out += f'<p class="meta">{format_text(line, keywords, highlight)}</p>'
    return out


def render_skill_items(text: str, keywords: list[str], highlight: bool = False) -> str:
    lines = [re.sub(r"^[-*•]\s*", "", l.strip()) for l in text.splitlines() if l.strip()]
    items = []
    for line in lines:
        colon = line.find(":")
        if 0 < colon < 40:
            category = line[:colon].strip()
            value = line[colon + 1:].strip()
            items.append(f"<li><strong>{escape_html(category)}:</strong> {format_text(value, keywords, highlight)}</li>")
        else:
            items.append(f"<li>{format_text(line, keywords, highlight)}</li>")
    return '<ul class="skill-list">' + "".join(items) + "</ul>"


def render_timeline(text: str, keywords: list[str], split_title: bool, highlight: bool = False) -> str:
    entries = parse_entries(text)
    out = []
    for entry in entries:
        if split_title:
            title, company = split_top_level_comma(entry["title"])
            title_html = f"<strong>{escape_html(title)}</strong>"
            if company:
                title_html += f", <em>{escape_html(company)}</em>"
        else:
            title_html = f"<strong>{escape_html(entry['title'])}</strong>"

        dates_html = '<div class="entry-dates"></div>'
        if entry["meta"]:
            meta_parts = [p.strip() for p in entry["meta"].split(",")]
            dates_html = f'<div class="entry-dates">{escape_html(meta_parts[0] if meta_parts else "")}'
            if len(meta_parts) > 1:
                dates_html += f"<br>{escape_html(', '.join(meta_parts[1:]))}"
            dates_html += "</div>"

        bullets = "".join(f"<li>{format_text(b, keywords, highlight)}</li>" for b in entry["bullets"])
        out.append(
            f'<div class="entry">{dates_html}<div class="entry-body"><p class="entry-title">{title_html}</p>'
            + (f"<ul>{bullets}</ul>" if bullets else "")
            + "</div></div>"
        )
    return "".join(out)


def render_cv_html(data: dict, highlight_keywords: bool = False) -> str:
    keywords = data.get("keywords") if isinstance(data.get("keywords"), list) else []
    keywords = [str(k) for k in keywords if str(k).strip()]
    out = render_contact(str(data.get("contact", "") or ""))
    education = str(data.get("education", "") or "").strip()
    if education:
        out += f"<h2>Education</h2>{render_education(education, keywords, highlight_keywords)}"
    tech = str(data.get("techSkills", "") or "").strip()
    soft = str(data.get("softSkills", "") or "").strip()
    if tech or soft:
        out += '<h2>Skills</h2><div class="skills-grid">'
        if tech:
            out += f'<div><h3>Technical Skills</h3>{render_skill_items(tech, keywords, highlight_keywords)}</div>'
        if soft:
            out += f'<div><h3>Soft Skills</h3>{render_skill_items(soft, keywords, highlight_keywords)}</div>'
        out += "</div>"
    experience = str(data.get("experience", "") or "").strip()
    if experience:
        out += f"<h2>Professional Experience</h2>{render_timeline(experience, keywords, True, highlight_keywords)}"
    projects = str(data.get("projects", "") or "").strip()
    if projects:
        out += f"<h2>Projects</h2>{render_timeline(projects, keywords, False, highlight_keywords)}"
    return out


def render_cover_html(cover_text: str, keywords: list[str], highlight_keywords: bool = False) -> str:
    blocks = re.split(r"\n\s*\n", cover_text.strip())
    out = []
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        cls = ' class="salutation"' if re.match(r"^(Dear|Sincerely)", block) else ""
        body = "<br>".join(format_text(line, keywords, highlight_keywords) for line in block.splitlines())
        out.append(f"<p{cls}>{body}</p>")
    return "".join(out)


def html_document(body: str, title: str, css: str, cover: bool = False) -> str:
    cls = ' class="cover"' if cover else ""
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        f"<title>{escape_html(title)}</title>\n<style>{css}</style>\n</head>\n<body{cls}>\n"
        f"{body}\n</body>\n</html>\n"
    )


def load_css(skill_root: Path) -> str:
    css_path = skill_root / "assets" / "cv-print.css"
    return css_path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------


def find_browser() -> str | None:
    import os

    candidates = [
        os.environ.get("CHROME_PATH", ""),
        shutil.which("chrome"),
        shutil.which("google-chrome"),
        shutil.which("google-chrome-stable"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("msedge"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return str(candidate)
    return None


def print_pdf(html_path: str | Path, pdf_path: str | Path) -> tuple[bool, str]:
    browser = find_browser()
    if not browser:
        return False, "No Chrome or Edge executable found. Open cv.html and print to PDF manually."
    html_path = Path(html_path).resolve()
    pdf_path = Path(pdf_path).resolve()
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    if pdf_path.exists():
        pdf_path.unlink()
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        html_path.as_uri(),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except Exception as exc:  # noqa: BLE001 - report the concrete failure
        return False, f"Could not run {browser}: {exc}"
    if not pdf_path.exists() or pdf_path.stat().st_size < 1000:
        detail = (proc.stderr or proc.stdout or "").strip()[-800:]
        return False, f"PDF was not created. {detail}"
    return True, str(pdf_path)


def pdf_page_count(pdf_path: str | Path) -> int | None:
    path = Path(pdf_path)
    if not path.exists():
        return None
    data = path.read_bytes()
    counts = [int(m) for m in re.findall(rb"/Count\s+(\d+)", data)]
    if counts:
        return max(counts)
    pages = re.findall(rb"/Type\s*/Page[^s]", data)
    return len(pages) or None


def clean_pdf_metadata(pdf_path: str | Path, title: str, author: str, subject: str) -> tuple[bool, str]:
    """Replace generator metadata with the candidate's own details.

    Chrome writes HeadlessChrome and Skia/PDF into every PDF. That looks
    machine-generated, so the final document is rewritten with only the
    candidate name and document title. pypdf is a build-time dependency of
    this cleaner, not of the content.
    """
    path = Path(pdf_path)
    if not path.exists():
        return False, f"{path} does not exist"
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        return False, "pypdf is not installed; run pip install pypdf"

    try:
        reader = PdfReader(str(path))
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        writer.add_metadata({
            "/Title": title,
            "/Author": author,
            "/Subject": subject,
            "/Creator": author,
            "/Producer": author,
            "/Keywords": "",
        })
        try:
            if "/Metadata" in writer._root_object:
                del writer._root_object["/Metadata"]
        except Exception:
            pass
        tmp = path.with_name(path.stem + ".clean.tmp.pdf")
        with tmp.open("wb") as fh:
            writer.write(fh)
        tmp.replace(path)
        return True, str(path)
    except Exception as exc:  # noqa: BLE001 - report the concrete failure
        return False, f"Could not clean PDF metadata: {exc}"


# ---------------------------------------------------------------------------
# Cover letter check
# ---------------------------------------------------------------------------


def check_cover(cover_text: str, company: str = "", job_title: str = "") -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    text = cover_text.strip()
    words = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’-]*", text))
    paragraphs = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]

    if not text:
        errors.append("Cover letter is empty.")
    if words > 350:
        errors.append(f"Cover letter is {words} words; keep it under 350.")
    elif words < 120:
        warnings.append(f"Cover letter is only {words} words; aim for 250 to 330.")
    if "\u2014" in text:
        errors.append("Em dash found in the cover letter. Replace it with a hyphen or comma.")
    if not re.match(r"^\s*Dear\b", text, re.I):
        warnings.append("Cover letter does not open with a salutation such as 'Dear Hiring Manager,'.")
    if not re.search(r"(sincerely|yours sincerely|yours faithfully|kind regards|best regards)", text, re.I):
        errors.append("Cover letter has no professional sign-off (Sincerely, Kind regards, or similar).")
    if company and company.lower() not in text.lower():
        warnings.append(f"Cover letter does not name the company '{company}'.")
    if job_title and job_title.lower() not in text.lower():
        warnings.append(f"Cover letter does not name the target role '{job_title}'.")
    if len(paragraphs) < 3:
        warnings.append(f"Cover letter has {len(paragraphs)} blocks; use 3 to 4 short paragraphs plus greeting and sign-off.")
    elif len(paragraphs) > 6:
        warnings.append(f"Cover letter has {len(paragraphs)} blocks; keep it to 3 to 4 short paragraphs.")

    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "words": words,
        "paragraphs": len(paragraphs),
    }


# ---------------------------------------------------------------------------
# CLI report formatting
# ---------------------------------------------------------------------------


def report_text(result: dict) -> str:
    score = result["score"]
    lines = [
        "CV CHECK REPORT",
        f"Score: {score['score']}/100",
        f"Characters: {result['char_count']} / {result['char_limit']}",
    ]
    if score["total"]:
        lines.append(
            f"Keyword coverage: {score['matched']}/{score['total']} "
            f"({score['coverage']:.1%}), weighted {score['weighted_coverage']:.1%}"
        )
    lines.append("")
    lines.append("Score breakdown:")
    for part in score["parts"]:
        note = f"  ({part['note']})" if part.get("note") else ""
        lines.append(f"  {part['label']:<20} {part['points']:>2}/{part['max']:<2}{note}")
    lines.append("")

    lines.append(f"ERRORS ({len(result['errors'])})")
    if result["errors"]:
        lines.extend(f"  - {e}" for e in result["errors"])
    else:
        lines.append("  none")
    lines.append("")
    lines.append(f"WARNINGS ({len(result['warnings'])})")
    if result["warnings"]:
        lines.extend(f"  - {w}" for w in result["warnings"])
    else:
        lines.append("  none")

    if score["total"]:
        lines.append("")
        lines.append("MISSING KEYWORDS")
        grounded = score["grounded_missing"]
        unsupported = score["unsupported_missing"]
        if grounded:
            lines.append("  Grounded in the master CV (safe to weave in if truthful):")
            lines.extend(f"    - {k}" for k in grounded)
        else:
            lines.append("  Grounded in the master CV: none")
        if unsupported:
            lines.append("  Unsupported by the master CV (do not add):")
            lines.extend(f"    - {k}" for k in unsupported)
        else:
            lines.append("  Unsupported by the master CV: none")

    cover = result.get("cover")
    if cover:
        lines.append("")
        lines.append("COVER LETTER")
        lines.append(f"  Words: {cover['words']} (limit 350), blocks: {cover['paragraphs']}")
        lines.append(f"  Errors: {len(cover['errors'])}, warnings: {len(cover['warnings'])}")
        for error in cover["errors"]:
            lines.append(f"  - ERROR: {error}")
        for warning in cover["warnings"]:
            lines.append(f"  - {warning}")

    return "\n".join(lines)
