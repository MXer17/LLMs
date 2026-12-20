from pathlib import Path
from uuid import UUID
import logging

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.config import settings
from app.search_filters import SearchFilters
from app.services.rag import answer_from_documents
from app.services.ingestion import ALLOWED_EXTENSIONS, MAX_FILE_SIZE, UPLOAD_DIR, store_document
from app.services import document_repository


logger = logging.getLogger(__name__)

app = FastAPI(title=settings.app_name)


class ChatRequest(BaseModel):
    question: str
    filters: SearchFilters | None = None


class ChatResponse(BaseModel):
    answer: str


@app.get("/")
def root():
    return {"message": "LocalAI Document Assistant is running!", "chat_model": settings.chat_model}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    try:
        answer = answer_from_documents(request.question, filters=request.filters)
        return ChatResponse(answer=answer)

    except Exception:
        logger.exception("Chat error")

        raise HTTPException(
            status_code=503,
            detail="Unable to generate a response. Check the backend logs."
        )


@app.get("/documents")
def get_documents():
    return document_repository.get_documents()


@app.post("/documents")
def upload_document(file: UploadFile = File(...)):
    original_name = Path(file.filename or "").name
    extension = Path(original_name).suffix.lower()

    if not original_name or extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX, and TXT files are supported."
        )

    content = file.file.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the 25 MB upload limit."
        )

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty."
        )

    try:
        return store_document(original_name, content)
    except Exception:
        logger.exception("Document upload or indexing failed")
        raise HTTPException(
            status_code=500,
            detail="Document upload or indexing failed."
        )


@app.delete("/documents/{document_id}")
def delete_document(document_id: UUID):
    document_id = str(document_id)

    document = document_repository.get_document(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    file_path = UPLOAD_DIR / document["stored_name"]

    # Delete database record and associated vector chunks
    document_repository.delete_document(document_id)

    # Delete original file
    try:
        file_path.unlink(missing_ok=True)
    except OSError:
        logger.exception("Unable to delete original file")

        raise HTTPException(
            status_code=500,
            detail="Database record deleted, but file cleanup failed."
        )

    return JSONResponse({
        "message": "Document deleted successfully."
    })
