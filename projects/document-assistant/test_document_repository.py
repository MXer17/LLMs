
from uuid import uuid4
from datetime import datetime, timezone

from app.services.document_repository import (
    add_document,
    get_documents,
    get_document,
    delete_document,
    update_document_status
)

document_id = str(uuid4())

document = {
    "id": document_id,
    "name": "test.pdf",
    "stored_name": f"{document_id}.pdf",
    "size": 1024,
    "status": "Uploaded",
    "uploaded_at": datetime.now(timezone.utc)
}

add_document(document)
print("Document created:", get_document(document_id))

update_document_status(document_id, "Indexed")
print("Updated status:", get_document(document_id)["status"])

print("Total documents:", len(get_documents()))

print("Deleted:", delete_document(document_id))

print("Document after deletion:", get_document(document_id))
