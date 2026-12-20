"""Compare Nomic prefixes in memory. Each run re-embeds the corpus locally."""


import numpy as np

from app.services import retrieval
from app.services.database import get_connection
from app.services.postgres_vector_store import create_embeddings
from evaluate_financebench import ROWS, evidence_rank, load_cases, metrics


# Additional 2018 comparative figures verified in the 2019 filing.
ALTERNATES = {
    "financebench_id_03029": (46, r"Purchases of property, plant and equipment \(PP&E\) \$ \(1,699\) \$ \(1,577\)"),
    "financebench_id_04672": (58, r"Property, plant and equipment .? *net 9,333 8,738\b"),
}


def load_corpus():
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT d.name AS document_name, c.document_id, c.chunk_index,
                   c.page_number AS page, c.content, c.embedding
            FROM document_chunks c JOIN documents d ON c.document_id = d.id
            ORDER BY c.id
        """).fetchall()
    if len(rows) != 3525:
        raise ValueError("Expected the Step 33 corpus of 3,525 chunks. Review before re-embedding.")
    vectors = [row.pop("embedding").to_numpy() for row in rows]
    chunks = [{"text": row.pop("content"), "metadata": row} for row in rows]
    return chunks, vectors


def normalize(vectors):
    matrix = np.asarray(vectors, dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    if not np.all(np.isfinite(norms) & (norms > 0)):
        raise ValueError("Invalid embedding")
    return matrix / norms


def fuse(chunks, documents, queries, vectors):
    # Dot products of unit vectors give cosine similarity.
    distances = dict(zip(queries, 1 - normalize(vectors) @ documents.T))

    rankings = {}
    for query, scores in distances.items():
        rankings[query] = {"vector": [
            {**chunks[i], "distance": float(scores[i])}
            for i in np.argsort(scores, kind="stable")[:10]
        ]}
    return retrieval.fuse_rankings(rankings)


def ranks(case, results):
    key = case["financebench_id"]
    page = case["evidence"][0]["evidence_page_num"] + 1
    strict = evidence_rank(results, case["doc_name"] + ".pdf", page, ROWS[key])
    alt = evidence_rank(results, "3M_2019_10K.pdf", *ALTERNATES[key])
    best = min((r for r in (strict, alt) if r), default=None)
    return strict, alt, best


def main():
    cases = load_cases()
    chunks, stored = load_corpus()
    for case in cases:
        if not all(ranks(case, chunks)):
            raise ValueError(f"Missing reference or alternate row for {case['financebench_id']}")

    baseline = normalize(stored)
    paired = normalize(create_embeddings(["search_document: " + c["text"] for c in chunks]))
    summary = {"baseline": [], "query-only": [], "paired": []}
    for case in cases:
        queries = retrieval.generate_search_queries(case["question"])
        plain = create_embeddings(queries)
        prefixed = create_embeddings(["search_query: " + q for q in queries])
        for name, documents, vectors in (
            ("baseline", baseline, plain),
            ("query-only", baseline, prefixed),
            ("paired", paired, prefixed),
        ):
            results = fuse(chunks, documents, queries, vectors)
            strict, alt, best = ranks(case, results)
            summary[name].append((strict, best))
            print(case["financebench_id"], name, "reference", strict, "alternate", alt)

    for name, pairs in summary.items():
        strict, best = zip(*pairs)
        print(name, "reference", metrics(strict))
        print(name, "either", metrics(best))


if __name__ == "__main__":
    main()
