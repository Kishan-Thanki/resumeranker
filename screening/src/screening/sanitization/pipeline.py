from __future__ import annotations

from screening.sanitization.detector import detect_pii
from screening.sanitization.pdf import extract_text
from screening.sanitization.redaction import redact_pii


def sanitize_document(pdf_bytes: bytes, document_name: str) -> str:
    """Extract text from a PDF document, detect PII, and apply redaction."""
    text = extract_text(pdf_bytes, document_name)
    pii = detect_pii(text)
    return redact_pii(text, pii)
