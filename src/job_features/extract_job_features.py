from __future__ import annotations

import json
import os
import re
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from .schema import JobDocFeatures, JobProfile


# ----------------------------
# Config (MVP defaults)
# ----------------------------
REPO_ROOT = Path(__file__).resolve().parents[2]  # src/.. -> repo root
JOBS_DIR = REPO_ROOT / "data" / "jobs"
OUT_PATH = REPO_ROOT / "data" / "benchmarks" / "job_profile.json"

VERSION = "0.1.0"
MAX_JOBS = 5

# Lightweight stopwords (keep small; we care about technical terms)
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "in", "into", "is", "it", "its", "of", "on", "or", "our", "that", "the", "their",
    "they", "this", "to", "was", "we", "will", "with", "you", "your",
}

JD_NOISE_TERMS = {
    # work authorization / legal boilerplate
    "authorization", "authorized", "eligible", "sponsorship", "visa", "sponsor",
    "citizen", "citizenship", "uscis", "e-verify", "everify", "w2",
    "united", "states", "u.s", "us", "work",

    # generic job-post fluff
    "about", "candidate", "opportunity", "team", "role", "company", "position",
    "required", "preferred", "must", "nice", "plus",

    # location/time boilerplate (we don’t want these treated as skills)
    "hybrid", "remote", "onsite", "on-site", "hq", "nyc",

    # time/day/month tokens
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "week", "weeks", "month", "months", "year", "years", "day", "days",

    # job-board / application boilerplate
    "apply", "applying", "application", "apply now", "apply externally",
    "posted", "posted ago", "ago", "view application", "share", "saved",
    "job", "jobs", "full-time", "full time", "part-time", "part time",
    "contract", "internship", "intern", "hour", "hours", "hr",
    "pay", "paid", "salary", "compensation", "benefits",
    "location", "locations", "based", "onsite", "remote", "hybrid",
    "schedule", "shift", "weekday", "weekend",
    "equal opportunity", "eoe",

}

# Common resume/job section-ish headings that appear in JDs
JD_HEADING_HINTS = {
    "responsibilities", "requirements", "qualifications", "preferred",
    "nice to have", "what you will do", "what you'll do", "what you bring",
}

# Simple patterns for “required” vs “preferred”
RE_REQUIRED = re.compile(r"\b(required|must have|must-have|need to|you must)\b", re.IGNORECASE)
RE_PREFERRED = re.compile(r"\b(preferred|nice to have|nice-to-have|a plus|plus if)\b", re.IGNORECASE)

# Seniority signals (not demographic, purely role seniority)
SENIORITY_TERMS = ["intern", "junior", "entry", "mid", "senior", "staff", "principal", "lead", "manager", "director"]

# Action verbs (seed list; we can expand later)
ACTION_VERBS = [
    "build", "design", "develop", "implement", "own", "lead", "drive", "deliver",
    "optimize", "improve", "maintain", "scale", "architect", "collaborate",
    "analyze", "evaluate", "debug", "test", "deploy", "automate", "integrate",
]

# A small dictionary of common tools/skills for better precision (MVP starter).
# We will expand this later, but this gets us strong initial results.
TOOL_TERMS = {
    "aws", "gcp", "azure", "docker", "kubernetes", "terraform", "ansible",
    "linux", "git", "github", "gitlab", "ci", "cd", "cicd",
    "postgres", "mysql", "mongodb", "redis", "kafka", "spark",
    "react", "node", "express", "django", "flask", "fastapi",
    "pytorch", "tensorflow", "scikit", "sklearn",
    "grpc", "rest", "graphql",
}

SKILL_TERMS = {
    "python", "java", "c++", "cpp", "c#", "golang", "go", "javascript", "typescript", "sql",
    "machine learning", "deep learning", "nlp", "computer vision",
    "distributed systems", "microservices", "data pipelines", "system design",
    "algorithms", "data structures",
}


# ----------------------------
# Helpers
# ----------------------------
def _read_text_file(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def _normalize_text(text: str) -> str:
    # Normalize whitespace; keep basic punctuation for phrase extraction
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def _is_noise_token(t: str) -> bool:
    if t in STOPWORDS:
        return True
    if t in JD_NOISE_TERMS:
        return True
    # remove pure numbers and short numeric-like tokens
    if t.isdigit():
        return True
    # remove tokens that are mostly digits (e.g. "2026", "12", "5+")
    if sum(ch.isdigit() for ch in t) >= max(2, len(t) // 2):
        return True
    return False

def _is_noise_phrase(phrase: str) -> bool:
    p = phrase.lower().strip()
    if not p:
        return True

    # kill common job-board boilerplate phrases
    bad_substrings = [
        "posted", "ago", "apply", "application", "view", "share", "saved",
        "full time", "part time", "equal opportunity",
    ]
    if any(b in p for b in bad_substrings):
        return True

    # if phrase is mostly noise tokens, drop it
    parts = p.split()
    if len(parts) >= 2:
        noise_parts = sum(1 for w in parts if _is_noise_token(w) or w in JD_NOISE_TERMS)
        if noise_parts / len(parts) >= 0.5:
            return True

    return False


def _tokenize(text: str) -> List[str]:
    tokens = re.findall(r"[a-zA-Z0-9\+\#\.]+", text.lower())
    normed = []
    for t in tokens:
        t = t.strip(".")
        if len(t) <= 1:
            continue
        if _is_noise_token(t):
            continue
        normed.append(t)
    return normed


def _count_phrases(text: str, phrases: Iterable[str]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    low = text.lower()
    for p in phrases:
        p_low = p.lower()
        # Count occurrences in a simple way
        out[p_low] = len(re.findall(r"\b" + re.escape(p_low) + r"\b", low))
    # Remove zeros
    return {k: v for k, v in out.items() if v > 0}


def _extract_title_terms(text: str) -> Dict[str, int]:
    # Heuristic: first non-empty line often contains the title
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    if not lines:
        return {}
    title = lines[0].lower()
    tokens = [t for t in re.findall(r"[a-zA-Z0-9]+", title) if t not in STOPWORDS]
    return dict(Counter(tokens))

def _extract_auto_terms(tokens: List[str], max_terms: int = 80) -> Dict[str, int]:
    """
    Domain-agnostic term mining:
    - unigram + bigram counts
    - filtered by STOPWORDS/JD_NOISE_TERMS via _is_noise_token()
    """
    # unigrams
    uni = [t for t in tokens if not _is_noise_token(t)]
    uni_counts = Counter(uni)

    # bigrams
    bigrams = []
    for i in range(len(uni) - 1):
        a, b = uni[i], uni[i + 1]
        if _is_noise_token(a) or _is_noise_token(b):
            continue
        bigrams.append(f"{a} {b}")
    bi_counts = Counter(bigrams)

    # combine: prioritize bigrams a bit
    combined = Counter()
    combined.update(uni_counts)
    for k, v in bi_counts.items():
        combined[k] += 2 * v

    # remove very low-signal tokens
    def ok_term(t: str) -> bool:
        if len(t) <= 2:
            return False
        if t.isdigit():
            return False
        return True

    filtered = Counter({k: v for k, v in combined.items() if ok_term(k)})

    # remove noisy phrases like "posted ago", "apply now", etc.
    filtered = Counter({k: v for k, v in filtered.items() if not _is_noise_phrase(k)})

    return dict(filtered.most_common(max_terms))


def _extract_requirement_terms(text: str) -> Tuple[Dict[str, int], Dict[str, int]]:
    """
    Extract terms from lines that appear under "required" or "preferred" signals.
    We keep it simple: scan line-by-line and classify based on cue words.
    """
    must = Counter()
    nice = Counter()
    for line in text.split("\n"):
        l = line.strip()
        if not l:
            continue
        low = l.lower()

        bucket = None
        if RE_REQUIRED.search(low):
            bucket = "must"
        elif RE_PREFERRED.search(low):
            bucket = "nice"

        if bucket is None:
            continue

        toks = _tokenize(low)
        # Keep only "interesting" tokens (filter stopwords already)
        for t in toks:
            # ignore cue words themselves
            if t in {"required", "preferred", "must", "have", "need", "plus", "nice"}:
                continue
            if _is_noise_token(t):
                continue
            if bucket == "must":
                must[t] += 1
            else:
                nice[t] += 1

    return dict(must), dict(nice)


def _extract_action_verbs(text: str) -> Dict[str, int]:
    # Count occurrences of action verbs as whole words
    return _count_phrases(text, ACTION_VERBS)


def _extract_seniority_flags(text: str) -> Dict[str, int]:
    low = text.lower()
    flags = {}
    for s in SENIORITY_TERMS:
        flags[s] = len(re.findall(r"\b" + re.escape(s) + r"\b", low))
    return {k: v for k, v in flags.items() if v > 0}


def _extract_tool_skill_terms(text: str) -> Tuple[Dict[str, int], Dict[str, int]]:
    low = text.lower()

    tool_counts = Counter()
    for t in TOOL_TERMS:
        t_low = t.lower()
        # handle special multi-token terms (like cicd) as simple word boundaries too
        tool_counts[t_low] += len(re.findall(r"\b" + re.escape(t_low) + r"\b", low))

    skill_counts = Counter()
    for s in SKILL_TERMS:
        s_low = s.lower()
        # multi-word skills get a simple substring boundary-ish match
        if " " in s_low:
            skill_counts[s_low] += len(re.findall(r"\b" + re.escape(s_low) + r"\b", low))
        else:
            skill_counts[s_low] += len(re.findall(r"\b" + re.escape(s_low) + r"\b", low))

    tool_counts = Counter({k: v for k, v in tool_counts.items() if v > 0})
    skill_counts = Counter({k: v for k, v in skill_counts.items() if v > 0})
    return dict(skill_counts), dict(tool_counts)


def _extract_responsibility_phrases(tokens: List[str]) -> Dict[str, int]:
    """
    Cheap, deterministic phrase extraction:
    - Build 2-grams from tokens
    - Keep phrases containing at least one "technical-ish" token (letters+digits)
    """
    bigrams = []
    for i in range(len(tokens) - 1):
        a, b = tokens[i], tokens[i + 1]
        phrase = f"{a} {b}"
        # filter out low-signal bigrams
        if a in STOPWORDS or b in STOPWORDS:
            continue
        # avoid pure numeric
        if a.isdigit() and b.isdigit():
            continue
        bigrams.append(phrase)

    counts = Counter(bigrams)
    # Keep top-ish phrases (cap to keep output sane)
    # We'll keep phrases with count >= 2 OR the top 30 if all are 1
    if not counts:
        return {}
    strong = {k: v for k, v in counts.items() if v >= 2}
    if strong:
        # cap to top 50
        return dict(Counter(strong).most_common(50))
    return dict(counts.most_common(30))


def _job_frequency(per_job_terms: List[Dict[str, int]]) -> Dict[str, float]:
    """
    Compute term -> fraction of jobs where the term appears at least once.
    """
    if not per_job_terms:
        return {}
    job_count = len(per_job_terms)
    present = Counter()
    for d in per_job_terms:
        for term in d.keys():
            present[term] += 1
    return {t: present[t] / job_count for t in present}


def _priority_buckets(freq: Dict[str, float]) -> Dict[str, List[str]]:
    """
    Derive “critical/important/nice” based on how often a term appears across the job list.
    Thresholds are MVP defaults and can be tuned later.
    """
    # These thresholds intentionally reward repeated demand across the job set
    # instead of single-post noise.
    critical = sorted([t for t, f in freq.items() if f >= 0.60])   # 3/5 jobs
    important = sorted([t for t, f in freq.items() if 0.40 <= f < 0.60])  # 2/5 jobs
    nice = sorted([t for t, f in freq.items() if 0.20 <= f < 0.40])  # 1/5 jobs
    return {"critical": critical, "important": important, "nice": nice}


# ----------------------------
# Main extraction
# ----------------------------
def extract_job_doc_features(text: str, source_name: str) -> JobDocFeatures:
    text = _normalize_text(text)
    tokens = _tokenize(text)


    skill_terms, tool_terms = _extract_tool_skill_terms(text)
    title_terms = _extract_title_terms(text)
    action_verbs = _extract_action_verbs(text)
    must_terms, nice_terms = _extract_requirement_terms(text)
    seniority_flags = _extract_seniority_flags(text)
    resp_phrases = _extract_responsibility_phrases(tokens)
    auto_terms = _extract_auto_terms(tokens)

    return JobDocFeatures(
        source_name=source_name,
        raw_char_count=len(text),
        raw_word_count=len(tokens),
        skill_terms=skill_terms,
        tool_terms=tool_terms,
        title_terms=title_terms,
        action_verbs=action_verbs,
        responsibility_phrases=resp_phrases,
        auto_terms=auto_terms,
        must_have_terms=must_terms,
        nice_to_have_terms=nice_terms,
        seniority_flags=seniority_flags,
    )


def build_job_profile(job_texts: List[Tuple[str, str]], max_jobs: int = MAX_JOBS) -> JobProfile:
    # job_texts: list of (source_name, raw_text)
    job_texts = job_texts[:max_jobs]
    per_job = [extract_job_doc_features(txt, name) for name, txt in job_texts]

    job_count = len(per_job)
    total_words = sum(j.raw_word_count for j in per_job)
    avg_words = (total_words / job_count) if job_count else 0.0

    # Aggregate totals by group
    totals: Dict[str, Counter] = {
        "skill_terms": Counter(),
        "tool_terms": Counter(),
        "title_terms": Counter(),
        "action_verbs": Counter(),
        "responsibility_phrases": Counter(),
        "auto_terms": Counter(),
        "must_have_terms": Counter(),
        "nice_to_have_terms": Counter(),
    }
    seniority_summary = Counter()

    for j in per_job:
        totals["skill_terms"].update(j.skill_terms)
        totals["tool_terms"].update(j.tool_terms)
        totals["title_terms"].update(j.title_terms)
        totals["action_verbs"].update(j.action_verbs)
        totals["responsibility_phrases"].update(j.responsibility_phrases)
        totals["auto_terms"].update(j.auto_terms)
        totals["must_have_terms"].update(j.must_have_terms)
        totals["nice_to_have_terms"].update(j.nice_to_have_terms)
        seniority_summary.update(j.seniority_flags)

    # Job-frequency (how common per term across job list)
    # We compute frequency across the union of important term groups (skills/tools/must/nice/title)
    per_job_union_terms: List[Dict[str, int]] = []
    for j in per_job:
        union = {}
        # We only use signals that most directly reflect role requirements when
        # deciding cross-job priority.
        for grp in (j.skill_terms, j.tool_terms, j.must_have_terms):
            union.update({k: 1 for k in grp.keys()})
        per_job_union_terms.append(union)


    freq = _job_frequency(per_job_union_terms)
    priority_terms = _priority_buckets(freq)

    # Convert totals counters to plain dicts, with caps for sanity
    def cap_counter(c: Counter, n: int) -> Dict[str, int]:
        return dict(c.most_common(n))

    totals_dict: Dict[str, Dict[str, int]] = {
        "skill_terms": cap_counter(totals["skill_terms"], 200),
        "tool_terms": cap_counter(totals["tool_terms"], 200),
        "title_terms": cap_counter(totals["title_terms"], 100),
        "action_verbs": cap_counter(totals["action_verbs"], 100),
        "responsibility_phrases": cap_counter(totals["responsibility_phrases"], 200),
        "auto_terms": cap_counter(totals["auto_terms"], 200),
        "must_have_terms": cap_counter(totals["must_have_terms"], 200),
        "nice_to_have_terms": cap_counter(totals["nice_to_have_terms"], 200),
    }

    # Cap frequency list too
    freq_capped = dict(Counter(freq).most_common(500))

    return JobProfile(
        version=VERSION,
        max_jobs=max_jobs,
        job_count=job_count,
        total_word_count=total_words,
        avg_word_count=avg_words,
        job_frequency=freq_capped,
        totals=totals_dict,
        priority_terms=priority_terms,
        seniority_summary=dict(seniority_summary),
        per_job=per_job,
    )


def load_jobs_from_dir(jobs_dir: Path) -> List[Tuple[str, str]]:
    if not jobs_dir.exists():
        raise FileNotFoundError(f"Jobs directory not found: {jobs_dir}")
    files = sorted([p for p in jobs_dir.iterdir() if p.is_file() and p.suffix.lower() in {".txt"}])
    job_texts = []
    for p in files:
        job_texts.append((p.name, _read_text_file(p)))
    return job_texts


def main() -> None:
    job_texts = load_jobs_from_dir(JOBS_DIR)
    if not job_texts:
        raise RuntimeError(f"No .txt job descriptions found in {JOBS_DIR}")

    profile = build_job_profile(job_texts, max_jobs=MAX_JOBS)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8") as f:
        json.dump(profile.to_dict(), f, indent=2, ensure_ascii=False)

    print(f"[OK] Wrote job profile: {OUT_PATH}")
    print(f"     jobs_used={profile.job_count} max_jobs={profile.max_jobs} avg_words={profile.avg_word_count:.1f}")
    print(f"     priority_terms: critical={len(profile.priority_terms['critical'])} "
          f"important={len(profile.priority_terms['important'])} nice={len(profile.priority_terms['nice'])}")


if __name__ == "__main__":
    main()
