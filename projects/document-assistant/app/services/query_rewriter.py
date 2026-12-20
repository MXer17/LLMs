
import json
from app.services.llm import generate_response


def generate_search_queries(question: str) -> list[str]:
    prompt = f"""
You are an expert document retrieval specialist.

Generate three alternative search queries that will help
retrieve document passages answering the user's question.

Each query should approach the question differently:

1. A concise keyword-based search query.
2. A query using alternative terminology and synonyms.
3. A query using formal terminology likely to appear
   in source documents, reports, or technical manuals.

Preserve important names, dates, numbers, and entities.
For annual revenue questions use "annual consolidated net sales" as a synonym.
Do not answer the question.
Do not invent facts.

Example:

Question: What was 3M's total revenue in 2016?

Output:
[
    "3M total revenue 2016",
    "3M 2016 annual consolidated net sales",
    "3M 2016 income statement annual sales"
]

Return only a valid JSON array of three strings.
Do not include markdown or explanations.

USER QUESTION:
{question}
"""

    response = generate_response(prompt).strip()

    try:
        queries = json.loads(response)

        if not isinstance(queries, list):
            return [question]

        valid_queries = [
            query.strip()
            for query in queries
            if isinstance(query, str) and query.strip()
        ][:3]

        return list(dict.fromkeys([question] + valid_queries))

    except json.JSONDecodeError:
        return [question]
