from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.services.document_processor import extract_pdf_text, chunk_pages
from app.services.postgres_vector_store import create_embeddings, insert_chunks
from app.services.database import get_connection
from app.services.document_repository import insert_document


UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB


def store_document(original_name: str, content: bytes) -> dict:
    """Prepare the vectors first, then commit metadata and chunks together."""
    extension = Path(original_name).suffix.lower()
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    document_id = str(uuid4())
    stored_name = f"{document_id}{extension}"
    file_path = UPLOAD_DIR / stored_name

    document = {
        "id": document_id,
        "name": original_name,
        "stored_name": stored_name,
        "size": len(content),
        "uploaded_at": datetime.now(timezone.utc),
        "status": "Uploaded"
    }

    output = file_path.open("xb")
    try:
        with output:
            output.write(content)

        chunks = []
        if extension == ".pdf":
            chunks = chunk_pages(extract_pdf_text(str(file_path)), original_name)
            if not chunks:
                raise ValueError("No extractable text")
            embeddings = create_embeddings([chunk["text"] for chunk in chunks])
            document["status"] = "Indexed"

        with get_connection() as conn:
            insert_document(conn, document)
            if chunks:
                with conn.cursor() as cursor:
                    insert_chunks(cursor, chunks, document_id, embeddings)
    except BaseException:
        # Only remove our UUID copy. The input PDF is never modified.
        file_path.unlink(missing_ok=True)
        raise
    return document
