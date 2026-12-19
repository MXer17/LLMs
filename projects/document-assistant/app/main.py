from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
import json

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse

from app.config import settings
from app.services.rag import answer_from_documents
from app.services.document_processor import extract_pdf_text, chunk_pages
from app.services.vector_store import add_chunks



app = FastAPI(title=settings.app_name)

# Local document storage
UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

METADATA_FILE = UPLOAD_DIR / "documents.json"

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB


def load_documents():
    if not METADATA_FILE.exists():
        return []

    try:
        return json.loads(METADATA_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def save_documents(documents):
    METADATA_FILE.write_text(
        json.dumps(documents, indent=4),
        encoding="utf-8"
    )


class ChatRequest(__import__("pydantic").BaseModel):
    question: str


class ChatResponse(__import__("pydantic").BaseModel):
    answer: str


@app.get("/")
def root():
    return {"message": "LocalAI Document Assistant is running!"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    try:
        answer = answer_from_documents(request.question)
        return ChatResponse(answer=answer)
    except Exception as error:
        print(f"Chat error: {error}")
        raise HTTPException(
            status_code=503,
            detail="Unable to generate a response. Check the backend logs."
        )

@app.get("/documents")
def get_documents():
    return load_documents()


@app.post("/documents")

async def upload_document(file: UploadFile = File(...)):
    original_name = Path(file.filename or "").name
    extension = Path(original_name).suffix.lower()

    if not original_name or extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX, and TXT files are supported."
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the 25 MB upload limit."
        )

    document_id = str(uuid4())
    stored_name = f"{document_id}{extension}"
    file_path = UPLOAD_DIR / stored_name

    file_path.write_bytes(content)

    # Index PDF content for RAG
    if extension == ".pdf":
        try:
            pages = extract_pdf_text(str(file_path))

            chunks = chunk_pages(
                pages,
                document_name=original_name
            )

            add_chunks(chunks, document_id)

        except Exception as error:
            print(f"Document indexing failed: {error}")
            file_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=500,
                detail="Document uploaded, but indexing failed."
            )

    document = {
        "id": document_id,
        "name": original_name,
        "stored_name": stored_name,
        "size": len(content),
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
        "status": "Indexed" if extension == ".pdf" else "Uploaded"
    }

    documents = load_documents()
    documents.append(document)
    save_documents(documents)

    return document



@app.delete("/documents/{document_id}")
def delete_document(document_id: str):
    documents = load_documents()

    document = next(
        (item for item in documents if item["id"] == document_id),
        None
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    file_path = UPLOAD_DIR / document["stored_name"]

    if file_path.exists():
        file_path.unlink()

    documents = [
        item for item in documents
        if item["id"] != document_id
    ]

    save_documents(documents)

    return JSONResponse({
        "message": "Document deleted successfully."
    })