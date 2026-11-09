from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PIISpan:
    """A detected PII entity and its character-level position in source text."""

    entity_type: str
    start: int
    end: int
    score: float
