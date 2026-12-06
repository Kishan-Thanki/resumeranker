# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

from typing import cast

import pytest

from screening.analysis.matching import RequirementMatcher
from screening.analysis.models import (
    Evidence,
    JobDescriptionExtraction,
    RequirementDraft,
    RequirementPriority,
    ResumeClaimDraft,
    ResumeExtraction,
    SectionCategory,
)
from screening.llm.interfaces import ResponseT, StructuredLLM


class _FakeStructuredLLM:
    """Controlled StructuredLLM implementation for matching tests."""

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

        response = response_model.model_validate(self.response_data)

        return cast(ResponseT, response)


def _make_requirement(
    *,
    identifier: str | None = "requirement-0001",
    section: SectionCategory = "skills",
    priority: RequirementPriority = "required",
    description: str = "Python development",
) -> RequirementDraft:
    return RequirementDraft(
        id=identifier,
        section=section,
        priority=priority,
        description=description,
        evidence=Evidence(
            text="Strong Python development experience is required.",
            location="Requirements",
        ),
    )


def _make_claim(
    *,
    identifier: str | None = "claim-0001",
    section: SectionCategory = "experience",
    description: str = "Professional Python development",
) -> ResumeClaimDraft:
    return ResumeClaimDraft(
        id=identifier,
        section=section,
        description=description,
        evidence=Evidence(
            text="Developed backend applications using Python.",
            location="Professional Experience",
        ),
    )


def _make_requirements() -> JobDescriptionExtraction:
    return JobDescriptionExtraction(
        requirements=[
            _make_requirement(),
        ],
    )


def _make_claims() -> ResumeExtraction:
    return ResumeExtraction(
        claims=[
            _make_claim(),
        ],
    )


def _make_matcher(
    response_data: dict[str, object],
) -> tuple[RequirementMatcher, _FakeStructuredLLM]:
    llm = _FakeStructuredLLM(response_data)

    matcher = RequirementMatcher(
        cast(StructuredLLM, llm),
    )

    return matcher, llm


@pytest.mark.asyncio
async def test_match_returns_requirement_results() -> None:
    matcher, llm = _make_matcher(
        {
            "verdicts": [
                {
                    "id": "requirement-python",
                    "match_strength": "strong",
                    "supporting_claim_ids": ["claim-python"],
                    "note": "The candidate demonstrates Python experience.",
                },
                {
                    "id": "requirement-degree",
                    "match_strength": "none",
                    "supporting_claim_ids": [],
                    "note": "No supporting education evidence was found.",
                },
            ],
        }
    )

    requirements = JobDescriptionExtraction(
        requirements=[
            _make_requirement(
                identifier="requirement-python",
                section="skills",
                description="Python",
            ),
            _make_requirement(
                identifier="requirement-degree",
                section="education",
                priority="preferred",
                description="Computer science degree",
            ),
        ],
    )

    claims = ResumeExtraction(
        claims=[
            _make_claim(
                identifier="claim-python",
                description="Professional Python development",
            ),
        ],
    )

    results = await matcher.match(
        requirements=requirements,
        claims=claims,
    )

    assert len(results) == 2
    assert len(llm.calls) == 1

    python_match, degree_match = results

    assert python_match.id == "requirement-python"
    assert python_match.section == "skills"
    assert python_match.priority == "required"
    assert python_match.match_strength == "strong"
    assert python_match.matched is True
    assert python_match.resume_evidence == [
        claims.claims[0].evidence,
    ]

    assert degree_match.id == "requirement-degree"
    assert degree_match.section == "education"
    assert degree_match.priority == "preferred"
    assert degree_match.match_strength == "none"
    assert degree_match.matched is False
    assert degree_match.resume_evidence == []


@pytest.mark.asyncio
async def test_match_returns_empty_when_no_requirements_exist() -> None:
    matcher, llm = _make_matcher({"verdicts": []})

    results = await matcher.match(
        requirements=JobDescriptionExtraction(requirements=[]),
        claims=_make_claims(),
    )

    assert results == []
    assert llm.calls == []


@pytest.mark.asyncio
async def test_match_marks_requirements_unmatched_when_no_claims_exist() -> None:
    requirements = JobDescriptionExtraction(
        requirements=[
            _make_requirement(
                identifier="python",
                priority="required",
            ),
            _make_requirement(
                identifier="fastapi",
                priority="preferred",
                description="FastAPI experience",
            ),
        ],
    )

    matcher, llm = _make_matcher({"verdicts": []})

    results = await matcher.match(
        requirements=requirements,
        claims=ResumeExtraction(claims=[]),
    )

    assert len(results) == 2
    assert llm.calls == []

    assert all(result.match_strength == "none" for result in results)
    assert all(result.resume_evidence == [] for result in results)

    assert results[0].priority == "required"
    assert results[1].priority == "preferred"


@pytest.mark.asyncio
async def test_match_assigns_unique_deterministic_ids() -> None:
    requirements = JobDescriptionExtraction(
        requirements=[
            _make_requirement(identifier=None),
            _make_requirement(identifier="requirement-0001"),
        ],
    )

    claims = ResumeExtraction(
        claims=[
            _make_claim(identifier=None),
            _make_claim(identifier="claim-0001"),
        ],
    )

    matcher, llm = _make_matcher(
        {
            "verdicts": [
                {
                    "id": "requirement-0001-2",
                    "match_strength": "strong",
                    "supporting_claim_ids": ["claim-0001-2"],
                },
                {
                    "id": "requirement-0001",
                    "match_strength": "partial",
                    "supporting_claim_ids": ["claim-0001"],
                },
            ],
        }
    )

    results = await matcher.match(
        requirements=requirements,
        claims=claims,
    )

    assert [result.id for result in results] == [
        "requirement-0001-2",
        "requirement-0001",
    ]

    assert len(results) == 2
    assert len(llm.calls) == 1

    user_prompt = str(llm.calls[0]["user_prompt"])

    assert "requirement-0001-2" in user_prompt
    assert "claim-0001-2" in user_prompt


@pytest.mark.asyncio
async def test_match_rejects_duplicate_requirement_ids() -> None:
    requirements = JobDescriptionExtraction(
        requirements=[
            _make_requirement(identifier="duplicate"),
            _make_requirement(identifier="duplicate"),
        ],
    )

    matcher, llm = _make_matcher({"verdicts": []})

    with pytest.raises(
        ValueError,
        match="Duplicate requirement IDs",
    ):
        await matcher.match(
            requirements=requirements,
            claims=_make_claims(),
        )

    assert llm.calls == []


@pytest.mark.asyncio
async def test_match_rejects_duplicate_claim_ids() -> None:
    claims = ResumeExtraction(
        claims=[
            _make_claim(identifier="duplicate"),
            _make_claim(identifier="duplicate"),
        ],
    )

    matcher, llm = _make_matcher({"verdicts": []})

    with pytest.raises(
        ValueError,
        match="Duplicate resume claim IDs",
    ):
        await matcher.match(
            requirements=_make_requirements(),
            claims=claims,
        )

    assert llm.calls == []


@pytest.mark.asyncio
async def test_match_rejects_invalid_requirement_input() -> None:
    matcher, llm = _make_matcher({"verdicts": []})

    with pytest.raises(
        TypeError,
        match="JobDescriptionExtraction",
    ):
        await matcher.match(
            requirements=None,  # type: ignore[arg-type]
            claims=_make_claims(),
        )

    assert llm.calls == []


@pytest.mark.asyncio
async def test_match_rejects_invalid_claim_input() -> None:
    matcher, llm = _make_matcher({"verdicts": []})

    with pytest.raises(
        TypeError,
        match="ResumeExtraction",
    ):
        await matcher.match(
            requirements=_make_requirements(),
            claims=None,  # type: ignore[arg-type]
        )

    assert llm.calls == []


@pytest.mark.asyncio
async def test_match_recovers_unsupported_positive_verdict() -> None:
    matcher, _ = _make_matcher(
        {
            "verdicts": [
                {
                    "id": "requirement-0001",
                    "match_strength": "strong",
                    "supporting_claim_ids": [],
                },
            ],
        }
    )

    results = await matcher.match(
        requirements=_make_requirements(),
        claims=_make_claims(),
    )

    assert len(results) == 1
    assert results[0].match_strength == "none"
    assert results[0].resume_evidence == []
    assert results[0].note == (
        "No verified resume claim was referenced to support this requirement."
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("response_data", "expected_error"),
    [
        (
            {
                "verdicts": [
                    {
                        "id": "unknown-requirement",
                        "match_strength": "strong",
                        "supporting_claim_ids": ["claim-0001"],
                    },
                ],
            },
            "unknown requirement ID",
        ),
        (
            {
                "verdicts": [
                    {
                        "id": "requirement-0001",
                        "match_strength": "strong",
                        "supporting_claim_ids": ["claim-0001"],
                    },
                    {
                        "id": "requirement-0001",
                        "match_strength": "strong",
                        "supporting_claim_ids": ["claim-0001"],
                    },
                ],
            },
            "duplicate verdict",
        ),
        (
            {
                "verdicts": [],
            },
            "did not return verdicts",
        ),
        (
            {
                "verdicts": [
                    {
                        "id": "requirement-0001",
                        "match_strength": "strong",
                        "supporting_claim_ids": ["unknown-claim"],
                    },
                ],
            },
            "unknown resume claim IDs",
        ),
        (
            {
                "verdicts": [
                    {
                        "id": "requirement-0001",
                        "match_strength": "strong",
                        "supporting_claim_ids": [
                            "claim-0001",
                            "claim-0001",
                        ],
                    },
                ],
            },
            "Duplicate supporting claim IDs",
        ),
        (
            {
                "verdicts": [
                    {
                        "id": "requirement-0001",
                        "match_strength": "none",
                        "supporting_claim_ids": ["claim-0001"],
                    },
                ],
            },
            "cannot have supporting claims",
        ),
    ],
)
async def test_match_rejects_invalid_llm_verdicts(
    response_data: dict[str, object],
    expected_error: str,
) -> None:
    matcher, _ = _make_matcher(response_data)

    with pytest.raises(ValueError, match=expected_error):
        await matcher.match(
            requirements=_make_requirements(),
            claims=_make_claims(),
        )


@pytest.mark.asyncio
async def test_match_rejects_invalid_llm_response_schema() -> None:
    matcher, _ = _make_matcher(
        {
            "verdicts": [
                {
                    "id": "requirement-0001",
                    "match_strength": "excellent",
                    "supporting_claim_ids": ["claim-0001"],
                },
            ],
        }
    )

    with pytest.raises(ValueError):
        await matcher.match(
            requirements=_make_requirements(),
            claims=_make_claims(),
        )


@pytest.mark.asyncio
async def test_match_rejects_requirement_without_assigned_id(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        RequirementMatcher,
        "_assign_requirement_ids",
        classmethod(lambda cls, requirements: requirements),
    )

    matcher, _ = _make_matcher({"verdicts": []})

    with pytest.raises(
        RuntimeError,
        match="Requirement ID assignment failed",
    ):
        await matcher.match(
            requirements=JobDescriptionExtraction(
                requirements=[_make_requirement(identifier=None)],
            ),
            claims=ResumeExtraction(claims=[]),
        )


@pytest.mark.asyncio
async def test_match_rejects_claim_without_assigned_id(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        RequirementMatcher,
        "_assign_claim_ids",
        classmethod(lambda cls, claims: claims),
    )

    matcher, _ = _make_matcher({"verdicts": []})

    with pytest.raises(
        RuntimeError,
        match="Resume claim ID assignment failed",
    ):
        await matcher.match(
            requirements=_make_requirements(),
            claims=ResumeExtraction(
                claims=[_make_claim(identifier=None)],
            ),
        )
