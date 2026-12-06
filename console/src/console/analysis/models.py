from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Evidence:
    """A source quotation returned by the Screening service."""

    document_id: str
    text: str
    location: str | None = None


@dataclass(frozen=True, slots=True)
class RequirementResult:
    """A job requirement and its evaluated candidate match."""

    id: str
    requirement: str
    note: str
    match_strength: str
    priority: str
    matched: bool
    jd_evidence: tuple[Evidence, ...]
    resume_evidence: tuple[Evidence, ...]


@dataclass(frozen=True, slots=True)
class SectionResult:
    """An evaluated screening section."""

    id: str
    label: str
    score: int | None
    review: str
    requirements: tuple[RequirementResult, ...]


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    """The completed screening report presented by Console."""

    summary: str
    overall_score: int | None
    matched_skills: tuple[str, ...]
    missing_critical_skills: tuple[str, ...]
    sections: tuple[SectionResult, ...]


@dataclass(frozen=True, slots=True)
class AnalysisServiceError:
    """A structured error returned by the Screening service."""

    code: str
    message: str
    retryable: bool
    retry_after_seconds: int | None = None
