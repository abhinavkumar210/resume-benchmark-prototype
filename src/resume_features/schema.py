from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List


@dataclass
class ResumeBullet:
    section: str
    text: str

    # deterministic flags used later for breakdowns
    has_number: bool
    has_strong_verb: bool
    mentions_tool_or_skill: bool
    is_too_long: bool
    is_too_short: bool
    is_vague: bool

    # extracted signals for later scoring
    numbers_found: List[str]
    matched_terms: List[str]  # matched against job profile terms (filled later)


@dataclass
class ResumeSection:
    name: str
    lines: List[str]
    bullets: List[ResumeBullet]


@dataclass
class ResumeFeatures:
    version: str
    raw_char_count: int
    raw_word_count: int

    sections: List[ResumeSection]

    # summary stats (helps scoring + report)
    bullet_count: int
    bullets_with_numbers: int
    avg_bullet_words: float

    def to_dict(self) -> dict:
        return asdict(self)
