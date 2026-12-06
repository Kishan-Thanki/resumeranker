from __future__ import annotations

SECTION_ORDER: tuple[str, ...] = (
    "skills",
    "experience",
    "education",
    "project",
    "certification",
    "achievement",
    "other",
)

MATCH_LABELS: dict[str, str] = {
    "strong": "Strong",
    "partial": "Partial",
    "weak": "Weak",
    "none": "No Match",
}

VALID_MATCH_STRENGTHS = frozenset(MATCH_LABELS)

VALID_REQUIREMENT_PRIORITIES = frozenset(
    {
        "required",
        "preferred",
        "unspecified",
    }
)

REQUIREMENT_ITEM_TYPE = "requirement_match"

RESUME_DOCUMENT_ID = "resume"
JOB_DESCRIPTION_DOCUMENT_ID = "job-description"
