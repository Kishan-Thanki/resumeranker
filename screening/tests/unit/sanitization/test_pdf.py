
# =============================================================================
# AI-ASSISTED TEST FILE
# Generated with AI coding assistance.
# Do not modify directly. Update the corresponding test-generation instructions
# and regenerate this file when changes are required.
# =============================================================================

from __future__ import annotations

import pytest

from screening.sanitization.pdf import (
    MAX_PDF_PAGES,
    PDFExtractionError,
    extract_text,
)


def _build_pdf(*page_texts: str | None) -> bytes:
    """Build a small valid PDF containing Windows-1252 text."""

    def make_text_stream(text: str | None) -> bytes:
        if text is None or not text:
            return b""

        escaped = (
            text.encode("cp1252")
            .replace(b"\\", b"\\\\")
            .replace(b"(", b"\\(")
            .replace(b")", b"\\)")
        )

        return (
            b"BT\n"
            b"/F1 12 Tf\n"
            b"72 720 Td\n"
            b"(" + escaped + b") Tj\n"
            b"ET"
        )

    page_count = len(page_texts)
    font_id = 3 + (2 * page_count)

    objects: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
    }

    page_ids = [
        3 + (2 * index)
        for index in range(page_count)
    ]

    kids = b" ".join(
        f"{page_id} 0 R".encode("ascii")
        for page_id in page_ids
    )

    objects[2] = (
        b"<< /Type /Pages /Kids ["
        + kids
        + f"] /Count {page_count} >>".encode("ascii")
    )

    for index, text in enumerate(page_texts):
        page_id = 3 + (2 * index)
        content_id = page_id + 1

        stream = make_text_stream(text)

        objects[page_id] = (
            b"<< /Type /Page /Parent 2 0 R "
            b"/MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 "
            + f"{font_id} 0 R".encode("ascii")
            + b" >> >> "
            + f"/Contents {content_id} 0 R >>".encode("ascii")
        )

        objects[content_id] = (
            b"<< /Length "
            + str(len(stream)).encode("ascii")
            + b" >>\nstream\n"
            + stream
            + b"\nendstream"
        )

    objects[font_id] = (
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
        b"/Encoding /WinAnsiEncoding >>"
    )

    pdf = bytearray(
        b"%PDF-1.7\n"
        b"%\xe2\xe3\xcf\xd3\n"
    )

    offsets = [0]

    for object_id in range(1, font_id + 1):
        offsets.append(len(pdf))

        pdf.extend(
            f"{object_id} 0 obj\n".encode("ascii")
        )
        pdf.extend(objects[object_id])
        pdf.extend(b"\nendobj\n")

    xref_offset = len(pdf)

    pdf.extend(
        f"xref\n0 {font_id + 1}\n".encode("ascii")
    )
    pdf.extend(b"0000000000 65535 f \n")

    for offset in offsets[1:]:
        pdf.extend(
            f"{offset:010d} 00000 n \n".encode("ascii")
        )

    pdf.extend(
        (
            f"trailer\n"
            f"<< /Size {font_id + 1} /Root 1 0 R >>\n"
            f"startxref\n"
            f"{xref_offset}\n"
            f"%%EOF\n"
        ).encode("ascii")
    )

    return bytes(pdf)


def test_extract_text_reads_single_page_pdf() -> None:
    pdf = _build_pdf(
        "Resume evidence for backend engineering.",
    )

    result = extract_text(
        pdf,
        "Resume",
    )

    assert "Resume evidence for backend engineering." in result


def test_extract_text_reads_multiple_pages_in_order() -> None:
    pdf = _build_pdf(
        "First page evidence.",
        "Second page evidence.",
        "Third page evidence.",
    )

    result = extract_text(
        pdf,
        "Resume",
    )

    assert result.index("First page evidence.") < result.index(
        "Second page evidence.",
    )
    assert result.index("Second page evidence.") < result.index(
        "Third page evidence.",
    )


def test_extract_text_ignores_pages_without_text() -> None:
    pdf = _build_pdf(
        "First page evidence.",
        None,
        "Third page evidence.",
    )

    result = extract_text(
        pdf,
        "Resume",
    )

    assert "First page evidence." in result
    assert "Third page evidence." in result
    assert result.index("First page evidence.") < result.index(
        "Third page evidence.",
    )


def test_extract_text_joins_page_content_with_blank_lines() -> None:
    pdf = _build_pdf(
        "First page evidence.",
        "Second page evidence.",
    )

    result = extract_text(
        pdf,
        "Resume",
    )

    assert result == (
        "First page evidence.\n\nSecond page evidence."
    )


def test_extract_text_rejects_zero_page_pdf() -> None:
    pdf = _build_pdf()

    with pytest.raises(
        PDFExtractionError,
        match="Resume PDF could not be opened or read",
    ):
        extract_text(
            pdf,
            "Resume",
        )


def test_extract_text_rejects_document_without_extractable_text() -> None:
    pdf = _build_pdf(None)

    with pytest.raises(
        PDFExtractionError,
        match="Resume PDF contains no extractable text",
    ):
        extract_text(
            pdf,
            "Resume",
        )


def test_extract_text_preserves_accented_latin_characters() -> None:
    expected = "José García — München, São Paulo, François, café."

    result = extract_text(
        _build_pdf(expected),
        "Resume",
    )

    assert result == expected


def test_extract_text_accepts_page_count_at_limit() -> None:
    expected_pages = [
        f"Page {page_number}."
        for page_number in range(1, MAX_PDF_PAGES + 1)
    ]

    result = extract_text(
        _build_pdf(*expected_pages),
        "Resume",
    )

    assert result == "\n\n".join(expected_pages)


def test_extract_text_rejects_page_count_above_limit() -> None:
    pdf = _build_pdf(
        *(
            f"Page {page_number}."
            for page_number in range(MAX_PDF_PAGES + 1)
        ),
    )

    with pytest.raises(
        PDFExtractionError,
        match=(
            f"Resume PDF exceeds the {MAX_PDF_PAGES}-page limit"
        ),
    ):
        extract_text(
            pdf,
            "Resume",
        )


def test_extract_text_rejects_malformed_pdf() -> None:
    malformed_pdf = b"%PDF-1.7\nThis is not a valid PDF document."

    with pytest.raises(
        PDFExtractionError,
        match="Resume PDF could not be opened or read",
    ):
        extract_text(
            malformed_pdf,
            "Resume",
        )


def test_extract_text_includes_document_name_in_errors() -> None:
    pdf = _build_pdf(None)

    with pytest.raises(
        PDFExtractionError,
        match="Job description PDF contains no extractable text",
    ):
        extract_text(
            pdf,
            "Job description",
        )


def test_extract_text_rejects_document_with_zero_pages(monkeypatch) -> None:
    import screening.sanitization.pdf as pdf_module

    class EmptyPdfDocument:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def __len__(self) -> int:
            return 0

    monkeypatch.setattr(
        pdf_module.pdfium,
        "PdfDocument",
        lambda _: EmptyPdfDocument(),
    )

    with pytest.raises(
        PDFExtractionError,
        match="Resume PDF contains no pages",
    ):
        extract_text(b"%PDF-1.7", "Resume")
