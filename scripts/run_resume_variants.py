from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List


REPO_ROOT = Path(__file__).resolve().parents[1]
RESUMES_DIR = REPO_ROOT / "data" / "resumes"
BENCHMARKS_DIR = REPO_ROOT / "data" / "benchmarks"
RUNS_DIR = BENCHMARKS_DIR / "runs"
SUMMARY_JSON = BENCHMARKS_DIR / "variant_summary.json"
SUMMARY_MD = BENCHMARKS_DIR / "variant_summary.md"

PIPELINE_MODULES = [
    "src.job_features.extract_job_features",
    "src.resume_features.extract_resume_features",
    "src.scoring.issues",
    "src.scoring.score_resume",
    "src.report.render_report_md",
    "src.report.render_report_pdf",
]

ARTIFACT_FILES = [
    "job_profile.json",
    "resume_features.json",
    "issues.json",
    "scores.json",
    "job_fit.json",
    "report.md",
    "report.pdf",
]


def _python_executable() -> str:
    return sys.executable


def _resume_label(path: Path) -> str:
    return path.stem.lower()


def _variant_rank(label: str) -> int:
    order = {
        "jordan_lee_worse": 0,
        "jordan_lee_decent": 1,
        "jordan_lee_amazing": 2,
    }
    return order.get(label, 99)


def _resume_paths() -> List[Path]:
    candidates = []
    for path in sorted(RESUMES_DIR.glob("*.txt")):
        if path.name.startswith("jordan_lee_"):
            candidates.append(path)
    return candidates


def _run_module(module: str, resume_path: Path) -> None:
    env = os.environ.copy()
    env["RESUME_INPUT_PATH"] = str(resume_path)
    # Run each stage in a fresh process so every step sees the same selected
    # resume input without requiring invasive changes across the codebase.
    subprocess.run(
        [_python_executable(), "-m", module],
        cwd=REPO_ROOT,
        env=env,
        check=True,
    )


def _copy_artifacts(target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    for name in ARTIFACT_FILES:
        src = BENCHMARKS_DIR / name
        if src.exists():
            shutil.copy2(src, target_dir / name)


def _load_json(path: Path) -> Dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _run_resume(resume_path: Path) -> Dict:
    label = _resume_label(resume_path)
    print(f"[RUN] {label} -> {resume_path.name}")

    for module in PIPELINE_MODULES:
        _run_module(module, resume_path)

    scores = _load_json(BENCHMARKS_DIR / "scores.json")
    issues = _load_json(BENCHMARKS_DIR / "issues.json")
    target_dir = RUNS_DIR / label
    _copy_artifacts(target_dir)

    result = {
        "label": label,
        "resume_file": resume_path.name,
        "overall_score": scores.get("overall_score", 0.0),
        "subscores": scores.get("subscores", {}),
        "bullet_count": issues.get("overall", {}).get("bullet_count", 0),
        "metrics_rate": issues.get("overall", {}).get("bullets_with_numbers_rate", 0.0),
        "vague_rate": issues.get("overall", {}).get("bullets_flagged_vague_rate", 0.0),
        "artifacts_dir": str(target_dir.relative_to(REPO_ROOT)),
    }
    print(f"      overall={result['overall_score']}")
    return result


def _write_summary(results: List[Dict]) -> None:
    SUMMARY_JSON.write_text(
        json.dumps({"runs": results}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    lines = ["# Resume Variant Summary", ""]
    lines.append("| Rank | Variant | Resume File | Overall | Metrics Rate | Vague Rate | Artifacts |")
    lines.append("| --- | --- | --- | ---: | ---: | ---: | --- |")
    for idx, result in enumerate(results, start=1):
        lines.append(
            "| "
            f"{idx} | {result['label']} | {result['resume_file']} | "
            f"{result['overall_score']:.2f} | "
            f"{result['metrics_rate'] * 100:.0f}% | "
            f"{result['vague_rate'] * 100:.0f}% | "
            f"`{result['artifacts_dir']}` |"
        )
    SUMMARY_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    resume_paths = _resume_paths()
    if not resume_paths:
        raise RuntimeError(f"No sample resumes found in {RESUMES_DIR}")

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    results = [_run_resume(path) for path in resume_paths]

    results.sort(
        key=lambda r: (
            r["overall_score"],
            _variant_rank(r["label"]),
            r["label"],
        )
    )
    _write_summary(results)

    print("[OK] Sorted runs written to:")
    print(f"     {SUMMARY_JSON}")
    print(f"     {SUMMARY_MD}")


if __name__ == "__main__":
    main()
