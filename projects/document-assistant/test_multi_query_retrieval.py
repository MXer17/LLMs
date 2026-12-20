
from app.services.retrieval import retrieve_documents

question = "What was 3M's total revenue in 2016?"

results = retrieve_documents(question)

print(f"\nQuestion: {question}")
print(f"Unique results returned: {len(results)}")

for rank, result in enumerate(results, start=1):
    metadata = result["metadata"]

    print("\n" + "=" * 70)
    print(f"Rank: {rank}")
    print(f"Source: {metadata['document_name']}")
    print(f"Page: {metadata['page']}")
    print(f"RRF score: {result['rrf_score']:.6f}")
    print(f"Best distance: {result['distance']:.4f}")
    print(f"Matched queries: {len(result['matched_queries'])}")
    print(f"Search methods: {', '.join(result['matched_methods'])}")
    print("-" * 70)
    print(result["text"])
