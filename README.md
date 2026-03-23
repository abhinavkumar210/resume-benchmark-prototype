# Resume Benchmark Prototype

This repository is the deterministic scoring prototype for Resume Benchmark.
It focuses on local, explainable benchmarking against a small set of job descriptions.

The production-oriented, AI-assisted v1.5 implementation is maintained separately as a private product repository.

## What This Repo Is

- A prototype engine for job-derived resume benchmarking
- A local sandbox for deterministic scoring experiments
- A portfolio-friendly snapshot of the core scoring logic before the AI-assisted v1.5 stack

## What The Prototype Does

- Extracts shared priority terms from up to five job descriptions
- Parses a resume into sections and bullet-level features
- Scores job alignment, signal strength, ATS readability, and consistency
- Produces structured issues, score outputs, markdown, and a PDF report

## What This Repo Is Not

- The hosted product
- The billing, auth, upload, or web delivery layer
- The AI-assisted benchmarking implementation used in v1.5

## Core Principles

- Deterministic scoring
- Explainable outputs
- Job-list-derived benchmarks
- Local-first development

## Repository Layout

```text
data/
  jobs/          Sample job descriptions
  resumes/       Demo resume input
  benchmarks/    Generated outputs written locally (gitignored)
src/
  job_features/      Job feature extraction
  resume_features/   Resume parsing and bullet extraction
  scoring/           Deterministic scoring and issue detection
  report/            Markdown and PDF report rendering
README.md
SPEC.md
requirements.txt
```

## Quick Start

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Run the prototype pipeline stages from the repo root:

```powershell
.venv\Scripts\python.exe -m src.resume_features.extract_resume_features
.venv\Scripts\python.exe -m src.scoring.issues
.venv\Scripts\python.exe -m src.scoring.score_resume
.venv\Scripts\python.exe -m src.report.render_report_md
.venv\Scripts\python.exe -m src.report.render_report_pdf
```

Generated files are written locally to `data/benchmarks/`.

## Output Artifacts

- `job_profile.json` for aggregated job-derived terms and priority buckets
- `resume_features.json` for parsed resume sections and bullet diagnostics
- `issues.json` for bullet-level flags and missing terms
- `scores.json` and `job_fit.json` for deterministic scoring outputs
- `report.md` and `report.pdf` for the human-readable report

## Compare Resume Variants

To benchmark all sample resume variants and sort them by score:

```powershell
.venv\Scripts\python.exe scripts\run_resume_variants.py
```

This writes a ranked summary to `data/benchmarks/variant_summary.json` and
`data/benchmarks/variant_summary.md`, and stores each run's artifacts under
`data/benchmarks/runs/`.

## Public Repo Notes

- `data/resumes/` contains fake demo resumes, not personal data.
- Generated benchmark artifacts are intentionally gitignored.
- This repo is meant to complement the full-stack v1.5 repo, not replace it.
