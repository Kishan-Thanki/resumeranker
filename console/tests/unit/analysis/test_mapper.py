from __future__ import annotations

import pytest

from console.analysis.constants import REQUIREMENT_ITEM_TYPE
from console.analysis.mapper import map_analysis_response
from console.analysis.models import AnalysisResult, AnalysisServiceError
from resumeranker.analysis.v1 import analysis_pb2


def _make_requirement_item() -> analysis_pb2.AnalysisItem:
    item = analysis_pb2.AnalysisItem(
        id="requirement-0001",
        type=REQUIREMENT_ITEM_TYPE,
        title="Python experience",
        description="Strong practical experience demonstrated.",
    )

    item.data.update(
        {
            "match_strength": "strong",
            "priority": "required",
            "matched": True,
        }
    )

    item.evidence.add(
        document_id="job-description",
        text="Strong Python experience required.",
        location="Requirements",
    )

    item.evidence.add(
        document_id="resume",
        text="Developed Python applications.",
        location="Experience",
    )

    return item


def test_map_report_response() -> None:
    item = _make_requirement_item()

    section = analysis_pb2.AnalysisSection(
        id="skills",
        label="Skills",
        score=90,
        description="Strong alignment.",
        items=[item],
    )

    report = analysis_pb2.AnalysisReport(
        summary="Candidate demonstrates strong alignment.",
        overall_score=85,
        sections=[section],
        matched_skills=["Python"],
        missing_critical_skills=["Go"],
    )

    response = analysis_pb2.AnalyzeResponse(
        report=report,
        request_id="request-123",
    )

    result = map_analysis_response(response)

    assert isinstance(result, AnalysisResult)
    assert result.summary == report.summary
    assert result.overall_score == 85
    assert result.matched_skills == ("Python",)
    assert result.missing_critical_skills == ("Go",)

    mapped_section = result.sections[0]

    assert mapped_section.id == "skills"
    assert mapped_section.label == "Skills"
    assert mapped_section.score == 90
    assert mapped_section.review == "Strong alignment."

    requirement = mapped_section.requirements[0]

    assert requirement.id == "requirement-0001"
    assert requirement.requirement == "Python experience"
    assert requirement.note == "Strong practical experience demonstrated."
    assert requirement.match_strength == "strong"
    assert requirement.priority == "required"
    assert requirement.matched is True

    assert requirement.jd_evidence[0].document_id == "job-description"
    assert requirement.jd_evidence[0].location == "Requirements"
    assert requirement.resume_evidence[0].document_id == "resume"


def test_map_report_without_optional_scores() -> None:
    report = analysis_pb2.AnalysisReport(
        summary="Analysis completed.",
        sections=[
            analysis_pb2.AnalysisSection(
                id="other",
                label="Other",
            )
        ],
    )

    result = map_analysis_response(analysis_pb2.AnalyzeResponse(report=report))

    assert isinstance(result, AnalysisResult)
    assert result.overall_score is None
    assert result.sections[0].score is None


def test_map_error_response() -> None:
    response = analysis_pb2.AnalyzeResponse(
        error=analysis_pb2.AnalysisError(
            code="INVALID_DOCUMENT",
            message="Invalid PDF.",
            retryable=True,
            retry_after_seconds=30,
        )
    )

    result = map_analysis_response(response)

    assert isinstance(result, AnalysisServiceError)
    assert result.code == "INVALID_DOCUMENT"
    assert result.message == "Invalid PDF."
    assert result.retryable is True
    assert result.retry_after_seconds == 30


def test_map_error_without_optional_retry_after() -> None:
    response = analysis_pb2.AnalyzeResponse(
        error=analysis_pb2.AnalysisError(
            code="INTERNAL_ERROR",
            message="Unexpected failure.",
            retryable=False,
        )
    )

    result = map_analysis_response(response)

    assert isinstance(result, AnalysisServiceError)
    assert result.retry_after_seconds is None


def test_map_response_without_outcome() -> None:
    with pytest.raises(ValueError, match="no response outcome"):
        map_analysis_response(analysis_pb2.AnalyzeResponse())


def test_map_invalid_requirement_metadata_uses_defaults() -> None:
    item = analysis_pb2.AnalysisItem(
        id="requirement-0001",
        type=REQUIREMENT_ITEM_TYPE,
        title="Python",
    )

    item.data.update(
        {
            "match_strength": 123,
            "priority": True,
        }
    )

    section = analysis_pb2.AnalysisSection(
        id="skills",
        label="Skills",
        items=[item],
    )

    response = analysis_pb2.AnalyzeResponse(
        report=analysis_pb2.AnalysisReport(
            summary="Analysis.",
            sections=[section],
        )
    )

    result = map_analysis_response(response)
    assert isinstance(result, AnalysisResult)

    requirement = result.sections[0].requirements[0]

    assert requirement.match_strength == "none"
    assert requirement.priority == "unspecified"
    assert requirement.matched is False


def test_map_requirement_falls_back_to_match_strength() -> None:
    item = analysis_pb2.AnalysisItem(
        id="requirement-0001",
        type=REQUIREMENT_ITEM_TYPE,
        title="Python",
    )
    item.data.update({"match_strength": "partial"})

    response = analysis_pb2.AnalyzeResponse(
        report=analysis_pb2.AnalysisReport(
            summary="Analysis.",
            sections=[
                analysis_pb2.AnalysisSection(
                    id="skills",
                    label="Skills",
                    items=[item],
                )
            ],
        )
    )

    result = map_analysis_response(response)
    assert isinstance(result, AnalysisResult)

    assert result.sections[0].requirements[0].matched is True


def test_map_unknown_evidence_document_id_raises() -> None:
    item = _make_requirement_item()
    item.evidence.add(
        document_id="unknown-document",
        text="Unexpected evidence.",
    )

    response = analysis_pb2.AnalyzeResponse(
        report=analysis_pb2.AnalysisReport(
            summary="Analysis.",
            sections=[
                analysis_pb2.AnalysisSection(
                    id="skills",
                    label="Skills",
                    items=[item],
                )
            ],
        )
    )

    with pytest.raises(ValueError, match="Unexpected evidence document IDs"):
        map_analysis_response(response)


def test_map_ignores_unrecognized_item_types() -> None:
    section = analysis_pb2.AnalysisSection(
        id="skills",
        label="Skills",
        items=[
            analysis_pb2.AnalysisItem(
                id="summary",
                type="summary",
                title="Summary",
            )
        ],
    )

    response = analysis_pb2.AnalyzeResponse(
        report=analysis_pb2.AnalysisReport(
            summary="Analysis.",
            sections=[section],
        )
    )

    result = map_analysis_response(response)
    assert isinstance(result, AnalysisResult)

    assert result.sections[0].requirements == ()


def test_map_unsupported_string_metadata_uses_defaults() -> None:
    item = analysis_pb2.AnalysisItem(
        id="requirement-0001",
        type=REQUIREMENT_ITEM_TYPE,
        title="Python",
    )

    item.data.update(
        {
            "match_strength": "excellent",
            "priority": "mandatory",
            "matched": False,
        }
    )

    response = analysis_pb2.AnalyzeResponse(
        report=analysis_pb2.AnalysisReport(
            summary="Analysis.",
            sections=[
                analysis_pb2.AnalysisSection(
                    id="skills",
                    label="Skills",
                    items=[item],
                )
            ],
        )
    )

    result = map_analysis_response(response)
    assert isinstance(result, AnalysisResult)
    requirement = result.sections[0].requirements[0]

    assert requirement.match_strength == "none"
    assert requirement.priority == "unspecified"
    assert requirement.matched is False
