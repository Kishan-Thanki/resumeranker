from __future__ import annotations

from google.protobuf.struct_pb2 import Struct

from resumeranker.analysis.v1 import analysis_pb2
from screening.analysis.models import (
    AnalysisReport,
    Evidence,
    RequirementMatch,
    SectionScore,
)


def _to_pb_evidence_item(
    evidence: Evidence,
    document_id: str,
) -> analysis_pb2.EvidenceItem:
    """Build a Protobuf EvidenceItem from domain Evidence."""
    pb_item = analysis_pb2.EvidenceItem(
        document_id=document_id,
        text=evidence.text,
    )
    if evidence.location:
        pb_item.location = evidence.location
    return pb_item


def map_requirement_match_to_pb(
    requirement: RequirementMatch,
    *,
    resume_document_id: str,
    job_description_document_id: str,
) -> analysis_pb2.AnalysisItem:
    """Map a requirement match into its Protobuf representation."""

    data = Struct()
    data.update(
        {
            "match_strength": requirement.match_strength,
            "priority": requirement.priority,
            "matched": requirement.matched,
        }
    )

    evidence = [
        _to_pb_evidence_item(
            requirement.jd_evidence,
            job_description_document_id,
        )
    ]

    for item in requirement.resume_evidence:
        evidence.append(
            _to_pb_evidence_item(
                item,
                resume_document_id,
            )
        )

    return analysis_pb2.AnalysisItem(
        id=requirement.id,
        type="requirement_match",
        title=requirement.requirement,
        description=requirement.note or "",
        data=data,
        evidence=evidence,
    )


def map_section_to_pb(
    section: SectionScore,
    *,
    resume_document_id: str,
    job_description_document_id: str,
) -> analysis_pb2.AnalysisSection:
    """Map an evaluated screening section into Protobuf."""

    return analysis_pb2.AnalysisSection(
        id=section.id,
        label=section.label,
        score=section.score,
        description=section.review,
        items=[
            map_requirement_match_to_pb(
                requirement,
                resume_document_id=resume_document_id,
                job_description_document_id=job_description_document_id,
            )
            for requirement in section.requirements
        ],
    )


def map_report_to_pb(
    report: AnalysisReport,
    *,
    request_id: str,
    resume_document_id: str,
    job_description_document_id: str,
) -> analysis_pb2.AnalyzeResponse:
    """Map the completed domain analysis report into a gRPC response."""

    pb_report = analysis_pb2.AnalysisReport(
        summary=report.complete_analysis,
        sections=[
            map_section_to_pb(
                section,
                resume_document_id=resume_document_id,
                job_description_document_id=job_description_document_id,
            )
            for section in report.sections
        ],
        matched_skills=report.matched_skills,
        missing_critical_skills=report.missing_critical_skills,
    )

    if report.overall_score is not None:
        pb_report.overall_score = report.overall_score

    return analysis_pb2.AnalyzeResponse(
        report=pb_report,
        request_id=request_id,
    )
