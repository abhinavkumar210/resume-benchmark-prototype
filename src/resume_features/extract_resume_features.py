from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Dict, List, Tuple

from .schema import ResumeBullet, ResumeSection, ResumeFeatures


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_IN_PATH = REPO_ROOT / "data" / "resumes" / "jordan_lee_decent.txt"
OUT_PATH = REPO_ROOT / "data" / "benchmarks" / "resume_features.json"

VERSION = "0.1.0"

# simple header detection (MVP)
SECTION_HEADERS = {
    "education", "experience", "work experience", "projects", "skills",
    "technical skills", "summary", "objective", "certifications",
    "leadership", "activities", "publications",
}

# bullet starters we’ll recognize
BULLET_PREFIXES = ("- ", "• ", "* ", "– ")

# a small set of strong verbs (we can expand later)
STRONG_VERBS = {
    "built", "designed", "developed", "implemented", "led", "owned", "created",
    "optimized", "improved", "deployed", "automated", "integrated", "architected",
    "analyzed", "evaluated", "debugged", "tested", "scaled",
}

# vague phrases (flag for breakdown)
VAGUE_PHRASES = {
    "worked on", "helped", "assisted", "responsible for", "participated in",
    "involved in", "contributed to",
}

# number detection (metrics)
NUM_RE = re.compile(r"(\b\d+(\.\d+)?\b|\b\d{1,3}(,\d{3})+\b|%|k\b|K\b|M\b)")

WORD_RE = re.compile(r"[A-Za-z0-9\+\#]+")


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore").strip()


def _resolve_input_path() -> Path:
    # Allow quick A/B testing of multiple sample resumes without editing code.
    override = os.environ.get("RESUME_INPUT_PATH", "").strip()
    if not override:
        return DEFAULT_IN_PATH
    return Path(override)


def _normalize(text: str) -> List[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # keep empty lines (they help section segmentation)
    lines = [ln.rstrip() for ln in text.split("\n")]
    return lines


def _is_section_header(line: str) -> bool:
    s = re.sub(r"[^a-zA-Z ]", "", line).strip().lower()
    return s in SECTION_HEADERS


def _section_name(line: str) -> str:
    s = re.sub(r"[^a-zA-Z ]", "", line).strip().lower()
    return s


def _is_bullet(line: str) -> bool:
    l = line.lstrip()
    return any(l.startswith(p) for p in BULLET_PREFIXES)


def _strip_bullet(line: str) -> str:
    l = line.lstrip()
    for p in BULLET_PREFIXES:
        if l.startswith(p):
            return l[len(p):].strip()
    return l.strip()


def _word_count(text: str) -> int:
    return len(WORD_RE.findall(text))


def _has_strong_verb(text: str) -> bool:
    toks = [t.lower() for t in WORD_RE.findall(text)]
    return any(t in STRONG_VERBS for t in toks[:3])  # verb near start is most useful


def _is_vague(text: str) -> bool:
    low = text.lower()
    return any(p in low for p in VAGUE_PHRASES)


def _extract_numbers(text: str) -> List[str]:
    return [m.group(0) for m in NUM_RE.finditer(text)]


def _mentions_tool_or_skill(text: str, job_terms: List[str]) -> bool:
    low = text.lower()
    return any(t in low for t in job_terms)


def _load_job_terms_for_matching() -> List[str]:
    # pull a small set of “important terms” from Step 2 output for initial matching
    job_profile_path = REPO_ROOT / "data" / "benchmarks" / "job_profile.json"
    if not job_profile_path.exists():
        return []

    data = json.loads(job_profile_path.read_text(encoding="utf-8"))
    critical = data.get("priority_terms", {}).get("critical", [])
    important = data.get("priority_terms", {}).get("important", [])
    # Also include top tools/skills totals for matching
    totals = data.get("totals", {})
    tools = list(totals.get("tool_terms", {}).keys())
    skills = list(totals.get("skill_terms", {}).keys())

    # keep it compact
    terms = list(dict.fromkeys([*critical, *important, *tools, *skills]))
    return [t.lower() for t in terms][:250]


def extract_sections(lines: List[str]) -> List[ResumeSection]:
    sections: List[ResumeSection] = []
    current_name = "unknown"
    current_lines: List[str] = []

    def flush():
        nonlocal current_name, current_lines
        if current_lines:
            # Keep the raw lines so later stages can decide how strict they want
            # to be about bullets vs. plain text.
            sections.append(ResumeSection(name=current_name, lines=current_lines, bullets=[]))
        current_lines = []

    for ln in lines:
        if _is_section_header(ln):
            flush()
            current_name = _section_name(ln)
        else:
            current_lines.append(ln)

    flush()
    return sections


def extract_bullets(sections: List[ResumeSection], job_terms: List[str]) -> None:
    for sec in sections:
        bullets: List[ResumeBullet] = []
        for ln in sec.lines:
            if not ln.strip():
                continue
            if _is_bullet(ln):
                txt = _strip_bullet(ln)
            else:
                # This prototype scores resume bullets, so we skip plain text
                # lines instead of inventing bullet structure.
                continue

            wc = _word_count(txt)
            nums = _extract_numbers(txt)

            # Matching here is intentionally lightweight; the scoring stage does
            # the more careful concept-aware checks.
            low = txt.lower()
            matched = [t for t in job_terms if t in low][:20]

            bullets.append(
                ResumeBullet(
                    section=sec.name,
                    text=txt,
                    has_number=len(nums) > 0,
                    has_strong_verb=_has_strong_verb(txt),
                    mentions_tool_or_skill=_mentions_tool_or_skill(txt, job_terms),
                    is_too_long=wc >= 35,
                    is_too_short=wc <= 6,
                    is_vague=_is_vague(txt),
                    numbers_found=nums,
                    matched_terms=matched,
                )
            )

        sec.bullets = bullets


def main() -> None:
    in_path = _resolve_input_path()
    if not in_path.exists():
        raise FileNotFoundError(f"Missing resume text file: {in_path}")

    text = _read_text(in_path)
    lines = _normalize(text)
    tokens = WORD_RE.findall(text)

    job_terms = _load_job_terms_for_matching()
    sections = extract_sections(lines)
    extract_bullets(sections, job_terms)

    all_bullets = [b for s in sections for b in s.bullets]
    bullet_count = len(all_bullets)
    bullets_with_numbers = sum(1 for b in all_bullets if b.has_number)
    avg_bullet_words = (sum(_word_count(b.text) for b in all_bullets) / bullet_count) if bullet_count else 0.0

    features = ResumeFeatures(
        version=VERSION,
        raw_char_count=len(text),
        raw_word_count=len(tokens),
        sections=sections,
        bullet_count=bullet_count,
        bullets_with_numbers=bullets_with_numbers,
        avg_bullet_words=avg_bullet_words,
    )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(features.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[OK] Wrote resume features: {OUT_PATH}")
    print(f"     resume_input={in_path}")
    print(f"     sections={len(sections)} bullets={bullet_count} bullets_with_numbers={bullets_with_numbers} avg_bullet_words={avg_bullet_words:.1f}")


if __name__ == "__main__":
    main()
