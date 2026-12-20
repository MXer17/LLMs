
from uuid import uuid4
from datetime import datetime, timezone

from app.services.document_repository import (
    add_document,
    delete_document
)

from app.services.postgres_vector_store import (
    add_chunks,
    search_chunks
)

document_id = str(uuid4())

document = {
    "id": document_id,
    "name": "test_vector.pdf",
    "stored_name": f"{document_id}.pdf",
    "size": 1024,
    "status": "Indexed",
    "uploaded_at": datetime.now(timezone.utc)
}

chunks = [
    {
        "text": "Project Orchard automates employee service requests.",
        "metadata": {
            "chunk_index": 0,
            "page": 1
        }
    },
    {
        "text": "Employees receive 20 days of vacation each year.",
        "metadata": {
            "chunk_index": 1,
            "page": 2
        }
    },
    {
        "text": "Project Orchard has a pilot team of 14 employees.",
        "metadata": {
            "chunk_index": 2,
            "page": 3
        }
    }
]

add_document(document)

try:
    add_chunks(chunks, document_id)
    print("Chunks successfully stored in PostgreSQL!")

    question = "What is Project Orchard?"

    print(f"\nQuestion: {question}\n")

    results = search_chunks(question, limit=3)

    for result in results:
        print("Text:", result["text"])
        print("Source:", result["metadata"]["document_name"])
        print("Page:", result["metadata"]["page"])
        print("Distance:", result["distance"])
        print("-" * 50)

finally:
    delete_document(document_id)
    print("Test document and chunks deleted.")
