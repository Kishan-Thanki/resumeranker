# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

from types import SimpleNamespace
from typing import cast
from unittest.mock import Mock

import pytest

import screening.sanitization.redaction as redaction_module
from screening.sanitization._types import PIISpan
from screening.sanitization.redaction import (
    DEFAULT_REDACTION_ENTITIES,
    redact_pii,
)


def _span(
    text: str,
    value: str,
    entity_type: str,
    *,
    score: float = 0.99,
) -> PIISpan:
    start = text.index(value)

    return PIISpan(
        entity_type=entity_type,
        start=start,
        end=start + len(value),
        score=score,
    )


def test_redact_pii_replaces_person_name() -> None:
    text = "Candidate: Kishan Thanki"

    result = redact_pii(
        text,
        [_span(text, "Kishan Thanki", "PERSON")],
    )

    assert result == "Candidate: <PERSON>"
    assert "Kishan Thanki" not in result


def test_redact_pii_replaces_email_address() -> None:
    text = "Contact: kishan@example.com"

    result = redact_pii(
        text,
        [_span(text, "kishan@example.com", "EMAIL_ADDRESS")],
    )

    assert result == "Contact: <EMAIL_ADDRESS>"
    assert "kishan@example.com" not in result


def test_redact_pii_replaces_phone_number() -> None:
    text = "Phone: +919876543210"

    result = redact_pii(
        text,
        [_span(text, "+919876543210", "PHONE_NUMBER")],
    )

    assert result == "Phone: <PHONE_NUMBER>"
    assert "+919876543210" not in result


def test_redact_pii_replaces_multiple_supported_entities() -> None:
    text = "Kishan Thanki, kishan@example.com, +919876543210"

    spans = [
        _span(text, "Kishan Thanki", "PERSON"),
        _span(text, "kishan@example.com", "EMAIL_ADDRESS"),
        _span(text, "+919876543210", "PHONE_NUMBER"),
    ]

    result = redact_pii(text, spans)

    assert result == "<PERSON>, <EMAIL_ADDRESS>, <PHONE_NUMBER>"


def test_redact_pii_preserves_entities_outside_default_policy() -> None:
    text = "Kishan lives in Ahmedabad."

    spans = [
        _span(text, "Kishan", "PERSON"),
        _span(text, "Ahmedabad", "LOCATION"),
    ]

    result = redact_pii(text, spans)

    assert result == "<PERSON> lives in Ahmedabad."


def test_redact_pii_uses_custom_entity_selection() -> None:
    text = "Kishan lives in Ahmedabad."

    spans = [
        _span(text, "Kishan", "PERSON"),
        _span(text, "Ahmedabad", "LOCATION"),
    ]

    result = redact_pii(
        text,
        spans,
        entities_to_redact={"LOCATION"},
    )

    assert result == "Kishan lives in <LOCATION>."


def test_redact_pii_can_disable_all_redaction() -> None:
    text = "Kishan lives in Ahmedabad."

    spans = [
        _span(text, "Kishan", "PERSON"),
    ]

    result = redact_pii(
        text,
        spans,
        entities_to_redact=set(),
    )

    assert result == text


def test_redact_pii_returns_original_text_without_spans() -> None:
    text = "No detected personal information."

    assert redact_pii(text, []) == text


def test_redact_pii_returns_original_text_when_no_entity_is_selected() -> None:
    text = "Kishan lives in Ahmedabad."

    spans = [
        _span(text, "Ahmedabad", "LOCATION"),
    ]

    assert redact_pii(text, spans) == text


def test_default_redaction_entities_are_expected() -> None:
    assert DEFAULT_REDACTION_ENTITIES == frozenset(
        {
            "PERSON",
            "EMAIL_ADDRESS",
            "PHONE_NUMBER",
        },
    )


@pytest.mark.parametrize(
    "invalid_text",
    [
        None,
        123,
        b"not text",
    ],
)
def test_redact_pii_rejects_non_string_text(
    invalid_text: object,
) -> None:
    with pytest.raises(TypeError, match="Text must be a string"):
        redact_pii(
            cast(str, invalid_text),
            [],
        )


@pytest.mark.parametrize(
    "invalid_spans",
    [
        None,
        "not spans",
        b"not spans",
        bytearray(b"not spans"),
        123,
        iter([]),
    ],
)
def test_redact_pii_rejects_non_sequence_spans(
    invalid_spans: object,
) -> None:
    with pytest.raises(TypeError, match="Spans must be a sequence"):
        redact_pii(
            "Some text.",
            cast(list[PIISpan], invalid_spans),
        )


@pytest.mark.parametrize(
    "invalid_entities",
    [
        "PERSON",
        b"PERSON",
        bytearray(b"PERSON"),
        None,
        123,
    ],
)
def test_redact_pii_rejects_invalid_entity_collection(
    invalid_entities: object,
) -> None:
    with pytest.raises(
        TypeError,
        match="Entities to redact must be a collection",
    ):
        redact_pii(
            "Kishan",
            [],
            entities_to_redact=cast(set[str], invalid_entities),
        )


@pytest.mark.parametrize(
    "invalid_entities",
    [
        {""},
        {"PERSON", " "},
        {123},
        [[]],
    ],
)
def test_redact_pii_rejects_invalid_entity_names(
    invalid_entities: list[object] | set[object],
) -> None:
    with pytest.raises(
        ValueError,
        match="Entity types must be non-empty strings",
    ):
        redact_pii(
            "Kishan",
            [],
            entities_to_redact=cast(set[str], invalid_entities),
        )


def test_redact_pii_rejects_non_pii_span_objects() -> None:
    with pytest.raises(
        TypeError,
        match="Spans must contain PIISpan objects",
    ):
        redact_pii(
            "Kishan",
            cast(list[PIISpan], [object()]),
        )


def test_redact_pii_rejects_empty_span_entity_type() -> None:
    invalid_span = PIISpan(
        entity_type=" ",
        start=0,
        end=6,
        score=0.99,
    )

    with pytest.raises(
        ValueError,
        match="Span entity types must be non-empty strings",
    ):
        redact_pii(
            "Kishan",
            [invalid_span],
        )


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (-1, 6),
        (0, 0),
        (2, 2),
        (0, 100),
        (5, 2),
        (0.5, 6),
        (0, 6.5),
        (True, 6),
        (0, False),
    ],
)
def test_redact_pii_rejects_invalid_span_positions(
    start: object,
    end: object,
) -> None:
    text = "Kishan"

    invalid_span = PIISpan(
        entity_type="PERSON",
        start=cast(int, start),
        end=cast(int, end),
        score=0.99,
    )

    with pytest.raises(
        ValueError,
        match="Span positions do not match the supplied text",
    ):
        redact_pii(
            text,
            [invalid_span],
        )


def test_redact_pii_returns_without_creating_anonymizer_when_nothing_matches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    anonymizer_factory = Mock()

    monkeypatch.setattr(
        redaction_module,
        "AnonymizerEngine",
        anonymizer_factory,
    )

    text = "Kishan lives in Ahmedabad."
    spans = [
        _span(text, "Ahmedabad", "LOCATION"),
    ]

    assert redact_pii(text, spans) == text
    anonymizer_factory.assert_not_called()


def test_redact_pii_passes_overlapping_spans_to_presidio(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "Jane Smith"

    spans = [
        _span(text, "Jane Smith", "PERSON"),
        PIISpan(
            entity_type="EMAIL_ADDRESS",
            start=5,
            end=10,
            score=0.90,
        ),
    ]

    anonymizer = Mock()
    anonymizer.anonymize.return_value = SimpleNamespace(
        text="<PERSON>",
    )

    anonymizer_factory = Mock(return_value=anonymizer)

    monkeypatch.setattr(
        redaction_module,
        "AnonymizerEngine",
        anonymizer_factory,
    )

    result = redact_pii(text, spans)

    assert result == "<PERSON>"
    anonymizer_factory.assert_called_once_with()

    call_arguments = anonymizer.anonymize.call_args.kwargs

    assert call_arguments["text"] == text
    assert [
        (span.entity_type, span.start, span.end, span.score)
        for span in call_arguments["analyzer_results"]
    ] == [
        ("PERSON", 0, 10, 0.99),
        ("EMAIL_ADDRESS", 5, 10, 0.90),
    ]

    assert set(call_arguments["operators"]) == {
        "DEFAULT",
        "PERSON",
        "EMAIL_ADDRESS",
    }
