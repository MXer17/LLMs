
from pathlib import Path
from app.services.document_processor import (
    extract_pdf_text,
    chunk_pages
)

uploads_folder = Path("uploads")
pdf_files = list(uploads_folder.glob("*.pdf"))

if not pdf_files:
    print("No PDF files found.")
else:
    pdf_path = pdf_files[0]

    print(f"\nTesting: {pdf_path.name}\n")

    pages = extract_pdf_text(str(pdf_path))

    print(f"Extracted {len(pages)} pages.")

    chunks = chunk_pages(
        pages,
        document_name=pdf_path.name
    )

    print(f"Created {len(chunks)} chunks.\n")

    for chunk in chunks[:5]:
        print("-----------------------------------")
        print(f"Chunk: {chunk['metadata']['chunk_index']}")
        print(f"Page: {chunk['metadata']['page']}")
        print(chunk["text"][:300])
        print()
