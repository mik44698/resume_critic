from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List
import re

import textstat

from resume_parser import (
    extract_bullets,
    count_metrics,
    action_verb_hits,
    weak_phrase_hits,
)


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

    # readability (lower grade level generally means clearer)
    try:
        grade = float(textstat.flesch_kincaid_grade(raw_text[:5000]))
    except Exception:
        grade = 12.0

    # ---- Scores (transparent heuristics) ----
    # Impact: numbers + strong verbs, minus weak phrasing
    impact = 20 + min(35, metrics * 3) + min(25, action_hits * 2) - min(25, weak_hits * 5)
    impact = _clamp(impact)

    # Clarity: penalize very long bullets + high grade level
    long_bullets = sum(1 for b in bullets if len(b.split()) > 35)
    clarity = 80 - (10 if grade > 14 else 0) - min(30, long_bullets * 6)
    clarity = _clamp(clarity)

    # Structure: do we have bullets + common sections?
    has_edu = any("education" in ln.lower() for ln in lines)
    has_exp = any("experience" in ln.lower() for ln in lines)
    has_skills = any("skills" in ln.lower() for ln in lines)
    structure = 55
    structure += 10 if len(bullets) >= 6 else -10
    structure += 10 if has_exp else -5
    structure += 10 if has_edu else -5
    structure += 10 if has_skills else -5
    structure = _clamp(structure)

    # ATS friendliness: simple checks
    ats = 70
    if len(bullets) == 0:
        ats -= 20
    # email/phone presence
    if re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", raw_text):
        ats += 5
    if re.search(r"\b(\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b", raw_text):
        ats += 5
    # penalize “graphics-y” hints (not perfect, but helpful)
    if re.search(r"\b(table|textbox|two-column|columns)\b", raw_text.lower()):
        ats -= 10
    ats = _clamp(ats)

    overall = _clamp(impact * 0.35 + clarity * 0.25 + structure * 0.2 + ats * 0.2)

    # ---- Notes + fixes ----
    notes: List[str] = []
    quick_fixes: List[str] = []
    red_flags: List[str] = []

    notes.append(f"Found ~{len(bullets)} bullet points.")
    notes.append(f"Found ~{metrics} metric tokens (numbers, %, $, scale).")
    notes.append(f"Readability estimate (grade level): ~{grade:.1f}")

    if weak_hits:
        notes.append(f"Detected {weak_hits} weak-phrase hits (e.g., 'worked on', 'helped with').")

    if len(bullets) == 0:
        red_flags.append("No bullet points detected. ATS + readability usually improve with bullets.")
    if metrics < 5:
        red_flags.append("Low measurable impact detected (few numbers/scale).")
    if action_hits < max(3, len(bullets) // 4):
        red_flags.append("Many bullets may not start with strong action verbs.")
    if long_bullets >= 2:
        red_flags.append("Several bullets are very long (35+ words).")

    if metrics < 5:
        quick_fixes.append("Add metrics to bullets (%, time saved, users served, data size, latency, revenue).")
    if action_hits < max(3, len(bullets) // 4):
        quick_fixes.append("Start bullets with strong verbs (Built, Implemented, Optimized, Automated, Led).")
    if long_bullets >= 2:
        quick_fixes.append("Rewrite long bullets into: Action + Tech + Result (1–2 lines).")
    if weak_hits:
        quick_fixes.append("Replace weak phrases ('worked on', 'helped with') with specific ownership + outcome.")
    if not has_skills:
        quick_fixes.append("Add a clear Skills section with tools/languages (grouped: Languages, Frameworks, Tools).")
    if not has_exp:
        quick_fixes.append("Add an Experience section (even campus jobs count).")
    if not has_edu:
        quick_fixes.append("Add an Education section (school, degree, grad date, relevant coursework optional).")

    scores = {
        "Overall": overall,
        "Impact": impact,
        "Clarity": clarity,
        "Structure": structure,
        "ATS Friendliness": ats,
    }

    return ScoreReport(scores=scores, notes=notes, quick_fixes=quick_fixes, red_flags=red_flags)
