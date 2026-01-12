from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple, Optional
import re
import io


@dataclass
class ParsedResume:
    raw_text: str
    lines: List[str]


# Common section headers (we'll detect these to organize feedback)
SECTION_HINTS = {
    "education": ["education", "academics", "school"],
    "experience": ["experience", "work experience", "employment", "professional experience"],
    "projects": ["projects", "personal projects", "selected projects"],
    "skills": ["skills", "technical skills", "tools", "technologies"],
    "leadership": ["leadership", "activities", "involvement", "organizations"],
    "certifications": ["certifications", "certificates"],
}


def _normalize_text(text: str) -> str:
    # Normalize common bullet characters and spacing
    text = text.replace("\u2022", "•")  # bullet
    text = text.replace("\u2013", "-")  # en dash
    text = text.replace("\u2014", "-")  # em dash
    text = text.replace("\t", " ")
    return text


def _clean_lines(text: str) -> List[str]:
    text = _normalize_text(text)
    raw_lines = text.splitlines()

    lines: List[str] = []
    for ln in raw_lines:
        ln = re.sub(r"\s+", " ", ln).strip()
        if ln:
            lines.append(ln)
    return lines


def parse_pdf(file_bytes: bytes) -> ParsedResume:
    """
    Extracts text from a PDF resume using PyMuPDF (fitz).
    """
    import fitz  # pymupdf

    doc = fitz.open(stream=file_bytes, filetype="pdf")
    pages = []
    for page in doc:
        pages.append(page.get_text("text"))
    text = "\n".join(pages)

    lines = _clean_lines(text)
    return ParsedResume(raw_text=text, lines=lines)


def parse_docx(file_bytes: bytes) -> ParsedResume:
    """
    Extracts text from a DOCX resume using python-docx.
    """
    from docx import Document

    doc = Document(io.BytesIO(file_bytes))

    parts: List[str] = []
    for p in doc.paragraphs:
        t = p.text.strip()
        if t:
            parts.append(t)

    text = "\n".join(parts)
    lines = _clean_lines(text)
    return ParsedResume(raw_text=text, lines=lines)


def detect_sections(lines: List[str]) -> List[Tuple[str, List[str]]]:
    """
    Best-effort section detection.
    Returns: list of (section_name, section_lines)
    """

    def header_name(line: str) -> Optional[str]:
        low = line.strip().strip(":").lower()

        # direct match (e.g., "Education")
        for sec, keys in SECTION_HINTS.items():
            if low in keys:
                return sec

        # ALL CAPS header style
        if len(line) <= 35 and line.isupper():
            low2 = low
            for sec, keys in SECTION_HINTS.items():
                if any(k in low2 for k in keys):
                    return sec

        return None

    sections: List[Tuple[str, List[str]]] = []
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
    """
    Extract bullet lines. Handles bullets like:
    • text
    - text
    – text
    """
    bullets: List[str] = []
    for ln in lines:
        if ln.startswith(("•", "-", "–")) and len(ln) > 2:
            bullets.append(ln.lstrip("•-– ").strip())
    return bullets


def count_metrics(text: str) -> int:
    """
    Roughly counts "metrics-like" tokens (numbers, %, $, scale words).
    This is a simple proxy for resume impact.
    """
    patterns = [
        r"\b\d+(\.\d+)?%?\b",  # numbers / percentages
        r"\$\s?\d+(\,\d{3})*(\.\d+)?",  # money
        r"\b\d+\s?(ms|s|sec|secs|minutes|min|hours|hrs|days|weeks|months|years)\b",  # time
        r"\b\d+\s?(users|customers|requests|records|rows|images|files|GB|MB)\b",  # scale
    ]
    return sum(len(re.findall(p, text, flags=re.IGNORECASE)) for p in patterns)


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
