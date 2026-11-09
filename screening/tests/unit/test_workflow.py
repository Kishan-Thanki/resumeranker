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

import screening.workflow as workflow_module
from screening.analysis.models import (
    Evidence,
    RequirementDraft,
    ResumeClaimDraft,
)
from screening.llm.interfaces import ResponseT, StructuredLLM
from screening.workflow import (
    RedactedDocuments,
    ScreeningWorkflow,
    ScreeningWorkflowError,
)


class _FakeStructuredLLM:
    """Controlled StructuredLLM implementation for workflow tests."""

    def __init__(
        self,
        responses: dict[str, dict[str, object]],
        *,
        failures: dict[str, Exception] | None = None,
    ) -> None:
        self.responses = responses
        self.failures = failures or {}
        self.calls: list[str] = []

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[ResponseT],
    ) -> ResponseT:
        model_name = response_model.__name__
        self.calls.append(model_name)

        failure = self.failures.get(model_name)

        if failure is not None:
            raise failure

        response_data = self.responses.get(model_name)

        if response_data is None:
            raise RuntimeError(f"No fake response configured for {model_name}.")

        response: BaseModel = response_model.model_validate(response_data)

        return cast(ResponseT, response)


def _make_responses(
    *,
    requirement_quote: str = ("Strong Python development experience is required."),
    claim_quote: str = ("Developed backend applications using Python."),
    include_requirements: bool = True,
    include_claims: bool = True,
) -> dict[str, dict[str, object]]:
    """Build controlled responses for every analysis stage."""

    return {
        "JobDescriptionExtraction": {
            "requirements": (
                [
                    RequirementDraft(
                        id="requirement-python",
                        section="skills",
                        priority="required",
                        description="Python development",
                        evidence=Evidence(
                            text=requirement_quote,
                            location="Requirements",
                        ),
                    ).model_dump(mode="json"),
                ]
                if include_requirements
                else []
            ),
        },
        "ResumeExtraction": {
            "claims": (
                [
                    ResumeClaimDraft(
                        id="claim-python",
                        section="experience",
                        description="Professional Python development",
                        evidence=Evidence(
                            text=claim_quote,
                            location="Professional Experience",
                        ),
                    ).model_dump(mode="json"),
                ]
                if include_claims
                else []
            ),
        },
        "_MatchingOutput": {
            "verdicts": [
                {
                    "id": "requirement-python",
                    "match_strength": "strong",
                    "supporting_claim_ids": ["claim-python"],
                    "note": "The candidate demonstrates Python experience.",
                },
            ],
        },
        "_SectionReviewOutput": {
            "sections": [
                {
                    "id": "skills",
                    "review": ("The candidate demonstrates relevant Python skills."),
                },
            ],
        },
        "_AnalysisSummaryOutput": {
            "complete_analysis": (
                "The candidate demonstrates relevant Python development experience."
            ),
        },
    }


def _make_documents() -> RedactedDocuments:
    return RedactedDocuments(
        resume_text="Developed backend applications using Python.",
        job_description_text=("Strong Python development experience is required."),
    )


def _patch_document_preparation(
    monkeypatch: pytest.MonkeyPatch,
    *,
    documents: RedactedDocuments | None = None,
    error: Exception | None = None,
) -> list[dict[str, object]]:
    """Replace synchronous PDF preparation with a controlled function."""

    calls: list[dict[str, object]] = []
    prepared_documents = documents or _make_documents()

    def fake_prepare_documents(
        *,
        resume_pdf: bytes,
        job_description_pdf: bytes,
    ) -> RedactedDocuments:
        calls.append(
            {
                "resume_pdf": resume_pdf,
                "job_description_pdf": job_description_pdf,
            }
        )

        if error is not None:
            raise error

        return prepared_documents

    monkeypatch.setattr(
        workflow_module,
        "prepare_documents_for_analysis",
        fake_prepare_documents,
    )

    return calls


def _make_workflow(
    responses: dict[str, dict[str, object]],
    *,
    failures: dict[str, Exception] | None = None,
) -> tuple[ScreeningWorkflow, _FakeStructuredLLM]:
    """Create a workflow using the controlled LLM implementation."""

    llm = _FakeStructuredLLM(
        responses,
        failures=failures,
    )

    workflow = ScreeningWorkflow(
        cast(StructuredLLM, llm),
    )

    return workflow, llm


@pytest.mark.asyncio
async def test_analyze_completes_entire_screening_workflow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A valid request should produce a complete analysis report."""

    preparation_calls = _patch_document_preparation(monkeypatch)

    workflow, llm = _make_workflow(_make_responses())

    report = await workflow.analyze(
        resume_pdf=b"resume-pdf",
        job_description_pdf=b"job-description-pdf",
    )

    assert report.complete_analysis == (
        "The candidate demonstrates relevant Python development experience."
    )

    assert report.overall_score == 100
    assert report.matched_skills == ["Python development"]
    assert report.missing_critical_skills == []

    assert len(report.sections) == 1
    assert report.sections[0].id == "skills"
    assert report.sections[0].score == 100

    assert len(report.sections[0].requirements) == 1
    assert report.sections[0].requirements[0].match_strength == "strong"

    assert preparation_calls == [
        {
            "resume_pdf": b"resume-pdf",
            "job_description_pdf": b"job-description-pdf",
        }
    ]

    assert llm.calls.count("JobDescriptionExtraction") == 1
    assert llm.calls.count("ResumeExtraction") == 1
    assert llm.calls.count("_MatchingOutput") == 1
    assert llm.calls.count("_SectionReviewOutput") == 1
    assert llm.calls.count("_AnalysisSummaryOutput") == 1


@pytest.mark.asyncio
async def test_analyze_rejects_unverifiable_job_requirements(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The workflow must stop when no extracted requirement is verifiable."""

    preparation_calls = _patch_document_preparation(monkeypatch)

    responses = _make_responses(
        requirement_quote="Expertise in Kubernetes is mandatory.",
    )

    workflow, llm = _make_workflow(responses)

    with pytest.raises(
        ScreeningWorkflowError,
        match="No verifiable job requirements",
    ):
        await workflow.analyze(
            resume_pdf=b"resume-pdf",
            job_description_pdf=b"job-description-pdf",
        )

    assert len(preparation_calls) == 1

    assert llm.calls.count("JobDescriptionExtraction") == 1
    assert llm.calls.count("ResumeExtraction") == 1

    assert "_MatchingOutput" not in llm.calls
    assert "_SectionReviewOutput" not in llm.calls
    assert "_AnalysisSummaryOutput" not in llm.calls


@pytest.mark.asyncio
async def test_analyze_handles_resume_without_extracted_claims(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Requirements should be marked unmatched when no claims are extracted."""

    _patch_document_preparation(monkeypatch)

    responses = _make_responses(
        include_claims=False,
    )

    workflow, llm = _make_workflow(responses)

    report = await workflow.analyze(
        resume_pdf=b"resume-pdf",
        job_description_pdf=b"job-description-pdf",
    )

    assert report.overall_score == 0
    assert report.matched_skills == []

    assert report.missing_critical_skills == [
        "Python development",
    ]

    assert len(report.sections) == 1
    assert report.sections[0].score == 0

    requirement = report.sections[0].requirements[0]

    assert requirement.match_strength == "none"
    assert requirement.resume_evidence == []

    assert "_MatchingOutput" not in llm.calls
    assert "_SectionReviewOutput" in llm.calls
    assert "_AnalysisSummaryOutput" in llm.calls


@pytest.mark.asyncio
async def test_analyze_propagates_document_preparation_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Document preparation errors must not be hidden."""

    preparation_error = ValueError("Invalid PDF document.")

    preparation_calls = _patch_document_preparation(
        monkeypatch,
        error=preparation_error,
    )

    workflow, llm = _make_workflow(_make_responses())

    with pytest.raises(
        ValueError,
        match="Invalid PDF document",
    ):
        await workflow.analyze(
            resume_pdf=b"invalid-resume",
            job_description_pdf=b"invalid-job-description",
        )

    assert len(preparation_calls) == 1
    assert llm.calls == []


@pytest.mark.asyncio
async def test_analyze_propagates_llm_extraction_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LLM errors must propagate rather than produce incomplete reports."""

    _patch_document_preparation(monkeypatch)

    llm_error = RuntimeError("LLM provider request failed.")

    workflow, llm = _make_workflow(
        _make_responses(),
        failures={
            "ResumeExtraction": llm_error,
        },
    )

    with pytest.raises(
        RuntimeError,
        match="LLM provider request failed",
    ):
        await workflow.analyze(
            resume_pdf=b"resume-pdf",
            job_description_pdf=b"job-description-pdf",
        )

    assert llm.calls.count("JobDescriptionExtraction") == 1
    assert llm.calls.count("ResumeExtraction") == 1

    assert "_MatchingOutput" not in llm.calls
    assert "_SectionReviewOutput" not in llm.calls
    assert "_AnalysisSummaryOutput" not in llm.calls


@pytest.mark.asyncio
async def test_analyze_logs_rejected_requirements_and_claims(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import logging

    from screening.analysis.models import Evidence

    _patch_document_preparation(monkeypatch)

    responses = _make_responses()

    cast(
        list[dict[str, object]], responses["JobDescriptionExtraction"]["requirements"]
    ).append(
        RequirementDraft(
            id="requirement-invalid",
            section="skills",
            priority="required",
            description="Kubernetes expertise",
            evidence=Evidence(
                text="Expertise in Kubernetes is mandatory.",
                location="Requirements",
            ),
        ).model_dump(mode="json")
    )

    cast(list[dict[str, object]], responses["ResumeExtraction"]["claims"]).append(
        ResumeClaimDraft(
            id="claim-invalid",
            section="experience",
            description="Kubernetes administration",
            evidence=Evidence(
                text="Managed Kubernetes clusters for five years.",
                location="Experience",
            ),
        ).model_dump(mode="json")
    )

    workflow, _ = _make_workflow(responses)

    with caplog.at_level(logging.WARNING, logger="screening.workflow"):
        report = await workflow.analyze(
            resume_pdf=b"resume-pdf",
            job_description_pdf=b"job-description-pdf",
        )

    warnings = {record.getMessage(): record for record in caplog.records}

    requirement_warning = warnings[
        "Some extracted job requirements had invalid evidence"
    ]
    claim_warning = warnings["Some extracted resume claims had invalid evidence"]

    assert "rejected_requirement_count" not in requirement_warning.__dict__
    assert "rejected_claim_count" not in claim_warning.__dict__
    assert report.overall_score == 100


@pytest.mark.asyncio
async def test_analyze_rejects_empty_section_evaluation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_document_preparation(monkeypatch)

    from unittest.mock import AsyncMock

    workflow, llm = _make_workflow(_make_responses())

    evaluate = AsyncMock(return_value=[])
    monkeypatch.setattr(workflow._evaluator, "evaluate", evaluate)

    with pytest.raises(
        ScreeningWorkflowError,
        match="No screening sections could be evaluated",
    ):
        await workflow.analyze(
            resume_pdf=b"resume-pdf",
            job_description_pdf=b"job-description-pdf",
        )

    evaluate.assert_awaited_once()
    assert "_MatchingOutput" in llm.calls
    assert "_AnalysisSummaryOutput" not in llm.calls
