
from app.services.document_processor import extract_pdf_text, chunk_pages
from app.services.vector_store import add_chunks, search_chunks

from pathlib import Path

# Find your uploaded PDF
uploads_folder = Path("uploads")
pdf_files = list(uploads_folder.glob("*.pdf"))

if not pdf_files:
    print("No PDF files found.")
    raise SystemExit(1)

pdf_path = pdf_files[0]

print(f"Processing: {pdf_path.name}")

# Extract and chunk
pages = extract_pdf_text(str(pdf_path))
chunks = chunk_pages(pages, pdf_path.name)

print(f"Extracted {len(pages)} pages.")
print(f"Created {len(chunks)} chunks.")

# Store embeddings
document_id = pdf_path.stem

print("\nGenerating embeddings and storing chunks...")
add_chunks(chunks, document_id)

print("Successfully stored chunks!")

# Search test
question = "What is the Orchard project?"

print(f"\nSearching for: {question}")

results = search_chunks(question, limit=5)

for result in results:
    print("\n-----------------------------------")
    print(f"Document: {result['metadata']['document_name']}")
    print(f"Page: {result['metadata']['page']}")
    print(f"Distance: {result['distance']:.4f}")
    print(result["text"][:500])

from app.services.vector_store import collection

print("\n========== VECTOR DATABASE ==========")
print(f"Total vectorized chunks: {collection.count()}")
print("\n========== INDEXED DOCUMENTS ==========")

results = collection.get(include=["metadatas"])

document_names = set(
    metadata["document_name"]
    for metadata in results["metadatas"]
)

for name in sorted(document_names):
    print(name)
