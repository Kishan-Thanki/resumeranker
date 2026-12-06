from __future__ import annotations

from dataclasses import dataclass

from console.analysis.models import AnalysisResult, AnalysisServiceError


@dataclass(frozen=True, slots=True)
class AnalysisMetadata:
    """Metadata associated with one analysis request."""

    request_id: str
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class AnalysisOutcome:
    """Result or error produced by the application analysis workflow."""

    result: AnalysisResult | None
    error: AnalysisServiceError | None
    metadata: AnalysisMetadata
