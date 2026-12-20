import json

from app.search_filters import SearchFilters
from app.services.retrieval import retrieve_documents
from app.services.llm import generate_response

NO_ANSWER = "I couldn't find that information in your uploaded documents."


def answer_from_documents(question: str, *, filters: SearchFilters | None = None) -> str:
    """Answer questions using retrieved document passages."""

    # Keep the full reranked shortlist. Useful evidence can rank below fifth.
    results = retrieve_documents(question, filters=filters)

    # Filter on best cosine distance, preserving the reranked order.
    relevant_results = [
        result for result in results
        if result["distance"] <= 0.60
    ]

    if not relevant_results:
        return NO_ANSWER

    # Normalize whitespace so table cells survive PDF line breaks.
    passages = [" ".join(result["text"].split()) for result in relevant_results]
    context = "\n\n---\n\n".join(passages)
    prompt = f"""
Answer only from the excerpts below. Return a JSON object with two strings:
"answer" is a concise answer without citations.
"evidence" is one continuous, verbatim quote supporting the answer.
Copy enough surrounding words or table cells to identify the passage.
Never add ellipses or change numbers in the quote.
If unsupported, return {{}}. Do not use outside knowledge.

DOCUMENT EXCERPTS:
{context}

USER QUESTION:
{question}

Check the entity, metric and period. For tables, distinguish annual totals
from quarters and match years to columns or rows. Never substitute a different
year. Include the exact reported value in both the answer and the quote.
"""
    try:
        response = json.loads(generate_response(prompt, json_mode=True))
    except json.JSONDecodeError:
        return NO_ANSWER

    if not isinstance(response, dict):
        return NO_ANSWER

    answer = response.get("answer")
    evidence = response.get("evidence")
    if not isinstance(answer, str) or not answer.strip() or not isinstance(evidence, str):
        return NO_ANSWER

    # Only cite a page we can trace to the supplied text.
    quote = " ".join(evidence.split())
    sources = {
        (result["metadata"]["document_name"], result["metadata"]["page"])
        for result, passage in zip(relevant_results, passages)
        if quote and quote in passage
    }
    if len(sources) != 1:
        return NO_ANSWER

    source, page = sources.pop()
    return f"{answer.strip()}\n\n[Source: {source}, Page: {page}]"
