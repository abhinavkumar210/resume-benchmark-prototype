from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List, Optional


@dataclass
class JobDocFeatures:
    """Features extracted from a single job description."""
    source_name: str
    raw_char_count: int
    raw_word_count: int

    # keyword-ish signals
    skill_terms: Dict[str, int]          # e.g. {"python": 3, "kubernetes": 1}
    tool_terms: Dict[str, int]           # e.g. {"aws": 2, "docker": 1}
    title_terms: Dict[str, int]          # e.g. {"backend": 1, "platform": 1}

    # responsibilities + verbs
    action_verbs: Dict[str, int]         # e.g. {"build": 2, "design": 1}
    responsibility_phrases: Dict[str, int]  # short noun-phrases / ngrams

    # Lightweight n-gram mining keeps the prototype useful even when a term is
    # not explicitly listed in our seed skill/tool dictionaries.
    auto_terms: Dict[str, int]

    # “requirements” style signals
    must_have_terms: Dict[str, int]      # terms found near "required/must"
    nice_to_have_terms: Dict[str, int]   # terms found near "preferred/nice"

    # seniority heuristics
    seniority_flags: Dict[str, int]      # e.g. {"senior": 1, "lead": 0}


@dataclass
class JobProfile:
    """
    Aggregated benchmark derived from a list of job descriptions.
    This is the "job-derived ground truth" used later for scoring + breakdowns.
    """
    version: str
    max_jobs: int
    job_count: int

    # aggregate stats
    total_word_count: int
    avg_word_count: float

    # job-frequency weighted signals (how common across job list)
    job_frequency: Dict[str, float]      # term -> fraction of jobs containing it

    # aggregated counts (sum across all jobs)
    totals: Dict[str, Dict[str, int]]    # group -> term -> count

    # prioritization buckets derived from job_frequency thresholds
    priority_terms: Dict[str, List[str]] # {"critical": [...], "important": [...], "nice": [...]}

    # seniority summary
    seniority_summary: Dict[str, int]    # {"senior": 2, "lead": 1, ...}

    # per-job breakdown (kept for debugging + transparency)
    per_job: List[JobDocFeatures]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["per_job"] = [asdict(x) for x in self.per_job]
        return d
