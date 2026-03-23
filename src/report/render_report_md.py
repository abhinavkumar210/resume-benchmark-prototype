from __future__ import annotations

import json
from pathlib import Path
from typing import List, Dict


REPO_ROOT = Path(__file__).resolve().parents[2]
SCORES_PATH = REPO_ROOT / "data" / "benchmarks" / "scores.json"
ISSUES_PATH = REPO_ROOT / "data" / "benchmarks" / "issues.json"
JOB_FIT_PATH = REPO_ROOT / "data" / "benchmarks" / "job_fit.json"

OUT_MD = REPO_ROOT / "data" / "benchmarks" / "report.md"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _pct(x: float) -> str:
    return f"{x*100:.0f}%"


def _top_bullets(bullet_issues: List[dict], k: int = 6) -> List[dict]:
    # Multiple flags usually mean a bullet is both weak on its own and weak for
    # the current job set, so those are the best fixes to surface first.
    ranked = sorted(bullet_issues, key=lambda b: len(b.get("flags", [])), reverse=True)
    return ranked[:k]


def main() -> None:
    scores = _load(SCORES_PATH)
    issues = _load(ISSUES_PATH)
    job_fit = _load(JOB_FIT_PATH).get("job_fit", [])

    overall = scores.get("overall_score", 0)
    subs = scores.get("subscores", {})
    pr = scores.get("priority_terms", {})
    crit = pr.get("critical", [])
    imp = pr.get("important", [])

    ov = issues.get("overall", {})
    bullet_count = ov.get("bullet_count", 0)
    metrics_rate = ov.get("bullets_with_numbers_rate", 0.0)
    vague_rate = ov.get("bullets_flagged_vague_rate", 0.0)

    section_summaries = issues.get("section_summaries", [])
    bullet_issues = issues.get("bullet_issues", [])

    # Build the markdown in display order so the PDF renderer can consume the
    # same structure without another transformation layer.
    lines: List[str] = []
    lines.append("# Resume Benchmark Report\n")
    lines.append("## Summary\n")
    lines.append(f"- **Overall Score:** {overall}/100")
    lines.append(f"- **Bullets:** {bullet_count}")
    lines.append(f"- **Bullets with metrics:** {_pct(metrics_rate)}")
    lines.append(f"- **Bullets flagged vague:** {_pct(vague_rate)}\n")

    lines.append("## Subscores\n")
    lines.append(f"- Job Alignment: {subs.get('job_alignment', 0)}/100")
    lines.append(f"- Signal Strength: {subs.get('signal_strength', 0)}/100")
    lines.append(f"- ATS Readability: {subs.get('ats_readability', 0)}/100")
    lines.append(f"- Consistency: {subs.get('consistency', 0)}/100\n")

    lines.append("## Job-Derived Priority Terms\n")
    lines.append(f"- **Critical:** {', '.join(crit) if crit else '(none)'}")
    lines.append(f"- **Important:** {', '.join(imp) if imp else '(none)'}\n")

    lines.append("## Section Breakdown\n")
    for s in section_summaries:
        lines.append(
            f"- **{s['section']}**: bullets={s['bullet_count']}, "
            f"metrics={s['bullets_with_numbers']}, "
            f"vague={s['bullets_flagged_vague']}, "
            f"too_short={s['bullets_too_short']}, "
            f"too_long={s['bullets_too_long']}"
        )
    lines.append("")

    lines.append("## Highest-Impact Fixes (Bullet Highlights)\n")
    top = _top_bullets(bullet_issues, k=6)
    if not top:
        lines.append("- No issues detected.\n")
    else:
        for b in top:
            flags = ", ".join(b.get("flags", []))
            miss_c = b.get("missing_critical_terms", [])
            miss_i = b.get("missing_important_terms", [])
            lines.append(f"- **{b['section']} bullet #{b['bullet_index']+1}**")
            lines.append(f"  - Text: {b['text']}")
            lines.append(f"  - Flags: {flags}")
            if miss_c:
                lines.append(f"  - Missing critical terms (contextual): {', '.join(miss_c[:5])}")
            if miss_i:
                lines.append(f"  - Missing important terms (contextual): {', '.join(miss_i[:5])}")
            lines.append("")

    lines.append("## Job Targeting (Best Matches Right Now)\n")
    if job_fit:
        for j in job_fit[:5]:
            lines.append(f"- {j['job']}: **fit {j['fit_score']}** (terms={j['term_count']})")
    else:
        lines.append("- No job fit data available.")
    lines.append("")

    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"[OK] Wrote report markdown: {OUT_MD}")


if __name__ == "__main__":
    main()
