from __future__ import annotations

import threading

import pypdfium2 as pdfium

_PDFIUM_LOCK = threading.Lock()

MAX_PDF_PAGES = 20


class PDFExtractionError(ValueError):
    """Raised when PDF content cannot be opened or extracted."""


def extract_text(pdf_bytes: bytes, document_name: str) -> str:
    """Extract text from all pages of an already-validated PDF."""

    try:
        with _PDFIUM_LOCK, pdfium.PdfDocument(pdf_bytes) as document:
            page_count = len(document)

            if page_count == 0:
                raise PDFExtractionError(f"{document_name} PDF contains no pages.")

            if page_count > MAX_PDF_PAGES:
                raise PDFExtractionError(
                    f"{document_name} PDF exceeds the {MAX_PDF_PAGES}-page limit."
                )

            pages: list[str] = []

            for page_index in range(page_count):
                page = document[page_index]

                try:
                    text_page = page.get_textpage()

                    try:
                        page_text = text_page.get_text_bounded()
                    finally:
                        text_page.close()

                finally:
                    page.close()

                page_text = page_text.replace("\r\n", "\n").replace("\r", "\n").strip()

                if page_text:
                    pages.append(page_text)

            extracted_text = "\n\n".join(pages).strip()

    except pdfium.PdfiumError as exc:
        raise PDFExtractionError(
            f"{document_name} PDF could not be opened or read."
        ) from exc

    if not extracted_text:
        raise PDFExtractionError(
            f"{document_name} PDF contains no extractable text. "
            "It may be a scanned or image-only document."
        )

    return extracted_text
