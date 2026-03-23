from __future__ import annotations
from .concepts import satisfies_term

import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Tuple


REPO_ROOT = Path(__file__).resolve().parents[2]
JOB_PROFILE_PATH = REPO_ROOT / "data" / "benchmarks" / "job_profile.json"
RESUME_FEATURES_PATH = REPO_ROOT / "data" / "benchmarks" / "resume_features.json"
ISSUES_PATH = REPO_ROOT / "data" / "benchmarks" / "issues.json"

OUT_SCORES = REPO_ROOT / "data" / "benchmarks" / "scores.json"
OUT_JOB_FIT = REPO_ROOT / "data" / "benchmarks" / "job_fit.json"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def _presence_rate(texts: List[str], terms: List[str]) -> float:
    """
    Fraction of terms that appear at least once anywhere in the resume bullets.
    """
    if not terms:
        return 1.0
    blob = "\n".join(texts).lower()
    present = sum(1 for t in terms if satisfies_term(blob, t))
    return present / len(terms)


def _count_flags(bullet_issues: List[dict], flag: str) -> int:
    return sum(1 for b in bullet_issues if flag in (b.get("flags") or []))


def _all_bullet_texts(resume_features: dict) -> List[str]:
    out = []
    for sec in resume_features.get("sections", []):
        for b in sec.get("bullets", []) or []:
            t = (b.get("text") or "").strip()
            if t:
                out.append(t)
    return out


def _extract_priority_terms(job_profile: dict) -> Tuple[List[str], List[str]]:
    pr = job_profile.get("priority_terms", {})
    critical = [t.lower() for t in pr.get("critical", [])]
    important = [t.lower() for t in pr.get("important", [])]
    return critical, important


def _subscore_alignment(bullets: List[str], critical: List[str], important: List[str]) -> float:
    """
    Weighted coverage:
    - critical terms are weighted more heavily than important.
    """
    crit_cov = _presence_rate(bullets, critical)
    imp_cov = _presence_rate(bullets, important)

    # Alignment is the headline score, so repeated cross-job requirements carry
    # most of the weight.
    score = 100.0 * (0.7 * crit_cov + 0.3 * imp_cov)
    return _clamp(score)


def _subscore_signal_strength(resume_features: dict, issues: dict) -> float:
    """
    Deterministic proxy for "evidence quality":
    - metrics density
    - penalty for too-short bullets
    - penalty for vague wording
    """
    overall = issues.get("overall", {})
    bullet_count = overall.get("bullet_count", 0) or 0

    metrics_rate = float(overall.get("bullets_with_numbers_rate", 0.0))
    vague_rate = float(overall.get("bullets_flagged_vague_rate", 0.0))

    bullet_issues = issues.get("bullet_issues", []) or []
    too_short = _count_flags(bullet_issues, "too_short")

    # Base from metrics (dominant factor)
    base = 20.0 + 80.0 * metrics_rate  # if metrics_rate=0 -> 20; if 1 -> 100

    # Penalties
    short_pen = 0.0
    if bullet_count:
        short_pen = 30.0 * (too_short / bullet_count)  # up to -30

    vague_pen = 25.0 * vague_rate  # up to -25

    return _clamp(base - short_pen - vague_pen)


def _subscore_ats_readability(resume_features: dict) -> float:
    """
    Simple, deterministic:
    - presence of common sections
    - bullets not excessively long
    """
    sections = [s.get("name", "") for s in resume_features.get("sections", [])]
    sec_set = {s.lower() for s in sections}

    expected = {"experience", "projects", "education", "skills", "technical skills", "summary"}
    present = sum(1 for e in expected if e in sec_set)
    section_score = 100.0 * (present / len(expected))  # 0..100

    # bullet length penalty
    bullets = resume_features.get("bullet_count", 0) or 0
    avg_words = float(resume_features.get("avg_bullet_words", 0.0))
    length_pen = 0.0
    if bullets:
        if avg_words < 8:
            length_pen = 10.0  # too short tends to be weak signal for ATS
        elif avg_words > 28:
            length_pen = 10.0  # too long is hard to scan
    return _clamp(section_score - length_pen)


def _subscore_consistency(resume_features: dict, critical: List[str], important: List[str]) -> float:
    """
    Proxy for consistency:
    - do skills/terms appear across multiple bullets (not just once)?
    Here we score higher if critical terms appear in multiple bullets.
    """
    bullets = []
    for sec in resume_features.get("sections", []):
        for b in sec.get("bullets", []) or []:
            t = (b.get("text") or "").lower()
            if t:
                bullets.append(t)

    if not bullets:
        return 0.0

    def bullet_count_for_term(term: str) -> int:
        return sum(1 for bt in bullets if satisfies_term(bt, term))

    # Repeated evidence across bullets is a simple proxy for "this skill is
    # actually demonstrated," not just mentioned once.
    if critical:
        multi = sum(1 for t in critical if bullet_count_for_term(t) >= 2)
        crit_multi_rate = multi / len(critical)
    else:
        crit_multi_rate = 1.0

    # Important terms in >=2 bullets (lighter)
    if important:
        multi_i = sum(1 for t in important if bullet_count_for_term(t) >= 2)
        imp_multi_rate = multi_i / len(important)
    else:
        imp_multi_rate = 1.0

    score = 100.0 * (0.75 * crit_multi_rate + 0.25 * imp_multi_rate)
    return _clamp(score)


def _overall_score(subscores: Dict[str, float]) -> float:
    """
    Weighted overall score:
    - alignment is the primary goal
    - signal strength matters a lot
    """
    w = {
        "job_alignment": 0.45,
        "signal_strength": 0.30,
        "ats_readability": 0.15,
        "consistency": 0.10,
    }
    s = sum(w[k] * subscores[k] for k in w)
    return _clamp(s)


def main() -> None:
    job_profile = _load(JOB_PROFILE_PATH)
    resume_features = _load(RESUME_FEATURES_PATH)
    issues = _load(ISSUES_PATH)

    critical, important = _extract_priority_terms(job_profile)
    bullet_texts = _all_bullet_texts(resume_features)

    subscores = {
        "job_alignment": _subscore_alignment(bullet_texts, critical, important),
        "signal_strength": _subscore_signal_strength(resume_features, issues),
        "ats_readability": _subscore_ats_readability(resume_features),
        "consistency": _subscore_consistency(resume_features, critical, important),
    }
    overall = _overall_score(subscores)

    # The per-job fit view gives a practical "best targets right now" ranking
    # without changing the deterministic benchmark score itself.
    per_job = job_profile.get("per_job", []) or []
    job_fit = []
    resume_blob = "\n".join(bullet_texts).lower()

    for j in per_job:
        name = j.get("source_name", "job")
        # terms for that job = skills + tools + must-have keys
        terms = set()
        for grp in ("skill_terms", "tool_terms"):
            for t in (j.get(grp, {}) or {}).keys():
                terms.add(str(t).lower())
        terms = [t for t in terms if t]

        if terms:
            present = sum(1 for t in terms if satisfies_term(resume_blob, t))
            fit = 100.0 * (present / len(terms))
        else:
            fit = 0.0

        # also identify missing high-signal terms from that job
        missing = [t for t in terms if not satisfies_term(resume_blob, t)][:20]

        job_fit.append(
            {
                "job": name,
                "fit_score": round(_clamp(fit), 2),
                "missing_terms_sample": missing,
                "term_count": len(terms),
            }
        )

    job_fit_sorted = sorted(job_fit, key=lambda x: x["fit_score"], reverse=True)

    out_scores = {
        "version": "0.1.0",
        "overall_score": round(overall, 2),
        "subscores": {k: round(v, 2) for k, v in subscores.items()},
        "priority_terms": {"critical": critical, "important": important},
        "notes": {
            "deterministic": True,
            "ai_affects_scoring": False,
        },
    }

    OUT_SCORES.write_text(json.dumps(out_scores, indent=2, ensure_ascii=False), encoding="utf-8")
    OUT_JOB_FIT.write_text(json.dumps({"version": "0.1.0", "job_fit": job_fit_sorted}, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[OK] Wrote scores: {OUT_SCORES}")
    print(f"     overall_score={out_scores['overall_score']}")
    print(f"[OK] Wrote job fit: {OUT_JOB_FIT}")
    if job_fit_sorted:
        top = job_fit_sorted[0]
        print(f"     top_job={top['job']} fit_score={top['fit_score']} terms={top['term_count']}")


if __name__ == "__main__":
    main()
