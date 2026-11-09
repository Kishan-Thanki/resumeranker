# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

from screening.analysis.models import (
    AnalysisReport,
    Evidence,
    MatchStrength,
    RequirementMatch,
    RequirementPriority,
    SectionScore,
)
from screening.grpc.mappers import (
    map_report_to_pb,
    map_requirement_match_to_pb,
    map_section_to_pb,
)


def _make_requirement_match(
    *,
    strength: MatchStrength = "strong",
    priority: RequirementPriority = "required",
    include_resume_evidence: bool = True,
    note: str | None = "Candidate demonstrates relevant experience.",
) -> RequirementMatch:
    return RequirementMatch(
        id="requirement-python",
        section="skills",
        priority=priority,
        requirement="Python development",
        jd_evidence=Evidence(
            text="Strong Python development experience is required.",
            location="Requirements",
        ),
        match_strength=strength,
        resume_evidence=[
            Evidence(
                text="Developed backend applications using Python.",
                location="Professional Experience",
            ),
            Evidence(
                text="Built Python automation tools.",
                location="Projects",
            ),
        ]
        if include_resume_evidence
        else [],
        note=note,
    )


def _make_report(
    *,
    overall_score: int | None = 85,
) -> AnalysisReport:
    requirement = _make_requirement_match()

    section = SectionScore(
        id="skills",
        label="Skills",
        score=85,
        review="The candidate demonstrates relevant technical skills.",
        requirements=[requirement],
    )

    return AnalysisReport(
        complete_analysis=("The candidate demonstrates relevant technical experience."),
        overall_score=overall_score,
        matched_skills=["Python", "FastAPI"],
        missing_critical_skills=["Kubernetes"],
        sections=[section],
    )


def test_map_requirement_match_preserves_all_fields() -> None:
    """Map requirement details, verdicts and evidence correctly."""

    requirement = _make_requirement_match()

    result = map_requirement_match_to_pb(
        requirement,
        resume_document_id="resume-001",
        job_description_document_id="job-001",
    )

    assert result.id == "requirement-python"
    assert result.type == "requirement_match"
    assert result.title == "Python development"
    assert result.description == ("Candidate demonstrates relevant experience.")

    assert result.data["match_strength"] == "strong"
    assert result.data["priority"] == "required"
    assert result.data["matched"] is True

    assert len(result.evidence) == 3

    job_evidence = result.evidence[0]

    assert job_evidence.document_id == "job-001"
    assert job_evidence.text == ("Strong Python development experience is required.")
    assert job_evidence.location == "Requirements"

    first_resume_evidence = result.evidence[1]

    assert first_resume_evidence.document_id == "resume-001"
    assert first_resume_evidence.text == (
        "Developed backend applications using Python."
    )
    assert first_resume_evidence.location == "Professional Experience"

    second_resume_evidence = result.evidence[2]

    assert second_resume_evidence.document_id == "resume-001"
    assert second_resume_evidence.text == ("Built Python automation tools.")
    assert second_resume_evidence.location == "Projects"


def test_map_requirement_match_handles_missing_optional_fields() -> None:
    """Optional note and evidence location must remain absent."""

    requirement = RequirementMatch(
        id="requirement-kubernetes",
        section="skills",
        priority="preferred",
        requirement="Kubernetes",
        jd_evidence=Evidence(
            text="Kubernetes experience is preferred.",
        ),
        match_strength="none",
        resume_evidence=[],
        note=None,
    )

    result = map_requirement_match_to_pb(
        requirement,
        resume_document_id="resume-001",
        job_description_document_id="job-001",
    )

    assert result.id == "requirement-kubernetes"
    assert result.description == ""

    assert result.data["match_strength"] == "none"
    assert result.data["priority"] == "preferred"
    assert result.data["matched"] is False

    assert len(result.evidence) == 1

    job_evidence = result.evidence[0]

    assert job_evidence.document_id == "job-001"
    assert job_evidence.text == "Kubernetes experience is preferred."
    assert not job_evidence.HasField("location")


def test_map_requirement_match_preserves_weak_match() -> None:
    """Weak matches must not be treated as successful matches."""

    requirement = _make_requirement_match(
        strength="weak",
        include_resume_evidence=False,
    )

    result = map_requirement_match_to_pb(
        requirement,
        resume_document_id="resume-001",
        job_description_document_id="job-001",
    )

    assert result.data["match_strength"] == "weak"
    assert result.data["matched"] is False
    assert len(result.evidence) == 1


def test_map_section_preserves_section_details() -> None:
    """Map section information and all its requirement items."""

    requirement = _make_requirement_match()

    section = SectionScore(
        id="skills",
        label="Skills",
        score=85,
        review="Strong technical foundation.",
        requirements=[requirement],
    )

    result = map_section_to_pb(
        section,
        resume_document_id="resume-001",
        job_description_document_id="job-001",
    )

    assert result.id == "skills"
    assert result.label == "Skills"
    assert result.description == "Strong technical foundation."
    assert result.score == 85
    assert result.HasField("score")

    assert len(result.items) == 1
    assert result.items[0].id == requirement.id


def test_map_report_preserves_complete_analysis() -> None:
    """Map every supported domain report field into Protobuf."""

    report = _make_report()

    result = map_report_to_pb(
        report,
        request_id="request-001",
        resume_document_id="resume-001",
        job_description_document_id="job-001",
    )

    assert result.WhichOneof("outcome") == "report"
    assert result.request_id == "request-001"

    protobuf_report = result.report

    assert protobuf_report.summary == report.complete_analysis
    assert protobuf_report.overall_score == 85
    assert protobuf_report.HasField("overall_score")

    assert list(protobuf_report.matched_skills) == [
        "Python",
        "FastAPI",
    ]

    assert list(protobuf_report.missing_critical_skills) == [
        "Kubernetes",
    ]

    assert len(protobuf_report.sections) == 1

    protobuf_section = protobuf_report.sections[0]

    assert protobuf_section.id == "skills"
    assert protobuf_section.label == "Skills"
    assert protobuf_section.score == 85
    assert protobuf_section.description == (
        "The candidate demonstrates relevant technical skills."
    )

    assert len(protobuf_section.items) == 1


def test_map_report_preserves_absent_overall_score() -> None:
    """An absent overall score must not become an explicit zero."""

    report = _make_report(overall_score=None)

    result = map_report_to_pb(
        report,
        request_id="request-002",
        resume_document_id="resume-001",
        job_description_document_id="job-001",
    )

    assert result.WhichOneof("outcome") == "report"
    assert not result.report.HasField("overall_score")


def test_map_requirement_match_handles_resume_evidence_without_location() -> None:
    requirement = _make_requirement_match()
    requirement = requirement.model_copy(
        update={
            "resume_evidence": [
                Evidence(text="Built applications using Python."),
            ],
        },
    )

    result = map_requirement_match_to_pb(
        requirement,
        resume_document_id="resume-001",
        job_description_document_id="job-001",
    )

    assert len(result.evidence) == 2
    assert result.evidence[1].document_id == "resume-001"
    assert result.evidence[1].text == "Built applications using Python."
    assert not result.evidence[1].HasField("location")
