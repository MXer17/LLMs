
from app.services.query_rewriter import generate_search_queries

questions = [
    "What was 3M's total revenue in 2016?",
    "What were 3M's primary business segments?",
    "How many employees did 3M have in 2016?",
    "What risks did 3M identify in its annual report?",
    "What is the capital of France?"
]

for question in questions:
    queries = generate_search_queries(question)

    print("\n" + "=" * 70)
    print(f"Original: {question}")
    print("Search queries:")

    for index, query in enumerate(queries, start=1):
        print(f"  {index}. {query}")
