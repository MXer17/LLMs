
from app.config import settings
from app.search_filters import SearchFilters
from app.services.query_rewriter import generate_search_queries
from app.services.postgres_vector_store import search_rankings
from app.services.reranker import rerank


def retrieve_documents(
    question: str,
    results_per_query: int = 10,
    final_limit: int = 15,
    rrf_k: int = 60,
    *,
    filters: SearchFilters | None = None,
    use_reranker: bool | None = None,
) -> list[dict]:

    queries = generate_search_queries(question)

    rankings = {
        query: search_rankings(query, limit=results_per_query, filters=filters)
        for query in queries
    }
    candidates = fuse_rankings(rankings, final_limit, rrf_k)
    if use_reranker is None:
        use_reranker = settings.reranker_enabled
    return rerank(question, candidates) if use_reranker else candidates


def fuse_rankings(rankings: dict, final_limit: int = 15, rrf_k: int = 60) -> list[dict]:
    """Each query and search method supplies an independent ranked list."""
    fused = {}
    for query, methods in rankings.items():
        for method, results in methods.items():
            for rank, result in enumerate(results, start=1):
                metadata = result["metadata"]
                key = (metadata["document_id"], metadata["chunk_index"])
                if key not in fused:
                    fused[key] = {
                        **result,
                        "rrf_score": 0.0,
                        "matched_queries": [],
                        "matched_methods": [],
                    }

                entry = fused[key]
                entry["rrf_score"] += 1 / (rrf_k + rank)
                entry["distance"] = min(entry["distance"], result["distance"])
                if query not in entry["matched_queries"]:
                    entry["matched_queries"].append(query)
                if method not in entry["matched_methods"]:
                    entry["matched_methods"].append(method)

    ranked = sorted(fused.values(), key=lambda item: item["rrf_score"], reverse=True)
    return ranked[:final_limit]
