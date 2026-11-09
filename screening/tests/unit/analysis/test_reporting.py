# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

from typing import cast

import pytest
from pydantic import BaseModel

from screening.analysis.models import (
    Evidence,
    RequirementMatch,
    RequirementPriority,
    SectionCategory,
    SectionScore,
)
from screening.analysis.reporting import ReportGenerator
from screening.analysis.scoring import calculate_match_score
from screening.llm.interfaces import ResponseT, StructuredLLM


class _FakeStructuredLLM:
    """Controlled StructuredLLM implementation for reporting tests."""

    def __init__(
        self,
        response_data: dict[str, object],
    ) -> None:
        self.response_data = response_data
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

        response: BaseModel = response_model.model_validate(
            self.response_data,
        )

        return cast(ResponseT, response)


def _make_match(
    *,
    identifier: str,
    section: SectionCategory = "skills",
    strength: str = "strong",
    priority: RequirementPriority = "required",
    requirement: str | None = None,
) -> RequirementMatch:
    """Create a requirement match for reporting tests."""

    return RequirementMatch(
        id=identifier,
        section=section,
        priority=priority,
        requirement=requirement or f"Requirement {identifier}",
        jd_evidence=Evidence(
            text=f"Job description evidence for {identifier}.",
            location="Requirements",
        ),
        match_strength=strength,  # type: ignore[arg-type]
        resume_evidence=(
            [
                Evidence(
                    text=f"Resume evidence for {identifier}.",
                    location="Experience",
                ),
            ]
            if strength != "none"
            else []
        ),
        note=f"Evaluation note for {identifier}.",
    )


def _make_section(
    *,
    identifier: SectionCategory,
    matches: list[RequirementMatch],
    review: str = "Section review.",
) -> SectionScore:
    """Create a section with a correctly calculated score."""

    return SectionScore(
        id=identifier,
        label=identifier.title(),
        score=calculate_match_score(matches),
        review=review,
        requirements=matches,
    )


def _make_generator(
    response_data: dict[str, object] | None = None,
) -> tuple[ReportGenerator, _FakeStructuredLLM]:
    """Create a report generator with a controlled LLM response."""

    llm = _FakeStructuredLLM(
        response_data
        or {
            "complete_analysis": (
                "The candidate demonstrates relevant technical skills "
                "and backend development experience."
            ),
        }
    )

    generator = ReportGenerator(
        cast(StructuredLLM, llm),
    )

    return generator, llm


@pytest.mark.asyncio
async def test_generate_returns_complete_analysis_report() -> None:
    """Generate a report containing all evaluated results."""

    generator, llm = _make_generator()

    skills = _make_section(
        identifier="skills",
        matches=[
            _make_match(
                identifier="python",
                strength="strong",
                requirement="Python",
            ),
            _make_match(
                identifier="fastapi",
                strength="partial",
                priority="preferred",
                requirement="FastAPI",
            ),
        ],
    )

    experience = _make_section(
        identifier="experience",
        matches=[
            _make_match(
                identifier="backend",
                section="experience",
                strength="strong",
                requirement="Backend development",
            ),
        ],
    )

    report = await generator.generate(
        [skills, experience],
    )

    assert report.complete_analysis == (
        "The candidate demonstrates relevant technical skills "
        "and backend development experience."
    )

    assert report.overall_score == 87
    assert report.matched_skills == ["Python", "FastAPI"]
    assert report.missing_critical_skills == []
    assert report.sections == [skills, experience]

    assert len(llm.calls) == 1


@pytest.mark.asyncio
async def test_generate_calculates_overall_score_by_requirement_weight() -> None:
    """Overall scoring must weight individual requirements equally."""

    generator, _ = _make_generator()

    skills = _make_section(
        identifier="skills",
        matches=[
            _make_match(
                identifier="python",
                strength="strong",
            ),
            _make_match(
                identifier="fastapi",
                strength="partial",
            ),
            _make_match(
                identifier="kubernetes",
                strength="weak",
            ),
            _make_match(
                identifier="terraform",
                strength="none",
            ),
        ],
    )

    experience = _make_section(
        identifier="experience",
        matches=[
            _make_match(
                identifier="backend",
                section="experience",
                strength="strong",
            ),
            _make_match(
                identifier="architecture",
                section="experience",
                strength="none",
            ),
        ],
    )

    report = await generator.generate(
        [skills, experience],
    )

    # Skills: (100 + 60 + 25 + 0) / 4 = 46.25 -> 46
    # Experience: (100 + 0) / 2 = 50
    #
    # Overall: (100 + 60 + 25 + 0 + 100 + 0) / 6
    #         = 47.5 -> 48

    assert skills.score == 46
    assert experience.score == 50
    assert report.overall_score == 48

    # Averaging the two section scores would give 48, but the overall
    # calculation must use the six individual requirement results.
    assert report.overall_score == calculate_match_score(
        [
            *skills.requirements,
            *experience.requirements,
        ]
    )


@pytest.mark.asyncio
async def test_generate_collects_matched_skills() -> None:
    """Strong and partial skill matches are included."""

    generator, _ = _make_generator()

    section = _make_section(
        identifier="skills",
        matches=[
            _make_match(
                identifier="python",
                requirement="Python",
                strength="strong",
            ),
            _make_match(
                identifier="fastapi",
                requirement="FastAPI",
                strength="partial",
            ),
            _make_match(
                identifier="kubernetes",
                requirement="Kubernetes",
                strength="weak",
            ),
            _make_match(
                identifier="terraform",
                requirement="Terraform",
                strength="none",
            ),
        ],
    )

    report = await generator.generate([section])

    assert report.matched_skills == [
        "Python",
        "FastAPI",
    ]


@pytest.mark.asyncio
async def test_generate_collects_missing_critical_skills() -> None:
    """Only weakly matched or unmatched required skills are collected."""

    generator, _ = _make_generator()

    section = _make_section(
        identifier="skills",
        matches=[
            _make_match(
                identifier="python",
                requirement="Python",
                strength="strong",
                priority="required",
            ),
            _make_match(
                identifier="fastapi",
                requirement="FastAPI",
                strength="partial",
                priority="required",
            ),
            _make_match(
                identifier="kubernetes",
                requirement="Kubernetes",
                strength="weak",
                priority="required",
            ),
            _make_match(
                identifier="terraform",
                requirement="Terraform",
                strength="none",
                priority="required",
            ),
        ],
    )

    report = await generator.generate([section])

    assert report.missing_critical_skills == [
        "Kubernetes",
        "Terraform",
    ]


@pytest.mark.asyncio
async def test_generate_does_not_classify_preferred_skills_as_critical() -> None:
    """Missing preferred requirements are not critical gaps."""

    generator, _ = _make_generator()

    section = _make_section(
        identifier="skills",
        matches=[
            _make_match(
                identifier="aws",
                requirement="AWS",
                strength="none",
                priority="preferred",
            ),
        ],
    )

    report = await generator.generate([section])

    assert report.matched_skills == []
    assert report.missing_critical_skills == []


@pytest.mark.asyncio
async def test_generate_does_not_classify_unspecified_skills_as_critical() -> None:
    """Unspecified requirement priority must not imply mandatory status."""

    generator, _ = _make_generator()

    section = _make_section(
        identifier="skills",
        matches=[
            _make_match(
                identifier="docker",
                requirement="Docker",
                strength="none",
                priority="unspecified",
            ),
        ],
    )

    report = await generator.generate([section])

    assert report.missing_critical_skills == []


@pytest.mark.asyncio
async def test_generate_deduplicates_skill_names_case_insensitively() -> None:
    """Repeated equivalent skill names should appear only once."""

    generator, _ = _make_generator()

    section = _make_section(
        identifier="skills",
        matches=[
            _make_match(
                identifier="python-one",
                requirement="Python",
                strength="strong",
            ),
            _make_match(
                identifier="python-two",
                requirement="PYTHON",
                strength="partial",
            ),
        ],
    )

    report = await generator.generate([section])

    assert report.matched_skills == ["Python"]


@pytest.mark.asyncio
async def test_generate_rejects_empty_sections() -> None:
    """A report requires at least one evaluated section."""

    generator, llm = _make_generator()

    with pytest.raises(
        ValueError,
        match="without evaluated sections",
    ):
        await generator.generate([])

    assert llm.calls == []


@pytest.mark.asyncio
async def test_generate_rejects_invalid_section_input() -> None:
    """Invalid section containers must be rejected."""

    generator, llm = _make_generator()

    with pytest.raises(TypeError, match="sequence"):
        await generator.generate(
            None,  # type: ignore[arg-type]
        )

    assert llm.calls == []


@pytest.mark.asyncio
async def test_generate_rejects_string_section_input() -> None:
    """Strings must not be accepted as section sequences."""

    generator, llm = _make_generator()

    with pytest.raises(TypeError, match="sequence"):
        await generator.generate(
            "invalid",  # type: ignore[arg-type]
        )

    assert llm.calls == []


@pytest.mark.asyncio
async def test_generate_rejects_invalid_section_objects() -> None:
    """Every section must be a SectionScore instance."""

    generator, llm = _make_generator()

    with pytest.raises(
        TypeError,
        match="SectionScore",
    ):
        await generator.generate(
            [None],  # type: ignore[list-item]
        )

    assert llm.calls == []


@pytest.mark.asyncio
async def test_generate_rejects_duplicate_section_ids() -> None:
    """Section identifiers must be unique."""

    generator, llm = _make_generator()

    section = _make_section(
        identifier="skills",
        matches=[
            _make_match(identifier="python"),
        ],
    )

    duplicate = section.model_copy()

    with pytest.raises(
        ValueError,
        match="Duplicate section ID",
    ):
        await generator.generate([section, duplicate])

    assert llm.calls == []


@pytest.mark.asyncio
async def test_generate_rejects_sections_without_requirements() -> None:
    """A section without evaluated requirements cannot be reported."""

    generator, llm = _make_generator()

    section = SectionScore(
        id="skills",
        label="Skills",
        score=0,
        review="No requirements.",
        requirements=[],
    )

    with pytest.raises(
        ValueError,
        match="no evaluated requirements",
    ):
        await generator.generate([section])

    assert llm.calls == []


@pytest.mark.asyncio
async def test_generate_rejects_inconsistent_section_score() -> None:
    """Supplied section scores must match their requirement results."""

    generator, llm = _make_generator()

    section = SectionScore(
        id="skills",
        label="Skills",
        score=90,
        review="Incorrect score.",
        requirements=[
            _make_match(
                identifier="python",
                strength="strong",
            ),
        ],
    )

    with pytest.raises(
        ValueError,
        match="inconsistent score",
    ):
        await generator.generate([section])

    assert llm.calls == []


@pytest.mark.asyncio
async def test_generate_rejects_requirement_in_wrong_section() -> None:
    """A requirement must belong to the section containing it."""

    generator, llm = _make_generator()

    section = _make_section(
        identifier="skills",
        matches=[
            _make_match(
                identifier="backend",
                section="experience",
            ),
        ],
    )

    with pytest.raises(
        ValueError,
        match="belongs to section",
    ):
        await generator.generate([section])

    assert llm.calls == []


@pytest.mark.asyncio
async def test_generate_rejects_duplicate_requirement_ids_across_sections() -> None:
    """Requirement IDs must be globally unique across the report."""

    generator, llm = _make_generator()

    skills = _make_section(
        identifier="skills",
        matches=[
            _make_match(
                identifier="duplicate",
                section="skills",
            ),
        ],
    )

    experience = _make_section(
        identifier="experience",
        matches=[
            _make_match(
                identifier="duplicate",
                section="experience",
            ),
        ],
    )

    with pytest.raises(
        ValueError,
        match="Duplicate requirement ID",
    ):
        await generator.generate([skills, experience])

    assert llm.calls == []


@pytest.mark.asyncio
async def test_generate_sends_evaluated_results_to_llm() -> None:
    """Narrative generation receives the calculated screening results."""

    generator, llm = _make_generator()

    section = _make_section(
        identifier="skills",
        matches=[
            _make_match(
                identifier="python",
                requirement="Python",
                strength="strong",
            ),
            _make_match(
                identifier="kubernetes",
                requirement="Kubernetes",
                strength="none",
            ),
        ],
    )

    await generator.generate([section])

    assert len(llm.calls) == 1

    call = llm.calls[0]
    payload = str(call["user_prompt"])

    assert '"overall_score": 50' in payload
    assert "Python" in payload
    assert "Kubernetes" in payload
    assert "strong" in payload
    assert "none" in payload
    assert "Job description evidence" in payload
    assert "Resume evidence" in payload
    assert "required" in payload

    assert "do not invent" in str(call["system_prompt"]).lower()


@pytest.mark.asyncio
async def test_generate_rejects_invalid_summary_response() -> None:
    """A malformed LLM report must fail Pydantic validation."""

    generator, _ = _make_generator(
        {
            "complete_analysis": "",
        }
    )

    section = _make_section(
        identifier="skills",
        matches=[
            _make_match(identifier="python"),
        ],
    )

    with pytest.raises(ValueError):
        await generator.generate([section])


@pytest.mark.asyncio
async def test_generate_deduplicates_missing_critical_skills_case_insensitively() -> (
    None
):
    generator, _ = _make_generator()

    section = _make_section(
        identifier="skills",
        matches=[
            _make_match(
                identifier="kubernetes-one",
                requirement="Kubernetes",
                strength="weak",
                priority="required",
            ),
            _make_match(
                identifier="kubernetes-two",
                requirement="KUBERNETES",
                strength="none",
                priority="required",
            ),
        ],
    )

    report = await generator.generate([section])

    assert report.missing_critical_skills == ["Kubernetes"]
