# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

import pytest

from screening.analysis.models import (
    Evidence,
    JobDescriptionExtraction,
    RequirementDraft,
    ResumeClaimDraft,
    ResumeExtraction,
)
from screening.analysis.verification import (
    VerifiedExtractions,
    is_verbatim_in_source,
    normalize_text,
    verify_extractions,
)


def _make_requirement(
    text: str,
    *,
    identifier: str = "requirement-0001",
) -> RequirementDraft:
    return RequirementDraft(
        id=identifier,
        section="skills",
        description="Python experience",
        evidence=Evidence(text=text),
    )


def _make_claim(
    text: str,
    *,
    identifier: str = "claim-0001",
) -> ResumeClaimDraft:
    return ResumeClaimDraft(
        id=identifier,
        section="skills",
        description="Python experience",
        evidence=Evidence(text=text),
    )


def test_normalize_text_collapses_whitespace() -> None:
    assert normalize_text("Python   experience\n\twith APIs") == (
        "Python experience with APIs"
    )


def test_normalize_text_normalizes_unicode_punctuation() -> None:
    result = normalize_text(
        "Experienced with “Python” and ‘FastAPI’—daily.",
    )

    assert result == "Experienced with \"Python\" and 'FastAPI'-daily."


def test_normalize_text_normalizes_compatibility_characters() -> None:
    assert normalize_text("Ｐｙｔｈｏｎ") == "Python"


@pytest.mark.parametrize(
    ("quote", "source"),
    [
        ("Python developer", "Experienced Python developer"),
        ("Python  developer", "Python developer"),
        ("Ｐｙｔｈｏｎ", "Python"),
        ("Built with “Python”", 'Built with "Python"'),
    ],
)
def test_is_verbatim_in_source_accepts_normalized_quotes(
    quote: str,
    source: str,
) -> None:
    assert is_verbatim_in_source(quote, source)


def test_is_verbatim_in_source_is_case_sensitive() -> None:
    assert not is_verbatim_in_source(
        "python developer",
        "Python developer",
    )


@pytest.mark.parametrize(
    ("quote", "source"),
    [
        ("", "Python developer"),
        ("   ", "Python developer"),
        ("Python", ""),
        ("Python", "   "),
    ],
)
def test_is_verbatim_in_source_rejects_empty_text(
    quote: str,
    source: str,
) -> None:
    assert not is_verbatim_in_source(quote, source)


def test_normalize_text_rejects_non_string() -> None:
    with pytest.raises(TypeError, match="Text must be a string"):
        normalize_text(None)  # type: ignore[arg-type]


def test_is_verbatim_in_source_rejects_non_string_quote() -> None:
    with pytest.raises(TypeError, match="Quote must be a string"):
        is_verbatim_in_source(None, "Python")  # type: ignore[arg-type]


def test_is_verbatim_in_source_rejects_non_string_source() -> None:
    with pytest.raises(TypeError, match="Source text must be a string"):
        is_verbatim_in_source("Python", None)  # type: ignore[arg-type]


def test_verify_extractions_preserves_valid_evidence() -> None:
    requirements = JobDescriptionExtraction(
        requirements=[
            _make_requirement(
                "Strong Python experience is required.",
            ),
        ],
    )

    claims = ResumeExtraction(
        claims=[
            _make_claim("Developed applications using Python."),
        ],
    )

    result = verify_extractions(
        requirements=requirements,
        claims=claims,
        job_description_text=(
            "Strong Python experience is required. "
            "Candidates should demonstrate practical experience."
        ),
        resume_text="Developed applications using Python.",
    )

    assert isinstance(result, VerifiedExtractions)
    assert result.job_description == requirements
    assert result.resume == claims
    assert result.rejected_requirement_count == 0
    assert result.rejected_claim_count == 0


def test_verify_extractions_discards_invalid_requirement_evidence() -> None:
    requirements = JobDescriptionExtraction(
        requirements=[
            _make_requirement(
                "Strong Python experience is required.",
                identifier="valid",
            ),
            _make_requirement(
                "Expertise in Kubernetes is mandatory.",
                identifier="invalid",
            ),
        ],
    )

    result = verify_extractions(
        requirements=requirements,
        claims=ResumeExtraction(claims=[]),
        job_description_text="Strong Python experience is required.",
        resume_text="",
    )

    assert [item.id for item in result.job_description.requirements] == [
        "valid",
    ]
    assert result.rejected_requirement_count == 1


def test_verify_extractions_discards_invalid_resume_claim_evidence() -> None:
    claims = ResumeExtraction(
        claims=[
            _make_claim(
                "Developed applications using Python.",
                identifier="valid",
            ),
            _make_claim(
                "Five years of Kubernetes experience.",
                identifier="invalid",
            ),
        ],
    )

    result = verify_extractions(
        requirements=JobDescriptionExtraction(requirements=[]),
        claims=claims,
        job_description_text="",
        resume_text="Developed applications using Python.",
    )

    assert [item.id for item in result.resume.claims] == ["valid"]
    assert result.rejected_claim_count == 1


def test_verify_extractions_rejects_invalid_requirement_input() -> None:
    with pytest.raises(
        TypeError,
        match="JobDescriptionExtraction",
    ):
        verify_extractions(
            requirements=None,  # type: ignore[arg-type]
            claims=ResumeExtraction(claims=[]),
            job_description_text="Python",
            resume_text="Python",
        )


def test_verify_extractions_rejects_invalid_claim_input() -> None:
    with pytest.raises(
        TypeError,
        match="ResumeExtraction",
    ):
        verify_extractions(
            requirements=JobDescriptionExtraction(requirements=[]),
            claims=None,  # type: ignore[arg-type]
            job_description_text="Python",
            resume_text="Python",
        )


def test_verify_extractions_rejects_non_string_document_text() -> None:
    requirements = JobDescriptionExtraction(requirements=[])
    claims = ResumeExtraction(claims=[])

    with pytest.raises(
        TypeError,
        match="Job description text must be a string",
    ):
        verify_extractions(
            requirements=requirements,
            claims=claims,
            job_description_text=None,  # type: ignore[arg-type]
            resume_text="Python",
        )

    with pytest.raises(
        TypeError,
        match="Resume text must be a string",
    ):
        verify_extractions(
            requirements=requirements,
            claims=claims,
            job_description_text="Python",
            resume_text=None,  # type: ignore[arg-type]
        )


def test_verify_extractions_handles_empty_extractions() -> None:
    result = verify_extractions(
        requirements=JobDescriptionExtraction(requirements=[]),
        claims=ResumeExtraction(claims=[]),
        job_description_text="Python experience required.",
        resume_text="Python developer.",
    )

    assert result.job_description.requirements == []
    assert result.resume.claims == []
    assert result.rejected_requirement_count == 0
    assert result.rejected_claim_count == 0
