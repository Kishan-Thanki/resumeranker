from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field

MatchStrength = Literal["strong", "partial", "weak", "none"]

SectionCategory = Literal[
    "skills",
    "experience",
    "education",
    "project",
    "certification",
    "achievement",
    "other",
]

RequirementPriority = Literal[
    "required",
    "preferred",
    "unspecified",
]


class _AnalysisModel(BaseModel):
    """Base configuration for analysis data models."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


class Evidence(_AnalysisModel):
    """A quotation and its optional location within a source document."""

    text: str = Field(
        min_length=1,
        max_length=400,
        description="Exact quotation from the source document. Do not paraphrase.",
    )
    location: str | None = Field(
        default=None,
        max_length=120,
        description="Document heading or section where the quotation appears.",
    )


class RequirementDraft(_AnalysisModel):
    """A job requirement extracted by the AI."""

    id: str | None = Field(
        default=None,
        min_length=1,
        description="Unique identifier assigned to the requirement.",
    )
    section: SectionCategory = Field(
        description="Category this requirement belongs to.",
    )
    priority: RequirementPriority = Field(
        default="unspecified",
        description="Importance explicitly stated in the job description.",
    )
    description: str = Field(
        min_length=1,
        max_length=160,
        description="Concise description of the job requirement.",
    )
    evidence: Evidence


class ResumeClaimDraft(_AnalysisModel):
    """A resume claim extracted by the AI."""

    id: str | None = Field(
        default=None,
        min_length=1,
        description="Unique identifier assigned to the candidate claim.",
    )
    section: SectionCategory = Field(
        description="Category this candidate claim belongs to.",
    )
    description: str = Field(
        min_length=1,
        max_length=160,
        description="Concise description of the candidate's claim.",
    )
    evidence: Evidence


class JobDescriptionExtraction(_AnalysisModel):
    """Structured requirements extracted from a job description."""

    requirements: list[RequirementDraft]


class ResumeExtraction(_AnalysisModel):
    """Structured claims extracted from a resume."""

    claims: list[ResumeClaimDraft]


class MatchVerdict(_AnalysisModel):
    """The judgment on how a candidate meets a specific requirement."""

    id: str = Field(
        min_length=1,
        description="The ID of the requirement this verdict answers.",
    )
    match_strength: MatchStrength = Field(
        description="How strongly the candidate meets this requirement.",
    )
    supporting_claim_ids: list[str] = Field(
        default_factory=list,
        description="IDs of resume claims supporting this requirement.",
    )
    note: str | None = Field(
        default=None,
        max_length=300,
        description="Factual summary of the match or missing aspects.",
    )


class RequirementMatch(_AnalysisModel):
    """An evaluated requirement with its matching evidence."""

    id: str = Field(min_length=1)
    section: SectionCategory
    priority: RequirementPriority = "unspecified"
    requirement: str = Field(min_length=1)
    jd_evidence: Evidence
    match_strength: MatchStrength
    resume_evidence: list[Evidence] = Field(default_factory=list)
    note: str | None = Field(default=None, max_length=300)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def matched(self) -> bool:
        """Whether the requirement has a strong or partial match."""

        return self.match_strength in ("strong", "partial")


class SectionVerdict(_AnalysisModel):
    """The judgment for an entire section's score and qualitative review."""

    id: str = Field(
        min_length=1,
        description="The section identifier.",
    )
    score: int = Field(
        ge=0,
        le=100,
        description="Deterministically calculated section score.",
    )
    review: str = Field(
        min_length=1,
        max_length=400,
        description="Qualitative review of the section.",
    )


class SectionScore(_AnalysisModel):
    """The calculated score and evaluated requirements for a section."""

    id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    score: int = Field(ge=0, le=100)
    review: str = Field(min_length=1, max_length=400)
    requirements: list[RequirementMatch] = Field(default_factory=list)


class AnalysisReport(_AnalysisModel):
    """The final completed analysis report."""

    complete_analysis: str = Field(min_length=1)
    overall_score: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Overall requirement-coverage score.",
    )
    matched_skills: list[str] = Field(default_factory=list)
    missing_critical_skills: list[str] = Field(default_factory=list)
    sections: list[SectionScore] = Field(default_factory=list)
