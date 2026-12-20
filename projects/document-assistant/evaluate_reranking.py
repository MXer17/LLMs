"""Compare identical hybrid shortlists before and after local reranking."""

from statistics import mean
from time import perf_counter

from app.services.reranker import rerank
from app.services.retrieval import retrieve_documents
from evaluate_financebench import load_cases, metrics
from evaluate_prefixes import ranks


def main():
    times = []
    summary = {"hybrid": [], "reranked": []}
    for case in load_cases():
        question = case["question"]
        start = perf_counter()
        candidates = retrieve_documents(question, use_reranker=False)
        retrieved = perf_counter()
        ordered = rerank(question, candidates)
        times.append(perf_counter() - retrieved)
        print(case["financebench_id"], f"retrieval {retrieved-start:.2f}s, rerank {times[-1]:.2f}s")
        if ordered is candidates:
            print("Reranking skipped or failed, original order retained")
        for name, results in (("hybrid", candidates), ("reranked", ordered)):
            strict, alternate, best = ranks(case, results)
            summary[name].append(best)
            print(name, "reference", strict, "alternate", alternate)

    for name, best in summary.items():
        print(name, "either", metrics(best))
    print(f"Mean added latency: {mean(times):.2f}s")


if __name__ == "__main__":
    main()
