# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

from typing import cast
from unittest.mock import AsyncMock, Mock

import grpc
import pytest

from resumeranker.analysis.v1 import analysis_pb2, analysis_pb2_grpc
from screening.analysis.models import (
    AnalysisReport,
    Evidence,
    RequirementMatch,
    SectionScore,
)
from screening.grpc.servicer import AnalysisEngineServicer
from screening.workflow import ScreeningWorkflow


def _make_report() -> AnalysisReport:
    requirement = RequirementMatch(
        id="requirement-python",
        section="skills",
        priority="required",
        requirement="Python development",
        jd_evidence=Evidence(
            text="Python development experience is required.",
            location="Requirements",
        ),
        match_strength="strong",
        resume_evidence=[
            Evidence(
                text="Developed backend services using Python.",
                location="Projects",
            ),
        ],
        note="The candidate demonstrates Python development experience.",
    )

    section = SectionScore(
        id="skills",
        label="Skills",
        score=100,
        review="The candidate demonstrates the required Python skills.",
        requirements=[requirement],
    )

    return AnalysisReport(
        complete_analysis=(
            "The candidate demonstrates strong alignment with "
            "the Python development requirement."
        ),
        overall_score=100,
        matched_skills=["Python development"],
        missing_critical_skills=[],
        sections=[section],
    )


def _make_request() -> analysis_pb2.AnalyzeRequest:
    request = analysis_pb2.AnalyzeRequest(
        request_id="grpc-runtime-request-001",
    )

    request.documents.extend(
        [
            analysis_pb2.InputDocument(
                id="resume-001",
                role="resume",
                filename="resume.pdf",
                media_type="application/pdf",
                content=b"%PDF-1.7 resume",
            ),
            analysis_pb2.InputDocument(
                id="job-001",
                role="job_description",
                filename="job-description.pdf",
                media_type="application/pdf",
                content=b"%PDF-1.7 job description",
            ),
        ],
    )

    return request


@pytest.mark.asyncio
async def test_grpc_runtime_returns_screening_report_over_network() -> None:
    report = _make_report()

    workflow_mock = Mock(spec=ScreeningWorkflow)
    analyze = AsyncMock(return_value=report)
    workflow_mock.analyze = analyze

    servicer = AnalysisEngineServicer(
        cast(ScreeningWorkflow, workflow_mock),
    )

    server = grpc.aio.server()

    analysis_pb2_grpc.add_AnalysisEngineServiceServicer_to_server(
        servicer,
        server,
    )

    port = server.add_insecure_port("127.0.0.1:0")

    assert port != 0

    await server.start()

    try:
        async with grpc.aio.insecure_channel(
            f"127.0.0.1:{port}",
        ) as channel:
            stub = analysis_pb2_grpc.AnalysisEngineServiceStub(channel)

            response = await stub.Analyze(_make_request())

        assert response.WhichOneof("outcome") == "report"
        assert response.request_id == "grpc-runtime-request-001"

        assert response.report.summary == report.complete_analysis
        assert response.report.HasField("overall_score")
        assert response.report.overall_score == 100

        assert list(response.report.matched_skills) == [
            "Python development",
        ]

        assert len(response.report.sections) == 1

        section = response.report.sections[0]

        assert section.id == "skills"
        assert section.score == 100
        assert len(section.items) == 1

        item = section.items[0]

        assert item.id == "requirement-python"
        assert item.type == "requirement_match"
        assert item.data["match_strength"] == "strong"
        assert item.data["priority"] == "required"
        assert item.data["matched"] is True

        assert len(item.evidence) == 2
        assert item.evidence[0].document_id == "job-001"
        assert item.evidence[1].document_id == "resume-001"

        analyze.assert_awaited_once_with(
            resume_pdf=b"%PDF-1.7 resume",
            job_description_pdf=b"%PDF-1.7 job description",
        )

    finally:
        await server.stop(grace=0)
