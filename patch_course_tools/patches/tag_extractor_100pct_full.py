import os
import re
from pathlib import Path
from typing import List, Optional, Set


STOP_WORDS: Set[str] = {
    "a", "an", "the", "and", "or", "but", "if", "then", "else", "when", "at", "by", "for",
    "with", "about", "against", "between", "into", "through", "during", "before", "after",
    "above", "below", "to", "from", "up", "down", "in", "out", "on", "off", "over", "under",
    "again", "further", "then", "once", "here", "there", "all", "any", "both", "each", "few",
    "more", "most", "other", "some", "such", "no", "nor", "not", "only", "own", "same", "so",
    "than", "too", "very", "can", "will", "just", "should", "now", "of", "is", "are", "was",
    "were", "be", "been", "being", "have", "has", "had", "having", "do", "does", "did", "doing",
    "lecture", "lectures", "notes", "note", "unit", "chapter", "module", "week", "class", "course",
    "introduction", "comprehensive", "complete", "preparation", "guide", "overview", "summary",
    "table", "contents", "questions", "answers", "definition", "properties", "system", "process",
    "what", "why", "how", "it", "main", "idea", "step", "part", "section"
}


def sanitize_tag(raw: str, style: str = "kebab") -> str:
    """Normalize a raw keyword phrase into a clean tag (kebab-case or snake_case)."""
    # Strip LaTeX math ($...$) and LaTeX commands (\...)
    t = re.sub(r'\$[^\$]*\$', '', raw)
    t = re.sub(r'\\[a-zA-Z]+', '', t)
    t = t.strip().lower()
    t = re.sub(r'[\'\"`\(\)\[\]\{\}\:\,\.\?\!\;\/\\\$]', '', t)
    t = re.sub(r'\s*&\s*', ' and ', t)
    sep = '-' if style == "kebab" else '_'
    t = re.sub(r'[\s\-_]+', sep, t)
    t = t.strip('-_')
    return t


def extract_topic_tags_from_text(
    title: str,
    content: str,
    course_hint: Optional[str] = None,
    file_path: Optional[str] = None,
    max_topics: int = 4,
    style: str = "kebab"
) -> List[str]:
    """
    Extracts automatic, granular, unique topic tags from markdown note title and content.
    Identifies course code, high-signal structural headings, and domain-specific topic phrases.
    """
    tags: List[str] = []
    sep = '-' if style == "kebab" else '_'

    # 1. Course Code Identification
    course_code = None
    if course_hint:
        course_code = course_hint.strip().upper().replace(" ", "").replace("-", "")
    else:
        search_space = title + "\n" + (file_path or "") + "\n" + content[:1000]
        m_course = re.search(r'\b(CSE\s*\d{3})\b', search_space, re.IGNORECASE)
        if m_course:
            course_code = m_course.group(1).upper().replace(" ", "")

    if course_code:
        tags.append(course_code)

    # 2. Extract Title keywords/phrases
    clean_title = re.sub(r'^\s*(?:Lecture|Unit|Module|Week|\d+)\s*[:\-_\s]*\d*', '', title, flags=re.IGNORECASE)
    clean_title = re.sub(r'^\s*\d+[\s\-_\.:]+', '', clean_title)
    clean_title = re.sub(r'\b(?:CSE\s*\d{3}|Lecture\s*Notes?|Notes?)\b', '', clean_title, flags=re.IGNORECASE)
    
    title_phrases = re.split(r'[,&]|\band\b', clean_title, flags=re.IGNORECASE)
    title_candidates: List[str] = []
    for ph in title_phrases:
        p_clean = sanitize_tag(ph, style=style)
        parts = [w for w in p_clean.replace('_', '-').split('-') if w and w not in STOP_WORDS and not w.isdigit()]
        if len(parts) >= 1:
            title_candidates.append(sanitize_tag(sep.join(parts), style=style))

    for tc in title_candidates:
        if tc and tc not in tags:
            tags.append(tc)

    # 3. Extract High-Signal Headings from Markdown Content
    heading_candidates: List[str] = []
    lines = content.splitlines()
    for line in lines:
        if line.startswith("#"):
            h_text = line.lstrip("#").strip()
            # Strip LaTeX math first
            h_text = re.sub(r'\$[^\$]*\$', '', h_text)
            h_clean = re.sub(r'^\d+(?:\.\d+)*\s*', '', h_text).strip()
            if not h_clean or re.match(r'^(Table of Contents|References|Overview|Summary|Questions|Definition|Properties)$', h_clean, re.I):
                continue
            h_tag = sanitize_tag(h_clean, style=style)
            parts = [w for w in h_tag.replace('_', '-').split('-') if w and w not in STOP_WORDS and not w.isdigit()]
            if 1 <= len(parts) <= 3:
                cand = sanitize_tag(sep.join(parts), style=style)
                if cand and cand not in heading_candidates:
                    heading_candidates.append(cand)

    for hc in heading_candidates:
        if hc and hc not in tags and len(tags) < (max_topics + (1 if course_code else 0)):
            tags.append(hc)

    if len(tags) == 1 and course_code:
        fallback = sanitize_tag(clean_title, style=style)
        if fallback and fallback not in tags:
            tags.append(fallback)

    return tags[:max_topics + (1 if course_code else 0)]
