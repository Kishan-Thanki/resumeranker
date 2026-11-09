from __future__ import annotations

from unittest.mock import Mock

import screening.sanitization.pipeline as pipeline_module
from screening.sanitization._types import PIISpan
from screening.sanitization.pipeline import sanitize_document


def test_sanitize_document_runs_extraction_detection_and_redaction(monkeypatch) -> None:
    pdf_bytes = b"%PDF-1.4 sample content"
    doc_name = "Resume"

    mock_extract = Mock(return_value="Raw extracted text with Jane Doe")
    spans = (PIISpan(start=19, end=27, entity_type="PERSON", score=0.95),)
    mock_detect = Mock(return_value=spans)
    mock_redact = Mock(return_value="Raw extracted text with [REDACTED_PERSON]")

    monkeypatch.setattr(pipeline_module, "extract_text", mock_extract)
    monkeypatch.setattr(pipeline_module, "detect_pii", mock_detect)
    monkeypatch.setattr(pipeline_module, "redact_pii", mock_redact)

    result = sanitize_document(pdf_bytes, doc_name)

    assert result == "Raw extracted text with [REDACTED_PERSON]"
    mock_extract.assert_called_once_with(pdf_bytes, doc_name)
    mock_detect.assert_called_once_with("Raw extracted text with Jane Doe")
    mock_redact.assert_called_once_with("Raw extracted text with Jane Doe", spans)
