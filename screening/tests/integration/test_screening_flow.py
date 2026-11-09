# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

from typing import cast
from unittest.mock import Mock

import pytest

import screening.workflow as workflow_module
from resumeranker.analysis.v1 import analysis_pb2
from screening.grpc.servicer import AnalysisEngineServicer
from screening.llm.interfaces import ResponseT
from screening.workflow import (
    RedactedDocuments,
    ScreeningWorkflow,
)

_JOB_DESCRIPTION_TEXT = (
    "Requirements:\n"
    "Python backend development experience is required.\n"
    "Kubernetes deployment experience is required."
)

_RESUME_TEXT = "Projects:\nBuilt backend services with Python and FastAPI."


_RESPONSE_PAYLOADS: dict[str, dict[str, object]] = {
    "JobDescriptionExtraction": {
        "requirements": [
            {
                "id": "requirement-python",
                "section": "skills",
                "priority": "required",
                "description": "Python backend development",
                "evidence": {
                    "text": ("Python backend development experience is required."),
                    "location": "Requirements",
                },
            },
            {
                "id": "requirement-kubernetes",
                "section": "skills",
                "priority": "required",
                "description": "Kubernetes deployment",
                "evidence": {
                    "text": ("Kubernetes deployment experience is required."),
                    "location": "Requirements",
                },
            },
        ],
    },
    "ResumeExtraction": {
        "claims": [
            {
                "id": "claim-python",
                "section": "project",
                "description": ("Built backend services with Python and FastAPI"),
                "evidence": {
                    "text": ("Built backend services with Python and FastAPI."),
                    "location": "Projects",
                },
            },
        ],
    },
    "_MatchingOutput": {
        "verdicts": [
            {
                "id": "requirement-python",
                "match_strength": "strong",
                "supporting_claim_ids": ["claim-python"],
                "note": (
                    "The candidate demonstrates practical Python "
                    "backend development experience."
                ),
            },
            {
                "id": "requirement-kubernetes",
                "match_strength": "none",
                "supporting_claim_ids": [],
                "note": (
                    "The resume contains no supporting Kubernetes deployment evidence."
                ),
            },
        ],
    },
    "_SectionReviewOutput": {
        "sections": [
            {
                "id": "skills",
                "review": (
                    "The candidate demonstrates Python backend "
                    "development, but Kubernetes deployment experience "
                    "is not evidenced."
                ),
            },
        ],
    },
    "_AnalysisSummaryOutput": {
        "complete_analysis": (
            "The candidate demonstrates relevant Python backend "
            "development experience through practical project work. "
            "The resume does not provide evidence of the required "
            "Kubernetes deployment experience."
        ),
    },
}


class FakeStructuredLLM:
    """Return predefined, schema-validated responses without API calls."""

    def __init__(self) -> None:
        self.response_model_names: list[str] = []

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[ResponseT],
    ) -> ResponseT:
        self.response_model_names.append(response_model.__name__)

        try:
            payload = _RESPONSE_PAYLOADS[response_model.__name__]
        except KeyError as exc:
            raise AssertionError(
                f"Unexpected response model: {response_model.__name__}"
            ) from exc

        return cast(
            ResponseT,
            response_model.model_validate(payload),
        )


def _make_request() -> analysis_pb2.AnalyzeRequest:
    request = analysis_pb2.AnalyzeRequest(
        request_id="integration-request-001",
    )

    request.documents.extend(
        [
            analysis_pb2.InputDocument(
                id="resume-001",
                role="resume",
                filename="resume.pdf",
                media_type="application/pdf",
                content=b"resume-pdf",
            ),
            analysis_pb2.InputDocument(
                id="job-001",
                role="job_description",
                filename="job-description.pdf",
                media_type="application/pdf",
                content=b"job-description-pdf",
            ),
        ],
    )

    return request


@pytest.mark.asyncio
async def test_grpc_request_produces_complete_screening_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prepared_documents = RedactedDocuments(
        resume_text=_RESUME_TEXT,
        job_description_text=_JOB_DESCRIPTION_TEXT,
    )

    prepare_documents = Mock(return_value=prepared_documents)

    monkeypatch.setattr(
        workflow_module,
        "prepare_documents_for_analysis",
        prepare_documents,
    )

    llm = FakeStructuredLLM()
    workflow = ScreeningWorkflow(llm)
    servicer = AnalysisEngineServicer(workflow)

    response = await servicer.Analyze(
        _make_request(),
        Mock(),
    )

    # The gRPC request completed successfully.
    assert response.WhichOneof("outcome") == "report"
    assert response.request_id == "integration-request-001"

    # The document preparation boundary received the correct documents.
    prepare_documents.assert_called_once_with(
        resume_pdf=b"resume-pdf",
        job_description_pdf=b"job-description-pdf",
    )

    # Both extraction operations ran, followed by matching, evaluation
    # and report generation.
    assert set(llm.response_model_names[:2]) == {
        "JobDescriptionExtraction",
        "ResumeExtraction",
    }

    assert llm.response_model_names[2:] == [
        "_MatchingOutput",
        "_SectionReviewOutput",
        "_AnalysisSummaryOutput",
    ]

    assert len(llm.response_model_names) == 5

    # Verify the final report content.
    report = response.report

    assert report.summary == (
        "The candidate demonstrates relevant Python backend "
        "development experience through practical project work. "
        "The resume does not provide evidence of the required "
        "Kubernetes deployment experience."
    )

    assert report.HasField("overall_score")
    assert report.overall_score == 50

    assert list(report.matched_skills) == [
        "Python backend development",
    ]

    assert list(report.missing_critical_skills) == [
        "Kubernetes deployment",
    ]

    # Verify section-level evaluation and scoring.
    assert len(report.sections) == 1

    section = report.sections[0]

    assert section.id == "skills"
    assert section.label == "Skills"
    assert section.HasField("score")
    assert section.score == 50

    assert section.description == (
        "The candidate demonstrates Python backend development, "
        "but Kubernetes deployment experience is not evidenced."
    )

    assert len(section.items) == 2

    items_by_id = {item.id: item for item in section.items}

    # Verify the strongly matched Python requirement.
    python_item = items_by_id["requirement-python"]

    assert python_item.type == "requirement_match"
    assert python_item.title == "Python backend development"
    assert python_item.data["match_strength"] == "strong"
    assert python_item.data["priority"] == "required"
    assert python_item.data["matched"] is True

    assert len(python_item.evidence) == 2

    assert python_item.evidence[0].document_id == "job-001"
    assert (
        python_item.evidence[0].text
        == "Python backend development experience is required."
    )

    assert python_item.evidence[1].document_id == "resume-001"
    assert (
        python_item.evidence[1].text
        == "Built backend services with Python and FastAPI."
    )

    # Verify the requirement with no supporting resume evidence.
    kubernetes_item = items_by_id["requirement-kubernetes"]

    assert kubernetes_item.type == "requirement_match"
    assert kubernetes_item.title == "Kubernetes deployment"
    assert kubernetes_item.data["match_strength"] == "none"
    assert kubernetes_item.data["priority"] == "required"
    assert kubernetes_item.data["matched"] is False

    assert len(kubernetes_item.evidence) == 1
    assert kubernetes_item.evidence[0].document_id == "job-001"
    assert (
        kubernetes_item.evidence[0].text
        == "Kubernetes deployment experience is required."
    )
