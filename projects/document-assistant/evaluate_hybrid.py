"""Compare vector and hybrid RRF using the same live candidate lists."""

from app.services.retrieval import fuse_rankings, generate_search_queries, search_rankings
from evaluate_financebench import load_cases, metrics
from evaluate_prefixes import ranks


def main():
    summary = {"vector": [], "full_text": [], "hybrid": []}
    for case in load_cases():
        queries = generate_search_queries(case["question"])
        rankings = {query: search_rankings(query) for query in queries}
        for name in summary:
            selected = rankings if name == "hybrid" else {
                query: {name: methods[name]} for query, methods in rankings.items()
            }
            results = fuse_rankings(selected)
            strict, alternate, best = ranks(case, results)
            summary[name].append(best)
            print(case["financebench_id"], name, "reference", strict, "alternate", alternate)

    for name, best in summary.items():
        print(name, "either", metrics(best))


if __name__ == "__main__":
    main()
