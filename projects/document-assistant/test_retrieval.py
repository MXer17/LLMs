
from app.services.postgres_vector_store import search_chunks

questions = [
    "What was 3M's total revenue in 2016?",
    "What were 3M's total net sales in 2016?",
    "3M 2016 annual consolidated net sales",
    "2016 consolidated statement of income net sales"
]

for question in questions:
    print("\n" + "=" * 80)
    print(f"Question: {question}")

    results = search_chunks(question, limit=5)

    for index, result in enumerate(results, start=1):
        print("\n" + "-" * 70)
        print(f"Result: {index}")
        print(f"Source: {result['metadata']['document_name']}")
        print(f"Page: {result['metadata']['page']}")
        print(f"Distance: {result['distance']:.4f}")
        print(result["text"])
