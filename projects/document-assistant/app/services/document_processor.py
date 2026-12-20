
import pymupdf
from pathlib import Path

from app.services.financial_tables import find_annual_tables, table_chunks


def extract_pdf_text(file_path: str) -> list[dict]:
    """
    Extract text from a PDF while preserving page numbers.
    Returns one dictionary per page.
    """

    path = Path(file_path)

    if path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported.")

    pages = []

    with pymupdf.open(path) as pdf:
        for page_number, page in enumerate(pdf, start=1):
            # PostgreSQL TEXT rejects NULs. Separate adjoining words before embedding.
            text = page.get_text("text").replace("\x00", " ").strip()

            if text:
                pages.append({
                    "page": page_number,
                    "text": text,
                    "tables": find_annual_tables(page, text),
                })

    return pages


def chunk_pages(
    pages: list[dict],
    document_name: str,
    chunk_size: int = 1200,
    overlap: int = 200
) -> list[dict]:
    """
    Overlap prose, but keep financial rows whole under repeated headers.
    """

    if chunk_size <= 0 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("Invalid chunk_size or overlap.")

    chunks = []
    for page in pages:
        text = page["text"]
        cursor = 0
        parts = []
        for table in page.get("tables", []):
            formatted = table_chunks(table, chunk_size)
            if not formatted:
                continue
            parts.extend(_split_text(text[cursor:table["start"]], chunk_size, overlap))
            parts.extend(formatted)
            cursor = table["end"]
        parts.extend(_split_text(text[cursor:], chunk_size, overlap))

        for part in parts:
            chunks.append({
                "text": part,
                "metadata": {
                    "document_name": document_name,
                    "page": page["page"],
                    "chunk_index": len(chunks)
                }
            })
    return chunks


def _split_text(text, chunk_size, overlap):
    start = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))

        # Try to end at a word boundary.
        if end < len(text):
            boundary = text.rfind(" ", start, end)
            if boundary > start + chunk_size // 2:
                end = boundary

        chunk_text = text[start:end].strip()

        if chunk_text:
            yield chunk_text

        if end >= len(text):
            break

        start = max(start + 1, end - overlap)
