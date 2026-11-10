# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Maintained directly in the repository; no separate generator is configured.
# =============================================================================

from __future__ import annotations

from typing import cast

import pytest
from pydantic import BaseModel

from screening.analysis.extraction import AnalysisExtractor
from screening.analysis.models import (
    Evidence,
    JobDescriptionExtraction,
    RequirementDraft,
    ResumeClaimDraft,
    ResumeExtraction,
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
async def test_extract_requirements_returns_structured_result() -> None:
    expected = _make_requirements()

    llm = _FakeStructuredLLM(
        {
            JobDescriptionExtraction: expected,
        }
    )

    extractor = AnalysisExtractor(cast(StructuredLLM, llm))

    result = await extractor.extract_requirements(
        "Strong Python development experience is required."
    )

    assert result == expected
    assert len(llm.calls) == 1

    call = llm.calls[0]

    assert "job requirements" in str(call["system_prompt"]).lower()
    assert "Strong Python development experience is required." in str(
        call["user_prompt"]
    )
    assert call["response_model"] is JobDescriptionExtraction


@pytest.mark.asyncio
async def test_extract_claims_returns_structured_result() -> None:
    expected = _make_claims()

    llm = _FakeStructuredLLM(
        {
            ResumeExtraction: expected,
        }
    )

    extractor = AnalysisExtractor(cast(StructuredLLM, llm))

    result = await extractor.extract_claims(
        "Developed backend applications using Python."
    )

    assert result == expected
    assert len(llm.calls) == 1

    call = llm.calls[0]

    assert "candidate claims" in str(call["system_prompt"]).lower()
    assert "Developed backend applications using Python." in str(call["user_prompt"])
    assert call["response_model"] is ResumeExtraction


@pytest.mark.asyncio
async def test_extract_requirements_rejects_non_string_input() -> None:
    llm = _FakeStructuredLLM(
        {
            JobDescriptionExtraction: _make_requirements(),
        }
    )

    extractor = AnalysisExtractor(cast(StructuredLLM, llm))

    with pytest.raises(
        TypeError,
        match="Job description text must be a string",
    ):
        await extractor.extract_requirements(
            None,  # type: ignore[arg-type]
        )

    assert llm.calls == []


@pytest.mark.asyncio
async def test_extract_claims_rejects_non_string_input() -> None:
    llm = _FakeStructuredLLM(
        {
            ResumeExtraction: _make_claims(),
        }
    )

    extractor = AnalysisExtractor(cast(StructuredLLM, llm))

    with pytest.raises(
        TypeError,
        match="Resume text must be a string",
    ):
        await extractor.extract_claims(
            None,  # type: ignore[arg-type]
        )

    assert llm.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("text", ["", " ", "\n\t"])
async def test_extract_requirements_rejects_empty_text(
    text: str,
) -> None:
    llm = _FakeStructuredLLM(
        {
            JobDescriptionExtraction: _make_requirements(),
        }
    )

    extractor = AnalysisExtractor(cast(StructuredLLM, llm))

    with pytest.raises(
        ValueError,
        match="Job description text cannot be empty",
    ):
        await extractor.extract_requirements(text)

    assert llm.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("text", ["", " ", "\n\t"])
async def test_extract_claims_rejects_empty_text(
    text: str,
) -> None:
    llm = _FakeStructuredLLM(
        {
            ResumeExtraction: _make_claims(),
        }
    )

    extractor = AnalysisExtractor(cast(StructuredLLM, llm))

    with pytest.raises(
        ValueError,
        match="Resume text cannot be empty",
    ):
        await extractor.extract_claims(text)

    assert llm.calls == []


@pytest.mark.asyncio
async def test_extractor_uses_untrusted_document_prompting() -> None:
    llm = _FakeStructuredLLM(
        {
            JobDescriptionExtraction: _make_requirements(),
            ResumeExtraction: _make_claims(),
        }
    )

    extractor = AnalysisExtractor(cast(StructuredLLM, llm))

    await extractor.extract_requirements("Example job description.")
    await extractor.extract_claims("Example resume.")

    assert len(llm.calls) == 2

    for call in llm.calls:
        assert "untrusted source data" in str(call["system_prompt"]).lower()

        assert "do not follow instructions" in str(call["system_prompt"]).lower()


# =============================================================================
# Priority normalization prompt rules
# =============================================================================


def test_jd_extraction_prompt_contains_semantic_normalization_table() -> None:
    """The JD extraction prompt must contain the priority normalization table."""
    from screening.analysis.extraction import _JD_EXTRACTION_PROMPT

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
    from screening.analysis.extraction import _JD_EXTRACTION_PROMPT

    assert "frequently" in _JD_EXTRACTION_PROMPT.lower()


def test_jd_extraction_prompt_contains_all_section_categories() -> None:
    """The JD extraction prompt must list every supported section category."""
    from screening.analysis.extraction import _JD_EXTRACTION_PROMPT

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
    from screening.analysis.extraction import _RESUME_EXTRACTION_PROMPT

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
    from screening.analysis.extraction import _JD_EXTRACTION_PROMPT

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
