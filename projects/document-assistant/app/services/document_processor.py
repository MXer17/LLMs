
import pymupdf
from pathlib import Path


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
            text = page.get_text("text").strip()

            if text:
                pages.append({
                    "page": page_number,
                    "text": text
                })

    return pages

def chunk_pages(
    pages: list[dict],
    document_name: str,
    chunk_size: int = 1200,
    overlap: int = 200
) -> list[dict]:
    """
    Split extracted pages into smaller overlapping chunks.
    Preserve document name and page number.
    """

    if chunk_size <= 0 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("Invalid chunk_size or overlap.")

    chunks = []
    chunk_index = 0

    for page in pages:
        text = page["text"]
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
                chunks.append({
                    "text": chunk_text,
                    "metadata": {
                        "document_name": document_name,
                        "page": page["page"],
                        "chunk_index": chunk_index
                    }
                })
                chunk_index += 1

            if end >= len(text):
                break

            start = max(start + 1, end - overlap)

    return chunks
