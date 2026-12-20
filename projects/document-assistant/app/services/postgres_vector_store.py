
import numpy as np
import ollama

from app.config import settings
from app.search_filters import SearchFilters
from app.services.database import get_connection


ollama_client = ollama.Client(
    host=settings.ollama_base_url
)



def create_embeddings(
    texts: list[str],
    batch_size: int = 32
) -> list[list[float]]:

    if batch_size <= 0:
        raise ValueError("Batch size must be positive.")

    embeddings = []
    total = len(texts)

    for start in range(0, total, batch_size):
        batch = texts[start:start + batch_size]

        response = ollama_client.embed(
            model=settings.embedding_model,
            input=batch
        )

        embeddings.extend(response["embeddings"])

        print(
            f"Embedding progress: "
            f"{min(start + batch_size, total)}/{total}"
        )

    return embeddings



def add_chunks(chunks: list[dict], document_id: str):
    if not chunks:
        return

    embeddings = create_embeddings(
        [chunk["text"] for chunk in chunks]
    )

    with get_connection() as conn:
        with conn.cursor() as cursor:
            insert_chunks(cursor, chunks, document_id, embeddings)


def insert_chunks(cursor, chunks, document_id, embeddings):
    """Allow a batch importer to commit metadata and vectors together."""
    if len(embeddings) != len(chunks):
        raise ValueError("Expected one embedding per chunk.")
    cursor.executemany(
        """
        INSERT INTO document_chunks (
            document_id,
            chunk_index,
            page_number,
            content,
            embedding
        )
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (document_id, chunk_index)
        DO UPDATE SET
            page_number = EXCLUDED.page_number,
            content = EXCLUDED.content,
            embedding = EXCLUDED.embedding
        """,
        [
            (
                document_id,
                chunk["metadata"]["chunk_index"],
                chunk["metadata"].get("page"),
                chunk["text"],
                np.array(embedding, dtype=np.float32)
            )
            for chunk, embedding in zip(chunks, embeddings)
        ]
    )


def search_chunks(
    question: str, limit: int = 5, *, filters: SearchFilters | None = None
):
    """Retain the vector-only interface for diagnostics."""
    return search_rankings(question, limit, filters=filters, hybrid=False)["vector"]


def search_rankings(
    question: str, limit: int = 10, *, filters: SearchFilters | None = None,
    hybrid: bool = True,
) -> dict[str, list[dict]]:
    """Rank the same filtered chunks by cosine distance and lexical relevance."""
    filters = filters or SearchFilters()
    params = {
        "embedding": np.array(create_embeddings([question])[0], dtype=np.float32),
        "question": question,
        "ids": filters.document_ids,
        "page": filters.page,
        "limit": limit,
    }

    # Only constant SQL fragments are composed here. User values stay bound.
    scope = """
        FROM document_chunks c
        JOIN documents d ON c.document_id = d.id
        WHERE (%(ids)s::uuid[] IS NULL OR c.document_id = ANY(%(ids)s::uuid[]))
          AND (%(page)s::integer IS NULL OR c.page_number = %(page)s)
    """
    columns = """
        SELECT c.content, c.document_id, c.chunk_index, c.page_number,
               d.name AS document_name, c.embedding <=> %(embedding)s AS distance
    """
    vector_sql = columns + scope + " ORDER BY distance, c.id LIMIT %(limit)s"

    # Match any normalized term. Requiring every word in a natural-language
    # question would exclude passages that only contain the key terminology.
    text_sql = """
        WITH terms AS (
            SELECT string_agg(quote_literal(term), ' | ')::tsquery AS query
            FROM unnest(tsvector_to_array(to_tsvector('english', %(question)s))) AS term
        ), candidates AS (
    """ + columns + ", to_tsvector('english', c.content) AS tokens " + scope + """
        )
        SELECT candidates.*, ts_rank(tokens, query) AS text_rank
        FROM candidates CROSS JOIN terms
        WHERE tokens @@ query
        ORDER BY text_rank DESC, distance, document_id, chunk_index
        LIMIT %(limit)s
    """

    with get_connection() as conn:
        rankings = {"vector": _chunks(conn.execute(vector_sql, params).fetchall())}
        if hybrid:
            rankings["full_text"] = _chunks(conn.execute(text_sql, params).fetchall())
    return rankings


def _chunks(results):
    return [
        {
            "text": result["content"],
            "metadata": {
                "document_id": str(result["document_id"]),
                "document_name": result["document_name"],
                "page": result["page_number"],
                "chunk_index": result["chunk_index"]
            },
            "distance": result["distance"]
        }
        for result in results
    ]
