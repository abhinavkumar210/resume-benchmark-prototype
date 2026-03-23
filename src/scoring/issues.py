from __future__ import annotations
from .concepts import satisfies_term

import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Tuple


REPO_ROOT = Path(__file__).resolve().parents[2]
JOB_PROFILE_PATH = REPO_ROOT / "data" / "benchmarks" / "job_profile.json"
RESUME_FEATURES_PATH = REPO_ROOT / "data" / "benchmarks" / "resume_features.json"
OUT_PATH = REPO_ROOT / "data" / "benchmarks" / "issues.json"

# These can be tuned later, but keep deterministic
MIN_BULLET_WORDS = 7
MAX_BULLET_WORDS = 35

# More “vague” indicators for job-focused resumes
VAGUE_PATTERNS = [
    r"\bworked on\b",
    r"\bhelped\b",
    r"\bassisted\b",
    r"\bresponsible for\b",
    r"\bparticipated in\b",
    r"\binvolved in\b",
    r"\bcontributed to\b",
    r"\bsupported\b",
    r"\bcollaborated\b",  # not always bad, but often vague without specifics
]

# NUM_RE = re.compile(r"(\b\d+(\.\d+)?\b|\b\d{1,3}(,\d{3})+\b|\b\d+(k|m|b)\b|%|\b~\d+\b)", re.IGNORECASE)


@dataclass
class BulletIssue:
    section: str
    bullet_index: int
    text: str
    flags: List[str]
    missing_critical_terms: List[str]
    missing_important_terms: List[str]


@dataclass
class SectionIssueSummary:
    section: str
    bullet_count: int
    bullets_with_numbers: int
    bullets_flagged_vague: int
    bullets_too_short: int
    bullets_too_long: int


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _bullet_word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9\+\#]+", text))


# def _has_number(text: str) -> bool:
#     return bool(NUM_RE.search(text))

def _bullet_numbers(bullet: dict) -> List[str]:
    nums = bullet.get("numbers_found", None)
    if isinstance(nums, list):
        return [str(x) for x in nums if str(x).strip()]
    return []


def _is_vague(text: str) -> bool:
    low = text.lower()
    return any(re.search(p, low) for p in VAGUE_PATTERNS)


def _extract_priority_terms(job_profile: dict) -> Tuple[List[str], List[str]]:
    pr = job_profile.get("priority_terms", {})
    critical = [t.lower() for t in pr.get("critical", [])]
    important = [t.lower() for t in pr.get("important", [])]
    return critical, important


def _term_present(text: str, term: str) -> bool:
    # handle multi-word terms with simple containment
    return term in text.lower()


def main() -> None:
    if not JOB_PROFILE_PATH.exists():
        raise FileNotFoundError(f"Missing job profile: {JOB_PROFILE_PATH}")
    if not RESUME_FEATURES_PATH.exists():
        raise FileNotFoundError(f"Missing resume features: {RESUME_FEATURES_PATH}")

    job_profile = _load_json(JOB_PROFILE_PATH)
    resume = _load_json(RESUME_FEATURES_PATH)

    critical_terms, important_terms = _extract_priority_terms(job_profile)

    sections = resume.get("sections", [])
    bullet_issues: List[BulletIssue] = []
    section_summaries: List[SectionIssueSummary] = []

    global_bullets = 0
    global_numbers = 0
    global_vague = 0

    for sec in sections:
        sec_name = sec.get("name", "unknown")
        bullets = sec.get("bullets", []) or []
        b_with_nums = 0
        b_vague = 0
        b_short = 0
        b_long = 0

        for i, b in enumerate(bullets):
            text = (b.get("text") or "").strip()
            if not text:
                continue

            flags: List[str] = []
            wc = _bullet_word_count(text)

            nums = _bullet_numbers(b)
            if nums:
                b_with_nums += 1
                global_numbers += 1
            else:
                flags.append("no_metrics")


            if wc < MIN_BULLET_WORDS:
                flags.append("too_short")
                b_short += 1
            if wc > MAX_BULLET_WORDS:
                flags.append("too_long")
                b_long += 1

            if _is_vague(text):
                flags.append("vague_wording")
                b_vague += 1
                global_vague += 1

            # missing job alignment terms (only if none are present)
            # missing_critical = [t for t in critical_terms if not _term_present(text, t)]
            # missing_important = [t for t in important_terms if not _term_present(text, t)]
            # mentions_any_critical = any(_term_present(text, t) for t in critical_terms)

            missing_critical = [t for t in critical_terms if not satisfies_term(text, t)]
            missing_important = [t for t in important_terms if not satisfies_term(text, t)]
            mentions_any_critical = any(satisfies_term(text, t) for t in critical_terms)

            if not mentions_any_critical and (critical_terms or important_terms):
                flags.append("low_job_alignment")

            if flags:
                bullet_issues.append(
                    BulletIssue(
                        section=sec_name,
                        bullet_index=i,
                        text=text,
                        flags=flags,
                        missing_critical_terms=missing_critical[:10],
                        missing_important_terms=missing_important[:10],
                    )
                )

            global_bullets += 1

        section_summaries.append(
            SectionIssueSummary(
                section=sec_name,
                bullet_count=len(bullets),
                bullets_with_numbers=b_with_nums,
                bullets_flagged_vague=b_vague,
                bullets_too_short=b_short,
                bullets_too_long=b_long,
            )
        )

    # Global guidance (deterministic)
    overall = {
        "bullet_count": global_bullets,
        "bullets_with_numbers": global_numbers,
        "bullets_with_numbers_rate": (global_numbers / global_bullets) if global_bullets else 0.0,
        "bullets_flagged_vague": global_vague,
        "bullets_flagged_vague_rate": (global_vague / global_bullets) if global_bullets else 0.0,
        "critical_terms": critical_terms,
        "important_terms": important_terms,
    }

    out = {
        "version": "0.1.0",
        "overall": overall,
        "section_summaries": [asdict(s) for s in section_summaries],
        "bullet_issues": [asdict(b) for b in bullet_issues],
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[OK] Wrote issues: {OUT_PATH}")
    print(f"     bullets={global_bullets} metrics_rate={overall['bullets_with_numbers_rate']:.2f} "
          f"vague_rate={overall['bullets_flagged_vague_rate']:.2f} critical_terms={len(critical_terms)}")


if __name__ == "__main__":
    main()
