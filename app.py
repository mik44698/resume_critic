import re
import io
from dataclasses import dataclass
from typing import List, Tuple, Optional, Dict

import streamlit as st
import textstat


# =========================
# Resume Parsing Utilities
# =========================

@dataclass
class ParsedResume:
    raw_text: str
    lines: List[str]

SECTION_HINTS = {
    "education": ["education", "academics", "school"],
    "experience": ["experience", "work experience", "employment", "professional experience"],
    "projects": ["projects", "personal projects", "selected projects"],
    "skills": ["skills", "technical skills", "tools", "technologies"],
    "leadership": ["leadership", "activities", "involvement", "organizations"],
    "certifications": ["certifications", "certificates"],
}

ACTION_VERBS = {
    "built", "designed", "implemented", "developed", "created", "led", "owned", "optimized",
    "improved", "analyzed", "automated", "deployed", "integrated", "migrated", "reduced",
    "increased", "delivered", "launched", "shipped", "tested", "refactored", "engineered",
}

WEAK_PHRASES = [
    "responsible for",
    "helped with",
    "worked on",
    "assisted with",
    "participated in",
    "involved in",
    "tasked with",
]

def _normalize_text(text: str) -> str:
    text = text.replace("\u2022", "•")
    text = text.replace("\u2013", "-")
    text = text.replace("\u2014", "-")
    text = text.replace("\t", " ")
    return text

def _clean_lines(text: str) -> List[str]:
    text = _normalize_text(text)
    lines = []
    for ln in text.splitlines():
        ln = re.sub(r"\s+", " ", ln).strip()
        if ln:
            lines.append(ln)
    return lines

def parse_pdf(file_bytes: bytes) -> ParsedResume:
    import fitz  # pymupdf
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    text = "\n".join(page.get_text("text") for page in doc)
    return ParsedResume(raw_text=text, lines=_clean_lines(text))

def parse_docx(file_bytes: bytes) -> ParsedResume:
    from docx import Document
    doc = Document(io.BytesIO(file_bytes))
    parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    text = "\n".join(parts)
    return ParsedResume(raw_text=text, lines=_clean_lines(text))

def detect_sections(lines: List[str]) -> List[Tuple[str, List[str]]]:
    def header_name(line: str) -> Optional[str]:
        low = line.strip().strip(":").lower()
        for sec, keys in SECTION_HINTS.items():
            if low in keys:
                return sec
        if len(line) <= 35 and line.isupper():
            for sec, keys in SECTION_HINTS.items():
                if any(k in low for k in keys):
                    return sec
        return None

    sections = []
    current = "unknown"
    bucket: List[str] = []

    for ln in lines:
        hdr = header_name(ln)
        if hdr:
            if bucket:
                sections.append((current, bucket))
            current = hdr
            bucket = []
        else:
            bucket.append(ln)

    if bucket:
        sections.append((current, bucket))

    return sections

def extract_bullets(lines: List[str]) -> List[str]:
    bullets = []
    for ln in lines:
        if ln.startswith(("•", "-", "–")) and len(ln) > 2:
            bullets.append(ln.lstrip("•-– ").strip())
    return bullets

def count_metrics(text: str) -> int:
    patterns = [
        r"\b\d+(\.\d+)?%?\b",
        r"\$\s?\d+(\,\d{3})*(\.\d+)?",
        r"\b\d+\s?(ms|s|sec|secs|minutes|min|hours|hrs|days|weeks|months|years)\b",
        r"\b\d+\s?(users|customers|requests|records|rows|images|files|GB|MB)\b",
    ]
    return sum(len(re.findall(p, text, flags=re.IGNORECASE)) for p in patterns)

def action_verb_hits(bullets: List[str]) -> int:
    hits = 0
    for b in bullets:
        first = (b.split(" ")[0].lower() if b.split() else "")
        if first in ACTION_VERBS:
            hits += 1
    return hits

def weak_phrase_hits(text: str) -> int:
    low = text.lower()
    return sum(low.count(p) for p in WEAK_PHRASES)


# =========================
# Scoring
# =========================

@dataclass
class ScoreReport:
    scores: Dict[str, int]
    notes: List[str]
    quick_fixes: List[str]
    red_flags: List[str]

def _clamp(x: float, lo: int = 0, hi: int = 100) -> int:
    return int(max(lo, min(hi, round(x))))

def score_resume(lines: List[str], raw_text: str) -> ScoreReport:
    bullets = extract_bullets(lines)
    metrics = count_metrics(raw_text)
    action_hits = action_verb_hits(bullets)
    weak_hits = weak_phrase_hits(raw_text)

    try:
        grade = float(textstat.flesch_kincaid_grade(raw_text[:5000]))
    except Exception:
        grade = 12.0

    impact = 20 + min(35, metrics * 3) + min(25, action_hits * 2) - min(25, weak_hits * 5)
    impact = _clamp(impact)

    long_bullets = sum(1 for b in bullets if len(b.split()) > 35)
    clarity = 80 - (10 if grade > 14 else 0) - min(30, long_bullets * 6)
    clarity = _clamp(clarity)

    has_edu = any("education" in ln.lower() for ln in lines)
    has_exp = any("experience" in ln.lower() for ln in lines)
    has_skills = any("skills" in ln.lower() for ln in lines)

    structure = 55
    structure += 10 if len(bullets) >= 6 else -10
    structure += 10 if has_exp else -5
    structure += 10 if has_edu else -5
    structure += 10 if has_skills else -5
    structure = _clamp(structure)

    ats = 70
    if len(bullets) == 0:
        ats -= 20
    if re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", raw_text):
        ats += 5
    if re.search(r"\b(\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b", raw_text):
        ats += 5
    if re.search(r"\b(table|textbox|two-column|columns)\b", raw_text.lower()):
        ats -= 10
    ats = _clamp(ats)

    overall = _clamp(impact * 0.35 + clarity * 0.25 + structure * 0.2 + ats * 0.2)

    notes = [
        f"Found ~{len(bullets)} bullet points.",
        f"Found ~{metrics} metric tokens (numbers, %, $, scale).",
        f"Readability estimate (grade level): ~{grade:.1f}",
    ]
    if weak_hits:
        notes.append(f"Detected {weak_hits} weak-phrase hits (e.g., 'worked on', 'helped with').")

    red_flags = []
    if len(bullets) == 0:
        red_flags.append("No bullet points detected. ATS + readability usually improve with bullets.")
    if metrics < 5:
        red_flags.append("Low measurable impact detected (few numbers/scale).")
    if action_hits < max(3, len(bullets) // 4):
        red_flags.append("Many bullets may not start with strong action verbs.")
    if long_bullets >= 2:
        red_flags.append("Several bullets are very long (35+ words).")

    quick_fixes = []
    if metrics < 5:
        quick_fixes.append("Add metrics to bullets (%, time saved, users served, data size, latency, revenue).")
    if action_hits < max(3, len(bullets) // 4):
        quick_fixes.append("Start bullets with strong verbs (Built, Implemented, Optimized, Automated, Led).")
    if long_bullets >= 2:
        quick_fixes.append("Rewrite long bullets into: Action + Tech + Result (1–2 lines).")
    if weak_hits:
        quick_fixes.append("Replace weak phrases ('worked on', 'helped with') with specific ownership + outcome.")
    if not has_skills:
        quick_fixes.append("Add a clear Skills section grouped (Languages, Frameworks, Tools).")
    if not has_exp:
        quick_fixes.append("Add an Experience section (campus jobs count).")
    if not has_edu:
        quick_fixes.append("Add an Education section (degree, school, expected grad date).")

    return ScoreReport(
        scores={
            "Overall": overall,
            "Impact": impact,
            "Clarity": clarity,
            "Structure": structure,
            "ATS Friendliness": ats,
        },
        notes=notes,
        quick_fixes=quick_fixes,
        red_flags=red_flags,
    )


# =========================
# Streamlit App
# =========================

st.set_page_config(page_title="AI Resume Critic", page_icon="📄", layout="wide")
st.title("📄 AI Resume Critic")
st.caption("Upload a resume (PDF/DOCX) → get scores, red flags, and quick fixes.")

uploaded = st.file_uploader("Upload your resume", type=["pdf", "docx"])

if not uploaded:
    st.info("Upload a PDF or DOCX resume to get started.")
    st.stop()

file_bytes = uploaded.read()
filename = uploaded.name.lower()

try:
    if filename.endswith(".pdf"):
        parsed = parse_pdf(file_bytes)
    else:
        parsed = parse_docx(file_bytes)
except Exception as e:
    st.error(f"Could not read your resume: {e}")
    st.stop()

report = score_resume(parsed.lines, parsed.raw_text)
sections = detect_sections(parsed.lines)

left, right = st.columns([1, 1], gap="large")

with left:
    st.subheader("Scores")
    for k, v in report.scores.items():
        st.metric(k, v)

    st.subheader("Red flags")
    if report.red_flags:
        for r in report.red_flags:
            st.write(f"🚩 {r}")
    else:
        st.write("✅ No major red flags detected.")

    st.subheader("Quick fixes")
    if report.quick_fixes:
        for q in report.quick_fixes:
            st.write(f"✅ {q}")
    else:
        st.write("✅ Looks solid — no quick fixes generated.")

    st.subheader("Notes")
    for n in report.notes:
        st.write(f"• {n}")

with right:
    st.subheader("Detected sections (best effort)")
    for sec, lines in sections:
        with st.expander(sec.upper()):
            st.write("\n".join(lines[:40]))
            if len(lines) > 40:
                st.caption(f"Showing first 40 lines of {sec}...")

st.divider()
st.subheader("Raw extracted text (debug)")
st.text_area("Extracted text", parsed.raw_text[:12000], height=280)
