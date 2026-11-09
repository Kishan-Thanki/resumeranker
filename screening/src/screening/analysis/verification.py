from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from .models import (
    Evidence,
    JobDescriptionExtraction,
    ResumeExtraction,
)


class _ItemWithEvidence(Protocol):
    evidence: Evidence


def _filter_verifiable_items[T: _ItemWithEvidence](
    items: Sequence[T],
    source_text: str,
) -> list[T]:
    """Filter items whose evidence quotation is verbatim in the source text."""
    verified: list[T] = []
    for item in items:
        if is_verbatim_in_source(item.evidence.text, source_text):
            verified.append(item)
    return verified


@dataclass(frozen=True, slots=True)
class VerifiedExtractions:
    """Extracted requirements and claims with verified source evidence."""

    job_description: JobDescriptionExtraction
    resume: ResumeExtraction
    rejected_requirement_count: int
    rejected_claim_count: int


def normalize_text(text: str) -> str:
    """Normalize Unicode punctuation and whitespace for evidence matching."""

    if not isinstance(text, str):
        raise TypeError("Text must be a string.")

    text = unicodedata.normalize("NFKC", text)

    text = (
        text.replace("“", '"')
        .replace("”", '"')
        .replace("‘", "'")
        .replace("’", "'")
        .replace("–", "-")
        .replace("—", "-")
    )

    return " ".join(text.split())


def is_verbatim_in_source(
    quote: str,
    source_text: str,
) -> bool:
    """Check whether a quotation exists within its original source.

    Matching is case-sensitive but tolerates normalized Unicode
    punctuation and whitespace differences.
    """

    if not isinstance(quote, str):
        raise TypeError("Quote must be a string.")

    if not isinstance(source_text, str):
        raise TypeError("Source text must be a string.")

    if not quote.strip() or not source_text.strip():
        return False

    normalized_quote = normalize_text(quote)
    normalized_source = normalize_text(source_text)

    return normalized_quote in normalized_source


def verify_extractions(
    *,
    requirements: JobDescriptionExtraction,
    claims: ResumeExtraction,
    job_description_text: str,
    resume_text: str,
) -> VerifiedExtractions:
    """Verify extracted evidence against its respective source document.

    Requirements are checked against the job description.
    Candidate claims are checked against the resume.

    Unsupported requirements and claims are excluded from the
    returned extractions.
    """

    if not isinstance(requirements, JobDescriptionExtraction):
        raise TypeError("Requirements must be a JobDescriptionExtraction instance.")

    if not isinstance(claims, ResumeExtraction):
        raise TypeError("Claims must be a ResumeExtraction instance.")

    if not isinstance(job_description_text, str):
        raise TypeError("Job description text must be a string.")

    if not isinstance(resume_text, str):
        raise TypeError("Resume text must be a string.")

    verified_requirements = _filter_verifiable_items(
        requirements.requirements,
        job_description_text,
    )

    verified_claims = _filter_verifiable_items(
        claims.claims,
        resume_text,
    )

    return VerifiedExtractions(
        job_description=JobDescriptionExtraction(
            requirements=verified_requirements,
        ),
        resume=ResumeExtraction(
            claims=verified_claims,
        ),
        rejected_requirement_count=(
            len(requirements.requirements) - len(verified_requirements)
        ),
        rejected_claim_count=(len(claims.claims) - len(verified_claims)),
    )
