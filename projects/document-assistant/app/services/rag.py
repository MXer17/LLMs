
from app.services.vector_store import search_chunks
from app.services.llm import generate_response


def answer_from_documents(question: str) -> str:
    """Answer questions using retrieved document passages."""

    results = search_chunks(question, limit=5)

    # Don't answer if no relevant document content was found.
    relevant_results = [
        result for result in results
        if result["distance"] <= 0.60
    ]

    if not relevant_results:
        return "I couldn't find that information in your uploaded documents."

    # Build the context Qwen will use.
    context_parts = []

    for result in relevant_results:
        metadata = result["metadata"]

        source = metadata["document_name"]
        page = metadata["page"]

        context_parts.append(
            f"[Source: {source}, Page: {page}]\n"
            f"{result['text']}"
        )

    context = "\n\n---\n\n".join(context_parts)

    prompt = f"""
You are a document assistant.

Answer the user's question using ONLY the document excerpts
provided below.

Rules:
1. Do not use your pretrained knowledge to fill in missing information.
2. Do not invent facts, sources, or page numbers.
3. If the excerpts do not contain the answer, say:
   "I couldn't find that information in your uploaded documents."
4. Cite the source document and page number for factual claims.
5. Be clear and concise.

DOCUMENT EXCERPTS:
{context}

USER QUESTION:
{question}

ANSWER:
"""

    return generate_response(prompt)
