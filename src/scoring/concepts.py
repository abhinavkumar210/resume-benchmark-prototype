from __future__ import annotations

from typing import Dict, List, Set


# These are GENERAL concepts that show up across many job families.
# Keep it small and stable. This is not "your resume" specific.
BASE_CONCEPTS: Dict[str, Set[str]] = {
    # broad technical / analytical concepts
    "machine learning": {
        "model", "models", "training", "train", "inference", "predict", "prediction",
        "classifier", "classification", "regression", "loss", "accuracy", "f1", "macro-f1",
        "neural", "cnn", "rnn", "transformer", "bert", "distilbert",
        "nlp", "computer vision", "feature engineering", "tf-idf",
    },
    "data pipelines": {
        "pipeline", "pipelines", "etl", "elt", "ingestion", "orchestration",
        "airflow", "dag", "batch", "stream", "kafka",
    },
    "deep learning": {
        "neural", "cnn", "transformer", "backprop", "embedding", "fine-tune", "fine tuned", "finetune",
    },

    # non-technical concepts
    "project management": {
        "timeline", "timelines", "milestone", "milestones", "roadmap",
        "stakeholder", "stakeholders", "scrum", "sprint", "standup",
        "kanban", "jira",
    },
    "customer service": {
        "tickets", "ticket", "calls", "call", "inbound", "outbound",
        "escalation", "escalations", "resolved", "resolution", "csat", "sla",
    },
    "sales": {
        "pipeline", "quota", "territory", "prospecting", "closed", "closing",
        "crm", "leads", "deal", "deals", "revenue",
    },
    "operations": {
        "process", "procedures", "workflow", "workflows", "sop", "compliance",
        "incident", "incidents", "runbook", "reliability",
    },
    "communication": {
        "presented", "presentation", "documented", "documentation",
        "cross-functional", "stakeholders", "reports", "reporting",
    },
}

# Tool aliases (also general)
TERM_ALIASES: Dict[str, Set[str]] = {
    "pytorch": {"pytorch", "torch"},
    "tensorflow": {"tensorflow", "tf"},
    "sql": {"sql", "postgres", "mysql", "sqlite"},
    "docker": {"docker", "container", "containers"},
}


def looks_like_tool_term(term: str) -> bool:
    """
    Heuristic: tools/tech tokens usually work well with exact matching + aliases.
    """
    t = term.lower()
    if t in TERM_ALIASES:
        return True
    # single-token uppercase-ish or short tokens often are tools/acronyms, but we keep it simple here
    if " " not in t and (len(t) <= 6):
        # examples: sql, aws, crm, sla, kpi
        return True
    return False


def satisfies_term(text: str, term: str) -> bool:
    """
    General term satisfaction:
    - For tool-like terms: check aliases/exact
    - For concept-like terms: check BASE_CONCEPTS indicators
    - Otherwise: substring match
    """
    low = text.lower()
    t = term.lower()

    # Tool aliases are the most exact signal, so check them first.
    if t in TERM_ALIASES:
        return any(a in low for a in TERM_ALIASES[t])

    # Concept families let the prototype give credit for evidence that is
    # semantically close even when the exact phrase is absent.
    if t in BASE_CONCEPTS and (not looks_like_tool_term(t)):
        return any(ind in low for ind in BASE_CONCEPTS[t])

    return t in low


def missing_terms(text: str, terms: List[str]) -> List[str]:
    low = text.lower()
    return [t for t in terms if not satisfies_term(low, t)]
