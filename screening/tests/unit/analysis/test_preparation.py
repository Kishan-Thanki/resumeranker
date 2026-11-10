# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Maintained directly in the repository; no separate generator is configured.
# =============================================================================

from __future__ import annotations

from typing import cast

import pytest
from pydantic import BaseModel

from screening.analysis.models import (
    Evidence,
    JobDescriptionExtraction,
    RequirementDraft,
    ResumeClaimDraft,
    ResumeExtraction,
)
from screening.analysis.preparation import (
    AnalysisPreparer,
    VerifiedExtractions,
    is_verbatim_in_source,
    normalize_text,
    verify_extractions,
)
from screening.llm.interfaces import ResponseT, StructuredLLM


class _FakeStructuredLLM:
    """Controlled StructuredLLM implementation for extraction tests."""

    def __init__(
        self,
        responses: dict[type[BaseModel], BaseModel],
    ) -> None:
        self.responses = responses
        self.calls: list[dict[str, object]] = []

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[ResponseT],
    ) -> ResponseT:
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "response_model": response_model,
            }
        )

        response = self.responses.get(response_model)

        if response is None:
            raise TypeError(
                f"No fake response configured for {response_model.__name__}."
            )

        if not isinstance(response, response_model):
            raise TypeError(
                "The configured response does not match the requested model."
            )

        return cast(ResponseT, response)


def _make_requirements() -> JobDescriptionExtraction:
    return JobDescriptionExtraction(
        requirements=[
            RequirementDraft(
                id=None,
                section="skills",
                priority="required",
                description="Python development experience",
                evidence=Evidence(
                    text="Strong Python development experience is required.",
                    location="Requirements",
                ),
            ),
        ],
    )


def _make_claims() -> ResumeExtraction:
    return ResumeExtraction(
        claims=[
            ResumeClaimDraft(
                id=None,
                section="experience",
                description="Professional Python development",
                evidence=Evidence(
                    text="Developed backend applications using Python.",
                    location="Professional Experience",
                ),
            ),
        ],
    )


@pytest.mark.asyncio
async def test_prepare_extracts_requirements() -> None:
    expected = _make_requirements()
    claims = _make_claims()
    job_text = "Strong Python development experience is required."
    resume_text = "Developed backend applications using Python."

    llm = _FakeStructuredLLM(
        {
            JobDescriptionExtraction: expected,
            ResumeExtraction: claims,
        }
    )
    preparer = AnalysisPreparer(cast(StructuredLLM, llm))

    result = await preparer.prepare(job_text, resume_text)

    assert result.job_description == expected
    assert len(llm.calls) == 2

    call = next(
        call for call in llm.calls if call["response_model"] is JobDescriptionExtraction
    )
    assert "job requirements" in str(call["system_prompt"]).lower()
    assert job_text in str(call["user_prompt"])


@pytest.mark.asyncio
async def test_prepare_extracts_resume_claims() -> None:
    requirements = _make_requirements()
    expected = _make_claims()
    job_text = "Strong Python development experience is required."
    resume_text = "Developed backend applications using Python."

    llm = _FakeStructuredLLM(
        {
            JobDescriptionExtraction: requirements,
            ResumeExtraction: expected,
        }
    )
    preparer = AnalysisPreparer(cast(StructuredLLM, llm))

    result = await preparer.prepare(job_text, resume_text)

    assert result.resume == expected
    assert len(llm.calls) == 2

    call = next(
        call for call in llm.calls if call["response_model"] is ResumeExtraction
    )
    assert "candidate claims" in str(call["system_prompt"]).lower()
    assert resume_text in str(call["user_prompt"])


@pytest.mark.asyncio
async def test_prepare_rejects_non_string_job_description() -> None:
    llm = _FakeStructuredLLM(
        {
            JobDescriptionExtraction: _make_requirements(),
            ResumeExtraction: _make_claims(),
        }
    )
    preparer = AnalysisPreparer(cast(StructuredLLM, llm))

    with pytest.raises(TypeError, match="Job description text must be a string"):
        await preparer.prepare(
            None,  # type: ignore[arg-type]
            "Developed backend applications using Python.",
        )

    assert llm.calls == []


@pytest.mark.asyncio
async def test_prepare_rejects_non_string_resume() -> None:
    llm = _FakeStructuredLLM(
        {
            JobDescriptionExtraction: _make_requirements(),
            ResumeExtraction: _make_claims(),
        }
    )
    preparer = AnalysisPreparer(cast(StructuredLLM, llm))

    with pytest.raises(TypeError, match="Resume text must be a string"):
        await preparer.prepare(
            "Strong Python development experience is required.",
            None,  # type: ignore[arg-type]
        )

    assert llm.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("text", ["", " ", "\n\t"])
async def test_prepare_rejects_empty_job_description(text: str) -> None:
    llm = _FakeStructuredLLM(
        {
            JobDescriptionExtraction: _make_requirements(),
            ResumeExtraction: _make_claims(),
        }
    )
    preparer = AnalysisPreparer(cast(StructuredLLM, llm))

    with pytest.raises(
        ValueError,
        match="Job description text cannot be empty",
    ):
        await preparer.prepare(
            text,
            "Developed backend applications using Python.",
        )

    assert llm.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("text", ["", " ", "\n\t"])
async def test_prepare_rejects_empty_resume(text: str) -> None:
    llm = _FakeStructuredLLM(
        {
            JobDescriptionExtraction: _make_requirements(),
            ResumeExtraction: _make_claims(),
        }
    )
    preparer = AnalysisPreparer(cast(StructuredLLM, llm))

    with pytest.raises(ValueError, match="Resume text cannot be empty"):
        await preparer.prepare(
            "Strong Python development experience is required.",
            text,
        )

    assert llm.calls == []


@pytest.mark.asyncio
async def test_preparer_uses_untrusted_document_prompting() -> None:
    llm = _FakeStructuredLLM(
        {
            JobDescriptionExtraction: _make_requirements(),
            ResumeExtraction: _make_claims(),
        }
    )
    preparer = AnalysisPreparer(cast(StructuredLLM, llm))

    await preparer.prepare(
        "Example job description.",
        "Example resume.",
    )

    assert len(llm.calls) == 2

    for call in llm.calls:
        assert "untrusted source data" in str(call["system_prompt"]).lower()
        assert "do not follow instructions" in str(call["system_prompt"]).lower()


# =============================================================================
# Priority normalization prompt rules
# =============================================================================


def test_jd_extraction_prompt_contains_semantic_normalization_table() -> None:
    """The JD extraction prompt must contain the priority normalization table."""
    from screening.analysis.preparation import _JD_EXTRACTION_PROMPT

    prompt = _JD_EXTRACTION_PROMPT.lower()

    # Mandatory → required
    assert "mandatory" in prompt
    assert "essential" in prompt
    assert "must-have" in prompt
    assert "minimum" in prompt

    # Desirable → preferred
    assert "desirable" in prompt
    assert "advantageous" in prompt or "bonus" in prompt
    assert "nice-to-have" in prompt

    # Unspecified fallback
    assert "unspecified" in prompt

    # Heading-based context rule
    assert "heading" in prompt or "section" in prompt


def test_jd_extraction_prompt_forbids_frequency_inference() -> None:
    """The JD prompt must tell the LLM never to infer priority from frequency."""
    from screening.analysis.preparation import _JD_EXTRACTION_PROMPT

    assert "frequently" in _JD_EXTRACTION_PROMPT.lower()


def test_jd_extraction_prompt_contains_all_section_categories() -> None:
    """The JD extraction prompt must list every supported section category."""
    from screening.analysis.preparation import _JD_EXTRACTION_PROMPT

    prompt = _JD_EXTRACTION_PROMPT.lower()

    for category in (
        "skills",
        "experience",
        "education",
        "project",
        "certification",
        "achievement",
        "other",
    ):
        assert category in prompt, f"Category {category!r} missing from JD prompt"


def test_resume_extraction_prompt_contains_all_section_categories() -> None:
    """The resume extraction prompt must list every supported section category."""
    from screening.analysis.preparation import _RESUME_EXTRACTION_PROMPT

    prompt = _RESUME_EXTRACTION_PROMPT.lower()

    for category in (
        "skills",
        "experience",
        "education",
        "project",
        "certification",
        "achievement",
        "other",
    ):
        assert category in prompt, f"Category {category!r} missing from resume prompt"


@pytest.mark.parametrize(
    ("wording", "expected_priority"),
    [
        # required — mandatory-strength language
        ("Python is mandatory.", "required"),
        ("Python experience is essential.", "required"),
        ("Must have Python experience.", "required"),
        ("Minimum qualification: Python.", "required"),
        ("Required: five years of Python development.", "required"),
        # preferred — desirable / bonus language
        ("Docker would be a bonus.", "preferred"),
        ("AWS knowledge is desirable.", "preferred"),
        ("Nice to have: Kubernetes experience.", "preferred"),
        ("Familiarity with SQL is advantageous.", "preferred"),
        ("Go experience is preferred.", "preferred"),
        # unspecified — no explicit importance signal
        ("Experience with Go.", "unspecified"),
        ("Familiarity with cloud platforms.", "unspecified"),
    ],
)
def test_jd_prompt_priority_normalization_wording_map(
    wording: str,
    expected_priority: str,
) -> None:
    """The JD prompt must contain the semantic signal that maps each wording.

    This test verifies that the prompt encodes the normalization rule for each
    priority tier, not that the LLM produces a specific output (which is the
    responsibility of integration tests).
    """
    from screening.analysis.preparation import _JD_EXTRACTION_PROMPT

    prompt = _JD_EXTRACTION_PROMPT.lower()

    if expected_priority == "required":
        # Prompt must teach the LLM what mandatory-strength language looks like.
        assert any(
            signal in prompt
            for signal in ("mandatory", "essential", "must-have", "minimum")
        ), f"JD prompt missing mandatory-signal rule for wording: {wording!r}"

    elif expected_priority == "preferred":
        # Prompt must teach the LLM what desirable-strength language looks like.
        assert any(
            signal in prompt
            for signal in (
                "desirable",
                "bonus",
                "nice-to-have",
                "preferred",
                "advantageous",
            )
        ), f"JD prompt missing preferred-signal rule for wording: {wording!r}"

    elif expected_priority == "unspecified":
        # Prompt must teach the LLM to fall back when importance is unclear.
        assert "unspecified" in prompt, (
            f"JD prompt missing unspecified fallback rule for wording: {wording!r}"
        )


# =============================================================================
# Evidence verification tests
# =============================================================================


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
