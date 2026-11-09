from __future__ import annotations

from collections.abc import Collection, Sequence

from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import (
    OperatorConfig,
)
from presidio_anonymizer.entities import (
    RecognizerResult as AnonymizerRecognizerResult,
)

from ._types import PIISpan

DEFAULT_REDACTION_ENTITIES = frozenset(
    {
        "PERSON",
        "EMAIL_ADDRESS",
        "PHONE_NUMBER",
    }
)


def redact_pii(
    text: str,
    spans: Sequence[PIISpan],
    *,
    entities_to_redact: Collection[str] = DEFAULT_REDACTION_ENTITIES,
) -> str:
    """Redact selected PII entities from extracted text.

    Parameters
    ----------
    text:
        The plain-text document to redact.
    spans:
        PII spans as returned by the configured detector.
    entities_to_redact:
        Entity types to replace. Spans outside this collection remain
        unchanged.

    Returns
    -------
    str
        The redacted text, with matched spans replaced by entity tokens.
    """

    if not isinstance(text, str):
        raise TypeError("Text must be a string.")

    if isinstance(spans, (str, bytes, bytearray)) or not isinstance(
        spans, Sequence
    ):
        raise TypeError("Spans must be a sequence.")

    if isinstance(entities_to_redact, (str, bytes, bytearray)) or not isinstance(
        entities_to_redact, Collection
    ):
        raise TypeError("Entities to redact must be a collection.")

    entity_types = tuple(entities_to_redact)

    if any(
        not isinstance(entity_type, str) or not entity_type.strip()
        for entity_type in entity_types
    ):
        raise ValueError("Entity types must be non-empty strings.")

    selected_entity_types = frozenset(entity_types)

    for span in spans:
        if not isinstance(span, PIISpan):
            raise TypeError("Spans must contain PIISpan objects.")

        if not isinstance(span.entity_type, str) or not span.entity_type.strip():
            raise ValueError("Span entity types must be non-empty strings.")

        if (
            not isinstance(span.start, int)
            or isinstance(span.start, bool)
            or not isinstance(span.end, int)
            or isinstance(span.end, bool)
            or not 0 <= span.start < span.end <= len(text)
        ):
            raise ValueError("Span positions do not match the supplied text.")

    selected_spans = [
        span for span in spans
        if span.entity_type in selected_entity_types
    ]

    if not selected_spans:
        return text

    anonymizer_results = [
        AnonymizerRecognizerResult(
            entity_type=span.entity_type,
            start=span.start,
            end=span.end,
            score=span.score,
        )
        for span in selected_spans
    ]

    operators = {
        "DEFAULT": OperatorConfig(
            "replace",
            {"new_value": "<REDACTED>"},
        ),
        **{
            entity_type: OperatorConfig(
                "replace",
                {"new_value": f"<{entity_type}>"},
            )
            for entity_type in {
                span.entity_type for span in selected_spans
            }
        },
    }

    anonymizer = AnonymizerEngine()

    result = anonymizer.anonymize(
        text=text,
        analyzer_results=anonymizer_results,
        operators=operators,
    )

    return result.text
