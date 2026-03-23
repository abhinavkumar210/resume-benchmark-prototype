# Resume Benchmark Product Specification

Prototype note: this repository captures the deterministic prototype engine. The AI-assisted full-stack implementation is maintained separately as a private product repository.

## Product Name
Resume Benchmark

## Domain
resumebenchmark.com

## Tagline
Measured against the jobs you're applying to.

---

## Problem
Job seekers often apply to multiple jobs but lack a reliable way to know whether their resume aligns with the requirements across those jobs. Existing ATS score tools are often opaque, inconsistent, or provide generic advice that is not grounded in the specific job descriptions a user is targeting.

---

## Solution
Resume Benchmark generates a deterministic, explainable resume score by comparing a user's resume against a user-provided list of job descriptions. The system derives a job-aligned benchmark from the job list, then evaluates the resume against that benchmark using deterministic scoring. An AI layer is used only to explain results and generate ranked, job-specific fixes, without affecting scoring.

---

## Target User
General job seekers. The product does not target or assume any demographic. Personalization is based only on the job descriptions provided by the user.

---

## Inputs (MVP)
1. Resume file (PDF or DOCX)
2. Up to 5 job descriptions (plain text input or uploaded text files)

Notes:
- The job list represents the jobs the user is actively applying to.
- The benchmark is derived from the job list; no role buckets are required.

---

## Outputs (MVP)
A single auto-generated PDF report containing:

1. Overall Resume Benchmark Score (0-100)
2. Percentile (relative to internal baseline distributions plus job-derived benchmark)
3. Subscores (0-100):
   - Job Alignment
   - Signal Strength
   - Structure and ATS Readability
   - Consistency
4. Missing or weak signals (job-derived)
5. Ranked fixes (job-specific; tied to subscores)
6. Notes and limitations (brief)

---

## Scoring Principles (Non-Negotiable)
- Deterministic scoring engine (same inputs always yield the same scores)
- AI does not influence scoring, percentiles, or numeric results
- Recommendations must be tied to extracted features and score deficits
- No invented skills or fabricated achievements

---

## Scoring Overview (MVP)
### Job Alignment
Measures overlap and priority-weighted coverage between:
- job-derived keywords, tools, and skills
- resume-extracted keywords, tools, and skills

### Signal Strength
Measures evidence quality:
- quantification density (numbers or metrics per bullet)
- strong action verb usage
- concrete responsibility statements versus vague claims

### Structure and ATS Readability
Measures parsing and formatting robustness:
- presence of standard section headers
- bullet and line structure consistency
- overly complex formatting flags (tables, multi-column layouts)

### Consistency
Measures internal coherence:
- skills listed versus skills evidenced in experience bullets
- keyword stuffing versus supported claims
- repeated vague statements

---

## Privacy and Data Handling (MVP)
- Uploaded resumes and job descriptions are processed to generate the report.
- Raw uploaded files are deleted after successful report generation.
- Only non-sensitive derived features or aggregates may be retained for system debugging and benchmark improvement.
- No user data is used for model training.
- The product must clearly disclose the deletion policy.

---

## Pricing (MVP)
- $15 per report (one-time purchase)
- No subscription in MVP
- No coaching, calls, or manual rewriting included

---

## Non-Goals (Out of Scope for MVP)
- Resume rewriting or editing services
- Cover letter generation
- Interview prep
- Job application automation
- ATS submission guarantees
- Multiple report formats (PDF-only for MVP)
- Link scraping of job posts (text input only for MVP)

---

## MVP Success Criteria
- End-to-end generation pipeline works locally and deterministically
- Job-list-derived benchmark correctly influences alignment scoring
- Report is clear and matches the numeric scores
- No human intervention is required per report
- Outputs are stable, reproducible, and testable

---

## Implementation Phases (High Level)
1. Job feature extraction to `job_profile.json`
2. Resume feature extraction to `resume_features.json`
3. Deterministic scoring to `scores.json` plus issue flags
4. AI explanation (constrained) to explanation output
5. Report generation to `report.pdf`
6. Delivery and payments later, not part of this local prototype
