# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Maintained directly in the repository; no separate generator is configured.
# =============================================================================

from __future__ import annotations

from typing import cast

import pytest
from pydantic import BaseModel

from screening.analysis.evaluation import SectionEvaluator
from screening.analysis.models import (
    Evidence,
    MatchStrength,
    RequirementMatch,
    SectionCategory,
    SectionScore,
)
from screening.llm.interfaces import ResponseT, StructuredLLM


class _FakeStructuredLLM:
    """Controlled StructuredLLM implementation for evaluation tests."""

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
    strength: MatchStrength = "strong",
) -> RequirementMatch:
    """Create a requirement match for evaluation tests."""

    return RequirementMatch(
        id=identifier,
        section=section,
        priority="required",
        requirement=f"Requirement {identifier}",
        jd_evidence=Evidence(
            text=f"Evidence from job description for {identifier}.",
            location="Requirements",
        ),
        match_strength=strength,
        resume_evidence=[
            Evidence(
                text=f"Evidence from resume for {identifier}.",
                location="Experience",
            ),
        ]
        if strength != "none"
        else [],
        note=f"Evaluation note for {identifier}.",
    )


def _make_evaluator(
    response_data: dict[str, object],
) -> tuple[SectionEvaluator, _FakeStructuredLLM]:
    """Create an evaluator with a controlled LLM response."""

    llm = _FakeStructuredLLM(response_data)

    evaluator = SectionEvaluator(
        cast(StructuredLLM, llm),
    )

    return evaluator, llm


@pytest.mark.asyncio
async def test_evaluate_groups_matches_and_calculates_section_scores() -> None:
    """Group requirements and calculate scores independently per section."""

    evaluator, llm = _make_evaluator(
        {
            "sections": [
                {
                    "id": "experience",
                    "review": "The candidate has some relevant experience.",
                },
                {
                    "id": "skills",
                    "review": "The candidate demonstrates strong technical skills.",
                },
            ],
        }
    )

    matches = [
        _make_match(
            identifier="skill-python",
            section="skills",
            strength="strong",
        ),
        _make_match(
            identifier="skill-fastapi",
            section="skills",
            strength="partial",
        ),
        _make_match(
            identifier="experience-backend",
            section="experience",
            strength="weak",
        ),
        _make_match(
            identifier="experience-years",
            section="experience",
            strength="none",
        ),
    ]

    results = await evaluator.evaluate(matches)

    assert len(results) == 2
    assert len(llm.calls) == 1

    skills, experience = results

    assert isinstance(skills, SectionScore)
    assert skills.id == "skills"
    assert skills.label == "Skills"
    assert skills.score == 80
    assert skills.review == ("The candidate demonstrates strong technical skills.")
    assert len(skills.requirements) == 2

    assert experience.id == "experience"
    assert experience.label == "Experience"
    assert experience.score == 13
    assert experience.review == ("The candidate has some relevant experience.")
    assert len(experience.requirements) == 2


@pytest.mark.asyncio
async def test_evaluate_returns_sections_in_canonical_order() -> None:
    """Section ordering must not depend on input match ordering."""

    evaluator, _ = _make_evaluator(
        {
            "sections": [
                {"id": "project", "review": "Project review."},
                {"id": "education", "review": "Education review."},
                {"id": "experience", "review": "Experience review."},
                {"id": "skills", "review": "Skills review."},
            ],
        }
    )

    matches = [
        _make_match(
            identifier="project-1",
            section="project",
        ),
        _make_match(
            identifier="education-1",
            section="education",
        ),
        _make_match(
            identifier="experience-1",
            section="experience",
        ),
        _make_match(
            identifier="skills-1",
            section="skills",
        ),
    ]

    results = await evaluator.evaluate(matches)

    assert [result.id for result in results] == [
        "skills",
        "experience",
        "education",
        "project",
    ]


@pytest.mark.asyncio
async def test_evaluate_returns_empty_for_empty_matches() -> None:
    """No LLM request is necessary when there are no requirements."""

    evaluator, llm = _make_evaluator({"sections": []})

    results = await evaluator.evaluate([])

    assert results == []
    assert llm.calls == []


@pytest.mark.asyncio
async def test_evaluate_preserves_requirement_matches() -> None:
    """Section results must preserve their original requirement matches."""

    evaluator, _ = _make_evaluator(
        {
            "sections": [
                {
                    "id": "skills",
                    "review": "Skills review.",
                },
            ],
        }
    )

    matches = [
        _make_match(identifier="python"),
        _make_match(identifier="fastapi", strength="partial"),
    ]

    results = await evaluator.evaluate(matches)

    assert results[0].requirements == matches
    assert results[0].requirements[0].id == "python"
    assert results[0].requirements[1].id == "fastapi"


@pytest.mark.asyncio
async def test_evaluate_sends_evidence_and_verdicts_to_llm() -> None:
    """The review request must contain the evaluated source information."""

    evaluator, llm = _make_evaluator(
        {
            "sections": [
                {
                    "id": "skills",
                    "review": "Good evidence.",
                },
            ],
        }
    )

    await evaluator.evaluate(
        [
            _make_match(
                identifier="python",
                strength="strong",
            ),
        ]
    )

    assert len(llm.calls) == 1

    call = llm.calls[0]
    payload = str(call["user_prompt"])

    assert "python" in payload
    assert "Evidence from job description" in payload
    assert "Evidence from resume" in payload
    assert "strong" in payload
    assert "required" in payload

    assert "evidence-based" in str(call["system_prompt"]).lower()


@pytest.mark.asyncio
async def test_evaluate_rejects_non_sequence_input() -> None:
    """Invalid input containers must be rejected."""

    evaluator, llm = _make_evaluator({"sections": []})

    with pytest.raises(TypeError, match="sequence"):
        await evaluator.evaluate(
            None,  # type: ignore[arg-type]
        )

    assert llm.calls == []


@pytest.mark.asyncio
async def test_evaluate_rejects_string_input() -> None:
    """Strings must not be accepted as match sequences."""

    evaluator, llm = _make_evaluator({"sections": []})

    with pytest.raises(TypeError, match="sequence"):
        await evaluator.evaluate("invalid")  # type: ignore[arg-type]

    assert llm.calls == []


@pytest.mark.asyncio
async def test_evaluate_rejects_invalid_match_objects() -> None:
    """Every item must be a RequirementMatch."""

    evaluator, llm = _make_evaluator({"sections": []})

    with pytest.raises(
        TypeError,
        match="RequirementMatch",
    ):
        await evaluator.evaluate(
            [None],  # type: ignore[list-item]
        )

    assert llm.calls == []


@pytest.mark.asyncio
async def test_evaluate_rejects_duplicate_requirement_ids() -> None:
    """Requirement identifiers must be unique."""

    evaluator, llm = _make_evaluator({"sections": []})

    matches = [
        _make_match(identifier="duplicate"),
        _make_match(identifier="duplicate"),
    ]

    with pytest.raises(
        ValueError,
        match="Duplicate requirement match ID",
    ):
        await evaluator.evaluate(matches)

    assert llm.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("response_data", "expected_error"),
    [
        (
            {
                "sections": [
                    {
                        "id": "unknown",
                        "review": "Unexpected section.",
                    },
                ],
            },
            "Unknown screening section",
        ),
        (
            {
                "sections": [
                    {
                        "id": "education",
                        "review": "Unexpected section.",
                    },
                ],
            },
            "unexpected section ID",
        ),
        (
            {
                "sections": [
                    {
                        "id": "skills",
                        "review": "First review.",
                    },
                    {
                        "id": "skills",
                        "review": "Duplicate review.",
                    },
                ],
            },
            "duplicate review",
        ),
        (
            {
                "sections": [],
            },
            "did not return reviews",
        ),
    ],
)
async def test_evaluate_rejects_invalid_llm_reviews(
    response_data: dict[str, object],
    expected_error: str,
) -> None:
    """Unknown, duplicate and missing section reviews must be rejected."""

    evaluator, _ = _make_evaluator(response_data)

    with pytest.raises(ValueError, match=expected_error):
        await evaluator.evaluate(
            [
                _make_match(identifier="python"),
            ]
        )


@pytest.mark.asyncio
async def test_evaluate_rejects_invalid_review_schema() -> None:
    """Malformed LLM responses must fail Pydantic validation."""

    evaluator, _ = _make_evaluator(
        {
            "sections": [
                {
                    "id": "skills",
                    "review": "",
                },
            ],
        }
    )

    with pytest.raises(ValueError):
        await evaluator.evaluate(
            [
                _make_match(identifier="python"),
            ]
        )


# =============================================================================
# New section category tests
# =============================================================================


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "section",
    ["certification", "achievement", "other"],
)
async def test_evaluate_handles_extended_section_categories(
    section: SectionCategory,
) -> None:
    """certification, achievement and other must flow through without error."""

    evaluator, llm = _make_evaluator(
        {
            "sections": [
                {
                    "id": section,
                    "review": f"Review for {section} section.",
                },
            ],
        }
    )

    matches = [
        _make_match(
            identifier=f"{section}-item-1",
            section=section,
        ),
    ]

    results = await evaluator.evaluate(matches)

    assert len(results) == 1
    assert len(llm.calls) == 1

    result = results[0]
    assert result.id == section
    assert result.score == 100
    assert result.review == f"Review for {section} section."
    assert len(result.requirements) == 1


@pytest.mark.asyncio
async def test_evaluate_returns_extended_sections_after_core_sections() -> None:
    """Extended categories must appear after the four core sections in output."""

    evaluator, _ = _make_evaluator(
        {
            "sections": [
                {"id": "certification", "review": "Cert review."},
                {"id": "achievement", "review": "Achievement review."},
                {"id": "skills", "review": "Skills review."},
                {"id": "other", "review": "Other review."},
            ],
        }
    )

    matches = [
        _make_match(identifier="cert-1", section="certification"),
        _make_match(identifier="achievement-1", section="achievement"),
        _make_match(identifier="skills-1", section="skills"),
        _make_match(identifier="other-1", section="other"),
    ]

    results = await evaluator.evaluate(matches)

    ids = [result.id for result in results]

    # skills must come before certification, achievement and other
    assert ids.index("skills") < ids.index("certification")
    assert ids.index("skills") < ids.index("achievement")
    assert ids.index("skills") < ids.index("other")


@pytest.mark.asyncio
async def test_evaluate_extended_section_labels_are_human_readable() -> None:
    """Extended section categories must have human-readable labels."""

    evaluator, _ = _make_evaluator(
        {
            "sections": [
                {"id": "certification", "review": "Good certs."},
                {"id": "achievement", "review": "Great achievements."},
                {"id": "other", "review": "Other items."},
            ],
        }
    )

    matches = [
        _make_match(identifier="cert-1", section="certification"),
        _make_match(identifier="ach-1", section="achievement"),
        _make_match(identifier="other-1", section="other"),
    ]

    results = await evaluator.evaluate(matches)

    label_by_id = {result.id: result.label for result in results}

    assert label_by_id["certification"] == "Certifications"
    assert label_by_id["achievement"] == "Achievements"
    assert label_by_id["other"] == "Other"


@pytest.mark.asyncio
async def test_evaluate_section_scores_are_isolated_across_categories() -> None:
    """Adding requirements in another section must not change the skills score.

    Evaluates the skills section alone, then together with a certification
    section, and asserts the skills score is identical in both cases.
    """

    skills_match = _make_match(
        identifier="skills-python",
        section="skills",
        strength="partial",
    )

    cert_match = _make_match(
        identifier="cert-aws",
        section="certification",
        strength="none",
    )

    # Evaluate skills alone.
    evaluator_solo, _ = _make_evaluator(
        {
            "sections": [
                {"id": "skills", "review": "Solo skills review."},
            ],
        }
    )

    solo_results = await evaluator_solo.evaluate([skills_match])
    solo_skills_score = next(r.score for r in solo_results if r.id == "skills")

    # Evaluate skills alongside certification.
    evaluator_combined, _ = _make_evaluator(
        {
            "sections": [
                {"id": "skills", "review": "Combined skills review."},
                {"id": "certification", "review": "Combined cert review."},
            ],
        }
    )

    combined_results = await evaluator_combined.evaluate([skills_match, cert_match])
    combined_skills_score = next(r.score for r in combined_results if r.id == "skills")

    combined_certification_score = next(
        result.score for result in combined_results if result.id == "certification"
    )

    assert solo_skills_score == 60
    assert combined_skills_score == 60
    assert combined_certification_score == 0
