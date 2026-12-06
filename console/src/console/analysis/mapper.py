from __future__ import annotations

from google.protobuf.json_format import MessageToDict

from console.analysis.constants import (
    JOB_DESCRIPTION_DOCUMENT_ID,
    REQUIREMENT_ITEM_TYPE,
    RESUME_DOCUMENT_ID,
    VALID_MATCH_STRENGTHS,
    VALID_REQUIREMENT_PRIORITIES,
)
from console.analysis.models import (
    AnalysisResult,
    AnalysisServiceError,
    Evidence,
    RequirementResult,
    SectionResult,
)
from resumeranker.analysis.v1 import analysis_pb2


def _map_evidence(
    item: analysis_pb2.AnalysisItem,
    document_id: str,
) -> tuple[Evidence, ...]:
    """Map evidence belonging to a particular source document."""

    return tuple(
        Evidence(
            document_id=evidence.document_id,
            text=evidence.text,
            location=(evidence.location if evidence.HasField("location") else None),
        )
        for evidence in item.evidence
        if evidence.document_id == document_id
    )


def _map_requirement(
    item: analysis_pb2.AnalysisItem,
) -> RequirementResult:
    """Convert a Protobuf requirement item into a Console model."""

    data = MessageToDict(item.data)

    match_strength = data.get("match_strength", "none")
    if not isinstance(match_strength, str):
        match_strength = "none"

    if match_strength not in VALID_MATCH_STRENGTHS:
        match_strength = "none"

    priority = data.get("priority", "unspecified")
    if not isinstance(priority, str):
        priority = "unspecified"

    if priority not in VALID_REQUIREMENT_PRIORITIES:
        priority = "unspecified"

    matched = data.get("matched")
    if not isinstance(matched, bool):
        matched = match_strength in {"strong", "partial"}

    known_document_ids = {
        RESUME_DOCUMENT_ID,
        JOB_DESCRIPTION_DOCUMENT_ID,
    }

    unknown_document_ids = {
        evidence.document_id
        for evidence in item.evidence
        if evidence.document_id not in known_document_ids
    }

    if unknown_document_ids:
        raise ValueError(
            f"Unexpected evidence document IDs: {sorted(unknown_document_ids)}."
        )

    return RequirementResult(
        id=item.id,
        requirement=item.title,
        note=item.description,
        match_strength=match_strength,
        priority=priority,
        matched=matched,
        jd_evidence=_map_evidence(
            item,
            JOB_DESCRIPTION_DOCUMENT_ID,
        ),
        resume_evidence=_map_evidence(
            item,
            RESUME_DOCUMENT_ID,
        ),
    )


def _map_section(
    section: analysis_pb2.AnalysisSection,
) -> SectionResult:
    """Convert a Protobuf section into a Console model."""

    requirements = tuple(
        _map_requirement(item)
        for item in section.items
        if item.type == REQUIREMENT_ITEM_TYPE
    )

    return SectionResult(
        id=section.id,
        label=section.label,
        score=section.score if section.HasField("score") else None,
        review=section.description,
        requirements=requirements,
    )


def map_analysis_response(
    response: analysis_pb2.AnalyzeResponse,
) -> AnalysisResult | AnalysisServiceError:
    """Convert the Screening Protobuf response into a Console model."""

    outcome = response.WhichOneof("outcome")

    if outcome == "report":
        report = response.report

        return AnalysisResult(
            summary=report.summary,
            overall_score=(
                report.overall_score if report.HasField("overall_score") else None
            ),
            matched_skills=tuple(report.matched_skills),
            missing_critical_skills=tuple(report.missing_critical_skills),
            sections=tuple(_map_section(section) for section in report.sections),
        )

    if outcome == "error":
        error = response.error

        return AnalysisServiceError(
            code=error.code,
            message=error.message,
            retryable=error.retryable,
            retry_after_seconds=(
                error.retry_after_seconds
                if error.HasField("retry_after_seconds")
                else None
            ),
        )

    raise ValueError("The Screening service returned no response outcome.")
